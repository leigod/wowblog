"""API 令牌管理接口的 Pydantic schema。"""
from pydantic import BaseModel, Field
from typing import Optional, List

from app.utils.api_token import ALL_SCOPES


class TokenCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description='令牌名称')
    scopes: List[str] = Field(..., description='权限范围列表')
    expires_in_days: Optional[int] = Field(
        None, ge=1, le=3650, description='有效期天数，不传表示永不过期'
    )
    # 仅 Admin 可指定为其他用户创建；非 Admin 传入会被忽略并强制为本人
    user_id: Optional[int] = Field(None, description='归属用户ID（仅 Admin 可指定）')


class TokenUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100, description='令牌名称')
    scopes: Optional[List[str]] = Field(None, description='权限范围列表')


class TokenItem(BaseModel):
    id: int
    name: str
    prefix: str
    scopes: List[str]
    revoked: int
    expires_at: Optional[int] = None
    last_used_at: Optional[int] = None
    createtime: int
    owner_id: Optional[int] = None
    owner_username: Optional[str] = None
    expired: bool = False

    model_config = {'from_attributes': True}


class TokenCreatedResponse(BaseModel):
    """创建成功时返回，token 明文仅此一次。"""
    token: str
    item: TokenItem


class TokenListResponse(BaseModel):
    items: List[TokenItem]
    total: int
