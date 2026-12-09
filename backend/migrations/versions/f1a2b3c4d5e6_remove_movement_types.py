"""Remove movement types from the domain model.

Revision ID: f1a2b3c4d5e6
Revises: e7f9a1b3c5d7
"""

from importlib.resources import files

from alembic import op


revision = "f1a2b3c4d5e6"
down_revision = "e7f9a1b3c5d7"
branch_labels = None
depends_on = None


def upgrade():
    sql = (
        files("finapp_common")
        .joinpath("sql/remove_movement_types_v2.sql")
        .read_text(encoding="utf-8")
    )

    op.get_bind().exec_driver_sql(sql)


def downgrade():
    raise RuntimeError(
        "Downgrade não automático: restaure uma versão revisada do banco."
    )
