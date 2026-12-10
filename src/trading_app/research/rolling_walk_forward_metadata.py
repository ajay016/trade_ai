"""Build weekly fold metadata while target and outcome values remain sealed."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.research.regime_adaptive_dataset import (
    SUPPORT_FEATURES,
    regime_id,
    session_bucket,
)
from trading_app.research.revised_regime_drift_adapter import apply_revised_drift


def assign_weekly_role(
    timestamp: datetime,
    *,
    horizon_minutes: int,
    fold: Mapping[str, Any],
    purge_minutes: int,
    embargo_minutes: int,
) -> tuple[str, str]:
    """Assign one row with purge before and embargo after fold boundaries."""

    observed = _aware(timestamp)
    purge = timedelta(minutes=purge_minutes)
    embargo = timedelta(minutes=embargo_minutes)
    horizon = timedelta(minutes=horizon_minutes)
    fit_start, fit_end = (_parse(value) for value in fold["fit"])
    calibration_start, calibration_end = (
        _parse(value) for value in fold["calibration"]
    )
    validation_start, validation_end = (
        _parse(value) for value in fold["validation"]
    )
    if fit_start <= observed < fit_end:
        if observed >= fit_end - purge:
            return "PURGED", "PURGE_BEFORE_CALIBRATION"
        return "FIT", "FIT"
    if calibration_start <= observed < calibration_end:
        if observed < calibration_start + embargo:
            return "PURGED", "EMBARGO_AFTER_FIT"
        if observed >= calibration_end - purge:
            return "PURGED", "PURGE_BEFORE_VALIDATION"
        return "CALIBRATION", "CALIBRATION"
    if validation_start <= observed < validation_end:
        if observed < validation_start + embargo:
            return "PURGED", "EMBARGO_AFTER_CALIBRATION"
        if observed >= validation_end - horizon:
            return "PURGED", "TARGET_MUST_FINISH_BEFORE_VALIDATION_END"
        return "VALIDATION", "VALIDATION"
    return "EXCLUDED", "OUTSIDE_FOLD"


def build_weekly_metadata(
    snapshots: Sequence[Mapping[str, Any]],
    coverage_rows: Sequence[Mapping[str, Any]],
    *,
    chronology: Mapping[str, Any],
    information_and_support: Mapping[str, Any],
    drift_rules: Mapping[str, Any],
    forecast_contract: Mapping[str, Any],
    metadata_gates: Mapping[str, Any],
    evidence_audit_id: str,
    evidence_manifest_sha256: str,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Create all fold annotations and enforce the target-join row gate."""

    if not snapshots:
        raise ValueError("weekly metadata needs feature snapshots")
    snapshot_times = [_parse(str(row["feature_checkpoint_time"])) for row in snapshots]
    if snapshot_times != sorted(snapshot_times) or len(snapshot_times) != len(set(snapshot_times)):
        raise ValueError("weekly feature snapshots must be unique and chronological")
    coverage = _coverage_index(coverage_rows)
    snapshot_keys = {timestamp.isoformat() for timestamp in snapshot_times}
    if set(coverage) != snapshot_keys:
        raise ValueError("weekly event coverage does not match feature checkpoints")

    purge = int(chronology["purge_minutes_before_calibration_and_validation"])
    embargo = int(
        chronology["embargo_minutes_after_calibration_and_validation_boundaries"]
    )
    minimum_regime = int(
        information_and_support["minimum_unique_fit_checkpoints_per_regime"]
    )
    annotations: list[dict[str, Any]] = []
    support_references: list[dict[str, Any]] = []
    for fold in chronology["folds"]:
        for horizon in forecast_contract["horizons_minutes"]:
            roles = [
                assign_weekly_role(
                    timestamp,
                    horizon_minutes=int(horizon),
                    fold=fold,
                    purge_minutes=purge,
                    embargo_minutes=embargo,
                )
                for timestamp in snapshot_times
            ]
            reference = _build_support_reference(
                snapshots,
                roles,
                fold_name=str(fold["fold"]),
                horizon_minutes=int(horizon),
                minimum_regime_rows=minimum_regime,
            )
            support_references.append(reference)
            annotations.extend(
                _base_annotations(
                    snapshots,
                    roles,
                    coverage,
                    reference=reference,
                    fold_name=str(fold["fold"]),
                    horizon_minutes=int(horizon),
                    evidence_audit_id=evidence_audit_id,
                    evidence_manifest_sha256=evidence_manifest_sha256,
                )
            )

    revised, drift_references = apply_revised_drift(
        annotations,
        snapshots,
        drift_rules=drift_rules,
    )
    references = {
        "fold_support_references": support_references,
        "session_drift_references": drift_references,
    }
    report = summarize_weekly_metadata(
        revised,
        support_references,
        drift_references,
        metadata_gates=metadata_gates,
    )
    return revised, references, report


