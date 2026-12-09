"""Register the validated synthetic-plus-CNPJ candidate without promotion."""
from datetime import timedelta
import json
from pathlib import Path

from airflow.decorators import dag, task
import joblib
import mlflow
import mlflow.sklearn
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient
import pandas as pd
import pendulum

from finapp_common.ml.inference import suggest_category


MODEL_NAME = "finapp-recipient-synthetic-cnpj-candidate"
MODEL_DIR = Path("/opt/airflow/candidate-models/recipient_synthetic_plus_cnpj")


@dag(
    dag_id="register_augmented_recipient",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=30)},
    tags=["finapp", "ml", "candidate", "cnpj"],
)
def register_augmented_recipient():
    @task(execution_timeout=timedelta(minutes=20))
    def register():
        metadata = json.loads((MODEL_DIR / "metadata.json").read_text(encoding="utf-8"))
        if metadata["source_version"] != "v3-7e3c17df7421" or metadata["cnpj_added_names"] != 210:
            raise ValueError("Metadados do candidato não correspondem à avaliação local")
        model = joblib.load(MODEL_DIR / "model.joblib")
        example = pd.DataFrame({"description_norm": ["Pizzaria Central", "Clinica Vida"]})
        predictions = model.predict(example)
        if len(predictions) != len(example):
            raise ValueError("Falha no contrato de inferência")
        mlflow.set_experiment("finapp-recipient-synthetic-cnpj")
        with mlflow.start_run(run_name="synthetic-v3-plus-cnpj-clean") as run:
            mlflow.set_tags({"status": "candidate", "production_activated": "false", "evaluation": "exploratory_previously_inspected", "input_contract": "description_norm_only"})
            mlflow.log_params({"source_version": metadata["source_version"], "source_sha256": metadata["source_sha256"], "synthetic_names": metadata["synthetic_development_names"], "cnpj_names": metadata["cnpj_added_names"], "seed": 42, "model_spec": metadata["model_spec"]["name"]})
            mlflow.log_metrics({"real_accuracy_baseline": metadata["baseline_retrained"]["accuracy"], "real_accuracy_candidate": metadata["candidate"]["accuracy"], "real_macro_f1_present_baseline": metadata["baseline_retrained"]["macro_f1_present"], "real_macro_f1_present_candidate": metadata["candidate"]["macro_f1_present"]})
            mlflow.log_dict(metadata, "evaluation/metadata.json")
            mlflow.sklearn.log_model(model, artifact_path="model", input_example=example, signature=infer_signature(example, predictions), registered_model_name=MODEL_NAME)
            run_id = run.info.run_id
        client = MlflowClient()
        version = next(v.version for v in client.search_model_versions(f"name='{MODEL_NAME}'") if v.run_id == run_id)
        loaded = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}/{version}")
        check = suggest_category("Pizzaria Central", loaded, str(version))
        if check["categoria"] not in {"ALIMENTACAO", "TRANSPORTE", "CASA_SERVICOS", "LAZER", "EDUCACAO", "SAUDE", "OUTRAS_DESPESAS"}:
            raise ValueError("Categoria inválida após recarregar modelo")
        return {"run_id": run_id, "model_name": MODEL_NAME, "model_version": version, "inference_check": check}

    register()


register_augmented_recipient()
