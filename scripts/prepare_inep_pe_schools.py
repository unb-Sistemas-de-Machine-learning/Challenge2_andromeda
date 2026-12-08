"""Prepare private active PE schools from the state INEP/Catálogo derivative."""
import io
import json
import re
from pathlib import Path

import pandas as pd
import requests
from finapp_common.ml.families import normalize_name

ROOT = Path(__file__).resolve().parents[1]
URL = "https://cf.pe.gov.br/observatorio/dados/atual/referencia/escolas.parquet"
OUTPUT = ROOT / "data/processed/inep_pe_schools_2026_12_07"
SCHOOL = re.compile(r"\b(?:ESCOLA|COLEGIO|COL[EÉ]GIO|EDUCANDARIO|EDUCAND[AÁ]RIO|CRECHE|INSTITUTO|CENTRO EDUCACIONAL|CENTRO DE ENSINO|CURSO)\b", re.I)


def prepare(content):
    frame = pd.read_parquet(io.BytesIO(content))
    count = len(frame)
    cnpj = frame.cnpj_escola.fillna(frame.cnpj_mantenedora).astype(str).str.replace(r"\D", "", regex=True).str.len().eq(14)
    eligible = frame.em_atividade & frame.dependencia.eq("Privada") & cnpj & frame.nome.notna()
    frame = frame[eligible].copy()
    frame["destinatario"] = frame.nome.str.strip()
    frame["key"] = frame.destinatario.map(normalize_name)
    clear = frame.destinatario.str.contains(SCHOOL) & frame.key.str.len().ge(6)
    ambiguous = int((~clear).sum())
    frame = frame[clear].copy()
    duplicate = int(frame.duplicated("key").sum())
    result = frame.drop_duplicates("key")[["destinatario"]].assign(categoria="EDUCACAO").sort_values("destinatario")
    audit = {
        "fonte": URL, "escopo": "Escolas privadas ativas de Pernambuco, Censo Escolar 2025",
        "obtidos": count, "inativos_publicos_ou_sem_cnpj": int(count - eligible.sum()),
        "sem_evidencia_ou_ambiguos": ambiguous, "duplicados": duplicate,
        "mantidos": len(result), "por_categoria": {"EDUCACAO": len(result)},
        "bytes_transferidos": len(content),
    }
    return result, audit


def main():
    response = requests.get(URL, timeout=60)
    response.raise_for_status()
    result, audit = prepare(response.content)
    OUTPUT.mkdir(parents=True, exist_ok=False)
    result.to_csv(OUTPUT / "dataset.csv", index=False)
    result.to_parquet(OUTPUT / "dataset.parquet", index=False)
    (OUTPUT / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(audit, ensure_ascii=False))


if __name__ == "__main__":
    main()
