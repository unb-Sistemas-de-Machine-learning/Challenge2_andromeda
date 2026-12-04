
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import boto3
import mlflow
import psycopg2
import pendulum

from airflow.decorators import dag, task
from botocore.config import Config
from sqlalchemy.engine import make_url


REQUIRED_BUCKETS = {
    "bronze",
    "quarantine",
    "datasets",
    "mlflow",
}

EXPERIMENT_NAME = "finapp-smoke-test"


@dag(
    dag_id="00_smoke_test",
    description="Valida a integração entre Airflow, PostgreSQL, SILO e MLflow.",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    tags=["finapp", "infrastructure", "smoke-test"],
)
def smoke_test():

    @task
    def check_postgres():
        """Valida conexão e permissões da role pipeline."""

        url = make_url(os.environ["PIPELINE_DB_URL"])

        connection = psycopg2.connect(
            host=url.host,
            port=url.port or 5432,
            dbname=url.database,
            user=url.username,
            password=url.password,
            connect_timeout=10,
        )

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        current_user,
                        current_database(),
                        has_table_privilege(
                            current_user,
                            'ops.users',
                            'SELECT'
                        ),
                        NOT has_table_privilege(
                            current_user,
                            'ops.users',
                            'UPDATE'
                        ),
                        has_column_privilege(
                            current_user,
                            'ops.imports',
                            'status',
                            'UPDATE'
                        ),
                        NOT has_column_privilege(
                            current_user,
                            'ops.imports',
                            'user_id',
                            'UPDATE'
                        ),
                        has_table_privilege(
                            current_user,
                            'silver.transactions',
                            'INSERT'
                        ),
                        has_table_privilege(
                            current_user,
                            'gold.transaction_category',
                            'INSERT'
                        );
                """)

                result = cursor.fetchone()

            (
                role,
                database,
                can_read_users,
                cannot_update_users,
                can_update_import_status,
                cannot_update_import_user,
                can_insert_silver,
                can_insert_gold,
            ) = result

            checks = {
                "Leitura de ops.users": can_read_users,
                "Bloqueio de UPDATE em ops.users": cannot_update_users,
                "UPDATE de status em ops.imports": can_update_import_status,
                "Bloqueio de UPDATE de user_id": cannot_update_import_user,
                "INSERT em silver": can_insert_silver,
                "INSERT em gold": can_insert_gold,
            }

            failed = [name for name, passed in checks.items() if not passed]

            if failed:
                raise RuntimeError(
                    f"Permissões incorretas: {failed}"
                )

            print(f"PostgreSQL conectado: {database}")
            print(f"Role utilizada: {role}")

            for name in checks:
                print(f"OK: {name}")

        finally:
            connection.close()

    @task
    def check_silo():
        """Valida acesso S3 e existência dos buckets."""

        client = boto3.client(
            "s3",
            endpoint_url=os.environ["S3_ENDPOINT_URL"],
            aws_access_key_id=os.environ["S3_ACCESS_KEY"],
            aws_secret_access_key=os.environ["S3_SECRET_KEY"],
            region_name=os.getenv("S3_REGION", "us-east-1"),
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )

        response = client.list_buckets()

        existing_buckets = {
            bucket["Name"]
            for bucket in response.get("Buckets", [])
        }

        missing = REQUIRED_BUCKETS - existing_buckets

        if missing:
            raise RuntimeError(
                f"Buckets ausentes: {sorted(missing)}"
            )

        print("Conexão S3 estabelecida.")

        for bucket in sorted(REQUIRED_BUCKETS):
            print(f"OK: bucket {bucket}")

    @task
    def check_mlflow_artifacts():
        """Valida Tracking Server e upload/download de artefatos."""

        tracking_uri = os.environ["MLFLOW_TRACKING_URI"]
        mlflow.set_tracking_uri(tracking_uri)

        experiment = mlflow.get_experiment_by_name(
            EXPERIMENT_NAME
        )

        if experiment is None:
            mlflow.create_experiment(EXPERIMENT_NAME)

        mlflow.set_experiment(EXPERIMENT_NAME)

        expected_content = (
            "FinApp smoke test: MLflow artifact storage is working."
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            source_file = Path(temp_dir) / "smoke_test.txt"
            source_file.write_text(
                expected_content,
                encoding="utf-8",
            )

            with mlflow.start_run(
                run_name="airflow-smoke-test"
            ) as run:
                mlflow.log_param("source", "airflow")
                mlflow.log_param("test_type", "infrastructure")

                mlflow.log_artifact(
                    str(source_file),
                    artifact_path="smoke-test",
                )

                run_id = run.info.run_id

        print(f"Experimento: {EXPERIMENT_NAME}")
        print(f"Run registrado: {run_id}")

        downloaded_file = mlflow.artifacts.download_artifacts(
            run_id=run_id,
            artifact_path="smoke-test/smoke_test.txt",
        )

        downloaded_content = Path(downloaded_file).read_text(
            encoding="utf-8"
        )

        if downloaded_content != expected_content:
            raise RuntimeError(
                "O conteúdo do artefato recuperado está incorreto."
            )

        print("OK: Tracking Server")
        print("OK: Registro de experimento e execução")
        print("OK: Upload de artefato")
        print("OK: Download e conferência do artefato")

    check_postgres()
    check_silo()
    check_mlflow_artifacts()


smoke_test()
