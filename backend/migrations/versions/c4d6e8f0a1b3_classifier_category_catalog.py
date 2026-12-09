"""Align category catalog with the trained transaction classifier.

Revision ID: c4d6e8f0a1b3
Revises: 0bfee8644935
"""

from importlib.resources import files

from alembic import op


revision = "c4d6e8f0a1b3"
down_revision = "0bfee8644935"
branch_labels = None
depends_on = None


def upgrade():
    sql = (
        files("finapp_common")
        .joinpath("sql/classifier_category_catalog_v1.sql")
        .read_text(encoding="utf-8")
    )

    op.get_bind().exec_driver_sql(sql)


def downgrade():
    raise RuntimeError(
        "Downgrade não automático: restaure uma versão revisada do banco."
    )
