"""Compare a Cadastur increment on the unchanged synthetic holdout and private real CSV."""
from io import BytesIO
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from finapp_common.ml.datasets import build_training_artifacts, CATEGORY_MAP
from finapp_common.ml.families import family_key, normalize_name
from finapp_common.ml.modeling import KnownNameHybrid, build_model
from scripts.train_augmented_recipient import SPEC, unique


ROOT = Path(__file__).resolve().parents[1]
LABELS = list(CATEGORY_MAP)


def evaluate(model, frame):
    predicted = model.predict(frame[["description_norm"]])
    present = [c for c in LABELS if c in set(frame.category)]
    return {
        "rows": len(frame),
        "accuracy": float(accuracy_score(frame.category, predicted)),
        "macro_f1_present": float(f1_score(frame.category, predicted, labels=present, average="macro", zero_division=0)),
        "macro_f1_seven": float(f1_score(frame.category, predicted, labels=LABELS, average="macro", zero_division=0)),
        "per_category": classification_report(frame.category, predicted, labels=LABELS, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(frame.category, predicted, labels=LABELS).tolist(),
    }


def main():
    artifacts, manifest = build_training_artifacts((ROOT / "data/synthetic/transacoes_bancarias_15000.csv").read_bytes(), "local", LABELS)
    if manifest["dataset_version"] != "v3-7e3c17df7421":
        raise ValueError("Dataset sintético divergente")
    test = pd.read_csv(BytesIO(artifacts["test.csv"]))[["description_norm", "category"]].drop_duplicates()
    real = pd.read_csv(ROOT / "dadossensiveis/teste_empresas_rotuladas.csv", dtype={"description_norm": str, "category": str})
    prior_path = ROOT / "models/recipient_synthetic_plus_cnpj"
    prior = joblib.load(prior_path / "model.joblib")
    prior_families = {family_key(x) for x in prior.lookup_}
    unseen_test = test[~test.description_norm.map(lambda x: family_key(x) in prior_families)].copy()
    unseen_real = real[~real.description_norm.map(lambda x: family_key(x) in prior_families)].copy()
    baseline_path = ROOT / "dadossensiveis/avaliacao_modelo_extratos.json"
    baseline_real = json.loads(baseline_path.read_text(encoding="utf8"))
    development = unique(pd.concat([pd.read_csv(BytesIO(artifacts[name + ".csv"])) for name in ("train", "validation")], ignore_index=True))
    cnpj = pd.read_csv(ROOT / "data/processed/cnpj_business_2026_11_clean/dataset.csv").rename(columns={"destinatario": "description_norm", "categoria": "category"})
    cnpj = unique(cnpj)
    cnpj = cnpj[cnpj.key.ne("")].copy()
    real_families = {family_key(x) for x in real.description_norm}
    synthetic_families = {family_key(x) for x in development.description_norm}
    cnpj = cnpj[~cnpj.description_norm.map(lambda x: family_key(x) in real_families or family_key(x) in synthetic_families)].copy()
    import hashlib
    cnpj["rank"] = cnpj.description_norm.map(lambda x: hashlib.sha256(f"42:{normalize_name(x)}".encode()).hexdigest())
    cnpj = cnpj.sort_values("rank").groupby("category", group_keys=False).head(30)
    known = unique(pd.concat([development, cnpj], ignore_index=True))
    cadastur = pd.read_csv(ROOT / "data/processed/cadastur_agencies_2026_q3/dataset.csv").rename(columns={"destinatario": "description_norm", "categoria": "category"})
    forbidden = {family_key(x) for x in pd.concat([known.description_norm, test.description_norm, real.description_norm])}
    cadastur = cadastur[~cadastur.description_norm.map(lambda x: family_key(x) in forbidden)].copy()
    cadastur["key"] = cadastur.description_norm.map(normalize_name)
    cadastur = cadastur.drop_duplicates("key").sort_values("key").head(100)
    train = pd.concat([known[["description_norm", "category"]], cadastur[["description_norm", "category"]]], ignore_index=True)
    model = KnownNameHybrid(build_model(SPEC, 42)).fit(train[["description_norm"]], train.category)
    out = ROOT / "models/recipient_synthetic_cnpj_cadastur_candidate"
    out.mkdir(parents=True, exist_ok=False)
    joblib.dump(model, out / "model.joblib")
    public = {"source_version": manifest["dataset_version"], "cadastur_added": len(cadastur), "prior_synthetic_cnpj": evaluate(prior, test), "candidate_cadastur": evaluate(model, test), "family_unseen_prior": evaluate(prior, unseen_test), "family_unseen_cadastur": evaluate(model, unseen_test), "limitation": "The complete synthetic test was previously inspected and 13 of its 105 names share a family with the prior model's lookup."}
    private = {"prior_registered": baseline_real["teste_completo"], "prior_synthetic_cnpj": evaluate(prior, real), "candidate_cadastur": evaluate(model, real), "family_unseen_prior": evaluate(prior, unseen_real), "family_unseen_cadastur": evaluate(model, unseen_real), "limitation": "The private holdout was previously inspected and 9 of its 67 distinct names share a family with the prior model's lookup."}
    (out / "evaluation.json").write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding="utf8")
    (ROOT / "dadossensiveis/avaliacao_incremento_cadastur.json").write_text(json.dumps(private, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"cadastur_added": len(cadastur), "synthetic_test": {k: {n: round(v[n], 4) for n in ("accuracy", "macro_f1_present")} for k,v in public.items() if isinstance(v,dict)}, "real_test": {k: {n: round(v[n], 4) for n in ("accuracy", "macro_f1_present")} for k,v in private.items() if k != "prior_registered" and isinstance(v,dict)}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
