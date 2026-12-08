"""Add method and description columns to Silver.

Revision ID: d8f2a4c6e8b0
Revises: c3d5e7f9a1b2
"""

from importlib.resources import files

from alembic import op


revision = "d8f2a4c6e8b0"
down_revision = "c3d5e7f9a1b2"
branch_labels = None
depends_on = None


def upgrade():
    sql = (
        files("finapp_common")
        .joinpath("sql/add_method_description_to_silver.sql")
        .read_text(encoding="utf-8")
    )

    op.get_bind().exec_driver_sql(sql)


def downgrade():
    raise RuntimeError(
        "Downgrade não automático: restaure uma versão revisada do banco."
    )
