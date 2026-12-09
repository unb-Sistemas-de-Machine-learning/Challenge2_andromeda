"""Generate reproducible, labeled, fictional transactions from the name catalog.

The source CSV supplies only recipient names and labels. Dates, times and values
are generated anew. The source must contain exactly 700 distinct entities.
"""

from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import json
import random
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "data" / "reference" / "7categorias_base_de_nomes.csv"
DEFAULT_OUTPUT = ROOT / "data" / "synthetic" / "transacoes_bancarias_15000.csv"
FIELDS = ("destinatario", "valor_brl", "data_hora", "categoria")
DEFAULT_START = date(2025, 12, 1)

# Inclusive cent ranges. Every category overlaps substantially with the others.
# The weights for small, middle and occasional larger purchases are 55/35/10.
DEFAULT_RANGES = {
    "ALIMENTACAO": ((800, 9000), (4000, 30000), (15000, 100000)),
    "TRANSPORTE": ((700, 9000), (4000, 35000), (17000, 120000)),
    "CASA_SERVIÇOS": ((1000, 10000), (5000, 45000), (20000, 150000)),
    "LAZER": ((900, 10000), (4000, 35000), (18000, 120000)),
    "EDUCACAO": ((1000, 11000), (5000, 45000), (20000, 150000)),
    "SAUDE": ((900, 11000), (4000, 40000), (18000, 140000)),
    "OUTRAS_DESPESAS": ((900, 11000), (4000, 40000), (18000, 140000)),
}


def normalized_name(value: str) -> str:
    plain = unicodedata.normalize("NFKD", value.casefold())
    plain = "".join(character for character in plain if not unicodedata.combining(character))
    return re.sub(r"[^a-z0-9]+", "", plain)


def read_source(path: Path, expected_entities: int = 700) -> tuple[list[tuple[str, str]], str]:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    try:
        decoded = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("A fonte deve ser UTF-8") from exc
    try:
        dialect = csv.Sniffer().sniff(decoded[:8192], delimiters=",;\t")
    except csv.Error as exc:
        raise ValueError("Não foi possível identificar o delimitador da fonte") from exc
    reader = csv.DictReader(decoded.splitlines(), dialect=dialect)
    required = {"empresa_ou_entidade", "categoria"}
    if not reader.fieldnames or not required.issubset(reader.fieldnames):
        raise ValueError(f"A fonte deve conter as colunas {sorted(required)}")
    if len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise ValueError("A fonte contém colunas duplicadas")
    entities = []
    seen = {}
    for number, row in enumerate(reader, start=2):
        if None in row:
            raise ValueError(f"Linha {number}: colunas extras")
        name = row["empresa_ou_entidade"]
        category = row["categoria"]
        if name is None or category is None or not name.strip() or not category.strip():
            raise ValueError(f"Linha {number}: nome ou categoria vazios")
        if name != name.strip() or category != category.strip():
            raise ValueError(f"Linha {number}: espaços externos em nome ou categoria")
        key = normalized_name(name)
        if key in seen:
            raise ValueError(f"Linha {number}: entidade duplicada {name!r}; primeira linha {seen[key]}")
        seen[key] = number
        entities.append((name, category))
    if len(entities) != expected_entities:
        raise ValueError(
            f"A fonte contém {len(entities)} entidades distintas; são exigidas "
            f"{expected_entities}. Faltam {max(0, expected_entities - len(entities))}. "
            "A geração foi interrompida."
        )
    categories = {category for _, category in entities}
    if len(categories) != 7:
        raise ValueError(f"A fonte contém {len(categories)} categorias; são exigidas sete")
    return entities, digest


def add_months(start: date, months: int) -> date:
    total = start.year * 12 + start.month - 1 + months
    year, month = divmod(total, 12)
    month += 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def load_ranges(path: Path | None, categories: set[str]) -> dict[str, tuple[tuple[int, int], ...]]:
    data = json.loads(path.read_text(encoding="utf-8")) if path else DEFAULT_RANGES
    if set(data) != categories:
        raise ValueError("As faixas devem cobrir exatamente as categorias da fonte")
    result = {}
    for category, bands in data.items():
        if len(bands) != 3 or any(
            len(band) != 2 or not all(type(value) is int for value in band)
            or band[0] <= 0 or band[0] > band[1]
            for band in bands
        ):
            raise ValueError(f"Faixas de valor inválidas para {category}")
        result[category] = tuple(tuple(band) for band in bands)
    return result


