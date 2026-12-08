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
    op.add_column("audit_logs", sa.Column("target", sa.String(length=200), nullable=True))


def downgrade():
    op.drop_column("audit_logs", "target")
