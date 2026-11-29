"""API 令牌管理路由。

安全约束（经方案确认）：
- 本路由一律用登录 JWT 鉴权（get_current_blog_owner），绝不接受 API Token；
  Agent 手里只有令牌，协议层就调不进来，杜绝"用令牌管令牌"。
- 两级权限：Admin 可见/可管所有令牌、可授全 scope；Author 仅自己的令牌、
  scope 收敛到受限集（token:manage 等高危 scope 不在 ALL_SCOPES 内）。
- 令牌明文仅创建时返回一次，库里只存 SHA-256 哈希。
"""
import time
from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies.authentication import get_current_blog_owner
from app.models.data.api_token import ApiToken
from app.models.data.users import User as UserModel
from app.models.schemas.api_token import (
    TokenCreateRequest,
    TokenUpdateRequest,
    TokenItem,
    TokenCreatedResponse,
    TokenListResponse,
)
from app.models.schemas.users import User as UserSchema
from app.models.response import ApiResponse
from app.utils.api_token import (
    generate_token,
    hash_token,
    scopes_to_json,
    json_to_scopes,
    validate_scopes,
    allowed_scopes_for,
)
from app.utils.response import success

router = APIRouter()

IS_ADMIN = lambda user: getattr(user, 'role', None) == 'Admin'


def _to_item(token: ApiToken, owner: UserSchema | None = None) -> TokenItem:
    now = int(time.time())
    expired = token.expires_at is not None and now >= token.expires_at
    return TokenItem(
        id=token.id,
        name=token.name,
        prefix=token.prefix,
        scopes=sorted(json_to_scopes(token.scopes)),
        revoked=token.revoked or 0,
        expires_at=token.expires_at,
        last_used_at=token.last_used_at,
        createtime=token.createtime,
        owner_id=getattr(owner, 'id', token.user_id),
        owner_username=getattr(owner, 'username', None),
        expired=expired,
    )


async def _get_token(
    db: AsyncSession, token_id: int
) -> ApiToken:
    result = await db.execute(select(ApiToken).where(ApiToken.id == token_id))
    token = result.scalar_one_or_none()
    if token is None:
        raise HTTPException(status_code=404, detail='令牌不存在')
    return token


def _check_ownership(token: ApiToken, current_user: UserSchema) -> None:
    if IS_ADMIN(current_user):
        return
    if token.user_id != current_user.id:
        raise HTTPException(status_code=403, detail='只能管理自己的令牌')


@router.post('/tokens', response_model=ApiResponse[TokenCreatedResponse])
async def create_token(
    data: TokenCreateRequest,
    current_user: Annotated[UserSchema, Depends(get_current_blog_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """创建令牌。明文 token 仅本次返回，请立即保存。"""
    is_admin = IS_ADMIN(current_user)

    ok, msg = validate_scopes(data.scopes, is_admin=is_admin)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    # scope 必须落在创建者角色允许的集合内（双重校验）
    allowed = allowed_scopes_for(is_admin)
    extra = set(data.scopes) - allowed
    if extra:
        raise HTTPException(
            status_code=400,
            detail=f'无权授予以下权限: {", ".join(sorted(extra))}',
        )

    # 归属用户：仅 Admin 可指定，否则强制本人
    owner_id = current_user.id
    if is_admin and data.user_id is not None:
        owner_id = data.user_id
        owner_exists = await db.execute(
            select(UserModel.id).where(UserModel.id == owner_id)
        )
        if owner_exists.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail='指定的归属用户不存在')

    plain, token_hash, prefix = generate_token()
    expires_at = None
    if data.expires_in_days:
        expires_at = int(time.time()) + data.expires_in_days * 86400

    token = ApiToken(
        user_id=owner_id,
        name=data.name.strip(),
        token_hash=token_hash,
        prefix=prefix,
        scopes=scopes_to_json(data.scopes),
        revoked=0,
        expires_at=expires_at,
        last_used_at=None,
        createtime=int(time.time()),
    )
    db.add(token)
    await db.commit()
    await db.refresh(token)

    return success(data={
        'token': plain,
        'item': _to_item(token).model_dump(),
    })


@router.get('/tokens', response_model=ApiResponse[TokenListResponse])
async def list_tokens(
    current_user: Annotated[UserSchema, Depends(get_current_blog_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """列出令牌：Admin 全部，Author 仅自己。"""
    query = select(ApiToken)
    if not IS_ADMIN(current_user):
        query = query.where(ApiToken.user_id == current_user.id)
    query = query.order_by(ApiToken.createtime.desc())

    result = await db.execute(query)
    tokens = result.scalars().all()

    items: List[TokenItem] = []
    if IS_ADMIN(current_user) and tokens:
        from app.crud.users import get_user_by_id
        for token in tokens:
            owner = await get_user_by_id(db, token.user_id)
            items.append(_to_item(token, owner))
    else:
        items = [_to_item(token, current_user) for token in tokens]

    return success(data={'items': [i.model_dump() for i in items], 'total': len(items)})


@router.put('/tokens/{token_id}', response_model=ApiResponse[TokenItem])
async def update_token(
    token_id: Annotated[int, Path(ge=1)],
    data: TokenUpdateRequest,
    current_user: Annotated[UserSchema, Depends(get_current_blog_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """修改令牌名称或 scope（不能改归属用户）。"""
    token = await _get_token(db, token_id)
    _check_ownership(token, current_user)

    is_admin = IS_ADMIN(current_user)
    if data.scopes is not None:
        ok, msg = validate_scopes(data.scopes, is_admin=is_admin)
        if not ok:
            raise HTTPException(status_code=400, detail=msg)
        allowed = allowed_scopes_for(is_admin)
        extra = set(data.scopes) - allowed
        if extra:
            raise HTTPException(
                status_code=400,
                detail=f'无权授予以下权限: {", ".join(sorted(extra))}',
            )
        token.scopes = scopes_to_json(data.scopes)
    if data.name is not None:
        token.name = data.name.strip()

    await db.commit()
    await db.refresh(token)
    return success(data=_to_item(token).model_dump())


@router.post('/tokens/{token_id}/revoke', response_model=ApiResponse[TokenItem])
async def revoke_token(
    token_id: Annotated[int, Path(ge=1)],
    current_user: Annotated[UserSchema, Depends(get_current_blog_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """吊销令牌（软删除，保留记录供审计）。"""
    token = await _get_token(db, token_id)
    _check_ownership(token, current_user)
    token.revoked = 1
    await db.commit()
    await db.refresh(token)
    return success(data=_to_item(token).model_dump())


@router.delete('/tokens/{token_id}', response_model=ApiResponse[dict])
async def delete_token(
    token_id: Annotated[int, Path(ge=1)],
    current_user: Annotated[UserSchema, Depends(get_current_blog_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """物理删除令牌记录。"""
    token = await _get_token(db, token_id)
    _check_ownership(token, current_user)
    await db.delete(token)
    await db.commit()
    return success(data={'deleted': token_id})
