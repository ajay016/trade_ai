"""Leakage-safe regime, support, drift, and chronology annotations."""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.event_data.regimes import (
    build_scheduled_event_windows,
    classify_event_regime,
    default_xauusd_event_policies,
)
from trading_app.event_data.schemas import MacroRelease

SUPPORT_FEATURES = (
    "h1_range_ticks",
    "h1_efficiency_ratio",
    "h1_avg_spread_points",
    "tick_intensity_per_minute_15m",
    "mid_realized_volatility_15m",
)


@dataclass(frozen=True, slots=True)
class ScheduleSnapshot:
    """One verified provider schedule and the time it became knowable."""

    source_id: str
    received_at: datetime
    releases: tuple[MacroRelease, ...]
    path: str
    manifest_sha256: str


def assign_fold_role(
    timestamp: datetime,
    *,
    horizon_minutes: int,
    fold: Mapping[str, Any],
    purge_minutes: int,
) -> str:
    """Assign one checkpoint without allowing targets to cross a boundary."""

    observed = _aware(timestamp)
    horizon = timedelta(minutes=horizon_minutes)
    purge = timedelta(minutes=purge_minutes)
    for role, key in (
        ("FIT", "fit"),
        ("CALIBRATION", "calibration"),
        ("VALIDATION", "validation"),
    ):
        start, end = (_parse(value) for value in fold[key])
        # FIT and calibration rows are purged by the frozen maximum horizon
        # before the following segment. Validation only needs its own target
        # to finish before the frozen fold ends.
        safe_end = end - purge if role != "VALIDATION" else end - horizon
        if start <= observed < safe_end:
            return role
        if safe_end <= observed < end:
            return "PURGED"
    return "EXCLUDED"


def build_fold_references(
    snapshots: Sequence[Mapping[str, Any]],
    *,
    fold: Mapping[str, Any],
    horizon_minutes: int,
    purge_minutes: int,
    minimum_fit_checkpoints: int,
) -> dict[str, Any]:
    """Derive every threshold and support bound from FIT rows only."""

    fit_rows = [
        row
        for row in snapshots
        if assign_fold_role(
            _parse(str(row["feature_checkpoint_time"])),
            horizon_minutes=horizon_minutes,
            fold=fold,
            purge_minutes=purge_minutes,
        )
        == "FIT"
    ]
    if not fit_rows:
        raise ValueError(f"{fold['fold']} has no FIT feature checkpoints")
    volatility = _values(fit_rows, "h1_range_ticks")
    efficiency = _values(fit_rows, "h1_efficiency_ratio")
    volatility_tertiles = tuple(float(value) for value in np.quantile(volatility, (1 / 3, 2 / 3)))
    efficiency_tertiles = tuple(float(value) for value in np.quantile(efficiency, (1 / 3, 2 / 3)))

    grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in fit_rows:
        grouped[
            regime_id(
                row,
                volatility_tertiles=volatility_tertiles,
                efficiency_tertiles=efficiency_tertiles,
            )
        ].append(row)

    regimes: dict[str, Any] = {}
    for identifier, rows in sorted(grouped.items()):
        feature_support: dict[str, Any] = {}
        for feature in SUPPORT_FEATURES:
            values = _values(rows, feature)
            internal_edges = np.unique(
                np.quantile(values, np.linspace(0, 1, 11)[1:-1])
            )
            fit_counts = np.bincount(
                np.digitize(values, internal_edges),
                minlength=len(internal_edges) + 1,
            )
            feature_support[feature] = {
                "p01": _round(np.quantile(values, 0.01)),
                "p99": _round(np.quantile(values, 0.99)),
                "psi_internal_edges": [_round(value) for value in internal_edges],
                "psi_fit_proportions": [
                    _round(value) for value in fit_counts / len(values)
                ],
            }
        regimes[identifier] = {
            "fit_unique_checkpoints": len(rows),
            "supported": len(rows) >= minimum_fit_checkpoints,
            "feature_support": feature_support,
        }
    return {
        "fold": str(fold["fold"]),
        "horizon_minutes": horizon_minutes,
        "fit_unique_checkpoints": len(fit_rows),
        "volatility_tertiles": [_round(value) for value in volatility_tertiles],
        "efficiency_tertiles": [_round(value) for value in efficiency_tertiles],
        "minimum_fit_checkpoints_per_regime": minimum_fit_checkpoints,
        "regimes": regimes,
    }


