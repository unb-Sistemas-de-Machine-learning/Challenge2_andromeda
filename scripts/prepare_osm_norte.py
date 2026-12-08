"""Prepare a conservative merchant sample from Geofabrik's North Brazil extract."""
import json
import re
import tempfile
from pathlib import Path

import osmium
import pandas as pd
import requests
from finapp_common.ml.families import normalize_name

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/processed/osm_norte_source.pbf"
OUTPUT = ROOT / "data/processed/osm_norte_2026_12_07"
URL = "https://download.geofabrik.de/south-america/brazil/norte-latest.osm.pbf"

TAGS = {
    ("shop", "supermarket"): "ALIMENTACAO", ("shop", "bakery"): "ALIMENTACAO",
    ("shop", "butcher"): "ALIMENTACAO", ("shop", "greengrocer"): "ALIMENTACAO",
    ("shop", "convenience"): "ALIMENTACAO", ("amenity", "restaurant"): "ALIMENTACAO",
    ("amenity", "cafe"): "ALIMENTACAO", ("amenity", "fast_food"): "ALIMENTACAO",
    ("amenity", "fuel"): "TRANSPORTE", ("amenity", "parking"): "TRANSPORTE",
    ("shop", "car_repair"): "TRANSPORTE",
    ("shop", "hardware"): "CASA_SERVIÇOS", ("shop", "doityourself"): "CASA_SERVIÇOS",
    ("shop", "furniture"): "CASA_SERVIÇOS",
    ("tourism", "hotel"): "LAZER", ("tourism", "hostel"): "LAZER",
    ("tourism", "museum"): "LAZER", ("amenity", "cinema"): "LAZER",
    ("amenity", "theatre"): "LAZER",
    ("amenity", "school"): "EDUCACAO", ("amenity", "university"): "EDUCACAO",
    ("amenity", "college"): "EDUCACAO", ("amenity", "language_school"): "EDUCACAO",
    ("amenity", "hospital"): "SAUDE", ("amenity", "clinic"): "SAUDE",
    ("amenity", "pharmacy"): "SAUDE", ("amenity", "dentist"): "SAUDE",
    ("shop", "chemist"): "SAUDE",
}
COMMERCIAL = re.compile(
    r"\b(?:SUPERMERCADO|MERCADO|PANIFICADORA|PADARIA|A[ÇC]OUGUE|RESTAURANTE|"
    r"LANCHONETE|PIZZARIA|CAF[EÉ]|POSTO|ESTACIONAMENTO|OFICINA|FERRAGENS|"
    r"M[OÓ]VEIS|HOTEL|POUSADA|MUSEU|CINEMA|TEATRO|ESCOLA|COL[EÉ]GIO|"
    r"UNIVERSIDADE|FACULDADE|HOSPITAL|CL[IÍ]NICA|FARM[AÁ]CIA|DROGARIA|"
    r"ODONTO|DENTAL|LTDA|EIRELI|S/A)\b",
    re.IGNORECASE,
)


class Merchants(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.seen = 0
        self.ambiguous = 0
        self.conflicting = 0

    def handle(self, obj):
        tags = obj.tags
        categories = {category for (key, value), category in TAGS.items() if tags.get(key) == value}
        if not categories:
            return
        self.seen += 1
        if len(categories) != 1:
            self.conflicting += 1
            return
        name = tags.get("name", "").strip()
        if len(normalize_name(name)) < 6 or not COMMERCIAL.search(name):
            self.ambiguous += 1
            return
        self.rows.append((name, categories.pop()))

    node = way = area = handle


def prepare(path):
    handler = Merchants()
    handler.apply_file(str(path), locations=False)
    frame = pd.DataFrame(handler.rows, columns=["destinatario", "categoria"])
    if frame.empty:
        raise ValueError("Nenhum estabelecimento elegível no extrato")
    frame["key"] = frame.destinatario.map(normalize_name)
    conflicts = frame.groupby("key").categoria.nunique()
    conflicting_keys = set(conflicts[conflicts.gt(1)].index)
    cross_category = int(frame.key.isin(conflicting_keys).sum())
    frame = frame[~frame.key.isin(conflicting_keys)].copy()
    duplicate_count = int(frame.duplicated("key").sum())
    frame = frame.drop_duplicates("key")
    result = frame[["destinatario", "categoria"]].sort_values(["categoria", "destinatario"])
    audit = {
        "fonte": URL, "escopo": "Região Norte do Brasil", "obtidos": handler.seen,
        "sem_evidencia_ou_ambiguos": handler.ambiguous,
        "conflitos_tags": handler.conflicting, "conflitos_nome_categoria": cross_category,
        "duplicados": duplicate_count, "mantidos": len(result),
        "por_categoria": result.categoria.value_counts().to_dict(),
        "bytes_transferidos": path.stat().st_size,
    }
    return result, audit


def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    if SOURCE.exists():
        result, audit = prepare(SOURCE)
    else:
        with tempfile.TemporaryDirectory() as directory:
            download = Path(directory) / "norte.osm.pbf"
            with requests.get(URL, timeout=120, stream=True) as response:
                response.raise_for_status()
                with download.open("wb") as file:
                    for chunk in response.iter_content(1 << 20):
                        file.write(chunk)
            result, audit = prepare(download)
    OUTPUT.mkdir(parents=True)
    result.to_csv(OUTPUT / "dataset.csv", index=False)
    result.to_parquet(OUTPUT / "dataset.parquet", index=False)
    (OUTPUT / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(audit, ensure_ascii=False))


if __name__ == "__main__":
    main()
