"""Seeded synthetic users, transactions, anomaly labels, and time-series truth."""

from __future__ import annotations

import calendar
import csv
import hashlib
import json
import math
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable
from uuid import NAMESPACE_URL, UUID, uuid5

import numpy as np

PROFILES = ("Construtor", "Camaleão", "Planejador", "Despreocupado", "Sonhador")
EXPENSE_CATEGORIES = (
    "ALIMENTACAO",
    "MORADIA",
    "TRANSPORTE",
    "SAUDE",
    "EDUCACAO",
    "VESTUARIO",
    "LAZER_CULTURA",
    "VIAGENS",
    "CASA_UTILIDADES",
    "ANIMAIS_ESTIMACAO",
    "SEGUROS",
    "OUTRAS_DESPESAS",
)
FEATURE_CATEGORIES = (*EXPENSE_CATEGORIES, "SALARIO", "TRABALHO_AUTONOMO")
BEHAVIOR_SCENARIOS = (
    "stable",
    "natural_oscillations",
    "high_but_habitual",
    "small_frequent",
    "variable_income",
    "sudden_increase",
    "sudden_decrease",
    "gradual_increase",
    "temporary_change",
    "persistent_change",
    "variance_change",
    "seasonal_change",
    "multiple_changes",
    "test_sudden_increase",
    "test_sudden_decrease",
)
TRANSACTION_ANOMALIES = (
    "extreme_purchase",
    "moderate_purchase",
    "unusual_category",
    "unusual_merchant",
    "frequency_burst",
    "same_day_duplicate",
    "near_time_duplicate",
    "repeat_on_different_date",
)

MERCHANTS = {
    "ALIMENTACAO": ("Mercado Aurora", "Mercado Central", "Padaria do Bairro"),
    "MORADIA": ("Condominio Horizonte", "Imobiliaria Jardim", "Utilidades Casa"),
    "TRANSPORTE": ("Posto Avenida", "Mobilidade Urbana", "Oficina Norte"),
    "SAUDE": ("Farmacia Bem Estar", "Clinica Vida", "Laboratorio Sul"),
    "EDUCACAO": ("Livraria Saber", "Curso Aberto", "Papelaria Escola"),
    "VESTUARIO": ("Loja Estacao", "Calcados Centro", "Atelie Rua 8"),
    "LAZER_CULTURA": ("Cinema Parque", "Teatro Municipal", "Clube Esportivo"),
    "VIAGENS": ("Hospedagem Serra", "Agencia Caminhos", "Rodoviaria Central"),
    "CASA_UTILIDADES": ("Casa Pratica", "Moveis Avenida", "Eletro Bairro"),
    "ANIMAIS_ESTIMACAO": ("Pet Amigo", "Veterinaria Sol", "Pet Shop Verde"),
    "SEGUROS": ("Seguro Tranquilo", "Protecao Familiar", "Corretora Sul"),
    "OUTRAS_DESPESAS": ("Servico Local", "Loja do Centro", "Pagamento Digital"),
}

PROFILE_PARAMETERS = {
    "Construtor": {"monthly_count": 38, "median_amount": 58, "monthly_income": 4300, "sigma": 0.32},
    "Camaleão": {"monthly_count": 44, "median_amount": 49, "monthly_income": 3400, "sigma": 0.42},
    "Planejador": {"monthly_count": 32, "median_amount": 72, "monthly_income": 5100, "sigma": 0.28},
    "Despreocupado": {
        "monthly_count": 52,
        "median_amount": 46,
        "monthly_income": 3800,
        "sigma": 0.48,
    },
    "Sonhador": {"monthly_count": 34, "median_amount": 66, "monthly_income": 4000, "sigma": 0.40},
}

CATEGORY_WEIGHTS = np.asarray(
    [0.27, 0.14, 0.14, 0.09, 0.06, 0.06, 0.08, 0.025, 0.055, 0.025, 0.025, 0.04],
    dtype=np.float64,
)
CATEGORY_WEIGHTS /= CATEGORY_WEIGHTS.sum()


