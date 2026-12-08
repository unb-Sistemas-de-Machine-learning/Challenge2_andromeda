import os
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]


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
        url.set(database=name, username="backend_app", password=os.environ["TEST_BACKEND_PASSWORD"])
    )
    pipeline = create_engine(
        url.set(database=name, username="pipeline", password=os.environ["TEST_PIPELINE_PASSWORD"])
    )
    from finapp_common.storage import s3_client

    storage = s3_client()
    with owner.begin() as conn:
        conn.exec_driver_sql(
            "CREATE SCHEMA ops; CREATE SCHEMA silver; CREATE SCHEMA gold; GRANT USAGE ON SCHEMA ops,silver,gold TO backend_app,pipeline;"
        )
        conn.exec_driver_sql(
            (ROOT / "docker/postgres/init/02-tables.sql").read_text(encoding="utf-8")
        )
        conn.exec_driver_sql(
            "GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA ops TO backend_app; GRANT SELECT ON ALL TABLES IN SCHEMA silver,gold TO backend_app; GRANT SELECT ON ALL TABLES IN SCHEMA ops TO pipeline; GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA silver,gold TO pipeline; GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA ops,gold TO backend_app,pipeline;"
        )
        migration = (ROOT / "shared/finapp_common/sql/bronze_silver_v1.sql").read_text(
            encoding="utf-8"
        )
        conn.exec_driver_sql(migration)
        conn.exec_driver_sql(migration)  # A fresh DB and an existing installation share this SQL.
        catalog = (
            ROOT / "shared/finapp_common/sql/category_catalog_v1.sql"
        ).read_text(encoding="utf-8")

        conn.exec_driver_sql(catalog)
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

        # A migração remove e recria esta view; restaurar as permissões.
        conn.exec_driver_sql(
            "GRANT SELECT ON gold.transaction_category_current TO backend_app, pipeline"
        )
    user_ids = []

    def user():
        value = uuid4()
        user_ids.append(value)
        with owner.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO ops.users(user_id,email,password_hash) VALUES(:id,:email,'unused')"
                ),
                {"id": value, "email": f"{value}@example.com"},
            )
        return value

    yield {
        "owner": owner,
        "backend": backend,
        "pipeline": pipeline,
        "storage": storage,
        "user": user,
    }
    for engine in (owner, backend, pipeline):
        engine.dispose()
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
    admin.dispose()
    # Remove only objects under UUID prefixes created by this fixture.
    for uid in user_ids:
        for bucket in ("bronze", "quarantine"):
            objects = storage.list_objects_v2(Bucket=bucket, Prefix=f"{uid}/").get("Contents", [])
            if objects:
                storage.delete_objects(
                    Bucket=bucket, Delete={"Objects": [{"Key": o["Key"]} for o in objects]}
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
    app.dependency_overrides[get_current_user] = lambda: User(user_id=uid)
    monkeypatch.setattr("app.api.routes.imports.dispatch_to_airflow", lambda *args: False)
    with TestClient(app) as client:
        yield client, uid
    app.dependency_overrides.clear()
