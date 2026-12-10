"""Immutable rules for the first XAUUSD multi-timeframe LONG candidate."""

from __future__ import annotations

import hashlib
import json
import math
import re
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
REQUIRED_EVIDENCE = {
    (240, "ALL_ALIGNED_LONG"),
    (240, "HIGHER_ALIGNED_LONG"),
}


@dataclass(frozen=True, slots=True)
class MultiTimeframeCandidateConfig:
    """Reviewed constants that cannot change after outcomes are opened."""

    decision_interval_minutes: int = 15
    maximum_holding_minutes: int = 240
    maximum_spread_points: int = 6
    latency_milliseconds: int = 250
    slippage_points_per_side: float = 1.0
    commission_per_lot_per_side: float = 0.0
    stop_noise_multiplier: float = 3.0
    stop_cost_buffer_multiplier: float = 2.0
    stressed_cost_multiplier: float = 1.5
    max_quote_gap_seconds: float = 5.0
    minimum_independent_positions: int = 100

    def __post_init__(self) -> None:
        if self.decision_interval_minutes <= 0:
            raise ValueError("decision interval must be positive")
        if self.maximum_holding_minutes <= self.decision_interval_minutes:
            raise ValueError("maximum hold must exceed the decision interval")
        if self.maximum_holding_minutes % self.decision_interval_minutes:
            raise ValueError("maximum hold must align with the decision interval")
        if self.maximum_spread_points <= 0 or self.latency_milliseconds < 0:
            raise ValueError("spread and latency limits are invalid")
        numeric = (
            self.slippage_points_per_side,
            self.commission_per_lot_per_side,
            self.stop_noise_multiplier,
            self.stop_cost_buffer_multiplier,
            self.stressed_cost_multiplier,
            self.max_quote_gap_seconds,
        )
        if any(not math.isfinite(value) or value < 0 for value in numeric):
            raise ValueError("candidate numeric values must be finite and non-negative")
        if self.stop_noise_multiplier <= 0 or self.stressed_cost_multiplier <= 1:
            raise ValueError("stop multiplier must be positive and stress must exceed one")
        if self.max_quote_gap_seconds <= 0:
            raise ValueError("maximum quote gap must be positive")
        if self.minimum_independent_positions < 30:
            raise ValueError("minimum independent positions is too small")


