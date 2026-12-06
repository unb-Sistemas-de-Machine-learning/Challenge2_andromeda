"""Add ingestion metadata, PDF support and the Silver consumer contract."""

from importlib.resources import files

from alembic import op

revision = "c8a7d9012e34"
down_revision = "b2166dcab3d4"
branch_labels = None
depends_on = None


def upgrade():
    sql = files("finapp_common").joinpath("sql/bronze_silver_v1.sql").read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(sql)


def downgrade():
    raise RuntimeError(
        "Downgrade would discard ingestion lineage. Restore a reviewed backup instead."
    )
