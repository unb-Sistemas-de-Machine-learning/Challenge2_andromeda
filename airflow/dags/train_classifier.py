"""Select, evaluate and register the FinApp transaction classifier."""

import hashlib
import json
import os
from time import perf_counter
from datetime import timedelta
from io import BytesIO

import mlflow
import mlflow.sklearn
import pandas as pd
import pendulum
from mlflow.models import infer_signature
from airflow.decorators import dag, task
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import confusion_matrix

from finapp_common.ml.modeling import (
    build_model,
    calculate_metrics,
    candidate_specs,
    collapse_by_group,
    normalize_group_key,
)
from finapp_common.storage import s3_client


BUCKET = "datasets"
LATEST_KEY = "prepared/synthetic/tx_synth_v3/latest.json"
EXPERIMENT_NAME = "finapp-recipient-source-labels-experimental"
REGISTERED_MODEL_NAME = "finapp-recipient-source-labels-experimental"
RANDOM_STATE = 42
CV_SPLITS = 5


def read_s3_object(client, key):
    response = client.get_object(Bucket=BUCKET, Key=key)
    try:
        return response["Body"].read()
    finally:
        response["Body"].close()


def load_prepared_datasets(storage):
    latest = json.loads(read_s3_object(storage, LATEST_KEY))
    dataset_version = latest["dataset_version"]
    manifest_key = latest["manifest_key"]
    prefix = manifest_key.rsplit("/", 1)[0]
    manifest = json.loads(read_s3_object(storage, manifest_key))

    if manifest.get("dataset_version") != dataset_version:
        raise ValueError("A versão do manifesto não corresponde ao latest.json.")

    datasets = {}
    for split in ("train", "validation", "test"):
        filename = f"{split}.csv"
        content = read_s3_object(storage, f"{prefix}/{filename}")
        expected = manifest["output_sha256"][filename]
        actual = hashlib.sha256(content).hexdigest()
        if actual != expected:
            raise ValueError(f"Hash inválido para {filename}.")
        datasets[split] = pd.read_csv(
            BytesIO(content),
            dtype={"description_norm": str, "category": str},
        )

    return dataset_version, manifest, datasets


def validate_and_filter_splits(datasets, manifest):
    required = {"description_norm", "category"}
    for name, frame in datasets.items():
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"Colunas ausentes em {name}: {sorted(missing)}")
        if frame[list(required)].isna().any().any():
            raise ValueError(f"Valores ausentes nas colunas obrigatórias de {name}.")

    train_only = set(manifest.get("train_only_categories", []))
    sets = {name: set(frame["category"].astype(str)) for name, frame in datasets.items()}
    supported = sorted(sets["train"] & sets["validation"] & sets["test"])
    unsupported = sorted((sets["train"] | sets["validation"] | sets["test"]) - set(supported))

    # A category with only one merchant cannot be evaluated without leakage.
    # It is deliberately excluded from this experimental model's output classes.
    if not supported:
        raise ValueError("Nenhuma categoria possui suporte nos três conjuntos.")
    if not train_only.issubset(set(unsupported)):
        raise ValueError("O manifesto de categorias train-only é inconsistente.")

    filtered = {
        name: frame[frame["category"].isin(supported)].copy().reset_index(drop=True)
        for name, frame in datasets.items()
    }
    group_sets = {
        name: set(frame["description_norm"].map(normalize_group_key))
        for name, frame in filtered.items()
    }
    names = list(group_sets)
    for i, left in enumerate(names):
        for right in names[i + 1 :]:
            overlap = group_sets[left] & group_sets[right]
            if overlap:
                raise ValueError(
                    f"Vazamento de estabelecimentos entre {left} e {right}: {sorted(overlap)[:5]}"
                )

    for name, frame in filtered.items():
        if frame.empty:
            raise ValueError(f"O conjunto {name} ficou vazio após filtrar categorias não avaliáveis.")
        group_label_counts = frame.groupby(frame["description_norm"].map(normalize_group_key))["category"].nunique()
        if (group_label_counts > 1).any():
            raise ValueError(f"Há estabelecimentos com categorias conflitantes em {name}.")

    return filtered, supported, sorted(unsupported), train_only