def generate_rows(
    entities: list[tuple[str, str]], count: int, start: date, months: int,
    seed: int, ranges: dict[str, tuple[tuple[int, int], ...]],
) -> list[dict[str, str]]:
    if count < len(entities):
        raise ValueError("A contagem solicitada deve permitir ao menos uma transação por entidade")
    if months <= 0:
        raise ValueError("O período deve conter ao menos um mês")
    end = add_months(start, months)
    days = (end - start).days
    by_category = defaultdict(list)
    for name, category in entities:
        by_category[category].append(name)
    categories = sorted(by_category)
    if set(ranges) != set(categories):
        raise ValueError("Faixas de valor incompatíveis com as categorias")
    rng = random.Random(seed)
    category_base, category_extra = divmod(count, len(categories))
    rows = []
    occupied = set()
    for index, category in enumerate(categories):
        names = sorted(by_category[category])
        rng.shuffle(names)
        category_target = category_base + (index < category_extra)
        if category_target < len(names):
            raise ValueError(f"A categoria {category} tem mais entidades que transações")
        per_name, extras = divmod(category_target, len(names))
        for position, name in enumerate(names):
            # A fixed entity-specific scale varies spending while preserving
            # overlapping category ranges. Hashlib avoids Python's random hash.
            identity = hashlib.sha256(f"{seed}|{name}".encode("utf-8")).digest()
            scale = 7500 + int.from_bytes(identity[:4], "big") % 5001
            for _ in range(per_name + (position < extras)):
                for _attempt in range(100):
                    tier = rng.choices((0, 1, 2), weights=(55, 35, 10), k=1)[0]
                    low, high = ranges[category][tier]
                    cents = max(1, rng.randint(low, high) * scale // 10000)
                    moment = datetime.combine(
                        start + timedelta(days=rng.randrange(days)),
                        time(rng.randrange(6, 24), rng.randrange(60), rng.randrange(60)),
                    )
                    signature = (name, cents, moment.isoformat(), category)
                    if signature not in occupied:
                        occupied.add(signature)
                        rows.append(dict(zip(FIELDS, (
                            name, f"{cents // 100}.{cents % 100:02d}",
                            moment.isoformat(), category,
                        ))))
                        break
                else:
                    raise RuntimeError("Não foi possível evitar uma transação duplicada")
    rng.shuffle(rows)
    return rows


def validate_rows(
    rows: list[dict[str, str]], entities: list[tuple[str, str]], count: int,
    start: date, months: int,
) -> dict:
    expected = dict(entities)
    categories = sorted({category for _, category in entities})
    target = {category: count // len(categories) + (index < count % len(categories))
              for index, category in enumerate(categories)}
    category_counts = Counter()
    entity_counts = Counter()
    signatures = set()
    amounts = []
    earliest = latest = None
    end = add_months(start, months)
    if len(rows) != count:
        raise ValueError(f"Geradas {len(rows)} transações; esperadas {count}")
    for row in rows:
        if tuple(row) != FIELDS or any(not row[field] for field in FIELDS):
            raise ValueError("Colunas inesperadas ou campo obrigatório vazio")
        name, amount_text, timestamp, category = (row[field] for field in FIELDS)
        if name not in expected or expected[name] != category:
            raise ValueError(f"Entidade ou categoria inválida: {name!r}")
        amount = Decimal(amount_text)
        if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent != -2:
            raise ValueError(f"Valor inválido: {amount_text!r}")
        moment = datetime.fromisoformat(timestamp)
        if moment.tzinfo is not None or not start <= moment.date() < end or not 6 <= moment.hour <= 23:
            raise ValueError(f"Data/hora inválida: {timestamp!r}")
        signature = tuple(row.values())
        if signature in signatures:
            raise ValueError("Transação integralmente duplicada")
        signatures.add(signature)
        category_counts[category] += 1
        entity_counts[name] += 1
        amounts.append(amount)
        earliest = min(earliest, moment) if earliest else moment
        latest = max(latest, moment) if latest else moment
    if len(entity_counts) != len(entities) or dict(category_counts) != target:
        raise ValueError("Distribuição por categoria ou cobertura de entidades inválida")
    counts = list(entity_counts.values())
    return {
        "categories": dict(category_counts),
        "entities": len(entity_counts),
        "transactions_per_entity": {
            "min": min(counts), "median": statistics.median(counts), "max": max(counts),
        },
        "amount_brl": {
            "min": str(min(amounts)), "mean": str(round(statistics.mean(amounts), 2)),
            "median": str(statistics.median(amounts)), "max": str(max(amounts)),
        },
        "first_transaction": earliest.isoformat(),
        "last_transaction": latest.isoformat(),
        "invalid_rows": 0, "duplicate_rows": 0, "discarded_rows": 0,
    }


def run(args: argparse.Namespace, expected_entities: int = 700) -> dict:
    entities, source_hash = read_source(args.source, expected_entities)
    ranges = load_ranges(args.ranges, {category for _, category in entities})
    rows = generate_rows(entities, args.count, args.start_date, args.months, args.seed, ranges)
    quality = validate_rows(rows, entities, args.count, args.start_date, args.months)
    if rows != generate_rows(entities, args.count, args.start_date, args.months, args.seed, ranges):
        raise ValueError("A mesma fonte, seed e parâmetros não reproduziram a saída")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    with args.output.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("Falha ao reler o cabeçalho da saída")
        reread = list(reader)
    if reread != rows:
        raise ValueError("A releitura do CSV difere dos registros gerados")
    report = {
        "synthetic_data_notice": "Dados fictícios; não representam transações bancárias observadas nem sua distribuição real.",
        "source": str(args.source), "source_sha256": source_hash,
        "source_rows": len(entities), "source_categories": sorted(quality["categories"]),
        "output": str(args.output),
        "output_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "output_rows": len(rows), "seed": args.seed,
        "start_date": args.start_date.isoformat(), "months": args.months,
        "ranges_cents": ranges, "range_weights": [55, 35, 10],
        "checks": ["count", "required_fields", "source_membership", "category_mapping",
                   "category_balance", "entity_coverage", "positive_cents", "valid_datetimes",
                   "no_duplicate_rows", "four_columns", "csv_reread", "reproducibility"],
        **quality,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_OUTPUT.with_suffix(".quality.json"))
    parser.add_argument("--ranges", type=Path, help="JSON: categoria -> três pares [mínimo, máximo] em centavos")
    parser.add_argument("--count", type=int, default=15000)
    parser.add_argument("--start-date", type=date.fromisoformat, default=DEFAULT_START)
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


if __name__ == "__main__":
    try:
        result = run(parse_args())
    except (OSError, ValueError, csv.Error) as exc:
        raise SystemExit(str(exc)) from exc
    print(json.dumps({key: result[key] for key in ("output", "output_rows", "entities", "categories")}, ensure_ascii=False))