def build_multitimeframe_candidate_protocol(
    regime_audit: Path,
    *,
    protocol_id: str,
    config: MultiTimeframeCandidateConfig | None = None,
    created_at: datetime | None = None,
) -> dict[str, Any]:
    """Bind one candidate to a verified no-training regime audit."""

    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("protocol ID contains unsupported characters")
    selected = config or MultiTimeframeCandidateConfig()
    manifest = _read_json(regime_audit / "manifest.json")
    if manifest.get("source") != "xauusd_multitimeframe_regime_audit":
        raise ValueError("source is not a multi-timeframe regime audit")
    _require_disabled(manifest)
    request_path = _verified_record(regime_audit, manifest, "request")
    report_path = _verified_record(regime_audit, manifest, "report")
    request = _read_json(request_path)
    report = _read_json(report_path)
    _require_disabled(request)
    _require_disabled(report)
    if request.get("prospective_outcomes_opened") is not False:
        raise ValueError("source audit opened prospective outcomes")
    if report.get("interpretation", {}).get("promotion_allowed") is not False:
        raise ValueError("source audit must remain diagnostic-only")
    evidence = {
        (int(item["horizon_minutes"]), str(item["trend_regime"]))
        for item in report.get("repeatable_positive_trend_cells", ())
    }
    if not REQUIRED_EVIDENCE.issubset(evidence):
        raise ValueError("source audit lacks the required repeatable 240m LONG evidence")

    context_dataset = Path(str(request["context_dataset"]))
    path_dataset = Path(str(request["path_label_dataset"]))
    split_reference = Path(str(request["split_reference"]))
    _verify_manifest(context_dataset, str(request["context_manifest_sha256"]))
    _verify_manifest(path_dataset, str(request["path_manifest_sha256"]))
    _verify_manifest(split_reference, str(request["split_reference_manifest_sha256"]))
    context_request = _read_json(context_dataset / "request.json")
    path_request = _read_json(path_dataset / "request.json")
    split_request = _read_json(split_reference / "request.json")
    _require_disabled(context_request)
    _require_disabled(path_request)
    if float(path_request["slippage_points_per_side"]) != selected.slippage_points_per_side:
        raise ValueError("configured slippage differs from audited labels")
    if float(path_request["commission_per_lot_per_side"]) != selected.commission_per_lot_per_side:
        raise ValueError("configured commission differs from audited labels")
    created = created_at or datetime.now(tz=UTC)
    if created.tzinfo is None or created.utcoffset() is None:
        raise ValueError("created_at must be timezone-aware")

    payload: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_multitimeframe_candidate_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED",
        "created_at": created.astimezone(UTC).isoformat(),
        "canonical_symbol": "XAUUSD",
        "broker_name": context_request["broker_name"],
        "broker_server": context_request["broker_server"],
        "broker_symbol": context_request["broker_symbol"],
        "account_pricing_type": path_request.get("account_pricing_type"),
        "source_regime_audit": str(regime_audit),
        "source_regime_manifest_sha256": _sha256(regime_audit / "manifest.json"),
        "source_regime_report_sha256": _sha256(report_path),
        "source_context_dataset": str(context_dataset),
        "source_context_manifest_sha256": request["context_manifest_sha256"],
        "source_path_label_dataset": str(path_dataset),
        "source_path_manifest_sha256": request["path_manifest_sha256"],
        "split_reference": str(split_reference),
        "split_reference_manifest_sha256": request["split_reference_manifest_sha256"],
        "untouched_holdout_start": split_request["boundaries"]["holdout_start"],
        "candidate": {
            "side": "LONG",
            "decision_interval_minutes": selected.decision_interval_minutes,
            "entry_rule": {
                "quality_state_must_equal": "OK",
                "required_trend_directions": {
                    "h1_trend_direction": 1,
                    "h4_trend_direction": 1,
                    "d1_trend_direction": 1,
                },
                "m15_m30_role": "RECORDED_SUBTYPE_NOT_REQUIRED_FOR_ELIGIBILITY",
                "maximum_spread_points": selected.maximum_spread_points,
                "entry_price": "FIRST_ELIGIBLE_ASK_AFTER_LATENCY",
                "latency_milliseconds": selected.latency_milliseconds,
            },
            "portfolio_rule": {
                "maximum_open_positions": 1,
                "pyramiding_allowed": False,
                "overlapping_entries_allowed": False,
                "new_signal_while_open": "IGNORE",
            },
            "protective_stop": {
                "enabled": True,
                "side": "BELOW_LONG_ENTRY",
                "formula": (
                    "MAX(H1_DISTANCE_FROM_LOW_TICKS + COST_BUFFER_TICKS, "
                    "STOP_NOISE_MULTIPLIER * H1_AVG_M1_RANGE_TICKS)"
                ),
                "cost_buffer_ticks": (
                    "STOP_COST_BUFFER_MULTIPLIER * "
                    "(CURRENT_SPREAD_TICKS + SLIPPAGE_TICKS_PER_SIDE)"
                ),
                "stop_noise_multiplier": selected.stop_noise_multiplier,
                "stop_cost_buffer_multiplier": selected.stop_cost_buffer_multiplier,
                "broker_minimum_stop_distance_must_be_added": True,
                "risk_service_may_reject_too_close_or_too_wide": True,
                "may_tighten_after_entry": True,
                "may_widen_after_entry": False,
            },
            "exit_rule_for_first_evaluation": {
                "fixed_profit_target_enabled": False,
                "maximum_holding_minutes": selected.maximum_holding_minutes,
                "exit_events": [
                    "PROTECTIVE_STOP",
                    "MAXIMUM_HOLD",
                    "UNTRUSTED_QUOTE_GAP_CENSOR",
                    "MARKET_SESSION_CENSOR",
                ],
                "dynamic_model_exit_enabled": False,
                "dynamic_exit_is_future_separate_research": True,
            },
        },
        "execution_assumptions": {
            "recorded_bid_ask_required": True,
            "latency_milliseconds": selected.latency_milliseconds,
            "slippage_points_per_side": selected.slippage_points_per_side,
            "commission_per_lot_per_side": selected.commission_per_lot_per_side,
            "stressed_cost_multiplier": selected.stressed_cost_multiplier,
            "gap_through_stop_uses_first_executable_bid": True,
            "unsafe_quote_gap_is_censored": True,
            "max_quote_gap_seconds": selected.max_quote_gap_seconds,
        },
        "one_time_acceptance_gate": {
            "minimum_independent_positions": selected.minimum_independent_positions,
            "base_cost_net_expectancy_ticks_must_be_positive": True,
            "stressed_cost_net_expectancy_ticks_must_be_positive": True,
            "base_cost_profit_factor_minimum": 1.1,
            "stressed_cost_profit_factor_minimum": 1.0,
            "bootstrap_95_percent_expectancy_lower_bound_must_be_positive": True,
            "minimum_positive_calendar_months": 2,
            "maximum_single_month_profit_contribution_fraction": 0.5,
            "both_alignment_subtypes_must_have_non_negative_expectancy": True,
            "gate_failure_action": "REJECT_WITHOUT_PARAMETER_OR_THRESHOLD_SEARCH",
        },
        "evaluation_sequence": [
            "BUILD_TICK_ACCURATE_NON_OVERLAPPING_EVALUATOR",
            "VERIFY_MINIMUM_SAMPLE_AND_DATA_QUALITY",
            "OPEN_ONE_DECLARED_UNTOUCHED_OUTCOME_SOURCE_ONCE",
            "APPLY_BASE_AND_STRESSED_COST_GATE",
            "REJECT_OR_ALLOW_SHADOW_ENGINEERING_ONLY",
        ],
        "limitations": [
            "SOURCE_DISCOVERY_USED_M1_BAR_PATH_APPROXIMATIONS",
            "NO_DYNAMIC_EXIT_MODEL_IN_FIRST_EVALUATION",
            "NO_POSITION_SIZE_OR_ACCOUNT_RISK_APPROVED",
            "NO_ORDER_EXECUTION",
        ],
        "holdout_file_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "ml_training_allowed_by_this_protocol": False,
        "orders_enabled": False,
        "shadow_mode_allowed": False,
        "demo_execution_allowed": False,
        "live_trading_allowed": False,
    }
    payload["protocol_sha256"] = protocol_sha256(payload)
    return payload


