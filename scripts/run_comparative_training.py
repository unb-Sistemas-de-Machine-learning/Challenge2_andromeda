"""Script de treinamento comparativo entre o dataset original (baseline) e o dataset expandido (10k estabelecimentos)."""

import json
from time import perf_counter
import mlflow
import mlflow.sklearn
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
from finapp_common.ml.modeling import (
    build_model,
    calculate_metrics,
    candidate_specs,
    collapse_by_group,
    normalize_group_key,
)

RANDOM_STATE = 42
CV_SPLITS = 5

def run_experiment_with_csv(csv_path: str, experiment_name: str, dataset_version: str):
    print(f"\n--- Iniciando Experimento: {experiment_name} ({csv_path}) ---")
    df = pd.read_csv(csv_path, dtype={"destinatario": str, "categoria": str, "valor_brl": str})
    df = df.rename(columns={"destinatario": "description_norm", "categoria": "category"})

    groups = df["description_norm"].map(normalize_group_key)
    df["_group"] = groups
    group_labels = df.groupby("_group")["category"].agg(lambda s: s.iloc[0]).to_dict()
    unique_groups = sorted(group_labels.keys())

    import hashlib
    ordered_groups = sorted(
        unique_groups,
        key=lambda g: hashlib.sha256(f"{RANDOM_STATE}:{group_labels[g]}:{g}".encode()).hexdigest()
    )

    n = len(ordered_groups)
    n_train = int(n * 0.70)
    n_val = int(n * 0.15)

    train_groups = set(ordered_groups[:n_train])
    val_groups = set(ordered_groups[n_train:n_train + n_val])
    test_groups = set(ordered_groups[n_train + n_val:])

    train_df = df[df["_group"].isin(train_groups)].copy().reset_index(drop=True)
    val_df = df[df["_group"].isin(val_groups)].copy().reset_index(drop=True)
    test_df = df[df["_group"].isin(test_groups)].copy().reset_index(drop=True)

    print(f"Splits -> Treino: {len(train_df)} txs ({len(train_groups)} estabs) | Val: {len(val_df)} txs ({len(val_groups)} estabs) | Test: {len(test_df)} txs ({len(test_groups)} estabs)")

    development = pd.concat([train_df, val_df], ignore_index=True)
    labels = sorted(df["category"].unique())

    X_dev = development[["description_norm"]].copy()
    y_dev = development["category"].astype(str)
    groups_dev = development["_group"]

    splitter = StratifiedGroupKFold(n_splits=CV_SPLITS, shuffle=True, random_state=RANDOM_STATE)
    candidates = candidate_specs()
    cv_results = []

    splits = list(splitter.split(X_dev, y_dev, groups=groups_dev))
    for spec in candidates:
        fold_results = []
        for fold_num, (tr_idx, val_idx) in enumerate(splits, 1):
            X_tr, X_v = X_dev.iloc[tr_idx], X_dev.iloc[val_idx]
            y_tr, y_v = y_dev.iloc[tr_idx], y_dev.iloc[val_idx]

            model = build_model(spec, random_state=RANDOM_STATE)
            started = perf_counter()
            model.fit(X_tr, y_tr)
            preds = model.predict(X_v)
            duration = perf_counter() - started

            row_met = calculate_metrics(y_v.tolist(), preds.tolist(), labels)
            gt_truth, gt_preds, _ = collapse_by_group(
                development.iloc[val_idx].assign(category=y_v.values), preds
            )
            group_met = calculate_metrics(gt_truth, gt_preds, labels)
            fold_results.append({
                "fold": fold_num,
                "fit_predict_seconds": duration,
                "group_metrics": {k: v for k, v in group_met.items() if k != "classification_report"},
            })

        group_f1 = [item["group_metrics"]["f1_macro"] for item in fold_results]
        cv_results.append({
            "name": spec["name"],
            "spec": spec,
            "cv_group_f1_macro_mean": float(pd.Series(group_f1).mean()),
            "cv_group_f1_macro_std": float(pd.Series(group_f1).std(ddof=0)),
        })

    best_candidate = max(cv_results, key=lambda x: x["cv_group_f1_macro_mean"])
    selected_spec = best_candidate["spec"]
    print(f"Melhor candidato CV: {selected_spec['name']} (F1 Macro: {best_candidate['cv_group_f1_macro_mean']:.4f})")

    final_model = build_model(selected_spec, random_state=RANDOM_STATE)
    t0 = perf_counter()
    final_model.fit(X_dev, y_dev)
    fit_time = perf_counter() - t0

    X_test = test_df[["description_norm"]].copy()
    y_test = test_df["category"].astype(str)

    t0 = perf_counter()
    test_preds = final_model.predict(X_test)
    pred_time = perf_counter() - t0

    test_row_metrics = calculate_metrics(y_test.tolist(), test_preds.tolist(), labels)
    g_truth, g_preds, _ = collapse_by_group(test_df.assign(category=y_test.values), test_preds)
    test_group_metrics = calculate_metrics(g_truth, g_preds, labels)

    print(f"Teste Group F1 Macro: {test_group_metrics['f1_macro']:.4f} | Accuracy: {test_row_metrics['accuracy']:.4f}")

    mlflow.set_experiment(experiment_name)
    with mlflow.start_run(run_name=f"run-{dataset_version}") as run:
        mlflow.set_tags({"dataset_version": dataset_version, "model_algorithm": selected_spec["algorithm"]})
        mlflow.log_params({
            "selected_candidate": selected_spec["name"],
            "algorithm": selected_spec["algorithm"],
            "representation": selected_spec["representation"],
            "total_transactions": len(df),
            "unique_merchants": len(unique_groups),
            "train_merchants": len(train_groups),
            "test_merchants": len(test_groups),
        })
        mlflow.log_metrics({
            "cv_group_f1_macro_mean": best_candidate["cv_group_f1_macro_mean"],
            "test_accuracy": test_row_metrics["accuracy"],
            "test_precision_macro": test_row_metrics["precision_macro"],
            "test_recall_macro": test_row_metrics["recall_macro"],
            "test_f1_macro": test_row_metrics["f1_macro"],
            "test_group_f1_macro": test_group_metrics["f1_macro"],
            "fit_seconds": fit_time,
            "prediction_seconds": pred_time,
        })
        mlflow.sklearn.log_model(
            final_model,
            "model",
            serialization_format="cloudpickle",
        )
        print(f"MLflow Run ID: {run.info.run_id}")

if __name__ == "__main__":
    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    run_experiment_with_csv(
        "data/synthetic/transacoes_bancarias_15000.csv",
        "finapp-baseline-700-establishments",
        "v1-baseline"
    )
    run_experiment_with_csv(
        "data/synthetic/transacoes_bancarias_expandido_10k.csv",
        "finapp-expanded-10000-establishments",
        "v3-expanded-10k"
    )
