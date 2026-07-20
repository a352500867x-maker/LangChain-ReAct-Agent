"""Add document source metadata.

Revision ID: 20260720_02
Revises: 20260720_01
"""

import sqlalchemy as sa
from alembic import op

revision = "20260720_02"
down_revision = "20260720_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_documents",
        sa.Column("source", sa.String(length=80), nullable=False, server_default="admin_upload"),
    )
    op.add_column(
        "knowledge_documents",
        sa.Column("content_type", sa.String(length=120), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("knowledge_documents", "content_type")
    op.drop_column("knowledge_documents", "source")