def summarize_weekly_metadata(
    rows: Sequence[Mapping[str, Any]],
    support_references: Sequence[Mapping[str, Any]],
    drift_references: Sequence[Mapping[str, Any]],
    *,
    metadata_gates: Mapping[str, Any],
) -> dict[str, Any]:
    """Report every weekly role/session count before target access."""

    in_scope = [
        row for row in rows if row["role"] in {"FIT", "CALIBRATION", "VALIDATION"}
    ]
    grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    session_grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in in_scope:
        key = f"{row['fold']}|{row['horizon_minutes']}m|{row['role']}"
        grouped[key].append(row)
        session_key = f"{key}|{row['session_regime']}"
        session_grouped[session_key].append(row)

    minimum = {
        "FIT": int(metadata_gates["minimum_eligible_fit_rows_per_fold_horizon"]),
        "CALIBRATION": int(
            metadata_gates["minimum_eligible_calibration_rows_per_fold_horizon"]
        ),
        "VALIDATION": int(
            metadata_gates["minimum_eligible_validation_rows_per_fold_horizon"]
        ),
    }
    fold_horizons = sorted(
        {f"{row['fold']}|{row['horizon_minutes']}m" for row in in_scope}
    )
    failures: list[dict[str, Any]] = []
    by_fold_horizon_role: dict[str, Any] = {}
    for fold_horizon in fold_horizons:
        by_fold_horizon_role[fold_horizon] = {}
        for role in ("FIT", "CALIBRATION", "VALIDATION"):
            selected = grouped.get(f"{fold_horizon}|{role}", [])
            eligible = sum(bool(row["model_row_eligible"]) for row in selected)
            by_fold_horizon_role[fold_horizon][role] = {
                "rows": len(selected),
                "eligible_rows": eligible,
                "required_eligible_rows": minimum[role],
                "passed": eligible >= minimum[role],
                "eligibility_reasons": dict(
                    sorted(Counter(str(row["eligibility_reason"]) for row in selected).items())
                ),
                "drift_states": dict(
                    sorted(Counter(str(row["drift"]["state"]) for row in selected).items())
                ),
            }
            if eligible < minimum[role]:
                failures.append(
                    {
                        "fold_horizon": fold_horizon,
                        "role": role,
                        "eligible_rows": eligible,
                        "required_eligible_rows": minimum[role],
                    }
                )
    by_session = {
        key: {
            "rows": len(selected),
            "eligible_rows": sum(bool(row["model_row_eligible"]) for row in selected),
            "eligibility_reasons": dict(
                sorted(Counter(str(row["eligibility_reason"]) for row in selected).items())
            ),
            "drift_states": dict(
                sorted(Counter(str(row["drift"]["state"]) for row in selected).items())
            ),
        }
        for key, selected in sorted(session_grouped.items())
    }
    passed = not failures
    return {
        "annotation_rows": len(rows),
        "in_scope_rows": len(in_scope),
        "role_counts": dict(sorted(Counter(str(row["role"]) for row in rows).items())),
        "eligible_by_role": {
            role: sum(
                bool(row["model_row_eligible"]) and row["role"] == role for row in rows
            )
            for role in ("FIT", "CALIBRATION", "VALIDATION")
        },
        "eligibility_reasons": dict(
            sorted(Counter(str(row["eligibility_reason"]) for row in rows).items())
        ),
        "drift_states": dict(
            sorted(Counter(str(row["drift"]["state"]) for row in rows).items())
        ),
        "support_reference_cells": len(support_references),
        "supported_fine_regimes": sum(
            sum(bool(regime["supported"]) for regime in item["regimes"].values())
            for item in support_references
        ),
        "drift_reference_cells": len(drift_references),
        "supported_drift_reference_cells": sum(
            bool(item["capacity_supported"]) for item in drift_references
        ),
        "by_fold_horizon_role": by_fold_horizon_role,
        "by_fold_horizon_role_session": by_session,
        "minimum_eligible_rows": minimum,
        "metadata_gate_failures": failures,
        "metadata_gate_passed": passed,
        "interpretation": {
            "status": (
                "WEEKLY_ROLLING_METADATA_GATE_PASSED_TARGET_PROTOCOL_MAY_BE_LOCKED"
                if passed
                else "WEEKLY_ROLLING_METADATA_GATE_FAILED_BRANCH_CLOSED"
            ),
            "what_is_proven": (
                "ALL_WEEKLY_FOLDS_HAVE_PREDECLARED_PRE_TARGET_CAPACITY"
                if passed
                else "ONE_OR_MORE_WEEKLY_FOLDS_LACK_PREDECLARED_PRE_TARGET_CAPACITY"
            ),
            "what_is_not_proven": "NO_TARGET_PREDICTABILITY_MODEL_ACCURACY_UTILITY_PROFITABILITY_OR_TRADING_APPROVAL",
            "next_action": (
                "REVIEW_METADATA_THEN_LOCK_WEEKLY_TARGET_JOIN_AND_TRAINING_PROTOCOL"
                if passed
                else "CLOSE_WEEKLY_ROLLING_BRANCH_BEFORE_TARGET_JOIN"
            ),
        },
    }


