"""Close the failed weekly rolling branch before any target values are opened."""

from __future__ import annotations

from typing import Any, Mapping

_SEALED_FLAGS = (
    "source_target_values_opened",
    "source_outcome_tables_opened",
    "development_outcomes_opened",
    "test_opened",
    "holdout_opened",
    "prospective_outcomes_opened",
    "ml_training_performed",
    "model_selected",
    "risk_variant_selected",
    "target_approved_for_trading",
    "pnl_calculated",
    "shadow_mode_activated",
    "mt5_connected",
    "orders_enabled",
)


def build_rolling_walk_forward_closeout(
    *,
    closeout_id: str,
    protocol: Mapping[str, Any],
    protocol_manifest: Mapping[str, Any],
    protocol_manifest_sha256: str,
    metadata_request: Mapping[str, Any],
    metadata_report: Mapping[str, Any],
    metadata_manifest: Mapping[str, Any],
    metadata_manifest_sha256: str,
    metadata_report_sha256: str,
) -> dict[str, Any]:
    """Verify the predeclared failure and freeze its permitted consequences."""

    _validate_protocol(protocol, protocol_manifest)
    _validate_metadata(metadata_request, metadata_report, metadata_manifest)
    if metadata_request.get("protocol_manifest_sha256") != protocol_manifest_sha256:
        raise ValueError("weekly closeout metadata does not reference this protocol manifest")
    if metadata_request.get("protocol_sha256") != protocol.get("protocol_sha256"):
        raise ValueError("weekly closeout metadata does not reference this protocol content")

    gates = protocol["gates"]["metadata_before_target_join"]
    failures = list(metadata_report["metadata_gate_failures"])
    eligible = metadata_report["eligible_by_role"]
    # These values explain the failure without opening the much larger row-level
    # annotation file or any target/outcome source.
    return {
        "schema_version": 1,
        "source": "xauusd_weekly_rolling_branch_closeout",
        "closeout_id": closeout_id,
        "instrument": "XAUUSD",
        "broker_scope": protocol["information_and_support"]["broker_scope"],
        "branch": {
            "protocol_id": protocol["protocol_id"],
            "protocol_manifest_sha256": protocol_manifest_sha256,
            "protocol_sha256": protocol["protocol_sha256"],
            "metadata_dataset_id": metadata_report["dataset_id"],
            "metadata_manifest_sha256": metadata_manifest_sha256,
            "metadata_report_sha256": metadata_report_sha256,
            "status": "CLOSED_BEFORE_TARGET_JOIN",
            "closure_reason": "PREDECLARED_WEEKLY_METADATA_CAPACITY_GATE_FAILED",
        },
        "verified_failure": {
            "metadata_status": metadata_report["interpretation"]["status"],
            "gate_failure_count": len(failures),
            "required_per_fold_horizon": {
                "FIT": int(gates["minimum_eligible_fit_rows_per_fold_horizon"]),
                "CALIBRATION": int(
                    gates["minimum_eligible_calibration_rows_per_fold_horizon"]
                ),
                "VALIDATION": int(
                    gates["minimum_eligible_validation_rows_per_fold_horizon"]
                ),
            },
            "eligible_annotations_across_fold_horizon_copies": {
                role: int(eligible[role])
                for role in ("FIT", "CALIBRATION", "VALIDATION")
            },
            "all_folds_and_horizons_passed": False,
            "failure_action_executed": gates["failure_action"],
        },
        "decision": {
            "status": "WEEKLY_ROLLING_BRANCH_CLOSED",
            "target_join_allowed": False,
            "model_training_allowed": False,
            "threshold_relaxation_allowed": False,
            "promotion_allowed": False,
            "current_trading_model_status": "NO_MODEL_APPROVED_FOR_TRADING",
            "what_is_proven": (
                "THIS_WEEKLY_REFIT_FORMULATION_LACKS_PREDECLARED_PRE_TARGET_CAPACITY"
            ),
            "what_is_not_proven": (
                "XAUUSD_UNPREDICTABLE_OR_ALL_MACHINE_LEARNING_APPROACHES_IMPOSSIBLE"
            ),
        },
        "forbidden_rescue_edits": [
            "DO_NOT_LOWER_2000_500_500_CAPACITY_GATES_AFTER_THE_RESULT",
            "DO_NOT_RELAX_PSI_THRESHOLDS_OR_SUPPORT_PERCENTILES_IN_THIS_BRANCH",
            "DO_NOT_REWRITE_EVENT_COVERAGE_POLICY_IN_THIS_BRANCH",
            "DO_NOT_JOIN_TARGETS_TRAIN_OR_SCORE_THIS_CLOSED_BRANCH",
            "DO_NOT_PRESENT_GATE_RELAXATION_AS_MODEL_IMPROVEMENT",
        ],
        "future_research_boundary": {
            "next_action": (
                "SELECT_MATERIALLY_DIFFERENT_INFORMATION_HYPOTHESIS_BEFORE_NEW_PROTOCOL"
            ),
            "new_branch_required": True,
            "new_protocol_required_before_opening_targets": True,
            "permitted_examples": [
                "LONGER_POINT_IN_TIME_EVENT_COVERAGE",
                "NEW_EXECUTION_OR_MICROSTRUCTURE_INFORMATION_NOT_IN_THIS_BRANCH",
                "DIFFERENT_HORIZON_OR_DECISION_PROBLEM_WITH_INDEPENDENT_JUSTIFICATION",
            ],
            "not_permitted": "SAME_HYPOTHESIS_WITH_POST_RESULT_WEAKER_GATES",
        },
        "source_feature_values_opened": False,
        **{flag: False for flag in _SEALED_FLAGS},
    }


