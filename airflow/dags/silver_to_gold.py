"""Route committed Silver transactions to people, income, or expense Gold."""

import hashlib
import os
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.datasets import Dataset
from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException
from airflow.operators.python import get_current_context
from finapp_common.contracts import SILVER_DATASET_URI, GoldInput
from finapp_common.counterparties import load_pii_pipeline
from finapp_common.routing import (
    MARK_IMPORTS_CLASSIFIED_SQL,
    PENDING_SQL,
    persist_batch,
    route_batch,
)
from sqlalchemy import create_engine, text

SILVER = Dataset(SILVER_DATASET_URI)
GOLD = Dataset("x-finapp://gold/transaction-category/v1")
BATCH_SIZE = 500
MODEL_NAME = "finapp-transaction-routing"
RULE_VERSION = "sign-person-v1"

def resolve_classifier(model_uri: str):
    """Pin a mutable MLflow alias to an immutable registered model version."""
    from mlflow.tracking import MlflowClient

    if not model_uri.startswith("models:/"):
        raise ValueError("FINAPP_CLASSIFIER_MODEL_URI must be a registered MLflow model.")
    reference = model_uri.removeprefix("models:/")
    if "@" in reference:
        name, alias = reference.rsplit("@", 1)
        version = MlflowClient().get_model_version_by_alias(name, alias).version
    else:
        name, version = reference.rsplit("/", 1)
    if not name or not version.isdigit():
        raise ValueError("Classifier URI must resolve to a registered model version.")
    return name, version, f"models:/{name}/{version}"


@dag(
    dag_id="silver_to_gold", schedule=[SILVER],
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"), catchup=False,
    is_paused_upon_creation=False, max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=1)},
    tags=["finapp", "silver", "gold", "ml"],
)
def silver_to_gold():
    @task(outlets=[GOLD], execution_timeout=timedelta(hours=1))
    def classify_and_publish():
        import mlflow.pyfunc

        model_uri = os.getenv("FINAPP_CLASSIFIER_MODEL_URI", "models:/finapp-recipient-primary@champion")
        classifier_name, classifier_version, pinned_uri = resolve_classifier(model_uri)
        model_dir = Path(os.getenv("FINAPP_PII_MODEL_DIR", "/opt/airflow/candidate-models/pii_br"))
        if not all((model_dir / name).is_file() for name in (
            "PII-BR.safetensors", "config.json", "tokenizer.json", "tokenizer_config.json"
        )):
            raise AirflowFailException("PII-BR local artifacts are incomplete.")
        digest = hashlib.sha256()
        with (model_dir / "PII-BR.safetensors").open("rb") as weights:
            for chunk in iter(lambda: weights.read(1024 * 1024), b""):
                digest.update(chunk)
        pii_hash = digest.hexdigest()
        model_version = f"{classifier_name}/{classifier_version}+pii-{pii_hash}+{RULE_VERSION}"
        classifier = mlflow.pyfunc.load_model(pinned_uri)
        ner = load_pii_pipeline(str(model_dir))
        context = get_current_context()
        run_id = context["dag_run"].run_id
        engine = create_engine(os.environ["PIPELINE_DB_URL"], pool_pre_ping=True)
        classified = 0
        try:
            while True:
                with engine.connect() as conn:
                    rows = conn.execute(PENDING_SQL, {
                        "model_name": MODEL_NAME, "model_version": model_version,
                        "batch_size": BATCH_SIZE,
                    }).mappings().all()
                if not rows:
                    break
                transactions = [GoldInput.model_validate(dict(row)) for row in rows]
                with engine.connect() as conn:
                    active = set(conn.execute(text(
                        "SELECT code FROM ops.categories WHERE is_active"
                    )).scalars())
                decisions, people = route_batch(
                    transactions, ner, classifier, active, MODEL_NAME, model_version, run_id
                )
                with engine.begin() as conn:
                    current = set(conn.execute(text(
                        "SELECT code FROM ops.categories WHERE is_active"
                    )).scalars())
                    if any(p.category is not None and p.category not in current for p in decisions):
                        raise ValueError("Category became inactive during classification.")
                    classified += persist_batch(conn, transactions, decisions, people)
            with engine.begin() as conn:
                conn.execute(MARK_IMPORTS_CLASSIFIED_SQL, {
                    "model_name": MODEL_NAME, "model_version": model_version,
                })
            context["outlet_events"][GOLD].extra = {
                "model_name": MODEL_NAME, "model_version": model_version,
                "classifier_version": classifier_version, "pii_sha256": pii_hash,
                "classified": classified,
            }
            return {"model_name": MODEL_NAME, "model_version": model_version,
                    "classified": classified}
        finally:
            engine.dispose()

    classify_and_publish()


silver_to_gold()
