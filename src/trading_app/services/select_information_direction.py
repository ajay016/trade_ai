"""Select the next materially different XAUUSD information probe without outcomes."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.historical_event_schedule_evidence import (
    load_historical_event_schedule_evidence,
)
from trading_app.data_storage.information_direction_decisions import (
    write_information_direction_decision,
)
from trading_app.data_storage.normal_market_evidence_inventories import (
    load_normal_market_evidence_inventory,
)
from trading_app.data_storage.rolling_walk_forward_closeouts import (
    load_rolling_walk_forward_closeout,
)
from trading_app.research.information_direction_selection import (
    evaluate_information_directions,
)

DEFAULT_CLOSEOUT = Path(
    "data/research/xauusd/rolling_walk_forward_closeouts/"
    "icmarkets-xauusd-weekly-rolling-closeout-v1-20260802-01"
)
DEFAULT_EVENT_EVIDENCE = Path(
    "data/research/xauusd/historical_event_schedule_evidence/"
    "icmarkets-xauusd-historical-event-evidence-20260802-01"
)
DEFAULT_TICK_MICROSTRUCTURE = Path(
    "data/features/xauusd/tick_microstructure/"
    "icmarkets-xauusd-tick-microstructure-development-01"
)
DEFAULT_M1_FEATURES = Path(
    "data/features/xauusd/m1_checkpoint_features/"
    "icmarkets-xauusd-m1-features-two-year-01"
)
DEFAULT_MACRO_FEATURES = Path(
    "data/features/xauusd/macro_context/"
    "icmarkets-xauusd-standard-macro-context-two-year-01"
)
DEFAULT_PRIOR_INVENTORY = Path(
    "data/research/xauusd/normal_market_evidence/"
    "icmarkets-xauusd-normal-market-evidence-20260730-01"
)
DEFAULT_PRIOR_MACRO_MODEL = Path(
    "data/models/xauusd/generation2_lifecycle_macro_logistic/"
    "icmarkets-xauusd-generation2-lifecycle-macro-logistic-01"
)
DEFAULT_PROSPECTIVE_READINESS = Path(
    "data/research/xauusd/prospective_candidate_readiness/"
    "icmarkets-xauusd-readiness-20260714-03-progress"
)
DEFAULT_CROSS_ASSET_ROOT = Path("data/features/xauusd/cross_asset_context")
DEFAULT_OUTPUT_ROOT = Path("data/research/xauusd/information_direction_decisions")
_FLAGS = {
    "source_metadata_opened": True,
    "prior_development_reports_opened": True,
    "source_feature_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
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


def select_information_direction(
    *,
    decision_id: str,
    closeout_path: Path = DEFAULT_CLOSEOUT,
    event_evidence_path: Path = DEFAULT_EVENT_EVIDENCE,
    tick_microstructure_path: Path = DEFAULT_TICK_MICROSTRUCTURE,
    m1_features_path: Path = DEFAULT_M1_FEATURES,
    macro_features_path: Path = DEFAULT_MACRO_FEATURES,
    prior_inventory_path: Path = DEFAULT_PRIOR_INVENTORY,
    prior_macro_model_path: Path = DEFAULT_PRIOR_MACRO_MODEL,
    prospective_readiness_path: Path = DEFAULT_PROSPECTIVE_READINESS,
    cross_asset_root: Path = DEFAULT_CROSS_ASSET_ROOT,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Path:
    """Verify metadata-only evidence and persist one deterministic selection."""

    closeout = _root(closeout_path)
    event_root = _root(event_evidence_path)
    tick_root = _root(tick_microstructure_path)
    m1_root = _root(m1_features_path)
    macro_root = _root(macro_features_path)
    inventory_root = _root(prior_inventory_path)
    macro_model_root = _root(prior_macro_model_path)
    prospective_root = _root(prospective_readiness_path)

    load_rolling_walk_forward_closeout(closeout)
    closeout_report = _load(closeout / "report.json")
    load_historical_event_schedule_evidence(event_root)
    event_report = _load(event_root / "report.json")
    inventory = load_normal_market_evidence_inventory(inventory_root)
    inventory_report = inventory["report"]
    tick_manifest = _load(tick_root / "manifest.json")
    _verify_tick_manifest(tick_root, tick_manifest)
    m1_manifest = _load(m1_root / "manifest.json")
    _verify_m1_manifest(m1_root, m1_manifest)
    macro_manifest = _load(macro_root / "manifest.json")
    _verify_macro_manifest(macro_manifest)
    macro_model_manifest = _load(macro_model_root / "manifest.json")
    _verify_manifest_files(macro_model_root, macro_model_manifest)
    macro_model_report = _load(macro_model_root / "report.json")
    prospective_manifest = _load(prospective_root / "manifest.json")
    _verify_manifest_files(prospective_root, prospective_manifest)
    prospective_report = _load(prospective_root / "report.json")

    prior_artifacts = inventory_report.get("artifacts", [])
    prior_rejected = sum(
        isinstance(item, Mapping) and item.get("decision") == "REJECTED"
        for item in prior_artifacts
    )
    cross_asset_artifacts = (
        sorted(cross_asset_root.glob("*/manifest.json"))
        if cross_asset_root.is_dir() else []
    )
    evidence = {
        "closed_weekly_branch": {
            "status": closeout_report["decision"]["status"],
        },
        "tick_microstructure": {
            "row_count": int(tick_manifest["features"]["row_count"]),
            "first_time": tick_manifest["features"]["first_checkpoint_time"],
            "last_time": tick_manifest["features"]["last_checkpoint_time"],
        },
        "historical_event_coverage": {
            "checkpoint_rows": int(event_report["checkpoint_rows"]),
            "strict_known_fraction": float(event_report["strict_known_fraction"]),
        },
        "prospective_execution": {
            "safe_windows": int(prospective_report["prospective_safe_windows"]),
            "minimum_required_windows": int(
                prospective_report["minimum_required_windows"]
            ),
            "last_tick_time": prospective_report["prospective_tick_scan"][
                "last_tick_time"
            ],
            "all_chunk_hashes_verified": bool(
                prospective_report["prospective_tick_scan"][
                    "all_chunk_hashes_verified"
                ]
            ),
            "future_outcomes_opened": bool(
                prospective_report["future_outcomes_opened"]
            ),
        },
        "two_year_bars": {
            "row_count": int(m1_manifest["row_count"]),
            "first_time": m1_manifest["first_checkpoint_time"],
            "last_time": m1_manifest["last_checkpoint_time"],
        },
        "two_year_macro": {"row_count": int(macro_manifest["row_count"])},
        "prior_research": {
            "price_microstructure_rejected_branch_count": prior_rejected,
            "macro_branch_rejected": (
                macro_model_report.get("promotion_summary", {}).get("status")
                == "PROMOTION_NOT_ALLOWED"
            ),
            "inventory_opened_outcomes": bool(
                inventory_report["development_outcomes_opened_by_inventory"]
            ),
        },
        "cross_asset_intraday": {"artifact_count": len(cross_asset_artifacts)},
    }
    selection = evaluate_information_directions(evidence)
    lineage = {
        "weekly_closeout_manifest_sha256": _sha256(closeout / "manifest.json"),
        "historical_event_manifest_sha256": _sha256(event_root / "manifest.json"),
        "tick_microstructure_manifest_sha256": _sha256(tick_root / "manifest.json"),
        "m1_features_manifest_sha256": _sha256(m1_root / "manifest.json"),
        "macro_features_manifest_sha256": _sha256(macro_root / "manifest.json"),
        "prior_inventory_manifest_sha256": _sha256(inventory_root / "manifest.json"),
        "prior_macro_model_manifest_sha256": _sha256(
            macro_model_root / "manifest.json"
        ),
        "prospective_readiness_manifest_sha256": _sha256(
            prospective_root / "manifest.json"
        ),
        "cross_asset_root": str(cross_asset_root),
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_information_direction_decision",
        "decision_id": decision_id,
        "evidence_lineage": lineage,
        **_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_information_direction_decision",
        "decision_id": decision_id,
        "evidence": evidence,
        "evidence_lineage": lineage,
        **selection,
        **_FLAGS,
    }
    return write_information_direction_decision(
        output_root=output_root,
        decision_id=decision_id,
        request=request,
        report=report,
    )


def _verify_tick_manifest(root: Path, manifest: Mapping[str, Any]) -> None:
    if manifest.get("source") != "xauusd_tick_microstructure_features":
        raise ValueError("unexpected tick-microstructure artifact")
    record = manifest.get("features", {})
    _verify_record(root, record, "tick microstructure features")
    for flag in ("holdout_opened", "ml_training_performed", "orders_enabled"):
        if manifest.get(flag) is not False:
            raise ValueError(f"unsafe tick-microstructure flag: {flag}")


def _verify_m1_manifest(root: Path, manifest: Mapping[str, Any]) -> None:
    if manifest.get("source") != "xauusd_m1_checkpoint_features":
        raise ValueError("unexpected two-year M1 feature artifact")
    _verify_record(root, manifest.get("files", {}).get("features", {}), "M1 features")


def _verify_macro_manifest(manifest: Mapping[str, Any]) -> None:
    if manifest.get("source") != "xauusd_point_in_time_macro_features":
        raise ValueError("unexpected point-in-time macro artifact")
    if manifest.get("ml_training_performed") is not False:
        raise ValueError("macro feature artifact performed training")
    if manifest.get("orders_enabled") is not False:
        raise ValueError("macro feature artifact enabled orders")


def _verify_manifest_files(root: Path, manifest: Mapping[str, Any]) -> None:
    files = manifest.get("files")
    if not isinstance(files, Mapping) or not files:
        raise ValueError(f"artifact manifest has no files: {root}")
    for name, record in files.items():
        if not isinstance(record, Mapping):
            raise ValueError(f"invalid artifact record {name}: {root}")
        _verify_record(root, record, str(name))


def _verify_record(root: Path, record: Mapping[str, Any], name: str) -> None:
    relative = Path(str(record.get("path", "")))
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError(f"unsafe {name} path")
    path = root / relative
    if _sha256(path) != record.get("sha256"):
        raise ValueError(f"{name} hash mismatch")


def _root(path: Path) -> Path:
    return path if path.is_dir() else path.parent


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
    parser.add_argument("--decision-id", required=True)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = select_information_direction(
            decision_id=args.decision_id,
            output_root=args.output_root,
        )
        report = _load(manifest.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"information-direction selection failed safely: {error}", file=sys.stderr)
        return 2
    print(f"status={report['status']}")
    print(
        f"selected_direction={report['selected_direction']} "
        f"scope={report['selected_scope']}"
    )
    for item in report["directions"]:
        print(
            f"direction={item['direction_id']} status={item['status']} "
            f"ready={item['model_branch_ready']} reasons={item['failure_reasons']}"
        )
    print(
        "metadata=True prior_reports=True features=False targets=False outcomes=False "
        "test=False holdout=False prospective=False training=False pnl=False mt5=False orders=False"
    )
    print(f"next_action={report['decision']['next_action']}")
    print(f"wrote information-direction decision {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
