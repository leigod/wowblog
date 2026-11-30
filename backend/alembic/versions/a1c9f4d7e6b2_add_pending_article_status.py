"""add pending article status

Revision ID: a1c9f4d7e6b2
Revises: e4b1c7a9f2d8
Create Date: 2026-11-30

文章审核流程新增 pending（待审核发布）状态：
- 审核开启时作者提交发布落 pending，Admin/Editor 放行后才改 published
- 草稿保持 draft，不再用草稿代替待审核状态
"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'a1c9f4d7e6b2'
down_revision: Union[str, Sequence[str], None] = 'e4b1c7a9f2d8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 全量 SQL 中该列为 MySQL ENUM；扩枚举是原地、非破坏性变更。
    op.execute(
        "ALTER TABLE wb_articles "
        "MODIFY COLUMN status ENUM('draft','pending','published','scheduled','deleted') "
        "NOT NULL COMMENT '状态：draft=草稿, pending=待审核发布, published=已发布, scheduled=定时, deleted=已删除'"
    )


def downgrade() -> None:
    # 回退前把待审核文章归为草稿，避免 ENUM 收缩时数据被清空/报错。
    op.execute("UPDATE wb_articles SET status = 'draft' WHERE status = 'pending'")
    op.execute(
        "ALTER TABLE wb_articles "
        "MODIFY COLUMN status ENUM('draft','published','scheduled','deleted') "
        "NOT NULL COMMENT '状态'"
    )
