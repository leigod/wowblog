"""WowBlog MCP Server（stdio 传输）。

暴露业务工具：
- 文章：publish_article / update_article / review_article（Admin 审核）
- 元数据：list_categories / list_series（平台系列，Admin 与 Author 均可）
- 媒体：upload_image
- 文档书/文档：publish_docbook / update_docbook / list_docbooks /
  publish_doc / update_doc / list_docs（仅 Admin 令牌）

不含任何令牌管理工具——本地 Agent 无法用令牌创建/吊销令牌。
"""
import sys
from datetime import datetime

from mcp.server.fastmcp import FastMCP

try:
    from .client import WowBlogClient, WowBlogError
except ImportError:
    # 允许直接以脚本方式运行：python wowblog_mcp/server.py
    from client import WowBlogClient, WowBlogError

mcp = FastMCP('wowblog')


def _client() -> WowBlogClient:
    try:
        return WowBlogClient()
    except WowBlogError as exc:
        raise ValueError(str(exc)) from exc


@mcp.tool()
def wowblog_me() -> str:
    """检查当前 API 令牌是否有效，返回归属用户与已授予的权限范围。"""
    try:
        data = _client().me()
    except (WowBlogError, ValueError) as exc:
        return f'错误: {exc}'
    lines = [
        f"用户: {data.get('username')} (id={data.get('user_id')}, 角色={data.get('role')})",
        f"令牌 scope: {', '.join(data.get('scopes', []))}",
    ]
    return '\n'.join(lines)


@mcp.tool()
def publish_article(
    title: str,
    content: str,
    status: str = 'draft',
    subtitle: str = '',
    cover: str = '',
    tags: str = '',
    blog_category_id: int | None = None,
    blog_series_id: int | None = None,
    category_id: int | None = None,
    seo_title: str = '',
    seo_desc: str = '',
) -> str:
    """向 WowBlog 发布文章。

    Args:
        title: 文章标题
        content: 正文 HTML（可用 <img src=\"...\"> 引用 upload_image 返回的 URL）
        status: draft（草稿）或 published（正式发布）；令牌无 article:publish 时会被服务端强制转草稿
        subtitle: 副标题
        cover: 封面图 URL
        tags: 逗号分隔的标签名，如 "AI,科技,新闻"
        blog_category_id: 个人 blog 分类 ID（可用 list_categories 查询）
        blog_series_id: 个人 blog 系列 ID
        category_id: 平台分类 ID
        seo_title: SEO 标题
        seo_desc: SEO 描述
    """
    if status not in ('draft', 'published'):
        return '错误: status 只能是 draft 或 published'
    payload = {
        'title': title,
        'content': content,
        'status': status,
    }
    for key, value in (
        ('subtitle', subtitle), ('cover', cover), ('tags', tags),
        ('blog_category_id', blog_category_id), ('blog_series_id', blog_series_id),
        ('category_id', category_id), ('seo_title', seo_title), ('seo_desc', seo_desc),
    ):
        if value not in (None, ''):
            payload[key] = value
    try:
        data = _client().publish_article(payload)
    except (WowBlogError, ValueError) as exc:
        return f'发布失败: {exc}'
    note = '（令牌无发布权限，已转草稿）' if data.get('forced_draft') else ''
    return (
        f"发布成功{note}: id={data.get('id')}, 标题={data.get('title')}, "
        f"状态={data.get('status')}, slug={data.get('slug')}, URL={data.get('url')}"
    )


@mcp.tool()
def update_article(
    article_id: int,
    title: str,
    content: str,
    status: str = 'draft',
    subtitle: str = '',
    tags: str = '',
) -> str:
    """更新自己发布的文章（仅本人文章）。

    Args:
        article_id: 文章 ID
        title: 新标题
        content: 新正文 HTML
        status: draft 或 published（站点审核开启或令牌无发布权限时会被服务端转草稿）
        subtitle: 新副标题
        tags: 逗号分隔的标签名
    """
    if status not in ('draft', 'published'):
        return '错误: status 只能是 draft 或 published'
    payload = {'title': title, 'content': content, 'status': status}
    if subtitle:
        payload['subtitle'] = subtitle
    if tags:
        payload['tags'] = tags
    try:
        data = _client().update_article(article_id, payload)
    except (WowBlogError, ValueError) as exc:
        return f'更新失败: {exc}'
    return f"更新成功: id={data.get('id')}, 标题={data.get('title')}, 状态={data.get('status')}"


@mcp.tool()
def upload_image(file_path: str, purpose: str = 'content') -> str:
    """上传本地图片到 WowBlog，返回可在正文/封面中引用的 URL。

    Args:
        file_path: 本地图片绝对路径（支持 JPG/PNG/GIF 等，≤2MB）
        purpose: content（正文图，加水印）或 cover（封面/素材图，不加水印）
    """
    if purpose not in ('content', 'cover'):
        return '错误: purpose 只能是 content 或 cover'
    try:
        data = _client().upload_image(file_path, purpose)
    except (WowBlogError, ValueError) as exc:
        return f'上传失败: {exc}'
    return f"上传成功: URL={data.get('url')}, 文件={data.get('filename')}, 大小={data.get('file_size')}字节"


