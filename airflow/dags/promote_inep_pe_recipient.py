
"""Promote an explicitly approved INEP-PE recipient model to the primary MLflow alias."""

import json
from datetime import timedelta
from pathlib import Path

import joblib
import mlflow
import mlflow.sklearn
import pandas as pd
import pendulum
from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException
from airflow.operators.python import get_current_context
from mlflow.exceptions import MlflowException
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient

MODEL_NAME = "finapp-recipient-primary"
ALIAS = "champion"

SOURCE_EXPERIMENT_NAME = "finapp-recipient-brazilian-source-evaluations"
SOURCE_NAME = "inep_pe"

DIRECTORY = Path(
    "/opt/airflow/candidate-models/recipient_synthetic_cnpj_inep_pe_candidate"
)


def get_or_create_experiment_id(client, name):
    """Get an experiment ID or create the experiment safely."""
    experiment = client.get_experiment_by_name(name)

    if experiment is not None:
        return experiment.experiment_id

    try:
        return client.create_experiment(name)
    except MlflowException as exc:
        if exc.error_code != "RESOURCE_ALREADY_EXISTS":
            raise

        experiment = client.get_experiment_by_name(name)

        if experiment is None:
            raise RuntimeError(
                f"Experiment {name} was not found after concurrent creation."
            ) from exc

        return experiment.experiment_id


def find_source_evaluation_run(client, summary):
    """Find the unique completed evaluation for the current INEP-PE dataset."""
    experiment = client.get_experiment_by_name(SOURCE_EXPERIMENT_NAME)

    if experiment is None:
        raise ValueError(
            "Experimento de avaliações brasileiras não encontrado."
        )

    runs = client.search_runs(
        experiment_ids=[experiment.experiment_id],
        filter_string=(
            f"tags.source = '{SOURCE_NAME}' "
            "AND tags.decision = 'rejected' "
            "AND tags.production_activated = 'false'"
        ),
        order_by=["attributes.start_time DESC"],
        max_results=100,
    )

    matches = [
        run
        for run in runs
        if run.info.status == "FINISHED"
        and run.data.params.get("source_version")
        == summary["source_version"]
    ]

    if len(matches) != 1:
        raise ValueError(
            "Esperado exatamente um run INEP-PE concluído para a versão "
            f"{summary['source_version']}; encontrados: {len(matches)}."
        )

    run = matches[0]

    if run.data.tags.get("private_data") != "aggregate_metrics_only":
        raise ValueError(
            "Run de origem não possui proteção de privacidade esperada."
        )

    return run


def validate_source_metrics(source_run, synthetic, real):
    """Ensure the evaluation run matches all candidate summary metrics."""
    expected_metrics = {
        "synthetic_candidate_accuracy": synthetic["accuracy"],
        "synthetic_candidate_macro_f1": synthetic["macro_f1_present"],
        "real_candidate_accuracy": real["accuracy"],
        "real_candidate_macro_f1": real["macro_f1_present"],
    }

    for metric_name, expected in expected_metrics.items():
        actual = source_run.data.metrics.get(metric_name)

        if actual is None or abs(actual - expected) > 1e-9:
            raise ValueError(
                f"Métrica {metric_name} divergente do run de origem."
            )


