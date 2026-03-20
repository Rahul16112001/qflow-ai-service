"""initial_schema

Revision ID: dca4622d7f2c
Revises: 
Create Date: 2026-02-25 11:16:41.841666

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'dca4622d7f2c'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "contexts",
        sa.Column("storage_key", sa.Text, nullable=False, primary_key=True),
        sa.Column("context_json", sa.Text, nullable=False),
        sa.Column("updated_at", sa.Float, nullable=False),
    )

    op.create_table(
        "execution_audit",
        sa.Column("audit_id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Text, nullable=False),
        sa.Column("user_id", sa.Text, nullable=False),
        sa.Column("storage_key", sa.Text, nullable=False),
        sa.Column("execution_id", sa.Text, nullable=True),
        sa.Column("event_type", sa.Text, nullable=False),
        sa.Column("from_value", sa.Text, nullable=True),
        sa.Column("to_value", sa.Text, nullable=True),
        sa.Column("timestamp", sa.Float, nullable=False),
    )

    op.create_table(
        "idempotency_keys",
        sa.Column("key", sa.Text, nullable=False),
        sa.Column("tenant_id", sa.Text, nullable=False),
        sa.Column("fingerprint", sa.Text, nullable=False),
        sa.Column("status_code", sa.Integer, nullable=False),
        sa.Column("response_body", sa.Text, nullable=False),
        sa.Column("created_at", sa.Float, nullable=False),
        sa.PrimaryKeyConstraint("key", "tenant_id"),
    )

    op.create_table(
        "rate_limits",
        sa.Column("tenant_id", sa.Text, nullable=False),
        sa.Column("user_id", sa.Text, nullable=False),
        sa.Column("window_start", sa.Integer, nullable=False),
        sa.Column("request_count", sa.Integer, nullable=False),
        sa.PrimaryKeyConstraint("tenant_id", "user_id", "window_start"),
    )

    op.create_table(
        "tenants",
        sa.Column("tenant_id", sa.Text, primary_key=True),
        sa.Column("is_active", sa.Integer, nullable=False, server_default="1"),
        sa.Column("max_requests_per_minute", sa.Integer, nullable=False),
        sa.Column("allowed_domains", sa.Text, nullable=False),
        sa.Column("created_at", sa.Float, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("tenants")
    op.drop_table("rate_limits")
    op.drop_table("idempotency_keys")
    op.drop_table("execution_audit")
    op.drop_table("contexts")