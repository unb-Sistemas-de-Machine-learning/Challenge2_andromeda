"""Exercise the real HTTP upload, Airflow DAG and Silver event with fictional data.

Leaves a synthetic test user/import available for inspection in the local stack.
"""

import json
import secrets
import time
from pathlib import Path
from uuid import uuid4

import httpx
from finapp_common.contracts import SILVER_DATASET_URI
from finapp_common.storage import s3_client
from sqlalchemy import URL, create_engine, text
from verify_integration import configure


def main():
    values = configure()
    api = f"http://localhost:{values.get('BACKEND_PORT', '8000')}"
    airflow = f"http://localhost:{values.get('AIRFLOW_PORT', '8080')}/api/v1"
    auth = (values["AIRFLOW_API_USERNAME"], values["AIRFLOW_API_PASSWORD"])
    payload = {
        "email": f"pipeline-test-{uuid4().hex}@example.com",
        "password": secrets.token_hex(16),
    }
    content = (
        b"Data;Descricao;Valor\n04/12/2026;Compra ficticia;-12,34\n05/12/2026;Pix ficticio;20,00\n"
    )
    with httpx.Client(base_url=api, timeout=20) as client:
        client.post("/auth/register", json=payload).raise_for_status()
        login = client.post("/auth/login", json=payload)
        login.raise_for_status()
        uid = login.json()["user_id"]
        upload = client.post(
            "/imports",
            files={"arquivo": ("ficticio.csv", content)},
            data={"account_key": "teste-pipeline"},
        )
        upload.raise_for_status()
        assert upload.status_code == 202
        iid = upload.json()["import_id"]
        print(f"Synthetic upload accepted; dispatch={upload.json()['dispatch']}", flush=True)
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            status = client.get(f"/imports/{iid}")
            status.raise_for_status()
            record = status.json()
            if record["status"] == "silver_ready":
                break
            if record["status"] in {"failed", "rejected"}:
                raise RuntimeError(f"Pipeline failed with code {record['error_code']}")
            time.sleep(3)
        else:
            raise RuntimeError("Silver was not ready within five minutes. Check the scheduler.")
        rows = client.get(f"/imports/{iid}/transactions").json()
        assert len(rows) == 2 and all(row["categoria"] is None for row in rows)
        assert {row["valor"] for row in rows} == {"-12.34", "20.00"}
        assert record["rows_inserted"] == 2 and record["rows_duplicate"] == 0
        repeated = client.post(
            "/imports",
            files={"arquivo": ("ficticio.csv", content)},
            data={"account_key": "teste-pipeline"},
        )
        assert repeated.status_code == 200 and repeated.json()["import_id"] == iid

    db_url = URL.create(
        "postgresql+psycopg",
        username=values["POSTGRES_USER"],
        password=values["POSTGRES_PASSWORD"],
        host="127.0.0.1",
        port=int(values.get("POSTGRES_PORT", "5432")),
        database=values["POSTGRES_DB"],
    )
    engine = create_engine(db_url)
    with engine.connect() as conn:
        key = conn.execute(
            text("SELECT bronze_key FROM ops.imports WHERE import_id=:id"), {"id": iid}
        ).scalar_one()
        assert (
            conn.execute(
                text(
                    "SELECT COUNT(*) FROM gold.transaction_category g JOIN silver.transactions t USING(transaction_id) WHERE t.user_id=:id"
                ),
                {"id": uid},
            ).scalar_one()
            == 0
        )
    engine.dispose()
    body = s3_client().get_object(Bucket="bronze", Key=key)["Body"]
    try:
        assert body.read() == content
    finally:
        body.close()

    metadata = create_engine(db_url.set(database="airflow"))
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            with metadata.connect() as conn:
                found = conn.execute(
                    text("""SELECT e.extra FROM dataset_event e
                    JOIN dataset d ON d.id=e.dataset_id
                    WHERE d.uri=:uri AND e.extra->>'import_id'=:id"""),
                    {"uri": SILVER_DATASET_URI, "id": iid},
                ).scalar()
            if found:
                assert found["contract_version"] == 1
                break
            time.sleep(3)
        else:
            raise RuntimeError("Silver committed, but no Airflow dataset event was found.")
    finally:
        metadata.dispose()
    errors = httpx.get(f"{airflow}/importErrors", auth=auth, timeout=20)
    errors.raise_for_status()
    assert errors.json()["total_entries"] == 0, "Airflow has DAG import errors."
    result = {
        "import_id": iid,
        "transactions": len(rows),
        "bronze_bytes_preserved": True,
        "silver_ready": True,
        "dataset_event": True,
        "categories_null": True,
    }
    output = Path(__file__).resolve().parents[1] / "artifacts"
    output.mkdir(exist_ok=True)
    (output / "pipeline-verification.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
