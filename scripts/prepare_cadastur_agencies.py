"""Prepare active legal-entity tourism agencies from Cadastur's official XLSX."""
import io
import json
from pathlib import Path
import re
import urllib.request

import pandas as pd

from finapp_common.ml.families import normalize_name


ROOT = Path(__file__).resolve().parents[1]
URL = "https://dados.turismo.gov.br/dataset/5a324238-184a-4103-bfaa-bb998aa10328/resource/cf773cef-d12d-4564-82b9-0edd18895d41/download/agencia-de-turismo.xlsx"
OUT = ROOT / "data/processed/cadastur_agencies_2026_q3"
COLUMNS = ["Atividade Turística", "Nome Fantasia", "Situação Cadastral", "Situação da Atividade", "Natureza Jurídica", "Categoria de Atuação"]
ACTIVITY = re.compile(r"\b(?:turismo|turistica|viagens|travel|tour|excursao|destinos|passeios|roteiros|agencia)\b")
LEGAL = re.compile(r"sociedade|cooperativa|empresa individual de responsabilidade limitada", re.I)


def prepare(content):
    frame = pd.read_excel(io.BytesIO(content), usecols=COLUMNS, dtype=str)
    return prepare_frame(frame)


def prepare_frame(frame):
    audit = {"obtidos": len(frame)}
    frame = frame.fillna("")
    legal = frame["Natureza Jurídica"].str.contains(LEGAL)
    active = frame["Situação Cadastral"].str.casefold().eq("regular") & frame["Situação da Atividade"].str.casefold().eq("operação")
    agency = frame["Atividade Turística"].str.casefold().eq("agência de turismo")
    frame["destinatario"] = frame["Nome Fantasia"].str.strip()
    frame["key"] = frame.destinatario.map(normalize_name)
    commercial = frame.key.str.contains(ACTIVITY) & frame.key.str.len().ge(7)
    valid = legal & active & agency & commercial
    audit["sem_evidencia_ou_ambiguos"] = int((~valid).sum())
    frame = frame[valid].copy()
    audit["duplicados"] = int(frame.duplicated("key").sum())
    frame = frame.drop_duplicates("key")
    result = frame[["destinatario"]].assign(categoria="LAZER")
    audit["mantidos"] = len(result)
    audit["por_categoria"] = {"LAZER": len(result)}
    return result, audit


def main():
    request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        content = response.read()
    result, audit = prepare(content)
    OUT.mkdir(parents=True, exist_ok=False)
    result.to_csv(OUT / "dataset.csv", index=False)
    result.to_parquet(OUT / "dataset.parquet", index=False)
    audit.update({"fonte": URL, "bytes_transferidos": len(content)})
    (OUT / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(audit, ensure_ascii=False))


if __name__ == "__main__":
    main()