def _build_support_reference(
    snapshots: Sequence[Mapping[str, Any]],
    roles: Sequence[tuple[str, str]],
    *,
    fold_name: str,
    horizon_minutes: int,
    minimum_regime_rows: int,
) -> dict[str, Any]:
    fit = [row for row, (role, _) in zip(snapshots, roles, strict=True) if role == "FIT"]
    if not fit:
        raise ValueError(f"{fold_name}|{horizon_minutes}m has no weekly FIT rows")
    volatility = _values(fit, "h1_range_ticks")
    efficiency = _values(fit, "h1_efficiency_ratio")
    volatility_tertiles = tuple(float(item) for item in np.quantile(volatility, (1 / 3, 2 / 3)))
    efficiency_tertiles = tuple(float(item) for item in np.quantile(efficiency, (1 / 3, 2 / 3)))
    grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in fit:
        grouped[
            regime_id(
                row,
                volatility_tertiles=volatility_tertiles,
                efficiency_tertiles=efficiency_tertiles,
            )
        ].append(row)
    regimes: dict[str, Any] = {}
    for identifier, selected in sorted(grouped.items()):
        regimes[identifier] = {
            "fit_unique_checkpoints": len(selected),
            "supported": len(selected) >= minimum_regime_rows,
            "feature_support": {
                feature: {
                    "p01": _round(np.quantile(_values(selected, feature), 0.01)),
                    "p99": _round(np.quantile(_values(selected, feature), 0.99)),
                }
                for feature in SUPPORT_FEATURES
            },
        }
    return {
        "fold": fold_name,
        "horizon_minutes": horizon_minutes,
        "fit_unique_checkpoints": len(fit),
        "volatility_tertiles": [_round(item) for item in volatility_tertiles],
        "efficiency_tertiles": [_round(item) for item in efficiency_tertiles],
        "minimum_fit_checkpoints_per_regime": minimum_regime_rows,
        "regimes": regimes,
    }


def _base_annotations(
    snapshots: Sequence[Mapping[str, Any]],
    roles: Sequence[tuple[str, str]],
    coverage: Mapping[str, Mapping[str, Any]],
    *,
    reference: Mapping[str, Any],
    fold_name: str,
    horizon_minutes: int,
    evidence_audit_id: str,
    evidence_manifest_sha256: str,
) -> list[dict[str, Any]]:
    volatility_tertiles = tuple(float(item) for item in reference["volatility_tertiles"])
    efficiency_tertiles = tuple(float(item) for item in reference["efficiency_tertiles"])
    result: list[dict[str, Any]] = []
    for snapshot, (role, role_detail) in zip(snapshots, roles, strict=True):
        timestamp = _parse(str(snapshot["feature_checkpoint_time"])).isoformat()
        identifier = regime_id(
            snapshot,
            volatility_tertiles=volatility_tertiles,
            efficiency_tertiles=efficiency_tertiles,
        )
        regime_reference = reference["regimes"].get(identifier)
        supported = bool(regime_reference and regime_reference["supported"])
        outside = _outside_support(snapshot, regime_reference)
        event = _event_context(
            coverage[timestamp],
            evidence_audit_id=evidence_audit_id,
            evidence_manifest_sha256=evidence_manifest_sha256,
        )
        result.append(
            {
                "schema_version": 1,
                "source": "xauusd_weekly_rolling_metadata_annotation",
                "record_type": "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION",
                "feature_checkpoint_time": timestamp,
                "fold": fold_name,
                "horizon_minutes": horizon_minutes,
                "role": role,
                "chronology_detail": role_detail,
                "session_regime": session_bucket(snapshot),
                "regime_id": identifier,
                "regime_fit_unique_checkpoints": (
                    int(regime_reference["fit_unique_checkpoints"])
                    if regime_reference else 0
                ),
                "regime_supported": supported,
                "outside_support_features": outside,
                "event_context": event,
                "drift": {
                    "state": "REFERENCE_OR_NOT_EVALUATED",
                    "rows": 0,
                    "maximum_psi": None,
                },
                "model_row_eligible": False,
                "eligibility_reason": role,
            }
        )
    return result