def _validate_protocol(
    protocol: Mapping[str, Any], manifest: Mapping[str, Any]
) -> None:
    if protocol.get("source") != "xauusd_rolling_walk_forward_adaptation_protocol":
        raise ValueError("weekly closeout received an unsupported protocol")
    if manifest.get("protocol_id") != protocol.get("protocol_id"):
        raise ValueError("weekly closeout protocol ID mismatch")
    if protocol.get("required_next_artifact") != (
        "WEEKLY_ROLLING_METADATA_FEASIBILITY_NO_TARGETS_NO_TRAINING"
    ):
        raise ValueError("weekly closeout protocol did not require metadata feasibility")
    gates = protocol.get("gates", {}).get("metadata_before_target_join", {})
    if gates.get("failure_action") != "CLOSE_WEEKLY_ROLLING_BRANCH_BEFORE_TARGET_JOIN":
        raise ValueError("weekly closeout protocol has the wrong failure action")
    if not gates.get("all_seven_folds_and_both_horizons_must_pass"):
        raise ValueError("weekly closeout protocol does not require every capacity cell")
    _require_sealed(protocol, context="protocol")
    _require_sealed(manifest, context="protocol manifest")


def _validate_metadata(
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    manifest: Mapping[str, Any],
) -> None:
    expected_id = report.get("dataset_id")
    if report.get("source") != "xauusd_weekly_rolling_metadata_feasibility_report":
        raise ValueError("weekly closeout received an unsupported metadata report")
    if request.get("dataset_id") != expected_id or manifest.get("dataset_id") != expected_id:
        raise ValueError("weekly closeout metadata ID mismatch")
    interpretation = report.get("interpretation", {})
    if report.get("metadata_gate_passed") is not False:
        raise ValueError("weekly closeout refuses metadata that passed its gate")
    if interpretation.get("status") != "WEEKLY_ROLLING_METADATA_GATE_FAILED_BRANCH_CLOSED":
        raise ValueError("weekly closeout metadata does not carry the locked failure status")
    if interpretation.get("next_action") != "CLOSE_WEEKLY_ROLLING_BRANCH_BEFORE_TARGET_JOIN":
        raise ValueError("weekly closeout metadata has the wrong failure action")
    if not report.get("metadata_gate_failures"):
        raise ValueError("weekly closeout metadata has no recorded capacity failures")
    if request.get("source_feature_values_opened") is not True:
        raise ValueError("weekly closeout metadata did not open its declared feature source")
    if request.get("source_event_coverage_opened") is not True:
        raise ValueError("weekly closeout metadata did not open strict event coverage")
    for payload, name in (
        (request, "metadata request"),
        (report, "metadata report"),
        (manifest, "metadata manifest"),
    ):
        _require_sealed(payload, context=name)


def _require_sealed(payload: Mapping[str, Any], *, context: str) -> None:
    for flag in _SEALED_FLAGS:
        if payload.get(flag) is not False:
            raise ValueError(f"weekly closeout unsafe {context} flag: {flag}")
