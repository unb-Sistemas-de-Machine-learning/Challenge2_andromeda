"""Create operational financial alerts."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "1a2b3c4d5e6f"
down_revision = "0bfee8644935"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "alerts",
        sa.Column(
            "alert_id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("ops.users.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("fingerprint", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("level", sa.Text(), nullable=False),
        sa.Column("occurred_at", sa.Date(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("evidence", postgresql.JSONB(), nullable=False),
        sa.Column("transaction_ids", postgresql.JSONB(), nullable=False),
        sa.Column("method", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "type IN ('compra-incomum', 'duplicidade', 'mudanca-habito')",
            name="alerts_type_check",
        ),
        sa.CheckConstraint(
            "level IN ('atencao', 'verificar', 'informativo')",
            name="alerts_level_check",
        ),
        sa.UniqueConstraint(
            "user_id",
            "fingerprint",
            name="uq_alerts_user_fingerprint",
        ),
        schema="ops",
    )

    op.create_index(
        "idx_alerts_user_occurred",
        "alerts",
        ["user_id", sa.text("occurred_at DESC")],
        schema="ops",
    )


def downgrade():
    op.drop_index(
        "idx_alerts_user_occurred",
        table_name="alerts",
        schema="ops",
    )
    op.drop_table("alerts", schema="ops")