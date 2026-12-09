"""Causal feature extraction for synthetic transaction anomaly experiments."""

from __future__ import annotations

import math
import statistics
import unicodedata
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

import numpy as np

from .dataset import FEATURE_CATEGORIES, PROFILES

FEATURE_NAMES = (
    "log_amount",
    "log_amount_vs_history_median",
    "historical_robust_z",
    "has_directional_history",
    "transactions_previous_7d",
    "transactions_previous_30d",
    "merchant_previous_30d",
    "is_income",
    "weekday_sin",
    "weekday_cos",
    "month_sin",
    "month_cos",
    "hour_sin",
    "hour_cos",
    *(f"profile_{profile}" for profile in PROFILES),
    *(f"category_{category}" for category in FEATURE_CATEGORIES),
)
CANDIDATE_FEATURE_NAMES = (
    *FEATURE_NAMES,
    "log_amount_vs_category_median",
    "category_robust_z",
    "category_transactions_previous_7d",
    "category_transactions_previous_30d",
    "same_merchant_near_amount_previous_24h",
)


@dataclass(frozen=True)
class FeatureMatrix:
    values: np.ndarray
    records: tuple[dict[str, Any], ...]
    feature_names: tuple[str, ...] = FEATURE_NAMES


def _record_datetime(record: dict[str, Any]) -> datetime:
    value = record.get("timestamp")
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time(), tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError as error:
            raise ValueError(
                f"Invalid timestamp for transaction {record.get('transaction_id')}."
            ) from error
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    raise ValueError(f"Missing timestamp for transaction {record.get('transaction_id')}.")


