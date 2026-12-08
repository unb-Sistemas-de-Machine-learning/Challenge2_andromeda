"""Remove civil-name recipients and publish the requested two-column dataset."""
import json
from pathlib import Path
import re

import pandas as pd

from scripts.train_cnpj_classifier import ROOT, SOURCE, split_grouped, train
from finapp_common.ml.families import normalize_name

BUSINESS = re.compile(r"\b(mercado|mercadinho|supermercado|restaurante|pizzaria|padaria|cafe|lanchonete|bar|construtora|engenharia|consultoria|servicos|escola|colegio|universidade|curso|clinica|hospital|farmacia|drogaria|laboratorio|odontologia|saude|turismo|hotel|posto|transportes|logistica|comercio|loja|shopping|academia|studio|imobiliaria|auto|tecnologia|sistemas|alimentos|distribuidora|industria|manutencao|limpeza|eventos|entretenimento|concretos|terraplanagem|educacao|reabilitacao|medicos|sabor|carne|pecas|associados|gestao)\b")
LEGAL_FORM = re.compile(r"\b(ltda|eireli|sa|s a|s a s|s a u|sociedade|cooperativa|associacao|consorcio)\b")
CNPJ_PREFIX = re.compile(r"^\d{2}\.\d{3}\.\d{3}\b")


def business_name(row):
    fantasy = str(row.nome_fantasia or "").strip()
    legal = str(row.razao_social or "").strip()
    nf, nl = normalize_name(fantasy), normalize_name(legal)
    if fantasy and not nf:
        fantasy = ""
    if CNPJ_PREFIX.match(fantasy) or CNPJ_PREFIX.match(legal):
        return None
    if len(nf.split()) >= 3 and not BUSINESS.search(nf) and nl.startswith(nf + " "):
        return None
    words = nl.split()
    first_business = next((i for i, word in enumerate(words) if BUSINESS.fullmatch(word)), len(words))
    if not fantasy and first_business >= 3 and first_business < len(words):
        return None
    if fantasy and BUSINESS.search(nf):
        return fantasy
    if fantasy and LEGAL_FORM.search(nl) and len(nf.split()) <= 2:
        return fantasy
    if LEGAL_FORM.search(nl) and BUSINESS.search(nl):
        return legal
    return None


def main():
    old = pd.read_parquet(ROOT / "data/processed/cnpj_business_2026_11/dataset.parquet").fillna("")
    old["nome_limpo"] = old.apply(business_name, axis=1)
    clean = old[old.nome_limpo.notna()].copy()
    clean["destinatario"] = clean.nome_limpo
    clean["destinatario_normalizado"] = clean.destinatario.map(normalize_name)
    clean = clean.drop_duplicates(["cnpj_basico", "destinatario_normalizado", "categoria"])
    clean = split_grouped(clean)
    out = ROOT / "data/processed/cnpj_business_2026_11_clean"
    out.mkdir(parents=True, exist_ok=False)
    public = clean[["destinatario", "categoria"]]
    public.to_csv(out / "dataset.csv", index=False)
    public.to_parquet(out / "dataset.parquet", index=False)
    model = ROOT / "models/cnpj_business_classifier_clean"
    metadata = train(clean, model)
    audit = {"fonte": SOURCE, "entrada": len(old), "removidos": len(old)-len(clean), "mantidos": len(clean), "por_categoria": clean.categoria.value_counts().to_dict(), "colunas_publicadas": list(public.columns), "filtro": "nome comercial com termo de atividade; marca curta com forma societaria; razao social com forma societaria e termo de atividade; exclui prefixo CNPJ e nomes civis sem indicador comercial", "teste": {k:metadata["test"][k] for k in ("accuracy", "f1_macro", "f1_weighted")}}
    (out / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(audit, ensure_ascii=False))


if __name__ == "__main__":
    main()
