"""
SEO 专用路由：给搜索引擎爬虫返回服务端渲染的完整 HTML。

背景：前端是纯 Vite SPA，Apache 的 FallbackResource 让所有路径返回 index.html，
爬虫拿到的只是空壳（<div id="app"></div>）。本模块从数据库直接读文章，
拼装含 title / meta / 正文的完整 HTML，由 Apache 按 User-Agent 分流访问。

设计约束：
1. 只读：绝不写浏览记录、不增加阅读数（爬虫流量不能污染统计）
2. 只返回已发布且未软删的文章
3. title / description / 作者名做 HTML 转义；content 是站内编辑的 HTML，原样输出
4. 页面结构尽量精简，只保留爬虫需要的内容，不加载 Vite 的 JS/CSS
"""
from html import escape
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
import app.models.data.articles as modelsArticles
import app.crud.articles as crudArticles

router = APIRouter()

SITE_URL = "https://blog.wow-water.cn"
SITE_NAME = "WOW Blog"


def _absolute_url(url: str | None) -> str:
    """把相对图片路径补全为绝对地址；空值返回空串"""
    if not url:
        return ""
    url = url.strip()
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return SITE_URL + url
    return SITE_URL + "/" + url


def _article_html(article, author_name: str) -> str:
    """拼装单篇文章的 SEO HTML"""
    title = escape((article.seo_title or article.title or SITE_NAME).strip())
    raw_desc = (article.seo_desc or "").strip()
    if not raw_desc and article.content:
        # 去掉 HTML 标签后截 160 字做摘要
        import re
        raw_desc = re.sub(r"<[^>]+>", "", article.content)
        raw_desc = re.sub(r"\s+", " ", raw_desc).strip()[:160]
    description = escape(raw_desc)

    cover = _absolute_url(article.og_image or article.cover)
    canonical = f"{SITE_URL}/article/{article.slug}"
    pub = datetime.fromtimestamp(article.pub_time or 0, tz=timezone.utc).strftime("%Y-%m-%d")

    # 结构化数据：Google 富摘要用
    json_ld = (
        '{"@context":"https://schema.org","@type":"Article",'
        f'"headline":"{escape(title, quote=True)}",'
        f'"datePublished":"{pub}",'
        f'"author":{{"@type":"Person","name":"{escape(author_name, quote=True)}"}},'
        f'"mainEntityOfPage":"{canonical}"'
        + (f',"image":"{escape(cover, quote=True)}"' if cover else "")
        + "}"
    )

    og_image_tag = f'<meta property="og:image" content="{escape(cover, quote=True)}" />' if cover else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title} - {SITE_NAME}</title>
  <meta name="description" content="{description}" />
  <link rel="canonical" href="{canonical}" />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{title}" />
  <meta property="og:description" content="{description}" />
  {og_image_tag}
  <meta property="og:url" content="{canonical}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{title}" />
  <meta name="twitter:description" content="{description}" />
  <script type="application/ld+json">{json_ld}</script>
</head>
<body>
  <article>
    <h1>{escape(article.title or "")}</h1>
    {f'<p class="subtitle">{escape(article.subtitle)}</p>' if article.subtitle else ''}
    <p>作者：{escape(author_name)}　发布时间：{pub}</p>
    <div class="content">{article.content or ''}</div>
  </article>
  <p><a href="{canonical}">在 {SITE_NAME} 阅读原文</a></p>
</body>
</html>"""


@router.get("/seo/article/{slug}", response_class=HTMLResponse, include_in_schema=False)
async def seo_article(slug: str, db: AsyncSession = Depends(get_db)):
    """爬虫专用：返回含完整正文的 HTML，不产生任何浏览统计"""
    data = await crudArticles.get_article_by_slug(db, article_slug=slug)
    if data is None:
        raise HTTPException(status_code=404, detail="Article not found")

    article = data["article"]
    if article.status != "published" or getattr(article, "deletetime", None) is not None:
        raise HTTPException(status_code=404, detail="Article not found")

    author_name = data.get("full_name") or data.get("username") or SITE_NAME
    return HTMLResponse(
        _article_html(article, author_name),
        headers={"X-Robots-Tag": "index, follow", "Cache-Control": "public, max-age=300"},
    )


@router.get("/seo/sitemap.xml", response_class=Response, include_in_schema=False)
async def seo_sitemap(db: AsyncSession = Depends(get_db)):
    """动态站点地图：只收录已发布、未软删的文章"""
    result = await db.execute(
        select(modelsArticles.BlogArticle.slug, modelsArticles.BlogArticle.updatetime)
        .where(
            modelsArticles.BlogArticle.status == "published",
            modelsArticles.BlogArticle.deletetime.is_(None),
        )
        .order_by(modelsArticles.BlogArticle.updatetime.desc())
    )
    rows = result.all()

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    entries = [f'  <url>\n    <loc>{SITE_URL}/</loc>\n    <lastmod>{today}</lastmod>\n    <priority>1.0</priority>\n  </url>']
    for slug, updatetime in rows:
        if not slug:
            continue
        lastmod = datetime.fromtimestamp(updatetime or 0, tz=timezone.utc).strftime("%Y-%m-%d")
        entries.append(
            f'  <url>\n    <loc>{SITE_URL}/article/{escape(slug, quote=True)}</loc>\n'
            f'    <lastmod>{lastmod}</lastmod>\n    <priority>0.8</priority>\n  </url>'
        )

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(entries) + "\n</urlset>\n"
    return Response(content=xml, media_type="application/xml")


@router.get("/seo/robots.txt", response_class=PlainTextResponse, include_in_schema=False)
async def seo_robots():
    text = f"""User-agent: *
Allow: /
Disallow: /api/
Disallow: /creator/
Disallow: /admin/
Disallow: /seo/

Sitemap: {SITE_URL}/sitemap.xml
"""
    return PlainTextResponse(text)
