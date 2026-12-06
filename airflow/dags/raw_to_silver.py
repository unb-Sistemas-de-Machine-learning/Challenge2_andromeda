"""Producer only. Gold consumers subscribe to the versioned Silver dataset."""

import os
from datetime import timedelta
from uuid import UUID

import pendulum
from airflow.datasets import Dataset
from airflow.decorators import dag, task
from airflow.exceptions import AirflowSkipException
from airflow.operators.python import get_current_context
from finapp_common.contracts import SILVER_DATASET_URI
from finapp_common.ingestion import pending_imports, process_import
from finapp_common.storage import s3_client
from sqlalchemy import create_engine

SILVER = Dataset(SILVER_DATASET_URI)


@dag(
    dag_id="raw_to_silver",
    schedule="*/2 * * * *",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(seconds=30)},
    tags=["finapp", "bronze", "silver"],
)
def raw_to_silver():
    @task
    def select_imports():
        conf = get_current_context()["dag_run"].conf or {}
        if conf.get("import_id"):
            return [str(UUID(conf["import_id"]))]
        engine = create_engine(os.environ["PIPELINE_DB_URL"], pool_pre_ping=True)
        try:
            return pending_imports(engine)
        finally:
            engine.dispose()

    @task(execution_timeout=timedelta(minutes=10))
    def normalize(import_id):
        engine = create_engine(os.environ["PIPELINE_DB_URL"], pool_pre_ping=True)
        try:
            return process_import(engine, s3_client(), import_id)
        finally:
            engine.dispose()

    @task(outlets=[SILVER])
    def publish(result):
        if result["status"] not in {"silver_ready", "classified", "done"}:
            raise AirflowSkipException("No Silver data was committed for this import.")
        get_current_context()["outlet_events"][SILVER].extra = {
            "import_id": result["import_id"],
            "contract_version": result["contract_version"],
        }
        return result

    publish.expand(result=normalize.expand(import_id=select_imports()))


raw_to_silver()
