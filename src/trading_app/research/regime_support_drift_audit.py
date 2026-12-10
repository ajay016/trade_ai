"""Outcome-free diagnostics for frozen regime support and PSI drift gates."""

from __future__ import annotations

from collections import Counter
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.research.regime_adaptive_dataset import SUPPORT_FEATURES

_ROLES = ("FIT", "CALIBRATION", "VALIDATION")
_EVALUATION_ROLES = {"CALIBRATION", "VALIDATION"}
_DRIFT_PASS_STATES = {"OK", "WARNING"}
_SAMPLE_CAPACITY_BINS = (10, 30, 100)


def audit_regime_support_and_drift(
    annotations: Sequence[Mapping[str, Any]],
    *,
    warning_threshold: float,
    block_threshold: float,
) -> dict[str, Any]:
    """Explain frozen gate attrition without changing rules or reading targets."""

    if not 0 < warning_threshold < block_threshold:
        raise ValueError("drift audit thresholds are invalid")
    in_fold = [row for row in annotations if str(row.get("role")) in _ROLES]
    if not in_fold:
        raise ValueError("drift audit needs in-fold annotations")
    _validate_rows(in_fold)

    by_role = {
        role: _scope(
            [row for row in in_fold if row["role"] == role],
            warning_threshold=warning_threshold,
            block_threshold=block_threshold,
        )
        for role in _ROLES
    }
    groups = sorted(
        {(str(row["fold"]), int(row["horizon_minutes"])) for row in in_fold}
    )
    by_group_role = {
        f"{fold}|{horizon}m": {
            role: _scope(
                [
                    row
                    for row in in_fold
                    if str(row["fold"]) == fold
                    and int(row["horizon_minutes"]) == horizon
                    and str(row["role"]) == role
                ],
                warning_threshold=warning_threshold,
                block_threshold=block_threshold,
            )
            for role in _ROLES
        }
        for fold, horizon in groups
    }
    evaluation = [row for row in in_fold if row["role"] in _EVALUATION_ROLES]
    evaluation_summary = _scope(
        evaluation,
        warning_threshold=warning_threshold,
        block_threshold=block_threshold,
    )
    status, next_action = _interpret(evaluation_summary)
    return {
        "in_fold_annotation_rows": len(in_fold),
        "evaluation_annotation_rows": len(evaluation),
        "frozen_thresholds": {
            "warning_psi": warning_threshold,
            "block_psi": block_threshold,
            "row_support": "FIT_REGIME_P01_TO_P99",
            "drift_window": "PREVIOUS_24_HOURS_AVAILABLE_BEFORE_CHECKPOINT",
        },
        "evaluation": evaluation_summary,
        "by_role": by_role,
        "by_group_role": by_group_role,
        "interpretation": {
            "status": status,
            "what_is_proven": (
                "FROZEN_SUPPORT_AND_DRIFT_GATE_ATTRITION_IS_MEASURED_"
                "WITHOUT_TARGETS_OR_RETUNING"
            ),
            "what_is_not_proven": (
                "NO_ALTERNATIVE_THRESHOLD_MODEL_PREDICTABILITY_PROFITABILITY_"
                "OR_TRADING_APPROVAL"
            ),
            "next_action": next_action,
        },
    }


def _scope(
    rows: Sequence[Mapping[str, Any]],
    *,
    warning_threshold: float,
    block_threshold: float,
) -> dict[str, Any]:
    reasons = Counter(str(row["eligibility_reason"]) for row in rows)
    event_pass = [row for row in rows if _event_pass(row)]
    regime_pass = [row for row in rows if bool(row["regime_supported"])]
    support_pass = [row for row in rows if _support_pass(row)]
    drift_pass = [row for row in rows if _drift_pass(row)]
    event_support = [row for row in rows if _event_pass(row) and _support_pass(row)]
    event_drift = [row for row in rows if _event_pass(row) and _drift_pass(row)]
    combined = [
        row
        for row in rows
        if _event_pass(row) and _support_pass(row) and _drift_pass(row)
    ]
    outside_counts = Counter()
    outside_feature_number = Counter()
    unsupported_regime = 0
    for row in rows:
        outside = tuple(str(item) for item in row["outside_support_features"])
        outside_feature_number[str(len(outside))] += 1
        outside_counts.update(outside)
        unsupported_regime += not bool(row["regime_supported"])

    drift_states = Counter(str(row["drift"]["state"]) for row in rows)
    unknown_drift = [row for row in rows if row["drift"]["state"] == "UNKNOWN"]
    evaluated_drift = [
        row
        for row in rows
        if row["drift"]["state"] not in {"REFERENCE_OR_NOT_EVALUATED", "UNKNOWN"}
    ]
    drift_rows = [int(row["drift"]["rows"]) for row in evaluated_drift]
    maximum_psi = [float(row["drift"]["maximum_psi"]) for row in evaluated_drift]
    over_warning = Counter()
    over_block = Counter()
    maximum_driver = Counter()
    for row in evaluated_drift:
        values = {
            str(key): float(value)
            for key, value in row["drift"].get("psi_by_feature", {}).items()
        }
        if not values:
            raise ValueError("evaluated drift row lacks feature PSI values")
        over_warning.update(name for name, value in values.items() if value > warning_threshold)
        over_block.update(name for name, value in values.items() if value > block_threshold)
        peak = max(values.values())
        maximum_driver.update(name for name, value in values.items() if value == peak)

    return {
        "rows": len(rows),
        "unique_checkpoints": len({str(row["feature_checkpoint_time"]) for row in rows}),
        "current_eligibility_reasons": dict(sorted(reasons.items())),
        "gate_survival": {
            "event_normal_only": len(event_pass),
            "regime_supported_only": len(regime_pass),
            "row_support_only": len(support_pass),
            "drift_only": len(drift_pass),
            "event_and_support": len(event_support),
            "event_and_drift": len(event_drift),
            "all_frozen_gates": len(combined),
        },
        "support": {
            "unsupported_regime_rows": unsupported_regime,
            "outside_feature_counts": {
                feature: outside_counts[feature] for feature in SUPPORT_FEATURES
            },
            "outside_feature_number_per_row": dict(
                sorted(outside_feature_number.items(), key=lambda item: int(item[0]))
            ),
        },
        "drift": {
            "states": dict(sorted(drift_states.items())),
            "unknown_breakdown": {
                "unsupported_regime": sum(
                    not bool(row["regime_supported"]) for row in unknown_drift
                ),
                "supported_regime_without_prior_rows": sum(
                    bool(row["regime_supported"]) for row in unknown_drift
                ),
            },
            "evaluated_rows": len(evaluated_drift),
            "prior_window_rows": _distribution(drift_rows),
            "prior_window_capacity": {
                f"below_{limit}": sum(value < limit for value in drift_rows)
                for limit in _SAMPLE_CAPACITY_BINS
            },
            "maximum_psi": _distribution(maximum_psi),
            "feature_over_warning_counts": {
                feature: over_warning[feature] for feature in SUPPORT_FEATURES
            },
            "feature_over_block_counts": {
                feature: over_block[feature] for feature in SUPPORT_FEATURES
            },
            "maximum_psi_driver_counts": {
                feature: maximum_driver[feature] for feature in SUPPORT_FEATURES
            },
        },
    }


