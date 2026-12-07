"""Conservative recipient-only inference for an experimental classifier."""

import pandas as pd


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

    category = str(model.predict(pd.DataFrame({"description_norm": [name]}))[0])
    return {"categoria": category, "versao_modelo": model_version, "requer_revisao": True}
