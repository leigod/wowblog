"""
操作审计中间件

自动记录（零侵入业务代码）：
  1. /api/admin/* 下的写操作（POST/PUT/PATCH/DELETE）——Admin/Editor 的后台数据变更
  2. /api/mcp/* 下的写操作——本地 Agent 经 API 令牌发起的 Open API 调用
  3. Blog 工作台的文章内容写操作——普通用户在自己工作台的增删改与状态变更
  4. 网页端文档书/文档的内容写操作——不记评论等互动
  5. 登录/登出（/api/login、/api/auth/login、/api/auth/logout）
  6. OAuth 回调登录（/api/auth/callback/{provider}），从响应 Cookie 取真实用户名
  7. 管理后台 / MCP / 工作台的读操作（GET 及列表类 POST 查询），action 形如 GET:/api/...
     公开浏览类接口（文章详情/列表/标签等）调用频繁，不入库

日志页自身的 GET 不记（避免"看日志产生日志"）。登录失败尝试也记录，是安全审计重点。
点赞、收藏、关注、评论等高频互动的写操作仍不记，避免日志表被用户行为淹没。

身份识别：
  - 登录 JWT（Bearer eyJ...）：解出 sub → 查用户拿 user_id/role
  - API 令牌（Bearer wblive_...）：按 hash 查 ApiToken → 归属用户
  - 登录表单 multipart：从原始 body 正则取 username
  - OAuth 回调：从 Set-Cookie 的 oauth_token 解 JWT

设计要点：
  - 请求体中的敏感字段（password/secret/token/private_key 等）脱敏为 ***
  - 日志写入失败只 warning 不抛出，绝不影响主请求
  - multipart 文件上传不存原始 body（存字节数说明），避免二进制乱码入库
  - detail 超长截断（文章正文可能很大），避免日志表单条膨胀
"""
import json
import logging
import re
import time
from typing import Any, Optional, Tuple
from urllib.parse import parse_qs

import jwt as pyjwt
from starlette.requests import Request
from sqlalchemy import select

from app.dependencies.authentication import SECRET_KEY, ALGORITHM
from app.database import AsyncSessionLocal
import app.models.data.users as models_users
import app.models.data.api_token as models_api_token
import app.models.data.admin_log as models_admin_log
from app.utils.api_token import hash_token

logger = logging.getLogger(__name__)

# 需要记录的认证端点 (path, method) -> action 名
_AUTH_ENDPOINTS = {
    ('/api/login', 'POST'): 'login',
    ('/api/auth/login', 'POST'): 'login',
    ('/api/auth/logout', 'POST'): 'logout',
}

_WRITE_METHODS = ('POST', 'PUT', 'PATCH', 'DELETE')
_OAUTH_CALLBACK_PREFIX = '/api/auth/callback/'
_DETAIL_MAX_CHARS = 8000

# Blog 工作台文章内容写操作：精确路径 + 带资源 id 的前缀路径
_BLOG_EXACT_ACTIONS = {
    ('/api/blog/articles/create', 'POST'): 'blog:create_article',
}
_BLOG_PREFIX_ACTIONS = (
    ('/api/blog/articles/update/', 'POST', 'blog:update_article'),
    ('/api/blog/articles/delete/', 'DELETE', 'blog:delete_article'),
    ('/api/blog/articles/update_status/', 'POST', 'blog:update_article_status'),
    ('/api/blog/articles/update_blog_meta/', 'POST', 'blog:update_blog_meta'),
)

# 网页端文档书/文档内容写操作（MCP 侧另由 /api/mcp/* 规则记录）
_DOC_EXACT_ACTIONS = {
    ('/api/docbooks', 'POST'): 'doc:create_docbook',
    ('/api/docs', 'POST'): 'doc:create_doc',
}
_DOC_PREFIX_ACTIONS = (
    ('/api/docbooks/', 'PUT', 'doc:update_docbook'),
    ('/api/docbooks/', 'DELETE', 'doc:delete_docbook'),
    ('/api/docs/', 'PUT', 'doc:update_doc'),
    ('/api/docs/', 'DELETE', 'doc:delete_doc'),
    ('/api/docs/', 'POST', 'doc:move_doc'),
)


def _content_write_action(path: str, method: str) -> Optional[str]:
    """返回内容写操作的 action 名；非内容写操作返回 None。"""
    method = method.upper()
    exact = _BLOG_EXACT_ACTIONS.get((path, method)) or _DOC_EXACT_ACTIONS.get((path, method))
    if exact:
        return exact
    for prefix, allowed_method, action in _BLOG_PREFIX_ACTIONS:
        if method == allowed_method and path.startswith(prefix):
            return action
    # /api/docs/{id}/comments 虽是 POST，但属于互动，不记
    if path.startswith('/api/docs/') and path.endswith('/comments'):
        return None
    for prefix, allowed_method, action in _DOC_PREFIX_ACTIONS:
        if method == allowed_method and path.startswith(prefix):
            return action
    return None


