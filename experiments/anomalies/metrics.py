"""Ground-truth metrics for point anomalies and temporal change points."""

from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Any, Iterable


def binary_metrics(
    truth: Iterable[bool],
    predictions: Iterable[bool],
    scores: Iterable[float] | None = None,
) -> dict[str, float | int]:
    """Calculate binary metrics without silently accepting mismatched arrays."""
    actual = [bool(value) for value in truth]
    predicted = [bool(value) for value in predictions]
    if not actual or len(actual) != len(predicted):
        raise ValueError("Truth and predictions must have the same non-zero length.")

    true_positive = sum(a and p for a, p in zip(actual, predicted))
    false_positive = sum(not a and p for a, p in zip(actual, predicted))
    false_negative = sum(a and not p for a, p in zip(actual, predicted))
    true_negative = sum(not a and not p for a, p in zip(actual, predicted))
    precision = (
        true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    )
    recall = (
        true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    )
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    total = len(actual)
    result: dict[str, float | int] = {
        "count": total,
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "true_negative": true_negative,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": (true_positive + true_negative) / total,
        "false_positive_rate": (
            false_positive / (false_positive + true_negative)
            if false_positive + true_negative
            else 0.0
        ),
    }

    if scores is not None:
        score_values = [float(value) for value in scores]
        if len(score_values) != total:
            raise ValueError("Scores must have the same length as truth and predictions.")
        if any(value != value or abs(value) == float("inf") for value in score_values):
            raise ValueError("Scores must contain only finite numbers.")
        positives = sum(actual)
        if positives:
            ordered = sorted(zip(score_values, actual), key=lambda item: item[0], reverse=True)
            cumulative_hits = 0
            precision_sum = 0.0
            cursor = 0
            while cursor < len(ordered):
                group_end = cursor + 1
                while group_end < len(ordered) and ordered[group_end][0] == ordered[cursor][0]:
                    group_end += 1
                group_hits = sum(is_positive for _, is_positive in ordered[cursor:group_end])
                cumulative_hits += group_hits
                precision_sum += group_hits * cumulative_hits / group_end
                cursor = group_end
            result["average_precision"] = precision_sum / positives
        else:
            result["average_precision"] = 0.0
    return result


def match_change_points(
    truth: Iterable[int],
    predictions: Iterable[int],
    *,
    tolerance: int,
) -> list[tuple[int, int]]:
    """Greedily produce a maximum-cardinality 1:1 match for sorted point sequences."""
    if isinstance(tolerance, bool) or not isinstance(tolerance, int) or tolerance < 0:
        raise ValueError("tolerance must be a non-negative integer.")
    actual = sorted(set(truth))
    predicted = sorted(set(predictions))
    if any(isinstance(point, bool) or not isinstance(point, int) for point in actual + predicted):
        raise ValueError("Change-point indices must be integers.")

    matches: list[tuple[int, int]] = []
    actual_index = 0
    predicted_index = 0
    while actual_index < len(actual) and predicted_index < len(predicted):
        expected = actual[actual_index]
        found = predicted[predicted_index]
        if found < expected - tolerance:
            predicted_index += 1
        elif expected < found - tolerance:
            actual_index += 1
        else:
            matches.append((expected, found))
            actual_index += 1
            predicted_index += 1
    return matches


def temporal_metrics(
    truth: Iterable[int],
    predictions: Iterable[int],
    *,
    tolerance: int,
) -> dict[str, float | int | None]:
    """Score temporal boundaries with a one-to-one tolerance-aware assignment."""
    actual = sorted(set(truth))
    predicted = sorted(set(predictions))
    matches = match_change_points(actual, predicted, tolerance=tolerance)
    true_positive = len(matches)
    false_positive = len(predicted) - true_positive
    false_negative = len(actual) - true_positive
    precision = true_positive / len(predicted) if predicted else 0.0
    recall = true_positive / len(actual) if actual else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    errors = [abs(expected - found) for expected, found in matches]
    return {
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mean_absolute_error": sum(errors) / len(errors) if errors else None,
    }


