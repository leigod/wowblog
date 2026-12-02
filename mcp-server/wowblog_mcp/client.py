"""WowBlog HTTP 客户端：用 API 令牌调用后端 MCP 业务接口。

只负责发请求与解析统一响应包 {code, msg, data}；不含任何令牌管理能力。
"""
import os
from pathlib import Path
from typing import Any

import httpx

DEFAULT_API_URL = 'https://blog.wow-water.cn/api'
TOKEN_ENV = 'WOWBLOG_TOKEN'
URL_ENV = 'WOWBLOG_API_URL'


class WowBlogError(Exception):
    """后端返回 code != 1 或网络错误。"""


class WowBlogClient:
    def __init__(self) -> None:
        token = os.getenv(TOKEN_ENV, '').strip()
        if not token:
            raise WowBlogError(
                f'未设置环境变量 {TOKEN_ENV}。请先在 WowBlog 工作台创建 API 令牌，'
                f'并配置 WOWBLOG_TOKEN=wblive_...'
            )
        if not token.startswith('wblive_'):
            raise WowBlogError(f'{TOKEN_ENV} 须为 wblive_ 开头的 API 令牌，登录 JWT 不可用')
        self.token = token
        self.base_url = os.getenv(URL_ENV, DEFAULT_API_URL).rstrip('/')
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={'Authorization': f'Bearer {token}'},
            timeout=30.0,
        )

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            resp = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise WowBlogError(f'网络请求失败: {exc}') from exc
        if resp.status_code == 401:
            raise WowBlogError('API 令牌无效、已过期或已吊销，请在 WowBlog 工作台重新创建')
        if resp.status_code == 403:
            raise WowBlogError(f'令牌权限不足: {resp.text[:200]}')
        if resp.status_code >= 400:
            raise WowBlogError(f'请求失败 HTTP {resp.status_code}: {resp.text[:200]}')
        try:
            body = resp.json()
        except ValueError as exc:
            raise WowBlogError(f'响应不是合法 JSON: {resp.text[:200]}') from exc
        if body.get('code') != 1:
            raise WowBlogError(f"后端返回错误: {body.get('msg', '未知错误')}")
        return body.get('data')

    def me(self) -> dict:
        return self._request('GET', '/mcp/me')

    def publish_article(self, payload: dict) -> dict:
        return self._request('POST', '/mcp/articles', json=payload)

    def update_article(self, article_id: int, payload: dict) -> dict:
        return self._request('PUT', f'/mcp/articles/{article_id}', json=payload)

    def list_categories(self) -> dict:
        return self._request('GET', '/mcp/categories')

    def upload_image(self, file_path: str, purpose: str = 'content') -> dict:
        path = Path(file_path).expanduser()
        if not path.is_file():
            raise WowBlogError(f'文件不存在: {file_path}')
        allowed = {'.jpg', '.jpeg', '.png', '.gif', '.pdf', '.doc', '.docx',
                   '.xls', '.xlsx', '.ppt', '.pptx', '.ico'}
        if path.suffix.lower() not in allowed:
            raise WowBlogError(f'不支持的文件类型: {path.suffix}')
        if path.stat().st_size > 2 * 1024 * 1024:
            raise WowBlogError('文件超过 2MB 限制')
        with path.open('rb') as fh:
            return self._request(
                'POST', '/mcp/media/upload',
                files={'file': (path.name, fh)},
                data={'purpose': purpose},
            )

    # --- 文章审核（Admin） ---
    def review_article(self, article_id: int, action: str, note: str = '') -> dict:
        payload: dict[str, Any] = {'action': action}
        if note:
            payload['note'] = note
        return self._request('POST', f'/mcp/articles/{article_id}/review', json=payload)

    # --- 平台系列（Admin / Author） ---
    def list_series(self) -> dict:
        return self._request('GET', '/mcp/series')

    # --- 文档书 / 文档（Admin） ---
    def list_docbooks(self, keyword: str = '', limit: int = 100) -> dict:
        return self._request(
            'GET', '/mcp/docbooks', params={'keyword': keyword, 'limit': limit}
        )

    def publish_docbook(self, payload: dict) -> dict:
        return self._request('POST', '/mcp/docbooks', json=payload)

    def update_docbook(self, docbook_id: int, payload: dict) -> dict:
        return self._request('PUT', f'/mcp/docbooks/{docbook_id}', json=payload)

    def list_docs(self, docbook_id: int, keyword: str = '', limit: int = 100) -> dict:
        return self._request(
            'GET', f'/mcp/docbooks/{docbook_id}/docs',
            params={'keyword': keyword, 'limit': limit},
        )

    def publish_doc(self, payload: dict) -> dict:
        return self._request('POST', '/mcp/docs', json=payload)

    def update_doc(self, doc_id: int, payload: dict) -> dict:
        return self._request('PUT', f'/mcp/docs/{doc_id}', json=payload)
