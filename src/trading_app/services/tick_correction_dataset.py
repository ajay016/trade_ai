"""Build development-only tick-aware corrections for M1 execution labels."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Mapping

from trading_app.data_storage.lifecycle_protocols import load_position_lifecycle_protocol
from trading_app.data_storage.tick_history import verify_existing_chunk


@dataclass(slots=True)
class QuoteMinute:
    """Executable bid/ask OHLC built from the ordered ticks in one UTC minute."""

    first_time: str
    last_time: str
    bid_open: float
    bid_high: float
    bid_low: float
    bid_close: float
    ask_open: float
    ask_high: float
    ask_low: float
    ask_close: float
    spread_sum_points: float
    spread_max_points: float
    tick_count: int = 1

    def add(self, *, event_time: str, bid: float, ask: float, point: float) -> None:
        self.last_time = event_time
        self.bid_high = max(self.bid_high, bid)
        self.bid_low = min(self.bid_low, bid)
        self.bid_close = bid
        self.ask_high = max(self.ask_high, ask)
        self.ask_low = min(self.ask_low, ask)
        self.ask_close = ask
        spread_points = (ask - bid) / point
        self.spread_sum_points += spread_points
        self.spread_max_points = max(self.spread_max_points, spread_points)
        self.tick_count += 1

    @property
    def spread_mean_points(self) -> float:
        return self.spread_sum_points / self.tick_count


@dataclass(slots=True)
class PendingTouch:
    minute: str
    side: str
    target_ticks: float | None
    stop_ticks: float
    result: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LifecyclePosition:
    position_id: str
    side: str
    entry_time: datetime
    stop_distance_ticks: float
    old_rows: list[dict[str, Any]]
    entry_fill_ticks: float
    stop_ticks: float
    stop_touch: PendingTouch | None


def build_tick_correction_dataset(
    *,
    tick_dataset: Path,
    fidelity_report: Path,
    barrier_labels: Path,
    lifecycle_dataset: Path,
    dataset_id: str,
    output_root: Path = Path("data/normalized/mt5/xauusd/tick_corrections"),
) -> Path:
    """Write immutable barrier/lifecycle corrections without opening HOLDOUT."""

    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"tick-correction dataset already exists: {target}")
    tick_request = _verified_content_json(tick_dataset / "request.json", "tick request")
    fidelity = _verified_content_json(fidelity_report, "fidelity report")
    barrier_request, barrier_manifest, barrier_path = _verified_barriers(barrier_labels)
    lifecycle_request, lifecycle_manifest, lifecycle_files = _verified_lifecycle(
        lifecycle_dataset
    )
    protocol_path = Path(str(lifecycle_request["protocol"]))
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_position_lifecycle_protocol(protocol_path)
    if protocol.get("protocol_sha256") != lifecycle_request["protocol_sha256"]:
        raise ValueError("lifecycle protocol hash mismatch")
    if _sha256(protocol_root / "manifest.json") != lifecycle_request["protocol_manifest_sha256"]:
        raise ValueError("lifecycle protocol manifest hash mismatch")
    _validate_sources(
        tick_dataset=tick_dataset,
        tick_request=tick_request,
        fidelity=fidelity,
        barrier_request=barrier_request,
        lifecycle_request=lifecycle_request,
    )

    tick_start = datetime.fromisoformat(str(tick_request["requested_start"]))
    # This cutoff comes from the already locked lifecycle split. It prevents the
    # correction audit from inspecting any model HOLDOUT label or state row.
    raw_holdout_start = datetime.fromisoformat(str(lifecycle_request["holdout_start"]))
    holdout_start = raw_holdout_start.replace(second=0, microsecond=0)
    point = float(barrier_request["point"])
    tick_size = float(barrier_request["tick_size"])
    slippage_ticks = float(barrier_request["slippage_points_per_side"]) * point / tick_size
    commission_ticks = (
        float(barrier_request["commission_per_lot_per_side"])
        / float(barrier_request["tick_value_per_lot"])
    )
    quote_minutes, tick_paths, tick_quality = _load_quote_minutes(
        tick_dataset, start=tick_start, end=holdout_start, point=point
    )

    barrier_rows, barrier_pending, barrier_build = _build_barrier_corrections(
        barrier_path,
        quotes=quote_minutes,
        start=tick_start,
        end=holdout_start,
        tick_size=tick_size,
        slippage_ticks=slippage_ticks,
        commission_ticks=commission_ticks,
    )
    lifecycle_positions, lifecycle_pending, lifecycle_build = _build_lifecycle_positions(
        lifecycle_files,
        quotes=quote_minutes,
        start=tick_start,
        end=holdout_start,
        tick_size=tick_size,
        point=point,
        protocol=protocol,
    )
    _resolve_pending_touches(
        tick_paths,
        pending=barrier_pending + lifecycle_pending,
        start=tick_start,
        end=holdout_start,
        tick_size=tick_size,
    )
    barrier_report = _finalize_barriers(
        barrier_rows,
        slippage_ticks=slippage_ticks,
        commission_ticks=commission_ticks,
    )
    lifecycle_rows, lifecycle_report = _finalize_lifecycle(
        lifecycle_positions,
        quotes=quote_minutes,
        cutoff=holdout_start,
        tick_size=tick_size,
        slippage_ticks=float(protocol["cost_assumptions"]["slippage_points_per_side"])
        * float(protocol["cost_assumptions"]["point"])
        / tick_size,
        commission_ticks=float(protocol["cost_assumptions"]["commission_per_lot_per_side"])
        / float(protocol["cost_assumptions"]["tick_value_per_lot"]),
        indifference_margin=float(
            protocol["label_specification"]["indifference_margin_ticks"]
        ),
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_tick_aware_label_corrections",
        "dataset_id": dataset_id,
        "tick_dataset": str(tick_dataset),
        "tick_request_sha256": _sha256(tick_dataset / "request.json"),
        "fidelity_report": str(fidelity_report),
        "fidelity_report_sha256": _sha256(fidelity_report),
        "barrier_labels": str(barrier_labels),
        "barrier_manifest_sha256": _sha256(barrier_labels / "manifest.json"),
        "lifecycle_dataset": str(lifecycle_dataset),
        "lifecycle_manifest_sha256": _sha256(lifecycle_dataset / "manifest.json"),
        "development_start": tick_start.isoformat(),
        "development_end_exclusive": holdout_start.isoformat(),
        "holdout_rule": "LOCKED_LIFECYCLE_HOLDOUT_START_EXCLUSIVE",
        "entry_rule": "FIRST_RECORDED_EXECUTABLE_TICK_IN_ENTRY_MINUTE_PLUS_SLIPPAGE",
        "exit_rule": "EXECUTABLE_SIDE_FIRST_TOUCH_OR_LAST_TICK_BEFORE_CHECKPOINT",
        "protective_stop_gap_rule": "FIRST_RECORDED_EXECUTABLE_TICK_BEYOND_STOP",
        "orders_enabled": False,
        "ml_training_performed": False,
        "holdout_opened": False,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_tick_aware_label_correction_report",
        "dataset_id": dataset_id,
        "tick_quality": tick_quality,
        "barrier_build": dict(sorted(barrier_build.items())),
        "barrier_comparison": barrier_report,
        "lifecycle_build": dict(sorted(lifecycle_build.items())),
        "lifecycle_comparison": lifecycle_report,
        "interpretation_limits": [
            "DEVELOPMENT_OVERLAP_ONLY",
            "OVERLAPPING_LABEL_UTILITY_IS_NOT_PORTFOLIO_PNL",
            "DOES_NOT_EXTRAPOLATE_EXACT_ASK_PATHS_BEYOND_TICK_COVERAGE",
            "NO_HOLDOUT_ROWS",
            "NO_MODEL_TRAINING",
            "NO_ORDER_EXECUTION",
        ],
        "orders_enabled": False,
        "ml_training_performed": False,
        "holdout_opened": False,
    }
    return _write_dataset(
        target=target,
        request=request,
        report=report,
        barrier_rows=barrier_rows,
        lifecycle_rows=lifecycle_rows,
    )


def _load_quote_minutes(
    dataset: Path, *, start: datetime, end: datetime, point: float
) -> tuple[dict[str, QuoteMinute], tuple[Path, ...], dict[str, Any]]:
    quotes: dict[str, QuoteMinute] = {}
    paths: list[Path] = []
    ticks = 0
    for manifest_path in sorted((dataset / "chunks").glob("*/manifest.json")):
        manifest = _read_json(manifest_path)
        chunk_start = datetime.fromisoformat(str(manifest["requested_start"]))
        chunk_end = datetime.fromisoformat(str(manifest["requested_end"]))
        if chunk_end <= start or chunk_start >= end:
            continue
        verify_existing_chunk(manifest_path)
        path = manifest_path.parent / str(manifest["file"]["path"])
        paths.append(path)
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                event_time = str(row["event_time"])
                timestamp = datetime.fromisoformat(event_time)
                if not start <= timestamp < end:
                    continue
                bid, ask = float(row["bid"]), float(row["ask"])
                minute = _minute_key(event_time)
                quote = quotes.get(minute)
                if quote is None:
                    spread_points = (ask - bid) / point
                    quotes[minute] = QuoteMinute(
                        first_time=event_time,
                        last_time=event_time,
                        bid_open=bid,
                        bid_high=bid,
                        bid_low=bid,
                        bid_close=bid,
                        ask_open=ask,
                        ask_high=ask,
                        ask_low=ask,
                        ask_close=ask,
                        spread_sum_points=spread_points,
                        spread_max_points=spread_points,
                    )
                else:
                    quote.add(event_time=event_time, bid=bid, ask=ask, point=point)
                ticks += 1
    if not quotes:
        raise ValueError("no verified ticks overlap the development correction window")
    return quotes, tuple(paths), {
        "verified_tick_files": len(paths),
        "tick_count": ticks,
        "quote_minutes": len(quotes),
        "first_minute": min(quotes),
        "last_minute": max(quotes),
    }


def _build_barrier_corrections(
    path: Path,
    *,
    quotes: Mapping[str, QuoteMinute],
    start: datetime,
    end: datetime,
    tick_size: float,
    slippage_ticks: float,
    commission_ticks: float,
) -> tuple[list[dict[str, Any]], list[PendingTouch], Counter[str]]:
    rows: list[dict[str, Any]] = []
    pending: list[PendingTouch] = []
    counts: Counter[str] = Counter()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            old = json.loads(line)
            checkpoint = datetime.fromisoformat(str(old["checkpoint_time"]))
            if checkpoint >= end:
                break
            horizon = int(old["max_horizon_minutes"])
            if checkpoint < start or checkpoint + timedelta(minutes=horizon) > end:
                continue
            counts["rows_in_development_overlap"] += 1
            if old.get("censor_reason") != "COMPLETE":
                counts[f"skipped_old_censor:{old.get('censor_reason')}"] += 1
                continue
            stop_distance = float(old["stop_distance_ticks"])
            target_distance = float(old["target_distance_ticks"])
            corrected: dict[str, Any] = {
                "schema_version": 1,
                "source": "xauusd_tick_aware_barrier_correction",
                "checkpoint_time": checkpoint.isoformat(),
                "candidate_id": str(old["candidate_id"]),
                "old_best_action": str(old["best_action"]),
                "corrected_best_action": None,
                "spread_regime": _spread_regime(quotes.get(checkpoint.isoformat())),
                "long": {},
                "short": {},
            }
            for side in ("LONG", "SHORT"):
                side_value = _build_barrier_side(
                    side=side,
                    checkpoint=checkpoint,
                    horizon=horizon,
                    stop_distance=stop_distance,
                    target_distance=target_distance,
                    old_side=old[side.lower()],
                    quotes=quotes,
                    tick_size=tick_size,
                    slippage_ticks=slippage_ticks,
                    commission_ticks=commission_ticks,
                )
                corrected[side.lower()] = side_value
                touch = side_value.pop("_pending_touch", None)
                if touch is not None:
                    pending.append(touch)
            rows.append(corrected)
    counts["rows_written"] = len(rows)
    counts["pending_first_touches"] = len(pending)
    return rows, pending, counts


def _build_barrier_side(
    *,
    side: str,
    checkpoint: datetime,
    horizon: int,
    stop_distance: float,
    target_distance: float,
    old_side: Mapping[str, Any],
    quotes: Mapping[str, QuoteMinute],
    tick_size: float,
    slippage_ticks: float,
    commission_ticks: float,
) -> dict[str, Any]:
    entry_quote = quotes.get(checkpoint.isoformat())
    base: dict[str, Any] = {
        "old_outcome": str(old_side["outcome"]),
        "old_net_ticks": _optional_float(old_side.get("net_price_ticks")),
        "corrected_outcome": None,
        "corrected_net_ticks": None,
        "utility_delta_ticks": None,
        "event_time": None,
    }
    if entry_quote is None:
        base["corrected_outcome"] = "TICK_DATA_GAP"
        return base
    entry = (
        entry_quote.ask_open / tick_size + slippage_ticks
        if side == "LONG"
        else entry_quote.bid_open / tick_size - slippage_ticks
    )
    target = entry + target_distance if side == "LONG" else entry - target_distance
    stop = entry - stop_distance if side == "LONG" else entry + stop_distance
    base.update(
        corrected_entry_fill_ticks=_round(entry),
        corrected_target_ticks=_round(target),
        corrected_stop_ticks=_round(stop),
    )
    last_quote: QuoteMinute | None = None
    for offset in range(horizon):
        minute = checkpoint + timedelta(minutes=offset)
        quote = quotes.get(minute.isoformat())
        if quote is None:
            base["corrected_outcome"] = "TICK_DATA_GAP"
            base["event_time"] = minute.isoformat()
            return base
        last_quote = quote
        if side == "LONG":
            target_hit, stop_hit = quote.bid_high / tick_size >= target, quote.bid_low / tick_size <= stop
        else:
            target_hit, stop_hit = quote.ask_low / tick_size <= target, quote.ask_high / tick_size >= stop
        if target_hit or stop_hit:
            touch = PendingTouch(
                minute=minute.isoformat(), side=side,
                target_ticks=target, stop_ticks=stop, result=base,
            )
            base["_pending_touch"] = touch
            return base
    assert last_quote is not None
    exit_ticks = (
        last_quote.bid_close / tick_size - slippage_ticks
        if side == "LONG"
        else last_quote.ask_close / tick_size + slippage_ticks
    )
    net = exit_ticks - entry if side == "LONG" else entry - exit_ticks
    net -= 2 * commission_ticks
    base.update(
        corrected_outcome="TIMEOUT",
        corrected_exit_fill_ticks=_round(exit_ticks),
        corrected_net_ticks=_round(net),
        event_time=(checkpoint + timedelta(minutes=horizon)).isoformat(),
    )
    return base


def _build_lifecycle_positions(
    files: Iterable[Path],
    *,
    quotes: Mapping[str, QuoteMinute],
    start: datetime,
    end: datetime,
    tick_size: float,
    point: float,
    protocol: Mapping[str, Any],
) -> tuple[list[LifecyclePosition], list[PendingTouch], Counter[str]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    counts: Counter[str] = Counter()
    for path in files:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                entry = datetime.fromisoformat(str(row["entry_time"]))
                if start <= entry < end:
                    grouped[str(row["position_id"])].append(row)
    slippage = float(protocol["cost_assumptions"]["slippage_points_per_side"]) * point / tick_size
    positions: list[LifecyclePosition] = []
    pending: list[PendingTouch] = []
    for position_id, old_rows in sorted(grouped.items()):
        old_rows.sort(key=lambda row: int(row["elapsed_minutes"]))
        first = old_rows[0]
        entry = datetime.fromisoformat(str(first["entry_time"]))
        quote = quotes.get(entry.isoformat())
        if quote is None:
            counts["positions_missing_entry_tick"] += 1
            continue
        side = str(first["side"])
        entry_fill = quote.ask_open / tick_size + slippage if side == "LONG" else quote.bid_open / tick_size - slippage
        distance = float(first["stop_distance_ticks"])
        stop = entry_fill - distance if side == "LONG" else entry_fill + distance
        maximum_end = max(
            datetime.fromisoformat(str(row["state_checkpoint_time"]))
            + timedelta(minutes=max(int(value) for value in row["labels"]))
            for row in old_rows
        )
        stop_touch: PendingTouch | None = None
        minute = entry
        while minute < min(maximum_end, end):
            path_quote = quotes.get(minute.isoformat())
            if path_quote is None:
                break
            hit = path_quote.bid_low / tick_size <= stop if side == "LONG" else path_quote.ask_high / tick_size >= stop
            if hit:
                stop_touch = PendingTouch(
                    minute=minute.isoformat(), side=side,
                    target_ticks=None, stop_ticks=stop,
                )
                pending.append(stop_touch)
                break
            minute += timedelta(minutes=1)
        positions.append(
            LifecyclePosition(
                position_id=position_id, side=side, entry_time=entry,
                stop_distance_ticks=distance, old_rows=old_rows,
                entry_fill_ticks=entry_fill, stop_ticks=stop,
                stop_touch=stop_touch,
            )
        )
    counts["source_rows_in_overlap"] = sum(len(value) for value in grouped.values())
    counts["positions_in_overlap"] = len(grouped)
    counts["positions_built"] = len(positions)
    counts["pending_protective_stops"] = len(pending)
    return positions, pending, counts


def _resolve_pending_touches(
    tick_paths: Iterable[Path],
    *,
    pending: Iterable[PendingTouch],
    start: datetime,
    end: datetime,
    tick_size: float,
) -> None:
    by_minute: dict[str, list[PendingTouch]] = defaultdict(list)
    for touch in pending:
        by_minute[touch.minute].append(touch)
    unresolved = sum(len(value) for value in by_minute.values())
    if not unresolved:
        return
    for path in tick_paths:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                event_time = str(row["event_time"])
                minute = _minute_key(event_time)
                cases = by_minute.get(minute)
                if not cases:
                    continue
                bid_ticks = float(row["bid"]) / tick_size
                ask_ticks = float(row["ask"]) / tick_size
                for touch in cases:
                    if touch.result.get("touch_outcome"):
                        continue
                    executable = bid_ticks if touch.side == "LONG" else ask_ticks
                    target_hit = (
                        False
                        if touch.target_ticks is None
                        else executable >= touch.target_ticks
                        if touch.side == "LONG"
                        else executable <= touch.target_ticks
                    )
                    stop_hit = executable <= touch.stop_ticks if touch.side == "LONG" else executable >= touch.stop_ticks
                    if not (target_hit or stop_hit):
                        continue
                    touch.result.update(
                        touch_outcome="TARGET_FIRST" if target_hit else "STOP_FIRST",
                        touch_event_time=event_time,
                        touch_price_ticks=_round(executable),
                    )
                    unresolved -= 1
                if unresolved == 0:
                    return


def _finalize_barriers(
    rows: list[dict[str, Any]], *, slippage_ticks: float, commission_ticks: float
) -> dict[str, Any]:
    outcome_transitions: Counter[str] = Counter()
    action_transitions: Counter[str] = Counter()
    side_deltas: dict[str, list[float]] = defaultdict(list)
    candidate_side_deltas: dict[str, list[float]] = defaultdict(list)
    spread_side_deltas: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        corrected_nets: dict[str, float | None] = {}
        for side in ("long", "short"):
            value = row[side]
            outcome = value.pop("touch_outcome", None)
            if outcome:
                entry = float(value["corrected_entry_fill_ticks"])
                target = float(value["corrected_target_ticks"])
                stop = float(value["corrected_stop_ticks"])
                touch_price = float(value.pop("touch_price_ticks"))
                value["event_time"] = value.pop("touch_event_time")
                if outcome == "TARGET_FIRST":
                    exit_fill = target - slippage_ticks if side == "long" else target + slippage_ticks
                else:
                    # Stop orders can slip through their level; use the first
                    # recorded executable price when it is worse than the stop.
                    exit_fill = min(stop, touch_price) - slippage_ticks if side == "long" else max(stop, touch_price) + slippage_ticks
                net = exit_fill - entry if side == "long" else entry - exit_fill
                net -= 2 * commission_ticks
                value.update(
                    corrected_outcome=outcome,
                    corrected_exit_fill_ticks=_round(exit_fill),
                    corrected_net_ticks=_round(net),
                )
            elif value.get("corrected_outcome") is None:
                value["corrected_outcome"] = "TICK_TOUCH_NOT_REPRODUCED"
            old_net = value.get("old_net_ticks")
            new_net = value.get("corrected_net_ticks")
            if old_net is not None and new_net is not None:
                delta = float(new_net) - float(old_net)
                value["utility_delta_ticks"] = _round(delta)
                side_deltas[side.upper()].append(delta)
                candidate_side_deltas[
                    f"{row['candidate_id']}:{side.upper()}"
                ].append(delta)
                spread_side_deltas[
                    f"{row['spread_regime']}:{side.upper()}"
                ].append(delta)
            corrected_nets[side] = _optional_float(new_net)
            outcome_transitions[f"{side.upper()}:{value['old_outcome']}->{value['corrected_outcome']}"] += 1
        row["corrected_best_action"] = _best_action(corrected_nets)
        action_transitions[f"{row['old_best_action']}->{row['corrected_best_action']}"] += 1
    same = changed = invalid = 0
    for transition, count in action_transitions.items():
        old_action, new_action = transition.split("->", 1)
        if new_action == "DATA_INVALID":
            invalid += count
        elif old_action == new_action:
            same += count
        else:
            changed += count
    return {
        "row_count": len(rows),
        "best_action_summary": {
            "unchanged": same,
            "changed": changed,
            "corrected_data_invalid": invalid,
        },
        "outcome_transitions": dict(sorted(outcome_transitions.items())),
        "best_action_transitions": dict(sorted(action_transitions.items())),
        "utility_delta": _grouped_delta(side_deltas),
        "utility_delta_by_candidate_side": _grouped_delta(candidate_side_deltas),
        "utility_delta_by_entry_spread_side": _grouped_delta(spread_side_deltas),
    }


def _finalize_lifecycle(
    positions: Iterable[LifecyclePosition],
    *,
    quotes: Mapping[str, QuoteMinute],
    cutoff: datetime,
    tick_size: float,
    slippage_ticks: float,
    commission_ticks: float,
    indifference_margin: float,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    output: list[dict[str, Any]] = []
    transitions: Counter[str] = Counter()
    utility_deltas: dict[str, list[float]] = defaultdict(list)
    detailed_deltas: dict[str, list[float]] = defaultdict(list)
    for position in positions:
        stop_time = (
            datetime.fromisoformat(str(position.stop_touch.result["touch_event_time"]))
            if position.stop_touch and position.stop_touch.result.get("touch_event_time")
            else None
        )
        stop_price = (
            float(position.stop_touch.result["touch_price_ticks"])
            if position.stop_touch and position.stop_touch.result.get("touch_price_ticks")
            else None
        )
        stop_fill = None
        if stop_price is not None:
            stop_fill = (
                min(position.stop_ticks, stop_price) - slippage_ticks
                if position.side == "LONG"
                else max(position.stop_ticks, stop_price) + slippage_ticks
            )
        for old in position.old_rows:
            state = datetime.fromisoformat(str(old["state_checkpoint_time"]))
            corrected: dict[str, Any] = {
                "schema_version": 1,
                "source": "xauusd_tick_aware_lifecycle_correction",
                "split": str(old["split"]),
                "position_id": position.position_id,
                "entry_time": position.entry_time.isoformat(),
                "state_checkpoint_time": state.isoformat(),
                "side": position.side,
                "stop_candidate_id": str(old["stop_candidate_id"]),
                "elapsed_minutes": int(old["elapsed_minutes"]),
                "old_entry_fill_ticks": float(old["entry_fill_ticks"]),
                "corrected_entry_fill_ticks": _round(position.entry_fill_ticks),
                "old_protective_stop_ticks": float(old["protective_stop_ticks"]),
                "corrected_protective_stop_ticks": _round(position.stop_ticks),
                "entry_spread_regime": _spread_regime(
                    quotes.get(position.entry_time.isoformat())
                ),
                "labels": {},
            }
            stopped_before_state = stop_time is not None and stop_time < state
            close_now = None if stopped_before_state else _exit_net(
                position, state, quotes=quotes, tick_size=tick_size,
                slippage_ticks=slippage_ticks, commission_ticks=commission_ticks,
                stop_time=stop_time, stop_fill=stop_fill,
            )
            corrected["old_current_exit_fill_ticks"] = float(old["current_exit_fill_ticks"])
            corrected["old_unrealized_net_ticks"] = float(old["unrealized_net_ticks"])
            corrected["corrected_current_net_ticks"] = close_now
            for horizon_text, old_label in old["labels"].items():
                horizon = int(horizon_text)
                horizon_end = state + timedelta(minutes=horizon)
                if stopped_before_state:
                    new_label = {"action": "CENSORED", "comparison_ticks": None, "reason": "POSITION_STOPPED_BEFORE_STATE"}
                elif close_now is None or horizon_end >= cutoff:
                    new_label = {"action": "CENSORED", "comparison_ticks": None, "reason": "TICK_PATH_OR_HOLDOUT_BOUNDARY"}
                else:
                    hold_net = _exit_net(
                        position, horizon_end, quotes=quotes, tick_size=tick_size,
                        slippage_ticks=slippage_ticks, commission_ticks=commission_ticks,
                        stop_time=stop_time, stop_fill=stop_fill,
                    )
                    if hold_net is None:
                        new_label = {"action": "CENSORED", "comparison_ticks": None, "reason": "TICK_DATA_GAP"}
                    else:
                        comparison = hold_net - close_now
                        action = "HOLD_BETTER" if comparison > indifference_margin else "CLOSE_BETTER" if comparison < -indifference_margin else "INDIFFERENT"
                        new_label = {
                            "action": action,
                            "close_now_net_ticks": _round(close_now),
                            "hold_net_ticks": _round(hold_net),
                            "comparison_ticks": _round(comparison),
                            "reason": None,
                        }
                old_action = str(old_label["action"])
                transition = f"{horizon}:{position.side}:{old_action}->{new_label['action']}"
                transitions[transition] += 1
                old_comparison = _optional_float(old_label.get("comparison_ticks"))
                new_comparison = _optional_float(new_label.get("comparison_ticks"))
                if old_comparison is not None and new_comparison is not None:
                    delta = new_comparison - old_comparison
                    new_label["old_comparison_ticks"] = old_comparison
                    new_label["comparison_delta_ticks"] = _round(delta)
                    utility_deltas[f"{horizon}:{position.side}"].append(delta)
                    detailed_deltas[
                        f"{horizon}:{position.side}:{old['stop_candidate_id']}:"
                        f"{corrected['entry_spread_regime']}"
                    ].append(delta)
                corrected["labels"][horizon_text] = new_label
            output.append(corrected)
    by_horizon: dict[str, dict[str, int]] = defaultdict(
        lambda: {"unchanged": 0, "changed": 0, "to_censored": 0}
    )
    for transition, count in transitions.items():
        horizon, _side, actions = transition.split(":", 2)
        old_action, new_action = actions.split("->", 1)
        by_horizon[horizon][
            "unchanged" if old_action == new_action else "changed"
        ] += count
        if new_action == "CENSORED":
            by_horizon[horizon]["to_censored"] += count
    return output, {
        "row_count": len(output),
        "action_summary_by_horizon": dict(sorted(by_horizon.items())),
        "action_transitions": dict(sorted(transitions.items())),
        "comparison_delta": _grouped_delta(utility_deltas),
        "comparison_delta_by_horizon_side_stop_spread": _grouped_delta(
            detailed_deltas
        ),
    }


def _grouped_delta(groups: Mapping[str, list[float]]) -> dict[str, dict[str, Any]]:
    """Summarize signed M1-to-tick utility changes without hiding group counts."""

    return {
        key: {
            "count": len(values),
            "mean_ticks": _round(sum(values) / len(values)) if values else None,
            "sum_ticks": _round(sum(values)),
        }
        for key, values in sorted(groups.items())
    }


def _exit_net(
    position: LifecyclePosition,
    checkpoint: datetime,
    *,
    quotes: Mapping[str, QuoteMinute],
    tick_size: float,
    slippage_ticks: float,
    commission_ticks: float,
    stop_time: datetime | None,
    stop_fill: float | None,
) -> float | None:
    if stop_time is not None and stop_time < checkpoint and stop_fill is not None:
        exit_fill = stop_fill
    else:
        minute = checkpoint - timedelta(minutes=1)
        quote = quotes.get(minute.isoformat())
        if quote is None:
            return None
        exit_fill = quote.bid_close / tick_size - slippage_ticks if position.side == "LONG" else quote.ask_close / tick_size + slippage_ticks
    net = exit_fill - position.entry_fill_ticks if position.side == "LONG" else position.entry_fill_ticks - exit_fill
    return _round(net - 2 * commission_ticks)


def _write_dataset(
    *, target: Path, request: Mapping[str, Any], report: Mapping[str, Any],
    barrier_rows: Iterable[Mapping[str, Any]], lifecycle_rows: Iterable[Mapping[str, Any]],
) -> Path:
    if target.exists():
        raise FileExistsError(f"tick-correction dataset already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=target.parent) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        request_path.write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")
        report_path = temporary / "report.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        barrier_path = temporary / "barrier_corrections.jsonl.gz"
        lifecycle_path = temporary / "lifecycle_corrections.jsonl.gz"
        barrier_count = _write_gzip_rows(barrier_path, barrier_rows)
        lifecycle_count = _write_gzip_rows(lifecycle_path, lifecycle_rows)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_tick_aware_label_corrections",
            "dataset_id": request["dataset_id"],
            "request_sha256": _sha256(request_path),
            "report_sha256": _sha256(report_path),
            "files": {
                "barrier_corrections": {"path": barrier_path.name, "sha256": _sha256(barrier_path), "row_count": barrier_count},
                "lifecycle_corrections": {"path": lifecycle_path.name, "sha256": _sha256(lifecycle_path), "row_count": lifecycle_count},
            },
            "orders_enabled": False,
            "ml_training_performed": False,
            "holdout_opened": False,
        }
        (temporary / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        temporary.replace(target)
    return target / "manifest.json"


def _write_gzip_rows(path: Path, rows: Iterable[Mapping[str, Any]]) -> int:
    count = 0
    with _deterministic_gzip(path) as handle:
        for row in rows:
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")
            count += 1
    return count


@contextmanager
def _deterministic_gzip(path: Path) -> Iterator[io.TextIOWrapper]:
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as text:
                yield text


def _verified_barriers(root: Path) -> tuple[dict[str, Any], dict[str, Any], Path]:
    request, manifest = _read_json(root / "request.json"), _read_json(root / "manifest.json")
    if _sha256(root / "request.json") != manifest["request_sha256"]:
        raise ValueError("barrier request hash mismatch")
    record = manifest["files"]["barrier_labels"]
    path = root / str(record["path"])
    if _sha256(path) != record["sha256"]:
        raise ValueError("barrier label hash mismatch")
    return request, manifest, path


def _verified_lifecycle(root: Path) -> tuple[dict[str, Any], dict[str, Any], tuple[Path, ...]]:
    request, manifest = _read_json(root / "request.json"), _read_json(root / "manifest.json")
    if _sha256(root / "request.json") != manifest["request_sha256"]:
        raise ValueError("lifecycle request hash mismatch")
    paths: list[Path] = []
    for split in ("TRAIN", "VALIDATION", "TEST"):
        record = manifest["files"][split]
        path = root / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError(f"lifecycle {split} hash mismatch")
        paths.append(path)
    if manifest.get("holdout_file_opened") is not False:
        raise ValueError("lifecycle source does not prove sealed HOLDOUT")
    return request, manifest, tuple(paths)


def _verified_content_json(path: Path, label: str) -> dict[str, Any]:
    payload = _read_json(path)
    expected = payload.pop("content_sha256", None)
    if expected != _content_hash(payload):
        raise ValueError(f"{label} content hash mismatch")
    payload["content_sha256"] = expected
    return payload


def _validate_sources(
    *, tick_dataset: Path, tick_request: Mapping[str, Any], fidelity: Mapping[str, Any],
    barrier_request: Mapping[str, Any], lifecycle_request: Mapping[str, Any],
) -> None:
    if Path(str(fidelity["tick_dataset"])).resolve() != tick_dataset.resolve():
        raise ValueError("fidelity report used a different tick dataset")
    if fidelity.get("holdout_opened") or fidelity.get("orders_enabled"):
        raise ValueError("fidelity safety flags are invalid")
    for field in ("broker_name", "broker_server", "broker_symbol"):
        values = {str(value.get(field)) for value in (tick_request, barrier_request)}
        if len(values) != 1:
            raise ValueError(f"source {field} provenance differs")
    if tick_request.get("broker_pricing_type") != "STANDARD":
        raise ValueError("tick correction requires Standard pricing")
    if lifecycle_request.get("holdout_file_opened") is not False:
        raise ValueError("lifecycle request does not prove sealed HOLDOUT")


def _best_action(nets: Mapping[str, float | None]) -> str:
    long, short = nets.get("long"), nets.get("short")
    if long is None and short is None:
        return "DATA_INVALID"
    if (long or 0.0) <= 0 and (short or 0.0) <= 0:
        return "NO_EDGE"
    return "GOOD_LONG" if short is None or (long is not None and long >= short) else "GOOD_SHORT"


def _spread_regime(quote: QuoteMinute | None) -> str:
    if quote is None:
        return "MISSING"
    if quote.spread_max_points <= 10.0:
        return "NORMAL_LE_10"
    if quote.spread_max_points <= 24.0:
        return "ELEVATED_11_TO_24"
    return "WIDE_GT_24"


def _minute_key(event_time: str) -> str:
    return event_time[:16] + ":00+00:00"


def _optional_float(value: object) -> float | None:
    return None if value is None else float(value)


def _round(value: float) -> float:
    return round(float(value), 6)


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


def _content_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticks", type=Path, required=True)
    parser.add_argument("--fidelity-report", type=Path, required=True)
    parser.add_argument("--barrier-labels", type=Path, required=True)
    parser.add_argument("--lifecycle-dataset", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest_path = build_tick_correction_dataset(
            tick_dataset=args.ticks, fidelity_report=args.fidelity_report,
            barrier_labels=args.barrier_labels,
            lifecycle_dataset=args.lifecycle_dataset, dataset_id=args.dataset_id,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"tick correction failed safely: {exc}", file=sys.stderr)
        return 2
    barrier = report["barrier_comparison"]
    lifecycle = report["lifecycle_comparison"]
    print(
        f"tick correction barrier_rows={barrier['row_count']} "
        f"lifecycle_rows={lifecycle['row_count']} "
        f"ticks={report['tick_quality']['tick_count']}"
    )
    print("holdout_opened=False ml_training=False orders=False")
    print(f"wrote tick correction dataset {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
