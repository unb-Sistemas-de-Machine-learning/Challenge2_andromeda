"""Financial anomaly detection methods for canonical transaction data."""

from __future__ import annotations

import math
import statistics
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Literal, Sequence

if TYPE_CHECKING:
    from numpy.typing import ArrayLike
    from sklearn.ensemble import IsolationForest

MIN_HISTORY = 5


@dataclass(frozen=True)
class SpendingAnomaly:
    amount: float
    median: float
    robust_z_score: float
    percentile_90: float


@dataclass(frozen=True)
class Transaction:
    transaction_id: str
    user_id: str
    transaction_date: date
    amount: Decimal | float
    merchant: str


@dataclass(frozen=True)
class DuplicateGroup:
    user_id: str
    transaction_date: date
    amount: float
    merchant: str
    transaction_ids: tuple[str, ...]


@dataclass(frozen=True)
class SpendingShift:
    baseline_average: float
    recent_average: float
    increase_ratio: float


@dataclass(frozen=True)
class IsolationForestResult:
    labels: tuple[int, ...]
    anomaly_scores: tuple[float, ...]
    model: IsolationForest


@dataclass(frozen=True)
class ChangePointResult:
    change_points: tuple[int, ...]
    segment_ends: tuple[int, ...]
    penalty: float


