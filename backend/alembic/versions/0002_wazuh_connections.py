"""wazuh connections

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "wazuh_connections",
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("host", sa.String(length=253), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=128), nullable=False),
        sa.Column("tls_mode", sa.String(length=20), nullable=False),
        sa.Column("certificate_pem", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(), nullable=True),
        sa.Column("last_success_at", sa.DateTime(), nullable=True),
        sa.Column("last_error_code", sa.String(length=50), nullable=True),
        sa.Column("last_message", sa.String(length=500), nullable=True),
        sa.Column("detected_version", sa.String(length=50), nullable=True),
        sa.PrimaryKeyConstraint("kind", name=op.f("pk_wazuh_connections")),
    )


def downgrade() -> None:
    op.drop_table("wazuh_connections")
