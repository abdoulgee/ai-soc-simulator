"""local telemetry

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("exercise_alerts", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("origin", sa.String(length=20), server_default="wazuh", nullable=False)
        )
    with op.batch_alter_table("exercises", schema=None) as batch_op:
        batch_op.add_column(sa.Column("telemetry_source", sa.String(length=20), nullable=True))
    # Until now, Wazuh was the only source for real activity.
    op.execute(
        "UPDATE exercises SET telemetry_source = 'wazuh' "
        "WHERE json_extract(scenario, '$.telemetry_mode') != 'synthetic'"
    )


def downgrade() -> None:
    # Older versions would present local alerts as Wazuh telemetry.
    op.execute("DELETE FROM exercise_alerts WHERE origin != 'wazuh'")
    with op.batch_alter_table("exercises", schema=None) as batch_op:
        batch_op.drop_column("telemetry_source")
    with op.batch_alter_table("exercise_alerts", schema=None) as batch_op:
        batch_op.drop_column("origin")
