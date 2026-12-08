"""Compare registered recipient classifiers on identical synthetic recipients.

Run inside the Airflow scheduler container, where MLflow and SILO are configured.
The v3 holdout was inspected previously: this is a diagnostic, not a blind test.
"""

import json
import os

import mlflow
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold

from finapp_common.ml.families import family_key
from finapp_common.ml.improvement import load_data, unique_recipients
from finapp_common.ml.modeling import build_model
from finapp_common.storage import s3_client


OLD_URI = "models:/finapp-recipient-source-labels-experimental/1"
NEW_URI = "models:/finapp-recipient-family-experimental/1"
SEED = 42


def main():
    mlflow.set_tracking_uri(os.environ["MLFLOW_TRACKING_URI"])
    latest, manifest, parts = load_data(s3_client())
    old = mlflow.sklearn.load_model(OLD_URI)
    new = mlflow.sklearn.load_model(NEW_URI)
    development_rows = pd.concat([parts["train"], parts["validation"]], ignore_index=True)
    development = unique_recipients(development_rows)
    test = unique_recipients(parts["test"])
    labels = sorted(test["category"].unique())
    y = test["category"].to_numpy()
    old_prediction = old.predict(test[["description_norm"]])
    new_prediction = new.predict(test[["description_norm"]])

    def metrics(truth, prediction):
        return {
            "accuracy": float(accuracy_score(truth, prediction)),
            "f1_macro": float(f1_score(truth, prediction, labels=labels, average="macro")),
        }

    development_families = {family_key(name) for name in development["description_norm"]}
    unseen = np.asarray([
        family_key(name) not in development_families
        for name in test["description_norm"]
    ])
    family_indices = {}
    for index, name in enumerate(test["description_norm"]):
        family_indices.setdefault(family_key(name), []).append(index)
    keys = list(family_indices)
    rng = np.random.default_rng(SEED)
    bootstrap = []
    for _ in range(500):
        indexes = np.concatenate([
            family_indices[keys[index]]
            for index in rng.integers(0, len(keys), size=len(keys))
        ])
        bootstrap.append(
            metrics(y[indexes], new_prediction[indexes])["f1_macro"]
            - metrics(y[indexes], old_prediction[indexes])["f1_macro"]
        )

    groups = development["description_norm"].map(family_key)
    folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    old_recipe_folds = []
    for train_indexes, valid_indexes in folds.split(
        development[["description_norm"]], development["category"], groups
    ):
        train_names = set(development.iloc[train_indexes]["description_norm"])
        train_rows = development_rows[
            development_rows["description_norm"].isin(train_names)
        ]
        model = build_model({
            "algorithm": "logistic_regression", "representation": "char24", "C": 1.0,
        }, random_state=SEED)
        model.fit(train_rows[["description_norm"]], train_rows["category"])
        predictions = model.predict(development.iloc[valid_indexes][["description_norm"]])
        old_recipe_folds.append(metrics(
            development.iloc[valid_indexes]["category"], predictions,
        )["f1_macro"])

    old_metrics = metrics(y, old_prediction)
    new_metrics = metrics(y, new_prediction)
    result = {
        "dataset_version": latest["dataset_version"],
        "source_sha256": manifest["source_sha256"],
        "status": "exploratory_holdout_previously_inspected",
        "old_model": OLD_URI,
        "new_model": NEW_URI,
        "test_recipients": len(test),
        "old_test": old_metrics,
        "new_test": new_metrics,
        "delta_test_f1_macro": new_metrics["f1_macro"] - old_metrics["f1_macro"],
        "paired_outcomes": {
            "both_correct": int(sum((old_prediction == y) & (new_prediction == y))),
            "old_only": int(sum((old_prediction == y) & (new_prediction != y))),
            "new_only": int(sum((old_prediction != y) & (new_prediction == y))),
            "both_wrong": int(sum((old_prediction != y) & (new_prediction != y))),
        },
        "unseen_family_recipients": int(unseen.sum()),
        "old_unseen_family": metrics(y[unseen], old_prediction[unseen]),
        "new_unseen_family": metrics(y[unseen], new_prediction[unseen]),
        "paired_family_bootstrap_95_percent_interval": [
            float(np.quantile(bootstrap, 0.025)),
            float(np.quantile(bootstrap, 0.975)),
        ],
        "old_training_recipe_family_cv_f1_folds": old_recipe_folds,
        "old_training_recipe_family_cv_f1_mean": float(np.mean(old_recipe_folds)),
    }
    mlflow.set_experiment("finapp-recipient-family-evaluation")
    with mlflow.start_run(run_name="verify-registered-versions-same-holdout") as run:
        mlflow.set_tags({"evaluation": "paired_exploratory_holdout", "blind_test": "false"})
        mlflow.log_params({"dataset_version": result["dataset_version"], "old_model": OLD_URI, "new_model": NEW_URI, "seed": SEED})
        mlflow.log_metrics({"old_test_group_f1_macro": old_metrics["f1_macro"], "new_test_group_f1_macro": new_metrics["f1_macro"], "delta_test_group_f1_macro": result["delta_test_f1_macro"], "old_recipe_family_cv_f1_mean": result["old_training_recipe_family_cv_f1_mean"]})
        mlflow.log_dict(result, "verification/paired_comparison.json")
        result["mlflow_run_id"] = run.info.run_id
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
