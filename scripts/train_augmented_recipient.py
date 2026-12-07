"""Retrain the established family model with optional clean CNPJ augmentation."""
import hashlib
from io import BytesIO
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

from finapp_common.ml.datasets import build_training_artifacts, CATEGORY_MAP
from finapp_common.ml.families import family_key, normalize_name
from finapp_common.ml.modeling import KnownNameHybrid, build_model


ROOT = Path(__file__).resolve().parents[1]
SPEC = {"name": "svm_combined_c1_min_df1", "algorithm": "linear_svm", "representation": "combined", "C": 1.0, "min_df": 1}
LABELS = list(CATEGORY_MAP)


def unique(frame):
    frame = frame[["description_norm", "category"]].drop_duplicates().copy()
    frame["key"] = frame.description_norm.map(normalize_name)
    conflicts = frame.groupby("key").category.nunique()
    if (conflicts > 1).any():
        raise ValueError("Rótulos contraditórios para o mesmo nome")
    return frame.drop_duplicates("key")


def evaluate(model, data):
    prediction = model.predict(data[["description_norm"]])
    present = [label for label in LABELS if label in set(data.category)]
    unique_data = data.assign(prediction=prediction).drop_duplicates("description_norm")
    return {"rows": len(data), "accuracy": float(accuracy_score(data.category, prediction)), "macro_f1": float(f1_score(data.category, prediction, labels=LABELS, average="macro", zero_division=0)), "macro_f1_present": float(f1_score(data.category, prediction, labels=present, average="macro", zero_division=0)), "unique_accuracy": float(accuracy_score(unique_data.category, unique_data.prediction)), "unique_macro_f1_present": float(f1_score(unique_data.category, unique_data.prediction, labels=present, average="macro", zero_division=0))}, prediction


def main():
    source = ROOT / "data/synthetic/transacoes_bancarias_15000.csv"
    artifacts, manifest = build_training_artifacts(source.read_bytes(), str(source), LABELS)
    if manifest["dataset_version"] != "v3-7e3c17df7421":
        raise ValueError("Versão sintética inesperada")
    parts = {name: unique(pd.read_csv(BytesIO(artifacts[name + ".csv"]))) for name in ("train", "validation")}
    real = pd.read_csv(ROOT / "dadossensiveis/teste_empresas_rotuladas.csv", dtype={"description_norm": str, "category": str})
    if real.category.isna().any() or not real.category.isin(LABELS).all():
        raise ValueError("Extrato sem rótulos válidos")
    real_families = {family_key(x) for x in real.description_norm}
    cnpj = pd.read_csv(ROOT / "data/processed/cnpj_business_2026_11_clean/dataset.csv").rename(columns={"destinatario": "description_norm", "categoria": "category"})
    cnpj = unique(cnpj)
    cnpj = cnpj[cnpj.key.ne("")].copy()
    synthetic = unique(pd.concat([parts["train"], parts["validation"]]))
    synthetic_families = {family_key(x) for x in synthetic.description_norm}
    before = len(cnpj)
    cnpj = cnpj[~cnpj.description_norm.map(lambda x: family_key(x) in real_families or family_key(x) in synthetic_families)].copy()
    family_excluded = before - len(cnpj)
    cnpj["rank"] = cnpj.description_norm.map(lambda x: hashlib.sha256(f"42:{normalize_name(x)}".encode()).hexdigest())
    cnpj = cnpj.sort_values("rank").groupby("category", group_keys=False).head(30)
    augmented = unique(pd.concat([synthetic, cnpj], ignore_index=True))
    baseline = KnownNameHybrid(build_model(SPEC, 42)).fit(synthetic[["description_norm"]], synthetic.category)
    candidate = KnownNameHybrid(build_model(SPEC, 42)).fit(augmented[["description_norm"]], augmented.category)
    baseline_metrics, base_pred = evaluate(baseline, real)
    candidate_metrics, candidate_pred = evaluate(candidate, real)
    out = ROOT / "models/recipient_synthetic_plus_cnpj"
    out.mkdir(parents=True, exist_ok=False)
    joblib.dump(candidate, out / "model.joblib")
    result = {"source_version": manifest["dataset_version"], "source_sha256": manifest["source_sha256"], "model_spec": SPEC, "synthetic_development_names": len(synthetic), "cnpj_initial_names": before, "cnpj_added_names": len(cnpj), "cnpj_added_by_category": cnpj.category.value_counts().to_dict(), "cnpj_excluded_due_to_synthetic_or_real_family": family_excluded, "cnpj_excluded_by_class_cap": before-family_excluded-len(cnpj), "real_evaluation_status": "exploratory_previously_inspected", "baseline_retrained": baseline_metrics, "candidate": candidate_metrics, "historical_registered_accuracy": 0.34051724137931033, "historical_registered_macro_f1_present_classes": 0.3061486682976618}
    (out / "metadata.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    private = ROOT / "dadossensiveis"
    predictions = real[["description_norm", "category"]].copy()
    predictions["baseline_retrained"] = base_pred
    predictions["synthetic_plus_cnpj"] = candidate_pred
    predictions.to_csv(private / "previsoes_sintetico_mais_cnpj_extratos.csv", index=False)
    (private / "avaliacao_sintetico_mais_cnpj_extratos.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
