"""Simplify transaction counterparties.

Revision ID: c3d5e7f9a1b2
Revises: a2b4c6d8e0f1
"""

from importlib.resources import files

from alembic import op


revision = "c3d5e7f9a1b2"
down_revision = "a2b4c6d8e0f1"
branch_labels = None
depends_on = None


def upgrade():
    sql = (
        files("finapp_common")
        .joinpath("sql/simplify_transaction_counterparties.sql")
        .read_text(encoding="utf-8")
    )
    op.get_bind().exec_driver_sql(sql)


def downgrade():
    raise RuntimeError(
        "Downgrade não automático: restaure uma versão revisada do banco."
    )