def validate_multitimeframe_candidate_protocol(payload: Mapping[str, Any]) -> None:
    """Reject edits or any accidental expansion into execution/training."""

    if payload.get("source") != "xauusd_multitimeframe_candidate_protocol":
        raise ValueError("not a multi-timeframe candidate protocol")
    if payload.get("status") != "LOCKED":
        raise ValueError("candidate protocol is not locked")
    if payload.get("protocol_sha256") != protocol_sha256(payload):
        raise ValueError("candidate protocol hash mismatch")
    _require_disabled(payload)
    for key in (
        "prospective_outcomes_opened",
        "ml_training_allowed_by_this_protocol",
        "shadow_mode_allowed",
        "demo_execution_allowed",
        "live_trading_allowed",
    ):
        if payload.get(key) is not False:
            raise ValueError(f"unsafe candidate protocol flag: {key}")
    candidate = payload.get("candidate")
    if not isinstance(candidate, Mapping) or candidate.get("side") != "LONG":
        raise ValueError("candidate protocol is not the frozen LONG-only rule")
    if candidate.get("protective_stop", {}).get("may_widen_after_entry") is not False:
        raise ValueError("candidate protocol permits widening the protective stop")
    gap_policy = payload.get("execution_assumptions", {}).get("gap_policy")
    if gap_policy is not None:
        _validate_execution_aware_gap_policy(payload, gap_policy)


