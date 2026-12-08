"""Evaluate one newly prepared source against the unchanged synthetic and real tests."""
import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path

import joblib
import pandas as pd
from finapp_common.ml.datasets import CATEGORY_MAP, build_training_artifacts
from finapp_common.ml.families import family_key, normalize_name
from finapp_common.ml.modeling import KnownNameHybrid, build_model
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from scripts.train_augmented_recipient import SPEC, unique

ROOT = Path(__file__).resolve().parents[1]
LABELS = list(CATEGORY_MAP)
SOURCES = {
    "osm_norte": "osm_norte_2026_12_07",
    "emec_design": "emec_design_subset_2026_12_07",
    "inep_pe": "inep_pe_schools_2026_12_07",
    "cultura_viva": "cultura_viva_spaces_2026_12_07",
    "mapa_cultura": "mapa_cultura_spaces_2026_12_07",
}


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


def main(source):
    artifacts, manifest = build_training_artifacts((ROOT / "data/synthetic/transacoes_bancarias_15000.csv").read_bytes(), "local", LABELS)
    if manifest["dataset_version"] != "v3-7e3c17df7421":
        raise ValueError("Dataset sintético divergente")
    test = pd.read_csv(BytesIO(artifacts["test.csv"]))[["description_norm", "category"]].drop_duplicates()
    real = pd.read_csv(ROOT / "dadossensiveis/teste_empresas_rotuladas.csv", dtype={"description_norm": str, "category": str})
    prior = joblib.load(ROOT / "models/recipient_synthetic_plus_cnpj/model.joblib")
    prior_families = {family_key(x) for x in prior.lookup_}
    unseen_test = test[~test.description_norm.map(lambda x: family_key(x) in prior_families)].copy()
    unseen_real = real[~real.description_norm.map(lambda x: family_key(x) in prior_families)].copy()
    development = unique(pd.concat([pd.read_csv(BytesIO(artifacts[name + ".csv"])) for name in ("train", "validation")], ignore_index=True))
    cnpj = pd.read_csv(ROOT / "data/processed/cnpj_business_2026_11_clean/dataset.csv").rename(columns={"destinatario": "description_norm", "categoria": "category"})
    cnpj = unique(cnpj)
    cnpj = cnpj[cnpj.key.ne("")].copy()
    real_families = {family_key(x) for x in real.description_norm}
    synthetic_families = {family_key(x) for x in development.description_norm}
    cnpj = cnpj[~cnpj.description_norm.map(lambda x: family_key(x) in real_families or family_key(x) in synthetic_families)].copy()
    cnpj["rank"] = cnpj.description_norm.map(lambda x: hashlib.sha256(f"42:{normalize_name(x)}".encode()).hexdigest())
    cnpj = cnpj.sort_values("rank").groupby("category", group_keys=False).head(30)
    known = unique(pd.concat([development, cnpj], ignore_index=True))
    extra = pd.read_csv(ROOT / "data/processed" / SOURCES[source] / "dataset.csv").rename(columns={"destinatario": "description_norm", "categoria": "category"})
    forbidden = {family_key(x) for x in pd.concat([known.description_norm, test.description_norm, real.description_norm])}
    extra = extra[~extra.description_norm.map(lambda x: family_key(x) in forbidden)].copy()
    extra["key"] = extra.description_norm.map(normalize_name)
    extra = extra.drop_duplicates("key").sort_values("key").head(100)
    if extra.empty:
        raise ValueError("Fonte sem nomes independentes para acrescentar")
    train = pd.concat([known[["description_norm", "category"]], extra[["description_norm", "category"]]], ignore_index=True)
    model = KnownNameHybrid(build_model(SPEC, 42)).fit(train[["description_norm"]], train.category)
    out = ROOT / f"models/recipient_synthetic_cnpj_{source}_candidate"
    out.mkdir(parents=True, exist_ok=False)
    joblib.dump(model, out / "model.joblib")
    public = {
        "source_version": manifest["dataset_version"], "added": len(extra),
        "prior_synthetic_cnpj": evaluate(prior, test), f"candidate_{source}": evaluate(model, test),
        "family_unseen_prior": evaluate(prior, unseen_test), f"family_unseen_{source}": evaluate(model, unseen_test),
        "limitation": "Previously inspected synthetic test; 13 of 105 names overlap prior lookup by family.",
    }
    private = {
        "prior_synthetic_cnpj": evaluate(prior, real), f"candidate_{source}": evaluate(model, real),
        "family_unseen_prior": evaluate(prior, unseen_real), f"family_unseen_{source}": evaluate(model, unseen_real),
        "limitation": "Previously inspected real test; 9 of 67 names overlap prior lookup by family.",
    }
    (out / "evaluation.json").write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding="utf8")
    (ROOT / f"dadossensiveis/avaliacao_incremento_{source}.json").write_text(json.dumps(private, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"source": source, "added": len(extra), "synthetic": {k: public[f"candidate_{source}"][k] for k in ("accuracy", "macro_f1_present")}, "real": {k: private[f"candidate_{source}"][k] for k in ("accuracy", "macro_f1_present")}}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", choices=SOURCES)
    main(parser.parse_args().source)