def run_grouped_cv(development, labels):
    X = development[["description_norm"]].copy()
    y = development["category"].astype(str)
    groups = development["description_norm"].map(normalize_group_key)

    unique_per_class = development.assign(_group=groups).groupby("category")["_group"].nunique()
    if (unique_per_class < CV_SPLITS).any():
        insufficient = unique_per_class[unique_per_class < CV_SPLITS].to_dict()
        raise ValueError(f"Categorias com estabelecimentos insuficientes para CV: {insufficient}")

    splitter = StratifiedGroupKFold(
        n_splits=CV_SPLITS,
        shuffle=True,
        random_state=RANDOM_STATE,
    )
    candidates = candidate_specs()
    results = []

    splits = list(splitter.split(X, y, groups=groups))
    for spec in candidates:
        fold_results = []
        for fold_number, (train_indices, validation_indices) in enumerate(splits, start=1):
            X_train = X.iloc[train_indices]
            X_validation = X.iloc[validation_indices]
            y_train = y.iloc[train_indices]
            y_validation = y.iloc[validation_indices]
            groups_train = set(groups.iloc[train_indices])
            groups_validation = set(groups.iloc[validation_indices])
            if groups_train & groups_validation:
                raise ValueError("Vazamento de grupo detectado dentro de um fold.")

            model = build_model(spec, random_state=RANDOM_STATE)
            started = perf_counter()
            model.fit(X_train, y_train)
            predictions = model.predict(X_validation)
            duration = perf_counter() - started

            row_metrics = calculate_metrics(y_validation.tolist(), predictions.tolist(), labels)
            group_truth, group_predictions, _ = collapse_by_group(
                development.iloc[validation_indices].assign(category=y_validation.values),
                predictions,
            )
            group_metrics = calculate_metrics(group_truth, group_predictions, labels)
            fold_results.append({
                "fold": fold_number,
                "validation_rows": int(len(validation_indices)),
                "validation_merchants": int(len(groups_validation)),
                "fit_predict_seconds": duration,
                "row_metrics": {key: value for key, value in row_metrics.items() if key != "classification_report"},
                "group_metrics": {key: value for key, value in group_metrics.items() if key != "classification_report"},
            })

        group_f1 = [item["group_metrics"]["f1_macro"] for item in fold_results]
        row_f1 = [item["row_metrics"]["f1_macro"] for item in fold_results]
        results.append({
            "name": spec["name"],
            "spec": spec,
            "cv_group_f1_macro_mean": float(pd.Series(group_f1).mean()),
            "cv_group_f1_macro_std": float(pd.Series(group_f1).std(ddof=0)),
            "cv_row_f1_macro_mean": float(pd.Series(row_f1).mean()),
            "cv_row_f1_macro_std": float(pd.Series(row_f1).std(ddof=0)),
            "folds": fold_results,
        })

    # Select using grouped validation only; break near-ties by stability and simplicity.
    best = max(results, key=lambda item: item["cv_group_f1_macro_mean"])
    one_se = best["cv_group_f1_macro_std"] / (CV_SPLITS ** 0.5)
    threshold = best["cv_group_f1_macro_mean"] - one_se
    eligible = [item for item in results
                if item["cv_group_f1_macro_mean"] >= threshold]

    representation_complexity = {"none": 0, "word": 1, "char24": 1, "char35": 1, "combined": 2}
    algorithm_complexity = {
        "majority": 0,
        "logistic_regression": 1,
        "sgd_log_loss": 2,
        "complement_nb": 2,
    }
    selected = min(
        eligible,
        key=lambda item: (
            item["cv_group_f1_macro_std"],
            representation_complexity[item["spec"]["representation"]],
            algorithm_complexity[item["spec"]["algorithm"]],
            -item["cv_group_f1_macro_mean"],
            -item["cv_row_f1_macro_mean"],
        ),
    )
    for item in results:
        item["one_standard_error_threshold"] = float(threshold)
        item["within_one_standard_error"] = item in eligible
    ranked = sorted(
        results,
        key=lambda item: (
            item["cv_group_f1_macro_mean"],
            item["cv_row_f1_macro_mean"],
        ),
        reverse=True,
    )
    return ranked, selected["spec"]


