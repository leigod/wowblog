"""WowBlog MCP Server（stdio 传输）。

暴露四个业务工具：publish_article / update_article / upload_image / list_categories。
不含任何令牌管理工具——本地 Agent 无法用令牌创建/吊销令牌。
"""
import sys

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


def main() -> None:
    try:
        mcp.run(transport='stdio')
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == '__main__':
    main()