@mcp.tool()
def list_categories() -> str:
    """列出可选的 personal blog 分类与平台分类，供发布文章时选用。"""
    try:
        data = _client().list_categories()
    except (WowBlogError, ValueError) as exc:
        return f'查询失败: {exc}'
    blog = data.get('blog_categories', [])
    site = data.get('site_categories', [])
    lines = ['个人 blog 分类:']
    lines += [f"  id={c['id']} {c['name']} (slug={c.get('slug')})" for c in blog] or ['  （无）']
    lines.append('平台分类:')
    lines += [f"  id={c['id']} {c['name']} (slug={c.get('slug')})" for c in site] or ['  （无）']
    return '\n'.join(lines)


@mcp.tool()
def list_series() -> str:
    """列出平台系列，供发布文章时选用 series_id（需 blog:read，Admin 与 Author 均可）。"""
    try:
        data = _client().list_series()
    except (WowBlogError, ValueError) as exc:
        return f'查询失败: {exc}'
    items = data.get('series') or []
    lines = ['平台系列:']
    lines += [
        f"  id={s['id']} {s['name']} (slug={s.get('slug')}, 排序={s.get('sort')})"
        for s in items
    ] or ['  （无）']
    return '\n'.join(lines)


@mcp.tool()
def review_article(article_id: int, action: str, note: str = '') -> str:
    """审核放行或驳回待审核（pending）文章，仅 Admin 令牌可用（需 article:review）。

    Args:
        article_id: 文章 ID
        action: approve（放行发布）或 reject（驳回为草稿）
        note: 审核备注，记入服务端日志
    """
    if action not in ('approve', 'reject'):
        return '错误: action 只能是 approve 或 reject'
    try:
        data = _client().review_article(article_id, action, note)
    except (WowBlogError, ValueError) as exc:
        return f'审核失败: {exc}'
    return (
        f"审核成功: id={data.get('id')}, 标题={data.get('title')}, "
        f"状态={data.get('status')}, 操作={data.get('review_action')}"
    )


@mcp.tool()
def _format_createtime(value) -> str:
    """Unix 秒 → 可读时间；异常值原样返回。"""
    if value in (None, ''):
        return '-'
    try:
        return datetime.fromtimestamp(int(value)).strftime('%Y-%m-%d %H:%M')
    except (TypeError, ValueError, OSError):
        return str(value)


@mcp.tool()
def list_docbooks(keyword: str = '', limit: int = 100) -> str:
    """列出平台上全部文档书，含创建时间与创建人（需 docbook:write，仅 Admin）。"""
    try:
        data = _client().list_docbooks(keyword, limit)
    except (WowBlogError, ValueError) as exc:
        return f'查询失败: {exc}'
    items = data.get('docbooks') or []
    lines = [f'文档书（{len(items)} 本，共 {data.get("total", len(items))} 本）:']
    lines += [
        f"  id={d['id']} {d['name']} (slug={d.get('slug')}, "
        f"创建人={d.get('author_name') or ('id=' + str(d.get('author_id')) if d.get('author_id') else '-')}, "
        f"创建时间={_format_createtime(d.get('createtime'))}, "
        f"公开={d.get('is_public')}, 文档数={d.get('doc_count')})"
        for d in items
    ] or ['  （无）']
    return '\n'.join(lines)


@mcp.tool()
def publish_docbook(
    name: str,
    slug: str,
    description: str = '',
    cover: str = '',
    icon: str = '',
    is_public: bool = True,
    show_sidebar: bool = True,
    allow_comment: bool = True,
    allow_search: bool = True,
    theme: str = 'default',
    sort_order: int = 0,
) -> str:
    """创建文档书，仅 Admin 令牌可用（需 docbook:write）。slug 全站唯一。

    Args:
        name: 文档书名称
        slug: URL 标识（英文/短横线，全站唯一）
        description: 描述
        cover: 封面图 URL
        icon: 图标
        is_public: 是否公开
        show_sidebar: 是否显示侧边栏
        allow_comment: 是否允许评论
        allow_search: 是否允许搜索
        theme: 主题样式
        sort_order: 排序值
    """
    payload: dict = {'name': name, 'slug': slug}
    for key, value in (
        ('description', description), ('cover', cover), ('icon', icon),
        ('theme', theme if theme != 'default' else ''),
    ):
        if value:
            payload[key] = value
    payload.update({
        'is_public': is_public,
        'show_sidebar': show_sidebar,
        'allow_comment': allow_comment,
        'allow_search': allow_search,
        'sort_order': sort_order,
    })
    try:
        data = _client().publish_docbook(payload)
    except (WowBlogError, ValueError) as exc:
        return f'创建文档书失败: {exc}'
    return (
        f"创建成功: id={data.get('id')}, 名称={data.get('name')}, "
        f"slug={data.get('slug')}, 文档书地址=/docs/{data.get('slug')}"
    )


