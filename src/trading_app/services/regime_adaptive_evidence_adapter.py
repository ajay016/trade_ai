"""Integrate strict historical event evidence into the blocked regime adapter."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from trading_app.data_storage.historical_event_schedule_evidence import (
    load_historical_event_schedule_evidence,
)
from trading_app.data_storage.regime_adaptive_datasets import (
    load_regime_adaptive_dataset,
    write_regime_adaptive_dataset,
)
from trading_app.research.regime_adaptive_dataset import (
    integrate_historical_event_coverage,
    summarize_annotations,
)

DEFAULT_BASE_ADAPTER = Path(
    "data/features/xauusd/regime_adaptive/"
    "icmarkets-xauusd-regime-adaptive-adapter-v1-20260801-01"
)
DEFAULT_EVENT_EVIDENCE = Path(
    "data/research/xauusd/historical_event_schedule_evidence/"
    "icmarkets-xauusd-historical-event-evidence-20260802-01"
)
DEFAULT_OUTPUT_ROOT = Path("data/features/xauusd/regime_adaptive")

_FLAGS = {
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def build_regime_adaptive_evidence_adapter(
    *,
    base_adapter_path: Path,
    event_evidence_path: Path,
    dataset_id: str,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Path:
    """Create a new adapter while opening neither feature values nor outcomes."""

    base_root = base_adapter_path if base_adapter_path.is_dir() else base_adapter_path.parent
    evidence_root = (
        event_evidence_path if event_evidence_path.is_dir() else event_evidence_path.parent
    )
    base_manifest = load_regime_adaptive_dataset(base_root)
    evidence_manifest = load_historical_event_schedule_evidence(evidence_root)
    base_manifest_sha256 = _sha256(base_root / "manifest.json")
    evidence_manifest_sha256 = _sha256(evidence_root / "manifest.json")
    evidence_request = _load(evidence_root / "request.json")
    evidence_report = _load(evidence_root / "report.json")
    if evidence_request.get("blocked_adapter_manifest_sha256") != base_manifest_sha256:
        raise ValueError("historical event evidence is bound to a different adapter")
    if evidence_report.get("interpretation", {}).get("status") not in {
        "PARTIAL_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE",
        "COMPLETE_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE",
    }:
        raise ValueError("historical event evidence has no usable strict coverage")

    base_annotations = _read_gzip_rows(
        base_root / str(base_manifest["files"]["checkpoint_annotations"]["path"])
    )
    coverage_rows = _read_gzip_rows(
        evidence_root
        / str(evidence_manifest["files"]["checkpoint_coverage"]["path"])
    )
    if len(base_annotations) != int(
        base_manifest["files"]["checkpoint_annotations"]["row_count"]
    ):
        raise ValueError("base adapter annotation count changed")
    if len(coverage_rows) != int(
        evidence_manifest["files"]["checkpoint_coverage"]["row_count"]
    ):
        raise ValueError("historical event coverage row count changed")
    usable = [
        row
        for row in base_annotations
        if row.get("role") in {"FIT", "CALIBRATION", "VALIDATION"}
    ]
    if not usable or any(
        row.get("eligibility_reason") != "NO_TRADE_EVENT_CONTEXT_UNKNOWN"
        for row in usable
    ):
        raise ValueError("base adapter is not the reviewed all-unknown artifact")

    integrated = integrate_historical_event_coverage(
        base_annotations,
        coverage_rows,
        evidence_audit_id=str(evidence_manifest["audit_id"]),
        evidence_manifest_sha256=evidence_manifest_sha256,
    )
    _verify_non_event_fields_unchanged(base_annotations, integrated)
    report_counts = _summarize_integrated(integrated)
    eligible = int(report_counts["model_row_eligible_annotations"])
    eligible_roles = report_counts["eligible_by_role"]
    evaluation_ready = all(
        int(eligible_roles.get(role, 0)) > 0
        for role in ("FIT", "CALIBRATION", "VALIDATION")
    )
    if eligible > 0 and evaluation_ready:
        status = "REGIME_ADAPTIVE_EVENT_EVIDENCE_INTEGRATED_ROWS_AVAILABLE"
        next_action = (
            "BUILD_HASH_BOUND_ELIGIBLE_TARGET_JOIN_DATASET_WITHOUT_TRAINING"
        )
    elif eligible > 0:
        status = "BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS"
        next_action = (
            "AUDIT_SUPPORT_AND_DRIFT_REJECTIONS_BY_ROLE_REGIME_AND_FEATURE_"
            "WITHOUT_OUTCOMES_OR_RETUNING"
        )
    else:
        status = "BLOCKED_NO_ELIGIBLE_ROWS_AFTER_EVENT_EVIDENCE_INTEGRATION"
        next_action = "INSPECT_SUPPORT_AND_DRIFT_COUNTS_WITHOUT_RETUNING"

    base_support = _load(
        base_root / str(base_manifest["files"]["support_reference"]["path"])
    )
    support_reference = deepcopy(base_support)
    support_reference["dataset_id"] = dataset_id
    support_reference["base_adapter"] = str(base_root)
    support_reference["base_support_reference_sha256"] = _sha256(
        base_root / str(base_manifest["files"]["support_reference"]["path"])
    )
    support_reference["historical_event_evidence"] = str(evidence_root)
    support_reference["historical_event_evidence_manifest_sha256"] = (
        evidence_manifest_sha256
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_regime_adaptive_dataset_adapter",
        "dataset_id": dataset_id,
        "adapter_mode": "STRICT_HISTORICAL_EVENT_EVIDENCE_INTEGRATION",
        "base_adapter": str(base_root),
        "base_adapter_manifest_sha256": base_manifest_sha256,
        "event_evidence": str(evidence_root),
        "event_evidence_manifest_sha256": evidence_manifest_sha256,
        "event_coverage_sha256": evidence_manifest["files"]["checkpoint_coverage"][
            "sha256"
        ],
        "source_feature_values_opened": False,
        "source_outcome_tables_opened": False,
        "only_mutable_fields": [
            "event_context",
            "model_row_eligible",
            "eligibility_reason",
        ],
        **_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_regime_adaptive_dataset_adapter_quality",
        "dataset_id": dataset_id,
        "adapter_mode": "STRICT_HISTORICAL_EVENT_EVIDENCE_INTEGRATION",
        "base_adapter_dataset_id": base_manifest["dataset_id"],
        "event_evidence_audit_id": evidence_manifest["audit_id"],
        "source_feature_values_opened": False,
        "source_outcome_tables_opened": False,
        **report_counts,
        "interpretation": {
            "status": status,
            "what_is_proven": (
                "STRICT_HISTORICAL_EVENT_EVIDENCE_CAN_AUTHORIZE_THE_REPORTED_"
                "ROWS_WHILE_PRESERVING_FROZEN_SUPPORT_AND_DRIFT_RULES"
            ),
            "what_is_not_proven": (
                "NO_TARGET_PREDICTABILITY_MODEL_ACCURACY_UTILITY_PROFITABILITY_"
                "OR_TRADING_APPROVAL"
            ),
            "next_action": next_action,
        },
        **_FLAGS,
    }
    return write_regime_adaptive_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        annotations=integrated,
        support_reference=support_reference,
        quality_report=report,
    )


def _verify_non_event_fields_unchanged(
    before: Sequence[Mapping[str, Any]], after: Sequence[Mapping[str, Any]]
) -> None:
    allowed = {"event_context", "model_row_eligible", "eligibility_reason"}
    if len(before) != len(after):
        raise ValueError("event integration changed adapter row count")
    for original, integrated in zip(before, after, strict=True):
        left = {key: value for key, value in original.items() if key not in allowed}
        right = {key: value for key, value in integrated.items() if key not in allowed}
        if left != right:
            raise ValueError("event integration changed a frozen non-event field")


def _summarize_integrated(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    in_fold = [
        row for row in rows if row.get("role") in {"FIT", "CALIBRATION", "VALIDATION"}
    ]
    by_group: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    by_month: dict[str, Counter[str]] = defaultdict(Counter)
    by_regime: dict[str, Counter[str]] = defaultdict(Counter)
    by_role: dict[str, Counter[str]] = defaultdict(Counter)
    by_group_role: dict[str, dict[str, Counter[str]]] = defaultdict(
        lambda: defaultdict(Counter)
    )
    for row in in_fold:
        reason = str(row["eligibility_reason"])
        group = f"{row['fold']}|{row['horizon_minutes']}m"
        role = str(row["role"])
        by_group[group].append(row)
        month = datetime.fromisoformat(str(row["feature_checkpoint_time"])).strftime(
            "%Y-%m"
        )
        by_month[month][reason] += 1
        by_regime[str(row["regime_id"])][reason] += 1
        by_role[role][reason] += 1
        by_group_role[group][role][reason] += 1
    reasons = Counter(str(row["eligibility_reason"]) for row in rows)
    in_fold_reasons = Counter(str(row["eligibility_reason"]) for row in in_fold)
    eligible_by_role = {
        role: by_role[role]["ELIGIBLE"]
        for role in ("FIT", "CALIBRATION", "VALIDATION")
    }
    return {
        "checkpoint_annotation_rows": len(rows),
        "usable_chronology_annotations": len(in_fold),
        "model_row_eligible_annotations": sum(
            bool(row["model_row_eligible"]) for row in in_fold
        ),
        "event_context_known_annotations": sum(
            row["event_context"]["coverage"] == "KNOWN" for row in in_fold
        ),
        "event_context_unknown_annotations": sum(
            row["event_context"]["coverage"] == "UNKNOWN" for row in in_fold
        ),
        "event_lockout_annotations": in_fold_reasons["NO_TRADE_EVENT_LOCKOUT"],
        "eligible_unique_checkpoints": len(
            {
                str(row["feature_checkpoint_time"])
                for row in in_fold
                if bool(row["model_row_eligible"])
            }
        ),
        "eligible_by_role": eligible_by_role,
        "eligibility_reasons": dict(sorted(reasons.items())),
        "in_fold_eligibility_reasons": dict(sorted(in_fold_reasons.items())),
        "by_role": {
            key: dict(sorted(value.items())) for key, value in sorted(by_role.items())
        },
        "by_group_role": {
            group: {
                role: dict(sorted(counts.items()))
                for role, counts in sorted(roles.items())
            }
            for group, roles in sorted(by_group_role.items())
        },
        "groups": {
            key: summarize_annotations(value) for key, value in sorted(by_group.items())
        },
        "by_month": {
            key: dict(sorted(value.items())) for key, value in sorted(by_month.items())
        },
        "by_regime": {
            key: dict(sorted(value.items())) for key, value in sorted(by_regime.items())
        },
    }


def _read_gzip_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError(f"JSON object required in {path}")
                rows.append(value)
    return rows


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--base-adapter", type=Path, default=DEFAULT_BASE_ADAPTER)
    parser.add_argument("--event-evidence", type=Path, default=DEFAULT_EVENT_EVIDENCE)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = build_regime_adaptive_evidence_adapter(
            base_adapter_path=args.base_adapter,
            event_evidence_path=args.event_evidence,
            dataset_id=args.dataset_id,
            output_root=args.output_root,
        )
        report = _load(manifest.parent / "quality_report.json")
    except (
        FileExistsError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as error:
        print(f"regime event-evidence adapter failed safely: {error}", file=sys.stderr)
        return 2
    print(f"status={report['interpretation']['status']}")
    print(
        f"annotations={report['checkpoint_annotation_rows']} "
        f"in_fold={report['usable_chronology_annotations']} "
        f"known={report['event_context_known_annotations']} "
        f"eligible={report['model_row_eligible_annotations']}"
    )
    print(
        f"lockout={report['event_lockout_annotations']} "
        f"unknown={report['event_context_unknown_annotations']}"
    )
    roles = report["eligible_by_role"]
    print(
        f"eligible_fit={roles['FIT']} "
        f"eligible_calibration={roles['CALIBRATION']} "
        f"eligible_validation={roles['VALIDATION']} "
        f"eligible_unique_checkpoints={report['eligible_unique_checkpoints']}"
    )
    print(
        "features_opened=False outcomes_opened=False test=False holdout=False "
        "prospective=False training=False pnl=False mt5=False orders=False"
    )
    print(f"next_action={report['interpretation']['next_action']}")
    print(f"wrote evidence-backed regime adapter {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