def annotate_snapshots(
    snapshots: Sequence[Mapping[str, Any]],
    *,
    fold: Mapping[str, Any],
    horizon_minutes: int,
    purge_minutes: int,
    reference: Mapping[str, Any],
    schedules: Sequence[ScheduleSnapshot],
    drift_warning_threshold: float,
    drift_block_threshold: float,
) -> list[dict[str, Any]]:
    """Annotate checkpoints using only information available at each time."""

    volatility_tertiles = tuple(float(value) for value in reference["volatility_tertiles"])
    efficiency_tertiles = tuple(float(value) for value in reference["efficiency_tertiles"])
    history: dict[str, list[tuple[datetime, Mapping[str, Any]]]] = defaultdict(list)
    for row in snapshots:
        identifier = regime_id(
            row,
            volatility_tertiles=volatility_tertiles,
            efficiency_tertiles=efficiency_tertiles,
        )
        history[identifier].append((_parse(str(row["feature_checkpoint_time"])), row))

    annotations: list[dict[str, Any]] = []
    for row in snapshots:
        timestamp = _parse(str(row["feature_checkpoint_time"]))
        role = assign_fold_role(
            timestamp,
            horizon_minutes=horizon_minutes,
            fold=fold,
            purge_minutes=purge_minutes,
        )
        identifier = regime_id(
            row,
            volatility_tertiles=volatility_tertiles,
            efficiency_tertiles=efficiency_tertiles,
        )
        regime_reference = reference["regimes"].get(identifier)
        supported = bool(regime_reference and regime_reference["supported"])
        outside_features = _outside_support(row, regime_reference)
        event = event_context_at(timestamp, schedules)
        drift = _drift_at(
            timestamp,
            history.get(identifier, ()),
            regime_reference,
            warning_threshold=drift_warning_threshold,
            block_threshold=drift_block_threshold,
            evaluate=role in {"CALIBRATION", "VALIDATION"},
        )
        reason = eligibility_reason(
            role=role,
            event=event,
            regime_supported=supported,
            outside_features=outside_features,
            drift=drift,
        )
        annotations.append(
            {
                "schema_version": 1,
                "source": "xauusd_regime_adaptive_checkpoint_annotation",
                "record_type": "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION",
                "feature_checkpoint_time": timestamp.isoformat(),
                "fold": str(fold["fold"]),
                "horizon_minutes": horizon_minutes,
                "role": role,
                "session_regime": session_bucket(row),
                "regime_id": identifier,
                "regime_fit_unique_checkpoints": (
                    int(regime_reference["fit_unique_checkpoints"])
                    if regime_reference
                    else 0
                ),
                "regime_supported": supported,
                "outside_support_features": outside_features,
                "event_context": event,
                "drift": drift,
                "model_row_eligible": reason == "ELIGIBLE",
                "eligibility_reason": reason,
            }
        )
    return annotations


def event_context_at(
    timestamp: datetime,
    schedules: Sequence[ScheduleSnapshot],
) -> dict[str, Any]:
    """Return event state only when both official schedule families were known."""

    observed = _aware(timestamp)
    eligible = [item for item in schedules if item.received_at <= observed]
    latest: dict[str, ScheduleSnapshot] = {}
    for item in eligible:
        current = latest.get(item.source_id)
        if current is None or item.received_at > current.received_at:
            latest[item.source_id] = item
    required = {"BLS_OFFICIAL", "FEDERAL_RESERVE_OFFICIAL"}
    missing = sorted(required - set(latest))
    if missing:
        return {
            "coverage": "UNKNOWN",
            "regime": None,
            "blocks_new_entries": True,
            "missing_schedule_sources": missing,
        }
    releases = tuple(
        release
        for snapshot in latest.values()
        for release in snapshot.releases
        if release.schedule_observed_at <= observed
    )
    windows = build_scheduled_event_windows(
        releases,
        policies=default_xauusd_event_policies(),
    )
    context = classify_event_regime(observed, windows)
    return {
        "coverage": "KNOWN",
        "regime": context.regime.value,
        "blocks_new_entries": context.blocks_new_entries,
        "missing_schedule_sources": [],
    }


def regime_id(
    row: Mapping[str, Any],
    *,
    volatility_tertiles: tuple[float, float],
    efficiency_tertiles: tuple[float, float],
) -> str:
    features = _combined_features(row)
    volatility = _bucket(float(features["h1_range_ticks"]), volatility_tertiles)
    efficiency = _bucket(float(features["h1_efficiency_ratio"]), efficiency_tertiles)
    return f"{session_bucket(row)}|VOL_{volatility}|EFF_{efficiency}"


def session_bucket(row: Mapping[str, Any]) -> str:
    features = _combined_features(row)
    asia = float(features["session_asia"]) >= 0.5
    london = float(features["session_london"]) >= 0.5
    new_york = float(features["session_new_york"]) >= 0.5
    if london and new_york:
        return "LONDON_NEW_YORK_OVERLAP"
    if london:
        return "LONDON"
    if new_york:
        return "NEW_YORK"
    if asia:
        return "ASIA"
    return "OTHER"


