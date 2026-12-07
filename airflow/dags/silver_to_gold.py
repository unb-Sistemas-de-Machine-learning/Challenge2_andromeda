import os
from datetime import timedelta

import pendulum
from airflow.datasets import Dataset
from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException, AirflowSkipException
from airflow.operators.python import get_current_context
from finapp_common.contracts import GoldInput, SILVER_DATASET_URI
from finapp_common.gold import build_gold_predictions
from sqlalchemy import create_engine, text

SILVER = Dataset(SILVER_DATASET_URI)
GOLD = Dataset("x-finapp://gold/transaction-category/v1")
BATCH_SIZE = 500

PENDING_SQL = text(
    """
    SELECT t.transaction_id, t.user_id, t.account_key, t.data, t.nome, t.valor, t.categoria
    FROM silver.transactions_for_gold AS t
    WHERE NOT EXISTS (
        SELECT 1
        FROM gold.transaction_category AS p
        WHERE p.transaction_id = t.transaction_id
          AND p.model_name = :model_name
          AND p.model_version = :model_version
    )
    ORDER BY t.data, t.transaction_id
    LIMIT :batch_size
    """
)

INSERT_SQL = text(
    """
    INSERT INTO gold.transaction_category (
        transaction_id, category, confidence, model_name, model_version,
        label_source, pipeline_run_id
    )
    VALUES (
        :transaction_id, :category, :confidence, :model_name, :model_version,
        :label_source, :pipeline_run_id
    )
    ON CONFLICT ON CONSTRAINT uq_gold_transaction_model_version DO NOTHING
    """
)

MARK_IMPORTS_CLASSIFIED_SQL = text(
    """
    UPDATE ops.imports AS i
    SET status = 'classified', updated_at = NOW()
    WHERE i.status = 'silver_ready'
      AND i.silver_completed_at IS NOT NULL
      AND EXISTS (
          SELECT 1
          FROM silver.import_transactions AS m
          WHERE m.import_id = i.import_id
      )
      AND NOT EXISTS (
          SELECT 1
          FROM silver.import_transactions AS m
          WHERE m.import_id = i.import_id
            AND NOT EXISTS (
                SELECT 1
                FROM gold.transaction_category AS p
                WHERE p.transaction_id = m.transaction_id
                  AND p.model_name = :model_name
                  AND p.model_version = :model_version
            )
      )
    """
)


@dag(
    dag_id="silver_to_gold",
    schedule=[SILVER],
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=1)},
    tags=["finapp", "silver", "gold", "ml"],
)
def silver_to_gold():
    @task(outlets=[GOLD], execution_timeout=timedelta(hours=1))
    def classify_and_publish():
        model_uri = os.getenv("FINAPP_CLASSIFIER_MODEL_URI", "").strip()
        if not model_uri:
            raise AirflowSkipException(
                "No classifier is configured; Gold remains unchanged until a model is registered."
            )

        model_name = os.getenv("FINAPP_CLASSIFIER_MODEL_NAME", "").strip()
        model_version = os.getenv("FINAPP_CLASSIFIER_MODEL_VERSION", "").strip()
        if not model_name or not model_version:
            raise AirflowFailException(
                "FINAPP_CLASSIFIER_MODEL_NAME and FINAPP_CLASSIFIER_MODEL_VERSION are required."
            )

        import mlflow.pyfunc
        import pandas as pd

        model = mlflow.pyfunc.load_model(model_uri)
        context = get_current_context()
        pipeline_run_id = context["dag_run"].run_id
        engine = create_engine(os.environ["PIPELINE_DB_URL"], pool_pre_ping=True)
        classified = 0

        try:
            while True:
                with engine.connect() as conn:
                    rows = conn.execute(
                        PENDING_SQL,
                        {
                            "model_name": model_name,
                            "model_version": model_version,
                            "batch_size": BATCH_SIZE,
                        },
                    ).mappings().all()

                if not rows:
                    break

                transactions = [GoldInput.model_validate(dict(row)) for row in rows]
                raw_output = model.predict(
                    pd.DataFrame({"nome": [transaction.nome for transaction in transactions]})
                )

                with engine.connect() as conn:
                    active_categories = set(
                        conn.execute(
                            text("SELECT code FROM ops.categories WHERE is_active")
                        ).scalars()
                    )

                predictions = build_gold_predictions(
                    transactions=transactions,
                    model_output=raw_output,
                    model_name=model_name,
                    model_version=model_version,
                    pipeline_run_id=pipeline_run_id,
                    active_categories=active_categories,
                )

                with engine.begin() as conn:
                    still_active = set(
                        conn.execute(
                            text("SELECT code FROM ops.categories WHERE is_active")
                        ).scalars()
                    )
                    if any(prediction.category not in still_active for prediction in predictions):
                        raise ValueError(
                            "Classifier returned a category that is no longer active."
                        )

                    result = conn.execute(
                        INSERT_SQL,
                        [prediction.model_dump() for prediction in predictions],
                    )
                    classified += max(result.rowcount, 0)

            with engine.begin() as conn:
                conn.execute(
                    MARK_IMPORTS_CLASSIFIED_SQL,
                    {"model_name": model_name, "model_version": model_version},
                )

            context["outlet_events"][GOLD].extra = {
                "model_name": model_name,
                "model_version": model_version,
                "classified": classified,
            }
            return {"model_name": model_name, "model_version": model_version, "classified": classified}
        finally:
            engine.dispose()

    classify_and_publish()


silver_to_gold()
