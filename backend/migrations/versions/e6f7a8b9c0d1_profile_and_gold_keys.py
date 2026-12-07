"""Add profile assessment history and idempotent Gold model predictions."""

from importlib.resources import files

from alembic import op

revision = "e6f7a8b9c0d1"
down_revision = "d4e6f8a0b2c4"
branch_labels = None
depends_on = None


def upgrade():
    sql = files("finapp_common").joinpath("sql/profile_and_gold_keys_v1.sql").read_text(
        encoding="utf-8"
    )
    op.get_bind().exec_driver_sql(sql)


def downgrade():
    op.drop_constraint(
        "uq_gold_transaction_model_version",
        "transaction_category",
        schema="gold",
        type_="unique",
    )
    op.drop_index(
        "idx_profile_assessments_user_date",
        table_name="profile_assessments",
        schema="ops",
    )
    op.drop_table("profile_assessments", schema="ops")