def _event_context(
    row: Mapping[str, Any], *, evidence_audit_id: str, evidence_manifest_sha256: str
) -> dict[str, Any]:
    state = str(row["strict_asof_coverage"])
    reason = str(row["eligibility_reason"])
    regime = row.get("event_regime")
    active_ids = [str(item) for item in row.get("active_event_ids", ())]
    if state == "UNKNOWN":
        if reason != "NO_TRADE_EVENT_CONTEXT_UNKNOWN" or regime is not None:
            raise ValueError("weekly unknown event coverage is inconsistent")
        coverage = "UNKNOWN"
        blocks = True
        normalized_regime = None
    elif state == "KNOWN" and reason == "STRICT_ASOF_NORMAL":
        if regime != "NORMAL" or active_ids:
            raise ValueError("weekly normal event coverage is inconsistent")
        coverage = "KNOWN"
        blocks = False
        normalized_regime = "NORMAL"
    elif state == "KNOWN" and reason == "NO_TRADE_EVENT_LOCKOUT":
        if regime in {None, "NORMAL"} or not active_ids:
            raise ValueError("weekly lockout event coverage is inconsistent")
        coverage = "KNOWN"
        blocks = True
        normalized_regime = str(regime)
    else:
        raise ValueError("unsupported weekly event coverage state")
    return {
        "coverage": coverage,
        "regime": normalized_regime,
        "blocks_new_entries": blocks,
        "active_event_ids": active_ids,
        "evidence_audit_id": evidence_audit_id,
        "evidence_manifest_sha256": evidence_manifest_sha256,
        "evidence_mode": "STRICT_ASOF",
    }


def _coverage_index(rows: Sequence[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    result: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        if row.get("record_type") != "HISTORICAL_EVENT_SCHEDULE_CHECKPOINT_COVERAGE":
            raise ValueError("unexpected weekly event coverage row type")
        timestamp = _parse(str(row["feature_checkpoint_time"])).isoformat()
        if timestamp in result:
            raise ValueError("duplicate weekly event coverage checkpoint")
        result[timestamp] = row
    return result


def _outside_support(
    snapshot: Mapping[str, Any], reference: Mapping[str, Any] | None
) -> list[str]:
    if not reference:
        return list(SUPPORT_FEATURES)
    features = _combined_features(snapshot)
    return sorted(
        name
        for name, limits in reference["feature_support"].items()
        if float(features[name]) < float(limits["p01"])
        or float(features[name]) > float(limits["p99"])
    )


def _combined_features(row: Mapping[str, Any]) -> dict[str, Any]:
    context = row.get("context_features")
    microstructure = row.get("microstructure_features")
    if not isinstance(context, Mapping) or not isinstance(microstructure, Mapping):
        raise ValueError("weekly feature snapshot is missing feature mappings")
    combined = dict(context)
    combined.update(microstructure)
    return combined


def _values(rows: Sequence[Mapping[str, Any]], name: str) -> np.ndarray:
    values = np.asarray([float(_combined_features(row)[name]) for row in rows])
    if not len(values) or not np.all(np.isfinite(values)):
        raise ValueError(f"non-finite or empty weekly feature: {name}")
    return values


def _parse(value: str) -> datetime:
    return _aware(datetime.fromisoformat(value))


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("weekly timestamp must include a UTC offset")
    return value


def _round(value: float | np.floating[Any]) -> float:
    return round(float(value), 12)
