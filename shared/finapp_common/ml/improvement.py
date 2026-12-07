"""Reproducible family-grouped recipient experiments for the Airflow DAG."""

from __future__ import annotations

from collections import Counter
import hashlib
from io import BytesIO
import json
import os
from time import perf_counter

import mlflow
import mlflow.sklearn
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold

from finapp_common.ml.families import build_family_manifest, family_key, normalize_name
from finapp_common.ml.inference import suggest_category
from finapp_common.ml.modeling import KnownNameHybrid, build_model, calculate_metrics
from finapp_common.storage import s3_client


BUCKET = "datasets"
LATEST_KEY = "prepared/synthetic/tx_synth_v3/latest.json"
EXPERIMENT = "finapp-recipient-family-evaluation"
MODEL_NAME = "finapp-recipient-family-experimental"
SEED = 42
FOLDS = 5


def read_object(storage, key):
    response = storage.get_object(Bucket=BUCKET, Key=key)
    try:
        return response["Body"].read()
    finally:
        response["Body"].close()


def load_data(storage):
    latest = json.loads(read_object(storage, LATEST_KEY))
    manifest = json.loads(read_object(storage, latest["manifest_key"]))
    if latest["dataset_version"] != manifest["dataset_version"]:
        raise ValueError("Versões do dataset e manifesto não correspondem")
    if manifest["category_mapping"]["CASA_SERVIÇOS"] != "CASA_SERVIÇOS" or manifest["category_mapping"]["LAZER"] != "LAZER":
        raise ValueError("Rótulos originais não foram preservados")
    prefix = latest["manifest_key"].rsplit("/", 1)[0]
    splits = {}
    for split in ("train", "validation", "test"):
        filename = f"{split}.csv"
        data = read_object(storage, f"{prefix}/{filename}")
        if hashlib.sha256(data).hexdigest() != manifest["output_sha256"][filename]:
            raise ValueError(f"SHA-256 inválido: {filename}")
        splits[split] = pd.read_csv(BytesIO(data), dtype={"description_norm": str, "category": str})
    return latest, manifest, splits


def unique_recipients(frame):
    if frame[["description_norm", "category"]].isna().any().any():
        raise ValueError("Destinatário ou categoria ausente")
    conflicts = frame.groupby("description_norm")["category"].nunique()
    if (conflicts > 1).any():
        raise ValueError("Mesmo destinatário com rótulos conflitantes")
    return frame[["description_norm", "category"]].drop_duplicates().sort_values("description_norm").reset_index(drop=True)


