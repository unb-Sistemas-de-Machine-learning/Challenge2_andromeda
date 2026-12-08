"""Add expense/income type directly to categories.

Revision ID: a2b4c6d8e0f1
Revises: f1a2b3c4d5e6
"""

from importlib.resources import files

from alembic import op


revision = "a2b4c6d8e0f1"
down_revision = "f1a2b3c4d5e6"
branch_labels = None
depends_on = None


def upgrade():
    sql = (
        files("finapp_common")
        .joinpath("sql/add_category_type.sql")
        .read_text(encoding="utf-8")
    )

    op.get_bind().exec_driver_sql(sql)


def downgrade():
    raise RuntimeError(
        "Downgrade não automático: restaure uma versão revisada do banco."
    )
