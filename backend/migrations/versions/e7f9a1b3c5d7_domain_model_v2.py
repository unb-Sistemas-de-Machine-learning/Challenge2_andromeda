"""New category catalog and person counterparties.

Revision ID: e7f9a1b3c5d7
Revises: d4e6f8a0b2c4
"""

from importlib.resources import files

from alembic import op


revision = "e7f9a1b3c5d7"
down_revision = "d4e6f8a0b2c4"
branch_labels = None
depends_on = None


def upgrade():
    sql = (
        files("finapp_common")
        .joinpath("sql/domain_model_v2.sql")
        .read_text(encoding="utf-8")
    )

    op.get_bind().exec_driver_sql(sql)


def downgrade():
    raise RuntimeError(
        "Downgrade não automático: restaure uma versão revisada do banco."
    )
