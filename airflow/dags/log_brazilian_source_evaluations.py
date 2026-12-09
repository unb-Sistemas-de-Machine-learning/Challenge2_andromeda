"""Log rejected Brazilian-source experiments to local MLflow without promotion."""
import json
from datetime import timedelta
from pathlib import Path

import joblib
import mlflow
import mlflow.sklearn
import pandas as pd
import pendulum
from airflow.decorators import dag, task
from mlflow.exceptions import MlflowException
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient

ROOT = Path("/opt/airflow/candidate-models")
MODELS = {
    "anp": "recipient_synthetic_cnpj_anp_candidate",
    "cadastur": "recipient_synthetic_cnpj_cadastur_candidate",
    "cnes": "recipient_synthetic_cnpj_cnes_candidate",
    "osm_norte": "recipient_synthetic_cnpj_osm_norte_candidate",
    "inep_pe": "recipient_synthetic_cnpj_inep_pe_candidate",
    "emec_design": "recipient_synthetic_cnpj_emec_design_candidate",
    "cultura_viva": "recipient_synthetic_cnpj_cultura_viva_candidate",
    "mapa_cultura": "recipient_synthetic_cnpj_mapa_cultura_candidate",
}

EXPERIMENT_NAME = "finapp-recipient-brazilian-source-evaluations"


def get_or_create_experiment_id(client):
    experiment = client.get_experiment_by_name(EXPERIMENT_NAME)

    if experiment is not None:
        return experiment.experiment_id

    try:
        return client.create_experiment(EXPERIMENT_NAME)
    except MlflowException as exc:
        if exc.error_code != "RESOURCE_ALREADY_EXISTS":
            raise

        experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
        if experiment is None:
            raise RuntimeError("Experimento não encontrado após criação concorrente.")

        return experiment.experiment_id


@dag(
    dag_id="log_brazilian_source_evaluations",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=30)},
    tags=["finapp", "ml", "experimental", "brazilian-sources"],
)
def log_brazilian_source_evaluations():
    @task(execution_timeout=timedelta(minutes=20))
    def log_source(source):
        directory = ROOT / MODELS[source]
        summary = json.loads((directory / "mlflow_summary.json").read_text(encoding="utf-8"))
        if summary["source"] != source or summary["decision"] != "rejected_no_robust_joint_gain":
            raise ValueError("Metadados de fonte inconsistentes")
        if summary["privacy"] != "aggregates_only_no_recipient_rows":
            raise ValueError("A avaliação não foi sanitizada")
        client = MlflowClient()
        experiment_id = get_or_create_experiment_id(client)

        existing_runs = client.search_runs(
            experiment_ids=[experiment_id],
            filter_string=f"tags.source = '{source}'",
            max_results=10,
        )

        if existing_runs:
            if (
                len(existing_runs) == 1
                and existing_runs[0].info.status == "FINISHED"
                and existing_runs[0].data.tags.get("decision") == "rejected"
                and existing_runs[0].data.tags.get("production_activated") == "false"
            ):
                existing = existing_runs[0]
                return {
                    "source": source,
                    "run_id": existing.info.run_id,
                    "experiment_id": experiment_id,
                    "decision": "rejected",
                    "already_logged": True,
                }

            raise RuntimeError(
                f"Já existem runs que precisam de revisão para a fonte {source}."
            )

        model = joblib.load(directory / "model.joblib")
        example = pd.DataFrame({"description_norm": ["Pizzaria Central", "Clinica Vida"]})
        expected = model.predict(example)

        with mlflow.start_run(
            experiment_id=experiment_id,
            run_name=f"source-{source}-rejected",
        ) as run:
            mlflow.set_tags({"source": source, "decision": "rejected", "production_activated": "false", "evaluation": "exploratory_previously_inspected", "private_data": "aggregate_metrics_only"})
            mlflow.log_params({"source_version": summary["source_version"], "added_names": summary["added_names"], "seed": 42, "base_model": "finapp-recipient-synthetic-cnpj-candidate/1"})
            for prefix, key in [
                ("synthetic_prior", "test_synthetic_prior"),
                ("synthetic_candidate", "test_synthetic_candidate"),
                ("real_prior", "real_prior_aggregate"),
                ("real_candidate", "real_candidate_aggregate"),
            ]:
                item = summary[key]
                mlflow.log_metric(f"{prefix}_accuracy", item["accuracy"])
                mlflow.log_metric(f"{prefix}_macro_f1", item["macro_f1_present"])
            mlflow.log_dict(summary, "evaluation/aggregate_only.json")
            mlflow.sklearn.log_model(model, artifact_path="model", input_example=example, signature=infer_signature(example, expected))
            run_id = run.info.run_id
        loaded = mlflow.sklearn.load_model(f"runs:/{run_id}/model")
        if loaded.predict(example).tolist() != expected.tolist():
            raise ValueError("Previsões divergentes após recarregar o modelo")
        return {
            "source": source,
            "run_id": run_id,
            "experiment_id": experiment_id,
            "decision": "rejected",
            "already_logged": False,
        }

    for source in MODELS:
        log_source.override(task_id=f"log_{source}")(source)


log_brazilian_source_evaluations()
