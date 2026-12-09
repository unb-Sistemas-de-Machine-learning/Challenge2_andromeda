"""Register the already selected local recipient model in the isolated demo MLflow.

This script does not train on demonstration users' transactions. It is safe to
rerun: an existing alias is reused only when its source hash matches.
"""

import hashlib
import json
from pathlib import Path

import joblib
import mlflow
import mlflow.pyfunc
import mlflow.sklearn
import pandas as pd
from mlflow.exceptions import MlflowException
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient


MODEL_NAME = "finapp-recipient-primary"
ALIAS = "champion"
ROOT = Path("/opt/airflow/candidate-models")
CANDIDATE = ROOT / "recipient_synthetic_cnpj_inep_pe_candidate"
PII = ROOT / "pii_br"
PROBES = pd.DataFrame(
    {"description_norm": ["Pizzaria Central", "Clinica Vida", "Escola Central"]}
)


def main() -> None:
    for filename in (
        "PII-BR.safetensors",
        "config.json",
        "tokenizer.json",
        "tokenizer_config.json",
    ):
        if not (PII / filename).is_file():
            raise FileNotFoundError(f"PII-BR incompleto: {filename}")

    candidate_file = CANDIDATE / "model.joblib"
    metadata = json.loads((CANDIDATE / "mlflow_summary.json").read_text())
    if metadata.get("source") != "inep_pe":
        raise ValueError("Candidato local inesperado.")
    digest = hashlib.sha256(candidate_file.read_bytes()).hexdigest()

    model = joblib.load(candidate_file)
    expected = model.predict(PROBES).tolist()
    mlflow.set_tracking_uri("http://mlflow:5000")
    client = MlflowClient()
    try:
        current = client.get_model_version_by_alias(MODEL_NAME, ALIAS)
    except MlflowException as exc:
        missing = exc.error_code in {"RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"}
        if not missing or "not found" not in str(exc).lower():
            raise
    else:
        if current.tags.get("demo_candidate_sha256") != digest:
            raise ValueError("Alias champion aponta para outro artefato; revisão manual necessária.")
        loaded = mlflow.pyfunc.load_model(f"models:/{MODEL_NAME}@{ALIAS}")
        if loaded.predict(PROBES).tolist() != expected:
            raise ValueError("Modelo registrado diverge do candidato local.")
        print(f"Modelo existente validado: {MODEL_NAME}/{current.version}")
        return

    for prior in client.search_model_versions(f"name='{MODEL_NAME}'"):
        if prior.tags.get("demo_candidate_sha256") != digest:
            continue
        loaded = mlflow.pyfunc.load_model(f"models:/{MODEL_NAME}/{prior.version}")
        if loaded.predict(PROBES).tolist() != expected:
            raise ValueError("Versão anterior diverge do candidato local.")
        client.set_registered_model_alias(MODEL_NAME, ALIAS, prior.version)
        print(f"Modelo anterior recuperado: {MODEL_NAME}/{prior.version}")
        return

    mlflow.set_experiment("finapp-demo-recipient-primary")
    with mlflow.start_run(run_name="register-existing-primary-candidate") as run:
        mlflow.set_tags(
            {
                "source": "local_inep_pe_candidate",
                "source_version": metadata.get("source_version", "unknown"),
                "private_data": "no_demo_transactions_used",
                "input_contract": "description_norm_only",
            }
        )
        mlflow.sklearn.log_model(
            model,
            artifact_path="model",
            input_example=PROBES,
            signature=infer_signature(PROBES, expected),
            registered_model_name=MODEL_NAME,
        )
        run_id = run.info.run_id

    versions = [
        item for item in client.search_model_versions(f"name='{MODEL_NAME}'")
        if item.run_id == run_id
    ]
    if len(versions) != 1:
        raise ValueError("Registro do modelo não produziu versão única.")
    version = versions[0].version
    client.set_model_version_tag(MODEL_NAME, version, "demo_candidate_sha256", digest)
    loaded = mlflow.pyfunc.load_model(f"models:/{MODEL_NAME}/{version}")
    if loaded.predict(PROBES).tolist() != expected:
        raise ValueError("Artefato registrado não reproduz o candidato local.")
    client.set_registered_model_alias(MODEL_NAME, ALIAS, version)
    print(f"Modelo registrado e alias configurado: {MODEL_NAME}/{version}")


if __name__ == "__main__":
    main()
