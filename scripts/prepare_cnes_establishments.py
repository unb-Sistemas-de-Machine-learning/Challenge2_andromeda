"""Stream official CNES JSON and retain identifiable health establishments."""
from collections import Counter
import io
import json
from pathlib import Path
import re
import urllib.request
import zipfile

import ijson
import pandas as pd

from finapp_common.ml.families import normalize_name


ROOT = Path(__file__).resolve().parents[1]
URL = "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/CNES/cnes_estabelecimentos_json.zip"
OUT = ROOT / "data/processed/cnes_establishments_2026_12"
HEALTH = re.compile(r"\b(clinica|hospital|laboratorio|policlinica|consultorio|farmacia|drogaria|odontologia|odonto|fisioterapia|psicologia|unidade basica de saude|ubs|upa|centro de saude|centro medico|pronto socorro|maternidade|hemocentro|instituto de saude|nucleo de saude|ambulatorio)\b")


def prepare_zip(content):
    counts = Counter()
    retained = {}
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        with archive.open("cnes_estabelecimentos.json") as stream:
            for item in ijson.items(stream, "item"):
                counts["obtidos"] += 1
                if str(item.get("CO_MOTIVO_DESAB") or "").strip():
                    counts["desativados"] += 1
                    continue
                cnpj = re.sub(r"\D", "", str(item.get("NU_CNPJ") or item.get("NU_CNPJ_MANTENEDORA") or ""))
                name = " ".join(str(item.get("NO_FANTASIA") or "").split())
                key = normalize_name(name)
                if len(cnpj) != 14 or not HEALTH.search(key):
                    counts["sem_evidencia_ou_ambiguos"] += 1
                    continue
                if key in retained:
                    counts["duplicados"] += 1
                    continue
                retained[key] = name
    result = pd.DataFrame({"destinatario": list(retained.values()), "categoria": "SAUDE"})
    counts["mantidos"] = len(result)
    counts["por_categoria"] = {"SAUDE": len(result)}
    return result, dict(counts)


def main():
    with urllib.request.urlopen(URL, timeout=120) as response:
        content = response.read()
    result, audit = prepare_zip(content)
    OUT.mkdir(parents=True, exist_ok=False)
    result.to_csv(OUT / "dataset.csv", index=False)
    result.to_parquet(OUT / "dataset.parquet", index=False)
    audit.update({"fonte": URL, "bytes_transferidos": len(content)})
    (OUT / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(audit, ensure_ascii=False))


if __name__ == "__main__":
    main()
