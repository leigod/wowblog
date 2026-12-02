"""
操作审计中间件

自动记录（零侵入业务代码）：
  1. /api/admin/* 下的写操作（POST/PUT/PATCH/DELETE）——Admin/Editor 的后台数据变更
  2. /api/mcp/* 下的写操作——本地 Agent 经 API 令牌发起的 Open API 调用
  3. 登录/登出（/api/login、/api/auth/login、/api/auth/logout）
  4. OAuth 回调登录（/api/auth/callback/{provider}），从响应 Cookie 取真实用户名

不记录页面浏览（GET），只记"改"——与云平台操作审计（阿里云 ActionTrail 等）惯例一致。
登录类端点例外：失败尝试也记录，是安全审计重点。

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

    detail = _sanitize(body) if body is not None else None
    if token_kind and isinstance(detail, dict):
        detail['_auth_via'] = token_kind
    detail_json = json.dumps(detail, ensure_ascii=False) if detail is not None else None
    if detail_json and len(detail_json) > _DETAIL_MAX_CHARS:
        detail_json = detail_json[:_DETAIL_MAX_CHARS] + '...(truncated)'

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
    if not (auth_action or is_oauth or is_admin_write or is_mcp_write):
        return await call_next(request)

    # 预读 body（Starlette Request 会缓存 _body，后续路由仍可正常读取）
    detail_raw = await request.body()
    response = await call_next(request)

    if auth_action:
        action = auth_action
    elif is_oauth:
        action = f'oauth:{path[len(_OAUTH_CALLBACK_PREFIX):].strip("/")}'
    else:
        action = f'{method}:{path}'  # /api/admin/* 与 /api/mcp/* 写操作
    try:
        await _record(request, response, detail_raw, action)
    except Exception as e:
        # 审计写入失败绝不影响主请求
        logger.warning('admin audit log write failed (%s %s): %s', method, path, e)
    return response
