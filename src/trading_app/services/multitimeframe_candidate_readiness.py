"""Audit real context/tick readiness without opening any outcome file."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
)
from trading_app.data_storage.multitimeframe_candidate_readiness import (
    write_candidate_readiness,
)
from trading_app.data_storage.tick_history import verify_existing_chunk
from trading_app.research.multitimeframe_candidate_evaluator import (
    is_scheduled_closure_gap,
)


@dataclass(slots=True)
class CoverageWindow:
    signal_time: datetime
    start: datetime
    end: datetime
    subtype: str
    session: str = "UNKNOWN"
    first_tick_time: datetime | None = None
    last_tick_time: datetime | None = None
    maximum_gap_seconds: Decimal = Decimal("0")
    scheduled_closure_gap_seen: bool = False
    untrusted_gap_seen: bool = False


def run_candidate_readiness(
    *, protocol_path: Path, tick_dataset: Path, output_root: Path, audit_id: str,
) -> Path:
    """Verify sources and estimate conservative full-hold sample capacity."""

    protocol = load_multitimeframe_candidate_protocol(protocol_path)
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    context_dataset = Path(str(protocol["source_context_dataset"]))
    split_reference = Path(str(protocol["split_reference"]))
    _verify_manifest(context_dataset, str(protocol["source_context_manifest_sha256"]))
    _verify_manifest(split_reference, str(protocol["split_reference_manifest_sha256"]))
    context_manifest = _read_json(context_dataset / "manifest.json")
    context_request = _read_json(context_dataset / "request.json")
    split_request = _read_json(split_reference / "request.json")
    start = datetime.fromisoformat(str(protocol["untouched_holdout_start"]))
    end = datetime.fromisoformat(str(split_request["boundaries"]["last_checkpoint"]))
    context_path = context_dataset / str(context_manifest["files"]["features"]["path"])
    if _sha256(context_path) != context_manifest["files"]["features"]["sha256"]:
        raise ValueError("multi-timeframe context feature hash mismatch")
    windows, context_counts = _candidate_windows(
        context_path, protocol=protocol, start=start, end=end
    )
    tick_request = _verified_tick_request(tick_dataset)
    _validate_identity(protocol, context_request, tick_request)
    execution = protocol["execution_assumptions"]
    gap_policy = execution.get("gap_policy")
    if isinstance(gap_policy, Mapping):
        entry_freshness = Decimal(str(gap_policy["entry_quote_freshness_seconds"]))
        in_position_gap = Decimal(str(gap_policy["in_position_max_unobserved_seconds"]))
        execution_aware = True
    else:
        entry_freshness = in_position_gap = Decimal(
            str(execution["max_quote_gap_seconds"])
        )
        execution_aware = False
    tick_scan = _scan_tick_coverage(
        tick_dataset, windows=windows,
        entry_freshness=entry_freshness,
        in_position_gap=in_position_gap,
        execution_aware=execution_aware,
    )
    minimum = int(protocol["one_time_acceptance_gate"]["minimum_independent_positions"])
    coverage_end_required = max((window.end for window in windows), default=end)
    requested_start = datetime.fromisoformat(str(tick_request["requested_start"]))
    requested_end = datetime.fromisoformat(str(tick_request["requested_end"]))
    checks = {
        "context_hashes_verified": True,
        "tick_hashes_verified": tick_scan["all_chunk_hashes_verified"],
        "broker_identity_matches": True,
        "tick_request_covers_start": requested_start <= start,
        "tick_request_covers_maximum_hold_end": requested_end >= coverage_end_required,
        "minimum_conservative_positions": tick_scan["safe_full_hold_windows"] >= minimum,
        "outcome_files_remained_unopened": True,
    }
    ready = all(checks.values())
    report = {
        "schema_version": 2 if execution_aware else 1,
        "audit_id": audit_id,
        "protocol_id": protocol["protocol_id"],
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "required_tick_end": coverage_end_required.isoformat(),
        "context_counts": context_counts,
        "tick_scan": tick_scan,
        "readiness_checks": checks,
        "readiness_passed": ready,
        "decision": "READY_FOR_EXPLICIT_ONE_TIME_EVALUATION" if ready else "NOT_READY",
        "limitations": [
            "CONSERVATIVE_WINDOWS_ASSUME_EVERY_POSITION_REMAINS_OPEN_240_MINUTES",
            "A_REAL_EARLY_STOP_COULD_END_BEFORE_A_LATER_WINDOW_GAP",
            "NO_PRICE_OR_PNL_CALCULATION",
            "NO_STOP_OR_EXIT_OUTCOME_CALCULATION",
        ],
        "price_values_used": False,
        "outcome_files_opened": False,
        "holdout_file_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 2 if execution_aware else 1,
        "source": "xauusd_multitimeframe_candidate_readiness",
        "audit_id": audit_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "context_dataset": str(context_dataset),
        "tick_dataset": str(tick_dataset),
        "split_reference_metadata_only": str(split_reference / "request.json"),
        "source_files_opened": [
            "LOCKED_PROTOCOL", "MULTITIMEFRAME_CONTEXT_FEATURES",
            "TICK_REQUEST", "TICK_CHUNK_MANIFESTS", "RAW_TICK_TIMESTAMPS",
            "SPLIT_REQUEST_METADATA",
        ],
        "source_files_forbidden": [
            "MODEL_READY_HOLDOUT_ROWS", "PATH_LABELS", "BARRIER_LABELS",
            "PROSPECTIVE_OUTCOME_LABELS",
        ],
        "price_values_used": False,
        "outcome_files_opened": False,
        "holdout_file_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_candidate_readiness(
        output_root=output_root, audit_id=audit_id, request=request, report=report
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--tick-dataset", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument(
        "--output-root", type=Path,
        default=Path("data/research/xauusd/multitimeframe_readiness"),
    )
    args = parser.parse_args(argv)
    try:
        manifest = run_candidate_readiness(
            protocol_path=args.protocol, tick_dataset=args.tick_dataset,
            output_root=args.output_root, audit_id=args.audit_id,
        )
        report = _read_json(manifest.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"candidate readiness audit failed safely: {exc}", file=sys.stderr)
        return 2
    scan = report["tick_scan"]
    print(
        f"readiness={report['readiness_passed']} "
        f"eligible={report['context_counts']['eligible_signals']} "
        f"conservative_windows={report['context_counts']['conservative_nonoverlap_windows']} "
        f"safe_full_hold={scan['safe_full_hold_windows']}"
    )
    print(
        f"ticks={scan['tick_count']} chunks={scan['chunk_count']} "
        f"gap_blocked_windows={scan['gap_blocked_windows']} "
        f"scheduled_closure_windows={scan.get('scheduled_closure_blocked_windows', 0)}"
    )
    print("outcomes_opened=False training=False orders=False")
    print(f"wrote candidate readiness audit {manifest.parent}")
    return 0


def _candidate_windows(
    path: Path, *, protocol: Mapping[str, Any], start: datetime, end: datetime,
) -> tuple[list[CoverageWindow], dict[str, int]]:
    entry = protocol["candidate"]["entry_rule"]
    interval = int(protocol["candidate"]["decision_interval_minutes"])
    hold = timedelta(minutes=int(protocol["candidate"]["exit_rule_for_first_evaluation"]["maximum_holding_minutes"]))
    latency = timedelta(milliseconds=int(entry["latency_milliseconds"]))
    required = entry["required_trend_directions"]
    maximum_spread = Decimal(str(entry["maximum_spread_points"]))
    counts = {"rows_in_period": 0, "quality_ok": 0, "cadence_rows": 0, "eligible_signals": 0, "conservative_nonoverlap_windows": 0}
    windows = []
    next_available: datetime | None = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = datetime.fromisoformat(str(row["checkpoint_time"]))
            if checkpoint < start:
                continue
            if checkpoint >= end:
                break
            counts["rows_in_period"] += 1
            if row.get("quality_state") != "OK":
                continue
            counts["quality_ok"] += 1
            if checkpoint.minute % interval or checkpoint.second or checkpoint.microsecond:
                continue
            counts["cadence_rows"] += 1
            features = row["features"]
            if any(int(features[name]) != int(value) for name, value in required.items()):
                continue
            if Decimal(str(features["spread_points"])) > maximum_spread:
                continue
            counts["eligible_signals"] += 1
            if next_available is not None and checkpoint <= next_available:
                continue
            subtype = "ALL_ALIGNED_LONG" if int(features["m15_trend_direction"]) == 1 and int(features["m30_trend_direction"]) == 1 else "HIGHER_ALIGNED_LONG"
            window_start = checkpoint + latency
            window_end = window_start + hold
            windows.append(
                CoverageWindow(
                    checkpoint, window_start, window_end, subtype,
                    _utc_session(checkpoint),
                )
            )
            next_available = window_end
    counts["conservative_nonoverlap_windows"] = len(windows)
    return windows, counts


def _utc_session(checkpoint: datetime) -> str:
    if 12 <= checkpoint.hour < 16:
        return "LONDON_NEW_YORK_OVERLAP"
    if 16 <= checkpoint.hour < 21:
        return "NEW_YORK"
    if 7 <= checkpoint.hour < 12:
        return "LONDON"
    if 0 <= checkpoint.hour < 7:
        return "ASIA"
    return "OTHER"


def _scan_tick_coverage(
    root: Path, *, windows: list[CoverageWindow], entry_freshness: Decimal,
    in_position_gap: Decimal, execution_aware: bool,
) -> dict[str, Any]:
    manifests = sorted((root / "chunks").glob("*/manifest.json"))
    if not manifests:
        raise ValueError("tick dataset has no chunk manifests")
    current = 0
    tick_count = 0
    first_event = last_event = None
    for manifest_path in manifests:
        verify_existing_chunk(manifest_path)
        manifest = _read_json(manifest_path)
        data_path = manifest_path.parent / str(manifest["file"]["path"])
        with gzip.open(data_path, "rt", encoding="utf-8") as handle:
            for line in handle:
                event = datetime.fromisoformat(str(json.loads(line)["event_time"]))
                tick_count += 1
                first_event = event if first_event is None else first_event
                last_event = event
                if current >= len(windows):
                    continue
                window = windows[current]
                if event < window.start:
                    continue
                if window.first_tick_time is None:
                    window.first_tick_time = event
                if window.last_tick_time is not None:
                    gap = Decimal(str((event - window.last_tick_time).total_seconds()))
                    window.maximum_gap_seconds = max(window.maximum_gap_seconds, gap)
                    if gap > in_position_gap:
                        if execution_aware and is_scheduled_closure_gap(
                            window.last_tick_time, event
                        ):
                            window.scheduled_closure_gap_seen = True
                        else:
                            window.untrusted_gap_seen = True
                window.last_tick_time = event
                # Keep the first quote at/after maximum hold as the required
                # executable terminal quote, then advance to the next window.
                if event >= window.end:
                    current += 1
    safe = entry_missing = gap_blocked = end_missing = 0
    scheduled_blocked = untrusted_blocked = 0
    subtype_safe: dict[str, int] = {}
    session_safe: dict[str, int] = {}
    for window in windows:
        if window.first_tick_time is None or Decimal(str((window.first_tick_time - window.start).total_seconds())) > entry_freshness:
            entry_missing += 1
        elif window.last_tick_time is None or window.last_tick_time < window.end:
            end_missing += 1
        elif window.untrusted_gap_seen:
            gap_blocked += 1
            untrusted_blocked += 1
        elif window.scheduled_closure_gap_seen:
            gap_blocked += 1
            scheduled_blocked += 1
        else:
            safe += 1
            subtype_safe[window.subtype] = subtype_safe.get(window.subtype, 0) + 1
            session_safe[window.session] = session_safe.get(window.session, 0) + 1
    return {
        "chunk_count": len(manifests), "tick_count": tick_count,
        "first_tick_time": first_event.isoformat() if first_event else None,
        "last_tick_time": last_event.isoformat() if last_event else None,
        "all_chunk_hashes_verified": True,
        "coverage_window_count": len(windows),
        "safe_full_hold_windows": safe,
        "entry_quote_missing_windows": entry_missing,
        "end_quote_missing_windows": end_missing,
        "gap_blocked_windows": gap_blocked,
        "untrusted_gap_blocked_windows": untrusted_blocked,
        "scheduled_closure_blocked_windows": scheduled_blocked,
        "safe_windows_by_subtype": dict(sorted(subtype_safe.items())),
        "safe_windows_by_session": dict(sorted(session_safe.items())),
        "gap_policy": "EXECUTION_AWARE_V1" if execution_aware else "LEGACY_BLANKET",
        "entry_quote_freshness_seconds": str(entry_freshness),
        "in_position_max_unobserved_seconds": str(in_position_gap),
    }


def _verified_tick_request(root: Path) -> dict[str, Any]:
    payload = _read_json(root / "request.json")
    expected = payload.pop("content_sha256", None)
    actual = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if expected != actual:
        raise ValueError("tick dataset request content hash mismatch")
    payload["content_sha256"] = expected
    return payload


def _validate_identity(protocol: Mapping[str, Any], context: Mapping[str, Any], ticks: Mapping[str, Any]) -> None:
    for field in ("broker_name", "broker_server", "broker_symbol"):
        if protocol[field] != context[field] or protocol[field] != ticks[field]:
            raise ValueError(f"readiness source identity differs: {field}")
    pricing = str(protocol.get("account_pricing_type", "")).replace("ICMARKETS_", "")
    if pricing != str(ticks.get("broker_pricing_type")):
        raise ValueError("readiness source pricing type differs")


def _verify_manifest(root: Path, expected: str) -> None:
    path = root / "manifest.json"
    if not path.is_file() or _sha256(path) != expected:
        raise ValueError(f"source manifest is missing or changed: {root}")


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