@mcp.tool()
def update_docbook(
    docbook_id: int,
    name: str = '',
    slug: str = '',
    description: str = '',
    cover: str = '',
    icon: str = '',
    is_public: bool | None = None,
    show_sidebar: bool | None = None,
    allow_comment: bool | None = None,
    allow_search: bool | None = None,
    theme: str = '',
    sort_order: int | None = None,
) -> str:
    """更新自己创建的文档书，仅 Admin 令牌可用（需 docbook:write）。

    留空的字符串参数表示不修改；布尔参数传 None 表示不修改。
    """
    payload: dict = {}
    for key, value in (
        ('name', name), ('slug', slug), ('description', description),
        ('cover', cover), ('icon', icon), ('theme', theme),
        ('is_public', is_public), ('show_sidebar', show_sidebar),
        ('allow_comment', allow_comment), ('allow_search', allow_search),
        ('sort_order', sort_order),
    ):
        if value not in (None, ''):
            payload[key] = value
    if not payload:
        return '错误: 至少需要提供一个要修改的字段'
    try:
        data = _client().update_docbook(docbook_id, payload)
    except (WowBlogError, ValueError) as exc:
        return f'更新文档书失败: {exc}'
    return f"更新成功: id={data.get('id')}, 名称={data.get('name')}, slug={data.get('slug')}"


@mcp.tool()
def list_docs(docbook_id: int, keyword: str = '', limit: int = 100) -> str:
    """列出指定文档书下的文档（含草稿），仅 Admin 令牌可用（需 doc:write）。"""
    try:
        data = _client().list_docs(docbook_id, keyword, limit)
    except (WowBlogError, ValueError) as exc:
        return f'查询失败: {exc}'
    items = data.get('docs') or []
    lines = [f'文档（{len(items)} 篇，共 {data.get("total", "?")} 篇）:']
    lines += [
        f"  id={d['id']} {d['title']} (slug={d.get('slug')}, 状态={d.get('status')})"
        for d in items
    ] or ['  （无）']
    return '\n'.join(lines)


@mcp.tool()
def publish_doc(
    docbook_id: int,
    title: str,
    slug: str,
    content: str = '',
    excerpt: str = '',
    parent_id: int = 0,
    sort_order: int = 0,
    status: str = 'draft',
) -> str:
    """创建文档，仅 Admin 令牌可用（需 doc:write）。正文是 Markdown，不是 HTML。

    Args:
        docbook_id: 所属文档书 ID（可用 list_docbooks 查询）
        title: 文档标题
        slug: URL 标识（在文档书内唯一）
        content: 正文 Markdown
        excerpt: 摘要
        parent_id: 父文档 ID，0 表示顶级
        sort_order: 同级排序
        status: draft / published / hidden；Admin 可直接 published
    """
    if status not in ('draft', 'published', 'hidden'):
        return '错误: status 只能是 draft / published / hidden'
    payload: dict = {
        'docbook_id': docbook_id,
        'title': title,
        'slug': slug,
        'status': status,
        'parent_id': parent_id,
        'sort_order': sort_order,
    }
    if content:
        payload['content'] = content
    if excerpt:
        payload['excerpt'] = excerpt
    try:
        data = _client().publish_doc(payload)
    except (WowBlogError, ValueError) as exc:
        return f'创建文档失败: {exc}'
    book_slug = data.get('docbook_slug') or docbook_id
    return (
        f"创建成功: id={data.get('id')}, 标题={data.get('title')}, "
        f"slug={data.get('slug')}, 状态={data.get('status')}, "
        f"文档地址=/docs/{book_slug}/{data.get('slug')}"
    )


@mcp.tool()
def update_doc(
    doc_id: int,
    title: str = '',
    slug: str = '',
    content: str = '',
    excerpt: str = '',
    parent_id: int | None = None,
    sort_order: int | None = None,
    status: str = '',
) -> str:
    """更新自己创建的文档，仅 Admin 令牌可用（需 doc:write）。

    留空的参数表示不修改；status 可选 draft / published / hidden。
    """
    if status and status not in ('draft', 'published', 'hidden'):
        return '错误: status 只能是 draft / published / hidden'
    payload: dict = {}
    for key, value in (
        ('title', title), ('slug', slug), ('content', content),
        ('excerpt', excerpt), ('parent_id', parent_id),
        ('sort_order', sort_order), ('status', status),
    ):
        if value not in (None, ''):
            payload[key] = value
    if not payload:
        return '错误: 至少需要提供一个要修改的字段'
    try:
        data = _client().update_doc(doc_id, payload)
    except (WowBlogError, ValueError) as exc:
        return f'更新文档失败: {exc}'
    return (
        f"更新成功: id={data.get('id')}, 标题={data.get('title')}, "
        f"状态={data.get('status')}"
    )


def main() -> None:
    try:
        mcp.run(transport='stdio')
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == '__main__':
    main()