def _validate_rows(rows: Sequence[Mapping[str, Any]]) -> None:
    for row in rows:
        if row.get("record_type") != "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION":
            raise ValueError("unexpected regime support/drift annotation type")
        if not isinstance(row.get("event_context"), Mapping):
            raise ValueError("annotation lacks event context")
        if not isinstance(row.get("drift"), Mapping):
            raise ValueError("annotation lacks drift state")
        if not isinstance(row.get("outside_support_features"), list):
            raise ValueError("annotation lacks outside-support fields")
        unknown_features = set(row["outside_support_features"]) - set(SUPPORT_FEATURES)
        if unknown_features:
            raise ValueError(f"unknown support features: {sorted(unknown_features)}")


def _event_pass(row: Mapping[str, Any]) -> bool:
    event = row["event_context"]
    return event["coverage"] == "KNOWN" and event["regime"] == "NORMAL"


def _support_pass(row: Mapping[str, Any]) -> bool:
    return bool(row["regime_supported"]) and not row["outside_support_features"]


def _drift_pass(row: Mapping[str, Any]) -> bool:
    state = str(row["drift"]["state"])
    if row["role"] == "FIT":
        return state == "REFERENCE_OR_NOT_EVALUATED"
    return state in _DRIFT_PASS_STATES


def _distribution(values: Sequence[int | float]) -> dict[str, int | float | None]:
    if not values:
        return {
            "count": 0,
            "minimum": None,
            "p10": None,
            "p25": None,
            "median": None,
            "p75": None,
            "p90": None,
            "maximum": None,
        }
    data = np.asarray(values, dtype=np.float64)
    return {
        "count": len(values),
        "minimum": _number(np.min(data)),
        "p10": _number(np.quantile(data, 0.10)),
        "p25": _number(np.quantile(data, 0.25)),
        "median": _number(np.quantile(data, 0.50)),
        "p75": _number(np.quantile(data, 0.75)),
        "p90": _number(np.quantile(data, 0.90)),
        "maximum": _number(np.max(data)),
    }


def _number(value: float) -> int | float:
    rounded = round(float(value), 12)
    return int(rounded) if rounded.is_integer() else rounded


def _interpret(evaluation: Mapping[str, Any]) -> tuple[str, str]:
    survival = evaluation["gate_survival"]
    if int(survival["all_frozen_gates"]) > 0:
        return (
            "EVALUATION_ROWS_SURVIVE_FROZEN_SUPPORT_AND_DRIFT_GATES",
            "RECONCILE_WITH_CANONICAL_ADAPTER_STATUS_BEFORE_TARGET_ACCESS",
        )
    support = int(survival["event_and_support"])
    drift = int(survival["event_and_drift"])
    if support > 0 and drift > 0:
        return (
            "BLOCKED_SUPPORT_AND_DRIFT_PASS_SEPARATELY_WITH_ZERO_OVERLAP",
            "REVIEW_GATE_INTERACTION_AND_SAMPLE_CAPACITY_BEFORE_NEW_PROTOCOL",
        )
    if drift == 0:
        return (
            "BLOCKED_DRIFT_GATE_HAS_ZERO_EVENT_NORMAL_EVALUATION_SURVIVORS",
            "REVIEW_PSI_SAMPLE_CAPACITY_AND_FEATURE_DRIVERS_BEFORE_NEW_PROTOCOL",
        )
    return (
        "BLOCKED_SUPPORT_GATE_HAS_ZERO_EVENT_NORMAL_EVALUATION_SURVIVORS",
        "REVIEW_SUPPORT_FEATURE_FAILURES_BEFORE_NEW_PROTOCOL",
    )
