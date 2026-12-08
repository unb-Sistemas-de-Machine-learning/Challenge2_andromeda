"""Opt-in real PDF check; the fixture creates and removes a disposable database."""

import os
import subprocess
from pathlib import Path

import pytest
from app.services.ingestion import receive_file
from finapp_common.ingestion import classified_transactions_for_import, process_import
from sqlalchemy import text
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


def test_real_statement_with_local_pii_and_mlflow(stack):
    source = os.getenv("REAL_STATEMENT_PATH")
    if not source:
        pytest.skip("REAL_STATEMENT_PATH is required for the sensitive PDF check.")
    statement = Path(source)
    user = stack["user"]()
    with Session(stack["backend"]) as db:
        record, _ = receive_file(
            db, stack["storage"], user, statement.name,
            statement.read_bytes(), "real-statement-check", None,
        )
        import_id = record.import_id
    silver = process_import(stack["pipeline"], stack["storage"], import_id)
    assert silver["status"] == "silver_ready"
    env = os.environ.copy()
    env["PIPELINE_DB_URL"] = stack["pipeline"].url.set(
        drivername="postgresql+psycopg2", host="host.docker.internal"
    ).render_as_string(hide_password=False)
    for run_date in ("2026-12-08", "2026-12-09"):
        result = subprocess.run(
            ["docker", "compose", "run", "--rm", "--no-deps", "-e", "PIPELINE_DB_URL",
             "airflow-scheduler", "airflow", "dags", "test", "silver_to_gold", run_date],
            cwd=Path(__file__).resolve().parents[2], env=env,
            check=False, capture_output=True, text=True, timeout=600,
        )
        if result.returncode:
            (Path(__file__).resolve().parents[2] / ".real-test-error.log").write_text(
                result.stdout + "\n" + result.stderr, encoding="utf-8"
            )
            pytest.fail("Airflow DAG failed; see local diagnostic log.")
    with stack["pipeline"].connect() as conn:
        rows = classified_transactions_for_import(conn, import_id)
        assert len(rows) == silver["rows_total"]
        assert all(row["classified"] for row in rows)
        if "01ABR2026" in statement.name:
            assert sum(row["person_counterparty_id"] is not None for row in rows) == 15
            assert sum(row["categoria"] is None for row in rows) == 14
        assert all(row["category_type"] == ("INCOME" if row["valor"] > 0 else "EXPENSE")
                   for row in rows)
        assert all(row["categoria"] == "GANHOS" for row in rows if row["valor"] > 0)
        assert conn.execute(text("SELECT COUNT(*) FROM gold.transaction_category")).scalar_one() == len(rows)
        assert conn.execute(text("SELECT status FROM ops.imports WHERE import_id=:id"),
                            {"id": import_id}).scalar_one() == "classified"
