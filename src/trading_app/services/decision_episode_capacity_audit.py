"""Audit M1/tick timestamp capacity for the locked XAUUSD episode contract."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator, Sequence

from trading_app.data_storage.decision_episode_capacity_artifacts import (
    write_decision_episode_capacity_artifact,
)
from trading_app.data_storage.decision_episode_contracts import (
    load_decision_episode_contract,
)
from trading_app.data_storage.tick_history import verify_existing_chunk
from trading_app.research.decision_episode_capacity import (
    analyze_timestamp_capacity,
    extract_bar_start_time,
)

_FLAGS = {
    "source_manifest_metadata_opened": True,
    "source_timestamp_records_opened": True,
    "source_price_values_parsed": False,
    "tick_payload_records_opened": False,
    "target_values_opened": False,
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


def run_decision_episode_capacity_audit(
    *,
    contract_path: Path,
    m1_dataset: Path,
    tick_dataset: Path,
    audit_id: str,
    output_root: Path = Path("data/research/xauusd/decision_episode_capacity"),
) -> Path:
    """Verify sources, extract timestamps only, and write the capacity decision."""

    contract = load_decision_episode_contract(contract_path)
    _validate_contract(contract)
    m1_request = _read_json(m1_dataset / "request.json")
    tick_request = _verified_tick_request(tick_dataset / "request.json")
    _validate_sources(m1_request, tick_request)

    timestamps, m1_summary = _scan_m1_timestamps(m1_dataset)
    tick_intervals, tick_summary = _scan_tick_metadata(tick_dataset)
    cutoff = datetime.fromisoformat(
        str(contract["chronology"]["all_market_information_through_exclusive"])
    )
    capacity = analyze_timestamp_capacity(
        timestamps=timestamps,
        tick_intervals=tick_intervals,
        cutoff=cutoff,
    )
    status = (
        "CAPACITY_PASSED_SOURCE_READY_FOR_DEVELOPMENT_BUILD_PROTOCOL"
        if capacity["all_capacity_gates_passed"]
        else "CAPACITY_FAILED_REVISE_CONTRACT_OR_SOURCE_BEFORE_LABELS"
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_decision_episode_capacity_audit",
        "audit_id": audit_id,
        "contract": str(contract_path),
        "contract_manifest_sha256": _sha256(_root(contract_path) / "manifest.json"),
        "contract_file_sha256": _sha256(_root(contract_path) / "contract.json"),
        "contract_sha256": contract["contract_sha256"],
        "m1_dataset": str(m1_dataset),
        "m1_request_sha256": _sha256(m1_dataset / "request.json"),
        "tick_dataset": str(tick_dataset),
        "tick_request_sha256": _sha256(tick_dataset / "request.json"),
        "method": "HASH_VERIFY_FILES_EXTRACT_M1_START_TIME_TOKEN_AND_USE_TICK_MANIFEST_INTERVALS",
        **_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_decision_episode_capacity_audit",
        "audit_id": audit_id,
        "status": status,
        "m1_source": m1_summary,
        "tick_source": tick_summary,
        "capacity": capacity,
        "event_checkpoint_capacity": {
            "counted": False,
            "reason": "EVENT_SOURCE_NOT_BOUND_TO_THIS_PRICE_CAPACITY_AUDIT",
            "base_dataset_blocked": False,
        },
        "interpretation": {
            "what_a_pass_means": (
                "TIMESTAMP_MONTH_FOLD_HORIZON_AND_TICK_OVERLAP_CAPACITY_SUPPORT_"
                "A_SEPARATE_DEVELOPMENT_BUILD_PROTOCOL"
            ),
            "what_a_pass_does_not_mean": (
                "NO_LABEL_QUALITY_PREDICTABILITY_MODEL_ACCURACY_PROFITABILITY_OR_TRADING_APPROVAL"
            ),
            "next_if_pass": "LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL",
            "next_if_fail": "REVISE_CAPACITY_CONTRACT_WITHOUT_OPENING_PRICES_OR_TARGETS",
        },
        **_FLAGS,
    }
    return write_decision_episode_capacity_artifact(
        output_root=output_root,
        audit_id=audit_id,
        request=request,
        report=report,
    )


def _scan_m1_timestamps(dataset: Path) -> tuple[Iterator[datetime], dict[str, Any]]:
    manifests = sorted((dataset / "chunks").glob("*/manifest.json"))
    if not manifests:
        raise ValueError("M1 dataset has no chunk manifests")
    values: list[datetime] = []
    manifest_hashes: list[str] = []
    previous: datetime | None = None
    for manifest_path in manifests:
        manifest = _read_json(manifest_path)
        _validate_m1_manifest(manifest, manifest_path)
        bars_path = manifest_path.parent / str(manifest["files"]["bars"])
        if _sha256(bars_path) != manifest["files"]["bars_sha256"]:
            raise ValueError(f"M1 data hash mismatch: {bars_path}")
        count = 0
        with bars_path.open("rt", encoding="utf-8") as handle:
            for line in handle:
                value = extract_bar_start_time(line)
                if previous is not None and value <= previous:
                    raise ValueError("M1 timestamps are duplicated or out of order")
                values.append(value)
                previous = value
                count += 1
        if count != int(manifest["quality"]["bar_count"]):
            raise ValueError(f"M1 manifest row count mismatch: {manifest_path}")
        manifest_hashes.append(_sha256(manifest_path))
    return iter(values), {
        "verified_chunk_count": len(manifests),
        "verified_timestamp_count": len(values),
        "chunk_manifest_set_sha256": _content_hash(manifest_hashes),
        "price_values_parsed": False,
    }


def _scan_tick_metadata(
    dataset: Path,
) -> tuple[list[tuple[datetime, datetime]], dict[str, Any]]:
    manifests = sorted((dataset / "chunks").glob("*/manifest.json"))
    if not manifests:
        raise ValueError("tick dataset has no chunk manifests")
    intervals: list[tuple[datetime, datetime]] = []
    tick_count = 0
    duplicates = 0
    manifest_hashes: list[str] = []
    for manifest_path in manifests:
        quality = verify_existing_chunk(manifest_path)
        if quality.out_of_order_tick_count:
            raise ValueError(f"tick chunk is out of order: {manifest_path}")
        intervals.append(
            (
                datetime.fromisoformat(quality.first_tick_time),
                datetime.fromisoformat(quality.last_tick_time),
            )
        )
        tick_count += quality.tick_count
        duplicates += quality.duplicate_tick_count
        manifest_hashes.append(_sha256(manifest_path))
    return intervals, {
        "verified_chunk_count": len(manifests),
        "verified_tick_count_from_manifests": tick_count,
        "exact_duplicate_tick_count_from_manifests": duplicates,
        "chunk_manifest_set_sha256": _content_hash(manifest_hashes),
        "payload_files_hash_verified": True,
        "payload_records_opened": False,
    }


def _validate_contract(contract: dict[str, Any]) -> None:
    boundary = contract.get("implementation_boundary", {})
    if boundary.get("next_action") != "AUDIT_DECISION_EPISODE_SOURCE_CAPACITY_WITHOUT_TARGETS":
        raise ValueError("decision-episode contract does not authorize this audit")
    if boundary.get("this_artifact_authorizes") != "SOURCE_METADATA_AND_CAPACITY_AUDIT_ONLY":
        raise ValueError("decision-episode contract authorization is invalid")
    if contract.get("target_values_opened") is not False:
        raise ValueError("decision-episode contract already opened targets")


def _validate_sources(m1: dict[str, Any], ticks: dict[str, Any]) -> None:
    expected = {
        "broker_name": "ICMarkets",
        "account_type": "demo",
        "broker_pricing_type": "STANDARD",
        "broker_symbol": "XAUUSD",
    }
    for name, payload in (("M1", m1), ("tick", ticks)):
        for key, value in expected.items():
            if payload.get(key) != value:
                raise ValueError(f"{name} source {key} does not match contract")
    if m1.get("timeframe") != "M1":
        raise ValueError("capacity audit requires native M1 source")
    if m1.get("history_time_offset_mode") != "ICMARKETS_US_DST":
        raise ValueError("capacity audit requires IC Markets seasonal UTC normalization")
    if ticks.get("tick_time_rule") != "BROKER_SEASONAL_OFFSET":
        raise ValueError("capacity audit tick timestamp rule is invalid")
    if ticks.get("orders_enabled") is not False:
        raise ValueError("capacity audit tick source enabled orders")


def _validate_m1_manifest(manifest: dict[str, Any], path: Path) -> None:
    expected = {
        "source": "mt5_bar_history",
        "broker_name": "ICMarkets",
        "account_type": "demo",
        "canonical_symbol": "XAUUSD",
        "broker_symbol": "XAUUSD",
        "timeframe": "M1",
        "history_time_offset_mode": "ICMARKETS_US_DST",
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise ValueError(f"M1 manifest {key} mismatch: {path}")
    quality = manifest.get("quality", {})
    if quality.get("quality_state") != "OK":
        raise ValueError(f"M1 chunk is not quality=OK: {path}")
    for key in ("duplicate_start_count", "out_of_order_count", "outside_requested_range_count"):
        if int(quality.get(key, -1)) != 0:
            raise ValueError(f"M1 chunk quality failed {key}: {path}")


def _root(path: Path) -> Path:
    return path.parent if path.name == "manifest.json" else path


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def _verified_tick_request(path: Path) -> dict[str, Any]:
    payload = _read_json(path)
    expected = payload.get("content_sha256")
    content = dict(payload)
    content.pop("content_sha256", None)
    if expected != _content_hash(content):
        raise ValueError("tick dataset request content hash mismatch")
    return payload


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _content_hash(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--m1", type=Path, required=True)
    parser.add_argument("--ticks", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research/xauusd/decision_episode_capacity"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = run_decision_episode_capacity_audit(
            contract_path=args.contract,
            m1_dataset=args.m1,
            tick_dataset=args.ticks,
            audit_id=args.audit_id,
            output_root=args.output_root,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"decision-episode capacity audit failed safely: {error}", file=sys.stderr)
        return 1
    capacity = report["capacity"]
    print(
        f"status={report['status']} m1={capacity['m1_timestamp_count']} "
        f"m5={capacity['eligible_m5_checkpoint_count']} "
        f"hourly={capacity['hourly_episode_seed_count']} "
        f"months={capacity['completed_month_count']} folds={capacity['walk_forward_fold_count']}"
    )
    print(
        f"tick_m5={capacity['tick_covered_m5_checkpoint_count']} "
        f"tick_pct={capacity['tick_coverage_pct']} "
        f"supervision_upper={capacity['supervision_row_upper_bound_both_sides']}"
    )
    print(
        "prices=False targets=False training=False test=False holdout=False "
        "pnl=False shadow=False mt5=False orders=False"
    )
    print(f"wrote decision-episode capacity audit {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
