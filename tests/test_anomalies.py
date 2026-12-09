import math
from datetime import date
from decimal import Decimal

import pytest
from finapp_common.anomalies import (
    Transaction,
    detect_persistent_spending_increase,
    detect_unusual_spend,
    find_possible_duplicates,
    iqr_bounds,
    percentile,
    robust_z_score,
)


def test_robust_z_score_uses_history_and_handles_zero_mad():
    history = [100, 100, 100, 100, 100]

    assert robust_z_score(100, history) == 0
    assert robust_z_score(250, history) == math.inf
    assert robust_z_score(250, [100, 100]) is None
    with pytest.raises(ValueError, match="finite number"):
        robust_z_score(math.nan, [])


def test_unusual_spend_requires_both_robust_score_and_p90():
    history = [100, 110, 120, 130, 140, 150]

    finding = detect_unusual_spend(500, history)

    assert finding is not None
    assert finding.median == 125
    assert finding.percentile_90 == pytest.approx(145)
    assert finding.robust_z_score > 3.5
    assert detect_unusual_spend(145, history) is None


def test_percentile_and_iqr_use_interpolated_quartiles():
    values = [2, 4, 6, 8, 10, 12, 14, 16, 50]

    assert percentile(values, 50) == 10
    assert iqr_bounds(values) == (-6, 26)


def test_possible_duplicates_are_scoped_to_user_date_amount_and_merchant():
    today = date(2026, 12, 7)
    transactions = [
        Transaction("a", "user-1", today, Decimal("-129.90"), " Loja  X "),
        Transaction("b", "user-1", today, Decimal("129.90"), "loja x"),
        Transaction("c", "user-2", today, Decimal("129.90"), "loja x"),
        Transaction("d", "user-1", date(2026, 12, 6), Decimal("129.90"), "loja x"),
    ]

    duplicates = find_possible_duplicates(transactions)

    assert len(duplicates) == 1
    assert duplicates[0].transaction_ids == ("a", "b")
    assert duplicates[0].merchant == "loja x"


def test_spending_increase_must_be_sustained_for_recent_months():
    assert detect_persistent_spending_increase([100, 100, 100, 160, 170]) is not None
    assert detect_persistent_spending_increase([100, 100, 100, 300, 100]) is None
    assert detect_persistent_spending_increase([100, 100, 100, 160]) is None