def causal_temporal_metrics(
    truth: Iterable[int],
    alerts: Iterable[tuple[int, int]],
    *,
    tolerance: int,
) -> dict[str, float | int | None]:
    """Score causally emitted alerts by boundary and report absolute alert delay."""
    alert_by_boundary: dict[int, int] = {}
    for boundary, detected_at in alerts:
        if (
            isinstance(boundary, bool)
            or not isinstance(boundary, int)
            or isinstance(detected_at, bool)
            or not isinstance(detected_at, int)
            or detected_at < boundary
        ):
            raise ValueError("Causal alerts must have integer dates no earlier than boundaries.")
        alert_by_boundary.setdefault(boundary, detected_at)
    actual = sorted(set(truth))
    predicted_boundaries = sorted(alert_by_boundary)
    matches = match_change_points(
        actual,
        predicted_boundaries,
        tolerance=tolerance,
    )
    true_positive = len(matches)
    false_positive = len(predicted_boundaries) - true_positive
    false_negative = len(actual) - true_positive
    precision = true_positive / len(predicted_boundaries) if predicted_boundaries else 0.0
    recall = true_positive / len(actual) if actual else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    alert_errors = [abs(expected - alert_by_boundary[found]) for expected, found in matches]
    boundary_errors = [abs(expected - found) for expected, found in matches]
    return {
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mean_absolute_error": (sum(alert_errors) / len(alert_errors) if alert_errors else None),
        "mean_boundary_absolute_error": (
            sum(boundary_errors) / len(boundary_errors) if boundary_errors else None
        ),
    }


def grouped_binary_metrics(
    records: list[dict[str, Any]],
    truth: list[bool],
    predictions: list[bool],
    scores: list[float],
    *,
    include_users: bool = False,
) -> dict[str, dict[str, float | int]]:
    """Return overall and disaggregated metrics while retaining all negatives."""
    if not (len(records) == len(truth) == len(predictions) == len(scores)):
        raise ValueError("Records, truth, predictions, and scores must have matching lengths.")
    groups: dict[str, list[int]] = defaultdict(list)
    for index, record in enumerate(records):
        groups[f"profile:{record['profile']}"].append(index)
        groups[f"behavior:{record['behavior_scenario']}"].append(index)
        if include_users and record.get("user_id"):
            groups[f"user:{record['user_id']}"].append(index)
    result = {"overall": binary_metrics(truth, predictions, scores)}
    for name, indices in sorted(groups.items()):
        group_truth = [truth[index] for index in indices]
        group_predictions = [predictions[index] for index in indices]
        group_scores = [scores[index] for index in indices]
        result[name] = binary_metrics(group_truth, group_predictions, group_scores)
    for scenario in sorted(
        {str(record["anomaly_scenario"]) for record in records if record["anomaly_scenario"]}
    ):
        scenario_truth = [record["anomaly_scenario"] == scenario for record in records]
        result[f"anomaly_type:{scenario}"] = binary_metrics(
            scenario_truth,
            predictions,
            scores,
        )
    return result


def aggregate_temporal_metrics(
    grouped_points: dict[str, tuple[list[int], list[int]]],
    *,
    tolerance: int,
) -> dict[str, float | int | None]:
    """Aggregate point matches by summing counts across users before scoring."""
    if isinstance(tolerance, bool) or not isinstance(tolerance, int) or tolerance < 0:
        raise ValueError("tolerance must be a non-negative integer.")
    total_truth = 0
    total_predictions = 0
    true_positive = 0
    error_sum = 0
    for truth, predictions in grouped_points.values():
        matches = match_change_points(truth, predictions, tolerance=tolerance)
        total_truth += len(set(truth))
        total_predictions += len(set(predictions))
        true_positive += len(matches)
        error_sum += sum(abs(expected - found) for expected, found in matches)

    false_positive = total_predictions - true_positive
    false_negative = total_truth - true_positive
    precision = true_positive / total_predictions if total_predictions else 0.0
    recall = true_positive / total_truth if total_truth else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "users": len(grouped_points),
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mean_absolute_error": error_sum / true_positive if true_positive else None,
    }


def summarize_metric_runs(values: Iterable[float | int | None]) -> dict[str, float | int | None]:
    """Summarize repeated metrics, excluding undefined values from numeric statistics."""
    defined = [float(value) for value in values if value is not None]
    if any(value != value or abs(value) == float("inf") for value in defined):
        raise ValueError("Metric runs must contain only finite numbers or None.")
    if not defined:
        return {
            "count": 0,
            "mean": None,
            "standard_deviation": None,
            "minimum": None,
            "maximum": None,
        }
    return {
        "count": len(defined),
        "mean": statistics.mean(defined),
        "standard_deviation": statistics.pstdev(defined),
        "minimum": min(defined),
        "maximum": max(defined),
    }
