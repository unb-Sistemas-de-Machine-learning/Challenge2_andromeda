"""Reproducible, MLflow-tracked financial anomaly benchmark."""

from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal

from finapp_common.anomalies import detect_change_points, detect_isolation_forest
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL

from .database import load_dataset, load_lab_daily_series, load_lab_transactions
from .dataset import SyntheticDataset, generate_dataset, write_dataset
from .features import (
    CANDIDATE_FEATURE_NAMES,
    FEATURE_NAMES,
    FeatureMatrix,
    build_transaction_features,
)
from .metrics import (
    aggregate_temporal_metrics,
    binary_metrics,
    causal_temporal_metrics,
    grouped_binary_metrics,
    match_change_points,
    summarize_metric_runs,
    temporal_metrics,
)


@dataclass(frozen=True)
class IsolationForestParameters:
    n_estimators: int
    max_samples: int | float | Literal["auto"]
    max_features: int | float
    contamination: float | Literal["auto"]


@dataclass(frozen=True)
class ChangePointParameters:
    penalty: float
    min_size: int


def isolation_forest_parameter_grid(
    *,
    n_estimators: tuple[int, ...] = (1000,),
) -> tuple[IsolationForestParameters, ...]:
    """Return the deterministic search grid, defaulting to the v1 1000-tree sweep."""
    if not n_estimators or any(
        isinstance(value, bool) or not isinstance(value, int) or value <= 0
        for value in n_estimators
    ):
        raise ValueError("n_estimators must contain positive integers.")
    return tuple(
        IsolationForestParameters(
            n_estimators=tree_count,
            max_samples=max_samples,
            max_features=max_features,
            contamination=contamination,
        )
        for tree_count, max_samples, max_features, contamination in itertools.product(
            n_estimators,
            (0.5, 0.75, "auto"),
            (0.75, 1.0),
            (0.01, 0.03, 0.05, 0.1, "auto"),
        )
    )


def change_point_parameter_grid() -> tuple[ChangePointParameters, ...]:
    """Return PELT-L2 penalties and minimum segment sizes for calibration."""
    return tuple(
        ChangePointParameters(penalty=penalty, min_size=min_size)
        for penalty, min_size in itertools.product(
            (1_000.0, 10_000.0, 100_000.0, 1_000_000.0, 5_000_000.0),
            (7, 14, 30),
        )
    )


def _mlflow_for_tracking(tracking_uri: str) -> Any:
    try:
        import mlflow
    except ImportError as error:
        raise RuntimeError(
            "MLflow client is required to run the benchmark; use the anomaly-lab image."
        ) from error
    mlflow.set_tracking_uri(tracking_uri)
    return mlflow


def _split_transaction_indices(
    records: tuple[dict[str, Any], ...],
    calibration_start: date,
    test_start: date,
) -> tuple[list[int], list[int], list[int]]:
    train: list[int] = []
    validation: list[int] = []
    test: list[int] = []
    for index, record in enumerate(records):
        timestamp = record["timestamp"]
        record_date = timestamp.date() if isinstance(timestamp, datetime) else timestamp
        if record_date < calibration_start:
            train.append(index)
        elif record_date < test_start:
            validation.append(index)
        else:
            test.append(index)
    if len(train) < 2 or not validation or not test:
        raise ValueError("Temporal split must have train, validation, and test transactions.")
    if not any(records[index]["is_anomaly"] for index in validation):
        raise ValueError("Validation period contains no labeled anomalies.")
    if not any(records[index]["is_anomaly"] for index in test):
        raise ValueError("Test period contains no labeled anomalies.")
    return train, validation, test


def _flatten_metrics(
    grouped: Mapping[str, Mapping[str, float | int | None]],
    prefix: str,
) -> dict[str, float]:
    flattened: dict[str, float] = {}
    for group_name, metrics in grouped.items():
        if group_name.startswith("user:"):
            continue
        safe_group = re.sub(r"[^A-Za-z0-9._-]+", "_", group_name)
        for metric_name, value in metrics.items():
            if isinstance(value, (int, float)) and math.isfinite(float(value)):
                flattened[f"{prefix}_{safe_group}_{metric_name}"] = float(value)
    return flattened


def _safe_log_metrics(mlflow: Any, metrics: dict[str, float]) -> None:
    if metrics:
        mlflow.log_metrics(metrics)


