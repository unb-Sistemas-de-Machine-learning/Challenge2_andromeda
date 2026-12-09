"""Conservative recipient-only inference for an experimental classifier."""

import pandas as pd

from ..gold import MODEL_LABELS

PRIMARY_MODEL_URI = "models:/finapp-recipient-primary@champion"


def load_primary_model():
    """Load the user-selected recipient model from the stable MLflow alias."""
    import mlflow.sklearn

    return mlflow.sklearn.load_model(PRIMARY_MODEL_URI)


def suggest_category(destinatario: str, model, model_version: str) -> dict:
    """Suggest a class while leaving every result subject to human review.

    No confidence threshold has been validated for acceptance or abstention.
    """
    if not isinstance(destinatario, str):
        raise TypeError("destinatario deve ser uma string")
    if not isinstance(model_version, str) or not model_version.strip():
        raise ValueError("model_version deve identificar o modelo carregado")
    name = " ".join(destinatario.split())
    if not name:
        return {"categoria": None, "versao_modelo": model_version, "requer_revisao": True}

    raw_category = str(model.predict(pd.DataFrame({"description_norm": [name]}))[0])
    category = MODEL_LABELS.get(raw_category, raw_category)
    return {"categoria": category, "versao_modelo": model_version, "requer_revisao": True}