def supersede_with_execution_aware_gap_policy(
    base: Mapping[str, Any],
    *,
    protocol_id: str,
    gap_audit: str,
    gap_manifest_sha256: str,
    gap_report_sha256: str,
    gap_report: Mapping[str, Any],
    created_at: datetime | None = None,
) -> dict[str, Any]:
    """Freeze the operationally justified gap policy without reading outcomes."""

    validate_multitimeframe_candidate_protocol(base)
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("protocol ID contains unsupported characters")
    if protocol_id == base.get("protocol_id"):
        raise ValueError("superseding protocol requires a new ID")
    interpretation = gap_report.get("interpretation", {})
    if interpretation.get("status") != "OPERATIONAL_GAP_EVIDENCE_ONLY":
        raise ValueError("gap audit is not operational-only evidence")
    safety = gap_report.get("window_safety_by_threshold_seconds", {})
    try:
        safe_10 = int(safety["10"]["excluding_scheduled_closures"])
        safe_30 = int(safety["30"]["excluding_scheduled_closures"])
        safe_60 = int(safety["60"]["excluding_scheduled_closures"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("gap audit lacks required diagnostic thresholds") from exc
    # Thirty seconds is the pre-outcome operational knee: it recovers nearly
    # all feed-safe windows, while sixty seconds adds at most one more window.
    if safe_30 <= safe_10 or safe_60 - safe_30 > 1:
        raise ValueError("gap audit does not support the reviewed 30-second policy")

    created = created_at or datetime.now(tz=UTC)
    if created.tzinfo is None or created.utcoffset() is None:
        raise ValueError("created_at must be timezone-aware")
    payload = deepcopy(dict(base))
    prior_id = str(base["protocol_id"])
    payload.update({
        "schema_version": 2,
        "protocol_id": protocol_id,
        "created_at": created.astimezone(UTC).isoformat(),
        "supersedes_protocol_id": prior_id,
        "supersession_reason": "EXECUTION_AWARE_QUOTE_GAP_POLICY",
        "source_gap_audit": gap_audit,
        "source_gap_manifest_sha256": gap_manifest_sha256,
        "source_gap_report_sha256": gap_report_sha256,
        "source_gap_provenance": "LEGACY_EXPLICIT_FLAGS_UNAVAILABLE",
    })
    execution = payload["execution_assumptions"]
    execution["legacy_blanket_max_quote_gap_seconds"] = execution.pop(
        "max_quote_gap_seconds"
    )
    execution["gap_policy"] = {
        "version": "EXECUTION_AWARE_V1",
        "entry_quote_freshness_seconds": 5,
        "in_position_max_unobserved_seconds": 30,
        "scheduled_closure_gap_action": "CENSOR_SEPARATELY",
        "unexplained_gap_above_limit_action": "CENSOR",
        "known_stop_breach_after_gap_action": "FIRST_EXECUTABLE_BID",
        "stop_breach_precedes_uncertainty_censor": True,
        "threshold_selected_without_price_or_outcome_metrics": True,
    }
    payload["candidate"]["exit_rule_for_first_evaluation"]["exit_events"] = [
        "PROTECTIVE_STOP",
        "PROTECTIVE_STOP_GAP_FIRST_EXECUTABLE_BID",
        "MAXIMUM_HOLD",
        "UNTRUSTED_IN_POSITION_GAP_CENSOR",
        "SCHEDULED_MARKET_CLOSURE_CENSOR",
    ]
    payload["evaluation_sequence"] = [
        "FAKE_TEST_EXECUTION_AWARE_GAP_POLICY",
        "CONTINUE_UNTOUCHED_COLLECTION_UNTIL_MINIMUM_SAMPLE",
        "VERIFY_MINIMUM_SAMPLE_AND_DATA_QUALITY",
        "OPEN_ONE_DECLARED_UNTOUCHED_OUTCOME_SOURCE_ONCE",
        "APPLY_BASE_AND_STRESSED_COST_GATE",
        "REJECT_OR_ALLOW_SHADOW_ENGINEERING_ONLY",
    ]
    payload["limitations"] = list(payload["limitations"]) + [
        "SOURCE_GAP_ARTIFACT_LACKS_EXPLICIT_PROVENANCE_FLAGS",
        "REAL_EVALUATION_REMAINS_BLOCKED_BELOW_100_INDEPENDENT_POSITIONS",
    ]
    payload["protocol_sha256"] = protocol_sha256(payload)
    validate_multitimeframe_candidate_protocol(payload)
    return payload


def _validate_execution_aware_gap_policy(
    payload: Mapping[str, Any], gap_policy: Mapping[str, Any]
) -> None:
    if payload.get("schema_version") != 2:
        raise ValueError("execution-aware gap policy requires protocol schema 2")
    if gap_policy.get("version") != "EXECUTION_AWARE_V1":
        raise ValueError("unsupported execution-aware gap policy")
    if gap_policy.get("entry_quote_freshness_seconds") != 5:
        raise ValueError("entry freshness must remain five seconds")
    if gap_policy.get("in_position_max_unobserved_seconds") != 30:
        raise ValueError("in-position gap threshold must remain thirty seconds")
    if gap_policy.get("scheduled_closure_gap_action") != "CENSOR_SEPARATELY":
        raise ValueError("scheduled closures must be censored separately")
    if gap_policy.get("known_stop_breach_after_gap_action") != "FIRST_EXECUTABLE_BID":
        raise ValueError("gap-through-stop execution rule changed")
    if gap_policy.get("stop_breach_precedes_uncertainty_censor") is not True:
        raise ValueError("known stop breach must precede uncertainty censoring")
    if int(payload["one_time_acceptance_gate"]["minimum_independent_positions"]) != 100:
        raise ValueError("execution-aware policy changed the minimum sample gate")


def protocol_sha256(payload: Mapping[str, Any]) -> str:
    unsigned = {key: value for key, value in payload.items() if key != "protocol_sha256"}
    return hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _require_disabled(payload: Mapping[str, Any]) -> None:
    for key in ("orders_enabled", "ml_training_performed", "holdout_file_opened"):
        if key in payload and payload.get(key) is not False:
            raise ValueError(f"unsafe source flag: {key}")


def _verified_record(root: Path, manifest: Mapping[str, Any], name: str) -> Path:
    try:
        record = manifest["files"][name]
        path = root / str(record["path"])
        expected = str(record["sha256"])
    except (KeyError, TypeError) as exc:
        raise ValueError(f"audit manifest has no valid {name} record") from exc
    if not path.is_file() or _sha256(path) != expected:
        raise ValueError(f"audit {name} file is missing or has a hash mismatch")
    return path


def _verify_manifest(dataset: Path, expected: str) -> None:
    path = dataset / "manifest.json"
    if not path.is_file() or _sha256(path) != expected:
        raise ValueError(f"source manifest is missing or changed: {dataset}")


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSON file {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
