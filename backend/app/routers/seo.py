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
import json
import re
from html import escape
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
import app.models.data.articles as modelsArticles
import app.models.data.category as modelsCategory
import app.models.data.siteconfig as modelsSiteConfig
import app.models.data.users as modelsUsers
import app.crud.articles as crudArticles
import app.crud.category as crudCategory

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


def _summary(content: str | None, max_length: int = 160) -> str:
    """从 HTML 正文里提取纯文本摘要，供列表页 description 使用"""
    if not content:
        return ""
    text = re.sub(r"<[^>]+>", "", content)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_length]


async def _site_name(db: AsyncSession) -> str:
    """站点标题优先取后台配置，读不到则回退常量"""
    try:
        result = await db.execute(select(modelsSiteConfig.SiteConfig.site_title).limit(1))
        name = result.scalar_one_or_none()
    except Exception:
        name = None
    return (name or "").strip() or SITE_NAME


def _page_html(
    page_title: str,
    description: str,
    canonical: str,
    body: str,
    json_ld: str,
    og_type: str = "website",
) -> str:
    """列表页共用的完整 HTML 骨架：head 元信息 + 结构化数据 + 正文"""
    title = escape(page_title)
    desc = escape(description)
    url = escape(canonical, quote=True)
    safe_json = json_ld.replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <meta name="description" content="{desc}" />
  <link rel="canonical" href="{url}" />
  <meta property="og:type" content="{og_type}" />
  <meta property="og:title" content="{title}" />
  <meta property="og:description" content="{desc}" />
  <meta property="og:url" content="{url}" />
  <meta name="twitter:card" content="summary" />
  <meta name="twitter:title" content="{title}" />
  <meta name="twitter:description" content="{desc}" />
  <script type="application/ld+json">{safe_json}</script>