# API 读操作白名单：只记 admin 管理后台 / MCP / Creator 工作台 / Blog 工作台的读操作。
# 公开浏览接口（文章详情、列表、标签、导航、用户态接口等）调用频繁，不入库，
# 避免日志表被"看页面"刷爆，同时减少审计写入对连接池的压力。
_API_READ_ALLOW_PREFIXES = (
    '/api/admin/',    # 管理后台
    '/api/mcp/',      # MCP Open API
    '/api/creator/',  # 个人博客工作台
)
_API_READ_EXCLUDE_PREFIXES = ('/api/admin/logs/',)  # 看日志不产生日志
_BLOG_WORKSPACE_READ_PREFIXES = (
    '/api/blog/articles/mydetail/',  # 工作台读取自己的文章
    '/api/blog/articles/stat',       # 工作台统计（含 statistics）
)
_POST_READ_PATHS = {
    '/api/blog/articles/list',        # 工作台文章列表
    '/api/blog/articles/item/tags',   # 工作台标签选项
}


def _is_api_read(path: str, method: str) -> bool:
    method = method.upper()
    if method == 'POST':
        return path in _POST_READ_PATHS
    if method != 'GET' or not path.startswith('/api/'):
        return False
    if any(path.startswith(p) for p in _API_READ_EXCLUDE_PREFIXES):
        return False
    if any(path.startswith(p) for p in _API_READ_ALLOW_PREFIXES):
        return True
    return any(path.startswith(p) for p in _BLOG_WORKSPACE_READ_PREFIXES)

# 请求体中需要脱敏的字段名（小写比较）
_SENSITIVE_KEYS = {
    'password', 'old_password', 'new_password', 'confirm_password',
    'secret', 'client_secret', 'token', 'access_token', 'refresh_token',
    'private_key', 'authorization',
}


