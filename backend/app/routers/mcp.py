"""MCP 业务接口（本地 Agent 通过 API 令牌调用）。

工具接口分组：
- 文章：publish_article / update_article / review_article（Admin 审核放行）
- 元数据：list_categories / list_series（平台系列，Admin 与 Author 均可）
- 媒体：upload_image
- 文档书/文档（仅 Admin）：list_docbooks / publish_docbook / update_docbook /
  list_docs / publish_doc / update_doc

一律用 API 令牌鉴权（require_scope），不接受登录 JWT；接口不含任何令牌管理
能力——"用令牌管令牌"在协议层就不可能。

业务逻辑全部复用已上线路由/服务函数，不重写、不改核心代码：
- create_article_public / update_article_public（app.routers.blog）
- update_article_status（app.internal.articles）
- DocBookService / DocService（app.services）
- upload_file（app.internal.upload）

发布状态由 scope 决定：没有 article:publish 的令牌，即便请求 published
也被服务端强制转 draft；站点总审核开关的兜底由 create_article_public 内部
处理，MCP 绕不过去。Admin 的 review_article 是放行 pending 的正规通道。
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
from app.models.schemas import docs as schemasDocs
from app.models.data.user_blog import UserCategory
from app.models.data.category import BlogCategory
from app.models.data.series import BlogSeries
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


def _field(obj, key: str, default=None):
    """统一从 ORM 对象或 dict 取字段（internal 层返回的是 ApiResponse.data）。"""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _article_brief(article) -> dict:
    """从文章 ORM 对象或 dict 提取给 Agent 的简要结果。"""
    slug = _field(article, 'slug', '') or ''
    return {
        'id': _field(article, 'id'),
        'title': _field(article, 'title'),
        'slug': slug,
        'status': _field(article, 'status'),
        'url': f'/blog/article/{slug}',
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


# ---------------------------------------------------------------------------
# 文章审核（Admin）
# ---------------------------------------------------------------------------

def _require_admin(principal: TokenPrincipal) -> None:
    """scope 之外的角色兜底：防止旧令牌被手工改库塞入高危 scope。"""
    if getattr(principal.user, 'role', None) != 'Admin':
        raise HTTPException(status_code=403, detail='仅 Admin 角色令牌可用此功能')


class MCPArticleReview(BaseModel):
    action: Literal['approve', 'reject']
    note: Optional[str] = Field(None, max_length=500, description='审核备注（记入日志）')


@router.post('/mcp/articles/{article_id}/review', response_model=ApiResponse[dict])
async def mcp_review_article(
    article_id: int,
    data: MCPArticleReview,
    principal: Annotated[TokenPrincipal, Depends(require_scope('article:review'))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """放行或驳回 pending 文章。仅 Admin 令牌，且仅 pending 状态可操作。"""
    _require_admin(principal)
    from app.crud.articles import get_article as get_article_by_id
    from app.internal.articles import update_article_status

    article = await get_article_by_id(db, article_id=article_id)
    if article is None:
        raise HTTPException(status_code=404, detail='文章不存在')
    if getattr(article, 'status', None) != 'pending':
        raise HTTPException(status_code=400, detail='仅待审核（pending）文章可审核')

    target = 'published' if data.action == 'approve' else 'draft'
    resp = await update_article_status(
        article_id=article_id,
        status_data=schemasArticles.BlogArticleUpdateStatus(status=target),
        db=db,
    )
    result = _article_brief(_field(resp, 'data'))
    result['review_action'] = data.action
    api_logger.info(
        f'MCP 审核文章 id={article_id} action={data.action} '
        f'token_id={principal.token_id} note={data.note or ""}'
    )
    return success(data=result)


# ---------------------------------------------------------------------------
# 平台系列查询（Admin 与 Author）
# ---------------------------------------------------------------------------

@router.get('/mcp/series', response_model=ApiResponse[dict])
async def mcp_list_series(
    principal: Annotated[TokenPrincipal, Depends(require_scope('blog:read'))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """列出平台系列（wb_series），发布文章时可用于填 series_id。"""
    rows = (await db.execute(
        select(BlogSeries).order_by(BlogSeries.sort, BlogSeries.id)
    )).scalars().all()
    return success(data={
        'series': [
            {
                'id': s.id,
                'name': s.name,
                'slug': s.slug,
                'description': s.series_desc,
                'image': s.image,
                'articles_order': s.articles_order,
                'sort': s.sort,
            }
            for s in rows
        ]
    })


# ---------------------------------------------------------------------------
# 文档书 / 文档（仅 Admin 令牌）
#
# 文档书是平台级资源，不属于个人：任何 Admin 都能维护全部文档书/文档。
# 创建时 author_id 记为当前令牌主人（即操作人）；更新不改作者字段。
# ---------------------------------------------------------------------------

def _docbook_brief(docbook) -> dict:
    if hasattr(docbook, 'model_dump'):
        return docbook.model_dump(mode='json')
    return dict(docbook)


def _doc_brief(doc) -> dict:
    if hasattr(doc, 'model_dump'):
        return doc.model_dump(mode='json')
    return dict(doc)


@router.get('/mcp/docbooks', response_model=ApiResponse[dict])
async def mcp_list_docbooks(
    principal: Annotated[TokenPrincipal, Depends(require_scope('docbook:write'))],
    db: Annotated[AsyncSession, Depends(get_db)],
    keyword: str = '',
    limit: int = 100,
):
    """列出平台上全部文档书（文档书是平台资源，Admin 均可维护）。"""
    _require_admin(principal)
    from app.services.docbook_service import DocBookService

    items, total = await DocBookService.get_docbook_list(
        db, 0, min(max(limit, 1), 100), keyword
    )
    # DocBookService 不填 author_name，这里按作者 ID 批量补齐，便于 Agent 展示创建人
    author_ids = {getattr(i, 'author_id', None) for i in items}
    author_ids.discard(None)
    author_names: dict[int, str] = {}
    if author_ids:
        from app.models.data.users import User
        rows = await db.execute(select(User).where(User.id.in_(author_ids)))
        author_names = {u.id: u.username for u in rows.scalars()}
    docbooks = []
    for item in items:
        brief = _docbook_brief(item)
        if brief.get('author_id') in author_names:
            brief['author_name'] = author_names[brief['author_id']]
        docbooks.append(brief)
    return success(data={'docbooks': docbooks, 'total': total})


@router.post('/mcp/docbooks', response_model=ApiResponse[dict])
async def mcp_publish_docbook(
    data: schemasDocs.DocBookCreate,
    principal: Annotated[TokenPrincipal, Depends(require_scope('docbook:write'))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """创建文档书；slug 全站唯一。作者记为当前令牌主人。"""
    _require_admin(principal)
    from app.services.docbook_service import DocBookService

    if not await DocBookService.validate_slug_unique(data.slug, None, db):
        raise HTTPException(status_code=400, detail='文档书 URL 标识已存在')
    created = await DocBookService.create_docbook(data, principal.user.id, db)
    api_logger.info(f'MCP 创建文档书 id={created.id} token_id={principal.token_id}')
    return success(data=_docbook_brief(created))


@router.put('/mcp/docbooks/{docbook_id}', response_model=ApiResponse[dict])
async def mcp_update_docbook(
    docbook_id: int,
    data: schemasDocs.DocBookUpdate,
    principal: Annotated[TokenPrincipal, Depends(require_scope('docbook:write'))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """更新文档书（平台资源，任意 Admin 均可）。"""
    _require_admin(principal)
    from app.services.docbook_service import DocBookService

    existing = await DocBookService.get_docbook_detail(docbook_id, db)
    if not existing:
        raise HTTPException(status_code=404, detail='文档书不存在')
    if data.slug and data.slug != existing.slug:
        if not await DocBookService.validate_slug_unique(data.slug, docbook_id, db):
            raise HTTPException(status_code=400, detail='文档书 URL 标识已存在')

    updated = await DocBookService.update_docbook(docbook_id, data, db)
    return success(data=_docbook_brief(updated))


@router.get('/mcp/docbooks/{docbook_id}/docs', response_model=ApiResponse[dict])
async def mcp_list_docs(
    docbook_id: int,
    principal: Annotated[TokenPrincipal, Depends(require_scope('doc:write'))],
    db: Annotated[AsyncSession, Depends(get_db)],
    keyword: str = '',
    limit: int = 100,
):
    """列出指定文档书下的文档（含草稿），任意 Admin 均可。"""
    _require_admin(principal)
    from app.services.docbook_service import DocBookService
    from app.services.doc_service import DocService

    docbook = await DocBookService.get_docbook_detail(docbook_id, db)
    if not docbook:
        raise HTTPException(status_code=404, detail='文档书不存在')

    docs, total = await DocService.get_doc_list(
        docbook_id, db, 0, min(max(limit, 1), 100), keyword
    )
    return success(data={'docs': [_doc_brief(d) for d in docs], 'total': total})


@router.post('/mcp/docs', response_model=ApiResponse[dict])
async def mcp_publish_doc(
    data: schemasDocs.DocCreate,
    principal: Annotated[TokenPrincipal, Depends(require_scope('doc:write'))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """创建文档。status 可直接传 published；作者记为当前令牌主人。"""
    _require_admin(principal)
    from app.services.docbook_service import DocBookService
    from app.services.doc_service import DocService

    docbook = await DocBookService.get_docbook_detail(data.docbook_id, db)
    if not docbook:
        raise HTTPException(status_code=404, detail='文档书不存在')
    if not await DocService.validate_slug_unique(data.docbook_id, data.slug, None, db):
        raise HTTPException(status_code=400, detail='URL 标识在此文档书中已存在')

    created = await DocService.create_doc(data.docbook_id, data, principal.user.id, db)
    result = _doc_brief(created)
    result['docbook_slug'] = getattr(docbook, 'slug', None)
    api_logger.info(f'MCP 创建文档 id={created.id} docbook={data.docbook_id} token_id={principal.token_id}')
    return success(data=result)


@router.put('/mcp/docs/{doc_id}', response_model=ApiResponse[dict])
async def mcp_update_doc(
    doc_id: int,
    data: schemasDocs.DocUpdate,
    principal: Annotated[TokenPrincipal, Depends(require_scope('doc:write'))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """更新文档（平台资源，任意 Admin 均可）。"""
    _require_admin(principal)
    from app.services.doc_service import DocService

    existing = await DocService.get_doc_detail(doc_id, db, increase_view=False)
    if not existing:
        raise HTTPException(status_code=404, detail='文档不存在')
    if data.slug and data.slug != existing.slug:
        if not await DocService.validate_slug_unique(existing.docbook_id, data.slug, doc_id, db):
            raise HTTPException(status_code=400, detail='URL 标识在此文档书中已存在')

    updated = await DocService.update_doc(doc_id, data, db)
    return success(data=_doc_brief(updated))
