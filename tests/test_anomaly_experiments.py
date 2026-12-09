from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from experiments.anomalies import runner as anomaly_runner
from experiments.anomalies.dataset import _truth_indices, generate_dataset
from experiments.anomalies.features import (
    CANDIDATE_FEATURE_NAMES,
    FEATURE_NAMES,
    build_transaction_features,
)
from experiments.anomalies.metrics import (
    aggregate_temporal_metrics,
    binary_metrics,
    causal_temporal_metrics,
    grouped_binary_metrics,
    summarize_metric_runs,
    temporal_metrics,
)
from experiments.anomalies.runner import (
    _parse_seed_list,
    _rolling_causal_predictions,
    isolation_forest_parameter_grid,
)


def test_dataset_is_reproducible_and_has_test_period_labels() -> None:
    first = generate_dataset(seed=13, user_count=50, months=6)
    second = generate_dataset(seed=13, user_count=50, months=6)

    assert first.transactions == second.transactions
    assert first.change_points == second.change_points
    assert any(point.point_date >= first.test_start for point in first.change_points)
    assert any(
        transaction.is_anomaly and transaction.timestamp.date() >= first.test_start
        for transaction in first.transactions
    )
    assert first.series == second.series


def test_transaction_anomaly_injections_are_distributed_and_series_is_clean() -> None:
    dataset = generate_dataset(seed=43, user_count=50, months=6)
    injected_dates: dict[str, set[object]] = {}
    for transaction in dataset.transactions:
        if transaction.anomaly_scenario == "extreme_purchase":
            injected_dates.setdefault(transaction.user_id, set()).add(transaction.timestamp.date())
    validation_dates = {
        next(iter(sorted(dates)))
        for dates in injected_dates.values()
        if min(dates) < dataset.test_start
    }
    test_dates = {
        max(dates) for dates in injected_dates.values() if max(dates) >= dataset.test_start
    }
    assert len(validation_dates) > 1
    assert len(test_dates) > 1

    excluded_partner_merchants = {
        "Mercado Repetido",
        "Lanchonete Repetida",
        "Pagamento Repetido",
    }
    expected_spend: dict[tuple[str, object], float] = {}
    for transaction in dataset.transactions:
        if (
            transaction.movement_type == "EXPENSE"
            and not transaction.anomaly_scenario
            and transaction.merchant not in excluded_partner_merchants
        ):
            key = (transaction.user_id, transaction.timestamp.date())
            expected_spend[key] = expected_spend.get(key, 0.0) + abs(float(transaction.amount))
    assert all(
        point.spend == round(expected_spend.get((point.user_id, point.point_date), 0.0), 2)
        for point in dataset.series
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [("user_count", 50.5), ("months", 6.5)],
)
def test_dataset_rejects_non_integer_sizes(field: str, value: float) -> None:
    with pytest.raises(ValueError):
        generate_dataset(**{field: value})


def test_change_point_truth_matches_first_changed_day() -> None:
    assert _truth_indices("sudden_increase", 365) == (263,)
    assert _truth_indices("temporary_change", 365) == (263, 314)


def test_features_use_only_prior_observations_and_ignore_truth_labels() -> None:
    records = [
        {
            "transaction_id": "first",
            "user_id": "user-a",
            "timestamp": datetime(2025, 1, 1, tzinfo=timezone.utc),
            "amount": -10.0,
            "merchant": "Market",
            "profile": "Construtor",
            "category": "ALIMENTACAO",
            "is_anomaly": False,
            "anomaly_scenario": "",
        },
        {
            "transaction_id": "second",
            "user_id": "user-a",
            "timestamp": datetime(2025, 1, 2, tzinfo=timezone.utc),
            "amount": -1000.0,
            "merchant": "Market",
            "profile": "Construtor",
            "category": "ALIMENTACAO",
            "is_anomaly": True,
            "anomaly_scenario": "extreme_purchase",
        },
    ]
    features = build_transaction_features(records)
    changed_truth = [
        {**record, "is_anomaly": not record["is_anomaly"], "anomaly_scenario": "changed"}
        for record in records
    ]
    features_with_changed_truth = build_transaction_features(changed_truth)

    assert "user_id" not in FEATURE_NAMES
    assert features.values.tolist() == features_with_changed_truth.values.tolist()
    assert features.values[0, FEATURE_NAMES.index("has_directional_history")] == 0
    assert features.values[1, FEATURE_NAMES.index("has_directional_history")] == 1
    assert features.values[1, FEATURE_NAMES.index("historical_robust_z")] > 0


