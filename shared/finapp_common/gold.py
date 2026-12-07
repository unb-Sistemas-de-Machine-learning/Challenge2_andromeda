"""Model-output validation for the Silver-to-Gold boundary."""

from typing import Any

from .contracts import GoldInput, GoldPrediction


def build_gold_predictions(
    transactions: list[GoldInput],
    model_output: Any,
    model_name: str,
    model_version: str,
    pipeline_run_id: str,
    active_categories: set[str],
) -> list[GoldPrediction]:
    if hasattr(model_output, "columns") and hasattr(model_output, "to_dict"):
        if "category" not in model_output.columns:
            raise ValueError("Classifier output must include a 'category' column.")
        rows = model_output.to_dict(orient="records")
    elif hasattr(model_output, "tolist"):
        rows = model_output.tolist()
    else:
        rows = model_output

    if not isinstance(rows, (list, tuple)) or len(rows) != len(transactions):
        raise ValueError("Classifier output must contain one result per transaction.")

    predictions: list[GoldPrediction] = []
    for transaction, row in zip(transactions, rows, strict=True):
        if isinstance(row, dict):
            unexpected = set(row) - {"category", "confidence"}
            if unexpected:
                raise ValueError("Classifier output contains unsupported fields.")
            category = row.get("category")
            confidence = row.get("confidence")
        else:
            category = row
            confidence = None

        if not isinstance(category, str) or category not in active_categories:
            raise ValueError("Classifier returned a category outside the active catalog.")

        predictions.append(
            GoldPrediction(
                transaction_id=transaction.transaction_id,
                category=category,
                confidence=confidence,
                model_name=model_name,
                model_version=model_version,
                pipeline_run_id=pipeline_run_id,
            )
        )

    return predictions
