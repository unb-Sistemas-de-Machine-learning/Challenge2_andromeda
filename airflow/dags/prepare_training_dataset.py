"""Prepara e publica datasets versionados para treinamento."""

import hashlib
import json
from datetime import timedelta
from pathlib import Path

import pendulum

from airflow.datasets import Dataset
from airflow.decorators import dag, task
from airflow.operators.python import get_current_context

from botocore.exceptions import ClientError

from finapp_common.ml.datasets import CATEGORY_MAP, build_training_artifacts
from finapp_common.storage import s3_client


BUCKET = "datasets"

SOURCE_PATH = Path("/opt/airflow/training-source/transacoes_bancarias_15000.csv")
SOURCE_ROOT = "raw/synthetic/transacoes_bancarias_15000"

OUTPUT_ROOT = "prepared/synthetic/tx_synth_v3"

LATEST_KEY = f"{OUTPUT_ROOT}/latest.json"

MAX_SOURCE_BYTES = 20 * 1024 * 1024

TRAINING_DATASET = Dataset(
    "x-finapp://datasets/training/synthetic/tx-synth-v3"
)


def put_immutable(client, key, content):
    """Publica um objeto sem sobrescrever versões diferentes."""

    digest = hashlib.sha256(content).hexdigest()

    try:
        existing = client.head_object(
            Bucket=BUCKET,
            Key=key,
        )

        if existing.get("Metadata", {}).get("sha256") == digest:
            print(f"Objeto já publicado: {key}")
            return

        raise RuntimeError(
            f"O objeto {key} já existe com conteúdo diferente. "
            "Não será sobrescrito."
        )

    except ClientError as error:
        status = error.response["ResponseMetadata"]["HTTPStatusCode"]

        if status != 404:
            raise

    client.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=content,
        ContentType="application/octet-stream",
        Metadata={"sha256": digest},
    )

    print(f"Objeto publicado: {key}")


@dag(
    dag_id="prepare_training_dataset",
    description="Valida, divide e versiona datasets para treinamento.",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(seconds=30),
    },
    tags=["finapp", "ml", "datasets", "training"],
)
def prepare_training_dataset():

    @task(
        outlets=[TRAINING_DATASET],
        execution_timeout=timedelta(minutes=10),
    )
    def prepare_and_publish():

        # Este experimento preserva as sete categorias do CSV de origem.
        # O catálogo operacional usa outra taxonomia e não define esses rótulos.
        allowed_categories = set(CATEGORY_MAP.values())

        # 2. Lê o CSV versionado no repositório e preserva o original no S3.
        storage = s3_client()
        content = SOURCE_PATH.read_bytes()

        if len(content) > MAX_SOURCE_BYTES:
            raise ValueError(
                "Dataset excede o limite de tamanho permitido."
            )
        source_sha = hashlib.sha256(content).hexdigest()
        source_key = f"{SOURCE_ROOT}/{source_sha}.csv"
        put_immutable(storage, source_key, content)

        # 3. Valida e prepara os conjuntos.
        artifacts, manifest = build_training_artifacts(
            content=content,
            source_key=source_key,
            allowed_categories=allowed_categories,
            seed=42,
        )

        version = manifest["dataset_version"]
        prefix = f"{OUTPUT_ROOT}/{version}"

        # 4. Publica os arquivos da versão.
        for filename, body in artifacts.items():
            key = f"{prefix}/{filename}"
            put_immutable(storage, key, body)

        manifest_key = f"{prefix}/manifest.json"

        # 5. Atualiza o ponteiro para a última versão.
        latest = {
            "dataset_version": version,
            "manifest_key": manifest_key,
            "source_sha256": manifest["source_sha256"],
        }

        storage.put_object(
            Bucket=BUCKET,
            Key=LATEST_KEY,
            Body=json.dumps(
                latest,
                ensure_ascii=False,
                indent=2,
            ).encode("utf-8"),
            ContentType="application/json",
        )

        # 6. Publica evento para DAGs consumidoras.
        context = get_current_context()

        context["outlet_events"][TRAINING_DATASET].extra = {
            "dataset_version": version,
            "manifest_key": manifest_key,
            "source_sha256": manifest["source_sha256"],
            "train_rows": sum(
                manifest["category_counts"]["train"].values()
            ),
        }

        summary = {
            "dataset_version": version,
            "manifest_key": manifest_key,
            "labeled_rows": manifest["labeled_rows"],
            "excluded_rows": manifest["excluded_rows"],
            "category_counts": manifest["category_counts"],
            "train_only_categories": manifest["train_only_categories"],
        }

        print(json.dumps(
            summary,
            ensure_ascii=False,
            indent=2,
        ))

        return summary

    prepare_and_publish()


prepare_training_dataset()