def _render_report(results: dict[str, Any]) -> str:
    isolation = results["isolation_forest"]
    change_point = results["change_point"]
    lines = [
        "# Relatório do laboratório de anomalias",
        "",
        f"- Seed: `{results['seed']}`",
        f"- Usuários: {results['manifest']['user_count']}",
        f"- Transações: {results['manifest']['transaction_count']}",
        f"- SHA-256 do conjunto: `{results['manifest']['dataset_sha256']}`",
        f"- Início da validação: `{results['splits']['calibration_start']}`",
        f"- Início do teste: `{results['splits']['test_start']}`",
        "",
        "Os parâmetros foram selecionados pelas métricas de validação. "
        "O conjunto de teste é apresentado somente como avaliação final.",
        "",
        "## Isolation Forest",
        "",
        f"- Configuração selecionada: `{json.dumps(isolation['parameters'], sort_keys=True)}`",
        f"- F1 de validação: {isolation['validation']['overall']['f1']:.4f}",
        f"- F1 de teste: {isolation['test']['overall']['f1']:.4f}",
        f"- Precisão de teste: {isolation['test']['overall']['precision']:.4f}",
        f"- Recall de teste: {isolation['test']['overall']['recall']:.4f}",
        f"- Average precision de teste: {isolation['test']['overall']['average_precision']:.4f}",
        f"- Run de validação MLflow: `{isolation['run_id']}`",
        f"- Run de teste MLflow: `{isolation['test_run_id']}`",
        "",
        "## Change Point Detection (PELT-L2)",
        "",
        f"- Configuração selecionada: `{json.dumps(change_point['parameters'], sort_keys=True)}`",
        f"- Tolerância de pareamento: {change_point['tolerance_days']} dias",
        f"- F1 de validação: {change_point['validation']['overall']['f1']:.4f}",
        f"- F1 de teste: {change_point['test']['overall']['f1']:.4f}",
        f"- Precisão de teste: {change_point['test']['overall']['precision']:.4f}",
        f"- Recall de teste: {change_point['test']['overall']['recall']:.4f}",
        f"- Erro absoluto médio no teste: "
        f"{_format_optional_metric(change_point['test']['overall']['mean_absolute_error'], '.2f')} dias",
        f"- Run de validação MLflow: `{change_point['run_id']}`",
        f"- Run de teste MLflow: `{change_point['test_run_id']}`",
        "",
        "## Métricas de teste por perfil e cenário",
        "",
        "### Isolation Forest",
        "",
        "| Grupo | F1 | Precisão | Recall |",
        "|---|---:|---:|---:|",
    ]
    for group_name, metrics in sorted(isolation["test"].items()):
        if group_name.startswith(("profile:", "behavior:")):
            lines.append(
                f"| {group_name} | {metrics['f1']:.4f} | "
                f"{metrics['precision']:.4f} | {metrics['recall']:.4f} |"
            )
    lines.extend(
        [
            "",
            "#### Tipos de anomalia",
            "",
            "| Tipo | F1 | Precisão | Recall |",
            "|---|---:|---:|---:|",
        ]
    )
    for group_name, metrics in sorted(isolation["test"].items()):
        if group_name.startswith("anomaly_type:"):
            lines.append(
                f"| {group_name.removeprefix('anomaly_type:')} | {metrics['f1']:.4f} | "
                f"{metrics['precision']:.4f} | {metrics['recall']:.4f} |"
            )
    lines.extend(
        [
            "",
            "### Change Point Detection",
            "",
            "| Grupo | F1 | Precisão | Recall | Erro médio (dias) |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for group_name, metrics in sorted(change_point["test"].items()):
        if group_name.startswith(("profile:", "behavior:")):
            lines.append(
                f"| {group_name} | {metrics['f1']:.4f} | "
                f"{metrics['precision']:.4f} | {metrics['recall']:.4f} | "
                f"{_format_optional_metric(metrics['mean_absolute_error'], '.2f')} |"
            )
    lines.extend(
        [
            "",
            "## Limitações",
            "",
            "- Os resultados são de dados sintéticos e não demonstram desempenho em dados reais.",
            "- A segmentação temporal usa PELT com custo L2 e detecta mudanças de média.",
            "- A configuração reportada foi escolhida na validação; não é uma recomendação "
            "automática para produção.",
            "",
        ]
    )
    return "\n".join(lines)


def _experiment_id(mlflow: Any, name: str) -> str:
    experiment = mlflow.get_experiment_by_name(name)
    if experiment is None:
        return mlflow.create_experiment(name)
    return experiment.experiment_id


def _format_optional_metric(value: float | int | None, format_spec: str) -> str:
    return "indefinido" if value is None else format(value, format_spec)


def _run_isolation_forest_sweep(
    mlflow: Any,
    records: tuple[dict[str, Any], ...],
    features: Any,
    train_indices: list[int],
    validation_indices: list[int],
    test_indices: list[int],
    *,
    seed: int,
    manifest: dict[str, object],
) -> dict[str, Any]:
    experiment_id = _experiment_id(mlflow, "isolation-forest-experiments")
    training = features.values[train_indices]
    validation = features.values[validation_indices]
    test = features.values[test_indices]
    validation_records = [records[index] for index in validation_indices]
    test_records = [records[index] for index in test_indices]
    validation_truth = [record["is_anomaly"] for record in validation_records]
    test_truth = [record["is_anomaly"] for record in test_records]

    best: dict[str, Any] | None = None
    best_model: Any = None
    best_rank: tuple[float, float, float, float] | None = None
    for parameters in isolation_forest_parameter_grid():
        result = detect_isolation_forest(
            training,
            n_estimators=parameters.n_estimators,
            max_samples=parameters.max_samples,
            max_features=parameters.max_features,
            contamination=parameters.contamination,
            random_state=seed,
            prediction_features=validation,
        )
        validation_predictions = [label == -1 for label in result.labels]
        validation_scores = list(result.anomaly_scores)

        validation_metrics = grouped_binary_metrics(
            validation_records,
            validation_truth,
            validation_predictions,
            validation_scores,
        )
        validation_overall = validation_metrics["overall"]
        ranking = (
            float(validation_overall["f1"]),
            float(validation_overall["average_precision"]),
            float(validation_overall["precision"]),
            -float(validation_overall["false_positive_rate"]),
        )
        parameter_values = asdict(parameters)
        run_name = (
            f"isolation-forest-{parameters.n_estimators}-"
            f"{parameters.max_samples}-{parameters.max_features}-"
            f"{parameters.contamination}"
        )
        with mlflow.start_run(experiment_id=experiment_id, run_name=run_name) as active_run:
            mlflow.log_params(
                {
                    **parameter_values,
                    "random_state": seed,
                    "feature_count": len(features.feature_names),
                    "training_rows": len(train_indices),
                    "validation_rows": len(validation_indices),
                    "test_rows": len(test_indices),
                    "calibration_start": manifest["calibration_start"],
                    "test_start": manifest["test_start"],
                    "dataset_sha256": manifest["dataset_sha256"],
                }
            )
            _safe_log_metrics(
                mlflow,
                _flatten_metrics(validation_metrics, "validation"),
            )
            mlflow.log_dict(
                {
                    "parameters": parameter_values,
                    "validation": validation_metrics,
                    "features": features.feature_names,
                    "selected_using": "validation_f1_then_average_precision_then_precision",
                },
                "validation-evaluation.json",
            )
            run_id = active_run.info.run_id

        if best_rank is None or ranking > best_rank:
            best_rank = ranking
            best_model = result.model
            best = {
                "parameters": parameter_values,
                "validation": validation_metrics,
                "validation_rank": list(ranking),
                "run_id": run_id,
            }

    if best is None or best_model is None:
        raise RuntimeError("Isolation Forest parameter grid produced no runs.")
    test_labels = best_model.predict(test)
    test_scores = -best_model.decision_function(test)
    test_metrics = grouped_binary_metrics(
        test_records,
        test_truth,
        [int(label) == -1 for label in test_labels],
        [float(score) for score in test_scores],
    )
    with mlflow.start_run(
        experiment_id=experiment_id,
        run_name=f"holdout-test-seed-{seed}",
    ) as test_run:
        mlflow.log_params(
            {
                **best["parameters"],
                "dataset_seed": seed,
                "evaluation_split": "test",
                "selected_validation_run_id": best["run_id"],
                "dataset_sha256": manifest["dataset_sha256"],
            }
        )
        _safe_log_metrics(mlflow, _flatten_metrics(test_metrics, "test"))
        mlflow.log_dict(test_metrics, "test-evaluation.json")
        best["test_run_id"] = test_run.info.run_id
    best["test"] = test_metrics
    return best


def _temporal_group_metrics(
    user_ids: list[str],
    profile_by_user: dict[str, str],
    scenario_by_user: dict[str, str],
    truth_by_user: dict[str, list[int]],
    predictions_by_user: dict[str, list[int]],
    *,
    start_index: int,
    end_index: int,
    tolerance_days: int,
) -> dict[str, dict[str, float | int | None]]:
    grouped_users: dict[str, list[str]] = {"overall": list(user_ids)}
    for user_id in user_ids:
        grouped_users.setdefault(f"profile:{profile_by_user[user_id]}", []).append(user_id)
        grouped_users.setdefault(f"behavior:{scenario_by_user[user_id]}", []).append(user_id)

    results: dict[str, dict[str, float | int | None]] = {}
    for group_name, selected_users in grouped_users.items():
        points = {
            user_id: (
                [index for index in truth_by_user[user_id] if start_index <= index < end_index],
                [
                    index
                    for index in predictions_by_user[user_id]
                    if start_index <= index < end_index
                ],
            )
            for user_id in selected_users
        }
        results[group_name] = aggregate_temporal_metrics(
            points,
            tolerance=tolerance_days,
        )
    return results


def _run_change_point_sweep(
    mlflow: Any,
    daily_series: list[dict[str, Any]],
    change_points: tuple[Any, ...],
    *,
    seed: int,
    manifest: dict[str, object],
    tolerance_days: int,
) -> dict[str, Any]:
    experiment_id = _experiment_id(mlflow, "change-point-experiments")
    series_by_user: dict[str, list[dict[str, Any]]] = {}
    profile_by_user: dict[str, str] = {}
    scenario_by_user: dict[str, str] = {}
    for point in daily_series:
        user_id = str(point["user_id"])
        series_by_user.setdefault(user_id, []).append(point)
        profile_by_user[user_id] = str(point["profile"])
        scenario_by_user[user_id] = str(point["scenario"])
    for points in series_by_user.values():
        points.sort(key=lambda point: point["point_date"])

    ordered_users = sorted(series_by_user)
    dates = sorted({point["point_date"] for point in daily_series})
    date_to_index = {point_date: index for index, point_date in enumerate(dates)}
    calibration_index = date_to_index[date.fromisoformat(str(manifest["calibration_start"]))]
    test_index = date_to_index[date.fromisoformat(str(manifest["test_start"]))]
    truth_by_user: dict[str, list[int]] = {user_id: [] for user_id in ordered_users}
    for point in change_points:
        truth_by_user[point.user_id].append(point.point_index)
    for points in truth_by_user.values():
        points.sort()

    validation_end = test_index
    best: dict[str, Any] | None = None
    best_rank: tuple[float, float, float] | None = None
    for parameters in change_point_parameter_grid():
        validation_predictions: dict[str, list[int]] = {}
        for user_id in ordered_users:
            user_points = series_by_user[user_id]
            signal = [float(point["spend"]) for point in user_points]
            if len(signal) != len(dates):
                raise ValueError(f"Daily series length mismatch for user {user_id}.")
            validation_result = detect_change_points(
                signal[:validation_end],
                penalty=parameters.penalty,
                min_size=parameters.min_size,
            )
            validation_predictions[user_id] = list(validation_result.change_points)

        validation_metrics = _temporal_group_metrics(
            ordered_users,
            profile_by_user,
            scenario_by_user,
            truth_by_user,
            validation_predictions,
            start_index=calibration_index,
            end_index=test_index,
            tolerance_days=tolerance_days,
        )
        validation_overall = validation_metrics["overall"]
        validation_mae = validation_overall["mean_absolute_error"]
        ranking = (
            float(validation_overall["f1"]),
            float(validation_overall["precision"]),
            -float(validation_mae) if validation_mae is not None else -1e308,
        )
        parameter_values = asdict(parameters)
        run_name = f"pelt-l2-{parameters.penalty:g}-{parameters.min_size}"
        with mlflow.start_run(experiment_id=experiment_id, run_name=run_name) as active_run:
            mlflow.log_params(
                {
                    **parameter_values,
                    "cost_model": "L2",
                    "algorithm": "PELT",
                    "dataset_seed": seed,
                    "tolerance_days": tolerance_days,
                    "users": len(ordered_users),
                    "daily_points_per_user": len(dates),
                    "calibration_start": manifest["calibration_start"],
                    "test_start": manifest["test_start"],
                    "dataset_sha256": manifest["dataset_sha256"],
                }
            )
            _safe_log_metrics(
                mlflow,
                _flatten_metrics(validation_metrics, "validation"),
            )
            mlflow.log_dict(
                {
                    "parameters": parameter_values,
                    "validation": validation_metrics,
                    "change_points": "offline PELT-L2; boundaries are zero-based indices",
                },
                "validation-evaluation.json",
            )
            run_id = active_run.info.run_id

        if best_rank is None or ranking > best_rank:
            best_rank = ranking
            best = {
                "parameters": parameter_values,
                "validation": validation_metrics,
                "validation_rank": list(ranking),
                "run_id": run_id,
            }

    if best is None:
        raise RuntimeError("PELT parameter grid produced no runs.")
    selected_parameters = ChangePointParameters(**best["parameters"])
    test_predictions: dict[str, list[int]] = {}
    for user_id in ordered_users:
        signal = [float(point["spend"]) for point in series_by_user[user_id]]
        test_result = detect_change_points(
            signal,
            penalty=selected_parameters.penalty,
            min_size=selected_parameters.min_size,
        )
        test_predictions[user_id] = list(test_result.change_points)
    test_metrics = _temporal_group_metrics(
        ordered_users,
        profile_by_user,
        scenario_by_user,
        truth_by_user,
        test_predictions,
        start_index=test_index,
        end_index=len(dates),
        tolerance_days=tolerance_days,
    )
    with mlflow.start_run(
        experiment_id=experiment_id,
        run_name=f"holdout-test-seed-{seed}",
    ) as test_run:
        mlflow.log_params(
            {
                **best["parameters"],
                "dataset_seed": seed,
                "evaluation_split": "test",
                "cost_model": "L2",
                "algorithm": "PELT",
                "selected_validation_run_id": best["run_id"],
                "dataset_sha256": manifest["dataset_sha256"],
            }
        )
        _safe_log_metrics(mlflow, _flatten_metrics(test_metrics, "test"))
        mlflow.log_dict(test_metrics, "test-evaluation.json")
        best["test_run_id"] = test_run.info.run_id
    best["test"] = test_metrics
    return best


def _per_user_binary_details(
    records: tuple[dict[str, Any], ...],
    truth: list[bool],
    predictions: list[bool],
    scores: list[float],
) -> dict[str, dict[str, Any]]:
    users: dict[str, list[int]] = {}
    for index, record in enumerate(records):
        users.setdefault(str(record["user_id"]), []).append(index)
    details: dict[str, dict[str, Any]] = {}
    for user_id, indices in sorted(users.items()):

        def anomaly_record(index: int) -> dict[str, Any]:
            return {
                "transaction_id": str(records[index]["transaction_id"]),
                "timestamp": _record_timestamp(records[index]).isoformat(),
                "score": scores[index],
                "is_anomaly": truth[index],
                "anomaly_scenario": str(records[index]["anomaly_scenario"]),
            }

        details[user_id] = {
            "metrics": binary_metrics(
                [truth[index] for index in indices],
                [predictions[index] for index in indices],
                [scores[index] for index in indices],
            ),
            "predicted_anomalies": [
                {**anomaly_record(index), "predicted_anomaly": True}
                for index in indices
                if predictions[index]
            ],
            "missed_anomalies": [
                {**anomaly_record(index), "predicted_anomaly": False}
                for index in indices
                if truth[index] and not predictions[index]
            ],
        }
    return details


def _record_timestamp(record: dict[str, Any]) -> datetime:
    value = record["timestamp"]
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    return datetime.fromisoformat(str(value))


def _rolling_causal_predictions(
    signal: list[float],
    *,
    penalty: float,
    min_size: int,
    step_days: int = 7,
) -> list[tuple[int, int]]:
    """Return (estimated boundary, first confirmed alert) using past-only prefixes."""
    if step_days <= 0:
        raise ValueError("step_days must be positive.")
    tracks: list[dict[str, int | bool]] = []
    alerts: list[tuple[int, int]] = []
    previous_prefix_end = 0
    confirmation_periods = 2
    prefix_ends = list(range(min_size * 2, len(signal) + 1, step_days))
    if len(signal) >= min_size * 2 and (not prefix_ends or prefix_ends[-1] != len(signal)):
        prefix_ends.append(len(signal))
    for prefix_end in prefix_ends:
        current_points = [
            int(point)
            for point in detect_change_points(
                signal[:prefix_end],
                penalty=penalty,
                min_size=min_size,
            ).change_points
            if int(point) < prefix_end and prefix_end - int(point) >= min_size
        ]
        active_tracks = [
            track for track in tracks if int(track["last_seen"]) == previous_prefix_end
        ]
        matched_tracks: set[int] = set()
        for point in current_points:
            candidates = [
                (abs(point - int(track["estimate"])), index, track)
                for index, track in enumerate(active_tracks)
                if index not in matched_tracks and abs(point - int(track["estimate"])) <= min_size
            ]
            if candidates:
                _, track_index, track = min(candidates, key=lambda item: item[0])
                matched_tracks.add(track_index)
                track["estimate"] = point
                track["last_seen"] = prefix_end
                track["streak"] = int(track["streak"]) + 1
                if int(track["streak"]) >= confirmation_periods and not bool(track["emitted"]):
                    alerts.append((point, prefix_end - 1))
                    track["emitted"] = True
            else:
                tracks.append(
                    {
                        "estimate": point,
                        "last_seen": prefix_end,
                        "streak": 1,
                        "emitted": False,
                    }
                )
        previous_prefix_end = prefix_end
    return sorted(alerts, key=lambda item: (item[1], item[0]))


def _temporal_causal_group_metrics(
    user_ids: list[str],
    profile_by_user: dict[str, str],
    scenario_by_user: dict[str, str],
    truth_by_user: dict[str, list[int]],
    alerts_by_user: dict[str, list[tuple[int, int]]],
    *,
    start_index: int,
    end_index: int,
    tolerance_days: int,
) -> dict[str, dict[str, float | int | None]]:
    grouped_users: dict[str, list[str]] = {"overall": list(user_ids)}
    for user_id in user_ids:
        grouped_users.setdefault(f"profile:{profile_by_user[user_id]}", []).append(user_id)
        grouped_users.setdefault(f"behavior:{scenario_by_user[user_id]}", []).append(user_id)

    results: dict[str, dict[str, float | int | None]] = {}
    for group_name, selected_users in grouped_users.items():
        points = {
            user_id: (
                [index for index in truth_by_user[user_id] if start_index <= index < end_index],
                [
                    (boundary_index, alert_index)
                    for boundary_index, alert_index in alerts_by_user[user_id]
                    if start_index <= boundary_index < end_index
                ],
            )
            for user_id in selected_users
        }
        total_truth = 0
        total_predictions = 0
        total_true_positive = 0
        absolute_alert_error = 0
        absolute_boundary_error = 0
        for truth, alerts in points.values():
            metrics = causal_temporal_metrics(
                truth,
                alerts,
                tolerance=tolerance_days,
            )
            total_truth += len(set(truth))
            total_predictions += len({boundary for boundary, _ in alerts})
            total_true_positive += int(metrics["true_positive"])
            if metrics["mean_absolute_error"] is not None:
                absolute_alert_error += float(metrics["mean_absolute_error"]) * int(
                    metrics["true_positive"]
                )
            if metrics["mean_boundary_absolute_error"] is not None:
                absolute_boundary_error += float(metrics["mean_boundary_absolute_error"]) * int(
                    metrics["true_positive"]
                )
        false_positive = total_predictions - total_true_positive
        false_negative = total_truth - total_true_positive
        precision = total_true_positive / total_predictions if total_predictions else 0.0
        recall = total_true_positive / total_truth if total_truth else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        results[group_name] = {
            "users": len(selected_users),
            "true_positive": total_true_positive,
            "false_positive": false_positive,
            "false_negative": false_negative,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "mean_absolute_error": (
                absolute_alert_error / total_true_positive if total_true_positive else None
            ),
            "mean_boundary_absolute_error": (
                absolute_boundary_error / total_true_positive if total_true_positive else None
            ),
        }
    return results


def _per_user_temporal_details(
    truth_by_user: dict[str, list[int]],
    predictions_by_user: dict[str, list[int]],
    *,
    start_index: int,
    end_index: int,
    tolerance_days: int,
) -> dict[str, dict[str, Any]]:
    details: dict[str, dict[str, Any]] = {}
    for user_id, truth in sorted(truth_by_user.items()):
        expected = [index for index in truth if start_index <= index < end_index]
        predicted = [
            index for index in predictions_by_user[user_id] if start_index <= index < end_index
        ]
        details[user_id] = {
            "metrics": temporal_metrics(expected, predicted, tolerance=tolerance_days),
            "true_points": expected,
            "predicted_points": predicted,
            "matches": match_change_points(
                expected,
                predicted,
                tolerance=tolerance_days,
            ),
        }
    return details


def _per_user_causal_details(
    truth_by_user: dict[str, list[int]],
    alerts_by_user: dict[str, list[tuple[int, int]]],
    *,
    start_index: int,
    end_index: int,
    tolerance_days: int,
) -> dict[str, dict[str, Any]]:
    details: dict[str, dict[str, Any]] = {}
    for user_id, truth in sorted(truth_by_user.items()):
        expected = [index for index in truth if start_index <= index < end_index]
        selected_alerts = [
            (boundary, alert)
            for boundary, alert in alerts_by_user[user_id]
            if start_index <= boundary < end_index
        ]
        alert_by_boundary: dict[int, int] = {}
        for boundary, alert in selected_alerts:
            alert_by_boundary.setdefault(boundary, alert)
        selected_alerts = list(alert_by_boundary.items())
        matched_points = match_change_points(
            expected,
            [boundary for boundary, _ in selected_alerts],
            tolerance=tolerance_days,
        )
        details[user_id] = {
            "metrics": causal_temporal_metrics(
                expected,
                selected_alerts,
                tolerance=tolerance_days,
            ),
            "true_points": expected,
            "alerts": [
                {"estimated_boundary": boundary, "detected_at": alert}
                for boundary, alert in selected_alerts
            ],
            "matches": [
                {
                    "true_point": truth,
                    "estimated_boundary": boundary,
                    "detected_at": alert_by_boundary[boundary],
                }
                for truth, boundary in matched_points
            ],
        }
    return details


def _summarize_grouped_runs(
    runs: list[dict[str, dict[str, float | int | None]]],
) -> dict[str, dict[str, dict[str, float | int | None]]]:
    groups = sorted({group for run in runs for group in run})
    metric_names = sorted({metric for run in runs for values in run.values() for metric in values})
    summary: dict[str, dict[str, dict[str, float | int | None]]] = {}
    for group in groups:
        summary[group] = {}
        for metric in metric_names:
            summary[group][metric] = summarize_metric_runs(
                run[group][metric] for run in runs if group in run and metric in run[group]
            )
    return summary


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _validate_seed_list(name: str, values: tuple[int, ...]) -> None:
    if not values or any(
        isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in values
    ):
        raise ValueError(f"{name} must contain non-negative integers.")
    if len(set(values)) != len(values):
        raise ValueError(f"{name} must not contain duplicate values.")


def run_benchmark_v2(
    engine: Engine,
    output_dir: Path,
    *,
    data_seeds: tuple[int, ...],
    model_seeds: tuple[int, ...],
    search_model_seed: int,
    tracking_uri: str,
    user_count: int = 100,
    months: int = 12,
    start_date: date = date(2025, 1, 1),
    change_point_tolerance_days: int = 14,
) -> dict[str, Any]:
    """Run the v2 multi-seed protocol without replacing v1 artifacts or runs."""
    _validate_seed_list("data_seeds", data_seeds)
    _validate_seed_list("model_seeds", model_seeds)
    if isinstance(search_model_seed, bool) or not isinstance(search_model_seed, int):
        raise ValueError("search_model_seed must be an integer.")
    if search_model_seed < 0:
        raise ValueError("search_model_seed must be non-negative.")
    if (
        isinstance(change_point_tolerance_days, bool)
        or not isinstance(change_point_tolerance_days, int)
        or change_point_tolerance_days < 0
    ):
        raise ValueError("change_point_tolerance_days must be a non-negative integer.")

    output_dir.mkdir(parents=True, exist_ok=True)
    mlflow = _mlflow_for_tracking(tracking_uri)
    isolation_experiment_id = _experiment_id(
        mlflow,
        "isolation-forest-experiments-v2",
    )
    change_point_experiment_id = _experiment_id(
        mlflow,
        "change-point-experiments-v2",
    )
    contexts: dict[int, dict[str, Any]] = {}
    for data_seed in data_seeds:
        dataset = generate_dataset(
            seed=data_seed,
            user_count=user_count,
            months=months,
            start_date=start_date,
        )
        dataset_dir = output_dir / "datasets" / f"data-seed-{data_seed}"
        manifest = write_dataset(
            dataset,
            dataset_dir,
            dataset_version="v2",
        )
        load_summary = load_dataset(engine, dataset)
        ground_truth_by_id = {
            transaction.transaction_id: {
                "timestamp": transaction.timestamp.isoformat(),
                "profile": transaction.profile,
                "behavior_scenario": transaction.behavior_scenario,
                "is_anomaly": str(int(transaction.is_anomaly)),
                "anomaly_scenario": transaction.anomaly_scenario,
                "duplicate_of": transaction.duplicate_of,
                "category": transaction.category,
                "movement_type": transaction.movement_type,
            }
            for transaction in dataset.transactions
        }
        records = tuple(load_lab_transactions(engine, data_seed, ground_truth_by_id))
        feature_matrices = {
            feature_set: build_transaction_features(
                list(records),
                feature_set=feature_set,
            )
            for feature_set in ("baseline", "candidate")
        }
        splits = {
            feature_set: _split_transaction_indices(
                matrix.records,
                dataset.calibration_start,
                dataset.test_start,
            )
            for feature_set, matrix in feature_matrices.items()
        }
        contexts[data_seed] = {
            "dataset": dataset,
            "manifest": manifest,
            "loaded": load_summary,
            "records": records,
            "feature_matrices": feature_matrices,
            "splits": splits,
            "daily_series": [
                {
                    "user_id": point.user_id,
                    "profile": point.profile,
                    "scenario": point.scenario,
                    "point_index": point.point_index,
                    "point_date": point.point_date,
                    "spend": point.spend,
                }
                for point in dataset.series
            ],
        }

    isolation_grid = isolation_forest_parameter_grid(n_estimators=(100, 250, 500, 1000))
    isolation_validation: dict[str, list[dict[str, Any]]] = {}
    isolation_configurations: dict[str, dict[str, Any]] = {}
    for feature_set in ("baseline", "candidate"):
        for parameters in isolation_grid:
            config_key = json.dumps(
                {"feature_set": feature_set, **asdict(parameters)},
                sort_keys=True,
            )
            isolation_configurations[config_key] = {
                "feature_set": feature_set,
                "parameters": asdict(parameters),
            }
            isolation_validation[config_key] = []
            for data_seed in data_seeds:
                context = contexts[data_seed]
                matrix: FeatureMatrix = context["feature_matrices"][feature_set]
                train_indices, validation_indices, test_indices = context["splits"][feature_set]
                training = matrix.values[train_indices]
                validation = matrix.values[validation_indices]
                validation_records = tuple(matrix.records[index] for index in validation_indices)
                validation_truth = [bool(record["is_anomaly"]) for record in validation_records]
                result = detect_isolation_forest(
                    training,
                    n_estimators=parameters.n_estimators,
                    max_samples=parameters.max_samples,
                    max_features=parameters.max_features,
                    contamination=parameters.contamination,
                    random_state=search_model_seed,
                    prediction_features=validation,
                )
                predictions = [label == -1 for label in result.labels]
                scores = [float(score) for score in result.anomaly_scores]
                validation_metrics = grouped_binary_metrics(
                    list(validation_records),
                    validation_truth,
                    predictions,
                    scores,
                    include_users=True,
                )
                details = {
                    "parameters": asdict(parameters),
                    "feature_set": feature_set,
                    "data_seed": data_seed,
                    "model_seed": search_model_seed,
                    "metrics": validation_metrics,
                    "predictions_by_user": _per_user_binary_details(
                        validation_records,
                        validation_truth,
                        predictions,
                        scores,
                    ),
                    "feature_names": matrix.feature_names,
                    "evaluation": "validation",
                    "selection_uses_test": False,
                }
                run_name = (
                    f"v2-validation-{feature_set}-data-{data_seed}-"
                    f"trees-{parameters.n_estimators}-"
                    f"samples-{parameters.max_samples}-"
                    f"features-{parameters.max_features}-"
                    f"contamination-{parameters.contamination}"
                )
                with mlflow.start_run(
                    experiment_id=isolation_experiment_id,
                    run_name=run_name,
                ) as active_run:
                    mlflow.log_params(
                        {
                            **asdict(parameters),
                            "feature_set": feature_set,
                            "dataset_seed": data_seed,
                            "model_seed": search_model_seed,
                            "feature_count": len(matrix.feature_names),
                            "training_rows": len(train_indices),
                            "validation_rows": len(validation_indices),
                            "test_rows": len(test_indices),
                            "dataset_sha256": context["manifest"]["dataset_sha256"],
                            "benchmark_version": 2,
                        }
                    )
                    _safe_log_metrics(
                        mlflow,
                        _flatten_metrics(validation_metrics, "validation"),
                    )
                    mlflow.log_dict(details, "validation-details.json")
                    run_id = active_run.info.run_id
                isolation_validation[config_key].append(
                    {
                        "data_seed": data_seed,
                        "run_id": run_id,
                        "metrics": validation_metrics,
                    }
                )

    best_isolation_key: str | None = None
    best_isolation_rank: tuple[float, float, float, float] | None = None
    for config_key, entries in isolation_validation.items():
        overall_runs = [entry["metrics"]["overall"] for entry in entries]
        f1_mean = summarize_metric_runs(metric["f1"] for metric in overall_runs)["mean"]
        ap_mean = summarize_metric_runs(metric["average_precision"] for metric in overall_runs)[
            "mean"
        ]
        precision_mean = summarize_metric_runs(metric["precision"] for metric in overall_runs)[
            "mean"
        ]
        fpr_mean = summarize_metric_runs(metric["false_positive_rate"] for metric in overall_runs)[
            "mean"
        ]
        ranking = (
            float(f1_mean or 0.0),
            float(ap_mean or 0.0),
            float(precision_mean or 0.0),
            -float(fpr_mean or 0.0),
        )
        if best_isolation_rank is None or ranking > best_isolation_rank:
            best_isolation_key = config_key
            best_isolation_rank = ranking
    if best_isolation_key is None:
        raise RuntimeError("Isolation Forest v2 validation grid produced no runs.")
    best_isolation = isolation_configurations[best_isolation_key]
    best_isolation["validation_summary"] = _summarize_grouped_runs(
        [entry["metrics"] for entry in isolation_validation[best_isolation_key]]
    )
    best_isolation["validation_run_ids"] = [
        entry["run_id"] for entry in isolation_validation[best_isolation_key]
    ]

    selected_parameters = IsolationForestParameters(**best_isolation["parameters"])
    isolation_stability_validation: list[dict[str, Any]] = []
    for data_seed in data_seeds:
        context = contexts[data_seed]
        feature_set = str(best_isolation["feature_set"])
        matrix = context["feature_matrices"][feature_set]
        train_indices, validation_indices, _ = context["splits"][feature_set]
        validation_records = tuple(matrix.records[index] for index in validation_indices)
        truth = [bool(record["is_anomaly"]) for record in validation_records]
        for model_seed in model_seeds:
            if model_seed == search_model_seed:
                continue
            validation_result = detect_isolation_forest(
                matrix.values[train_indices],
                n_estimators=selected_parameters.n_estimators,
                max_samples=selected_parameters.max_samples,
                max_features=selected_parameters.max_features,
                contamination=selected_parameters.contamination,
                random_state=model_seed,
                prediction_features=matrix.values[validation_indices],
            )
            predictions = [label == -1 for label in validation_result.labels]
            scores = [float(score) for score in validation_result.anomaly_scores]
            metrics = grouped_binary_metrics(
                list(validation_records),
                truth,
                predictions,
                scores,
                include_users=True,
            )
            details = {
                "feature_set": feature_set,
                "parameters": asdict(selected_parameters),
                "data_seed": data_seed,
                "model_seed": model_seed,
                "metrics": metrics,
                "predictions_by_user": _per_user_binary_details(
                    validation_records,
                    truth,
                    predictions,
                    scores,
                ),
                "evaluation": "validation_model_seed_stability",
            }
            with mlflow.start_run(
                experiment_id=isolation_experiment_id,
                run_name=(
                    f"v2-validation-stability-{feature_set}-data-{data_seed}-model-{model_seed}"
                ),
            ) as active_run:
                mlflow.log_params(
                    {
                        **asdict(selected_parameters),
                        "feature_set": feature_set,
                        "dataset_seed": data_seed,
                        "model_seed": model_seed,
                        "selected_by_validation": True,
                        "benchmark_version": 2,
                    }
                )
                _safe_log_metrics(
                    mlflow,
                    _flatten_metrics(metrics, "validation"),
                )
                mlflow.log_dict(details, "validation-details.json")
                run_id = active_run.info.run_id
            isolation_stability_validation.append(
                {
                    "data_seed": data_seed,
                    "model_seed": model_seed,
                    "run_id": run_id,
                    "metrics": metrics,
                }
            )

    isolation_test_runs: list[dict[str, Any]] = []
    isolation_test_metrics: list[dict[str, dict[str, float | int]]] = []
    selected_feature_set = str(best_isolation["feature_set"])
    for data_seed in data_seeds:
        context = contexts[data_seed]
        matrix = context["feature_matrices"][selected_feature_set]
        train_indices, _, test_indices = context["splits"][selected_feature_set]
        test_records = tuple(matrix.records[index] for index in test_indices)
        truth = [bool(record["is_anomaly"]) for record in test_records]
        training = matrix.values[train_indices]
        test = matrix.values[test_indices]
        for model_seed in model_seeds:
            result = detect_isolation_forest(
                training,
                n_estimators=selected_parameters.n_estimators,
                max_samples=selected_parameters.max_samples,
                max_features=selected_parameters.max_features,
                contamination=selected_parameters.contamination,
                random_state=model_seed,
                prediction_features=test,
            )
            predictions = [label == -1 for label in result.labels]
            scores = [float(score) for score in result.anomaly_scores]
            metrics = grouped_binary_metrics(
                list(test_records),
                truth,
                predictions,
                scores,
                include_users=True,
            )
            details = {
                "feature_set": selected_feature_set,
                "parameters": asdict(selected_parameters),
                "data_seed": data_seed,
                "model_seed": model_seed,
                "metrics": metrics,
                "predictions_by_user": _per_user_binary_details(
                    test_records,
                    truth,
                    predictions,
                    scores,
                ),
                "evaluation": "test",
                "selected_using": "validation_only",
            }
            with mlflow.start_run(
                experiment_id=isolation_experiment_id,
                run_name=f"v2-test-{selected_feature_set}-data-{data_seed}-model-{model_seed}",
            ) as test_run:
                mlflow.log_params(
                    {
                        **asdict(selected_parameters),
                        "feature_set": selected_feature_set,
                        "dataset_seed": data_seed,
                        "model_seed": model_seed,
                        "evaluation_split": "test",
                        "selected_validation_config": best_isolation_key,
                        "dataset_sha256": context["manifest"]["dataset_sha256"],
                        "benchmark_version": 2,
                    }
                )
                _safe_log_metrics(mlflow, _flatten_metrics(metrics, "test"))
                mlflow.log_dict(details, "test-details.json")
                run_id = test_run.info.run_id
            local_path = (
                output_dir
                / "evaluations"
                / "isolation-forest"
                / f"test-data-{data_seed}-model-{model_seed}.json"
            )
            _write_json(local_path, details)
            isolation_test_metrics.append(metrics)
            isolation_test_runs.append(
                {
                    "data_seed": data_seed,
                    "model_seed": model_seed,
                    "run_id": run_id,
                    "metrics": metrics,
                    "details_path": str(local_path),
                }
            )

    isolation_validation_runs = [
        {
            "feature_set": isolation_configurations[key]["feature_set"],
            "parameters": isolation_configurations[key]["parameters"],
            "data_seed": entry["data_seed"],
            "run_id": entry["run_id"],
            "overall": entry["metrics"]["overall"],
        }
        for key, entries in isolation_validation.items()
        for entry in entries
    ]
    isolation_results = {
        "selected": best_isolation,
        "search_model_seed": search_model_seed,
        "grid_size": len(isolation_grid),
        "feature_sets": ["baseline", "candidate"],
        "validation_runs": isolation_validation_runs,
        "model_seed_stability_runs": [
            {
                "data_seed": item["data_seed"],
                "model_seed": item["model_seed"],
                "run_id": item["run_id"],
                "overall": item["metrics"]["overall"],
            }
            for item in isolation_stability_validation
        ],
        "test_runs": isolation_test_runs,
        "test_summary": _summarize_grouped_runs(isolation_test_metrics),
    }

    change_point_validation: dict[str, list[dict[str, Any]]] = {}
    change_point_configurations: dict[str, dict[str, Any]] = {}
    for parameters in change_point_parameter_grid():
        config_key = json.dumps(asdict(parameters), sort_keys=True)
        change_point_configurations[config_key] = asdict(parameters)
        change_point_validation[config_key] = []
        for data_seed in data_seeds:
            context = contexts[data_seed]
            daily_series = context["daily_series"]
            series_by_user: dict[str, list[dict[str, Any]]] = {}
            profile_by_user: dict[str, str] = {}
            scenario_by_user: dict[str, str] = {}
            for point in daily_series:
                user_id = str(point["user_id"])
                series_by_user.setdefault(user_id, []).append(point)
                profile_by_user[user_id] = str(point["profile"])
                scenario_by_user[user_id] = str(point["scenario"])
            for points in series_by_user.values():
                points.sort(key=lambda point: point["point_date"])
            ordered_users = sorted(series_by_user)
            dates = sorted({point["point_date"] for point in daily_series})
            date_to_index = {point_date: index for index, point_date in enumerate(dates)}
            dataset = context["dataset"]
            calibration_index = date_to_index[dataset.calibration_start]
            test_index = date_to_index[dataset.test_start]
            truth_by_user: dict[str, list[int]] = {user_id: [] for user_id in ordered_users}
            for point in dataset.change_points:
                truth_by_user[point.user_id].append(point.point_index)
            for points in truth_by_user.values():
                points.sort()

            retrospective_predictions: dict[str, list[int]] = {}
            for user_id in ordered_users:
                signal = [float(point["spend"]) for point in series_by_user[user_id]]
                if len(signal) != len(dates):
                    raise ValueError(f"Daily series length mismatch for user {user_id}.")
                retrospective_result = detect_change_points(
                    signal[:test_index],
                    penalty=parameters.penalty,
                    min_size=parameters.min_size,
                )
                retrospective_predictions[user_id] = [
                    int(point)
                    for point in retrospective_result.change_points
                    if int(point) < test_index
                ]

            retrospective_metrics = _temporal_group_metrics(
                ordered_users,
                profile_by_user,
                scenario_by_user,
                truth_by_user,
                retrospective_predictions,
                start_index=calibration_index,
                end_index=test_index,
                tolerance_days=change_point_tolerance_days,
            )
            details = {
                "parameters": asdict(parameters),
                "data_seed": data_seed,
                "tolerance_days": change_point_tolerance_days,
                "matching": "sorted greedy one-to-one, maximum-cardinality, absolute tolerance",
                "validation_window": {
                    "start_index": calibration_index,
                    "end_index_exclusive": test_index,
                },
                "retrospective": {
                    "metrics": retrospective_metrics,
                    "predictions_by_user": _per_user_temporal_details(
                        truth_by_user,
                        retrospective_predictions,
                        start_index=calibration_index,
                        end_index=test_index,
                        tolerance_days=change_point_tolerance_days,
                    ),
                },
            }
            run_name = (
                f"v2-validation-pelt-data-{data_seed}-"
                f"penalty-{parameters.penalty:g}-min-{parameters.min_size}"
            )
            with mlflow.start_run(
                experiment_id=change_point_experiment_id,
                run_name=run_name,
            ) as active_run:
                mlflow.log_params(
                    {
                        **asdict(parameters),
                        "algorithm": "PELT",
                        "cost_model": "L2",
                        "dataset_seed": data_seed,
                        "tolerance_days": change_point_tolerance_days,
                        "daily_points_per_user": len(dates),
                        "calibration_start": dataset.calibration_start.isoformat(),
                        "test_start": dataset.test_start.isoformat(),
                        "dataset_sha256": context["manifest"]["dataset_sha256"],
                        "benchmark_version": 2,
                    }
                )
                _safe_log_metrics(
                    mlflow,
                    _flatten_metrics(
                        retrospective_metrics,
                        "validation_retrospective",
                    ),
                )
                mlflow.log_dict(details, "validation-details.json")
                run_id = active_run.info.run_id
            change_point_validation[config_key].append(
                {
                    "data_seed": data_seed,
                    "run_id": run_id,
                    "retrospective": retrospective_metrics,
                }
            )

    best_change_point_key: str | None = None
    best_change_point_rank: tuple[float, float, float] | None = None
    for config_key, entries in change_point_validation.items():
        overall_runs = [entry["retrospective"]["overall"] for entry in entries]
        f1_mean = summarize_metric_runs(metric["f1"] for metric in overall_runs)["mean"]
        precision_mean = summarize_metric_runs(metric["precision"] for metric in overall_runs)[
            "mean"
        ]
        mae_mean = summarize_metric_runs(metric["mean_absolute_error"] for metric in overall_runs)[
            "mean"
        ]
        ranking = (
            float(f1_mean or 0.0),
            float(precision_mean or 0.0),
            -float(mae_mean) if mae_mean is not None else -math.inf,
        )
        if best_change_point_rank is None or ranking > best_change_point_rank:
            best_change_point_key = config_key
            best_change_point_rank = ranking
    if best_change_point_key is None:
        raise RuntimeError("PELT v2 validation grid produced no runs.")
    selected_change_point_parameters = change_point_configurations[best_change_point_key]
    selected_change_points: dict[str, dict[str, Any]] = {
        "retrospective": {
            "parameters": selected_change_point_parameters,
            "validation_summary": _summarize_grouped_runs(
                [entry["retrospective"] for entry in change_point_validation[best_change_point_key]]
            ),
            "validation_run_ids": [
                entry["run_id"] for entry in change_point_validation[best_change_point_key]
            ],
            "selection_basis": "mean validation F1, then precision, then lower MAE",
        }
    }

    causal_validation_metrics: list[dict[str, dict[str, float | int | None]]] = []
    causal_validation_run_ids: list[str] = []
    selected_causal_parameters = ChangePointParameters(**selected_change_point_parameters)
    for data_seed in data_seeds:
        context = contexts[data_seed]
        dataset = context["dataset"]
        daily_series = context["daily_series"]
        series_by_user: dict[str, list[dict[str, Any]]] = {}
        profile_by_user: dict[str, str] = {}
        scenario_by_user: dict[str, str] = {}
        for point in daily_series:
            user_id = str(point["user_id"])
            series_by_user.setdefault(user_id, []).append(point)
            profile_by_user[user_id] = str(point["profile"])
            scenario_by_user[user_id] = str(point["scenario"])
        for points in series_by_user.values():
            points.sort(key=lambda point: point["point_date"])
        ordered_users = sorted(series_by_user)
        dates = sorted({point["point_date"] for point in daily_series})
        date_to_index = {point_date: index for index, point_date in enumerate(dates)}
        calibration_index = date_to_index[dataset.calibration_start]
        test_index = date_to_index[dataset.test_start]
        truth_by_user: dict[str, list[int]] = {user_id: [] for user_id in ordered_users}
        for point in dataset.change_points:
            truth_by_user[point.user_id].append(point.point_index)
        for points in truth_by_user.values():
            points.sort()
        causal_alerts: dict[str, list[tuple[int, int]]] = {}
        for user_id in ordered_users:
            signal = [float(point["spend"]) for point in series_by_user[user_id]]
            causal_alerts[user_id] = _rolling_causal_predictions(
                signal[:test_index],
                penalty=selected_causal_parameters.penalty,
                min_size=selected_causal_parameters.min_size,
            )
        metrics = _temporal_causal_group_metrics(
            ordered_users,
            profile_by_user,
            scenario_by_user,
            truth_by_user,
            causal_alerts,
            start_index=calibration_index,
            end_index=test_index,
            tolerance_days=change_point_tolerance_days,
        )
        details = {
            "parameters": asdict(selected_causal_parameters),
            "data_seed": data_seed,
            "evaluation": "validation",
            "evaluation_mode": "causal_rolling",
            "selection_basis": "parameters selected by retrospective validation only",
            "tolerance_days": change_point_tolerance_days,
            "rolling_step_days": 7,
            "confirmation_periods": 2,
            "metrics": metrics,
            "predictions_by_user": _per_user_causal_details(
                truth_by_user,
                causal_alerts,
                start_index=calibration_index,
                end_index=test_index,
                tolerance_days=change_point_tolerance_days,
            ),
        }
        with mlflow.start_run(
            experiment_id=change_point_experiment_id,
            run_name=f"v2-validation-pelt-causal-data-{data_seed}",
        ) as active_run:
            mlflow.log_params(
                {
                    **asdict(selected_causal_parameters),
                    "algorithm": "PELT",
                    "cost_model": "L2",
                    "evaluation_mode": "causal_rolling",
                    "dataset_seed": data_seed,
                    "tolerance_days": change_point_tolerance_days,
                    "rolling_step_days": 7,
                    "confirmation_periods": 2,
                    "parameters_selected_by": "retrospective_validation",
                    "benchmark_version": 2,
                }
            )
            _safe_log_metrics(
                mlflow,
                _flatten_metrics(metrics, "validation_causal"),
            )
            mlflow.log_dict(details, "validation-causal-details.json")
            run_id = active_run.info.run_id
        causal_validation_metrics.append(metrics)
        causal_validation_run_ids.append(run_id)
    selected_change_points["causal_rolling"] = {
        "parameters": selected_change_point_parameters,
        "validation_summary": _summarize_grouped_runs(causal_validation_metrics),
        "validation_run_ids": causal_validation_run_ids,
        "selection_basis": "same parameters selected by retrospective validation; "
        "causal metrics are reporting only",
    }

    change_point_test_runs: dict[str, list[dict[str, Any]]] = {
        "retrospective": [],
        "causal_rolling": [],
    }
    change_point_test_metrics: dict[str, list[dict[str, dict[str, float | int | None]]]] = {
        "retrospective": [],
        "causal_rolling": [],
    }
    for mode, selected in selected_change_points.items():
        parameters = ChangePointParameters(**selected["parameters"])
        for data_seed in data_seeds:
            context = contexts[data_seed]
            dataset = context["dataset"]
            daily_series = context["daily_series"]
            series_by_user: dict[str, list[dict[str, Any]]] = {}
            profile_by_user: dict[str, str] = {}
            scenario_by_user: dict[str, str] = {}
            for point in daily_series:
                user_id = str(point["user_id"])
                series_by_user.setdefault(user_id, []).append(point)
                profile_by_user[user_id] = str(point["profile"])
                scenario_by_user[user_id] = str(point["scenario"])
            for points in series_by_user.values():
                points.sort(key=lambda point: point["point_date"])
            ordered_users = sorted(series_by_user)
            dates = sorted({point["point_date"] for point in daily_series})
            date_to_index = {point_date: index for index, point_date in enumerate(dates)}
            test_index = date_to_index[dataset.test_start]
            truth_by_user: dict[str, list[int]] = {user_id: [] for user_id in ordered_users}
            for point in dataset.change_points:
                truth_by_user[point.user_id].append(point.point_index)
            for points in truth_by_user.values():
                points.sort()

            if mode == "retrospective":
                predictions_by_user: dict[str, list[int]] = {}
                for user_id in ordered_users:
                    signal = [float(point["spend"]) for point in series_by_user[user_id]]
                    detected = detect_change_points(
                        signal,
                        penalty=parameters.penalty,
                        min_size=parameters.min_size,
                    )
                    predictions_by_user[user_id] = [int(point) for point in detected.change_points]
                metrics = _temporal_group_metrics(
                    ordered_users,
                    profile_by_user,
                    scenario_by_user,
                    truth_by_user,
                    predictions_by_user,
                    start_index=test_index,
                    end_index=len(dates),
                    tolerance_days=change_point_tolerance_days,
                )
                user_details = _per_user_temporal_details(
                    truth_by_user,
                    predictions_by_user,
                    start_index=test_index,
                    end_index=len(dates),
                    tolerance_days=change_point_tolerance_days,
                )
                predictions = {user_id: predictions_by_user[user_id] for user_id in ordered_users}
            else:
                alerts_by_user: dict[str, list[tuple[int, int]]] = {}
                for user_id in ordered_users:
                    signal = [float(point["spend"]) for point in series_by_user[user_id]]
                    alerts_by_user[user_id] = _rolling_causal_predictions(
                        signal,
                        penalty=parameters.penalty,
                        min_size=parameters.min_size,
                    )
                metrics = _temporal_causal_group_metrics(
                    ordered_users,
                    profile_by_user,
                    scenario_by_user,
                    truth_by_user,
                    alerts_by_user,
                    start_index=test_index,
                    end_index=len(dates),
                    tolerance_days=change_point_tolerance_days,
                )
                user_details = _per_user_causal_details(
                    truth_by_user,
                    alerts_by_user,
                    start_index=test_index,
                    end_index=len(dates),
                    tolerance_days=change_point_tolerance_days,
                )
                predictions = {user_id: alerts_by_user[user_id] for user_id in ordered_users}

            details = {
                "algorithm": "PELT",
                "cost_model": "L2",
                "evaluation": "test",
                "evaluation_mode": mode,
                "parameters": asdict(parameters),
                "data_seed": data_seed,
                "tolerance_days": change_point_tolerance_days,
                "matching": "sorted greedy one-to-one, maximum-cardinality, absolute tolerance",
                "metrics": metrics,
                "predictions_by_user": user_details,
                "raw_predictions_by_user": predictions,
                "selected_using": "validation_only",
            }
            with mlflow.start_run(
                experiment_id=change_point_experiment_id,
                run_name=f"v2-test-pelt-{mode}-data-{data_seed}",
            ) as test_run:
                mlflow.log_params(
                    {
                        **asdict(parameters),
                        "algorithm": "PELT",
                        "cost_model": "L2",
                        "evaluation_mode": mode,
                        "dataset_seed": data_seed,
                        "evaluation_split": "test",
                        "tolerance_days": change_point_tolerance_days,
                        "selected_validation_run_ids": ",".join(selected["validation_run_ids"]),
                        "dataset_sha256": context["manifest"]["dataset_sha256"],
                        "benchmark_version": 2,
                    }
                )
                _safe_log_metrics(
                    mlflow,
                    _flatten_metrics(metrics, f"test_{mode}"),
                )
                mlflow.log_dict(details, "test-details.json")
                run_id = test_run.info.run_id
            local_path = (
                output_dir / "evaluations" / "change-point" / f"test-{mode}-data-{data_seed}.json"
            )
            _write_json(local_path, details)
            change_point_test_metrics[mode].append(metrics)
            change_point_test_runs[mode].append(
                {
                    "data_seed": data_seed,
                    "run_id": run_id,
                    "metrics": metrics,
                    "details_path": str(local_path),
                }
            )

    change_point_results = {
        "selected": selected_change_points,
        "tolerance_days": change_point_tolerance_days,
        "matching": (
            "greedy maximum-cardinality one-to-one on estimated boundary indices; "
            "absolute boundary error <= tolerance"
        ),
        "causal_policy": (
            "PELT is fitted weekly on past-only prefixes; a breakpoint alerts on the "
            "first prefix end where it appears in two consecutive fits. Causal F1 "
            "matches estimated boundaries; causal MAE measures the absolute difference "
            "between the true boundary and alert day, with boundary MAE reported separately."
        ),
        "validation_runs": [
            {
                "parameters": change_point_configurations[key],
                "data_seed": entry["data_seed"],
                "run_id": entry["run_id"],
                "retrospective_overall": entry["retrospective"]["overall"],
            }
            for key, entries in change_point_validation.items()
            for entry in entries
        ],
        "causal_validation_runs": [
            {
                "data_seed": data_seed,
                "run_id": run_id,
                "overall": metrics["overall"],
            }
            for data_seed, run_id, metrics in zip(
                data_seeds,
                causal_validation_run_ids,
                causal_validation_metrics,
            )
        ],
        "test_runs": change_point_test_runs,
        "test_summary": {
            mode: _summarize_grouped_runs(metrics)
            for mode, metrics in change_point_test_metrics.items()
        },
    }
    results: dict[str, Any] = {
        "version": 2,
        "protocol": {
            "data_seeds": list(data_seeds),
            "model_seeds": list(model_seeds),
            "search_model_seed": search_model_seed,
            "selection_split": "validation",
            "test_used_for_selection": False,
            "data_seeds_in_search": list(data_seeds),
            "standard_deviation": "population (ddof=0)",
            "isolation_forest_tree_counts": [100, 250, 500, 1000],
            "feature_sets": {
                "baseline": list(FEATURE_NAMES),
                "candidate": list(CANDIDATE_FEATURE_NAMES),
            },
        },
        "datasets": {
            str(seed): {
                "manifest": contexts[seed]["manifest"],
                "loaded": contexts[seed]["loaded"],
            }
            for seed in data_seeds
        },
        "isolation_forest": isolation_results,
        "change_point": change_point_results,
    }
    results["experiment_run_count"] = (
        len(isolation_validation_runs)
        + len(isolation_stability_validation)
        + len(isolation_test_runs)
        + len(change_point_results["validation_runs"])
        + len(change_point_results["causal_validation_runs"])
        + sum(len(runs) for runs in change_point_test_runs.values())
        + 1
    )
    report_path = output_dir / "benchmark-report-v2.md"
    report_path.write_text(_render_v2_report(results), encoding="utf-8")
    results_path = output_dir / "benchmark-results-v2.json"
    _write_json(results_path, results)
    summary_experiment_id = _experiment_id(
        mlflow,
        "financial-anomaly-benchmark-v2",
    )
    with mlflow.start_run(
        experiment_id=summary_experiment_id,
        run_name="benchmark-v2-" + "-".join(map(str, data_seeds)),
    ) as summary_run:
        summary_run_id = summary_run.info.run_id
        results["summary_run_id"] = summary_run_id
        _write_json(results_path, results)
        mlflow.log_params(
            {
                "benchmark_version": 2,
                "data_seeds": ",".join(map(str, data_seeds)),
                "model_seeds": ",".join(map(str, model_seeds)),
                "search_model_seed": search_model_seed,
                "isolation_feature_set": selected_feature_set,
                "isolation_n_estimators": selected_parameters.n_estimators,
                "change_point_tolerance_days": change_point_tolerance_days,
                "experiment_run_count": results["experiment_run_count"],
            }
        )
        summary_metrics = {
            "isolation_forest_test_f1_mean": results["isolation_forest"]["test_summary"]["overall"][
                "f1"
            ]["mean"],
            "isolation_forest_test_f1_std": results["isolation_forest"]["test_summary"]["overall"][
                "f1"
            ]["standard_deviation"],
            "pelt_retrospective_test_f1_mean": results["change_point"]["test_summary"][
                "retrospective"
            ]["overall"]["f1"]["mean"],
            "pelt_causal_test_f1_mean": results["change_point"]["test_summary"]["causal_rolling"][
                "overall"
            ]["f1"]["mean"],
        }
        _safe_log_metrics(
            mlflow,
            {
                name: float(value)
                for name, value in summary_metrics.items()
                if value is not None and math.isfinite(float(value))
            },
        )
        mlflow.log_dict(results, "benchmark-results-v2.json")
        mlflow.log_artifact(str(report_path))
        mlflow.log_artifact(str(results_path))
        for data_seed in data_seeds:
            mlflow.log_artifacts(
                str(output_dir / "datasets" / f"data-seed-{data_seed}"),
                artifact_path=f"synthetic-datasets/data-seed-{data_seed}",
            )
    results["summary_run_id"] = summary_run_id
    _write_json(results_path, results)
    return results


def _render_v2_report(results: dict[str, Any]) -> str:
    isolation = results["isolation_forest"]
    change_point = results["change_point"]
    selected_if = isolation["selected"]
    selected_retrospective = change_point["selected"]["retrospective"]
    selected_causal = change_point["selected"]["causal_rolling"]

    def metric_line(summary: dict[str, Any], group: str, metric: str) -> str:
        value = summary[group][metric]
        if value["mean"] is None:
            return "indefinido"
        return f"{value['mean']:.4f} (DP {value['standard_deviation']:.4f}; n={value['count']})"

    def append_metric_table(
        title: str,
        summary: dict[str, Any],
        prefixes: tuple[str, ...],
        metrics: tuple[str, ...],
    ) -> None:
        lines.extend(
            [
                f"### {title}",
                "",
                "| Grupo | Métrica | Média | Desvio-padrão | Mín–máx | n |",
                "|---|---|---:|---:|---:|---:|",
            ]
        )
        groups = [
            group for group in sorted(summary) if group == "overall" or group.startswith(prefixes)
        ]
        for group in groups:
            for metric in metrics:
                if metric not in summary[group]:
                    continue
                values = summary[group][metric]
                if values["mean"] is None:
                    mean = deviation = spread = "indefinido"
                else:
                    mean = f"{values['mean']:.4f}"
                    deviation = f"{values['standard_deviation']:.4f}"
                    spread = f"{values['minimum']:.4f}–{values['maximum']:.4f}"
                lines.append(
                    f"| {group} | {metric} | {mean} | {deviation} | {spread} | {values['count']} |"
                )
        lines.append("")

    lines = [
        "# Relatório v2 — laboratório de detecção de anomalias",
        "",
        f"- Seeds de dados: `{results['protocol']['data_seeds']}`",
        f"- Seeds de modelo: `{results['protocol']['model_seeds']}`",
        f"- Seed fixa da busca inicial do Isolation Forest: "
        f"`{results['protocol']['search_model_seed']}`",
        f"- Runs registrados no protocolo, incluindo resumo: `{results['experiment_run_count']}`",
        "- Seleção feita somente na validação; o conjunto de teste não foi usado "
        "para escolher configurações.",
        "",
        "## Isolation Forest",
        "",
        f"- Feature set selecionado: `{selected_if['feature_set']}`",
        f"- Parâmetros: `{json.dumps(selected_if['parameters'], sort_keys=True)}`",
        f"- F1 de validação médio: "
        f"{metric_line(selected_if['validation_summary'], 'overall', 'f1')}",
        f"- F1 de teste médio: {metric_line(isolation['test_summary'], 'overall', 'f1')}",
        f"- Dispersão de teste (F1): "
        f"{isolation['test_summary']['overall']['f1']['minimum']:.4f}–"
        f"{isolation['test_summary']['overall']['f1']['maximum']:.4f}",
        "",
    ]
    append_metric_table(
        "Métricas de teste por perfil, cenário e tipo de anomalia",
        isolation["test_summary"],
        ("profile:", "behavior:", "anomaly_type:"),
        ("f1", "precision", "recall", "average_precision", "false_positive_rate"),
    )
    lines.extend(
        [
            "## PELT-L2 retrospectivo",
            "",
            f"- Parâmetros: `{json.dumps(selected_retrospective['parameters'], sort_keys=True)}`",
            f"- F1 de validação médio: "
            f"{metric_line(selected_retrospective['validation_summary'], 'overall', 'f1')}",
            f"- F1 de teste médio: "
            f"{metric_line(change_point['test_summary']['retrospective'], 'overall', 'f1')}",
            f"- MAE de teste médio: "
            f"{metric_line(change_point['test_summary']['retrospective'], 'overall', 'mean_absolute_error')}",
            "",
        ]
    )
    append_metric_table(
        "Métricas de teste retrospectivas por perfil e cenário",
        change_point["test_summary"]["retrospective"],
        ("profile:", "behavior:"),
        ("f1", "precision", "recall", "mean_absolute_error"),
    )
    lines.extend(
        [
            "## PELT-L2 causal/rolling",
            "",
            f"- Parâmetros: `{json.dumps(selected_causal['parameters'], sort_keys=True)}`",
            f"- F1 de validação médio: "
            f"{metric_line(selected_causal['validation_summary'], 'overall', 'f1')}",
            f"- F1 de teste médio: "
            f"{metric_line(change_point['test_summary']['causal_rolling'], 'overall', 'f1')}",
            f"- MAE/atraso absoluto médio: "
            f"{metric_line(change_point['test_summary']['causal_rolling'], 'overall', 'mean_absolute_error')}",
            "",
        ]
    )
    append_metric_table(
        "Métricas de teste causais por perfil e cenário",
        change_point["test_summary"]["causal_rolling"],
        ("profile:", "behavior:"),
        ("f1", "precision", "recall", "mean_absolute_error", "mean_boundary_absolute_error"),
    )
    lines.extend(
        [
            "O MAE é indefinido quando não há correspondências. As previsões e métricas "
            "desagregadas por usuário estão nos detalhes de cada run MLflow; as avaliações "
            "finais também foram salvas em `evaluations/`.",
            "",
            "## Limitações",
            "",
            "- As métricas são de dados sintéticos e não comprovam desempenho em dados reais.",
            "- A comparação de features é experimental; os sinais candidatos não são "
            "recomendação para produção.",
            "- PELT retrospectivo usa a série completa do split; a variante rolling refaz "
            "o ajuste apenas com prefixos passados em intervalos semanais.",
            "- Desvio-padrão é populacional (ddof=0); intervalos mín–máx mostram a dispersão "
            "observada nas repetições.",
            "",
        ]
    )
    return "\n".join(lines)


def run_benchmark(
    engine: Engine,
    dataset: SyntheticDataset,
    output_dir: Path,
    *,
    tracking_uri: str,
    change_point_tolerance_days: int = 14,
) -> dict[str, Any]:
    """Load one seeded dataset, run both sweeps, and persist actual measured results."""
    if (
        isinstance(change_point_tolerance_days, bool)
        or not isinstance(change_point_tolerance_days, int)
        or change_point_tolerance_days < 0
    ):
        raise ValueError("change_point_tolerance_days must be a non-negative integer.")
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = write_dataset(dataset, output_dir / "dataset")
    load_summary = load_dataset(engine, dataset)

    ground_truth_by_id = {
        transaction.transaction_id: {
            "timestamp": transaction.timestamp.isoformat(),
            "profile": transaction.profile,
            "behavior_scenario": transaction.behavior_scenario,
            "is_anomaly": str(int(transaction.is_anomaly)),
            "anomaly_scenario": transaction.anomaly_scenario,
            "duplicate_of": transaction.duplicate_of,
            "category": transaction.category,
            "movement_type": transaction.movement_type,
        }
        for transaction in dataset.transactions
    }
    records = tuple(load_lab_transactions(engine, dataset.seed, ground_truth_by_id))
    feature_matrix = build_transaction_features(list(records))
    train_indices, validation_indices, test_indices = _split_transaction_indices(
        feature_matrix.records,
        dataset.calibration_start,
        dataset.test_start,
    )
    daily_metadata = [
        {
            "user_id": point.user_id,
            "profile": point.profile,
            "scenario": point.scenario,
            "point_index": point.point_index,
            "point_date": point.point_date,
        }
        for point in dataset.series
    ]
    daily_series = load_lab_daily_series(engine, dataset.seed, daily_metadata)

    mlflow = _mlflow_for_tracking(tracking_uri)
    isolation_forest = _run_isolation_forest_sweep(
        mlflow,
        feature_matrix.records,
        feature_matrix,
        train_indices,
        validation_indices,
        test_indices,
        seed=dataset.seed,
        manifest=manifest,
    )
    change_point = _run_change_point_sweep(
        mlflow,
        daily_series,
        dataset.change_points,
        seed=dataset.seed,
        manifest=manifest,
        tolerance_days=change_point_tolerance_days,
    )
    results: dict[str, Any] = {
        "seed": dataset.seed,
        "manifest": manifest,
        "loaded": load_summary,
        "splits": {
            "training_transactions": len(train_indices),
            "validation_transactions": len(validation_indices),
            "test_transactions": len(test_indices),
            "calibration_start": dataset.calibration_start.isoformat(),
            "test_start": dataset.test_start.isoformat(),
        },
        "isolation_forest": isolation_forest,
        "change_point": {
            **change_point,
            "tolerance_days": change_point_tolerance_days,
            "cost_model": "L2",
        },
    }
    report_path = output_dir / "benchmark-report.md"
    report_path.write_text(_render_report(results), encoding="utf-8")
    results_path = output_dir / "benchmark-results.json"
    results_path.write_text(
        json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    mlflow_experiment_id = _experiment_id(mlflow, "financial-anomaly-benchmark")
    with mlflow.start_run(
        experiment_id=mlflow_experiment_id,
        run_name=f"benchmark-seed-{dataset.seed}",
    ):
        mlflow.log_params(
            {
                "seed": dataset.seed,
                "users": len(dataset.users),
                "transactions": len(dataset.transactions),
                "dataset_sha256": manifest["dataset_sha256"],
                "calibration_start": dataset.calibration_start.isoformat(),
                "test_start": dataset.test_start.isoformat(),
                "change_point_tolerance_days": change_point_tolerance_days,
            }
        )
        mlflow.log_metrics(
            {
                "isolation_forest_validation_f1": float(
                    isolation_forest["validation"]["overall"]["f1"]
                ),
                "isolation_forest_test_f1": float(isolation_forest["test"]["overall"]["f1"]),
                "change_point_validation_f1": float(change_point["validation"]["overall"]["f1"]),
                "change_point_test_f1": float(change_point["test"]["overall"]["f1"]),
            }
        )
        mlflow.log_dict(results, "benchmark-results.json")
        mlflow.log_artifact(str(report_path))
        mlflow.log_artifact(str(results_path))
        mlflow.log_artifacts(
            str(output_dir / "dataset"),
            artifact_path="synthetic-dataset",
        )
    return results


def _parse_seed_list(value: str) -> tuple[int, ...]:
    parts = [item.strip() for item in value.split(",")]
    if not parts or any(not item for item in parts):
        raise argparse.ArgumentTypeError(
            "Provide unique, comma-separated non-negative integer seeds."
        )
    try:
        seeds = tuple(int(item) for item in parts)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "Seeds must be comma-separated non-negative integers."
        ) from error
    if not seeds or any(seed < 0 for seed in seeds) or len(set(seeds)) != len(seeds):
        raise argparse.ArgumentTypeError(
            "Provide unique, comma-separated non-negative integer seeds."
        )
    return seeds


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        choices=("v1", "v2"),
        default=os.environ.get("LAB_VERSION", "v2"),
    )
    parser.add_argument("--seed", type=int, default=int(os.environ.get("LAB_SEED", "42")))
    parser.add_argument(
        "--data-seeds",
        type=_parse_seed_list,
        default=_parse_seed_list(os.environ.get("LAB_DATA_SEEDS", "43,44,45")),
    )
    parser.add_argument(
        "--model-seeds",
        type=_parse_seed_list,
        default=_parse_seed_list(os.environ.get("LAB_MODEL_SEEDS", "42,43,44")),
    )
    parser.add_argument(
        "--search-model-seed",
        type=int,
        default=int(os.environ.get("LAB_SEARCH_MODEL_SEED", "42")),
    )
    parser.add_argument(
        "--user-count",
        type=int,
        default=int(os.environ.get("LAB_USER_COUNT", "100")),
    )
    parser.add_argument("--months", type=int, default=int(os.environ.get("LAB_MONTHS", "12")))
    parser.add_argument(
        "--start-date",
        type=date.fromisoformat,
        default=date.fromisoformat(os.environ.get("LAB_START_DATE", "2025-01-01")),
    )
    parser.add_argument(
        "--database-url",
        default=os.environ.get("ANOMALY_DATABASE_URL"),
        help="SQLAlchemy URL for the isolated synthetic PostgreSQL database.",
    )
    parser.add_argument(
        "--tracking-uri",
        default=os.environ.get("MLFLOW_TRACKING_URI", "http://mlflow:5000"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(os.environ.get("LAB_OUTPUT_DIR", "/output")),
    )
    parser.add_argument(
        "--change-point-tolerance-days",
        type=int,
        default=int(os.environ.get("CHANGE_POINT_TOLERANCE_DAYS", "14")),
    )
    args = parser.parse_args()
    if not args.database_url and not os.environ.get("ANOMALY_DB_PASSWORD"):
        parser.error(
            "Set --database-url or ANOMALY_DB_PASSWORD with the ANOMALY_DB_* connection settings."
        )
    return args


def main() -> None:
    args = _parse_args()
    database_url = args.database_url or URL.create(
        "postgresql+psycopg",
        username=os.environ.get("ANOMALY_DB_USER", "anomaly_lab"),
        password=os.environ["ANOMALY_DB_PASSWORD"],
        host=os.environ.get("ANOMALY_DB_HOST", "localhost"),
        port=int(os.environ.get("ANOMALY_DB_PORT", "5432")),
        database=os.environ.get("ANOMALY_DB_NAME", "anomaly_lab"),
    )
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        if args.version == "v2":
            run_benchmark_v2(
                engine,
                args.output_dir,
                data_seeds=args.data_seeds,
                model_seeds=args.model_seeds,
                search_model_seed=args.search_model_seed,
                tracking_uri=args.tracking_uri,
                user_count=args.user_count,
                months=args.months,
                start_date=args.start_date,
                change_point_tolerance_days=args.change_point_tolerance_days,
            )
        else:
            dataset = generate_dataset(
                seed=args.seed,
                user_count=args.user_count,
                months=args.months,
                start_date=args.start_date,
            )
            run_benchmark(
                engine,
                dataset,
                args.output_dir,
                tracking_uri=args.tracking_uri,
                change_point_tolerance_days=args.change_point_tolerance_days,
            )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
