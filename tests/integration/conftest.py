
import importlib.util
import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]


def apply_backend_migration(conn, filename: str) -> None:
    """Executa o upgrade() de uma migration Alembic na conexão informada."""

    migration_path = ROOT / "backend/migrations/versions" / filename
    module_name = f"finapp_test_migration_{migration_path.stem}"

    spec = importlib.util.spec_from_file_location(
        module_name,
        migration_path,
    )

    if spec is None or spec.loader is None:
        raise RuntimeError(f"Não foi possível carregar a migration: {filename}")

    migration_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration_module)

    context = MigrationContext.configure(conn)

    with Operations.context(context):
        migration_module.upgrade()


@pytest.fixture
def stack():
    admin_url = os.getenv("TEST_ADMIN_URL")

    if not admin_url:
        pytest.skip("TEST_ADMIN_URL and test S3 credentials are required.")

    url = make_url(admin_url)

    if url.get_backend_name() != "postgresql":
        pytest.fail("Integration tests require PostgreSQL.")

    admin = create_engine(url, isolation_level="AUTOCOMMIT")

    name = "finapp_test_" + uuid4().hex

    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))

    owner = create_engine(url.set(database=name))

    backend = create_engine(
        url.set(
            database=name,
            username="backend_app",
            password=os.environ["TEST_BACKEND_PASSWORD"],
        )
    )

    pipeline = create_engine(
        url.set(
            database=name,
            username="pipeline",
            password=os.environ["TEST_PIPELINE_PASSWORD"],
        )
    )

    from finapp_common.storage import s3_client

    storage = s3_client()

    with owner.begin() as conn:
        # 1. Schemas e estrutura inicial.
        conn.exec_driver_sql(
            """
            CREATE SCHEMA ops;
            CREATE SCHEMA silver;
            CREATE SCHEMA gold;

            GRANT USAGE ON SCHEMA ops, silver, gold
            TO backend_app, pipeline;
            """
        )

        conn.exec_driver_sql(
            (ROOT / "docker/postgres/init/02-tables.sql").read_text(
                encoding="utf-8"
            )
        )

        # 2. Permissões iniciais.
        conn.exec_driver_sql(
            """
            GRANT SELECT, INSERT, UPDATE, DELETE
            ON ALL TABLES IN SCHEMA ops TO backend_app;

            GRANT SELECT
            ON ALL TABLES IN SCHEMA silver, gold TO backend_app;

            GRANT SELECT
            ON ALL TABLES IN SCHEMA ops TO pipeline;

            GRANT SELECT, INSERT, UPDATE, DELETE
            ON ALL TABLES IN SCHEMA silver, gold TO pipeline;

            GRANT USAGE, SELECT
            ON ALL SEQUENCES IN SCHEMA ops, gold TO backend_app, pipeline;
            """
        )

        # 3. Estrutura Bronze/Silver.
        migration = (
            ROOT / "shared/finapp_common/sql/bronze_silver_v1.sql"
        ).read_text(encoding="utf-8")

        conn.exec_driver_sql(migration)
        conn.exec_driver_sql(migration)

        # 4. Catálogo de categorias.
        catalog = (
            ROOT / "shared/finapp_common/sql/category_catalog_v1.sql"
        ).read_text(encoding="utf-8")

        conn.exec_driver_sql(catalog)

        # 5. Demais migrations compartilhadas.
        migrations = [
            "domain_model_v2.sql",
            "remove_movement_types_v2.sql",
            "add_category_type.sql",
            "simplify_transaction_counterparties.sql",
            "add_method_description_to_silver.sql",
            "profile_and_gold_keys_v1.sql",
        ]

        for filename in migrations:
            migration_sql = (
                ROOT / "shared/finapp_common/sql" / filename
            ).read_text(encoding="utf-8")

            conn.exec_driver_sql(migration_sql)

        # 5b. Simula códigos históricos existentes antes da nova migration.
        conn.exec_driver_sql("""
            INSERT INTO ops.categories (
                code, name, description, display_order, is_active, category_type
            )
            VALUES
                (
                    'CASA_UTILIDADES',
                    'Casa e utilidades',
                    'Categoria histórica.',
                    90, TRUE, 'EXPENSE'
                ),
                (
                    'LAZER_CULTURA',
                    'Lazer e cultura',
                    'Categoria histórica.',
                    91, TRUE, 'EXPENSE'
                ),
                (
                    'VIAGENS',
                    'Viagens',
                    'Categoria histórica.',
                    92, TRUE, 'EXPENSE'
                )
            ON CONFLICT (code) DO UPDATE
            SET is_active = TRUE;
        """)

        # 6. Migrations Alembic de alertas.
        # A primeira cria ops.alerts.
        # A segunda adiciona a integridade entre alerts e alert_state.
        alert_migrations = [
            "1a2b3c4d5e6f_create_financial_alerts.py",
            "c3272dc70d80_enforce_alert_state_ownership.py",
            "e8f1a2b3c4d5_align_category_catalog.py",
        ]

        for filename in alert_migrations:
            apply_backend_migration(conn, filename)

        # 7. A tabela alerts foi criada depois das permissões iniciais.
        conn.exec_driver_sql(
            """
            GRANT SELECT, INSERT, UPDATE, DELETE
            ON TABLE ops.alerts TO backend_app;
            """
        )

        # 8. A migration remove e recria esta view.
        conn.exec_driver_sql(
            """
            GRANT SELECT
            ON gold.transaction_category_current TO backend_app, pipeline;
            """
        )

    # Usuários criados pela fixture para os testes.
    user_ids = []

    def user():
        value = uuid4()
        user_ids.append(value)

        with owner.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO ops.users(
                        user_id,
                        email,
                        password_hash
                    )
                    VALUES (
                        :id,
                        :email,
                        'unused'
                    )
                    """
                ),
                {
                    "id": value,
                    "email": f"{value}@example.com",
                },
            )

        return value

    yield {
        "owner": owner,
        "backend": backend,
        "pipeline": pipeline,
        "storage": storage,
        "user": user,
    }

    # Encerramento dos engines e remoção do banco temporário.
    for engine in (owner, backend, pipeline):
        engine.dispose()

    with admin.connect() as conn:
        conn.execute(
            text(f'DROP DATABASE "{name}" WITH (FORCE)')
        )

    admin.dispose()

    # Remove somente objetos dos usuários criados por esta fixture.
    for uid in user_ids:
        for bucket in ("bronze", "quarantine"):
            objects = storage.list_objects_v2(
                Bucket=bucket,
                Prefix=f"{uid}/",
            ).get("Contents", [])

            if objects:
                storage.delete_objects(
                    Bucket=bucket,
                    Delete={
                        "Objects": [
                            {"Key": obj["Key"]}
                            for obj in objects
                        ]
                    },
                )


@pytest.fixture
def api(stack, monkeypatch):
    from app.api.dependencies import get_current_user, get_db
    from app.main import app
    from app.models.ops import User
    from fastapi.testclient import TestClient

    uid = stack["user"]()

    def db():
        with Session(stack["backend"]) as session:
            yield session

    app.dependency_overrides[get_db] = db
    app.dependency_overrides[get_current_user] = (
        lambda: User(user_id=uid)
    )

    monkeypatch.setattr(
        "app.api.routes.imports.dispatch_to_airflow",
        lambda *args: False,
    )

    with TestClient(app) as client:
        yield client, uid

    app.dependency_overrides.clear()