def _finite_number(value: Decimal | float | int, name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{name} must be a finite number.") from error
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number.")
    return result


def _history_values(values: Sequence[Decimal | float | int]) -> list[float]:
    return [_finite_number(value, "History value") for value in values]


def percentile(values: Sequence[Decimal | float | int], percent: float) -> float:
    """Return a linearly interpolated percentile in the inclusive range 0..100."""
    numbers = sorted(_history_values(values))
    if not numbers:
        raise ValueError("At least one value is required.")
    if not math.isfinite(percent) or not 0 <= percent <= 100:
        raise ValueError("Percent must be between 0 and 100.")

    position = (len(numbers) - 1) * percent / 100
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return numbers[lower]
    fraction = position - lower
    return numbers[lower] + (numbers[upper] - numbers[lower]) * fraction


def iqr_bounds(
    values: Sequence[Decimal | float | int], multiplier: float = 1.5
) -> tuple[float, float]:
    """Return Tukey lower and upper fences (Q1 - k*IQR, Q3 + k*IQR)."""
    if not math.isfinite(multiplier) or multiplier < 0:
        raise ValueError("Multiplier must be a finite non-negative number.")
    q1 = percentile(values, 25)
    q3 = percentile(values, 75)
    spread = q3 - q1
    return q1 - multiplier * spread, q3 + multiplier * spread


def robust_z_score(
    value: Decimal | float | int,
    history: Sequence[Decimal | float | int],
    min_history: int = MIN_HISTORY,
) -> float | None:
    """Score one observation against historical values, excluding the observation itself."""
    if min_history < 1:
        raise ValueError("Minimum history must be at least one.")
    observation = _finite_number(value, "Value")
    numbers = _history_values(history)
    if len(numbers) < min_history:
        return None

    median = statistics.median(numbers)
    mad = statistics.median(abs(item - median) for item in numbers)
    if mad == 0:
        if observation == median:
            return 0.0
        return math.inf if observation > median else -math.inf
    return (observation - median) / (1.4826 * mad)


def detect_unusual_spend(
    amount: Decimal | float | int,
    category_history: Sequence[Decimal | float | int],
    *,
    z_threshold: float = 3.5,
    min_history: int = MIN_HISTORY,
) -> SpendingAnomaly | None:
    """Flag high spend magnitudes when robust Z-score and historical P90 are exceeded."""
    observation = abs(_finite_number(amount, "Amount"))
    if not math.isfinite(z_threshold) or z_threshold <= 0:
        raise ValueError("Z-score threshold must be a finite positive number.")

    numbers = [abs(value) for value in _history_values(category_history)]
    score = robust_z_score(observation, numbers, min_history=min_history)
    if score is None:
        return None

    median = statistics.median(numbers)
    p90 = percentile(numbers, 90)
    if score <= z_threshold or observation <= p90:
        return None
    return SpendingAnomaly(
        amount=observation,
        median=median,
        robust_z_score=score,
        percentile_90=p90,
    )


def find_possible_duplicates(
    transactions: Sequence[Transaction],
) -> list[DuplicateGroup]:
    """Group canonical transactions by user, date, amount, and normalized merchant."""
    groups: dict[tuple[str, date, float, str], list[str]] = {}
    for transaction in transactions:
        amount = abs(_finite_number(transaction.amount, "Transaction amount"))
        merchant = " ".join(
            unicodedata.normalize("NFKC", transaction.merchant).split()
        ).casefold()
        if not merchant:
            continue
        key = (transaction.user_id, transaction.transaction_date, amount, merchant)
        groups.setdefault(key, []).append(transaction.transaction_id)

    duplicates = [
        DuplicateGroup(
            user_id=user_id,
            transaction_date=transaction_date,
            amount=amount,
            merchant=merchant,
            transaction_ids=tuple(sorted(set(transaction_ids))),
        )
        for (user_id, transaction_date, amount, merchant), transaction_ids in groups.items()
        if len(set(transaction_ids)) > 1
    ]
    return sorted(
        duplicates,
        key=lambda group: (
            group.transaction_date,
            group.user_id,
            group.merchant,
            group.amount,
        ),
    )


def detect_persistent_spending_increase(
    monthly_spending: Sequence[Decimal | float | int],
    *,
    baseline_months: int = 3,
    recent_months: int = 2,
    increase_threshold: float = 0.5,
) -> SpendingShift | None:
    """Detect an increase sustained across each recent month versus a prior baseline."""
    if baseline_months < 1 or recent_months < 1:
        raise ValueError("Baseline and recent periods must each contain at least one month.")
    if not math.isfinite(increase_threshold) or increase_threshold < 0:
        raise ValueError("Increase threshold must be a finite non-negative number.")

    values = _history_values(monthly_spending)
    required_months = baseline_months + recent_months
    if len(values) < required_months:
        return None
    if any(value < 0 for value in values):
        raise ValueError("Monthly spending must be non-negative.")

    baseline = values[-required_months:-recent_months]
    recent = values[-recent_months:]
    baseline_average = statistics.fmean(baseline)
    if baseline_average == 0:
        return None

    recent_average = statistics.fmean(recent)
    increase_ratio = recent_average / baseline_average - 1
    sustained_limit = baseline_average * (1 + increase_threshold)
    if increase_ratio < increase_threshold or any(value <= sustained_limit for value in recent):
        return None
    return SpendingShift(
        baseline_average=baseline_average,
        recent_average=recent_average,
        increase_ratio=increase_ratio,
    )


def detect_isolation_forest(
    features: ArrayLike,
    *,
    n_estimators: int = 1000,
    contamination: float | Literal["auto"] = 0.05,
    max_samples: int | float | Literal["auto"] = "auto",
    max_features: int | float = 1.0,
    random_state: int = 42,
    prediction_features: ArrayLike | None = None,
) -> IsolationForestResult:
    """Fit Isolation Forest and score fit or holdout rows; higher scores are more anomalous."""
    import numpy as np
    from sklearn.ensemble import IsolationForest

    if (
        isinstance(n_estimators, bool)
        or not isinstance(n_estimators, int)
        or n_estimators < 1
    ):
        raise ValueError("n_estimators must be a positive integer.")
    if isinstance(contamination, str):
        if contamination != "auto":
            raise ValueError("contamination must be 'auto' or in the interval (0, 0.5].")
    elif (
        isinstance(contamination, bool)
        or not math.isfinite(contamination)
        or not 0 < contamination <= 0.5
    ):
        raise ValueError("contamination must be 'auto' or in the interval (0, 0.5].")
    if isinstance(max_samples, str):
        if max_samples != "auto":
            raise ValueError("max_samples must be 'auto', a positive integer, or a fraction in (0, 1].")
    elif isinstance(max_samples, bool) or (
        isinstance(max_samples, int) and max_samples < 1
    ) or (
        isinstance(max_samples, float)
        and (not math.isfinite(max_samples) or not 0 < max_samples <= 1)
    ) or not isinstance(max_samples, (int, float)):
        raise ValueError("max_samples must be 'auto', a positive integer, or a fraction in (0, 1].")
    if (
        isinstance(max_features, bool)
        or isinstance(max_features, int) and max_features < 1
        or isinstance(max_features, float)
        and (not math.isfinite(max_features) or not 0 < max_features <= 1)
        or not isinstance(max_features, (int, float))
    ):
        raise ValueError("max_features must be a positive integer or a fraction in (0, 1].")
    if (
        isinstance(random_state, bool)
        or not isinstance(random_state, int)
        or random_state < 0
    ):
        raise ValueError("random_state must be a non-negative integer.")

    matrix = np.asarray(features, dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[0] < 2 or matrix.shape[1] < 1:
        raise ValueError("features must be a 2D array with at least two rows and one column.")
    if not np.isfinite(matrix).all():
        raise ValueError("features must contain only finite numbers.")

    evaluation_matrix = matrix
    if prediction_features is not None:
        evaluation_matrix = np.asarray(prediction_features, dtype=np.float64)
        if (
            evaluation_matrix.ndim != 2
            or evaluation_matrix.shape[0] < 1
            or evaluation_matrix.shape[1] != matrix.shape[1]
        ):
            raise ValueError("prediction_features must be 2D with the same feature count.")
        if not np.isfinite(evaluation_matrix).all():
            raise ValueError("prediction_features must contain only finite numbers.")

    model = IsolationForest(
        n_estimators=n_estimators,
        max_samples=max_samples,
        max_features=max_features,
        contamination=contamination,
        random_state=random_state,
        n_jobs=-1,
    )
    model.fit(matrix)
    labels = model.predict(evaluation_matrix)
    scores = -model.decision_function(evaluation_matrix)
    return IsolationForestResult(
        labels=tuple(int(label) for label in labels),
        anomaly_scores=tuple(float(score) for score in scores),
        model=model,
    )


def detect_change_points(
    signal: ArrayLike,
    *,
    penalty: float = 10.0,
    min_size: int = 2,
) -> ChangePointResult:
    """Detect mean changes with PELT and an L2 cost; boundaries are zero-based indices."""
    import numpy as np

    if not math.isfinite(penalty) or penalty <= 0:
        raise ValueError("penalty must be a finite positive number.")
    if isinstance(min_size, bool) or not isinstance(min_size, int) or min_size < 2:
        raise ValueError("min_size must be an integer of at least two.")

    values = np.asarray(signal, dtype=np.float64)
    if values.ndim == 1:
        values = values.reshape(-1, 1)
    if values.ndim != 2 or values.shape[1] < 1:
        raise ValueError("signal must be a one- or two-dimensional numeric array.")
    if values.shape[0] < min_size:
        raise ValueError("signal must contain at least min_size observations.")
    if not np.isfinite(values).all():
        raise ValueError("signal must contain only finite numbers.")

    length = int(values.shape[0])
    prefix_sum = np.concatenate(
        (np.zeros((1, values.shape[1])), np.cumsum(values, axis=0)),
        axis=0,
    )
    squared_values = np.einsum("ij,ij->i", values, values)
    prefix_squared_sum = np.concatenate(([0.0], np.cumsum(squared_values)))

    def segment_cost(start: int, end: int) -> float:
        total = prefix_sum[end] - prefix_sum[start]
        squared_total = prefix_squared_sum[end] - prefix_squared_sum[start]
        centered_cost = squared_total - float(np.dot(total, total)) / (end - start)
        return max(centered_cost, 0.0)

    best_cost = [math.inf] * (length + 1)
    previous: list[int | None] = [None] * (length + 1)
    best_cost[0] = 0.0
    candidates = [0]

    for end in range(min_size, length + 1):
        feasible = [start for start in candidates if end - start >= min_size]
        candidate_costs = {
            start: best_cost[start] + segment_cost(start, end) + penalty
            for start in feasible
        }
        best_start = min(candidate_costs, key=candidate_costs.__getitem__)
        best_cost[end] = candidate_costs[best_start]
        previous[end] = best_start

        candidates = [
            start
            for start in candidates
            if end - start < min_size
            or best_cost[start] + segment_cost(start, end) <= best_cost[end] + 1e-12
        ]
        candidates.append(end)

    boundaries: list[int] = []
    end = length
    while end:
        start = previous[end]
        if start is None:
            raise RuntimeError("Unable to reconstruct PELT segmentation.")
        if start:
            boundaries.append(start)
        end = start
    boundaries.reverse()
    segment_ends = tuple((*boundaries, length))

    return ChangePointResult(
        change_points=tuple(boundaries),
        segment_ends=segment_ends,
        penalty=penalty,
    )
