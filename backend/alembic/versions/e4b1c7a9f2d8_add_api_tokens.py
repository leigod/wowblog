"""add API tokens for MCP access

Revision ID: e4b1c7a9f2d8
Revises: b3d7f1a5c8e2
Create Date: 2026-11-29 09:10:00.000000

为本地 Agent / MCP 新增独立 API 令牌表。令牌与登录 JWT 两套并存：
- 库里只存 SHA-256 哈希，明文仅创建时返回一次；
- scope 以 JSON 数组存字符串，服务端按角色收敛可分配范围；
- token:manage 不作为可授予 scope，令牌管理接口只认登录 JWT。
幂等：表已存在则跳过，便于生产库重复执行 upgrade。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e4b1c7a9f2d8'
down_revision: Union[str, Sequence[str], None] = 'b3d7f1a5c8e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'wb_api_tokens'


def _table_exists(bind) -> bool:
    return TABLE in sa.inspect(bind).get_table_names()


def upgrade() -> None:
    bind = op.get_bind()
    if _table_exists(bind):
        return
    op.create_table(
        TABLE,
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True, comment='主键'),
        sa.Column('user_id', sa.Integer(), nullable=False, comment='归属用户ID'),
        sa.Column('name', sa.String(length=100), nullable=False, comment='令牌名称（用户自定义，便于识别）'),
        sa.Column('token_hash', sa.String(length=64), nullable=False, comment='令牌明文 SHA-256 十六进制，唯一'),
        sa.Column('prefix', sa.String(length=16), nullable=False, comment='明文前缀（wblive_xxxx），仅用于列表识别'),
        sa.Column('scopes', sa.Text(), nullable=False, comment='权限范围 JSON 数组字符串'),
        sa.Column('revoked', sa.Integer(), nullable=False, server_default='0', comment='是否吊销：1=吊销 0=有效'),
        sa.Column('expires_at', sa.Integer(), nullable=True, comment='过期时间戳（秒），NULL=永不过期'),
        sa.Column('last_used_at', sa.Integer(), nullable=True, comment='最后使用时间戳（秒）'),
        sa.Column('createtime', sa.Integer(), nullable=False, comment='创建时间戳（秒）'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_hash', name='uq_api_token_hash'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
    )
    op.create_index('ix_api_token_user_id', TABLE, ['user_id'], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    if not _table_exists(bind):
        return
    op.drop_index('ix_api_token_user_id', table_name=TABLE)
    op.drop_table(TABLE)