</head>
<body>
{body}
</body>
</html>"""


def _article_list_html(items: list[dict], category_links: list[tuple[str, str]] | None = None) -> str:
    """文章列表 HTML。所有动态文本已在组装 items 时转义"""
    nav = ""
    if category_links:
        links = "".join(
            f'<a href="{SITE_URL}/category/{escape(slug, quote=True)}">{escape(name)}</a>'
            for slug, name in category_links
        )
        nav = f'<nav class="categories">{links}</nav>'

    if not items:
        return nav + '<p class="empty">暂无文章</p>'

    parts = ['<main>', '<ul class="article-list">']
    for item in items:
        parts.append(
            f'<li><h2><a href="{SITE_URL}/article/{item["slug"]}">{item["title"]}</a></h2>'
        )
        if item.get("summary"):
            parts.append(f'<p class="summary">{item["summary"]}</p>')
        meta = []
        if item.get("author"):
            meta.append(f'作者：{item["author"]}')
        if item.get("pub"):
            meta.append(f'发布时间：{item["pub"]}')
        if meta:
            parts.append(f'<p class="meta">{"　".join(meta)}</p>')
        parts.append('</li>')
    parts.append('</ul></main>')
    return nav + "\n".join(parts)


async def _fetch_articles(
    db: AsyncSession,
    category_id: int | None = None,
    limit: int = 20,
) -> list[dict]:
    """只读已发布、未软删的文章；不写任何浏览统计"""
    query = (
        select(
            modelsArticles.BlogArticle,
            modelsUsers.User.full_name,
            modelsUsers.User.username,
        )
        .outerjoin(modelsUsers.User, modelsArticles.BlogArticle.author == modelsUsers.User.id)
        .where(
            modelsArticles.BlogArticle.status == "published",
            modelsArticles.BlogArticle.deletetime.is_(None),
        )
    )
    if category_id is not None:
        query = query.where(modelsArticles.BlogArticle.category_id == category_id)
    query = query.order_by(modelsArticles.BlogArticle.pub_time.desc()).limit(limit)

    result = await db.execute(query)
    items = []
    for article, full_name, username in result.all():
        if not article.slug:
            continue
        items.append({
            "slug": escape(article.slug, quote=True),
            "title": escape(article.title or article.slug),
            "summary": escape(_summary(article.seo_desc or article.content)),
            "author": escape(full_name or username or ""),
            "pub": datetime.fromtimestamp(article.pub_time or 0, tz=timezone.utc).strftime("%Y-%m-%d"),
        })
    return items


async def _category_links(db: AsyncSession) -> list[tuple[str, str]]:
    """全部分类导航，供首页/分类页建立内链"""
    result = await db.execute(
        select(modelsCategory.BlogCategory.slug, modelsCategory.BlogCategory.name)
        .order_by(modelsCategory.BlogCategory.sort.desc())
    )
    return [
        (escape(slug, quote=True), escape(name or slug))
        for slug, name in result.all()
        if slug
    ]


def _item_list(items: list[dict]) -> list[dict]:
    return [
        {
            "@type": "ListItem",
            "position": i + 1,
            "url": f"{SITE_URL}/article/{item['slug']}",
            "name": item["title"],
        }
        for i, item in enumerate(items)
    ]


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


@router.api_route("/seo/index", methods=["GET", "HEAD"], response_class=HTMLResponse, include_in_schema=False)
async def seo_index(db: AsyncSession = Depends(get_db)):
    """爬虫专用：首页完整 HTML，含最新文章与全部分类内链"""
    site_name = await _site_name(db)
    items = await _fetch_articles(db, limit=20)
    cats = await _category_links(db)
    description = f"{site_name} 最新文章与分类导航"
    json_ld = json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "@id": SITE_URL + "/#website",
                "name": site_name,
                "url": SITE_URL + "/",
            },
            {"@type": "ItemList", "itemListElement": _item_list(items)},
        ],
    }, ensure_ascii=False)
    body = f'<h1>{escape(site_name)}</h1>' + _article_list_html(items, cats)
    return HTMLResponse(
        _page_html(f"{escape(site_name)} - 首页", description, SITE_URL + "/", body, json_ld),
        headers={"X-Robots-Tag": "index, follow", "Cache-Control": "public, max-age=300"},
    )


@router.api_route("/seo/category/{slug}", methods=["GET", "HEAD"], response_class=HTMLResponse, include_in_schema=False)
async def seo_category(slug: str, db: AsyncSession = Depends(get_db)):
    """爬虫专用：分类页完整 HTML，含该分类文章列表"""
    category = await crudCategory.get_category_by_slug(db, slug=slug)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")

    site_name = await _site_name(db)
    name = escape(category.name or slug)
    raw_desc = (category.cat_desc or "").strip()
    description = raw_desc or f"{category.name or slug} - {site_name} 的文章列表"
    items = await _fetch_articles(db, category_id=category.id, limit=30)
    cats = await _category_links(db)
    canonical = f"{SITE_URL}/category/{escape(slug, quote=True)}"

    json_ld = json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": canonical + "#page",
                "name": category.name or slug,
                "url": canonical,
                "description": description,
            },
            {"@type": "ItemList", "itemListElement": _item_list(items)},
        ],
    }, ensure_ascii=False)

    body = f'<h1>{name}</h1>'
    if raw_desc:
        body += f'<p class="description">{escape(raw_desc)}</p>'
    body += _article_list_html(items, cats)
    return HTMLResponse(
        _page_html(f"{name} - {escape(site_name)}", description, canonical, body, json_ld),
        headers={"X-Robots-Tag": "index, follow", "Cache-Control": "public, max-age=300"},
    )


@router.api_route("/seo/article/{slug}", methods=["GET", "HEAD"], response_class=HTMLResponse, include_in_schema=False)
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


@router.api_route("/seo/sitemap.xml", methods=["GET", "HEAD"], response_class=Response, include_in_schema=False)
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


@router.api_route("/seo/robots.txt", methods=["GET", "HEAD"], response_class=PlainTextResponse, include_in_schema=False)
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
