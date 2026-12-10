"""Apply the frozen sample-capacity-aware drift gate without opening outcomes."""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.research.regime_adaptive_dataset import SUPPORT_FEATURES, session_bucket


def build_revised_drift_references(
    annotations: Sequence[Mapping[str, Any]],
    snapshots_by_time: Mapping[str, Mapping[str, Any]],
    *,
    drift_rules: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Build fold/session quintiles from FIT checkpoints only."""

    grouped: dict[tuple[str, int, str], list[Mapping[str, Any]]] = defaultdict(list)
    seen: set[tuple[str, int, str]] = set()
    for row in annotations:
        if row.get("role") != "FIT":
            continue
        timestamp = _timestamp_key(row["feature_checkpoint_time"])
        key = (str(row["fold"]), int(row["horizon_minutes"]), timestamp)
        if key in seen:
            raise ValueError("duplicate FIT annotation in revised drift reference")
        seen.add(key)
        snapshot = snapshots_by_time.get(timestamp)
        if snapshot is None:
            raise ValueError(f"feature snapshot missing adapter checkpoint: {timestamp}")
        declared_session = str(row["session_regime"])
        if session_bucket(snapshot) != declared_session:
            raise ValueError("feature snapshot session differs from frozen annotation")
        grouped[(key[0], key[1], declared_session)].append(snapshot)

    minimum = int(drift_rules["minimum_reference_observations_per_session"])
    pseudocount = float(drift_rules["smoothing"]["pseudocount_per_bin"])
    references: list[dict[str, Any]] = []
    for fold, horizon, session in _reference_keys(annotations, drift_rules):
        rows = grouped.get((fold, horizon, session), [])
        missing = _missing_feature_count(rows, drift_rules["features"])
        supported = len(rows) >= minimum and missing == 0
        features: dict[str, Any] = {}
        if rows and missing == 0:
            for name in drift_rules["features"]:
                values = _values(rows, str(name))
                # Keep all four quintile edges, including duplicates. The
                # frozen five-bin geometry must not change after seeing data.
                edges = np.quantile(values, (0.2, 0.4, 0.6, 0.8))
                counts = np.bincount(np.digitize(values, edges), minlength=5)
                features[str(name)] = {
                    "quintile_edges": [_round(value) for value in edges],
                    "fit_counts": [int(value) for value in counts],
                    "pseudocount_per_bin": pseudocount,
                }
        references.append(
            {
                "fold": fold,
                "horizon_minutes": horizon,
                "session": session,
                "fit_rows": len(rows),
                "minimum_fit_rows": minimum,
                "missing_required_feature_rows": missing,
                "capacity_supported": supported,
                "features": features,
            }
        )
    return references


def apply_revised_drift(
    annotations: Sequence[Mapping[str, Any]],
    snapshots: Sequence[Mapping[str, Any]],
    *,
    drift_rules: Mapping[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Replace only drift and its dependent eligibility fields."""

    snapshots_by_time = _snapshot_index(snapshots)
    references = build_revised_drift_references(
        annotations,
        snapshots_by_time,
        drift_rules=drift_rules,
    )
    reference_by_key = {
        (str(item["fold"]), int(item["horizon_minutes"]), str(item["session"])): item
        for item in references
    }
    histories = _evaluation_histories(
        snapshots,
        references,
        drift_rules=drift_rules,
    )
    revised: list[dict[str, Any]] = []
    for original in annotations:
        row = dict(original)
        role = str(row["role"])
        session = str(row["session_regime"])
        reference = reference_by_key.get(
            (str(row["fold"]), int(row["horizon_minutes"]), session)
        )
        drift = _drift_at(
            datetime.fromisoformat(_timestamp_key(row["feature_checkpoint_time"])),
            histories.get(
                (str(row["fold"]), int(row["horizon_minutes"]), session)
            ),
            reference,
            drift_rules=drift_rules,
            evaluate=role in {"CALIBRATION", "VALIDATION"},
        )
        reason = revised_eligibility_reason(row, drift)
        row["drift"] = drift
        row["model_row_eligible"] = reason == "ELIGIBLE"
        row["eligibility_reason"] = reason
        revised.append(row)
    return revised, references


def revised_eligibility_reason(
    row: Mapping[str, Any], drift: Mapping[str, Any]
) -> str:
    """Apply the unchanged gate order plus the explicit capacity state."""

    role = str(row["role"])
    if role in {"EXCLUDED", "PURGED"}:
        return role
    event = row["event_context"]
    if event["coverage"] != "KNOWN":
        return "NO_TRADE_EVENT_CONTEXT_UNKNOWN"
    if event["regime"] != "NORMAL":
        return "NO_TRADE_EVENT_LOCKOUT"
    if not bool(row["regime_supported"]) or row["outside_support_features"]:
        return "NO_TRADE_OUTSIDE_TRAINING_SUPPORT"
    state = str(drift["state"])
    if state == "BLOCK":
        return "NO_TRADE_REGIME_DRIFT"
    if state == "CAPACITY_UNKNOWN":
        return "NO_TRADE_DRIFT_CAPACITY_UNKNOWN"
    if state not in {"OK", "WARNING", "REFERENCE_OR_NOT_EVALUATED"}:
        raise ValueError(f"unsupported revised drift state: {state}")
    return "ELIGIBLE"


def summarize_revised_drift(
    rows: Sequence[Mapping[str, Any]],
    references: Sequence[Mapping[str, Any]],
    *,
    evaluation_rules: Mapping[str, Any],
) -> dict[str, Any]:
    """Audit capacity, PSI, gate survival, and eligibility without outcomes."""

    in_fold = [
        row for row in rows if row["role"] in {"FIT", "CALIBRATION", "VALIDATION"}
    ]
    evaluation = [
        row for row in in_fold if row["role"] in {"CALIBRATION", "VALIDATION"}
    ]
    reference_lookup = {
        (str(item["fold"]), int(item["horizon_minutes"]), str(item["session"])): item
        for item in references
    }
    cells: dict[str, dict[str, Any]] = {}
    cell_rows: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in in_fold:
        key = _cell_key(row)
        cell_rows[key].append(row)
    for key, grouped in sorted(cell_rows.items()):
        sample = grouped[0]
        reference = reference_lookup[
            (
                str(sample["fold"]),
                int(sample["horizon_minutes"]),
                str(sample["session_regime"]),
            )
        ]
        current = [
            int(row["drift"]["rows"])
            for row in grouped
            if row["drift"]["state"] != "REFERENCE_OR_NOT_EVALUATED"
        ]
        cells[key] = {
            "rows": len(grouped),
            "reference_rows": int(reference["fit_rows"]),
            "reference_capacity_supported": bool(reference["capacity_supported"]),
            "current_rows": _distribution(current),
            "drift_states": dict(
                sorted(Counter(str(row["drift"]["state"]) for row in grouped).items())
            ),
            "eligibility_reasons": dict(
                sorted(Counter(str(row["eligibility_reason"]) for row in grouped).items())
            ),
            "eligible_rows": sum(bool(row["model_row_eligible"]) for row in grouped),
        }

    group_role_eligible: dict[str, Counter[str]] = defaultdict(Counter)
    eligible_by_role = Counter()
    for row in in_fold:
        if bool(row["model_row_eligible"]):
            group = f"{row['fold']}|{row['horizon_minutes']}m"
            role = str(row["role"])
            group_role_eligible[group][role] += 1
            eligible_by_role[role] += 1
    minimums = evaluation_rules["minimum_rows_before_target_join"]
    minimum = {
        "FIT": int(minimums["FIT_PER_FOLD_HORIZON"]),
        "CALIBRATION": int(minimums["CALIBRATION_PER_FOLD_HORIZON"]),
        "VALIDATION": int(minimums["VALIDATION_PER_FOLD_HORIZON"]),
    }
    failures: list[dict[str, Any]] = []
    all_groups = sorted(
        {f"{row['fold']}|{row['horizon_minutes']}m" for row in in_fold}
    )
    for group in all_groups:
        for role in ("FIT", "CALIBRATION", "VALIDATION"):
            actual = group_role_eligible[group][role]
            if actual < minimum[role]:
                failures.append(
                    {"group": group, "role": role, "eligible": actual, "required": minimum[role]}
                )

    feature_psi: dict[str, list[float]] = defaultdict(list)
    drivers = Counter()
    for row in evaluation:
        by_feature = row["drift"].get("psi_by_feature", {})
        for name, value in by_feature.items():
            feature_psi[str(name)].append(float(value))
        if by_feature:
            maximum = max(float(value) for value in by_feature.values())
            for name, value in by_feature.items():
                if float(value) == maximum:
                    drivers[str(name)] += 1

    def event_ok(row: Mapping[str, Any]) -> bool:
        return row["event_context"]["coverage"] == "KNOWN" and row["event_context"]["regime"] == "NORMAL"

    def support_ok(row: Mapping[str, Any]) -> bool:
        return bool(row["regime_supported"]) and not row["outside_support_features"]

    def drift_ok(row: Mapping[str, Any]) -> bool:
        return row["drift"]["state"] in {"OK", "WARNING"}

    passed = not failures
    return {
        "annotation_rows": len(rows),
        "in_fold_rows": len(in_fold),
        "evaluation_rows": len(evaluation),
        "reference_capacity": {
            "cells": len(references),
            "supported_cells": sum(bool(item["capacity_supported"]) for item in references),
            "unsupported_cells": sum(not bool(item["capacity_supported"]) for item in references),
            "fit_rows": _distribution([int(item["fit_rows"]) for item in references]),
        },
        "capacity_by_fold_role_session": cells,
        "drift_states": dict(sorted(Counter(str(row["drift"]["state"]) for row in in_fold).items())),
        "feature_psi_distributions": {
            name: _distribution(values) for name, values in sorted(feature_psi.items())
        },
        "maximum_psi_driver_counts": dict(sorted(drivers.items())),
        "gate_survival": {
            "event_normal": sum(event_ok(row) for row in evaluation),
            "row_support": sum(support_ok(row) for row in evaluation),
            "drift": sum(drift_ok(row) for row in evaluation),
            "event_and_support": sum(event_ok(row) and support_ok(row) for row in evaluation),
            "all_gates": sum(event_ok(row) and support_ok(row) and drift_ok(row) for row in evaluation),
        },
        "eligible_by_role": {
            role: eligible_by_role[role] for role in ("FIT", "CALIBRATION", "VALIDATION")
        },
        "eligible_by_fold_horizon_role": {
            group: {role: group_role_eligible[group][role] for role in ("FIT", "CALIBRATION", "VALIDATION")}
            for group in all_groups
        },
        "minimum_rows_before_target_join": minimum,
        "capacity_gate_failures": failures,
        "capacity_gate_passed": passed,
        "interpretation": {
            "status": (
                "REVISED_DRIFT_CAPACITY_GATE_PASSED_TARGET_JOIN_REVIEW_REQUIRED"
                if passed
                else "REVISED_DRIFT_CAPACITY_GATE_FAILED_BRANCH_CLOSED"
            ),
            "what_is_proven": (
                "THE_FROZEN_REVISED_DRIFT_METHOD_HAS_SUFFICIENT_PRE_TARGET_JOIN_CAPACITY"
                if passed
                else "THE_FROZEN_REVISED_DRIFT_METHOD_DOES_NOT_MEET_PRE_TARGET_JOIN_CAPACITY"
            ),
            "what_is_not_proven": "NO_TARGET_PREDICTABILITY_MODEL_ACCURACY_UTILITY_PROFITABILITY_OR_TRADING_APPROVAL",
            "next_action": (
                "REVIEW_REVISED_DRIFT_CAPACITY_BEFORE_ANY_TARGET_JOIN"
                if passed
                else "CLOSE_REVISED_REGIME_ADAPTIVE_BRANCH_WITHOUT_ANOTHER_DRIFT_REDESIGN"
            ),
        },
    }


def _drift_at(
    timestamp: datetime,
    history: Mapping[str, Any] | None,
    reference: Mapping[str, Any] | None,
    *,
    drift_rules: Mapping[str, Any],
    evaluate: bool,
) -> dict[str, Any]:
    base = {
        "method_id": str(drift_rules["method_id"]),
        "session": str(reference["session"]) if reference else None,
        "reference_rows": int(reference["fit_rows"]) if reference else 0,
    }
    if not evaluate:
        return {**base, "state": "REFERENCE_OR_NOT_EVALUATED", "rows": 0, "maximum_psi": None}
    times: Sequence[datetime] = history["times"] if history else ()
    window = timedelta(hours=int(drift_rules["maximum_current_age_hours"]))
    start = bisect_left(times, timestamp - window)
    end = bisect_left(times, timestamp)
    current_rows = end - start
    minimum_current = int(drift_rules["minimum_current_observations"])
    if reference is None or not bool(reference["capacity_supported"]):
        return {
            **base,
            "state": "CAPACITY_UNKNOWN",
            "rows": current_rows,
            "maximum_psi": None,
            "capacity_reason": "REFERENCE_BELOW_MINIMUM_OR_FEATURE_MISSING",
        }
    if current_rows < minimum_current:
        return {
            **base,
            "state": "CAPACITY_UNKNOWN",
            "rows": current_rows,
            "maximum_psi": None,
            "capacity_reason": "CURRENT_BELOW_MINIMUM",
        }
    missing_prefix = history["missing_prefix"]
    if int(missing_prefix[end] - missing_prefix[start]):
        return {
            **base,
            "state": "CAPACITY_UNKNOWN",
            "rows": current_rows,
            "maximum_psi": None,
            "capacity_reason": "REQUIRED_FEATURE_MISSING_IN_CURRENT_WINDOW",
        }
    pseudocount = float(drift_rules["smoothing"]["pseudocount_per_bin"])
    by_feature: dict[str, float] = {}
    for name in drift_rules["features"]:
        feature_reference = reference["features"][str(name)]
        prefix = history["count_prefix_by_feature"][str(name)]
        current_counts = (prefix[end] - prefix[start]).astype(np.float64)
        fit_counts = np.asarray(feature_reference["fit_counts"], dtype=np.float64)
        current_proportions = (current_counts + pseudocount) / (
            current_counts.sum() + pseudocount * len(current_counts)
        )
        fit_proportions = (fit_counts + pseudocount) / (
            fit_counts.sum() + pseudocount * len(fit_counts)
        )
        by_feature[str(name)] = _round(
            np.sum(
                (current_proportions - fit_proportions)
                * np.log(current_proportions / fit_proportions)
            )
        )
    maximum = max(by_feature.values())
    warning = float(drift_rules["warning_threshold"])
    block = float(drift_rules["block_threshold"])
    state = "BLOCK" if maximum > block else "WARNING" if maximum > warning else "OK"
    return {
        **base,
        "state": state,
        "rows": current_rows,
        "maximum_psi": maximum,
        "psi_by_feature": by_feature,
    }


def _snapshot_index(
    snapshots: Sequence[Mapping[str, Any]],
) -> dict[str, Mapping[str, Any]]:
    result: dict[str, Mapping[str, Any]] = {}
    for row in snapshots:
        if row.get("record_type") != "MODEL_FEATURE_SNAPSHOT":
            raise ValueError("unexpected revised drift feature snapshot type")
        timestamp = _timestamp_key(row["feature_checkpoint_time"])
        if timestamp in result:
            raise ValueError("duplicate revised drift feature snapshot")
        result[timestamp] = row
    if not result:
        raise ValueError("revised drift adapter needs feature snapshots")
    return result


def _evaluation_histories(
    snapshots: Sequence[Mapping[str, Any]],
    references: Sequence[Mapping[str, Any]],
    *,
    drift_rules: Mapping[str, Any],
) -> dict[tuple[str, int, str], dict[str, Any]]:
    """Precompute rolling bin counts so identical windows are not rescanned."""

    grouped: dict[str, list[tuple[datetime, Mapping[str, Any]]]] = defaultdict(list)
    allowed = {str(value) for value in drift_rules["session_buckets"]}
    for row in snapshots:
        session = session_bucket(row)
        if session not in allowed:
            raise ValueError(f"unsupported revised drift session: {session}")
        grouped[session].append(
            (datetime.fromisoformat(_timestamp_key(row["feature_checkpoint_time"])), row)
        )
    ordered: dict[str, tuple[list[datetime], list[Mapping[str, Any]]]] = {}
    for session, values in grouped.items():
        values.sort(key=lambda item: item[0])
        ordered[session] = (
            [item[0] for item in values],
            [item[1] for item in values],
        )
    result: dict[tuple[str, int, str], dict[str, Any]] = {}
    for reference in references:
        session = str(reference["session"])
        times, rows = ordered.get(session, ([], []))
        missing = np.asarray(
            [
                int(_missing_feature_count([row], drift_rules["features"]) > 0)
                for row in rows
            ],
            dtype=np.int64,
        )
        missing_prefix = np.concatenate(
            (np.zeros(1, dtype=np.int64), np.cumsum(missing))
        )
        prefixes: dict[str, np.ndarray] = {}
        if bool(reference["capacity_supported"]):
            for name in drift_rules["features"]:
                edges = np.asarray(
                    reference["features"][str(name)]["quintile_edges"],
                    dtype=np.float64,
                )
                bins = np.digitize(_values(rows, str(name)), edges)
                indicators = np.eye(5, dtype=np.int64)[bins]
                prefixes[str(name)] = np.vstack(
                    (np.zeros((1, 5), dtype=np.int64), np.cumsum(indicators, axis=0))
                )
        key = (
            str(reference["fold"]),
            int(reference["horizon_minutes"]),
            session,
        )
        result[key] = {
            "times": times,
            "missing_prefix": missing_prefix,
            "count_prefix_by_feature": prefixes,
        }
    return result


def _reference_keys(
    annotations: Sequence[Mapping[str, Any]], drift_rules: Mapping[str, Any]
) -> list[tuple[str, int, str]]:
    groups = sorted({(str(row["fold"]), int(row["horizon_minutes"])) for row in annotations})
    return [
        (fold, horizon, str(session))
        for fold, horizon in groups
        for session in drift_rules["session_buckets"]
    ]


def _combined_features(row: Mapping[str, Any]) -> dict[str, Any]:
    context = row.get("context_features")
    microstructure = row.get("microstructure_features")
    if not isinstance(context, Mapping) or not isinstance(microstructure, Mapping):
        raise ValueError("revised drift snapshot is missing feature mappings")
    combined = dict(context)
    combined.update(microstructure)
    return combined


def _missing_feature_count(
    rows: Sequence[Mapping[str, Any]], features: Sequence[str]
) -> int:
    missing = 0
    for row in rows:
        combined = _combined_features(row)
        if any(
            name not in combined or not np.isfinite(float(combined[name]))
            for name in features
        ):
            missing += 1
    return missing


def _values(rows: Sequence[Mapping[str, Any]], name: str) -> np.ndarray:
    values = np.asarray([float(_combined_features(row)[name]) for row in rows], dtype=np.float64)
    if not len(values) or not np.all(np.isfinite(values)):
        raise ValueError(f"non-finite or empty revised drift feature: {name}")
    return values


def _cell_key(row: Mapping[str, Any]) -> str:
    return f"{row['fold']}|{row['horizon_minutes']}m|{row['role']}|{row['session_regime']}"


def _distribution(values: Sequence[float | int]) -> dict[str, Any]:
    if not values:
        return {"count": 0, "minimum": None, "median": None, "p90": None, "maximum": None}
    array = np.asarray(values, dtype=np.float64)
    return {
        "count": len(values),
        "minimum": _round(np.min(array)),
        "median": _round(np.median(array)),
        "p90": _round(np.quantile(array, 0.90)),
        "maximum": _round(np.max(array)),
    }


def _timestamp_key(value: object) -> str:
    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("revised drift timestamp must include a UTC offset")
    return parsed.isoformat()


def _round(value: float | np.floating[Any]) -> float:
    return round(float(value), 12)
