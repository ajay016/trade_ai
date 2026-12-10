"""Quality and point-in-time coverage audit for dynamic XAUUSD targets."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Mapping, Sequence

import numpy as np


@dataclass(frozen=True, slots=True)
class DynamicTargetQualityConfig:
    expected_probe_ids: tuple[str, ...]
    maximum_acceptable_stop_rate: float = 0.75
    maximum_acceptable_missing_path_rate: float = 0.25
    maximum_acceptable_group_missing_path_rate: float = 0.50
    minimum_microstructure_ok_coverage: float = 0.95
    maximum_same_minute_ambiguity_rate: float = 0.05

    def __post_init__(self) -> None:
        if not self.expected_probe_ids or len(self.expected_probe_ids) != len(
            set(self.expected_probe_ids)
        ):
            raise ValueError("expected risk probe IDs must be nonempty and unique")
        rates = (
            self.maximum_acceptable_stop_rate,
            self.maximum_acceptable_missing_path_rate,
            self.maximum_acceptable_group_missing_path_rate,
            self.minimum_microstructure_ok_coverage,
            self.maximum_same_minute_ambiguity_rate,
        )
        if any(not 0 <= value <= 1 for value in rates):
            raise ValueError("dynamic target quality thresholds must be within [0, 1]")


def audit_dynamic_target_quality(
    *,
    feature_rows: Iterable[Mapping[str, Any]],
    entry_rows: Iterable[Mapping[str, Any]],
    continuation_rows: Iterable[Mapping[str, Any]],
    microstructure_quality: Mapping[str, str],
    config: DynamicTargetQualityConfig,
) -> dict[str, Any]:
    """Audit joins, distributions, risk geometry, and feature coverage.

    The audit observes development labels but never converts them into a
    trading action or selects a risk probe. All thresholds are diagnostic gates
    declared before reading the supplied rows.
    """

    features = _load_features(feature_rows)
    entry_state = _audit_entries(entry_rows, features=features, config=config)
    continuation_state = _audit_continuations(
        continuation_rows,
        features=features,
        entry_metadata=entry_state["entry_metadata"],
    )
    entry_checkpoints = entry_state["entry_checkpoints"]
    continuation_checkpoints = continuation_state["feature_checkpoints"]
    missing_path = _missing_path_report(features, entry_checkpoints)
    micro_coverage = {
        "all_quality_ok_context_checkpoints": _coverage(
            set(features), microstructure_quality
        ),
        "entry_feature_checkpoints": _coverage(
            entry_checkpoints, microstructure_quality
        ),
        "continuation_feature_checkpoints": _coverage(
            continuation_checkpoints, microstructure_quality
        ),
    }

    side_probe = _finalize_entry_groups(entry_state["side_probe"])
    monthly = _finalize_entry_groups(entry_state["monthly"])
    sessions = _finalize_entry_groups(entry_state["sessions"])
    continuation = _finalize_continuation_groups(continuation_state["groups"])
    stop_rates = [value["hard_stop_rate"] for value in side_probe.values()]
    # Every declared side/probe must satisfy the geometry gate. One acceptable
    # wide probe cannot hide another probe that still behaves like M1 noise.
    risk_too_narrow = bool(stop_rates) and any(
        rate > config.maximum_acceptable_stop_rate for rate in stop_rates
    )
    missing_rate = missing_path["overall"]["missing_path_fraction"]
    micro_ok = all(
        micro_coverage[name]["ok_fraction"]
        >= config.minimum_microstructure_ok_coverage
        for name in ("entry_feature_checkpoints", "continuation_feature_checkpoints")
    )
    total_probe_orders = sum(entry_state["probe_orders"].values())
    ambiguity_rate = _ratio(
        entry_state["probe_orders"]["SAME_MINUTE_AMBIGUOUS"], total_probe_orders
    )
    ambiguity_ok = ambiguity_rate <= config.maximum_same_minute_ambiguity_rate
    group_missing_rates = [
        value["missing_fraction"]
        for value in missing_path["by_month_and_session"].values()
    ]
    maximum_group_missing_rate = max(group_missing_rates, default=0.0)
    missing_ok = (
        missing_rate <= config.maximum_acceptable_missing_path_rate
        and maximum_group_missing_rate
        <= config.maximum_acceptable_group_missing_path_rate
    )

    if risk_too_narrow and not missing_ok:
        status = "RISK_PROBES_TOO_NARROW_AND_PATH_COVERAGE_SESSION_BIASED"
        next_action = "DECLARE_DURATION_AWARE_RISK_PROBES_AND_SESSION_ELIGIBILITY_RULE"
    elif risk_too_narrow:
        status = "CURRENT_RISK_PROBES_TOO_NARROW_FOR_240M_PATH"
        next_action = "DECLARE_DURATION_AWARE_WIDER_RISK_PROBES_BEFORE_MODEL_TRAINING"
    elif not micro_ok or not missing_ok or not ambiguity_ok:
        status = "TARGET_DATA_QUALITY_GATE_NOT_PASSED"
        next_action = "REPAIR_COVERAGE_OR_AMBIGUITY_BEFORE_MODEL_TRAINING"
    else:
        status = "TARGET_QUALITY_SUPPORTS_BASELINE_DESIGN"
        next_action = "DESIGN_SIMPLE_SIDE_SPECIFIC_ENTRY_AND_CONTINUATION_BASELINES"

    return {
        "schema_version": 1,
        "source": "xauusd_dynamic_target_quality_audit",
        "integrity": {
            "feature_rows": len(features),
            "entry_rows": entry_state["row_count"],
            "unique_entry_ids": len(entry_state["entry_metadata"]),
            "unique_entry_checkpoints": len(entry_checkpoints),
            "continuation_rows": continuation_state["row_count"],
            "unique_continuation_feature_checkpoints": len(
                continuation_checkpoints
            ),
            "all_entry_feature_references_resolved": True,
            "all_continuation_feature_references_resolved": True,
            "all_continuation_entry_references_resolved": True,
            "all_continuation_actions_unset": True,
            "all_fold_roles_match_entry": True,
        },
        "missing_path_bias": missing_path,
        "microstructure_coverage": micro_coverage,
        "entry_by_side_and_probe": side_probe,
        "entry_by_month_side_and_probe": monthly,
        "entry_by_session_side_and_probe": sessions,
        "entry_fold_counts": _nested_counters(entry_state["fold_counts"]),
        "continuation_by_month_side_and_probe": continuation,
        "continuation_fold_counts": _nested_counters(
            continuation_state["fold_counts"]
        ),
        "same_minute_probe_ambiguity": {
            "count": entry_state["probe_orders"]["SAME_MINUTE_AMBIGUOUS"],
            "total": total_probe_orders,
            "fraction": _round(ambiguity_rate),
            "maximum_allowed": config.maximum_same_minute_ambiguity_rate,
            "gate_passed": ambiguity_ok,
        },
        "diagnostic_gates": {
            "risk_probe_stop_rate_gate_passed": not risk_too_narrow,
            "missing_path_gate_passed": missing_ok,
            "maximum_group_missing_path_fraction": _round(
                maximum_group_missing_rate
            ),
            "microstructure_coverage_gate_passed": micro_ok,
            "same_minute_ambiguity_gate_passed": ambiguity_ok,
        },
        "interpretation": {
            "status": status,
            "what_is_proven": "DEVELOPMENT_TARGET_GEOMETRY_AND_FEATURE_COVERAGE_AUDITED",
            "what_is_not_proven": "NO_PREDICTABILITY_PROFITABILITY_OR_TRADING_APPROVAL",
            "next_action": next_action,
        },
    }


def _load_features(
    rows: Iterable[Mapping[str, Any]],
) -> dict[str, Mapping[str, Any]]:
    result: dict[str, Mapping[str, Any]] = {}
    previous: str | None = None
    for row in rows:
        if row.get("record_type") != "FEATURE_SNAPSHOT":
            raise ValueError("dynamic target feature record type is invalid")
        checkpoint = str(row["feature_checkpoint_time"])
        if previous is not None and checkpoint <= previous:
            raise ValueError("dynamic target feature rows are not uniquely chronological")
        if row.get("quality_state") != "OK" or not isinstance(
            row.get("features"), Mapping
        ):
            raise ValueError("dynamic target feature snapshot is not quality-OK")
        result[checkpoint] = row
        previous = checkpoint
    if not result:
        raise ValueError("dynamic target audit has no feature rows")
    return result


def _audit_entries(
    rows: Iterable[Mapping[str, Any]],
    *,
    features: Mapping[str, Mapping[str, Any]],
    config: DynamicTargetQualityConfig,
) -> dict[str, Any]:
    entry_metadata: dict[str, dict[str, Any]] = {}
    combinations: dict[str, set[tuple[str, str]]] = defaultdict(set)
    entry_checkpoints: set[str] = set()
    side_probe: dict[str, _EntryBucket] = defaultdict(_EntryBucket)
    monthly: dict[str, _EntryBucket] = defaultdict(_EntryBucket)
    sessions: dict[str, _EntryBucket] = defaultdict(_EntryBucket)
    fold_counts: dict[str, Counter[str]] = defaultdict(Counter)
    probe_orders: Counter[str] = Counter()
    count = 0
    for row in rows:
        if row.get("record_type") != "ENTRY_TARGET":
            raise ValueError("dynamic target entry record type is invalid")
        entry_id = str(row["entry_id"])
        if entry_id in entry_metadata:
            raise ValueError("duplicate dynamic target entry ID")
        checkpoint = str(row["entry_time"])
        if str(row.get("feature_checkpoint_time")) != checkpoint:
            raise ValueError("entry feature checkpoint differs from entry time")
        feature = features.get(checkpoint)
        if feature is None:
            raise ValueError("entry references a missing feature checkpoint")
        side = str(row["side"])
        probe = str(row["risk_boundary_probe_id"])
        if side not in {"LONG", "SHORT"} or probe not in config.expected_probe_ids:
            raise ValueError("entry side or risk probe is not declared")
        roles = _roles(row.get("fold_roles"))
        target = _target(row)
        metadata = {
            "entry_time": checkpoint,
            "side": side,
            "probe": probe,
            "maximum_horizon_minutes": int(
                row.get("maximum_horizon_minutes", 240)
            ),
            "fold_roles": roles,
        }
        entry_metadata[entry_id] = metadata
        combinations[checkpoint].add((side, probe))
        entry_checkpoints.add(checkpoint)
        month = checkpoint[:7]
        session = _session(feature["features"])
        _add_entry(side_probe[f"{side}|{probe}"], target)
        _add_entry(monthly[f"{month}|{side}|{probe}"], target)
        _add_entry(sessions[f"{session}|{side}|{probe}"], target)
        probe_orders[str(target["probe_order"])] += 1
        for fold, role in roles.items():
            fold_counts[fold][role] += 1
        count += 1
    expected = {
        (side, probe)
        for side in ("LONG", "SHORT")
        for probe in config.expected_probe_ids
    }
    if not combinations or any(value != expected for value in combinations.values()):
        raise ValueError("entry checkpoint is missing a declared side/probe combination")
    return {
        "row_count": count,
        "entry_metadata": entry_metadata,
        "entry_checkpoints": entry_checkpoints,
        "side_probe": side_probe,
        "monthly": monthly,
        "sessions": sessions,
        "fold_counts": fold_counts,
        "probe_orders": probe_orders,
    }


def _audit_continuations(
    rows: Iterable[Mapping[str, Any]],
    *,
    features: Mapping[str, Mapping[str, Any]],
    entry_metadata: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    seen: set[tuple[str, str]] = set()
    checkpoints: set[str] = set()
    groups: dict[str, _ContinuationBucket] = defaultdict(_ContinuationBucket)
    fold_counts: dict[str, Counter[str]] = defaultdict(Counter)
    count = 0
    for row in rows:
        if row.get("record_type") != "CONTINUATION_TARGET":
            raise ValueError("dynamic target continuation record type is invalid")
        entry_id = str(row["entry_id"])
        metadata = entry_metadata.get(entry_id)
        if metadata is None:
            raise ValueError("continuation references a missing entry ID")
        checkpoint = str(row["checkpoint_time"])
        if str(row.get("feature_checkpoint_time")) != checkpoint:
            raise ValueError("continuation feature checkpoint differs from checkpoint")
        if checkpoint not in features:
            raise ValueError("continuation references a missing feature checkpoint")
        key = (entry_id, checkpoint)
        if key in seen:
            raise ValueError("duplicate continuation entry/checkpoint row")
        seen.add(key)
        entry_time = str(row["entry_time"])
        if entry_time != metadata["entry_time"]:
            raise ValueError("continuation entry time differs from entry metadata")
        elapsed = (
            datetime.fromisoformat(checkpoint) - datetime.fromisoformat(entry_time)
        ).total_seconds() / 60
        maximum_horizon = int(metadata["maximum_horizon_minutes"])
        if not 0 < elapsed <= maximum_horizon or elapsed % 5:
            raise ValueError("continuation checkpoint violates the five-minute horizon")
        if row.get("side") != metadata["side"] or row.get(
            "risk_boundary_probe_id"
        ) != metadata["probe"]:
            raise ValueError("continuation side/probe differs from entry")
        roles = _roles(row.get("fold_roles"))
        if roles != metadata["fold_roles"]:
            raise ValueError("continuation fold roles differ from entry")
        target = _target(row)
        if target.get("recommended_action") is not None:
            raise ValueError("continuation contains a hindsight recommended action")
        if target.get("best_exit_minute_label") is not None:
            raise ValueError("continuation contains a hindsight best-exit label")
        month = entry_time[:7]
        group = f"{month}|{metadata['side']}|{metadata['probe']}"
        _add_continuation(groups[group], target)
        for fold, role in roles.items():
            fold_counts[fold][role] += 1
        checkpoints.add(checkpoint)
        count += 1
    if not count:
        raise ValueError("dynamic target audit has no continuation rows")
    return {
        "row_count": count,
        "feature_checkpoints": checkpoints,
        "groups": groups,
        "fold_counts": fold_counts,
    }


@dataclass(slots=True)
class _EntryBucket:
    count: int = 0
    hard_stops: int = 0
    fixed_close_available: int = 0
    probe_orders: Counter[str] | None = None
    stop_time_bins: Counter[str] | None = None
    normalized_mfe: list[float] | None = None
    normalized_mae: list[float] | None = None
    path_end_minutes: list[float] | None = None

    def __post_init__(self) -> None:
        self.probe_orders = Counter()
        self.stop_time_bins = Counter()
        self.normalized_mfe = []
        self.normalized_mae = []
        self.path_end_minutes = []


@dataclass(slots=True)
class _ContinuationBucket:
    count: int = 0
    hard_stop_paths: int = 0
    immediate_close: list[float] | None = None
    normalized_favorable: list[float] | None = None
    normalized_adverse: list[float] | None = None

    def __post_init__(self) -> None:
        self.immediate_close = []
        self.normalized_favorable = []
        self.normalized_adverse = []


def _add_entry(bucket: _EntryBucket, target: Mapping[str, Any]) -> None:
    bucket.count += 1
    stopped = bool(target["hard_stop_touched"])
    bucket.hard_stops += int(stopped)
    bucket.fixed_close_available += int(target.get("fixed_horizon_close_net_ticks") is not None)
    assert bucket.probe_orders is not None
    assert bucket.stop_time_bins is not None
    assert bucket.normalized_mfe is not None
    assert bucket.normalized_mae is not None
    assert bucket.path_end_minutes is not None
    bucket.probe_orders[str(target["probe_order"])] += 1
    if stopped:
        bucket.stop_time_bins[_time_bin(int(target["path_end_minutes"]))] += 1
    bucket.normalized_mfe.append(float(target["normalized_mfe"]))
    bucket.normalized_mae.append(float(target["normalized_mae"]))
    bucket.path_end_minutes.append(float(target["path_end_minutes"]))


def _add_continuation(
    bucket: _ContinuationBucket, target: Mapping[str, Any]
) -> None:
    bucket.count += 1
    bucket.hard_stop_paths += int(target["path_censor_reason"] == "HARD_STOP")
    assert bucket.immediate_close is not None
    assert bucket.normalized_favorable is not None
    assert bucket.normalized_adverse is not None
    bucket.immediate_close.append(float(target["immediate_executable_close_net_ticks"]))
    bucket.normalized_favorable.append(float(target["normalized_remaining_favorable"]))
    bucket.normalized_adverse.append(float(target["normalized_remaining_adverse"]))


def _finalize_entry_groups(
    groups: Mapping[str, _EntryBucket]
) -> dict[str, dict[str, Any]]:
    result = {}
    for key, bucket in sorted(groups.items()):
        assert bucket.probe_orders is not None
        assert bucket.stop_time_bins is not None
        assert bucket.normalized_mfe is not None
        assert bucket.normalized_mae is not None
        assert bucket.path_end_minutes is not None
        result[key] = {
            "rows": bucket.count,
            "hard_stops": bucket.hard_stops,
            "hard_stop_rate": _round(_ratio(bucket.hard_stops, bucket.count)),
            "fixed_close_available": bucket.fixed_close_available,
            "probe_order_counts": dict(sorted(bucket.probe_orders.items())),
            "stop_time_bins": dict(sorted(bucket.stop_time_bins.items())),
            "normalized_mfe": _summary(bucket.normalized_mfe),
            "normalized_mae": _summary(bucket.normalized_mae),
            "path_end_minutes": _summary(bucket.path_end_minutes),
        }
    return result


def _finalize_continuation_groups(
    groups: Mapping[str, _ContinuationBucket]
) -> dict[str, dict[str, Any]]:
    result = {}
    for key, bucket in sorted(groups.items()):
        assert bucket.immediate_close is not None
        assert bucket.normalized_favorable is not None
        assert bucket.normalized_adverse is not None
        result[key] = {
            "rows": bucket.count,
            "eventual_hard_stop_paths": bucket.hard_stop_paths,
            "eventual_hard_stop_fraction": _round(
                _ratio(bucket.hard_stop_paths, bucket.count)
            ),
            "immediate_close_net_ticks": _summary(bucket.immediate_close),
            "normalized_remaining_favorable": _summary(
                bucket.normalized_favorable
            ),
            "normalized_remaining_adverse": _summary(bucket.normalized_adverse),
        }
    return result


def _missing_path_report(
    features: Mapping[str, Mapping[str, Any]], complete: set[str]
) -> dict[str, Any]:
    groups: dict[str, Counter[str]] = defaultdict(Counter)
    eligible_features = {
        checkpoint: row
        for checkpoint, row in features.items()
        if row.get("entry_eligible") is not False
    }
    excluded = len(features) - len(eligible_features)
    for checkpoint, row in eligible_features.items():
        month = checkpoint[:7]
        session = _session(row["features"])
        state = "COMPLETE" if checkpoint in complete else "MISSING_PATH"
        groups[f"month:{month}"][state] += 1
        groups[f"session:{session}"][state] += 1
    total = len(eligible_features)
    missing = total - len(complete)
    return {
        "overall": {
            "all_quality_ok_feature_checkpoints": len(features),
            "entry_eligible_feature_checkpoints": total,
            "scheduled_closure_ineligible_checkpoints": excluded,
            "complete_target_checkpoints": len(complete),
            "missing_path_checkpoints": missing,
            "missing_path_fraction": _round(_ratio(missing, total)),
        },
        "by_month_and_session": {
            key: {
                "expected": sum(counter.values()),
                "complete": counter["COMPLETE"],
                "missing": counter["MISSING_PATH"],
                "missing_fraction": _round(
                    _ratio(counter["MISSING_PATH"], sum(counter.values()))
                ),
            }
            for key, counter in sorted(groups.items())
        },
    }


def _coverage(references: set[str], quality: Mapping[str, str]) -> dict[str, Any]:
    counts = Counter(quality.get(checkpoint, "MISSING") for checkpoint in references)
    total = len(references)
    return {
        "unique_references": total,
        "quality_counts": dict(sorted(counts.items())),
        "ok_fraction": _round(_ratio(counts["OK"], total)),
    }


def _session(features: Mapping[str, Any]) -> str:
    asia = bool(features.get("session_asia"))
    london = bool(features.get("session_london"))
    new_york = bool(features.get("session_new_york"))
    if london and new_york:
        return "LONDON_NEW_YORK_OVERLAP"
    if london:
        return "LONDON"
    if new_york:
        return "NEW_YORK"
    if asia:
        return "ASIA"
    return "OTHER"


def _roles(value: object) -> dict[str, str]:
    if not isinstance(value, Mapping) or not value:
        raise ValueError("dynamic target row has no fold roles")
    result = {str(key): str(role) for key, role in value.items()}
    if any(role not in {"TRAIN", "VALIDATION", "EXCLUDED"} for role in result.values()):
        raise ValueError("dynamic target row has an invalid fold role")
    return result


def _target(row: Mapping[str, Any]) -> Mapping[str, Any]:
    value = row.get("target")
    if not isinstance(value, Mapping):
        raise ValueError("dynamic target row has no target mapping")
    return value


def _time_bin(minutes: int) -> str:
    if minutes <= 15:
        return "01_00_15"
    if minutes <= 60:
        return "02_16_60"
    if minutes <= 120:
        return "03_61_120"
    return "04_121_240"


def _summary(values: Sequence[float]) -> dict[str, float | int]:
    array = np.asarray(values, dtype=np.float64)
    if not len(array) or not np.all(np.isfinite(array)):
        raise ValueError("dynamic target metric values are empty or non-finite")
    return {
        "count": len(array),
        "mean": _round(float(np.mean(array))),
        "p50": _round(float(np.percentile(array, 50))),
        "p90": _round(float(np.percentile(array, 90))),
    }


def _nested_counters(
    values: Mapping[str, Counter[str]]
) -> dict[str, dict[str, int]]:
    return {
        key: dict(sorted(counter.items()))
        for key, counter in sorted(values.items())
    }


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def _round(value: float) -> float:
    return round(float(value), 6)