def build_transaction_features(
    records: list[dict[str, Any]],
    *,
    feature_set: str = "baseline",
) -> FeatureMatrix:
    """Build baseline or candidate features using only prior transaction history."""
    if not records:
        raise ValueError("At least one transaction is required.")
    if feature_set not in {"baseline", "candidate"}:
        raise ValueError("feature_set must be 'baseline' or 'candidate'.")
    feature_names = FEATURE_NAMES if feature_set == "baseline" else CANDIDATE_FEATURE_NAMES

    ordered = tuple(
        sorted(
            records,
            key=lambda row: (
                _record_datetime(row),
                str(row.get("user_id", "")),
                str(row.get("transaction_id", "")),
            ),
        )
    )
    user_history: dict[str, dict[bool, list[float]]] = defaultdict(lambda: {False: [], True: []})
    category_history: dict[tuple[str, str, bool], list[float]] = defaultdict(list)
    recent_events: dict[str, deque[datetime]] = defaultdict(deque)
    recent_merchants: dict[str, deque[tuple[datetime, str]]] = defaultdict(deque)
    recent_category_events: dict[tuple[str, str], deque[datetime]] = defaultdict(deque)
    recent_merchant_amounts: dict[str, deque[tuple[datetime, str, float]]] = defaultdict(deque)
    feature_rows: list[list[float]] = []
    pending_updates: list[tuple[str, bool, tuple[str, str, bool], float, datetime, str]] = []
    last_timestamp: datetime | None = None

    def flush_pending_updates() -> None:
        for (
            pending_user,
            pending_income,
            category_key,
            magnitude,
            timestamp,
            merchant,
        ) in pending_updates:
            user_history[pending_user][pending_income].append(magnitude)
            category_history[category_key].append(magnitude)
            recent_events[pending_user].append(timestamp)
            recent_merchants[pending_user].append((timestamp, merchant))
            recent_category_events[(pending_user, category_key[1])].append(timestamp)
            recent_merchant_amounts[pending_user].append((timestamp, merchant, magnitude))
        pending_updates.clear()

    for record in ordered:
        transaction_id = str(record.get("transaction_id", "unknown"))
        user_id = record.get("user_id")
        if not isinstance(user_id, str) or not user_id:
            raise ValueError(f"Missing user_id for transaction {transaction_id}.")
        profile = record.get("profile")
        if profile not in PROFILES:
            raise ValueError(f"Unknown profile for transaction {transaction_id}: {profile!r}.")
        category = record.get("category")
        if category not in FEATURE_CATEGORIES:
            raise ValueError(f"Unknown category for transaction {transaction_id}: {category!r}.")

        timestamp = _record_datetime(record)
        if last_timestamp is not None and timestamp != last_timestamp:
            flush_pending_updates()
        last_timestamp = timestamp
        try:
            amount = float(record["amount"])
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            raise ValueError(f"Invalid amount for transaction {transaction_id}.") from error
        if not math.isfinite(amount):
            raise ValueError(f"Non-finite amount for transaction {transaction_id}.")

        is_income = amount > 0
        magnitude = abs(amount)
        history = user_history[user_id][is_income]
        category_key = (user_id, str(category), is_income)
        category_values = category_history[category_key]
        prior_events = recent_events[user_id]
        merchant_history = recent_merchants[user_id]
        category_events = recent_category_events[(user_id, str(category))]
        merchant_amounts = recent_merchant_amounts[user_id]
        cutoff = timestamp - timedelta(days=30)
        while prior_events and prior_events[0] < cutoff:
            prior_events.popleft()
        while merchant_history and merchant_history[0][0] < cutoff:
            merchant_history.popleft()
        while category_events and category_events[0] < cutoff:
            category_events.popleft()
        while merchant_amounts and merchant_amounts[0][0] < cutoff:
            merchant_amounts.popleft()

        merchant = unicodedata.normalize("NFKC", str(record.get("merchant", ""))).strip().casefold()
        same_merchant_count = sum(
            1 for _, prior_merchant in merchant_history if merchant and prior_merchant == merchant
        )
        median = statistics.median(history) if history else 0.0
        if history:
            deviations = [abs(value - median) for value in history]
            mad = statistics.median(deviations)
            robust_z = (
                (magnitude - median) / (1.4826 * mad)
                if mad > 0
                else (0.0 if magnitude == median else math.copysign(20.0, magnitude - median))
            )
            robust_z = max(-20.0, min(20.0, robust_z))
            relative_amount = math.log1p(magnitude) - math.log1p(median)
        else:
            robust_z = 0.0
            relative_amount = 0.0
        category_median = statistics.median(category_values) if category_values else 0.0
        if category_values:
            category_mad = statistics.median(
                abs(value - category_median) for value in category_values
            )
            category_robust_z = (
                (magnitude - category_median) / (1.4826 * category_mad)
                if category_mad > 0
                else (
                    0.0
                    if magnitude == category_median
                    else math.copysign(20.0, magnitude - category_median)
                )
            )
            category_robust_z = max(-20.0, min(20.0, category_robust_z))
            category_relative_amount = math.log1p(magnitude) - math.log1p(category_median)
        else:
            category_robust_z = 0.0
            category_relative_amount = 0.0
        similar_prior_transactions = sum(
            1
            for prior_time, prior_merchant, prior_amount in merchant_amounts
            if merchant
            and prior_merchant == merchant
            and timestamp - prior_time <= timedelta(hours=24)
            and abs(magnitude - prior_amount) <= max(1.0, magnitude * 0.01)
        )

        weekday_angle = 2 * math.pi * timestamp.weekday() / 7
        month_angle = 2 * math.pi * (timestamp.month - 1) / 12
        hour_angle = 2 * math.pi * (timestamp.hour + timestamp.minute / 60) / 24
        feature_row = [
            math.log1p(magnitude),
            relative_amount,
            robust_z,
            float(bool(history)),
            float(sum((timestamp - event).days < 7 for event in prior_events)),
            float(len(prior_events)),
            float(same_merchant_count),
            float(is_income),
            math.sin(weekday_angle),
            math.cos(weekday_angle),
            math.sin(month_angle),
            math.cos(month_angle),
            math.sin(hour_angle),
            math.cos(hour_angle),
            *(float(profile == expected) for expected in PROFILES),
            *(float(category == expected) for expected in FEATURE_CATEGORIES),
        ]
        feature_rows.append(feature_row)
        if feature_set == "candidate":
            feature_rows[-1].extend(
                (
                    category_relative_amount,
                    category_robust_z,
                    float(
                        sum((timestamp - event) < timedelta(days=7) for event in category_events)
                    ),
                    float(len(category_events)),
                    float(similar_prior_transactions),
                )
            )

        pending_updates.append((user_id, is_income, category_key, magnitude, timestamp, merchant))

    flush_pending_updates()
    values = np.asarray(feature_rows, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] != len(feature_names):
        raise RuntimeError("Feature extraction produced an unexpected matrix shape.")
    if not np.isfinite(values).all():
        raise RuntimeError("Feature extraction produced non-finite values.")
    return FeatureMatrix(values=values, records=ordered, feature_names=feature_names)