def summarize_annotations(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Create transparent counts without opening any future outcome fields."""

    return {
        "annotation_rows": len(rows),
        "roles": dict(sorted(Counter(str(row["role"]) for row in rows).items())),
        "eligibility_reasons": dict(
            sorted(Counter(str(row["eligibility_reason"]) for row in rows).items())
        ),
        "event_coverage": dict(
            sorted(
                Counter(str(row["event_context"]["coverage"]) for row in rows).items()
            )
        ),
        "supported_regimes": len(
            {
                str(row["regime_id"])
                for row in rows
                if bool(row["regime_supported"])
            }
        ),
        "eligible_rows": sum(bool(row["model_row_eligible"]) for row in rows),
    }


def eligibility_reason(
    *,
    role: str,
    event: Mapping[str, Any],
    regime_supported: bool,
    outside_features: Sequence[str],
    drift: Mapping[str, Any],
) -> str:
    if role in {"EXCLUDED", "PURGED"}:
        return role
    if event["coverage"] != "KNOWN":
        return "NO_TRADE_EVENT_CONTEXT_UNKNOWN"
    if event["regime"] != "NORMAL":
        return "NO_TRADE_EVENT_LOCKOUT"
    if not regime_supported or outside_features:
        return "NO_TRADE_OUTSIDE_TRAINING_SUPPORT"
    if drift["state"] == "BLOCK":
        return "NO_TRADE_REGIME_DRIFT"
    if drift["state"] == "UNKNOWN":
        return "NO_TRADE_REGIME_DRIFT_UNKNOWN"
    return "ELIGIBLE"


def integrate_historical_event_coverage(
    annotations: Sequence[Mapping[str, Any]],
    coverage_rows: Sequence[Mapping[str, Any]],
    *,
    evidence_audit_id: str,
    evidence_manifest_sha256: str,
) -> list[dict[str, Any]]:
    """Replace only the reviewed event field, then recompute frozen eligibility."""

    if not annotations:
        raise ValueError("event evidence integration needs adapter annotations")
    if not coverage_rows:
        raise ValueError("event evidence integration needs checkpoint coverage")
    coverage_by_time: dict[str, Mapping[str, Any]] = {}
    for coverage in coverage_rows:
        if coverage.get("record_type") != (
            "HISTORICAL_EVENT_SCHEDULE_CHECKPOINT_COVERAGE"
        ):
            raise ValueError("unexpected historical event coverage row type")
        timestamp = _parse(str(coverage["feature_checkpoint_time"])).isoformat()
        if timestamp in coverage_by_time:
            raise ValueError("duplicate historical event checkpoint coverage")
        coverage_by_time[timestamp] = coverage

    integrated: list[dict[str, Any]] = []
    for original in annotations:
        row = dict(original)
        timestamp = _parse(str(row["feature_checkpoint_time"])).isoformat()
        coverage = coverage_by_time.get(timestamp)
        if coverage is None:
            raise ValueError(f"historical event coverage missing checkpoint: {timestamp}")
        event = _event_context_from_historical_coverage(
            coverage,
            evidence_audit_id=evidence_audit_id,
            evidence_manifest_sha256=evidence_manifest_sha256,
        )
        reason = eligibility_reason(
            role=str(row["role"]),
            event=event,
            regime_supported=bool(row["regime_supported"]),
            outside_features=tuple(str(item) for item in row["outside_support_features"]),
            drift=row["drift"],
        )
        # Every chronology, support, and drift field is copied byte-for-byte in
        # meaning. Only event context and its dependent eligibility may change.
        row["event_context"] = event
        row["model_row_eligible"] = reason == "ELIGIBLE"
        row["eligibility_reason"] = reason
        integrated.append(row)
    return integrated


def _event_context_from_historical_coverage(
    coverage: Mapping[str, Any],
    *,
    evidence_audit_id: str,
    evidence_manifest_sha256: str,
) -> dict[str, Any]:
    state = str(coverage["strict_asof_coverage"])
    reason = str(coverage["eligibility_reason"])
    regime = coverage.get("event_regime")
    active_ids = [str(item) for item in coverage.get("active_event_ids", ())]
    if state == "UNKNOWN":
        if reason != "NO_TRADE_EVENT_CONTEXT_UNKNOWN" or regime is not None:
            raise ValueError("historical unknown coverage is internally inconsistent")
        return {
            "coverage": "UNKNOWN",
            "regime": None,
            "blocks_new_entries": True,
            "missing_schedule_sources": [
                source
                for source, key in (
                    ("BLS_OFFICIAL", "bls_coverage"),
                    ("FEDERAL_RESERVE_OFFICIAL", "fomc_coverage"),
                )
                if coverage.get(key) != "KNOWN"
            ],
            "active_event_ids": [],
            "evidence_audit_id": evidence_audit_id,
            "evidence_manifest_sha256": evidence_manifest_sha256,
            "evidence_mode": "STRICT_ASOF",
        }
    if state != "KNOWN":
        raise ValueError("unsupported historical event coverage state")
    if reason == "STRICT_ASOF_NORMAL":
        if regime != "NORMAL" or active_ids:
            raise ValueError("historical normal coverage is internally inconsistent")
        blocks = False
    elif reason == "NO_TRADE_EVENT_LOCKOUT":
        if regime in {None, "NORMAL"} or not active_ids:
            raise ValueError("historical lockout coverage is internally inconsistent")
        blocks = True
    else:
        raise ValueError("unsupported historical event eligibility reason")
    return {
        "coverage": "KNOWN",
        "regime": str(regime),
        "blocks_new_entries": blocks,
        "missing_schedule_sources": [],
        "active_event_ids": active_ids,
        "evidence_audit_id": evidence_audit_id,
        "evidence_manifest_sha256": evidence_manifest_sha256,
        "evidence_mode": "STRICT_ASOF",
    }


def _outside_support(
    row: Mapping[str, Any], reference: Mapping[str, Any] | None
) -> list[str]:
    if not reference:
        return list(SUPPORT_FEATURES)
    features = _combined_features(row)
    outside = []
    for name, support in reference["feature_support"].items():
        value = float(features[name])
        if value < float(support["p01"]) or value > float(support["p99"]):
            outside.append(name)
    return sorted(outside)


def _drift_at(
    timestamp: datetime,
    history: Sequence[tuple[datetime, Mapping[str, Any]]],
    reference: Mapping[str, Any] | None,
    *,
    warning_threshold: float,
    block_threshold: float,
    evaluate: bool,
) -> dict[str, Any]:
    if not evaluate:
        return {"state": "REFERENCE_OR_NOT_EVALUATED", "rows": 0, "maximum_psi": None}
    if not reference or not reference.get("supported"):
        return {"state": "UNKNOWN", "rows": 0, "maximum_psi": None}
    times = [item[0] for item in history]
    start = bisect_left(times, timestamp - timedelta(hours=24))
    end = bisect_left(times, timestamp)
    prior = [item[1] for item in history[start:end]]
    if not prior:
        return {"state": "UNKNOWN", "rows": 0, "maximum_psi": None}
    by_feature: dict[str, float] = {}
    for name, support in reference["feature_support"].items():
        current = _values(prior, name)
        edges = np.asarray(support["psi_internal_edges"], dtype=np.float64)
        actual_counts = np.bincount(
            np.digitize(current, edges), minlength=len(edges) + 1
        )
        actual = actual_counts / len(current)
        expected = np.asarray(support["psi_fit_proportions"], dtype=np.float64)
        epsilon = 1e-6
        actual = np.maximum(actual, epsilon)
        expected = np.maximum(expected, epsilon)
        by_feature[name] = _round(
            np.sum((actual - expected) * np.log(actual / expected))
        )
    maximum = max(by_feature.values())
    state = "BLOCK" if maximum > block_threshold else "WARNING" if maximum > warning_threshold else "OK"
    return {
        "state": state,
        "rows": len(prior),
        "maximum_psi": maximum,
        "psi_by_feature": by_feature,
    }


def _combined_features(row: Mapping[str, Any]) -> dict[str, Any]:
    context = row.get("context_features")
    microstructure = row.get("microstructure_features")
    if not isinstance(context, Mapping) or not isinstance(microstructure, Mapping):
        raise ValueError("feature snapshot is missing feature mappings")
    combined = dict(context)
    combined.update(microstructure)
    required = set(SUPPORT_FEATURES) | {
        "session_asia",
        "session_london",
        "session_new_york",
    }
    missing = sorted(required - set(combined))
    if missing:
        raise ValueError(f"feature snapshot is missing regime fields: {missing}")
    return combined


def _values(rows: Sequence[Mapping[str, Any]], name: str) -> np.ndarray:
    values = np.asarray(
        [float(_combined_features(row)[name]) for row in rows], dtype=np.float64
    )
    if not len(values) or not np.all(np.isfinite(values)):
        raise ValueError(f"non-finite or empty regime feature: {name}")
    return values


def _bucket(value: float, thresholds: tuple[float, float]) -> str:
    if value <= thresholds[0]:
        return "LOW"
    if value <= thresholds[1]:
        return "MID"
    return "HIGH"


def _parse(value: str) -> datetime:
    return _aware(datetime.fromisoformat(value))


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("regime-adaptive timestamp must be timezone-aware")
    return value.astimezone(UTC)


def _round(value: Any) -> float:
    return round(float(value), 12)