@dag(
    dag_id="promote_inep_pe_recipient",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(seconds=30),
    },
    tags=["finapp", "ml", "primary", "inep"],
)
def promote_inep_pe_recipient():

    @task(execution_timeout=timedelta(minutes=20))
    def promote():

        # 1. Validate candidate metadata.
        summary = json.loads(
            (DIRECTORY / "mlflow_summary.json").read_text(
                encoding="utf-8"
            )
        )

        if (
            summary["source"] != SOURCE_NAME
            or summary["privacy"] != "aggregates_only_no_recipient_rows"
            or summary["decision"] != "rejected_no_robust_joint_gain"
        ):
            raise ValueError(
                "Metadados de origem, privacidade ou decisão inconsistentes."
            )

        synthetic = summary["test_synthetic_candidate"]
        real = summary["real_candidate_aggregate"]

        if synthetic["rows"] != 105 or real["rows"] != 232:
            raise ValueError("Conjuntos de avaliação divergentes.")

        # 2. Resolve the exact source evaluation run.
        client = MlflowClient()

        source_run = find_source_evaluation_run(client, summary)
        source_run_id = source_run.info.run_id

        validate_source_metrics(source_run, synthetic, real)

        # 3. Load and validate the local candidate.
        model = joblib.load(DIRECTORY / "model.joblib")

        example = pd.DataFrame({
            "description_norm": [
                "Pizzaria Central",
                "Clinica Vida",
                "Escola Central",
            ]
        })

        expected = model.predict(example)

        # 4. Compare the source MLflow artifact with the local model.
        source_model = mlflow.sklearn.load_model(
            f"runs:/{source_run_id}/model"
        )

        if source_model.predict(example).tolist() != expected.tolist():
            raise ValueError(
                "Artefato de origem diverge do candidato local."
            )

        source_reference = source_run_id

        # 5. Check whether this candidate is already the primary model.
        try:
            current = client.get_model_version_by_alias(
                MODEL_NAME,
                ALIAS,
            )
        except MlflowException as exc:
            if exc.error_code != "RESOURCE_DOES_NOT_EXIST":
                raise
        else:
            same_source = (
                current.tags.get("source_reference") == source_reference
                or current.tags.get("source_evaluation_run") == source_run_id
            )

            if same_source:
                loaded = mlflow.sklearn.load_model(
                    f"models:/{MODEL_NAME}@{ALIAS}"
                )

                if loaded.predict(example).tolist() != expected.tolist():
                    raise ValueError(
                        "Alias atual não reproduz o modelo selecionado."
                    )

                return {
                    "model_name": MODEL_NAME,
                    "model_version": current.version,
                    "alias": ALIAS,
                    "already_primary": True,
                }

        # 6. Require explicit approval before promoting a rejected candidate.
        context = get_current_context()
        dag_conf = context["dag_run"].conf or {}

        if dag_conf.get("approve_rejected_candidate") is not True:
            raise AirflowFailException(
                "Promoção bloqueada: o candidato foi rejeitado na avaliação. "
                "Exige aprovação explícita em dag_run.conf."
            )

        approved_by = dag_conf.get("approved_by")
        approval_note = dag_conf.get("approval_note")

        if not isinstance(approved_by, str) or not approved_by.strip():
            raise AirflowFailException(
                "Informe approved_by na configuração da DAG."
            )

        if (
            not isinstance(approval_note, str)
            or len(approval_note.strip()) < 10
        ):
            raise AirflowFailException(
                "Informe approval_note com a justificativa da aprovação."
            )

        approved_by = approved_by.strip()
        approval_note = approval_note.strip()

        # 7. Resolve the primary experiment explicitly.
        primary_experiment_id = get_or_create_experiment_id(
            client,
            MODEL_NAME,
        )

        # 8. Register the approved model and its metadata.
        with mlflow.start_run(
            experiment_id=primary_experiment_id,
            run_name="inep-pe-user-approved-primary",
        ) as run:

            mlflow.set_tags({
                "selection": "explicitly_approved_override",
                "approval_type": "override_of_rejected_evaluation",
                "approved_by": approved_by,
                "approval_note": approval_note,
                "historical_evaluation_decision": summary["decision"],
                "source": SOURCE_NAME,
                "source_reference": source_reference,
                "source_evaluation_run": source_run_id,
                "evaluation": "exploratory_previously_inspected",
                "private_data": "aggregate_metrics_only",
                "input_contract": "description_norm_only",
            })

            mlflow.log_params({
                "source_version": summary["source_version"],
                "added_names": summary["added_names"],
                "seed": 42,
            })

            mlflow.log_metrics({
                "synthetic_accuracy": synthetic["accuracy"],
                "synthetic_macro_f1": synthetic["macro_f1_present"],
                "real_accuracy": real["accuracy"],
                "real_macro_f1": real["macro_f1_present"],
            })

            promoted_summary = {
                **summary,
                "decision": "selected_by_explicit_approval",
                "historical_evaluation_decision": summary["decision"],
                "approved_by": approved_by,
                "approval_note": approval_note,
            }

            mlflow.log_dict(
                promoted_summary,
                "evaluation/aggregate_only.json",
            )

            mlflow.sklearn.log_model(
                model,
                artifact_path="model",
                input_example=example,
                signature=infer_signature(example, expected),
                registered_model_name=MODEL_NAME,
            )

            promotion_run_id = run.info.run_id

        # 9. Identify the exact registered version.
        versions = client.search_model_versions(
            f"name='{MODEL_NAME}'"
        )

        matching_versions = [
            version
            for version in versions
            if version.run_id == promotion_run_id
        ]

        if len(matching_versions) != 1:
            raise ValueError(
                "Não foi possível identificar uma única versão registrada."
            )

        version = matching_versions[0].version

        # 10. Verify the registered artifact before changing the alias.
        loaded = mlflow.sklearn.load_model(
            f"models:/{MODEL_NAME}/{version}"
        )

        if loaded.predict(example).tolist() != expected.tolist():
            raise ValueError(
                "Versão registrada diverge do candidato selecionado."
            )

        # 11. Preserve approval and source traceability on the model version.
        version_tags = {
            "source_reference": source_reference,
            "source_evaluation_run": source_run_id,
            "selection": "explicitly_approved_override",
            "approval_type": "override_of_rejected_evaluation",
            "approved_by": approved_by,
            "approval_note": approval_note,
            "historical_evaluation_decision": summary["decision"],
        }

        for key, value in version_tags.items():
            client.set_model_version_tag(
                MODEL_NAME,
                version,
                key,
                value,
            )

        # 12. Assign and verify the champion alias.
        client.set_registered_model_alias(
            MODEL_NAME,
            ALIAS,
            version,
        )

        aliased = client.get_model_version_by_alias(
            MODEL_NAME,
            ALIAS,
        )

        if aliased.version != version:
            raise ValueError(
                "Alias principal não aponta para a versão registrada."
            )

        return {
            "model_name": MODEL_NAME,
            "model_version": version,
            "alias": ALIAS,
            "source_evaluation_run": source_run_id,
            "promotion_run_id": promotion_run_id,
            "already_primary": False,
        }

    promote()


promote_inep_pe_recipient()
