
"""Enforce alert state ownership.

Revision ID: c3272dc70d80
Revises: d405b043a16f
"""

from typing import Sequence, Union

from alembic import op

revision: str = "c3272dc70d80"
down_revision: Union[str, Sequence[str], None] = "d405b043a16f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Permite que alert_state referencie o alerta e seu respectivo usuário.
    op.create_unique_constraint(
        "uq_alerts_id_user",
        "alerts",
        ["alert_id", "user_id"],
        schema="ops",
    )

    op.create_foreign_key(
        "fk_alert_state_alert_user",
        "alert_state",
        "alerts",
        ["alert_id", "user_id"],
        ["alert_id", "user_id"],
        source_schema="ops",
        referent_schema="ops",
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_alert_state_alert_user",
        "alert_state",
        schema="ops",
        type_="foreignkey",
    )

    op.drop_constraint(
        "uq_alerts_id_user",
        "alerts",
        schema="ops",
        type_="unique",
    )
