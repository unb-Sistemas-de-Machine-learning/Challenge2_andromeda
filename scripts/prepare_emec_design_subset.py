"""Prepare active higher-education institutions from a documented e-MEC derivative."""
import io
import json
import re
from pathlib import Path

import pandas as pd
import requests
from finapp_common.ml.families import normalize_name

ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.edu.designbrasil.org/dados/emec/cursos.csv"
OUTPUT = ROOT / "data/processed/emec_design_subset_2026_12_07"
INSTITUTION = re.compile(r"\b(?:UNIVERSIDADE|FACULDADE|CENTRO UNIVERSIT[AÁ]RIO|INSTITUTO|ESCOLA SUPERIOR)\b", re.I)


def prepare(content):
    frame = pd.read_csv(io.BytesIO(content), dtype=str)
    count = len(frame)
    active = frame.situacao.eq("Em atividade") & frame.ies.notna() & frame.co_ies.notna()
    frame = frame[active].copy()
    frame["destinatario"] = frame.ies.str.strip()
    frame["key"] = frame.destinatario.map(normalize_name)
    clear = frame.destinatario.str.contains(INSTITUTION) & frame.key.str.len().ge(6)
    ambiguous = int((~clear).sum())
    frame = frame[clear].copy()
    duplicate = int(frame.duplicated("key").sum())
    result = frame.drop_duplicates("key")[["destinatario"]].assign(categoria="EDUCACAO").sort_values("destinatario")
    audit = {
        "fonte": URL, "escopo": "Recorte de cursos de design; derivado secundário do e-MEC",
        "obtidos": count, "inativos_ou_sem_id": int(count - active.sum()),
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
