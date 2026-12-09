from logging.config import fileConfig
import os
import sys
from pathlib import Path

from alembic import context
from sqlalchemy import URL, create_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base
import app.models

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Conexão exclusiva para executar migrations
migration_url = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("MIGRATION_DB_USER"),
    password=os.getenv("MIGRATION_DB_PASSWORD"),
    host=os.getenv("DB_HOST", "db"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME", "finapp"),
)

if not migration_url.username or not migration_url.password:
    raise RuntimeError("Credenciais de migração não configuradas.")

migration_engine = create_engine(
    migration_url,
    pool_pre_ping=True,
)

target_metadata = Base.metadata

TARGET_SCHEMAS = {"ops", "silver", "gold"}


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name in TARGET_SCHEMAS

    return True


def run_migrations_offline():
    context.configure(
        url=migration_url.render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_schemas=True,
        include_name=include_name,
        version_table_schema="ops",
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    with migration_engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_schemas=True,
            include_name=include_name,
            version_table_schema="ops",
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
