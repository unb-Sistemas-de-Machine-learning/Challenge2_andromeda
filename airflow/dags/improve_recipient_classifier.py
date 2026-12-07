"""Run versioned family-grouped experiments without touching the application."""

from datetime import timedelta

from airflow.decorators import dag, task
import pendulum

from finapp_common.ml.improvement import run_experiments


@dag(
    dag_id="improve_recipient_classifier",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=30)},
    tags=["finapp", "ml", "experimental"],
)
def improve_recipient_classifier():
    @task(execution_timeout=timedelta(minutes=30))
    def evaluate_and_register():
        return run_experiments()

    evaluate_and_register()


improve_recipient_classifier()
