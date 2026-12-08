"""Prepare official ANP fuel retailers as transport recipients."""
import io
import json
from pathlib import Path
import re
import urllib.request

import pandas as pd

from finapp_common.ml.families import normalize_name


ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/arquivos-dados-cadastrais-dos-revendedores-varejistas-de-combustiveis-automotivos/dados-cadastrais-revendedores-varejistas-combustiveis-automoveis.csv"
OUTPUT = ROOT / "data/processed/anp_retailers_2026_12_07"
COMMERCIAL = re.compile(r"\b(?:POSTO|COMBUSTIVEIS|AUTO\s*POSTO|PETROLEO|REVENDEDORA|DISTRIBUIDORA|ABASTECIMENTO)\b")
LEGAL = re.compile(r"\b(?:LTDA|EIRELI|S/A|S A|SA|COOPERATIVA)\b")


def prepare(source):
    frame = pd.read_csv(io.BytesIO(source), sep=";", encoding="utf-8-sig", dtype=str, usecols=["RAZAOSOCIAL", "CNPJ"])
    counts = {"obtidos": len(frame)}
    frame = frame.dropna(subset=["RAZAOSOCIAL", "CNPJ"]).copy()
    frame["destinatario"] = frame.RAZAOSOCIAL.str.strip()
    frame["chave"] = frame.destinatario.map(normalize_name)
    valid = frame.CNPJ.str.replace(r"\D", "", regex=True).str.len().eq(14) & frame.destinatario.str.upper().str.contains(LEGAL) & frame.destinatario.str.upper().str.contains(COMMERCIAL) & frame.chave.str.len().ge(6)
    counts["sem_evidencia_ou_ambiguos"] = int((~valid).sum())
    frame = frame[valid].copy()
    counts["duplicados"] = int(frame.duplicated("chave").sum())
    frame = frame.drop_duplicates("chave")
    result = frame[["destinatario"]].assign(categoria="TRANSPORTE")
    counts["mantidos"] = len(result)
    counts["por_categoria"] = {"TRANSPORTE": len(result)}
    return result, counts


def main():
    request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.gov.br/anp/"})
    with urllib.request.urlopen(request, timeout=60) as response:
        content = response.read()
    result, audit = prepare(content)
    OUTPUT.mkdir(parents=True, exist_ok=False)
    result.to_csv(OUTPUT / "dataset.csv", index=False)
    result.to_parquet(OUTPUT / "dataset.parquet", index=False)
    audit["fonte"] = URL
    audit["bytes_transferidos"] = len(content)
    (OUTPUT / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(audit, ensure_ascii=False))


if __name__ == "__main__":
    main()