def test_candidate_features_are_causal_and_same_timestamp_rows_do_not_leak() -> None:
    timestamp = datetime(2025, 1, 1, tzinfo=timezone.utc)
    records = [
        {
            "transaction_id": "first",
            "user_id": "user-a",
            "timestamp": timestamp,
            "amount": -100.0,
            "merchant": "Market",
            "profile": "Construtor",
            "category": "ALIMENTACAO",
            "is_anomaly": False,
            "anomaly_scenario": "",
        },
        {
            "transaction_id": "same-time",
            "user_id": "user-a",
            "timestamp": timestamp,
            "amount": -100.0,
            "merchant": "Market",
            "profile": "Construtor",
            "category": "ALIMENTACAO",
            "is_anomaly": True,
            "anomaly_scenario": "same_day_duplicate",
        },
        {
            "transaction_id": "next-day",
            "user_id": "user-a",
            "timestamp": datetime(2025, 1, 2, tzinfo=timezone.utc),
            "amount": -100.0,
            "merchant": "Market",
            "profile": "Construtor",
            "category": "ALIMENTACAO",
            "is_anomaly": False,
            "anomaly_scenario": "",
        },
    ]

    features = build_transaction_features(records, feature_set="candidate")
    rows = {
        record["transaction_id"]: features.values[index]
        for index, record in enumerate(features.records)
    }
    category_frequency = CANDIDATE_FEATURE_NAMES.index("category_transactions_previous_30d")
    duplicate_signal = CANDIDATE_FEATURE_NAMES.index("same_merchant_near_amount_previous_24h")

    assert "user_id" not in CANDIDATE_FEATURE_NAMES
    assert rows["first"][category_frequency] == 0
    assert rows["same-time"][category_frequency] == 0
    assert rows["same-time"][duplicate_signal] == 0
    assert rows["next-day"][category_frequency] == 2
    assert rows["next-day"][duplicate_signal] == 2

    changed_future = records + [
        {
            **records[-1],
            "transaction_id": "future",
            "timestamp": datetime(2025, 1, 3, tzinfo=timezone.utc),
            "amount": -10000.0,
        }
    ]
    changed_features = build_transaction_features(
        changed_future,
        feature_set="candidate",
    )
    changed_rows = {
        record["transaction_id"]: changed_features.values[index]
        for index, record in enumerate(changed_features.records)
    }
    assert rows["next-day"].tolist() == changed_rows["next-day"].tolist()


def test_binary_metrics_calculate_average_precision_with_tied_scores() -> None:
    metrics = binary_metrics(
        [True, False, True],
        [True, False, False],
        [0.8, 0.8, 0.1],
    )

    assert metrics["f1"] == pytest.approx(2 / 3)
    assert metrics["average_precision"] == pytest.approx(7 / 12)


def test_temporal_matching_is_one_to_one_with_tolerance() -> None:
    metrics = temporal_metrics([10], [9, 10], tolerance=1)

    assert metrics["true_positive"] == 1
    assert metrics["false_positive"] == 1
    assert metrics["false_negative"] == 0


def test_temporal_mae_is_undefined_without_matches_and_seed_stats_are_reported() -> None:
    metrics = temporal_metrics([10], [30], tolerance=2)
    aggregate = aggregate_temporal_metrics(
        {"user-a": ([10], [30])},
        tolerance=2,
    )

    assert metrics["mean_absolute_error"] is None
    assert aggregate["mean_absolute_error"] is None
    causal = causal_temporal_metrics([10], [(11, 17)], tolerance=2)
    assert causal["mean_absolute_error"] == 7
    assert causal["mean_boundary_absolute_error"] == 1
    assert causal_temporal_metrics([10], [(30, 40)], tolerance=2)["mean_absolute_error"] is None
    assert summarize_metric_runs([1, 2, 3]) == {
        "count": 3,
        "mean": 2.0,
        "standard_deviation": pytest.approx(0.8164965809),
        "minimum": 1.0,
        "maximum": 3.0,
    }


def test_causal_rolling_uses_prefixes_and_waits_for_confirmation() -> None:
    observed_lengths: list[int] = []

    def fake_detector(signal, *, penalty, min_size):
        observed_lengths.append(len(signal))
        return SimpleNamespace(change_points=(2,))

    with patch(
        "experiments.anomalies.runner.detect_change_points",
        side_effect=fake_detector,
    ):
        alerts = _rolling_causal_predictions(
            [0.0] * 20,
            penalty=10.0,
            min_size=2,
        )

    assert observed_lengths == [4, 11, 18, 20]
    assert max(observed_lengths) == 20
    assert alerts == [(2, 10)]


def test_isolation_forest_grid_compares_requested_tree_counts() -> None:
    parameters = isolation_forest_parameter_grid(n_estimators=(100, 250, 500, 1000))

    assert len(parameters) == 120
    assert {
        tree_count: sum(parameter.n_estimators == tree_count for parameter in parameters)
        for tree_count in (100, 250, 500, 1000)
    } == {100: 30, 250: 30, 500: 30, 1000: 30}


def test_seed_lists_are_explicit_and_reject_empty_or_duplicate_values() -> None:
    assert _parse_seed_list("43, 44,45") == (43, 44, 45)
    with pytest.raises(argparse.ArgumentTypeError):
        _parse_seed_list("43,,45")
    with pytest.raises(argparse.ArgumentTypeError):
        _parse_seed_list("43,43")


