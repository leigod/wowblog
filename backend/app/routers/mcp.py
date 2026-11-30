"""MCP 业务接口（本地 Agent 通过 API 令牌调用）。

四个工具接口：publish_article / update_article / upload_image / list_categories。
一律用 API 令牌鉴权（require_scope），不接受登录 JWT；接口不含任何令牌管理
能力——"用令牌管令牌"在协议层就不可能。

业务逻辑全部复用已上线路由函数，不重写、不改核心代码：
- create_article_public / update_article_public（app.routers.blog）
- upload_file（app.internal.upload）

发布状态由 scope 决定：没有 article:publish 的令牌，即便请求 published
也被服务端强制转 draft；站点总审核开关的兜底由 create_article_public 内部
处理，MCP 绕不过去。
"""
from typing import Annotated, Literal, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies.api_token_auth import TokenPrincipal, require_scope
from app.models.response import ApiResponse
from app.models.schemas import articles as schemasArticles
from app.models.data.user_blog import UserCategory
from app.models.data.category import BlogCategory
from app.utils.response import success
from app.utils.logger import api_logger

router = APIRouter()


class MCPArticlePublish(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., min_length=1)
    subtitle: Optional[str] = None
    cover: Optional[str] = None
    tags: Optional[str] = Field(None, description='逗号分隔的标签名')
    status: Literal['draft', 'published'] = 'draft'
    blog_category_id: Optional[int] = None
    blog_series_id: Optional[int] = None
    category_id: Optional[int] = None
    series_id: Optional[int] = None
    seo_title: Optional[str] = None
    seo_desc: Optional[str] = None
    og_image: Optional[str] = None


class MCPArticleUpdate(MCPArticlePublish):
    pass


def _article_brief(article) -> dict:
    """从文章 ORM 对象提取给 Agent 的简要结果。"""
    return {
        'id': getattr(article, 'id', None),
        'title': getattr(article, 'title', None),
        'slug': getattr(article, 'slug', None),
        'status': getattr(article, 'status', None),
        'url': f"/blog/article/{getattr(article, 'slug', '')}",
    }


@router.get('/mcp/me', response_model=ApiResponse[dict])
async def mcp_me(
    principal: Annotated[TokenPrincipal, Depends(require_scope())],
):
    """自检：返回当前令牌归属用户与已授予的 scope，方便本地 Agent 调试。"""
    return success(data={
        'user_id': principal.user.id,
        'username': principal.user.username,
        'role': principal.user.role,
        'token_id': principal.token_id,
        'scopes': sorted(principal.scopes),
    })


@router.post('/mcp/articles', response_model=ApiResponse[dict])
async def mcp_publish_article(
    data: MCPArticlePublish,
    principal: Annotated[TokenPrincipal, Depends(require_scope('article:create'))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """发布文章。无 article:publish scope 时强制转为草稿。"""
    from app.routers.blog import create_article_public

    requested_status = data.status
    forced_draft = False
    if requested_status == 'published' and 'article:publish' not in principal.scopes:
        requested_status = 'draft'
        forced_draft = True

    article_schema = schemasArticles.BlogArticleBase(
        title=data.title,
        content=data.content,
        subtitle=data.subtitle,
        cover=data.cover,
        author=principal.user.id,          # 作者令牌主人；Admin 令牌同理
        slug='',                            # 空 slug → 复用服务端自动生成逻辑
        tags=data.tags,
        status=requested_status,
        blog_category_id=data.blog_category_id,
        blog_series_id=data.blog_series_id,
        category_id=data.category_id,
        series_id=data.series_id,
        seo_title=data.seo_title,
        seo_desc=data.seo_desc,
        og_image=data.og_image,
    )

    resp = await create_article_public(article=article_schema, user_id=principal.user.id, db=db)
    result = _article_brief(resp.data)
    # 审核开启时发布请求会落为 pending，同样属于「未真正发布」
    result['forced_draft'] = forced_draft or (
        data.status == 'published' and getattr(resp.data, 'status', None) in ('draft', 'pending')
    )
    api_logger.info(f'MCP 创建文章 id={result["id"]} token_id={principal.token_id} forced_draft={result["forced_draft"]}')
    return success(data=result)


@router.put('/mcp/articles/{article_id}', response_model=ApiResponse[dict])
async def mcp_update_article(
    article_id: int,
    data: MCPArticleUpdate,
    principal: Annotated[TokenPrincipal, Depends(require_scope('article:update'))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """更新文章（仅本人文章）。无 article:publish scope 时不把状态改为 published。"""
    from app.routers.blog import update_article_public
    from app.crud.articles import get_article as get_article_by_id

    old_article = await get_article_by_id(db, article_id=article_id)
    if old_article is None:
        raise HTTPException(status_code=404, detail='文章不存在')

    requested_status = data.status
    if requested_status == 'published' and 'article:publish' not in principal.scopes:
        # 无发布 scope：把请求里的 published 降级为 draft，避免越权发布
        requested_status = 'draft'

    update_schema = schemasArticles.BlogArticleUpdate(
        title=data.title,
        content=data.content,
        subtitle=data.subtitle,
        cover=data.cover,
        author=principal.user.id,
        slug=old_article.slug or '',   # 保留原 slug，避免 URL 变化
        tags=data.tags,
        status=requested_status,
        blog_category_id=data.blog_category_id,
        blog_series_id=data.blog_series_id,
        category_id=data.category_id,
        series_id=data.series_id,
        seo_title=data.seo_title,
        seo_desc=data.seo_desc,
        og_image=data.og_image,
    )
    resp = await update_article_public(article_id=article_id, article=update_schema, user_id=principal.user.id, db=db)
    api_logger.info(f'MCP 更新文章 id={article_id} token_id={principal.token_id}')
    return success(data=_article_brief(resp.data))


@router.post('/mcp/media/upload', response_model=ApiResponse[dict])
async def mcp_upload_image(
    request: Request,
    file: UploadFile = File(...),
    purpose: str = Form('content'),
    principal: TokenPrincipal = Depends(require_scope('media:upload')),
    db: AsyncSession = Depends(get_db),
):
    """上传图片，返回可供正文引用的 URL。复用通用上传的校验与水印管线。"""
    from app.internal.upload import upload_file

    resp = await upload_file(
        request=request,
        file=file,
        purpose=purpose,
        current_user=principal.user,
        db=db,
    )
    api_logger.info(f'MCP 上传文件 {file.filename} token_id={principal.token_id}')
    return resp


@router.get('/mcp/categories', response_model=ApiResponse[dict])
async def mcp_list_categories(
    principal: Annotated[TokenPrincipal, Depends(require_scope('blog:read'))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """列出可选分类：个人 blog 分类 + 平台分类，供发布文章时选用。"""
    blog_cats = (await db.execute(
        select(UserCategory).where(UserCategory.user_id == principal.user.id).order_by(UserCategory.sort)
    )).scalars().all()
    site_cats = (await db.execute(
        select(BlogCategory).order_by(BlogCategory.sort)
    )).scalars().all()

    return success(data={
        'blog_categories': [
            {'id': c.id, 'name': c.name, 'slug': c.slug} for c in blog_cats
        ],
        'site_categories': [
            {'id': c.id, 'name': c.name, 'slug': c.slug} for c in site_cats
        ],
    })