@dataclass(frozen=True)
class SyntheticUser:
    user_id: str
    email: str
    profile: str
    behavior_scenario: str


@dataclass(frozen=True)
class SyntheticTransaction:
    transaction_id: str
    user_id: str
    import_id: str
    timestamp: datetime
    account_key: str
    amount: Decimal
    category: str
    merchant: str
    movement_type: str
    profile: str
    behavior_scenario: str
    is_anomaly: bool
    anomaly_scenario: str
    duplicate_of: str
    tx_hash: str
    occurrence: int
    row_number: int


@dataclass(frozen=True)
class SyntheticSeriesPoint:
    user_id: str
    profile: str
    scenario: str
    point_index: int
    point_date: date
    spend: float


@dataclass(frozen=True)
class ChangePointTruth:
    user_id: str
    profile: str
    scenario: str
    point_index: int
    point_date: date


@dataclass(frozen=True)
class SyntheticDataset:
    seed: int
    users: tuple[SyntheticUser, ...]
    transactions: tuple[SyntheticTransaction, ...]
    series: tuple[SyntheticSeriesPoint, ...]
    change_points: tuple[ChangePointTruth, ...]
    first_date: date
    last_date: date
    calibration_start: date
    test_start: date


def _month_dates(start_date: date, months: int) -> list[date]:
    days: list[date] = []
    for offset in range(months):
        month_index = start_date.month - 1 + offset
        year = start_date.year + month_index // 12
        month = month_index % 12 + 1
        for day in range(1, calendar.monthrange(year, month)[1] + 1):
            days.append(date(year, month, day))
    return days


def _expense_multiplier(scenario: str, day_index: int, total_days: int) -> float:
    position = day_index / total_days
    if scenario == "high_but_habitual":
        return 2.7
    if scenario == "small_frequent":
        return 0.32
    if scenario == "sudden_increase":
        return 2.4 if position >= 0.72 else 1.0
    if scenario == "sudden_decrease":
        return 0.45 if position >= 0.72 else 1.0
    if scenario == "gradual_increase":
        return 1.0 + 1.5 * min(max((position - 0.65) / 0.30, 0.0), 1.0)
    if scenario == "temporary_change":
        return 2.1 if 0.72 <= position < 0.86 else 1.0
    if scenario == "persistent_change":
        return 1.9 if position >= 0.72 else 1.0
    if scenario == "multiple_changes":
        if position >= 0.90:
            return 1.5
        if position >= 0.70:
            return 0.55
        if position >= 0.25:
            return 2.0
    if scenario == "test_sudden_increase":
        return 2.4 if position >= 0.90 else 1.0
    if scenario == "test_sudden_decrease":
        return 0.45 if position >= 0.90 else 1.0
    if scenario == "seasonal_change":
        return 1.0 + 0.35 * math.sin(2 * math.pi * day_index / total_days)
    if scenario == "natural_oscillations":
        return 1.0 + (0.18 if day_index % 7 in (5, 6) else -0.02)
    return 1.0


def _truth_indices(scenario: str, total_days: int) -> tuple[int, ...]:
    fractions = {
        "sudden_increase": (0.72,),
        "sudden_decrease": (0.72,),
        "gradual_increase": (0.65,),
        "temporary_change": (0.72, 0.86),
        "persistent_change": (0.72,),
        "variance_change": (0.72,),
        "multiple_changes": (0.25, 0.70, 0.90),
        "test_sudden_increase": (0.90,),
        "test_sudden_decrease": (0.90,),
    }
    return tuple(math.ceil(total_days * fraction) for fraction in fractions.get(scenario, ()))


def _decimal_amount(value: float) -> Decimal:
    return Decimal(f"{abs(value):.2f}")


