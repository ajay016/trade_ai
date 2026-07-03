"""Measure where M1 candle approximations disagree with recorded bid/ask ticks."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.data_storage.tick_history import verify_existing_chunk


@dataclass(slots=True)
class _AmbiguousCase:
    candidate_id: str
    side: str
    target_ticks: float
    stop_ticks: float
    first_target_time: str | None = None
    first_stop_time: str | None = None


def run_tick_m1_fidelity_audit(
    *, tick_dataset: Path, m1_dataset: Path, barrier_labels: Path,
    audit_id: str, output_root: Path = Path("data/research/xauusd/tick_m1_fidelity"),
) -> Path:
    """Verify inputs, compare minute OHLC/spreads, and resolve ambiguous labels."""

    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"tick/M1 fidelity audit already exists: {target}")
    tick_request = _verified_request(tick_dataset / "request.json")
    m1_request = _read_json(m1_dataset / "request.json")
    label_request, label_manifest, label_path = _verified_labels(barrier_labels)
    _validate_provenance(tick_request, m1_request, label_request)

    range_start = datetime.fromisoformat(str(tick_request["requested_start"]))
    range_end = datetime.fromisoformat(str(tick_request["requested_end"]))
    bars, bar_files = _load_bars(m1_dataset, range_start, range_end)
    cases, label_counts = _load_ambiguous_cases(
        label_path, range_start, range_end, float(label_request["tick_size"])
    )
    metrics, tick_files = _scan_ticks(
        tick_dataset,
        bars,
        cases,
        point=float(label_request["point"]),
        tick_size=float(label_request["tick_size"]),
    )
    resolution = _resolution_report(cases)
    report: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_tick_vs_m1_fidelity_audit",
        "audit_id": audit_id,
        "tick_dataset": str(tick_dataset),
        "tick_request_sha256": _sha256(tick_dataset / "request.json"),
        "m1_dataset": str(m1_dataset),
        "m1_request_sha256": _sha256(m1_dataset / "request.json"),
        "barrier_labels": str(barrier_labels),
        "barrier_manifest_sha256": _sha256(barrier_labels / "manifest.json"),
        "audited_start": range_start.isoformat(),
        "audited_end": range_end.isoformat(),
        "verified_tick_files": tick_files,
        "verified_m1_files": bar_files,
        "minute_fidelity": metrics,
        "ambiguous_label_input_counts": dict(sorted(label_counts.items())),
        "ambiguous_label_resolution": resolution,
        "interpretation": {
            "ohlc": "Tick bid OHLC is compared with broker M1 bid OHLC.",
            "spread": "Actual tick spread is compared with the one spread_points value stored on each M1 bar.",
            "barriers": "Only M1 AMBIGUOUS_SAME_BAR cases are resolved; no strategy or threshold is selected.",
        },
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    report["content_sha256"] = _content_hash(report)
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        (temporary / "report.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "report.json"


def _load_bars(
    dataset: Path, start: datetime, end: datetime
) -> tuple[dict[str, dict[str, Any]], int]:
    bars: dict[str, dict[str, Any]] = {}
    verified_files = 0
    for manifest_path in sorted((dataset / "chunks").glob("*/manifest.json")):
        manifest = _read_json(manifest_path)
        chunk_start = datetime.fromisoformat(str(manifest["requested_start"]))
        chunk_end = datetime.fromisoformat(str(manifest["requested_end"]))
        if chunk_end <= start or chunk_start >= end:
            continue
        if manifest.get("quality", {}).get("quality_state") != "OK":
            raise ValueError(f"M1 chunk is not quality=OK: {manifest_path}")
        bar_path = manifest_path.parent / str(manifest["files"]["bars"])
        if _sha256(bar_path) != manifest["files"]["bars_sha256"]:
            raise ValueError(f"M1 file hash mismatch: {bar_path}")
        verified_files += 1
        with bar_path.open("rt", encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                key = str(row["start_time"])
                timestamp = datetime.fromisoformat(key)
                if start <= timestamp < end:
                    bars[key] = row
    if not bars:
        raise ValueError("no M1 bars overlap the tick dataset")
    return bars, verified_files


def _load_ambiguous_cases(
    path: Path, start: datetime, end: datetime, tick_size: float
) -> tuple[dict[str, list[_AmbiguousCase]], Counter[str]]:
    cases: dict[str, list[_AmbiguousCase]] = defaultdict(list)
    counts: Counter[str] = Counter()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = datetime.fromisoformat(str(row["checkpoint_time"]))
            if checkpoint >= end:
                break
            if checkpoint < start or row.get("censor_reason") != "COMPLETE":
                continue
            for side in ("long", "short"):
                value = row[side]
                if value.get("outcome") != "AMBIGUOUS_SAME_BAR":
                    continue
                # event_time_minutes counts through the close of the event bar.
                event_minute = checkpoint + timedelta(
                    minutes=int(value["event_time_minutes"]) - 1
                )
                if not start <= event_minute < end:
                    continue
                key = event_minute.isoformat()
                cases[key].append(
                    _AmbiguousCase(
                        candidate_id=str(row["candidate_id"]),
                        side=side.upper(),
                        target_ticks=float(value["target_price_ticks"]),
                        stop_ticks=float(value["stop_price_ticks"]),
                    )
                )
                counts[f"{row['candidate_id']}:{side.upper()}"] += 1
    return cases, counts


def _scan_ticks(
    dataset: Path,
    bars: Mapping[str, Mapping[str, Any]],
    cases: Mapping[str, list[_AmbiguousCase]],
    *,
    point: float,
    tick_size: float,
) -> tuple[dict[str, Any], int]:
    counters: Counter[str] = Counter()
    spread_sum = 0.0
    spread_abs_error_sum = 0.0
    spread_point_counts: Counter[int] = Counter()
    current_minute: str | None = None
    minute_bid_ohlc: list[float] = []
    minute_ask_ohlc: list[float] = []
    verified_files = 0
    mismatch_examples: list[dict[str, Any]] = []

    def finish_minute() -> None:
        if current_minute is None or not minute_bid_ohlc:
            return
        bar = bars.get(current_minute)
        if bar is None:
            counters["tick_minutes_without_m1"] += 1
            return
        expected_bid = [float(bar[key]) for key in ("open", "high", "low", "close")]
        bar_spread = float(bar["spread_points"]) * point
        expected_ask = [value + bar_spread for value in expected_bid]
        counters["compared_minutes"] += 1
        bid_matched = sum(abs(left - right) <= 1e-8 for left, right in zip(minute_bid_ohlc, expected_bid))
        ask_matched = sum(abs(left - right) <= 1e-8 for left, right in zip(minute_ask_ohlc, expected_ask))
        counters["bid_ohlc_fields_compared"] += 4
        counters["bid_ohlc_fields_matched"] += bid_matched
        counters["ask_ohlc_fields_compared"] += 4
        counters["ask_ohlc_fields_matched"] += ask_matched
        if bid_matched == 4:
            counters["exact_bid_ohlc_minutes"] += 1
        if ask_matched == 4:
            counters["exact_ask_ohlc_minutes"] += 1
        if (bid_matched < 4 or ask_matched < 4) and len(mismatch_examples) < 20:
            mismatch_examples.append({
                "minute": current_minute,
                "tick_bid_ohlc": minute_bid_ohlc,
                "m1_bid_ohlc": expected_bid,
                "tick_ask_ohlc": minute_ask_ohlc,
                "m1_constant_spread_ask_ohlc": expected_ask,
                "m1_spread_points": int(bar["spread_points"]),
            })

    for manifest_path in sorted((dataset / "chunks").glob("*/manifest.json")):
        verify_existing_chunk(manifest_path)
        verified_files += 1
        manifest = _read_json(manifest_path)
        tick_path = manifest_path.parent / str(manifest["file"]["path"])
        with gzip.open(tick_path, "rt", encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                event_time = str(row["event_time"])
                minute = event_time[:16] + ":00+00:00"
                if minute != current_minute:
                    finish_minute()
                    current_minute = minute
                    bid = float(row["bid"])
                    ask = float(row["ask"])
                    minute_bid_ohlc = [bid, bid, bid, bid]
                    minute_ask_ohlc = [ask, ask, ask, ask]
                else:
                    bid = float(row["bid"])
                    ask = float(row["ask"])
                    minute_bid_ohlc[1] = max(minute_bid_ohlc[1], bid)
                    minute_bid_ohlc[2] = min(minute_bid_ohlc[2], bid)
                    minute_bid_ohlc[3] = bid
                    minute_ask_ohlc[1] = max(minute_ask_ohlc[1], ask)
                    minute_ask_ohlc[2] = min(minute_ask_ohlc[2], ask)
                    minute_ask_ohlc[3] = ask
                bar = bars.get(minute)
                if bar is not None:
                    actual_spread = ask - bid
                    spread_point_counts[round(actual_spread / point)] += 1
                    bar_spread = float(bar["spread_points"]) * point
                    spread_sum += actual_spread
                    spread_abs_error_sum += abs(actual_spread - bar_spread)
                    counters["spread_ticks_compared"] += 1
                    if actual_spread > bar_spread + 1e-8:
                        counters["bar_spread_understates_tick"] += 1
                    elif actual_spread < bar_spread - 1e-8:
                        counters["bar_spread_overstates_tick"] += 1
                    else:
                        counters["bar_spread_matches_tick"] += 1
                for case in cases.get(minute, ()):
                    executable_ticks = (bid if case.side == "LONG" else ask) / tick_size
                    if case.side == "LONG":
                        target_hit = executable_ticks >= case.target_ticks
                        stop_hit = executable_ticks <= case.stop_ticks
                    else:
                        target_hit = executable_ticks <= case.target_ticks
                        stop_hit = executable_ticks >= case.stop_ticks
                    if target_hit and case.first_target_time is None:
                        case.first_target_time = event_time
                    if stop_hit and case.first_stop_time is None:
                        case.first_stop_time = event_time
    finish_minute()
    spread_count = counters["spread_ticks_compared"]
    bid_compared = counters["bid_ohlc_fields_compared"]
    ask_compared = counters["ask_ohlc_fields_compared"]
    metrics = {
        **dict(sorted(counters.items())),
        "bid_ohlc_field_match_rate": counters["bid_ohlc_fields_matched"] / bid_compared if bid_compared else None,
        "exact_bid_ohlc_minute_rate": counters["exact_bid_ohlc_minutes"] / counters["compared_minutes"] if counters["compared_minutes"] else None,
        "ask_ohlc_field_match_rate": counters["ask_ohlc_fields_matched"] / ask_compared if ask_compared else None,
        "exact_ask_ohlc_minute_rate": counters["exact_ask_ohlc_minutes"] / counters["compared_minutes"] if counters["compared_minutes"] else None,
        "mean_tick_spread_price": spread_sum / spread_count if spread_count else None,
        "mean_absolute_bar_spread_error_price": spread_abs_error_sum / spread_count if spread_count else None,
        "bar_spread_understatement_rate": counters["bar_spread_understates_tick"] / spread_count if spread_count else None,
        "tick_spread_points_p50": _counter_quantile(spread_point_counts, 0.50),
        "tick_spread_points_p90": _counter_quantile(spread_point_counts, 0.90),
        "tick_spread_points_p99": _counter_quantile(spread_point_counts, 0.99),
        "mismatch_examples": mismatch_examples,
    }
    return metrics, verified_files


def _resolution_report(cases: Mapping[str, Iterable[_AmbiguousCase]]) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    by_candidate: dict[str, Counter[str]] = defaultdict(Counter)
    for values in cases.values():
        for case in values:
            if case.first_target_time is None and case.first_stop_time is None:
                outcome = "NOT_REPRODUCED_BY_TICKS"
            elif case.first_target_time is None:
                outcome = "STOP_FIRST"
            elif case.first_stop_time is None:
                outcome = "TARGET_FIRST"
            elif case.first_target_time == case.first_stop_time:
                outcome = "TIED_TIMESTAMP"
            elif case.first_target_time < case.first_stop_time:
                outcome = "TARGET_FIRST"
            else:
                outcome = "STOP_FIRST"
            counts[outcome] += 1
            by_candidate[f"{case.candidate_id}:{case.side}"][outcome] += 1
    total = sum(counts.values())
    resolved = counts["TARGET_FIRST"] + counts["STOP_FIRST"]
    return {
        "total_m1_ambiguous_cases": total,
        "resolved_by_tick_order": resolved,
        "resolution_rate": resolved / total if total else None,
        "outcomes": dict(sorted(counts.items())),
        "by_candidate_side": {key: dict(sorted(value.items())) for key, value in sorted(by_candidate.items())},
    }


def _counter_quantile(counts: Counter[int], probability: float) -> int | None:
    """Return a discrete quantile without retaining forty million spreads."""

    total = sum(counts.values())
    if not total:
        return None
    rank = max(1, round((total - 1) * probability) + 1)
    cumulative = 0
    for value in sorted(counts):
        cumulative += counts[value]
        if cumulative >= rank:
            return value
    raise AssertionError("spread quantile rank exceeded observed count")


def _verified_labels(root: Path) -> tuple[dict[str, Any], dict[str, Any], Path]:
    request_path, manifest_path = root / "request.json", root / "manifest.json"
    request, manifest = _read_json(request_path), _read_json(manifest_path)
    if _sha256(request_path) != manifest.get("request_sha256"):
        raise ValueError("barrier-label request hash mismatch")
    record = manifest["files"]["barrier_labels"]
    path = root / str(record["path"])
    if _sha256(path) != record["sha256"]:
        raise ValueError("barrier-label data hash mismatch")
    return request, manifest, path


def _verified_request(path: Path) -> dict[str, Any]:
    payload = _read_json(path)
    expected = payload.pop("content_sha256", None)
    if expected != _content_hash(payload):
        raise ValueError("tick dataset request hash mismatch")
    payload["content_sha256"] = expected
    return payload


def _validate_provenance(*requests: Mapping[str, Any]) -> None:
    for field in ("broker_name", "broker_server", "broker_symbol"):
        values = {str(request.get(field)) for request in requests}
        if len(values) != 1:
            raise ValueError(f"source {field} provenance differs")
    if requests[0].get("broker_pricing_type") != "STANDARD":
        raise ValueError("tick fidelity audit requires Standard pricing")
    if requests[0].get("tick_time_rule") != "BROKER_SEASONAL_OFFSET":
        raise ValueError("tick dataset did not use the approved timestamp rule")


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _content_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticks", type=Path, required=True)
    parser.add_argument("--m1", type=Path, required=True)
    parser.add_argument("--barrier-labels", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    args = parser.parse_args(argv)
    try:
        path = run_tick_m1_fidelity_audit(
            tick_dataset=args.ticks, m1_dataset=args.m1,
            barrier_labels=args.barrier_labels, audit_id=args.audit_id,
        )
        report = _read_json(path)
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"tick/M1 fidelity audit failed safely: {exc}", file=sys.stderr)
        return 2
    minute = report["minute_fidelity"]
    resolution = report["ambiguous_label_resolution"]
    print(
        f"tick/M1 fidelity minutes={minute['compared_minutes']} "
        f"bid_ohlc_match={minute['bid_ohlc_field_match_rate']:.6f} "
        f"ask_ohlc_match={minute['ask_ohlc_field_match_rate']:.6f} "
        f"spread_understate={minute['bar_spread_understatement_rate']:.6f}"
    )
    print(
        f"M1 ambiguous={resolution['total_m1_ambiguous_cases']} "
        f"tick_resolved={resolution['resolved_by_tick_order']} "
        f"resolution_rate={resolution['resolution_rate']}"
    )
    print("holdout_opened=False ml_training=False orders=False")
    print(f"wrote tick/M1 fidelity audit {path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