def publish_groups(storage, family_manifest):
    content = json.dumps(family_manifest, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    key = f"prepared/synthetic/tx_synth_v3/family-groups/{family_manifest['manifest_sha256']}.json"
    try:
        previous = read_object(storage, key)
    except storage.exceptions.NoSuchKey:
        previous = None
    if previous is not None and previous != content:
        raise ValueError("Manifesto de grupos imutável diverge do publicado")
    if previous is None:
        storage.put_object(Bucket=BUCKET, Key=key, Body=content, ContentType="application/json")
    return key


def candidate_list():
    return [
        {"name": "majority", "algorithm": "majority", "representation": "none"},
        {"name": "existing_logreg_char24_c1", "algorithm": "logistic_regression", "representation": "char24", "C": 1.0},
        {"name": "existing_logreg_combined_c03", "algorithm": "logistic_regression", "representation": "combined", "C": 0.3},
        {"name": "svm_char24_c03", "algorithm": "linear_svm", "representation": "char24", "C": 0.3},
        {"name": "svm_char24_c1", "algorithm": "linear_svm", "representation": "char24", "C": 1.0},
        {"name": "svm_char24_c3", "algorithm": "linear_svm", "representation": "char24", "C": 3.0},
        {"name": "svm_char35_c1", "algorithm": "linear_svm", "representation": "char35", "C": 1.0},
    ]


def evaluate_candidate(spec, data, labels, splits, manifest, group_key):
    X = data[["description_norm"]]
    y = data["category"].to_numpy()
    out_of_fold = [None] * len(data)
    fold_reports = []
    for number, (train_idx, valid_idx) in enumerate(splits, 1):
        train_families = {family_key(name) for name in data.iloc[train_idx]["description_norm"]}
        valid_families = {family_key(name) for name in data.iloc[valid_idx]["description_norm"]}
        if train_families & valid_families:
            raise ValueError("Família presente nos dois lados de um fold")
        model = build_model(spec, random_state=SEED)
        started = perf_counter()
        model.fit(X.iloc[train_idx], y[train_idx])
        predictions = model.predict(X.iloc[valid_idx])
        elapsed = perf_counter() - started
        for index, prediction in zip(valid_idx, predictions):
            out_of_fold[int(index)] = str(prediction)
        metrics = calculate_metrics(y[valid_idx], predictions, labels)
        fold_reports.append({
            "fold": number,
            "families_train": len(train_families),
            "families_validation": len(valid_families),
            "recipients_validation": len(valid_idx),
            "fit_predict_seconds": elapsed,
            "metrics": metrics,
            "confusion_matrix": confusion_matrix(y[valid_idx], predictions, labels=labels).tolist(),
        })
    if any(prediction is None for prediction in out_of_fold):
        raise ValueError("Faltam previsões fora do fold")
    overall = calculate_metrics(y, out_of_fold, labels)
    scores = [fold["metrics"]["f1_macro"] for fold in fold_reports]
    errors = [
        {"recipient": name, "category": truth, "predicted": prediction, "family": family_key(name)}
        for name, truth, prediction in zip(data["description_norm"], y, out_of_fold)
        if truth != prediction
    ]
    result = {
        "spec": spec,
        "cv_group_f1_mean": float(np.mean(scores)),
        "cv_group_f1_std": float(np.std(scores)),
        "cv_group_f1_se": float(np.std(scores) / np.sqrt(FOLDS)),
        "overall_oof_metrics": overall,
        "folds": fold_reports,
        "errors": errors,
        "short_name_error_rate": sum(len(e["recipient"]) <= 5 for e in errors) / max(1, sum(len(n) <= 5 for n in data["description_norm"])),
    }
    with mlflow.start_run(run_name=f"family-cv-{spec['name']}") as run:
        mlflow.set_tags({"evaluation": "family_grouped_cv", "dataset_version": manifest["dataset_version"], "family_manifest_sha256": manifest["manifest_sha256"], "test_used_for_selection": "false"})
        mlflow.log_params({"candidate": spec["name"], "algorithm": spec["algorithm"], "representation": spec["representation"], "C": spec.get("C", "na"), "min_df": spec.get("min_df", 2), "seed": SEED, "folds": FOLDS, "dataset_version": manifest["dataset_version"], "family_manifest_sha256": manifest["manifest_sha256"], "family_manifest_key": group_key})
        mlflow.log_metrics({"cv_group_f1_mean": result["cv_group_f1_mean"], "cv_group_f1_std": result["cv_group_f1_std"], "oof_accuracy": overall["accuracy"], "oof_precision_macro": overall["precision_macro"], "oof_recall_macro": overall["recall_macro"], "oof_f1_macro": overall["f1_macro"], "oof_f1_weighted": overall["f1_weighted"], "fit_predict_seconds_total": sum(f["fit_predict_seconds"] for f in fold_reports)})
        for fold in fold_reports:
            mlflow.log_metric("fold_f1_macro", fold["metrics"]["f1_macro"], step=fold["fold"])
        mlflow.log_dict({"folds": fold_reports, "overall_oof_metrics": overall, "errors": errors}, "evaluation/family_cv.json")
        result["run_id"] = run.info.run_id
    return result


def known_name_diagnostic(development):
    # The reserved records contain the exact same strings; this measures lookup
    # memorization only, not recognition of independent aliases.
    mapping = {}
    queries = []
    for _, row in development.iterrows():
        key = normalize_name(row["description_norm"])
        if key not in mapping:
            mapping[key] = row["category"]
        else:
            queries.append((key, row["category"]))
    correct = sum(mapping[key] == truth for key, truth in queries)
    return {"lookup_names": len(mapping), "reserved_occurrences": len(queries), "coverage": 1.0 if queries else 0.0, "accuracy": correct / len(queries) if queries else None, "limitation": "Exact repeated names from the same synthetic recipients; no independently observed aliases."}


def run_experiments():
    storage = s3_client()
    latest, source_manifest, parts = load_data(storage)
    all_recipients = unique_recipients(pd.concat(parts.values(), ignore_index=True))
    development_rows = pd.concat([parts["train"], parts["validation"]], ignore_index=True)
    development = unique_recipients(development_rows)
    family_manifest = build_family_manifest(all_recipients["description_norm"].tolist(), latest["dataset_version"], source_manifest["source_sha256"], SEED)
    group_key = publish_groups(storage, family_manifest)
    labels = sorted(all_recipients["category"].unique())
    families = development["description_norm"].map(family_key)
    splitter = StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=SEED)
    splits = list(splitter.split(development[["description_norm"]], development["category"], groups=families))
    mlflow.set_tracking_uri(os.environ["MLFLOW_TRACKING_URI"])
    mlflow.set_experiment(EXPERIMENT)
    results = []
    for spec in candidate_list():
        results.append(evaluate_candidate(spec, development, labels, splits, family_manifest, group_key))

    # Hypothesis from the first round: short names have few repeated character
    # n-grams; retaining rare n-grams may help. A second combined representation
    # tests whether word context offsets confusion among broad classes.
    first_best = max(results, key=lambda r: r["cv_group_f1_mean"] - r["cv_group_f1_se"])
    hypotheses = [
        ("rare_character_ngrams_for_short_names", {"name": "svm_char24_c1_min_df1", "algorithm": "linear_svm", "representation": "char24", "C": 1.0, "min_df": 1}),
        ("word_context_for_broad_classes", {"name": "svm_combined_c1_min_df1", "algorithm": "linear_svm", "representation": "combined", "C": 1.0, "min_df": 1}),
    ]
    decisions = [{"round": 1, "best": first_best["spec"]["name"], "short_name_error_rate": first_best["short_name_error_rate"], "errors_by_class": dict(Counter(e["category"] for e in first_best["errors"]))}]
    for hypothesis, spec in hypotheses:
        result = evaluate_candidate(spec, development, labels, splits, family_manifest, group_key)
        result["hypothesis"] = hypothesis
        results.append(result)
        decisions.append({"round": len(decisions) + 1, "hypothesis": hypothesis, "candidate": spec["name"], "cv_group_f1_mean": result["cv_group_f1_mean"], "previous_best": max(r["cv_group_f1_mean"] for r in results[:-1])})

    selected = max(results, key=lambda r: (r["cv_group_f1_mean"] - r["cv_group_f1_se"], r["cv_group_f1_mean"]))
    known = known_name_diagnostic(development_rows)
    fallback = build_model(selected["spec"], random_state=SEED)
    hybrid = KnownNameHybrid(fallback)
    X = development[["description_norm"]]
    started = perf_counter()
    hybrid.fit(X, development["category"])
    fit_seconds = perf_counter() - started
    started = perf_counter()
    for _ in range(100):
        hybrid.predict(pd.DataFrame({"description_norm": ["Smart Fit"]}))
    latency_ms = (perf_counter() - started) * 10
    with mlflow.start_run(run_name=f"selected-hybrid-{latest['dataset_version']}") as run:
        mlflow.set_tags({"evaluation": "family_grouped_cv_selected", "test_used_for_selection": "false", "test_status": "no_blind_test", "input_contract": "description_norm_only"})
        mlflow.log_params({"selected_candidate": selected["spec"]["name"], "dataset_version": latest["dataset_version"], "source_sha256": source_manifest["source_sha256"], "family_manifest_sha256": family_manifest["manifest_sha256"], "family_manifest_key": group_key, "development_recipients": len(development), "development_families": families.nunique(), "seed": SEED})
        mlflow.log_metrics({"cv_family_f1_macro_mean": selected["cv_group_f1_mean"], "cv_family_f1_macro_std": selected["cv_group_f1_std"], "known_name_lookup_coverage": known["coverage"], "known_name_lookup_accuracy": known["accuracy"], "fit_seconds": fit_seconds, "single_name_latency_ms_mean": latency_ms})
        mlflow.log_dict(family_manifest, "data/family_manifest.json")
        mlflow.log_dict({"candidate_results": [{"name": r["spec"]["name"], "run_id": r["run_id"], "mean": r["cv_group_f1_mean"], "std": r["cv_group_f1_std"]} for r in results], "decisions": decisions, "known_name_diagnostic": known, "embedding_status": "Evaluated by optional improve_recipient_embeddings DAG; see evaluation/embedding_followup.json after that run."}, "evaluation/summary.json")
        example = X.head(3)
        mlflow.sklearn.log_model(hybrid, artifact_path="model", input_example=example, signature=infer_signature(example, hybrid.predict(example)), registered_model_name=MODEL_NAME)
        run_id = run.info.run_id
    client = MlflowClient()
    versions = client.search_model_versions(f"name='{MODEL_NAME}'")
    version = next(v.version for v in versions if v.run_id == run_id)
    loaded = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}/{version}")
    inference_checks = {name: suggest_category(name, loaded, str(version)) for name in ("Smart Fit", "BRK", "Xyz 123", " ")}
    model_dir = client.download_artifacts(run_id, "model")
    artifact_size = sum(os.path.getsize(os.path.join(root, file)) for root, _, files in os.walk(model_dir) for file in files)
    client.log_metric(run_id, "model_artifact_bytes", artifact_size)
    summary = {"run_id": run_id, "model_name": MODEL_NAME, "model_version": version, "dataset_version": latest["dataset_version"], "family_manifest_key": group_key, "family_manifest_sha256": family_manifest["manifest_sha256"], "all_recipients": len(all_recipients), "development_recipients": len(development), "development_families": families.nunique(), "labels": labels, "selected": selected["spec"]["name"], "cv_family_f1_macro_mean": selected["cv_group_f1_mean"], "cv_family_f1_macro_std": selected["cv_group_f1_std"], "known_name_diagnostic": known, "artifact_size_bytes": artifact_size, "latency_ms": latency_ms, "inference_checks": inference_checks, "candidates": [{"name": r["spec"]["name"], "f1_mean": r["cv_group_f1_mean"], "f1_std": r["cv_group_f1_std"], "run_id": r["run_id"]} for r in results], "decisions": decisions}
    key = f"prepared/synthetic/tx_synth_v3/family-groups/{family_manifest['manifest_sha256']}-results.json"
    storage.put_object(Bucket=BUCKET, Key=key, Body=json.dumps(summary, ensure_ascii=False, indent=2).encode("utf-8"), ContentType="application/json")
    summary["results_key"] = key
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary
