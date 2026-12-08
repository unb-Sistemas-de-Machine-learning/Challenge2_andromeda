"""Build and evaluate an isolated CNAE-labelled recipient classifier."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

import duckdb
import joblib
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix

from finapp_common.ml.datasets import CATEGORY_MAP
from finapp_common.ml.families import normalize_name
from finapp_common.ml.modeling import build_model, calculate_metrics


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "cnpjaberto/cnpj-dados-receita-brasil-2026-11"
BASE = f"https://huggingface.co/datasets/{SOURCE}/resolve/main"
CATEGORIES = list(CATEGORY_MAP)
SEED = 42


def category_for(primary, secondary, mapping):
    main = mapping.get(re.sub(r"\D", "", str(primary or "")))
    if main:
        return main
    for code in str(secondary or "").split(","):
        match = mapping.get(re.sub(r"\D", "", code))
        if match:
            return match
    return "OUTRAS_DESPESAS"


def fetch_remote(per_class):
    """Read only selected fields from one documented establishment shard and matching companies."""
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs")
    rules = json.loads((ROOT / "config/cnpj_cnaes_2026_11.json").read_text(encoding="utf-8"))
    codes = pd.DataFrame([{"codigo": code, "categoria": item["categoria"]} for code, item in rules["cnaes"].items()])
    con.register("rules", codes)
    establishments = f"{BASE}/estabelecimentos/estabelecimentos0.parquet"
    companies = [f"{BASE}/empresas/empresas{i}.parquet" for i in range(10)]
    # Deterministic bounded sample, including the residual class. The remote scan
    # projects only fields needed for labelling, audit, and company identity.
    con.execute("""
        CREATE TEMP TABLE bounded AS
        SELECT cnpj_basico, cnpj_ordem, cnpj_dv, identificador_matriz_filial,
               nome_fantasia, situacao_cadastral, cnae_fiscal_principal,
               cnae_fiscal_secundaria
        FROM read_parquet(?)
        WHERE situacao_cadastral = '02'
        LIMIT 150000
    """, [establishments])
    print("Estabelecimentos ativos consultados:", con.execute("SELECT count(*) FROM bounded").fetchone()[0], flush=True)
    con.execute("""
        CREATE TEMP TABLE sampled AS
        SELECT s.cnpj_basico, s.cnpj_ordem, s.cnpj_dv,
               s.identificador_matriz_filial, s.nome_fantasia,
               s.situacao_cadastral, s.cnae_fiscal_principal,
               s.cnae_fiscal_secundaria,
               coalesce(r.categoria, 'OUTRAS_DESPESAS') AS initial_category
        FROM bounded AS s
        LEFT JOIN rules r ON s.cnae_fiscal_principal = r.codigo
        WHERE s.situacao_cadastral = '02'
        QUALIFY row_number() OVER (
            PARTITION BY coalesce(r.categoria, 'OUTRAS_DESPESAS')
            ORDER BY hash(s.cnpj_basico, s.cnpj_ordem, 42)
        ) <= ?
    """, [per_class])
    print("Estabelecimentos amostrados:", con.execute("SELECT count(*) FROM sampled").fetchone()[0], flush=True)
    # The small selected set is joined to the ten official company shards.
    con.execute("CREATE TEMP TABLE companies AS SELECT cnpj_basico, razao_social FROM read_parquet(?) WHERE cnpj_basico IN (SELECT cnpj_basico FROM sampled)", [companies])
    print("Empresas relacionadas:", con.execute("SELECT count(*) FROM companies").fetchone()[0], flush=True)
    frame = con.execute("""
        SELECT s.*, c.razao_social FROM sampled s
        LEFT JOIN companies c USING (cnpj_basico)
    """).df()
    con.close()
    return frame


def prepare(frame, mapping):
    audit = Counter()
    rows = []
    for row in frame.to_dict("records"):
        audit["obtidos"] += 1
        fantasy = str(row.get("nome_fantasia") or "").strip()
        legal = str(row.get("razao_social") or "").strip()
        # pandas may represent missing text as NA/NaN.
        if fantasy.lower() in {"nan", "none", "<na>"}:
            fantasy = ""
        if legal.lower() in {"nan", "none", "<na>"}:
            legal = ""
        if re.search(r"[a-z]", normalize_name(fantasy)):
            audit["fantasia_disponivel"] += 1
        if re.search(r"[a-z]", normalize_name(legal)):
            audit["razao_social_disponivel"] += 1
        name = fantasy if re.search(r"[a-z]", normalize_name(fantasy)) else legal
        normalized = normalize_name(name)
        if not normalized or not re.search(r"[a-z]", normalized):
            audit["nomes_invalidos"] += 1
            continue
        source_name = "fantasia" if name == fantasy else "razao_social"
        audit[source_name] += 1
        category = category_for(row["cnae_fiscal_principal"], row["cnae_fiscal_secundaria"], mapping)
        rows.append({
            "destinatario": name, "destinatario_normalizado": normalized,
            "nome_fantasia": fantasy, "razao_social": legal,
            "categoria_id": CATEGORIES.index(category) + 1, "categoria": category,
            "cnae_principal": row["cnae_fiscal_principal"],
            "cnaes_secundarios": row["cnae_fiscal_secundaria"],
            "cnpj_basico": row["cnpj_basico"], "cnpj_ordem": row["cnpj_ordem"],
            "cnpj_dv": row["cnpj_dv"],
            "identificador_matriz_filial": row["identificador_matriz_filial"],
            "situacao_cadastral": row["situacao_cadastral"], "fonte": SOURCE,
        })
    data = pd.DataFrame(rows)
    if data.empty:
        raise ValueError("Nenhum nome utilizável na amostra")
    before = len(data)
    data = data.drop_duplicates(subset=["cnpj_basico", "cnpj_ordem", "cnpj_dv", "destinatario_normalizado"])
    audit["duplicados"] = before - len(data)
    # An identical name with conflicting CNAE labels cannot provide an unambiguous target.
    conflicts = data.groupby("destinatario_normalizado")["categoria"].nunique()
    bad_names = set(conflicts[conflicts > 1].index)
    audit["nomes_ambiguos"] = int(data.destinatario_normalizado.isin(bad_names).sum())
    data = data[~data.destinatario_normalizado.isin(bad_names)].copy()
    audit["mantidos"] = len(data)
    return data, dict(audit)


def split_grouped(data):
    """Connected components of company IDs and normalized names never cross splits."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]

    def union(a, b):
        parent[find(a)] = find(b)

    for row in data.itertuples():
        union("company:" + row.cnpj_basico, "name:" + row.destinatario_normalizado)
    data = data.copy()
    data["grupo_split"] = [find("company:" + x) for x in data.cnpj_basico]
    groups = sorted(data.grupo_split.unique())
    allocation = {}
    for group in groups:
        n = int(hashlib.sha256(f"{SEED}:{group}".encode()).hexdigest()[:8], 16) % 100
        allocation[group] = "train" if n < 70 else "validation" if n < 85 else "test"
    data["split"] = data.grupo_split.map(allocation)
    for a in ("train", "validation", "test"):
        for b in ("train", "validation", "test"):
            if a < b:
                assert set(data.loc[data.split == a, "cnpj_basico"]).isdisjoint(data.loc[data.split == b, "cnpj_basico"])
                assert set(data.loc[data.split == a, "destinatario_normalizado"]).isdisjoint(data.loc[data.split == b, "destinatario_normalizado"])
    return data


def train(data, model_dir):
    labels = CATEGORIES
    scores = {}
    candidates = [
        {"name": "logreg_char24", "representation": "char24", "algorithm": "logistic_regression", "C": 1.0, "class_weight": None},
        {"name": "logreg_char24_balanced", "representation": "char24", "algorithm": "logistic_regression", "C": 1.0, "class_weight": "balanced"},
    ]
    partitions = {name: data[data.split == name] for name in ("train", "validation", "test")}
    if any(part.empty or set(part.categoria) != set(labels) for part in partitions.values()):
        raise ValueError("A amostra não tem as sete classes em cada partição; aumente --per-class")
    def xy(part):
        return pd.DataFrame({"description_norm": part.destinatario.tolist()}), part.categoria.tolist()
    x_train, y_train = xy(partitions["train"])
    x_val, y_val = xy(partitions["validation"])
    x_test, y_test = xy(partitions["test"])
    for spec in candidates:
        model = build_model(spec, SEED).fit(x_train, y_train)
        scores[spec["name"]] = calculate_metrics(y_val, model.predict(x_val), labels)
    chosen = max(candidates, key=lambda s: scores[s["name"]]["f1_macro"])
    model = build_model(chosen, SEED).fit(pd.concat([x_train, x_val], ignore_index=True), y_train + y_val)
    predictions = model.predict(x_test)
    metrics = calculate_metrics(y_test, predictions, labels)
    metrics["confusion_matrix"] = confusion_matrix(y_test, predictions, labels=labels).tolist()
    model_dir.mkdir(parents=True, exist_ok=False)
    joblib.dump(model, model_dir / "model.joblib")
    metadata = {"source": SOURCE, "seed": SEED, "feature_columns": ["description_norm"], "categories": {str(i + 1): name for i, name in enumerate(labels)}, "chosen_spec": chosen, "validation": scores, "test": metrics, "split_counts": {name: dict(Counter(part.categoria)) for name, part in partitions.items()}, "preprocessing": "TransactionTextFeatures; NFKC text normalization"}
    (model_dir / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-class", type=int, default=400)
    args = parser.parse_args()
    rules = json.loads((ROOT / "config/cnpj_cnaes_2026_11.json").read_text(encoding="utf-8"))
    mapping = {code: value["categoria"] for code, value in rules["cnaes"].items()}
    raw = fetch_remote(args.per_class)
    data, audit = prepare(raw, mapping)
    audit["estabelecimentos_ativos_consultados"] = 150000
    audit["amostra_inicial_por_classe"] = dict(Counter(raw.initial_category))
    data = split_grouped(data)
    out = ROOT / "data/processed/cnpj_business_2026_11"
    out.mkdir(parents=True, exist_ok=False)
    data.to_csv(out / "dataset.csv", index=False)
    data.to_parquet(out / "dataset.parquet", index=False)
    audit.update({"por_categoria": dict(Counter(data.categoria)), "percentuais": {name: round(100 * count / len(data), 2) for name, count in Counter(data.categoria).items()}, "empresas_distintas": int(data.cnpj_basico.nunique()), "estabelecimentos_distintos": int(data[["cnpj_basico", "cnpj_ordem", "cnpj_dv"]].drop_duplicates().shape[0]), "cnaes_por_categoria": {name: sorted(code for code, cat in mapping.items() if cat == name) for name in CATEGORIES}})
    (out / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    model_dir = ROOT / "models/cnpj_business_classifier"
    metadata = train(data, model_dir)
    print(json.dumps({"audit": audit, "chosen": metadata["chosen_spec"], "test": {k: metadata["test"][k] for k in ("accuracy", "f1_macro", "f1_weighted")}, "model_dir": str(model_dir)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