def _sanitize(obj: Any) -> Any:
    """递归脱敏：把敏感键的值替换为 ***。"""
    if isinstance(obj, dict):
        return {
            k: ('***' if str(k).lower() in _SENSITIVE_KEYS else _sanitize(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_sanitize(i) for i in obj]
    return obj


def _truncate_detail(detail: Any, limit: int = _DETAIL_MAX_CHARS) -> Any:
    """按对象裁剪 detail，返回值始终可被 json.loads 解析。

    旧写法 json.dumps(...)[:8000] + '...(truncated)' 的截断点常落在字符串
    或转义序列中间，读日志页 json.loads 时抛 JSONDecodeError，整页 500。
    """
    text = json.dumps(detail, ensure_ascii=False)
    if len(text) <= limit:
        return detail
    preview = text[:max(0, limit - 256)]
    result: dict = {
        '_truncated': True,
        'original_chars': len(text),
        'preview': preview,
    }
    # 包装后可能略微超限，收敛到限额内
    while len(json.dumps(result, ensure_ascii=False)) > limit and preview:
        preview = preview[:len(preview) // 2]
        result['preview'] = preview
    return result


def _jwt_username(token: str) -> Optional[str]:
    """解 JWT 拿 sub（登录用户名）。失败返回 None。"""
    try:
        payload = pyjwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get('sub')
    except Exception:
        return None


def _username_from_body(detail_raw: bytes, content_type: str) -> Optional[str]:
    """从登录请求体里取 username，兼容 JSON / urlencoded / multipart。"""
    if not detail_raw:
        return None
    if 'application/json' in content_type:
        try:
            value = json.loads(detail_raw).get('username')
            return str(value) if value else None
        except Exception:
            return None
    if 'application/x-www-form-urlencoded' in content_type:
        try:
            values = parse_qs(detail_raw.decode('utf-8', 'ignore'))
            return (values.get('username') or [None])[0]
        except Exception:
            return None
    if 'multipart/form-data' in content_type:
        # FormData 的 username 字段：name="username"\r\n\r\nVALUE
        match = re.search(
            rb'name="username"[\s\S]{0,80}?\r\n\r\n([^\r\n]*)',
            detail_raw,
            re.IGNORECASE,
        )
        if match:
            return match.group(1).decode('utf-8', 'ignore').strip() or None
    return None


def _oauth_username(response) -> Optional[str]:
    """OAuth 回调成功后，从 Set-Cookie 的 oauth_token 解出用户名。"""
    getter = getattr(response.headers, 'getlist', None) or getattr(response.headers, 'get_list', None)
    cookies = getter('set-cookie') if getter else []
    if not cookies:
        cookie = response.headers.get('set-cookie', '')
        cookies = [cookie] if cookie else []
    for cookie in cookies:
        match = re.search(r'oauth_token=([^;,\s]+)', cookie)
        if match:
            return _jwt_username(match.group(1))
    return None


async def _record(request: Request, response, detail_raw: bytes, action: str) -> None:
    """写一条操作日志（独立 DB 会话；异常由调用方吞掉）。"""
    content_type = request.headers.get('content-type', '')
    body: Any = None
    is_binary = (
        'multipart/form-data' in content_type or 'application/octet-stream' in content_type
    )
    if detail_raw:
        if is_binary:
            # 上传等非文本 body 不入库（乱码无意义），只记说明
            body = {'_note': f'{content_type}, {len(detail_raw)} bytes'}
        else:
            try:
                body = json.loads(detail_raw)
            except Exception:
                body = {'_raw': detail_raw[:2000].decode('utf-8', 'ignore')}

    username: Optional[str] = None
    user_id: Optional[int] = None
    role: Optional[str] = None
    token_kind: Optional[str] = None  # api_token / jwt，便于审计区分来源

    auth = request.headers.get('authorization', '')
    bearer = auth[7:].strip() if auth.lower().startswith('bearer ') else ''
    if bearer.startswith('wblive_'):
        token_kind = 'api_token'
    elif bearer:
        username = _jwt_username(bearer)
        if username:
            token_kind = 'jwt'

    # OAuth 回调：成功响应 Cookie 里的 JWT
    if username is None and action.startswith('oauth:'):
        username = _oauth_username(response)
        if username:
            token_kind = 'jwt'

    # 登录类：失败尝试也要记下提交的用户名（含 multipart 表单）
    if username is None and action in ('login', 'logout'):
        username = _username_from_body(detail_raw, content_type)

    # 读操作没有 body，把 query 参数记下来（筛选条件、分页等审计时有用）
    if request.method.upper() == 'GET' and request.url.query:
        query = dict(request.query_params)
        if query:
            if body is None:
                body = {}
            if isinstance(body, dict):
                body['_query'] = query

    detail = _sanitize(body) if body is not None else None
    if token_kind and isinstance(detail, dict):
        detail['_auth_via'] = token_kind
    detail = _truncate_detail(detail) if detail is not None else None
    detail_json = json.dumps(detail, ensure_ascii=False) if detail is not None else None

    async with AsyncSessionLocal() as session:
        if bearer.startswith('wblive_'):
            row = await session.execute(
                select(models_api_token.ApiToken).where(
                    models_api_token.ApiToken.token_hash == hash_token(bearer)
                )
            )
            token_row = row.scalar_one_or_none()
            if token_row:
                urow = await session.execute(
                    select(models_users.User).where(models_users.User.id == token_row.user_id)
                )
                user = urow.scalar_one_or_none()
                if user:
                    username, user_id, role = user.username, user.id, user.role
        elif username:
            row = await session.execute(
                select(models_users.User).where(models_users.User.username == username)
            )
            user = row.scalar_one_or_none()
            if user:
                user_id, role = user.id, user.role

        session.add(models_admin_log.AdminLog(
            user_id=user_id,
            username=username,
            role=role,
            action=action,
            method=request.method.upper(),
            path=request.url.path,
            detail=detail_json,
            status_code=response.status_code,
            ip=request.client.host if request.client else None,
            user_agent=(request.headers.get('user-agent') or '')[:500],
            createtime=int(time.time()),
        ))
        await session.commit()


async def admin_audit_middleware(request: Request, call_next):
    """判定 + 记录。不满足记录条件直接放行（零开销路径）。"""
    path = request.url.path
    method = request.method.upper()

    auth_action = _AUTH_ENDPOINTS.get((path, method))
    is_oauth = path.startswith(_OAUTH_CALLBACK_PREFIX) and method in ('GET', 'POST')
    is_admin_write = path.startswith('/api/admin') and method in _WRITE_METHODS
    is_mcp_write = path.startswith('/api/mcp') and method in _WRITE_METHODS
    content_action = _content_write_action(path, method)
    is_api_read = _is_api_read(path, method)
    if not (auth_action or is_oauth or is_admin_write or is_mcp_write or content_action or is_api_read):
        return await call_next(request)

    # 预读 body（Starlette Request 会缓存 _body，后续路由仍可正常读取）
    detail_raw = await request.body()
    response = await call_next(request)

    if auth_action:
        action = auth_action
    elif is_oauth:
        action = f'oauth:{path[len(_OAUTH_CALLBACK_PREFIX):].strip("/")}'
    elif content_action:
        action = content_action  # Blog 工作台 / 网页端文档内容写操作
    else:
        action = f'{method}:{path}'  # /api/admin/* 与 /api/mcp/* 写操作、API 读操作
    try:
        await _record(request, response, detail_raw, action)
    except Exception as e:
        # 审计写入失败绝不影响主请求
        logger.warning('admin audit log write failed (%s %s): %s', method, path, e)
    return response