def test_v2_runner_logs_runs_and_writes_test_evaluations(monkeypatch, tmp_path) -> None:
    dataset = generate_dataset(seed=43, user_count=50, months=6)
    monkeypatch.setattr(
        anomaly_runner,
        "generate_dataset",
        lambda **kwargs: dataset,
    )
    monkeypatch.setattr(
        anomaly_runner,
        "load_dataset",
        lambda engine, loaded_dataset: {
            "users": len(loaded_dataset.users),
            "transactions": len(loaded_dataset.transactions),
        },
    )

    def fake_load_transactions(engine, seed, truth_by_id):
        return [
            {
                **truth_by_id[transaction.transaction_id],
                "transaction_id": transaction.transaction_id,
                "user_id": transaction.user_id,
                "timestamp": transaction.timestamp,
                "amount": float(transaction.amount),
                "merchant": transaction.merchant,
                "profile": transaction.profile,
            }
            for transaction in dataset.transactions
        ]

    monkeypatch.setattr(
        anomaly_runner,
        "load_lab_transactions",
        fake_load_transactions,
    )
    monkeypatch.setattr(
        anomaly_runner,
        "load_lab_daily_series",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("v2 must use the canonical in-memory series")
        ),
    )
    monkeypatch.setattr(
        anomaly_runner,
        "isolation_forest_parameter_grid",
        lambda *, n_estimators=(1000,): (
            anomaly_runner.IsolationForestParameters(
                n_estimators=n_estimators[0],
                max_samples=0.5,
                max_features=0.75,
                contamination=0.05,
            ),
        ),
    )
    monkeypatch.setattr(
        anomaly_runner,
        "change_point_parameter_grid",
        lambda: (anomaly_runner.ChangePointParameters(1000.0, 7),),
    )
    monkeypatch.setattr(
        anomaly_runner,
        "detect_isolation_forest",
        lambda training, *, prediction_features, **kwargs: SimpleNamespace(
            labels=tuple(1 for _ in prediction_features),
            anomaly_scores=tuple(0.0 for _ in prediction_features),
        ),
    )
    monkeypatch.setattr(
        anomaly_runner,
        "detect_change_points",
        lambda signal, *, penalty, min_size: SimpleNamespace(change_points=()),
    )

    class FakeRun:
        def __init__(self, run_id):
            self.info = SimpleNamespace(run_id=run_id)

        def __enter__(self):
            return self

        def __exit__(self, exception_type, exception, traceback):
            return False

    class FakeMLflow:
        def __init__(self):
            self.experiments = {}
            self.run_count = 0

        def get_experiment_by_name(self, name):
            return self.experiments.get(name)

        def create_experiment(self, name):
            experiment_id = str(len(self.experiments) + 1)
            self.experiments[name] = SimpleNamespace(experiment_id=experiment_id)
            return experiment_id

        def start_run(self, **kwargs):
            self.run_count += 1
            return FakeRun(f"run-{self.run_count}")

        def log_params(self, params):
            pass

        def log_metrics(self, metrics):
            pass

        def log_dict(self, value, artifact_file):
            pass

        def log_artifact(self, path):
            pass

        def log_artifacts(self, local_dir, artifact_path=None):
            pass

    fake_mlflow = FakeMLflow()
    monkeypatch.setattr(
        anomaly_runner,
        "_mlflow_for_tracking",
        lambda tracking_uri: fake_mlflow,
    )

    results = anomaly_runner.run_benchmark_v2(
        None,
        tmp_path,
        data_seeds=(43,),
        model_seeds=(42,),
        search_model_seed=42,
        tracking_uri="http://unused",
        user_count=50,
        months=6,
    )

    assert results["experiment_run_count"] == 8
    assert fake_mlflow.run_count == 8
    assert results["protocol"]["test_used_for_selection"] is False
    assert (tmp_path / "benchmark-report-v2.md").exists()
    report = (tmp_path / "benchmark-report-v2.md").read_text(encoding="utf-8")
    assert "Desvio-padrão" in report
    assert "Métricas de teste causais por perfil e cenário" in report
    assert "indefinido" in report
    saved_results = json.loads((tmp_path / "benchmark-results-v2.json").read_text(encoding="utf-8"))
    assert saved_results["summary_run_id"] == "run-8"
    assert len(list((tmp_path / "evaluations").rglob("*.json"))) == 3


def test_anomaly_type_metrics_treat_other_types_as_negatives() -> None:
    records = [
        {
            "profile": "Construtor",
            "behavior_scenario": "stable",
            "anomaly_scenario": "extreme_purchase",
        },
        {
            "profile": "Construtor",
            "behavior_scenario": "stable",
            "anomaly_scenario": "moderate_purchase",
        },
        {
            "profile": "Construtor",
            "behavior_scenario": "stable",
            "anomaly_scenario": "",
        },
    ]
    metrics = grouped_binary_metrics(
        records,
        [True, True, False],
        [True, False, True],
        [0.9, 0.1, 0.8],
    )

    assert metrics["anomaly_type:extreme_purchase"]["true_positive"] == 1
    assert metrics["anomaly_type:extreme_purchase"]["false_positive"] == 1
    assert metrics["anomaly_type:moderate_purchase"]["false_negative"] == 1
    assert metrics["anomaly_type:moderate_purchase"]["false_positive"] == 2
