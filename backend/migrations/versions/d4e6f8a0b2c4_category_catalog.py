"""Create the FinApp category and movement-type catalogs."""

from importlib.resources import files

from alembic import op

revision = "d4e6f8a0b2c4"
down_revision = "c8a7d9012e34"
branch_labels = None
depends_on = None


def upgrade():
    sql = files("finapp_common").joinpath("sql/category_catalog_v1.sql").read_text(
        encoding="utf-8"
    )
    op.get_bind().exec_driver_sql(sql)


def downgrade():
    op.execute("DROP TABLE IF EXISTS ops.category_movement_types")
    op.execute("DROP TABLE IF EXISTS ops.categories")
    op.execute("DROP TABLE IF EXISTS ops.movement_types")
