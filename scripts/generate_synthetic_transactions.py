"""Generate reproducible, labeled transactions from the repository merchant CSV.

Only ``empresa`` and ``categoria`` are read from the source. Values and
timestamps are fictional. CSV output uses comma delimiters, UTF-8, and a dot
as the decimal separator so ``pandas.read_csv(path)`` reads valor_brl as numeric.
The configurable range JSON stores integer centavos for three overlapping
spending bands per category. Their probabilities are 55%, 35%, and 10%; a
stable, company-specific scale of 0.75–1.25 varies merchants within each band.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import random
import re
import statistics


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "output" / "extrato_500_empresas_rascunho.csv"
DEFAULT_OUTPUT = ROOT / "data" / "synthetic" / "transacoes_bancarias_10000.csv"
DEFAULT_REPORT = ROOT / "reports" / "synthetic_transactions_quality.json"
DEFAULT_RANGES = ROOT / "config" / "synthetic_transaction_ranges.json"
FIELDS = ("destinatario", "valor_brl", "data_hora", "categoria")
BANDS = ("small", "medium", "large")
WEIGHTS = (0.55, 0.35, 0.10)


def read_merchants(path: Path) -> tuple[list[tuple[str, str]], dict]:
    """Read exact source names/labels; reject ambiguity instead of dropping rows."""
    raw = path.read_bytes()
    encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    content = raw.decode(encoding)
    dialect = csv.Sniffer().sniff(content[:8192], delimiters=",;\t")
    reader = csv.DictReader(content.splitlines(), delimiter=dialect.delimiter)
    if not reader.fieldnames or not {"empresa", "categoria"}.issubset(reader.fieldnames):
        raise ValueError("CSV de origem precisa das colunas empresa e categoria")
    merchants: list[tuple[str, str]] = []
    invalid: list[str] = []
    by_name: dict[str, str] = {}
    for line_number, row in enumerate(reader, 2):
        if None in row or any(value is None for value in row.values()):
            invalid.append(f"linha {line_number}: quantidade incorreta de campos")
            continue
        name, category = row["empresa"], row["categoria"]
        if not name or not name.strip() or not category or not category.strip():
            invalid.append(f"linha {line_number}: empresa ou categoria vazia")
            continue
        if name != name.strip() or category != category.strip():
            invalid.append(f"linha {line_number}: espaços externos em empresa/categoria")
            continue
        if name in by_name:
            previous = by_name[name]
            kind = "conflito de categoria" if previous != category else "empresa duplicada"
            invalid.append(f"linha {line_number}: {kind}: {name!r}")
            continue
        by_name[name] = category
        merchants.append((name, category))
    if invalid:
        raise ValueError("Registros inválidos na origem (nenhum descartado):\n" + "\n".join(invalid))
    categories = sorted({category for _, category in merchants})
    if len(categories) != 5:
        raise ValueError(f"Esperadas cinco categorias originais; encontradas {categories}")
    return merchants, {
        "path": str(path.resolve()),
        "rows": len(merchants),
        "unique_companies": len(by_name),
        "categories": categories,
        "delimiter": dialect.delimiter,
        "encoding": encoding,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "invalid_rows": 0,
        "discarded_rows": 0,
    }


def read_ranges(path: Path, categories: list[str]) -> dict:
    config = json.loads(path.read_text(encoding="utf-8"))
    if set(config) != set(categories):
        raise ValueError("Categorias da configuração de valores não coincidem com a origem")
    for category, bands in config.items():
        if set(bands) != set(BANDS):
            raise ValueError(f"Bandas inválidas em {category}")
        for band, pair in bands.items():
            if (not isinstance(pair, list) or len(pair) != 2
                    or any(type(n) is not int for n in pair) or not 0 < pair[0] <= pair[1]):
                raise ValueError(f"Intervalo inválido em {category}/{band}")
    return config


def period_bounds(start: date, months: int) -> tuple[date, date]:
    if start.day != 1 or months < 1:
        raise ValueError("A data inicial deve ser o primeiro dia do mês e meses >= 1")
    month_index = start.year * 12 + start.month - 1 + months
    end = date(month_index // 12, month_index % 12 + 1, 1)
    return start, end


def merchant_scale(name: str) -> float:
    number = int.from_bytes(hashlib.sha256(name.encode("utf-8")).digest()[:4], "big")
    return 0.75 + 0.5 * (number / 0xFFFFFFFF)


def draw_amount_cents(rng: random.Random, ranges: dict, category: str, name: str) -> int:
    band = rng.choices(BANDS, weights=WEIGHTS, k=1)[0]
    low, high = ranges[category][band]
    return max(1, round(rng.randint(low, high) * merchant_scale(name)))


def generate_rows(
    merchants: list[tuple[str, str]], ranges: dict, *, seed: int,
    count: int, start: date, months: int,
) -> list[dict[str, str]]:
    start, end = period_bounds(start, months)
    categories = sorted({category for _, category in merchants})
    if count <= 0 or count % len(categories):
        raise ValueError("Total precisa ser positivo e divisível pelo número de categorias")
    by_category: dict[str, list[str]] = defaultdict(list)
    for name, category in merchants:
        by_category[category].append(name)
    if set(by_category) != set(ranges):
        raise ValueError("Categorias sem faixa de valor configurada")
    period_days = (end - start).days
    target_per_category = count // len(categories)
    rng = random.Random(seed)
    rows: list[dict[str, str]] = []
    for category in categories:
        names = sorted(by_category[category])
        base, remainder = divmod(target_per_category, len(names))
        extra = set(rng.sample(names, remainder))
        for name in names:
            n = base + (name in extra)
            if n > period_days:
                raise ValueError(f"Período curto para espalhar {n} ocorrências de {name}")
            for offset in rng.sample(range(period_days), n):
                timestamp = datetime.combine(
                    start + timedelta(days=offset),
                    time(rng.randint(6, 23), rng.randint(0, 59), rng.randint(0, 59)),
                )
                cents = draw_amount_cents(rng, ranges, category, name)
                rows.append({
                    "destinatario": name,
                    "valor_brl": f"{cents // 100}.{cents % 100:02d}",
                    "data_hora": timestamp.isoformat(timespec="seconds"),
                    "categoria": category,
                })
    rng.shuffle(rows)
    return rows


def validate_rows(rows: list[dict[str, str]], merchants: list[tuple[str, str]], count: int) -> dict[str, bool]:
    mapping = dict(merchants)
    categories = set(mapping.values())
    checks = {
        "total_exato": len(rows) == count,
        "colunas_exatas": all(tuple(row) == FIELDS for row in rows),
        "campos_preenchidos": all(all(row.get(field) not in (None, "") for field in FIELDS) for row in rows),
        "empresas_da_origem": all(row.get("destinatario") in mapping for row in rows),
        "categorias_da_origem": all(row.get("categoria") in categories for row in rows),
        "associacao_empresa_categoria": all(mapping.get(row.get("destinatario")) == row.get("categoria") for row in rows),
        "distribuicao_equilibrada": Counter(row.get("categoria") for row in rows) == Counter({c: count // len(categories) for c in categories}),
        "todas_empresas_utilizadas": {row.get("destinatario") for row in rows} == set(mapping),
        "sem_duplicatas_integrais": len({tuple(row.get(field) for field in FIELDS) for row in rows}) == len(rows),
    }
    valid_values = True
    valid_datetimes = True
    for row in rows:
        value = row.get("valor_brl", "")
        if not re.fullmatch(r"\d+\.\d{2}", value):
            valid_values = False
        else:
            try:
                amount = Decimal(value)
                valid_values &= amount.is_finite() and amount > 0
            except InvalidOperation:
                valid_values = False
        try:
            stamp = datetime.fromisoformat(row.get("data_hora", ""))
            valid_datetimes &= stamp.tzinfo is None and 6 <= stamp.hour <= 23
        except ValueError:
            valid_datetimes = False
    checks["valores_positivos_finitos_duas_casas"] = bool(valid_values)
    checks["datas_horas_validas"] = bool(valid_datetimes)
    return checks


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, delimiter=",")
        writer.writeheader()
        writer.writerows(rows)


def read_output(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file, delimiter=",")
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    return rows, fieldnames


def create_report(source: dict, rows: list[dict[str, str]], checks: dict[str, bool], *,
                  output: Path, ranges_path: Path, seed: int, count: int,
                  start: date, months: int) -> dict:
    by_company = Counter(row["destinatario"] for row in rows)
    amounts = [float(row["valor_brl"]) for row in rows]
    timestamps = [row["data_hora"] for row in rows]
    return {
        "natureza": "Dataset inteiramente sintético; não representa a distribuição real de transações bancárias brasileiras.",
        "source": source,
        "output": {"path": str(output.resolve()), "rows": len(rows), "delimiter": ",", "encoding": "utf-8", "sha256": hashlib.sha256(output.read_bytes()).hexdigest()},
        "categories": dict(sorted(Counter(row["categoria"] for row in rows).items())),
        "transactions_per_company": {"minimum": min(by_company.values()), "median": statistics.median(by_company.values()), "maximum": max(by_company.values())},
        "amount_brl": {"minimum": min(amounts), "maximum": max(amounts), "mean": round(statistics.mean(amounts), 2), "median": statistics.median(amounts)},
        "observed_synthetic_period": {"first": min(timestamps), "last": max(timestamps)},
        "invalid_records": 0,
        "duplicate_records": len(rows) - len({tuple(row.values()) for row in rows}),
        "discarded_source_records": source["discarded_rows"],
        "seed": seed,
        "parameters": {"count": count, "start_date": start.isoformat(), "months": months, "value_ranges_centavos_path": str(ranges_path.resolve()), "value_ranges_centavos": json.loads(ranges_path.read_text(encoding="utf-8")), "band_weights": dict(zip(BANDS, WEIGHTS)), "merchant_scale": "stable SHA-256-derived 0.75 to 1.25"},
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--ranges", type=Path, default=DEFAULT_RANGES)
    parser.add_argument("--start-date", type=date.fromisoformat, default=date(2025, 12, 1), help="Primeiro dia do período de meses completos")
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=10000)
    args = parser.parse_args(argv)
    if len({args.source.resolve(), args.output.resolve(), args.report.resolve(), args.ranges.resolve()}) != 4:
        raise ValueError("Origem, saída, relatório e faixas devem ter caminhos distintos")
    merchants, source = read_merchants(args.source)
    ranges = read_ranges(args.ranges, source["categories"])
    rows = generate_rows(merchants, ranges, seed=args.seed, count=args.count, start=args.start_date, months=args.months)
    checks = validate_rows(rows, merchants, args.count)
    if not all(checks.values()):
        raise ValueError(f"Falha antes de gravar: {checks}")
    write_csv(args.output, rows)
    restored, columns = read_output(args.output)
    checks["releitura_colunas_exatas"] = tuple(columns) == FIELDS
    checks["releitura_registros_iguais"] = restored == rows
    checks["reprodutibilidade"] = generate_rows(merchants, ranges, seed=args.seed, count=args.count, start=args.start_date, months=args.months) == rows
    checks.update({f"releitura_{key}": value for key, value in validate_rows(restored, merchants, args.count).items()})
    if not all(checks.values()):
        args.output.unlink(missing_ok=True)
        raise ValueError(f"Falha após releitura: {checks}")
    report = create_report(source, restored, checks, output=args.output, ranges_path=args.ranges,
                           seed=args.seed, count=args.count, start=args.start_date, months=args.months)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "rows": len(restored), "categories": report["categories"], "checks_passed": len(checks)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
