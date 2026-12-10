"""Measure quote-gap feasibility without reading prices, outcomes, or P&L."""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
)
from trading_app.data_storage.multitimeframe_gap_feasibility import (
    write_gap_feasibility,
)
from trading_app.data_storage.tick_history import verify_existing_chunk
from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
from trading_app.services.multitimeframe_candidate_readiness import (
    CoverageWindow,
    _candidate_windows,
    _read_json,
    _sha256,
    _validate_identity,
    _verified_tick_request,
    _verify_manifest,
)

DIAGNOSTIC_THRESHOLDS_SECONDS = (5, 10, 30, 60, 300)


def run_quote_gap_audit(
    *, protocol_path: Path, tick_dataset: Path, output_root: Path, audit_id: str,
) -> Path:
    """Classify timestamps inside eligible windows; never parse bid/ask fields."""

    protocol = load_multitimeframe_candidate_protocol(protocol_path)
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    context_dataset = Path(str(protocol["source_context_dataset"]))
    split_reference = Path(str(protocol["split_reference"]))
    _verify_manifest(context_dataset, str(protocol["source_context_manifest_sha256"]))
    _verify_manifest(split_reference, str(protocol["split_reference_manifest_sha256"]))
    context_manifest = _read_json(context_dataset / "manifest.json")
    context_request = _read_json(context_dataset / "request.json")
    split_request = _read_json(split_reference / "request.json")
    context_path = context_dataset / str(context_manifest["files"]["features"]["path"])
    if _sha256(context_path) != context_manifest["files"]["features"]["sha256"]:
        raise ValueError("quote-gap context feature hash mismatch")
    start = datetime.fromisoformat(str(protocol["untouched_holdout_start"]))
    end = datetime.fromisoformat(str(split_request["boundaries"]["last_checkpoint"]))
    windows, context_counts = _candidate_windows(
        context_path, protocol=protocol, start=start, end=end
    )
    tick_request = _verified_tick_request(tick_dataset)
    _validate_identity(protocol, context_request, tick_request)
    scan = _scan_gap_events(tick_dataset, windows=windows)
    frozen = int(Decimal(str(protocol["execution_assumptions"]["max_quote_gap_seconds"])))
    frozen_safe = scan["window_safety_by_threshold_seconds"][str(frozen)]["all_gaps"]
    report = {
        "schema_version": 1,
        "audit_id": audit_id,
        "protocol_id": protocol["protocol_id"],
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "context_counts": context_counts,
        "diagnostic_thresholds_seconds": list(DIAGNOSTIC_THRESHOLDS_SECONDS),
        "frozen_threshold_seconds": frozen,
        **scan,
        "interpretation": {
            "status": "OPERATIONAL_GAP_EVIDENCE_ONLY",
            "frozen_threshold_safe_windows": frozen_safe,
            "protocol_amendment_automatic": False,
            "minimum_position_gate_unchanged": True,
            "next_action": "KEEP_OUTCOMES_SEALED_AND_REVIEW_GAP_POLICY_WITH_SAMPLE_CAPACITY",
        },
        "price_values_used": False,
        "outcome_files_opened": False,
        "holdout_file_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_multitimeframe_quote_gap_feasibility",
        "audit_id": audit_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "context_dataset": str(context_dataset),
        "tick_dataset": str(tick_dataset),
        "tick_field_used_by_calculations": "event_time",
        "tick_price_values_used_by_calculations": False,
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
    return write_gap_feasibility(
        output_root=output_root, audit_id=audit_id, request=request, report=report
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--tick-dataset", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument(
        "--output-root", type=Path,
        default=Path("data/research/xauusd/multitimeframe_quote_gaps"),
    )
    args = parser.parse_args(argv)
    try:
        manifest = run_quote_gap_audit(
            protocol_path=args.protocol, tick_dataset=args.tick_dataset,
            output_root=args.output_root, audit_id=args.audit_id,
        )
        report = _read_json(manifest.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"quote-gap feasibility audit failed safely: {exc}", file=sys.stderr)
        return 2
    print(f"windows={report['window_count']} gaps={report['gap_event_count']}")
    for threshold, values in report["window_safety_by_threshold_seconds"].items():
        print(
            f"threshold_s={threshold} all_safe={values['all_gaps']} "
            f"feed_safe_excluding_closures={values['excluding_scheduled_closures']}"
        )
    print(f"classes={report['gap_class_counts']}")
    print("price_values_used=False outcomes=False training=False orders=False")
    print(f"wrote quote-gap feasibility audit {manifest.parent}")
    return 0


def _scan_gap_events(root: Path, *, windows: list[CoverageWindow]) -> dict[str, Any]:
    manifests = sorted((root / "chunks").glob("*/manifest.json"))
    if not manifests:
        raise ValueError("quote-gap tick dataset has no chunks")
    current = 0
    previous: datetime | None = None
    gap_classes: Counter[str] = Counter()
    histogram: Counter[str] = Counter()
    window_classes: list[Counter[str]] = [Counter() for _ in windows]
    maximum_gaps = [Decimal("0") for _ in windows]
    maximum_feed_gaps = [Decimal("0") for _ in windows]
    window_seen = [False for _ in windows]
    window_reached_end = [False for _ in windows]
    gap_event_count = 0
    tick_count = 0
    for manifest_path in manifests:
        verify_existing_chunk(manifest_path)
        manifest = _read_json(manifest_path)
        data_path = manifest_path.parent / str(manifest["file"]["path"])
        with gzip.open(data_path, "rt", encoding="utf-8") as handle:
            for line in handle:
                # Deliberately extract only event_time; prices remain unread.
                event = datetime.fromisoformat(str(json.loads(line)["event_time"]))
                tick_count += 1
                if current >= len(windows):
                    continue
                window = windows[current]
                if event < window.start:
                    continue
                window_seen[current] = True
                if previous is not None:
                    gap = Decimal(str((event - previous).total_seconds()))
                    gap_event_count += 1
                    maximum_gaps[current] = max(maximum_gaps[current], gap)
                    # Most ticks are sub-second. Local-time rollover logic is
                    # relevant only after the frozen five-second boundary.
                    classification = (
                        classify_gap(previous, event)
                        if gap > Decimal("5")
                        else "AT_OR_BELOW_FROZEN_THRESHOLD"
                    )
                    gap_classes[classification] += 1
                    window_classes[current][classification] += 1
                    histogram[_gap_bucket(gap)] += 1
                    if classification not in {"SCHEDULED_ROLLOVER", "WEEKEND_CLOSURE"}:
                        maximum_feed_gaps[current] = max(maximum_feed_gaps[current], gap)
                previous = event
                if event >= window.end:
                    window_reached_end[current] = True
                    current += 1
                    previous = None

    safety: dict[str, dict[str, int]] = {}
    by_subtype: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    by_session: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for threshold in DIAGNOSTIC_THRESHOLDS_SECONDS:
        limit = Decimal(threshold)
        all_safe = sum(
            window_seen[index] and window_reached_end[index] and value <= limit
            for index, value in enumerate(maximum_gaps)
        )
        feed_safe = sum(
            window_seen[index] and window_reached_end[index] and value <= limit
            for index, value in enumerate(maximum_feed_gaps)
        )
        safety[str(threshold)] = {
            "all_gaps": all_safe,
            "excluding_scheduled_closures": feed_safe,
        }
        for index, window in enumerate(windows):
            if window_seen[index] and window_reached_end[index] and maximum_gaps[index] <= limit:
                by_subtype[window.subtype][str(threshold)] += 1
                by_session[window.session][str(threshold)] += 1
    blocking_class_counts: Counter[str] = Counter()
    for classes in window_classes:
        if classes:
            blocking_class_counts[_dominant_class(classes)] += 1
        else:
            blocking_class_counts["NO_GAP_EVENTS"] += 1
    missing_coverage = sum(
        not window_seen[index] or not window_reached_end[index]
        for index in range(len(windows))
    )
    return {
        "chunk_count": len(manifests),
        "tick_count": tick_count,
        "all_chunk_hashes_verified": True,
        "window_count": len(windows),
        "missing_coverage_windows": missing_coverage,
        "gap_event_count": gap_event_count,
        "gap_histogram_seconds": dict(sorted(histogram.items())),
        "gap_class_counts": dict(sorted(gap_classes.items())),
        "window_blocking_class_counts": dict(sorted(blocking_class_counts.items())),
        "window_safety_by_threshold_seconds": safety,
        "safe_windows_by_subtype_and_threshold": {
            key: dict(sorted(value.items())) for key, value in sorted(by_subtype.items())
        },
        "safe_windows_by_session_and_threshold": {
            key: dict(sorted(value.items())) for key, value in sorted(by_session.items())
        },
    }


def classify_gap(previous: datetime, current: datetime) -> str:
    gap = Decimal(str((current - previous).total_seconds()))
    previous_local = previous + icmarkets_us_dst_history_offset(previous)
    current_local = current + icmarkets_us_dst_history_offset(current)
    if gap >= Decimal("21600") and previous.weekday() == 4 and current.weekday() in (6, 0):
        return "WEEKEND_CLOSURE"
    crosses_local_midnight = previous_local.date() != current_local.date()
    near_rollover = previous_local.hour >= 23 and current_local.hour <= 1
    if crosses_local_midnight and near_rollover and gap <= Decimal("5400"):
        return "SCHEDULED_ROLLOVER"
    if gap <= Decimal("60"):
        return "INTRADAY_QUIET"
    return "UNEXPLAINED_OUTAGE"


def _gap_bucket(gap: Decimal) -> str:
    for upper in (1, 2, 5, 10, 30, 60, 300, 5400):
        if gap <= upper:
            return f"LE_{upper}"
    return "GT_5400"


def _dominant_class(classes: Mapping[str, int]) -> str:
    for name in (
        "WEEKEND_CLOSURE", "SCHEDULED_ROLLOVER", "UNEXPLAINED_OUTAGE",
        "INTRADAY_QUIET", "AT_OR_BELOW_FROZEN_THRESHOLD",
    ):
        if classes.get(name, 0):
            return name
    return "NO_GAP_EVENTS"


if __name__ == "__main__":
    raise SystemExit(main())
