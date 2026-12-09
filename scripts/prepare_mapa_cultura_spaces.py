"""Prepare active private spaces directly from the national Mapa da Cultura API."""
import json
import math
import re
from pathlib import Path

import pandas as pd
import requests
from finapp_common.ml.families import normalize_name

ROOT = Path(__file__).resolve().parents[1]
URL = "https://mapassaas.cultura.gov.br/api/space/find"
OUTPUT = ROOT / "data/processed/mapa_cultura_spaces_2026_12_07"
TYPE_IDS = {31, 41, 61}  # Teatro Privado, Centro Cultural Privado, Museu Privado.
SPACE = re.compile(r"\b(?:MUSEU|TEATRO|CENTRO CULTURAL|CINEMA|CASA DE CULTURA|ESPA[ÇC]O CULTURAL)\b", re.I)


def prepare(records):
    rows = []
    ambiguous = 0
    for record in records:
        name = str(record.get("name") or "").strip()
        kind = (record.get("type") or {}).get("id")
        if record.get("status") != 1 or kind not in TYPE_IDS or not SPACE.search(name) or len(normalize_name(name)) < 6:
            ambiguous += 1
            continue
        rows.append(name)
    frame = pd.DataFrame({"destinatario": rows})
    frame["key"] = frame.destinatario.map(normalize_name)
    duplicate = int(frame.duplicated("key").sum())
    result = frame.drop_duplicates("key")[["destinatario"]].assign(categoria="LAZER").sort_values("destinatario")
    audit = {
        "fonte": URL, "escopo": "Espaços privados ativos; tipos 31, 41 e 61 filtrados na API",
        "obtidos": len(records), "sem_evidencia_ou_ambiguos": ambiguous,
        "duplicados": duplicate, "mantidos": len(result),
        "por_categoria": {"LAZER": len(result)},
    }
    return result, audit


def fetch():
    params = {"@select": "id,name,type,status", "@limit": 1000, "@order": "id ASC", "type": "IN(31,41,61)", "status": "EQ(1)"}
    records = []
    first = requests.get(URL, params={**params, "@page": 1}, timeout=45)
    first.raise_for_status()
    metadata = json.loads(first.headers["API-Metadata"])
    records.extend(first.json())
    pages = math.ceil(metadata["count"] / params["@limit"])
    for page in range(2, pages + 1):
        response = requests.get(URL, params={**params, "@page": page}, timeout=45)
        response.raise_for_status()
        records.extend(response.json())
    if len(records) != metadata["count"]:
        raise ValueError("Contagem da API mudou durante a paginação")
    return records


def main():
    result, audit = prepare(fetch())
    OUTPUT.mkdir(parents=True, exist_ok=False)
    result.to_csv(OUTPUT / "dataset.csv", index=False)
    result.to_parquet(OUTPUT / "dataset.parquet", index=False)
    (OUTPUT / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(audit, ensure_ascii=False))


if __name__ == "__main__":
    main()
