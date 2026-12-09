"""Load and read synthetic rows using the canonical FinApp PostgreSQL schema."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter
from datetime import date, datetime
from typing import Any

from sqlalchemy import Engine, text

from .dataset import SyntheticDataset, SyntheticTransaction


def _synthetic_import_digest(transactions: list[SyntheticTransaction]) -> str:
    payload = io.StringIO(newline="")
    writer = csv.writer(payload, lineterminator="\n")
    writer.writerow(
        (
            "transaction_id",
            "user_id",
            "tx_date",
            "description_norm",
            "amount",
            "account_key",
            "source_transaction_id",
            "tx_hash",
            "occurrence",
        )
    )
    for transaction in sorted(transactions, key=lambda row: row.row_number):
        writer.writerow(
            (
                transaction.transaction_id,
                transaction.user_id,
                transaction.timestamp.date().isoformat(),
                transaction.merchant,
                f"{transaction.amount:.2f}",
                transaction.account_key,
                transaction.transaction_id,
                transaction.tx_hash,
                transaction.occurrence,
            )
        )
    return hashlib.sha256(payload.getvalue().encode("utf-8")).hexdigest()

_DELETE_SYNTHETIC_STATEMENTS = (
    text(
        """
    DELETE FROM silver.import_transactions
    WHERE import_id IN (
        SELECT import_id FROM ops.imports
        WHERE user_id IN (SELECT user_id FROM ops.users WHERE email LIKE :email_pattern)
    )
    """
    ),
    text(
        """
    DELETE FROM gold.transaction_category
    WHERE transaction_id IN (
        SELECT transaction_id FROM silver.transactions
        WHERE user_id IN (SELECT user_id FROM ops.users WHERE email LIKE :email_pattern)
    )
    """
    ),
    text(
        """
    DELETE FROM ops.category_corrections
    WHERE user_id IN (SELECT user_id FROM ops.users WHERE email LIKE :email_pattern);
    """
    ),
    text(
        """
    DELETE FROM ops.alert_state
    WHERE user_id IN (SELECT user_id FROM ops.users WHERE email LIKE :email_pattern);
    """
    ),
    text(
        """
    DELETE FROM silver.transactions
    WHERE user_id IN (SELECT user_id FROM ops.users WHERE email LIKE :email_pattern);
    """
    ),
    text(
        """
    DELETE FROM ops.imports
    WHERE user_id IN (SELECT user_id FROM ops.users WHERE email LIKE :email_pattern);
    """
    ),
    text(
        """
    DELETE FROM ops.profiles
    WHERE user_id IN (SELECT user_id FROM ops.users WHERE email LIKE :email_pattern);
    """
    ),
    text(
        """
    DELETE FROM ops.users
    WHERE email LIKE :email_pattern;
    """
    ),
)

_INSERT_USERS = text(
    """
    INSERT INTO ops.users (user_id, email, password_hash, consent_training)
    VALUES (CAST(:user_id AS UUID), :email, :password_hash, FALSE)
    """
)

_INSERT_PROFILES = text(
    """
    INSERT INTO ops.profiles (user_id, data)
    VALUES (CAST(:user_id AS UUID), CAST(:data AS JSONB))
    """
)

_INSERT_IMPORTS = text(
    """
    INSERT INTO ops.imports (
        import_id, user_id, source, file_sha256, bronze_key, account_key,
        reference_year, status, rows_total, rows_inserted, rows_duplicate,
        rows_invalid, period_start, period_end
    )
    VALUES (
        CAST(:import_id AS UUID), CAST(:user_id AS UUID), 'csv', :file_sha256, :bronze_key, :account_key,
        :reference_year, 'done', :rows_total, :rows_inserted, 0,
        0, :period_start, :period_end
    )
    """
)

_INSERT_TRANSACTIONS = text(
    """
    INSERT INTO silver.transactions (
        transaction_id, import_id, user_id, tx_date, description_norm,
        amount, account_key, source_transaction_id, tx_hash, occurrence
    )
    VALUES (
        CAST(:transaction_id AS UUID), CAST(:import_id AS UUID), CAST(:user_id AS UUID),
        :tx_date, :description_norm,
        :amount, :account_key, :source_transaction_id, :tx_hash, :occurrence
    )
    """
)

_INSERT_IMPORT_LINKS = text(
    """
    INSERT INTO silver.import_transactions (import_id, row_number, transaction_id)
    VALUES (CAST(:import_id AS UUID), :row_number, CAST(:transaction_id AS UUID))
    """
)


def load_dataset(engine: Engine, dataset: SyntheticDataset) -> dict[str, int]:
    """Replace only this seed's synthetic users and rows in the isolated lab DB."""
    email_pattern = f"anomaly-lab-seed-{dataset.seed}-%@example.invalid"
    expected_categories = {transaction.category for transaction in dataset.transactions}

    with engine.begin() as connection:
        active_categories = set(
            connection.execute(
                text("SELECT code FROM ops.categories WHERE is_active")
            ).scalars()
        )
        unknown_categories = expected_categories - active_categories
        if unknown_categories:
            raise ValueError(
                "Synthetic dataset contains categories missing from the canonical catalog: "
                + ", ".join(sorted(unknown_categories))
            )
        for statement in _DELETE_SYNTHETIC_STATEMENTS:
            connection.execute(statement, {"email_pattern": email_pattern})

        connection.execute(
            _INSERT_USERS,
            [
                {
                    "user_id": user.user_id,
                    "email": user.email,
                    "password_hash": "!synthetic-lab-non-authenticatable!",
                }
                for user in dataset.users
            ],
        )
        connection.execute(
            _INSERT_PROFILES,
            [
                {
                    "user_id": user.user_id,
                    "data": json.dumps(
                        {
                            "status": "classificado",
                            "principal": user.profile,
                            "secundario": None,
                            "synthetic_seed": dataset.seed,
                            "synthetic_behavior_scenario": user.behavior_scenario,
                        },
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                }
                for user in dataset.users
            ],
        )

        imports: dict[str, dict[str, Any]] = {}
        transactions_by_import: dict[str, list[SyntheticTransaction]] = {}
        for transaction in dataset.transactions:
            record = imports.setdefault(
                transaction.import_id,
                {
                    "import_id": transaction.import_id,
                    "user_id": transaction.user_id,
                    "account_key": transaction.account_key,
                    "reference_year": transaction.timestamp.year,
                    "period_start": transaction.timestamp.date(),
                    "period_end": transaction.timestamp.date(),
                    "rows_total": 0,
                    "rows_inserted": 0,
                    "month_key": transaction.timestamp.strftime("%Y-%m"),
                },
            )
            record["rows_total"] += 1
            record["rows_inserted"] += 1
            record["period_start"] = min(record["period_start"], transaction.timestamp.date())
            record["period_end"] = max(record["period_end"], transaction.timestamp.date())
            transactions_by_import.setdefault(transaction.import_id, []).append(transaction)

        import_rows = []
        for record in imports.values():
            import_id = record["import_id"]
            month_key = record["month_key"]
            import_rows.append(
                {
                    "import_id": import_id,
                    "user_id": record["user_id"],
                    "account_key": record["account_key"],
                    "reference_year": record["reference_year"],
                    "rows_total": record["rows_total"],
                    "rows_inserted": record["rows_inserted"],
                    "period_start": record["period_start"],
                    "period_end": record["period_end"],
                    "file_sha256": _synthetic_import_digest(
                        transactions_by_import[import_id]
                    ),
                    "bronze_key": (
                        f"synthetic-lab/{dataset.seed}/{record['user_id']}/{month_key}.csv"
                    ),
                }
            )
        connection.execute(_INSERT_IMPORTS, import_rows)

        transaction_rows = [
            {
                "transaction_id": transaction.transaction_id,
                "import_id": transaction.import_id,
                "user_id": transaction.user_id,
                "tx_date": transaction.timestamp.date(),
                "description_norm": transaction.merchant,
                "amount": transaction.amount,
                "account_key": transaction.account_key,
                "source_transaction_id": transaction.transaction_id,
                "tx_hash": transaction.tx_hash,
                "occurrence": transaction.occurrence,
            }
            for transaction in dataset.transactions
        ]
        connection.execute(_INSERT_TRANSACTIONS, transaction_rows)
        connection.execute(
            _INSERT_IMPORT_LINKS,
            [
                {
                    "import_id": transaction.import_id,
                    "row_number": transaction.row_number,
                    "transaction_id": transaction.transaction_id,
                }
                for transaction in dataset.transactions
            ],
        )

    return {
        "users": len(dataset.users),
        "imports": len(imports),
        "transactions": len(dataset.transactions),
        "categories": len(expected_categories),
    }


def load_lab_transactions(
    engine: Engine,
    seed: int,
    ground_truth_by_id: dict[str, dict[str, str]],
) -> list[dict[str, Any]]:
    """Read only lab users from Silver and join their external synthetic ground truth."""
    query = text(
        """
        SELECT
            t.transaction_id::text AS transaction_id,
            t.user_id::text AS user_id,
            t.tx_date,
            t.description_norm AS merchant,
            t.amount,
            t.account_key,
            p.data ->> 'principal' AS profile
        FROM silver.transactions AS t
        JOIN ops.users AS u ON u.user_id = t.user_id
        JOIN ops.profiles AS p ON p.user_id = t.user_id
        WHERE u.email LIKE :email_pattern
        ORDER BY t.tx_date, t.user_id, t.transaction_id
        """
    )
    with engine.connect() as connection:
        silver_rows = connection.execute(
            query,
            {"email_pattern": f"anomaly-lab-seed-{seed}-%@example.invalid"},
        ).mappings().all()

    merged: list[dict[str, Any]] = []
    missing_ground_truth: list[str] = []
    loaded_ids: set[str] = set()
    for row in silver_rows:
        transaction_id = row["transaction_id"]
        truth = ground_truth_by_id.get(transaction_id)
        if truth is None:
            missing_ground_truth.append(transaction_id)
            continue
        timestamp = datetime.fromisoformat(truth["timestamp"])
        if truth["profile"] != row["profile"]:
            raise ValueError(f"Synthetic profile mismatch for transaction {transaction_id}.")
        loaded_ids.add(transaction_id)
        merged.append(
            {
                **truth,
                "transaction_id": transaction_id,
                "user_id": row["user_id"],
                "timestamp": timestamp,
                "tx_date": row["tx_date"],
                "amount": float(row["amount"]),
                "merchant": row["merchant"],
                "account_key": row["account_key"],
                "profile": row["profile"],
                "is_anomaly": truth["is_anomaly"] == "1",
            }
        )
    if missing_ground_truth:
        raise ValueError(
            f"{len(missing_ground_truth)} Silver rows have no synthetic ground truth; "
            f"example transaction_id={missing_ground_truth[0]}."
        )
    missing_silver_rows = set(ground_truth_by_id) - loaded_ids
    if missing_silver_rows:
        raise ValueError(
            f"{len(missing_silver_rows)} ground-truth rows are missing from Silver; "
            f"example transaction_id={min(missing_silver_rows)}."
        )
    return merged


def count_seed_rows(engine: Engine, seed: int) -> Counter[str]:
    """Return row counts for a seed without touching other users or schemas."""
    prefix = f"anomaly-lab-seed-{seed}-%@example.invalid"
    with engine.connect() as connection:
        users = connection.execute(
            text("SELECT count(*) FROM ops.users WHERE email LIKE :pattern"),
            {"pattern": prefix},
        ).scalar_one()
        transactions = connection.execute(
            text(
                """
                SELECT count(*) FROM silver.transactions AS t
                JOIN ops.users AS u ON u.user_id = t.user_id
                WHERE u.email LIKE :pattern
                """
            ),
            {"pattern": prefix},
        ).scalar_one()
    return Counter(users=int(users), transactions=int(transactions))


def load_lab_daily_series(
    engine: Engine,
    seed: int,
    series_metadata: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Aggregate expense values from Silver and attach only external series labels."""
    query = text(
        """
        SELECT t.user_id::text AS user_id, t.tx_date,
               COALESCE(SUM(-t.amount) FILTER (WHERE t.amount < 0), 0) AS spend
        FROM silver.transactions AS t
        JOIN ops.users AS u ON u.user_id = t.user_id
        WHERE u.email LIKE :email_pattern
        GROUP BY t.user_id, t.tx_date
        """
    )
    with engine.connect() as connection:
        rows = connection.execute(
            query,
            {"email_pattern": f"anomaly-lab-seed-{seed}-%@example.invalid"},
        ).mappings().all()

    spend_by_day = {
        (row["user_id"], row["tx_date"]): float(row["spend"])
        for row in rows
    }
    metadata_keys: set[tuple[str, date]] = set()
    user_ids: set[str] = set()
    result: list[dict[str, Any]] = []
    for point in series_metadata:
        user_id = str(point["user_id"])
        point_date = point["point_date"]
        if isinstance(point_date, str):
            point_date = date.fromisoformat(point_date)
        if not isinstance(point_date, date) or isinstance(point_date, datetime):
            raise ValueError(f"Invalid point_date for user {user_id}.")
        key = (user_id, point_date)
        if key in metadata_keys:
            raise ValueError(f"Duplicate series metadata for user {user_id} on {point_date}.")
        metadata_keys.add(key)
        user_ids.add(user_id)
        result.append(
            {
                **point,
                "point_date": point_date,
                "spend": spend_by_day.get(key, 0.0),
            }
        )

    database_user_ids = {user_id for user_id, _ in spend_by_day}
    if database_user_ids != user_ids:
        raise ValueError(
            "Silver users do not match synthetic series metadata "
            f"(Silver={len(database_user_ids)}, metadata={len(user_ids)})."
        )
    if not result:
        raise ValueError("No synthetic daily-series metadata was provided.")
    return sorted(result, key=lambda point: (point["user_id"], point["point_date"]))
