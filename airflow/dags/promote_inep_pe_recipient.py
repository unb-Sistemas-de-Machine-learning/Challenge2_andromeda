"""Promote the user-selected INEP PE recipient model to the primary MLflow alias."""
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

MODEL_NAME = "finapp-recipient-primary"
ALIAS = "champion"
SOURCE_RUN_ID = "933e76393e7940c0a83bfbc4962b0fe5"
DIRECTORY = Path("/opt/airflow/candidate-models/recipient_synthetic_cnpj_inep_pe_candidate")


@dag(
    dag_id="promote_inep_pe_recipient",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=30)},
    tags=["finapp", "ml", "primary", "inep"],
)
def promote_inep_pe_recipient():
    @task(execution_timeout=timedelta(minutes=20))
    def promote():
        summary = json.loads((DIRECTORY / "mlflow_summary.json").read_text(encoding="utf-8"))
        if summary["source"] != "inep_pe" or summary["privacy"] != "aggregates_only_no_recipient_rows":
            raise ValueError("Metadados de origem ou privacidade inconsistentes")
        synthetic = summary["test_synthetic_candidate"]
        real = summary["real_candidate_aggregate"]
        if synthetic["rows"] != 105 or real["rows"] != 232:
            raise ValueError("Conjuntos de avaliação divergentes")
        client = MlflowClient()
        try:
            source_run = client.get_run(SOURCE_RUN_ID)
        except MlflowException as exc:
            if exc.error_code != "RESOURCE_DOES_NOT_EXIST":
                raise
            source_run = None
        if source_run is not None:
            if source_run.info.status != "FINISHED" or source_run.data.tags.get("source") != "inep_pe":
                raise ValueError("Run de origem inválido")
            if abs(source_run.data.metrics["real_candidate_macro_f1"] - real["macro_f1_present"]) > 1e-9:
                raise ValueError("Métrica real divergente do run de origem")
        model = joblib.load(DIRECTORY / "model.joblib")
        example = pd.DataFrame({"description_norm": ["Pizzaria Central", "Clinica Vida", "Escola Central"]})
        expected = model.predict(example)
        if source_run is not None:
            source_model = mlflow.sklearn.load_model(f"runs:/{SOURCE_RUN_ID}/model")
            if source_model.predict(example).tolist() != expected.tolist():
                raise ValueError("Artefato de origem diverge do candidato local")
        source_reference = SOURCE_RUN_ID if source_run is not None else "local_artifact"
        try:
            current = client.get_model_version_by_alias(MODEL_NAME, ALIAS)
        except Exception as exc:
            if "RESOURCE_DOES_NOT_EXIST" not in str(exc) and "not found" not in str(exc).lower():
                raise
        else:
            if current.tags.get("source_reference") == source_reference or current.tags.get("source_evaluation_run") == SOURCE_RUN_ID:
                loaded = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}@{ALIAS}")
                if loaded.predict(example).tolist() != expected.tolist():
                    raise ValueError("Alias atual não reproduz o modelo selecionado")
                return {"model_name": MODEL_NAME, "model_version": current.version, "alias": ALIAS, "already_primary": True}
        mlflow.set_experiment("finapp-recipient-primary")
        with mlflow.start_run(run_name="inep-pe-user-selected-primary") as run:
            mlflow.set_tags({
                "selection": "user_selected", "source": "inep_pe",
                "source_reference": source_reference,
                "evaluation": "exploratory_previously_inspected",
                "private_data": "aggregate_metrics_only",
                "input_contract": "description_norm_only",
            })
            mlflow.log_params({"source_version": summary["source_version"], "added_names": summary["added_names"], "seed": 42})
            mlflow.log_metrics({
                "synthetic_accuracy": synthetic["accuracy"],
                "synthetic_macro_f1": synthetic["macro_f1_present"],
                "real_accuracy": real["accuracy"],
                "real_macro_f1": real["macro_f1_present"],
            })
            promoted_summary = {**summary, "decision": "selected_by_user_as_primary", "historical_evaluation_decision": summary["decision"]}
            mlflow.log_dict(promoted_summary, "evaluation/aggregate_only.json")
            mlflow.sklearn.log_model(model, artifact_path="model", input_example=example, signature=infer_signature(example, expected), registered_model_name=MODEL_NAME)
            run_id = run.info.run_id
        versions = client.search_model_versions(f"name='{MODEL_NAME}'")
        version = next(v.version for v in versions if v.run_id == run_id)
        loaded = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}/{version}")
        if loaded.predict(example).tolist() != expected.tolist():
            raise ValueError("Versão registrada diverge do candidato selecionado")
        client.set_model_version_tag(MODEL_NAME, version, "source_reference", source_reference)
        if source_run is not None:
            client.set_model_version_tag(MODEL_NAME, version, "source_evaluation_run", SOURCE_RUN_ID)
        client.set_model_version_tag(MODEL_NAME, version, "selection", "user_selected")
        client.set_registered_model_alias(MODEL_NAME, ALIAS, version)
        aliased = client.get_model_version_by_alias(MODEL_NAME, ALIAS)
        if aliased.version != version:
            raise ValueError("Alias principal não aponta para a versão registrada")
        return {"model_name": MODEL_NAME, "model_version": version, "alias": ALIAS, "promotion_run_id": run_id}

    promote()


promote_inep_pe_recipient()
