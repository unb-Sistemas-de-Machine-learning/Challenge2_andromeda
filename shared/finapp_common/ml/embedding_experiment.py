"""Optional frozen multilingual embedding comparison on the same family folds."""

from __future__ import annotations

import json
import os
import sys
from time import perf_counter

import mlflow
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import LinearSVC

from finapp_common.ml.families import build_family_manifest, family_key
from finapp_common.ml.improvement import (
    BUCKET, EXPERIMENT, FOLDS, SEED, load_data, read_object, unique_recipients,
)
from finapp_common.ml.modeling import calculate_metrics
from finapp_common.storage import s3_client


MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MODEL_REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"


def run_embedding_comparison():
    # Optional dependencies and weights live in temporary directories for this
    # isolated experiment. They are never imported by the operational pipeline.
    sys.path[:0] = ["/tmp/recipient-embedding-deps", "/tmp/recipient-embedding-pkgs"]
    from huggingface_hub import model_info
    from sentence_transformers import SentenceTransformer

    storage = s3_client()
    latest, source_manifest, parts = load_data(storage)
    all_names = unique_recipients(pd.concat(parts.values(), ignore_index=True))
    development = unique_recipients(pd.concat([parts["train"], parts["validation"]], ignore_index=True))
    family_manifest = build_family_manifest(all_names["description_norm"].tolist(), latest["dataset_version"], source_manifest["source_sha256"], SEED)
    group_key = f"prepared/synthetic/tx_synth_v3/family-groups/{family_manifest['manifest_sha256']}.json"
    published = json.loads(read_object(storage, group_key))
    if published["manifest_sha256"] != family_manifest["manifest_sha256"]:
        raise ValueError("O manifesto de famílias publicado diverge")
    groups = development["description_norm"].map(family_key)
    labels = sorted(development["category"].unique())
    folds = list(StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=SEED).split(development[["description_norm"]], development["category"], groups=groups))

    revision = model_info(MODEL_ID, revision=MODEL_REVISION).sha
    if revision != MODEL_REVISION:
        raise ValueError("A revisão do encoder não corresponde à versão fixada")
    encoder = SentenceTransformer(MODEL_ID, revision=revision, cache_folder="/tmp/recipient-model-cache", device="cpu")
    started = perf_counter()
    embeddings = encoder.encode(development["description_norm"].tolist(), batch_size=32, show_progress_bar=False, normalize_embeddings=True)
    encode_seconds = perf_counter() - started
    embeddings = np.asarray(embeddings, dtype=np.float32)
    y = development["category"].to_numpy()
    candidates = [
        ("embedding_logreg_c1", lambda: LogisticRegression(C=1.0, max_iter=3000, random_state=SEED)),
        ("embedding_logreg_c10", lambda: LogisticRegression(C=10.0, max_iter=3000, random_state=SEED)),
        ("embedding_svm_c1", lambda: LinearSVC(C=1.0, random_state=SEED)),
        ("embedding_knn_5", lambda: KNeighborsClassifier(n_neighbors=5, metric="cosine")),
    ]
    mlflow.set_tracking_uri(os.environ["MLFLOW_TRACKING_URI"])
    mlflow.set_experiment(EXPERIMENT)
    results = []
    for name, factory in candidates:
        predictions = [None] * len(development)
        fold_reports = []
        for fold_number, (train_idx, valid_idx) in enumerate(folds, 1):
            if {groups.iloc[i] for i in train_idx} & {groups.iloc[i] for i in valid_idx}:
                raise ValueError("Família atravessa um fold")
            model = factory()
            started = perf_counter()
            model.fit(embeddings[train_idx], y[train_idx])
            pred = model.predict(embeddings[valid_idx])
            elapsed = perf_counter() - started
            for i, value in zip(valid_idx, pred):
                predictions[int(i)] = str(value)
            fold_reports.append({"fold": fold_number, "families_validation": groups.iloc[valid_idx].nunique(), "fit_predict_seconds": elapsed, "metrics": calculate_metrics(y[valid_idx], pred, labels), "confusion_matrix": confusion_matrix(y[valid_idx], pred, labels=labels).tolist()})
        if any(p is None for p in predictions):
            raise ValueError("Previsão fora do fold ausente")
        scores = [f["metrics"]["f1_macro"] for f in fold_reports]
        errors = [{"recipient": n, "category": truth, "predicted": pred, "family": family_key(n)} for n, truth, pred in zip(development["description_norm"], y, predictions) if truth != pred]
        result = {"name": name, "cv_family_f1_mean": float(np.mean(scores)), "cv_family_f1_std": float(np.std(scores)), "overall": calculate_metrics(y, predictions, labels), "folds": fold_reports, "errors": errors}
        with mlflow.start_run(run_name=f"family-cv-{name}") as run:
            mlflow.set_tags({"evaluation": "family_grouped_cv", "embedding_model": MODEL_ID, "embedding_revision": revision, "test_used_for_selection": "false"})
            mlflow.log_params({"candidate": name, "dataset_version": latest["dataset_version"], "family_manifest_sha256": family_manifest["manifest_sha256"], "family_manifest_key": group_key, "embedding_model": MODEL_ID, "embedding_revision": revision, "embedding_dimension": embeddings.shape[1], "seed": SEED, "folds": FOLDS})
            mlflow.log_metrics({"cv_group_f1_mean": result["cv_family_f1_mean"], "cv_group_f1_std": result["cv_family_f1_std"], "oof_accuracy": result["overall"]["accuracy"], "oof_f1_macro": result["overall"]["f1_macro"], "encoding_seconds_development_recipients": encode_seconds, "fit_predict_seconds_total": sum(f["fit_predict_seconds"] for f in fold_reports)})
            mlflow.log_dict(result, "evaluation/family_cv.json")
            result["run_id"] = run.info.run_id
        results.append(result)
    summary = {"model": MODEL_ID, "revision": revision, "dataset_version": latest["dataset_version"], "family_manifest_sha256": family_manifest["manifest_sha256"], "encoding_seconds": encode_seconds, "embedding_dimension": int(embeddings.shape[1]), "candidates": [{"name": r["name"], "mean": r["cv_family_f1_mean"], "std": r["cv_family_f1_std"], "run_id": r["run_id"]} for r in results]}
    key = f"prepared/synthetic/tx_synth_v3/family-groups/{family_manifest['manifest_sha256']}-embeddings.json"
    storage.put_object(Bucket=BUCKET, Key=key, Body=json.dumps(summary, ensure_ascii=False, indent=2).encode("utf-8"), ContentType="application/json")
    summary["results_key"] = key
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary
