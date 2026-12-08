"""Independent inference for the synthetic-plus-CNPJ candidate."""
import argparse
from pathlib import Path

import joblib

from finapp_common.ml.inference import suggest_category


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destinatario")
    parser.add_argument("--model-dir", type=Path, default=Path("models/recipient_synthetic_plus_cnpj"))
    args = parser.parse_args()
    model = joblib.load(args.model_dir / "model.joblib")
    print(suggest_category(args.destinatario, model, "synthetic-v3-plus-cnpj-2026-11"))
