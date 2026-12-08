"""audit_logs 增加操作对象列

Revision ID: 0002_audit_target
Revises: 0001_initial
Create Date: 2026-12-08
"""
import sqlalchemy as sa
from alembic import op

revision = "0002_audit_target"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    # 0001 的 create_all 会按当前模型建表，新库可能已带 target 列；老库没有则补列。
    inspector = sa.inspect(op.get_bind())
    columns = {item["name"] for item in inspector.get_columns("audit_logs")}
    if "target" not in columns:
        op.add_column("audit_logs", sa.Column("target", sa.String(length=200), nullable=True))


def downgrade():
    inspector = sa.inspect(op.get_bind())
    columns = {item["name"] for item in inspector.get_columns("audit_logs")}
    if "target" in columns:
        op.drop_column("audit_logs", "target")