def generate_dataset(
    *,
    seed: int = 42,
    user_count: int = 100,
    months: int = 12,
    start_date: date = date(2025, 1, 1),
) -> SyntheticDataset:
    """Create reproducible synthetic records; labels are never written into Silver."""
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a non-negative integer.")
    if (
        isinstance(user_count, bool)
        or not isinstance(user_count, int)
        or not 50 <= user_count <= 100
    ):
        raise ValueError("user_count must be between 50 and 100.")
    if isinstance(months, bool) or not isinstance(months, int) or not 6 <= months <= 12:
        raise ValueError("months must be between 6 and 12.")
    if not isinstance(start_date, date) or isinstance(start_date, datetime):
        raise ValueError("start_date must be a date.")
    if start_date.day != 1:
        raise ValueError("start_date must be the first day of a month.")
    last_month = start_date.month - 1 + months - 1
    last_year = start_date.year + last_month // 12
    if not 1900 <= start_date.year <= 2100 or last_year > 2100:
        raise ValueError("Generated dates must remain between years 1900 and 2100.")

    rng = np.random.default_rng(seed)
    days = _month_dates(start_date, months)
    day_count = len(days)
    calibration_start = days[int(day_count * 0.60)]
    test_start = days[int(day_count * 0.82)]
    users: list[SyntheticUser] = []
    transactions: list[SyntheticTransaction] = []
    series: list[SyntheticSeriesPoint] = []
    change_points: list[ChangePointTruth] = []
    user_namespaces: dict[str, UUID] = {}
    transaction_counters: dict[str, int] = {}
    user_indices: dict[str, int] = {}

    for index in range(user_count):
        profile = PROFILES[index % len(PROFILES)]
        behavior = BEHAVIOR_SCENARIOS[(index // len(PROFILES)) % len(BEHAVIOR_SCENARIOS)]
        user_id = str(uuid5(NAMESPACE_URL, f"finapp-anomaly-lab:{seed}:user:{index}"))
        user = SyntheticUser(
            user_id=user_id,
            email=f"anomaly-lab-seed-{seed}-{index:03d}@example.invalid",
            profile=profile,
            behavior_scenario=behavior,
        )
        users.append(user)
        user_namespaces[user_id] = uuid5(NAMESPACE_URL, user_id)
        transaction_counters[user_id] = 0
        user_indices[user_id] = index

    def add_transaction(
        user: SyntheticUser,
        tx_date: date,
        hour: int,
        minute: int,
        amount: float,
        category: str,
        merchant: str,
        *,
        movement_type: str = "EXPENSE",
        is_anomaly: bool = False,
        anomaly_scenario: str = "",
        duplicate_of: str = "",
    ) -> str:
        user_id = user.user_id
        counter = transaction_counters[user_id]
        transaction_counters[user_id] += 1
        transaction_id = str(uuid5(user_namespaces[user_id], f"transaction:{counter}"))
        amount_value = _decimal_amount(amount)
        signed_amount = amount_value if movement_type == "INCOME" else -amount_value
        timestamp = datetime.combine(
            tx_date,
            time(hour=hour, minute=minute),
            tzinfo=timezone.utc,
        )
        month_key = f"{tx_date.year:04d}-{tx_date.month:02d}"
        import_id = str(uuid5(user_namespaces[user_id], f"import:{month_key}"))
        transactions.append(
            SyntheticTransaction(
                transaction_id=transaction_id,
                user_id=user_id,
                import_id=import_id,
                timestamp=timestamp,
                account_key=f"lab-account-{user_indices[user_id]:03d}",
                amount=signed_amount,
                category=category,
                merchant=merchant,
                movement_type=movement_type,
                profile=user.profile,
                behavior_scenario=user.behavior_scenario,
                is_anomaly=is_anomaly,
                anomaly_scenario=anomaly_scenario,
                duplicate_of=duplicate_of,
                tx_hash="",
                occurrence=0,
                row_number=0,
            )
        )
        return transaction_id

    for user in users:
        parameters = PROFILE_PARAMETERS[user.profile]
        count_multiplier = 1.8 if user.behavior_scenario == "small_frequent" else 1.0
        median_amount = float(parameters["median_amount"])
        sigma = float(parameters["sigma"])

        for day_index, tx_date in enumerate(days):
            monthly_count = float(parameters["monthly_count"])
            expected_count = monthly_count / 30.44 * count_multiplier
            transaction_count = int(rng.poisson(expected_count))
            multiplier = _expense_multiplier(
                user.behavior_scenario,
                day_index,
                day_count,
            )
            for _ in range(transaction_count):
                category = str(rng.choice(EXPENSE_CATEGORIES, p=CATEGORY_WEIGHTS))
                merchant = str(rng.choice(MERCHANTS[category]))
                if user.behavior_scenario == "variance_change" and day_index / day_count >= 0.72:
                    daily_sigma = max(sigma * 2.5, 0.8)
                else:
                    daily_sigma = sigma
                amount = float(rng.lognormal(math.log(median_amount), daily_sigma))
                if user.behavior_scenario == "small_frequent":
                    amount *= 0.32
                else:
                    amount *= multiplier
                add_transaction(
                    user,
                    tx_date,
                    int(rng.integers(7, 23)),
                    int(rng.integers(0, 60)),
                    amount,
                    category,
                    merchant,
                )

        month_start = 0
        for offset in range(months):
            month_index = start_date.month - 1 + offset
            year = start_date.year + month_index // 12
            month = month_index % 12 + 1
            payday = date(year, month, 1)
            income = float(parameters["monthly_income"]) * float(
                rng.lognormal(0, 0.08 if user.behavior_scenario == "variable_income" else 0.025)
            )
            add_transaction(
                user,
                payday,
                8,
                0,
                income,
                "SALARIO",
                "Renda Mensal",
                movement_type="INCOME",
            )
            if user.behavior_scenario == "variable_income" and rng.random() < 0.65:
                extra_day = days[min(month_start + int(rng.integers(5, 25)), day_count - 1)]
                add_transaction(
                    user,
                    extra_day,
                    14,
                    30,
                    float(rng.lognormal(math.log(750), 0.9)),
                    "TRABALHO_AUTONOMO",
                    "Renda Variavel",
                    movement_type="INCOME",
                )
            month_start += calendar.monthrange(year, month)[1]

    behavior_spend_by_day: dict[tuple[str, date], float] = {}
    for transaction in transactions:
        if transaction.movement_type == "EXPENSE":
            key = (transaction.user_id, transaction.timestamp.date())
            behavior_spend_by_day[key] = behavior_spend_by_day.get(key, 0.0) + abs(
                float(transaction.amount)
            )

    for user in users:
        parameters = PROFILE_PARAMETERS[user.profile]
        base_amount = float(parameters["median_amount"])
        validation_last_date = test_start - timedelta(days=1)
        test_last_date = days[-1] - timedelta(days=12)
        injection_dates = (
            calibration_start
            + timedelta(
                days=int(
                    rng.integers(
                        0,
                        (validation_last_date - calibration_start).days + 1,
                    )
                )
            ),
            test_start
            + timedelta(days=int(rng.integers(0, (test_last_date - test_start).days + 1))),
        )
        for injection_date in injection_dates:
            add_transaction(
                user,
                injection_date,
                10,
                15,
                base_amount * 15,
                "CASA_UTILIDADES",
                "Compra Excepcional",
                is_anomaly=True,
                anomaly_scenario="extreme_purchase",
            )
            add_transaction(
                user,
                injection_date,
                12,
                10,
                base_amount * 3.2,
                "LAZER_CULTURA",
                "Evento Especial",
                is_anomaly=True,
                anomaly_scenario="moderate_purchase",
            )
            add_transaction(
                user,
                injection_date,
                13,
                20,
                base_amount * 6,
                "SAUDE",
                "Clinica Incomum",
                is_anomaly=True,
                anomaly_scenario="unusual_category",
            )
            add_transaction(
                user,
                injection_date,
                15,
                5,
                base_amount * 2.5,
                "OUTRAS_DESPESAS",
                f"Estabelecimento Novo {user_indices[user.user_id]:03d}",
                is_anomaly=True,
                anomaly_scenario="unusual_merchant",
            )
            for burst_index in range(5):
                add_transaction(
                    user,
                    injection_date,
                    17,
                    5 + burst_index * 3,
                    base_amount * 0.22,
                    "ALIMENTACAO",
                    "Conveniencia Expressa",
                    is_anomaly=True,
                    anomaly_scenario="frequency_burst",
                )

            first_duplicate = add_transaction(
                user,
                injection_date,
                18,
                0,
                base_amount * 1.1,
                "ALIMENTACAO",
                "Mercado Repetido",
            )
            add_transaction(
                user,
                injection_date,
                18,
                25,
                base_amount * 1.1,
                "ALIMENTACAO",
                "Mercado Repetido",
                is_anomaly=True,
                anomaly_scenario="same_day_duplicate",
                duplicate_of=first_duplicate,
            )
            first_near_duplicate = add_transaction(
                user,
                injection_date,
                19,
                0,
                base_amount * 0.85,
                "ALIMENTACAO",
                "Lanchonete Repetida",
            )
            add_transaction(
                user,
                injection_date,
                19,
                18,
                base_amount * 0.85,
                "ALIMENTACAO",
                "Lanchonete Repetida",
                is_anomaly=True,
                anomaly_scenario="near_time_duplicate",
                duplicate_of=first_near_duplicate,
            )

        repeated_start_min = max(days[0], test_start - timedelta(days=18))
        repeated_start_max = test_start - timedelta(days=9)
        repeated_start = repeated_start_min + timedelta(
            days=int(rng.integers(0, (repeated_start_max - repeated_start_min).days + 1))
        )
        first_repeat = add_transaction(
            user,
            repeated_start,
            9,
            45,
            base_amount * 1.25,
            "TRANSPORTE",
            "Pagamento Repetido",
        )
        add_transaction(
            user,
            repeated_start + timedelta(days=9),
            9,
            45,
            base_amount * 1.25,
            "TRANSPORTE",
            "Pagamento Repetido",
            is_anomaly=True,
            anomaly_scenario="repeat_on_different_date",
            duplicate_of=first_repeat,
        )

    transactions.sort(key=lambda tx: (tx.timestamp, tx.user_id, tx.transaction_id))
    hash_occurrences: dict[tuple[str, str], int] = {}
    import_rows: dict[str, int] = {}
    finalized: list[SyntheticTransaction] = []
    for transaction in transactions:
        canonical = "|".join(
            (
                transaction.account_key,
                transaction.timestamp.date().isoformat(),
                transaction.merchant.casefold(),
                f"{transaction.amount:.2f}",
            )
        )
        tx_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        occurrence_key = (transaction.user_id, tx_hash)
        occurrence = hash_occurrences.get(occurrence_key, 0) + 1
        hash_occurrences[occurrence_key] = occurrence
        row_number = import_rows.get(transaction.import_id, 0) + 1
        import_rows[transaction.import_id] = row_number
        finalized.append(
            SyntheticTransaction(
                **{
                    **asdict(transaction),
                    "tx_hash": tx_hash,
                    "occurrence": occurrence,
                    "row_number": row_number,
                }
            )
        )

    for user in users:
        points = _truth_indices(user.behavior_scenario, day_count)
        for point_index in points:
            change_points.append(
                ChangePointTruth(
                    user_id=user.user_id,
                    profile=user.profile,
                    scenario=user.behavior_scenario,
                    point_index=point_index,
                    point_date=days[point_index],
                )
            )
        for point_index, point_date in enumerate(days):
            series.append(
                SyntheticSeriesPoint(
                    user_id=user.user_id,
                    profile=user.profile,
                    scenario=user.behavior_scenario,
                    point_index=point_index,
                    point_date=point_date,
                    spend=round(
                        behavior_spend_by_day.get((user.user_id, point_date), 0.0),
                        2,
                    ),
                )
            )

    return SyntheticDataset(
        seed=seed,
        users=tuple(users),
        transactions=tuple(finalized),
        series=tuple(series),
        change_points=tuple(change_points),
        first_date=days[0],
        last_date=days[-1],
        calibration_start=calibration_start,
        test_start=test_start,
    )


def _write_csv(path: Path, fieldnames: tuple[str, ...], rows: Iterable[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_dataset(
    dataset: SyntheticDataset,
    output_dir: Path,
    *,
    dataset_version: str | None = None,
) -> dict[str, object]:
    """Write deterministic CSV artifacts and a manifest for one dataset seed."""
    if dataset_version is not None and not dataset_version.strip():
        raise ValueError("dataset_version must not be empty.")
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(
        output_dir / "users.csv",
        ("user_id", "email", "profile", "behavior_scenario"),
        (asdict(user) for user in dataset.users),
    )
    transaction_fields = tuple(SyntheticTransaction.__dataclass_fields__)
    transaction_rows = []
    for transaction in dataset.transactions:
        row = asdict(transaction)
        row["timestamp"] = transaction.timestamp.isoformat()
        row["amount"] = f"{transaction.amount:.2f}"
        row["is_anomaly"] = int(transaction.is_anomaly)
        transaction_rows.append(row)
    _write_csv(output_dir / "transactions.csv", transaction_fields, transaction_rows)
    _write_csv(
        output_dir / "daily-spending.csv",
        ("user_id", "profile", "scenario", "point_index", "point_date", "spend"),
        (
            {
                **asdict(point),
                "point_date": point.point_date.isoformat(),
            }
            for point in dataset.series
        ),
    )
    _write_csv(
        output_dir / "change-points.csv",
        ("user_id", "profile", "scenario", "point_index", "point_date"),
        (
            {
                **asdict(point),
                "point_date": point.point_date.isoformat(),
            }
            for point in dataset.change_points
        ),
    )
    digest = hashlib.sha256()
    for transaction in dataset.transactions:
        digest.update(
            (
                f"transaction|{transaction.transaction_id}|{transaction.user_id}|"
                f"{transaction.timestamp.isoformat()}|{transaction.amount:.2f}|"
                f"{transaction.category}|{transaction.merchant}|"
                f"{transaction.movement_type}|{transaction.profile}|"
                f"{transaction.behavior_scenario}|{transaction.is_anomaly}|"
                f"{transaction.anomaly_scenario}|{transaction.duplicate_of}\n"
            ).encode("utf-8")
        )
    for point in dataset.series:
        digest.update(
            (
                f"series|{point.user_id}|{point.point_index}|"
                f"{point.point_date.isoformat()}|{point.spend:.2f}\n"
            ).encode("utf-8")
        )
    for point in dataset.change_points:
        digest.update(
            (
                f"change-point|{point.user_id}|{point.point_index}|"
                f"{point.point_date.isoformat()}|{point.scenario}\n"
            ).encode("utf-8")
        )
    if dataset_version is not None:
        digest.update(f"version|{dataset_version}\n".encode("utf-8"))
    manifest: dict[str, object] = {
        "seed": dataset.seed,
        "user_count": len(dataset.users),
        "transaction_count": len(dataset.transactions),
        "anomaly_count": sum(tx.is_anomaly for tx in dataset.transactions),
        "time_series_points": len(dataset.series),
        "true_change_points": len(dataset.change_points),
        "first_date": dataset.first_date.isoformat(),
        "last_date": dataset.last_date.isoformat(),
        "calibration_start": dataset.calibration_start.isoformat(),
        "test_start": dataset.test_start.isoformat(),
        "dataset_sha256": digest.hexdigest(),
    }
    if dataset_version is not None:
        manifest["dataset_version"] = dataset_version
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def read_transactions(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def read_users(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def read_series(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def read_change_points(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))
