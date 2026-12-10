"""Read-only synthesis of heterogeneous normal-market research conclusions."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

_MODEL_SOURCES = {
    "xauusd_two_sided_linear_baseline",
    "xauusd_two_sided_boosted_baseline",
    "xauusd_dynamic_baseline_research",
    "xauusd_calibrated_path_forecast_research",
}
_DIAGNOSTIC_SOURCES = {
    "xauusd_two_sided_stability_audit",
    "xauusd_two_sided_target_formulation_audit",
}
_SUPPORTED_SOURCES = _MODEL_SOURCES | _DIAGNOSTIC_SOURCES
_REVIEWED_REPORT_SOURCE_ALIASES = {
    "xauusd_dynamic_baseline_research": {
        "xauusd_dynamic_baseline_research",
        "xauusd_dynamic_baseline_research_report",
    },
}
_SEALED_TRUE_IS_UNSAFE = (
    "test_opened",
    "holdout_opened",
    "prospective_outcomes_opened",
    "trade_plan_created",
    "pnl_calculated",
    "shadow_mode_activated",
    "real_shadow_activated",
    "orders_enabled",
)


@dataclass(frozen=True, slots=True)
class NormalMarketEvidence:
    """One verified artifact reduced to its recorded decision and evidence."""

    artifact_id: str
    source: str
    role: str
    decision: str
    status: str
    reason_codes: tuple[str, ...]
    evidence: dict[str, object]
    manifest_path: str
    manifest_sha256: str
    report_sha256: str
    prior_ml_training_performed: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "artifact_id": self.artifact_id,
            "source": self.source,
            "role": self.role,
            "decision": self.decision,
            "status": self.status,
            "reason_codes": list(self.reason_codes),
            "evidence": self.evidence,
            "manifest_path": self.manifest_path,
            "manifest_sha256": self.manifest_sha256,
            "report_sha256": self.report_sha256,
            "prior_ml_training_performed": self.prior_ml_training_performed,
        }


def inspect_normal_market_artifact(root: Path) -> NormalMarketEvidence:
    """Hash-verify one supported artifact and extract only recorded conclusions."""

    manifest_path = root / "manifest.json"
    manifest = _load_json(manifest_path)
    source = _required_text(manifest, "source")
    if source not in _SUPPORTED_SOURCES:
        raise ValueError(f"unsupported normal-market artifact source: {source}")
    _require_later_evidence_sealed(manifest, source="manifest")
    files = manifest.get("files")
    if not isinstance(files, Mapping):
        raise ValueError("artifact manifest file index is missing")

    # Verify every declared file, including a model binary, without loading or
    # executing it. The inventory trusts conclusions only when their complete
    # immutable source artifact still matches its manifest.
    verified: dict[str, str] = {}
    for role, raw_record in files.items():
        if not isinstance(role, str) or not isinstance(raw_record, Mapping):
            raise ValueError("artifact file index contains an invalid record")
        relative = _required_text(raw_record, "path")
        relative_path = Path(relative)
        if relative_path.is_absolute() or ".." in relative_path.parts:
            raise ValueError("artifact file path escapes its artifact directory")
        path = root / relative_path
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != _required_text(raw_record, "sha256"):
            raise ValueError(f"artifact hash mismatch: {path}")
        verified[role] = digest
    if "report" not in verified:
        raise ValueError("artifact manifest does not identify its report")

    report_record = files["report"]
    assert isinstance(report_record, Mapping)
    report = _load_json(root / _required_text(report_record, "path"))
    accepted_report_sources = _REVIEWED_REPORT_SOURCE_ALIASES.get(
        source,
        {source},
    )
    if report.get("source") not in accepted_report_sources:
        raise ValueError("artifact report source does not match manifest")
    _require_later_evidence_sealed(report, source="report")
    artifact_id = str(
        manifest.get("research_id")
        or manifest.get("audit_id")
        or report.get("research_id")
        or report.get("audit_id")
        or ""
    )
    if not artifact_id:
        raise ValueError("artifact identity is missing")
    decision, status, reasons, evidence = _extract_conclusion(source, report)
    return NormalMarketEvidence(
        artifact_id=artifact_id,
        source=source,
        role=("MODEL_EXPERIMENT" if source in _MODEL_SOURCES else "DIAGNOSTIC"),
        decision=decision,
        status=status,
        reason_codes=tuple(reasons),
        evidence=evidence,
        manifest_path=str(manifest_path),
        manifest_sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        report_sha256=verified["report"],
        prior_ml_training_performed=bool(
            manifest.get("ml_training_performed", False)
        ),
    )


def build_normal_market_inventory(
    records: Sequence[NormalMarketEvidence],
) -> dict[str, object]:
    """Summarize evidence and choose a protocol direction, not a model."""

    if not records:
        raise ValueError("normal-market evidence inventory requires artifacts")
    identities = [record.artifact_id for record in records]
    if len(identities) != len(set(identities)):
        raise ValueError("normal-market evidence inventory has duplicate artifacts")
    models = [record for record in records if record.role == "MODEL_EXPERIMENT"]
    diagnostics = [record for record in records if record.role == "DIAGNOSTIC"]
    rejected = [record for record in models if record.decision == "REJECTED"]
    promoted = [record for record in models if record.decision == "PROMOTED"]
    has_stability = any(
        record.source == "xauusd_two_sided_stability_audit"
        for record in diagnostics
    )
    has_target = any(
        record.source == "xauusd_two_sided_target_formulation_audit"
        for record in diagnostics
    )
    complete_basis = bool(models) and len(rejected) == len(models) and (
        has_stability and has_target
    )

    # This recommendation directly targets the measured month/regime drift.
    # It does not authorize fitting: a separate frozen protocol must define
    # rolling chronology, drift abstention, and all pass gates first.
    next_experiment = (
        {
            "status": "PROTOCOL_JUSTIFIED_NOT_YET_IMPLEMENTED",
            "protocol_family": "REGIME_ADAPTIVE_TWO_SIDED_FORECAST",
            "implementation_action": "LOCK_PROTOCOL_BEFORE_ANY_NEW_TRAINING",
            "why": [
                "MONTH_TO_MONTH_FEATURE_DISTRIBUTIONS_SHIFTED",
                "FEATURE_OUTCOME_RELATIONSHIPS_REVERSED",
                "FIXED_HORIZON_CLOSE_LOST_PATH_INFORMATION",
                "LINEAR_BOOSTED_DYNAMIC_AND_CALIBRATED_VARIANTS_FAILED",
            ],
            "required_constraints": [
                "NORMAL_EVENT_REGIME_ONLY_FOR_ENTRY_RESEARCH",
                "INDEPENDENT_LONG_AND_SHORT_FORECASTS",
                "ROLLING_CHRONOLOGICAL_TRAIN_AND_CALIBRATION_WINDOWS",
                "TRAIN_ONLY_REGIME_AND_DRIFT_DEFINITIONS",
                "NO_TRADE_OUTSIDE_TRAINING_SUPPORT",
                "SEPARATE_ENTRY_PATH_HARD_STOP_AND_CONTINUATION_TARGETS",
                "VALIDATION_BEATS_NO_TRADE_AND_BEST_CONSTANT",
                "TEST_HOLDOUT_PROSPECTIVE_PNL_SHADOW_AND_ORDERS_SEALED",
            ],
        }
        if complete_basis
        else {
            "status": "INSUFFICIENT_INVENTORY_FOR_EXPERIMENT_SELECTION",
            "protocol_family": None,
            "implementation_action": "ADD_MISSING_VERIFIED_EVIDENCE",
            "why": [],
            "required_constraints": [],
        }
    )
    return {
        "schema_version": 1,
        "artifact_count": len(records),
        "model_experiment_count": len(models),
        "diagnostic_count": len(diagnostics),
        "rejected_model_count": len(rejected),
        "promoted_model_count": len(promoted),
        "all_inventoried_models_rejected": bool(models)
        and len(rejected) == len(models),
        "current_trading_model_status": "NO_MODEL_APPROVED_FOR_TRADING",
        "cross_artifact_conclusion": {
            "status": "CURRENT_NORMAL_MARKET_MODEL_BRANCH_REJECTED",
            "dead_end_scope": (
                "CURRENT_TECHNICAL_INFORMATION_AND_MODEL_FORMULATIONS"
            ),
            "project_dead_end": False,
            "what_failed": [
                "STABLE_AFTER_COST_DIRECTIONAL_SELECTION",
                "MONTH_AND_REGIME_STABILITY",
                "COHERENT_ENTRY_STOP_CONTINUATION_VALIDATION",
                "COMPLETE_TWO_SIDED_CALIBRATED_PATH_PACKAGE",
            ],
            "what_was_learned": [
                "BOTH_DIRECTIONS_MUST_REMAIN_INDEPENDENT",
                "COMPLEXITY_DID_NOT_FIX_NONSTATIONARITY",
                "CALIBRATION_DID_NOT_CREATE_MISSING_INFORMATION",
                "FIXED_CLOSE_TARGETS_DISCARD_CONTINUATION_INFORMATION",
                "DRIFT_REQUIRES_ABSTENTION_OR_ADAPTATION",
            ],
        },
        "next_experiment": next_experiment,
        "artifacts": [record.to_dict() for record in records],
        "source_artifacts_include_prior_training": any(
            record.prior_ml_training_performed for record in records
        ),
        "development_outcomes_opened_by_inventory": False,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed_by_inventory": False,
        "model_selected_by_inventory": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "mt5_connected": False,
        "orders_enabled": False,
    }


def _extract_conclusion(
    source: str,
    report: Mapping[str, Any],
) -> tuple[str, str, list[str], dict[str, object]]:
    if source in {
        "xauusd_two_sided_linear_baseline",
        "xauusd_two_sided_boosted_baseline",
    }:
        gate = _required_mapping(report, "development_gate")
        checks = _required_mapping(gate, "checks")
        failed = sorted(
            str(key).upper()
            for key, value in checks.items()
            if value is not True
        )
        passed = gate.get("passed") is True
        evidence: dict[str, object] = {
            "failed_gate_checks": failed,
            "selection_utility_mean_ticks_per_row": _metric(
                report, "selection", "metrics", "utility_mean_ticks_per_row"
            ),
            "confirmation_utility_mean_ticks_per_row": _metric(
                report, "confirmation", "metrics", "utility_mean_ticks_per_row"
            ),
            "confirmation_best_constant_mean_ticks_per_row": _metric(
                report,
                "confirmation",
                "metrics",
                "references",
                "best_constant_mean_ticks_per_row",
            ),
        }
        return (
            "PROMOTED" if passed else "REJECTED",
            _required_text(gate, "status"),
            [] if passed else [_required_text(gate, "reason"), *failed],
            evidence,
        )
    if source == "xauusd_dynamic_baseline_research":
        summary = _required_mapping(report, "model_group_summary")
        interpretation = _required_mapping(report, "interpretation")
        passed = int(summary.get("passed", -1))
        return (
            "PROMOTED" if passed > 0 else "REJECTED",
            _required_text(interpretation, "status"),
            [_required_text(interpretation, "what_is_proven")],
            {
                "model_groups_total": int(summary.get("total", 0)),
                "model_groups_passed": passed,
                "model_groups_rejected": int(summary.get("rejected", 0)),
                "coherent_branch_pass_count": sum(
                    item.get("passed") is True
                    for item in report.get("coherent_branches", [])
                    if isinstance(item, Mapping)
                ),
            },
        )
    if source == "xauusd_calibrated_path_forecast_research":
        summary = _required_mapping(report, "model_group_summary")
        interpretation = _required_mapping(report, "interpretation")
        passed = int(summary.get("passed", -1))
        return (
            "PROMOTED" if passed > 0 else "REJECTED",
            _required_text(interpretation, "status"),
            [_required_text(interpretation, "what_is_proven")],
            {
                "model_groups_total": int(summary.get("total", 0)),
                "model_groups_passed": passed,
                "model_groups_rejected": int(summary.get("rejected", 0)),
                "eligible_two_sided_horizons": list(
                    report.get("eligible_two_sided_horizons", [])
                ),
                "test_candidate_selected": bool(
                    report.get("test_candidate_selected", False)
                ),
                "information_set": report.get("information_set", "V1_CONTEXT"),
            },
        )
    if source == "xauusd_two_sided_stability_audit":
        interpretation = _required_mapping(report, "interpretation")
        comparisons = _required_mapping(report, "comparison_summary")
        sign_flips = {
            str(month): float(values.get("relationship_sign_flip_fraction", 0))
            for month, values in comparisons.items()
            if isinstance(values, Mapping)
        }
        severe = {
            str(month): int(values.get("severe_distribution_shift_count", 0))
            for month, values in comparisons.items()
            if isinstance(values, Mapping)
        }
        return (
            "DIAGNOSTIC",
            _required_text(interpretation, "status"),
            ["DISTRIBUTION_SHIFT", "RELATIONSHIP_SIGN_REVERSAL"],
            {
                "relationship_sign_flip_fraction_by_month": sign_flips,
                "severe_distribution_shift_count_by_month": severe,
                "model_promotion_allowed": bool(
                    interpretation.get("model_promotion_allowed", False)
                ),
            },
        )
    if source == "xauusd_two_sided_target_formulation_audit":
        interpretation = _required_mapping(report, "interpretation")
        diagnostics = _required_mapping(report, "aggregate_diagnostics")
        return (
            "DIAGNOSTIC",
            _required_text(interpretation, "status"),
            ["HIGH_GIVEBACK", "EVENTUAL_WINNERS_OFTEN_TOUCH_STOP_REGION"],
            {
                "pair_count": int(diagnostics.get("pair_count", 0)),
                "normalization_helped_fraction": float(
                    diagnostics.get("normalization_helped_fraction", 0)
                ),
                "high_giveback_fraction_of_pairs": float(
                    diagnostics.get("high_giveback_fraction_of_pairs", 0)
                ),
                "high_stopped_winner_fraction_of_pairs": float(
                    diagnostics.get("high_stopped_winner_fraction_of_pairs", 0)
                ),
                "target_approved": bool(
                    interpretation.get("target_approved", False)
                ),
            },
        )
    raise AssertionError(f"unhandled supported source: {source}")


def _require_later_evidence_sealed(
    value: Mapping[str, Any],
    *,
    source: str,
) -> None:
    for key in _SEALED_TRUE_IS_UNSAFE:
        if value.get(key) is True:
            raise ValueError(f"{source} opened sealed capability: {key}")


def _metric(value: Mapping[str, Any], *path: str) -> object:
    current: object = value
    for key in path:
        if not isinstance(current, Mapping) or key not in current:
            return None
        current = current[key]
    return current


def _required_mapping(value: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    selected = value.get(key)
    if not isinstance(selected, Mapping):
        raise ValueError(f"artifact report is missing mapping: {key}")
    return selected


def _required_text(value: Mapping[str, Any], key: str) -> str:
    selected = value.get(key)
    if not isinstance(selected, str) or not selected.strip():
        raise ValueError(f"artifact field is missing: {key}")
    return selected


def _load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value
