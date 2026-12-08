"""Run inside Airflow to compare registered models on the fixed synthetic test."""
from io import BytesIO
import json
from pathlib import Path

import mlflow.sklearn
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, classification_report, confusion_matrix

from finapp_common.ml.datasets import build_training_artifacts, CATEGORY_MAP


LABELS = list(CATEGORY_MAP)
SOURCE = Path("/opt/airflow/training-source/transacoes_bancarias_15000.csv")
MODELS = {
    "accepted_previous": "models:/finapp-recipient-family-experimental/1",
    "synthetic_plus_cnpj": "models:/finapp-recipient-synthetic-cnpj-candidate/1",
}


def main():
    artifacts, manifest = build_training_artifacts(SOURCE.read_bytes(), str(SOURCE), LABELS)
    if manifest["dataset_version"] != "v3-7e3c17df7421":
        raise ValueError("Dataset sintético divergente")
    test = pd.read_csv(BytesIO(artifacts["test.csv"]))[["description_norm", "category"]].drop_duplicates()
    report = {"dataset_version": manifest["dataset_version"], "source_sha256": manifest["source_sha256"], "test_names": len(test), "models": {}}
    for key, uri in MODELS.items():
        model = mlflow.sklearn.load_model(uri)
        predicted = model.predict(test[["description_norm"]])
        report["models"][key] = {
            "uri": uri,
            "accuracy": float(accuracy_score(test.category, predicted)),
            "macro_f1": float(f1_score(test.category, predicted, labels=LABELS, average="macro", zero_division=0)),
            "per_category": classification_report(test.category, predicted, labels=LABELS, output_dict=True, zero_division=0),
            "confusion_matrix": confusion_matrix(test.category, predicted, labels=LABELS).tolist(),
        }
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
