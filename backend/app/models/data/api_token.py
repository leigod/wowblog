"""API 令牌数据模型（供本地 Agent / MCP 访问）。

与登录 JWT 两套凭证并存、互不干扰：
- 库里只存 token_hash（SHA-256），明文仅创建时返回一次；
- scopes 为 JSON 数组字符串，服务端按角色收敛可分配范围；
- token:manage 不作为可授予 scope，管理接口只认登录 JWT。
"""
from sqlalchemy import Column, Integer, String, Text
from app.database import Base
from datetime import datetime


def _now() -> int:
    return int(datetime.now().timestamp())


class ApiToken(Base):
    __tablename__ = 'wb_api_tokens'

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, index=True, nullable=False, comment='归属用户ID')
    name = Column(String(100), nullable=False, comment='令牌名称（用户自定义）')
    token_hash = Column(String(64), nullable=False, unique=True, comment='令牌明文 SHA-256 十六进制')
    prefix = Column(String(16), nullable=False, comment='明文前缀（wblive_xxxx），仅用于列表识别')
    scopes = Column(Text, nullable=False, comment='权限范围 JSON 数组字符串')
    revoked = Column(Integer, nullable=False, default=0, comment='是否吊销：1=吊销 0=有效')
    expires_at = Column(Integer, nullable=True, comment='过期时间戳（秒），NULL=永不过期')
    last_used_at = Column(Integer, nullable=True, comment='最后使用时间戳（秒）')
    createtime = Column(Integer, nullable=False, default=_now, comment='创建时间戳（秒）')