@dag(
    dag_id="train_classifier",
    description="Compara candidatos com validação cruzada agrupada e registra o modelo no MLflow.",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=30)},
    tags=["finapp", "ml", "training", "mlflow"],
)
def train_classifier():

    @task(execution_timeout=timedelta(minutes=30))
    def train_and_register():
        storage = s3_client()
        dataset_version, manifest, datasets = load_prepared_datasets(storage)
        datasets, labels, unsupported, train_only = validate_and_filter_splits(datasets, manifest)

        # The original train/validation split is combined into development data.
        # The fixed test split is not touched during candidate selection.
        development = pd.concat(
            [datasets["train"], datasets["validation"]],
            ignore_index=True,
        )
        test_df = datasets["test"].copy().reset_index(drop=True)

        cv_results, selected_spec = run_grouped_cv(development, labels)
        X_development = development[["description_norm"]].copy()
        y_development = development["category"].astype(str)
        X_test = test_df[["description_norm"]].copy()
        y_test = test_df["category"].astype(str)

        final_model = build_model(selected_spec, random_state=RANDOM_STATE)
        fit_started = perf_counter()
        final_model.fit(X_development, y_development)
        fit_seconds = perf_counter() - fit_started
        predict_started = perf_counter()
        test_predictions = final_model.predict(X_test)
        prediction_seconds = perf_counter() - predict_started

        test_row_metrics = calculate_metrics(y_test.tolist(), test_predictions.tolist(), labels)
        group_truth, group_predictions, group_names = collapse_by_group(
            test_df.assign(category=y_test.values), test_predictions
        )
        test_group_metrics = calculate_metrics(group_truth, group_predictions, labels)
        test_confusion = confusion_matrix(y_test, test_predictions, labels=labels).tolist()
        group_confusion = confusion_matrix(group_truth, group_predictions, labels=labels).tolist()

        probabilities = None
        confidence_note = "O score máximo não foi calibrado e não representa probabilidade real de acerto."
        if hasattr(final_model, "predict_proba"):
            probabilities = final_model.predict_proba(X_test)
            confidence = probabilities.max(axis=1).astype(float).tolist()
        else:
            confidence = [None] * len(X_test)

        report = {
            "dataset_version": dataset_version,
            "selected_candidate": selected_spec,
            "selection_metric": "grouped macro-F1; one-standard-error heuristic, then lower fold variability and simpler representation",
            "fit_seconds": fit_seconds,
            "test_prediction_seconds": prediction_seconds,
            "evaluated_classes": labels,
            "unsupported_categories": unsupported,
            "train_only_categories": sorted(train_only),
            "cross_validation": cv_results,
            "test_row_metrics": test_row_metrics,
            "test_group_metrics": test_group_metrics,
            "test_confusion_matrix": {"classes": labels, "matrix": test_confusion},
            "test_group_confusion_matrix": {"classes": labels, "matrix": group_confusion},
            "confidence_note": confidence_note,
            "test_status": "Holdout já inspecionado em diagnósticos anteriores; resultado exploratório, não avaliação externa independente.",
        }

        mlflow.set_tracking_uri(os.environ["MLFLOW_TRACKING_URI"])
        mlflow.set_experiment(EXPERIMENT_NAME)
        with mlflow.start_run(run_name=f"group-cv-{selected_spec['name']}-{dataset_version}") as run:
            mlflow.set_tags({
                "project": "finapp",
                "model_type": "transaction_text_classification",
                "dataset_version": dataset_version,
                "dataset_source": manifest.get("source_type", "unknown"),
                "evaluation_status": "experimental",
                "validation_strategy": "StratifiedGroupKFold(5)",
                "selection_rule": "one_standard_error_group_f1_then_stability_and_simplicity",
                "input_contract": "description_norm_only",
                "group_key": "normalized_description_norm",
                "test_used_for_selection": "false",
                "test_prior_exploration": "true",
                "test_role": "exploratory_fixed_holdout",
            })
            params = {
                "selected_candidate": selected_spec["name"],
                "algorithm": selected_spec["algorithm"],
                "representation": selected_spec["representation"],
                "random_state": RANDOM_STATE,
                "C": selected_spec.get("C", "not_applicable"),
                "alpha": selected_spec.get("alpha", "not_applicable"),
                "class_weight": selected_spec.get("class_weight") or "none",
                "cv_splits": CV_SPLITS,
                "dataset_version": dataset_version,
                "source_sha256": manifest["source_sha256"],
                "number_of_evaluated_classes": len(labels),
                "evaluated_categories": ",".join(labels),
                "unsupported_categories": ",".join(unsupported),
                "development_rows": len(development),
                "test_rows": len(test_df),
                "development_merchants": development["description_norm"].map(normalize_group_key).nunique(),
                "test_merchants": len(group_names),
            }
            mlflow.log_params(params)
            selected_cv = next(item for item in cv_results if item["name"] == selected_spec["name"])
            mlflow.log_metrics({
                "cv_group_f1_macro_mean": selected_cv["cv_group_f1_macro_mean"],
                "cv_group_f1_macro_std": selected_cv["cv_group_f1_macro_std"],
                "cv_row_f1_macro_mean": selected_cv["cv_row_f1_macro_mean"],
                "cv_row_f1_macro_std": selected_cv["cv_row_f1_macro_std"],
                "cv_selection_one_se_threshold": selected_cv["one_standard_error_threshold"],
                "fit_seconds": fit_seconds,
                "test_prediction_seconds": prediction_seconds,
                "test_prediction_seconds_per_row": prediction_seconds / len(X_test),
                **{f"test_{key}": value for key, value in test_row_metrics.items() if isinstance(value, (int, float))},
                **{f"test_group_{key}": value for key, value in test_group_metrics.items() if isinstance(value, (int, float))},
            })
            mlflow.log_dict(manifest, "dataset/manifest.json")
            mlflow.log_dict(cv_results, "evaluation/candidate_group_cv.json")
            mlflow.log_dict(test_row_metrics["classification_report"], "evaluation/test_classification_report.json")
            mlflow.log_dict(test_group_metrics["classification_report"], "evaluation/test_group_classification_report.json")
            mlflow.log_dict(report["test_confusion_matrix"], "evaluation/test_confusion_matrix.json")
            mlflow.log_dict(report["test_group_confusion_matrix"], "evaluation/test_group_confusion_matrix.json")
            mlflow.log_dict({
                "evaluated_classes": labels,
                "unsupported_categories": unsupported,
                "train_only_categories": sorted(train_only),
                "confidence_note": confidence_note,
            "test_status": "Holdout já inspecionado em diagnósticos anteriores; resultado exploratório, não avaliação externa independente.",
            }, "model/classes_and_limits.json")

            predictions_output = test_df[["description_norm", "category"]].copy()
            predictions_output["predicted_category"] = test_predictions
            predictions_output["confidence_score_uncalibrated"] = confidence
            mlflow.log_text(predictions_output.to_csv(index=False), "evaluation/test_predictions.csv")

            input_example = X_development.head(5).copy()
            signature = infer_signature(input_example, final_model.predict(input_example))
            mlflow.sklearn.log_model(
                sk_model=final_model,
                artifact_path="model",
                input_example=input_example,
                signature=signature,
                registered_model_name=REGISTERED_MODEL_NAME,
            )

            result = {
                "run_id": run.info.run_id,
                "experiment": EXPERIMENT_NAME,
                "registered_model": REGISTERED_MODEL_NAME,
                "dataset_version": dataset_version,
                "selected_candidate": selected_spec["name"],
                "cv_group_f1_macro_mean": selected_cv["cv_group_f1_macro_mean"],
                "test_accuracy": test_row_metrics["accuracy"],
                "test_f1_macro": test_row_metrics["f1_macro"],
                "evaluated_classes": labels,
                "unsupported_categories": unsupported,
            }

        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result

    train_and_register()


train_classifier()
