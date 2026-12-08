"""检索与队列索引（扩阶段）

Revision ID: 0003_search_indexes
Revises: 0002_audit_target
Create Date: 2026-12-08
"""
import sqlalchemy as sa
from alembic import op

revision = "0003_search_indexes"
down_revision = "0002_audit_target"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_material_chunks_class_subject", "material_chunks", ["class_id", "subject"]),
    ("ix_submissions_status_created", "submissions", ["status", "created_at"]),
)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for name, table, columns in INDEXES:
        existing = {item["name"] for item in inspector.get_indexes(table)}
        if name not in existing:
            op.create_index(name, table, columns, unique=False)


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for name, table, _columns in INDEXES:
        existing = {item["name"] for item in inspector.get_indexes(table)}
        if name in existing:
            op.drop_index(name, table_name=table)
