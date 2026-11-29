"""API 令牌认证依赖（供本地 Agent / MCP 业务接口使用）。

与登录 JWT 两套并存、互不干扰：
- get_token_user：从 Authorization: Bearer <wblive_xxx> 解令牌 → 查表 → 校验
  未吊销/未过期/用户有效 → 返回 (用户, scopes, 令牌ID)。
- require_scope：依赖工厂，校验令牌是否具备指定 scope。

注意：令牌管理接口一律用 JWT（get_current_user），绝不接受 API Token；
本模块只服务于业务接口，杜绝"用令牌管令牌"。
"""
import time
from dataclasses import dataclass
from typing import Annotated, Callable

from fastapi import Depends, HTTPException, status, Request
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.data.api_token import ApiToken
from app.crud.users import get_user_by_id
from app.models.schemas.users import User as UserSchema
from app.utils.api_token import (
    hash_token,
    is_token_format,
    json_to_scopes,
)


@dataclass
class TokenPrincipal:
    """令牌鉴权后的主体：用户 + 令牌携带的 scope + 令牌ID。"""
    user: UserSchema
    scopes: set[str]
    token_id: int

    def has(self, scope: str) -> bool:
        return scope in self.scopes


def _bearer_token(request: Request) -> str:
    header = request.headers.get('Authorization', '')
    if not header.lower().startswith('bearer '):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='缺少 Bearer 令牌',
            headers={'WWW-Authenticate': 'Bearer'},
        )
    token = header[7:].strip()
    if not is_token_format(token):
        # 明确区分：业务接口只接受 wblive_ 令牌，登录 JWT 请走网页通道
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='无效的 API 令牌（本接口不接受登录 JWT）',
            headers={'WWW-Authenticate': 'Bearer'},
        )
    return token


async def get_token_user(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenPrincipal:
    """解析 API 令牌并返回主体；无效/吊销/过期/用户禁用均 401。"""
    plain = _bearer_token(request)
    token_hash = hash_token(plain)

    result = await db.execute(
        select_token_by_hash_stmt(token_hash)
    )
    token_row = result.scalar_one_or_none()
    if token_row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='API 令牌不存在',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    if token_row.revoked == 1:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='API 令牌已吊销',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    now = int(time.time())
    if token_row.expires_at is not None and now >= token_row.expires_at:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='API 令牌已过期',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    user = await get_user_by_id(db, token_row.user_id)
    if user is None or getattr(user, 'status', None) == 'block':
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='令牌归属用户不存在或已禁用',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    # 节流更新最后使用时间：每 60 秒最多写一次，避免高频调用刷库
    last = token_row.last_used_at or 0
    if now - last >= 60:
        await db.execute(
            update(ApiToken)
            .where(ApiToken.id == token_row.id)
            .values(last_used_at=now)
        )
        await db.commit()

    return TokenPrincipal(user=user, scopes=json_to_scopes(token_row.scopes), token_id=token_row.id)


def select_token_by_hash_stmt(token_hash: str):
    from sqlalchemy import select
    return select(ApiToken).where(ApiToken.token_hash == token_hash)


def require_scope(*required: str) -> Callable:
    """依赖工厂：令牌必须同时具备全部指定 scope，否则 403。"""
    async def scope_check(
        principal: Annotated[TokenPrincipal, Depends(get_token_user)],
    ) -> TokenPrincipal:
        missing = [s for s in required if s not in principal.scopes]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f'令牌缺少权限: {", ".join(missing)}',
            )
        return principal
    return scope_check
