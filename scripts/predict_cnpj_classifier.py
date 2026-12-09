"""Run isolated inference with the CNPJ candidate model."""
import argparse
from pathlib import Path

import joblib
import pandas as pd

from finapp_common.ml.inference import suggest_category


def predict(name: str, model_dir: Path):
    model = joblib.load(model_dir / "model.joblib")
    result = suggest_category(name, model, "cnpj-business-2026-11")
    if name.strip() and hasattr(model, "predict_proba"):
        probabilities = model.predict_proba(pd.DataFrame({"description_norm": [name]}))[0]
        result["probabilidades"] = dict(zip(model.classes_.tolist(), map(float, probabilities)))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("nome")
    parser.add_argument("--model-dir", type=Path, default=Path("models/cnpj_business_classifier"))
    args = parser.parse_args()
    print(predict(args.nome, args.model_dir))
