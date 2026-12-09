"""Optional frozen embedding experiment on the versioned recipient family folds."""

from datetime import timedelta

from airflow.decorators import dag, task
import pendulum


@dag(
    dag_id="improve_recipient_embeddings",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={"retries": 0},
    tags=["finapp", "ml", "experimental"],
)
def improve_recipient_embeddings():
    @task(execution_timeout=timedelta(minutes=30))
    def evaluate():
        from finapp_common.ml.embedding_experiment import run_embedding_comparison
        return run_embedding_comparison()

    evaluate()


improve_recipient_embeddings()
