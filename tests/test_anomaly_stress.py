from collections import Counter

from experiments.anomalies.dataset import generate_dataset
from finapp_common.anomalies import (
    Transaction,
    detect_persistent_spending_increase,
    detect_unusual_spend,
    find_possible_duplicates,
)
from datetime import date
from decimal import Decimal


def test_stress_dataset_has_more_than_ten_thousand_transactions_and_is_reproducible():
    first = generate_dataset(seed=2026, user_count=50, months=6)
    second = generate_dataset(seed=2026, user_count=50, months=6)

    assert len(first.transactions) >= 10_000
    assert len(first.transactions) == len(second.transactions)
    assert [row.transaction_id for row in first.transactions] == [
        row.transaction_id for row in second.transactions
    ]
    assert len(first.users) == 50
    assert len({row.transaction_id for row in first.transactions}) == len(first.transactions)


def test_stress_dataset_covers_transactional_anomaly_scenarios():
    dataset = generate_dataset(seed=2026, user_count=50, months=6)
    anomaly_counts = Counter(
        row.anomaly_scenario for row in dataset.transactions if row.is_anomaly
    )

    expected = {
        "frequency_burst",
        "extreme_purchase",
        "moderate_purchase",
        "unusual_category",
        "unusual_merchant",
        "same_day_duplicate",
        "near_time_duplicate",
        "repeat_on_different_date",
    }
    assert expected.issubset(anomaly_counts.keys())
    assert anomaly_counts["same_day_duplicate"] > 0
    assert anomaly_counts["near_time_duplicate"] > 0
    assert anomaly_counts["extreme_purchase"] > 0


def test_stress_dataset_covers_behavior_profiles_and_both_cashflow_directions():
    dataset = generate_dataset(seed=2026, user_count=50, months=6)
    behavior_scenarios = {user.behavior_scenario for user in dataset.users}
    movement_types = {row.movement_type for row in dataset.transactions}

    assert len(behavior_scenarios) >= 8
    assert {"INCOME", "EXPENSE"}.issubset(movement_types)
    assert all(
        row.amount > 0 if row.movement_type == "INCOME" else row.amount < 0
        for row in dataset.transactions
    )


def test_detection_primitives_cover_unusual_spend_duplicates_and_persistent_shift():
    unusual = detect_unusual_spend(900, [90, 95, 100, 105, 110, 115])
    assert unusual is not None

    duplicates = find_possible_duplicates([
        Transaction("a", "u1", date(2026, 1, 1), Decimal("-89.90"), "Loja Central"),
        Transaction("b", "u1", date(2026, 1, 1), Decimal("-89.90"), " loja central "),
        Transaction("c", "u2", date(2026, 1, 1), Decimal("-89.90"), "Loja Central"),
    ])
    assert len(duplicates) == 1
    assert set(duplicates[0].transaction_ids) == {"a", "b"}

    shift = detect_persistent_spending_increase([100, 105, 98, 170, 180])
    assert shift is not None
    assert shift.increase_ratio >= 0.5
