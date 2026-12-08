"""Prepare explicit cultural establishments from the official Rede Cultura Viva CSV."""
import io
import json
import re
from pathlib import Path

import pandas as pd
import requests
from finapp_common.ml.families import normalize_name

ROOT = Path(__file__).resolve().parents[1]
URL = "https://dados.cultura.gov.br/dataset/437fceb8-c0fc-4960-90b5-3bf22708db9c/resource/9c03ab4e-b00f-4f10-8063-03d921949ad3/download/pontosdecultura-redeculturaviva.csv"
OUTPUT = ROOT / "data/processed/cultura_viva_spaces_2026_12_07"
SPACE = re.compile(r"\b(?:ESPA[ÇC]O CULTURAL|CENTRO CULTURAL|MUSEU|CINEMA|CASA DE CULTURA|PONTO DE CULTURA)\b", re.I)


def prepare(content):
    frame = pd.read_csv(io.BytesIO(content), sep=";", encoding="latin1", dtype=str, usecols=["Nome", "Tipo"])
    count = len(frame)
    collective = frame.Tipo.eq("Coletivo") & frame.Nome.notna()
    frame = frame[collective].copy()
    frame["destinatario"] = frame.Nome.str.strip()
    frame["key"] = frame.destinatario.map(normalize_name)
    clear = frame.destinatario.str.contains(SPACE) & frame.key.str.len().ge(6)
    ambiguous = int((~clear).sum())
    frame = frame[clear].copy()
    duplicate = int(frame.duplicated("key").sum())
    result = frame.drop_duplicates("key")[["destinatario"]].assign(categoria="LAZER").sort_values("destinatario")
    audit = {
        "fonte": URL, "escopo": "Rede Cultura Viva, espaços coletivos; fonte correlata ao Mapa da Cultura",
        "obtidos": count, "individuais_ou_sem_nome": int(count - collective.sum()),
        "sem_evidencia_ou_ambiguos": ambiguous, "duplicados": duplicate,
        "mantidos": len(result), "por_categoria": {"LAZER": len(result)},
        "bytes_transferidos": len(content), "dados_pessoais_persistidos": False,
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
