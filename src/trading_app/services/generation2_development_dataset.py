"""Build protocol-bound M1 features and tick-accurate XAUUSD development labels."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import math
import sys
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Mapping

from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.data_storage.multifidelity_protocols import load_multifidelity_protocol
from trading_app.research.broker_profiles import BrokerResearchProfile, research_profile_for
from trading_app.research.features import (
    DEFAULT_FEATURE_WINDOWS,
    M1FeatureSeries,
    feature_names,
    generate_m1_feature_rows,
)
from trading_app.services.tick_correction_dataset import (
    PendingTouch,
    QuoteMinute,
    _load_quote_minutes,
    _resolve_pending_touches,
)
from trading_app.config import Settings, load_settings


@dataclass(slots=True)
class BarrierCase:
    checkpoint: datetime
    candidate_id: str
    horizon: int
    stop_distance: float
    target_distance: float
    long: dict[str, Any]
    short: dict[str, Any]


@dataclass(slots=True)
class PositionCase:
    position_id: str
    entry_time: datetime
    side: str
    stop_candidate_id: str
    entry_fill: float
    stop_ticks: float
    maximum_end: datetime
    stop_touch: PendingTouch | None


def build_generation2_development_dataset(
    settings: Settings,
    *,
    protocol_path: Path,
    dataset_id: str,
    output_root: Path | None = None,
) -> Path:
    """Build the full pre-HOLDOUT development dataset and train no model."""

    protocol = load_multifidelity_protocol(protocol_path)
    _validate_settings(settings, protocol)
    m1_root = Path(str(protocol["source_inventory"]["m1"]["path"]))
    tick_root = Path(str(protocol["source_inventory"]["ticks"]["path"]))
    _verify_bound_sources(protocol, m1_root=m1_root, tick_root=tick_root)
    start = datetime.fromisoformat(str(protocol["chronology"]["tick_label_start"]))
    end = datetime.fromisoformat(
        str(protocol["chronology"]["development_end_exclusive"])
    )
    point = Decimal("0.01")
    tick_size = Decimal("0.01")
    series = _load_m1_series(m1_root, tick_size=tick_size, point=point)
    profile = research_profile_for(settings)
    features = _development_features(
        series, start=start, end=end, profile=profile
    )
    quotes, tick_paths, tick_quality = _load_quote_minutes(
        tick_root, start=start, end=end, point=float(point)
    )
    _require_feature_quote_overlap(features, quotes)

    slippage_ticks = 1.0
    barrier_cases, barrier_pending, barrier_build = _build_barrier_cases(
        features,
        quotes=quotes,
        end=end,
        tick_size=float(tick_size),
        slippage_ticks=slippage_ticks,
    )
    positions, position_pending, position_build = _build_positions(
        features,
        quotes=quotes,
        end=end,
        tick_size=float(tick_size),
        slippage_ticks=slippage_ticks,
    )
    _resolve_pending_touches(
        tick_paths,
        pending=barrier_pending + position_pending,
        start=start,
        end=end,
        tick_size=float(tick_size),
    )
    barrier_rows, barrier_quality = _finalize_barriers(
        barrier_cases, slippage_ticks=slippage_ticks
    )
    lifecycle_quality: Counter[str] = Counter()
    lifecycle_rows = _iter_lifecycle_rows(
        positions,
        quotes=quotes,
        features=features,
        development_end=end,
        tick_size=float(tick_size),
        slippage_ticks=slippage_ticks,
        quality=lifecycle_quality,
    )
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    request = {
        "schema_version": 1,
        "source": "xauusd_generation2_multifidelity_development_dataset",
        "dataset_id": dataset_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": protocol["protocol_sha256"],
        "m1_source": str(m1_root),
        "m1_request_sha256": _sha256(m1_root / "request.json"),
        "tick_source": str(tick_root),
        "tick_request_sha256": _sha256(tick_root / "request.json"),
        "development_start": start.isoformat(),
        "development_end_exclusive": end.isoformat(),
        "decision_interval_minutes": 5,
        "lifecycle_entry_interval_minutes": 60,
        "lifecycle_state_interval_minutes": 5,
        "maximum_holding_minutes": 240,
        "utility_horizons_minutes": [5, 15, 60],
        "barrier_candidates": [
            {"candidate_id": "volatility_15m_stop1_target15_h60", "lookback": 15, "stop_multiplier": 1.0, "target_multiplier": 1.5, "horizon": 60},
            {"candidate_id": "volatility_60m_stop1_target2_h240", "lookback": 60, "stop_multiplier": 1.0, "target_multiplier": 2.0, "horizon": 240},
        ],
        "lifecycle_stop_candidates": [
            {"candidate_id": "avg_range_60m_x1.5", "multiplier": 1.5},
            {"candidate_id": "avg_range_60m_x2", "multiplier": 2.0},
        ],
        "entry_and_exit_sides": "LONG_ASK_TO_BID_SHORT_BID_TO_ASK",
        "slippage_points_per_side": 1,
        "commission_per_lot_per_side": 0,
        "feature_windows_minutes": list(DEFAULT_FEATURE_WINDOWS),
        "feature_names": list(feature_names()),
        "holdout_rows_allowed": False,
        "orders_enabled": False,
        "ml_training_performed": False,
        "holdout_opened": False,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_generation2_development_quality",
        "dataset_id": dataset_id,
        "tick_quality": tick_quality,
        "feature_rows": len(features),
        "feature_quality_counts": dict(
            sorted(Counter(row["quality_state"] for row in features.values()).items())
        ),
        "barrier_build": dict(sorted(barrier_build.items())),
        "barrier_quality": dict(sorted(barrier_quality.items())),
        "position_build": dict(sorted(position_build.items())),
        "lifecycle_quality": lifecycle_quality,
        "fold_contract": protocol["development_validation"],
        "interpretation_limits": [
            "DEVELOPMENT_ONLY_NOT_FINAL_HOLDOUT",
            "OVERLAPPING_LABELS_ARE_NOT_PORTFOLIO_PNL",
            "M1_HISTORY_SUPPLIES_FEATURES_NOT_EXECUTABLE_LABELS",
            "NO_MODEL_TRAINING",
            "NO_ORDER_EXECUTION",
        ],
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    root = output_root or settings.data_dir / "features" / "xauusd" / "generation2_development"
    return _write_dataset(
        target=root / dataset_id,
        request=request,
        report=report,
        feature_rows=(features[key] for key in sorted(features)),
        barrier_rows=barrier_rows,
        lifecycle_rows=lifecycle_rows,
        lifecycle_quality=lifecycle_quality,
    )


def _load_m1_series(
    root: Path, *, tick_size: Decimal, point: Decimal
) -> M1FeatureSeries:
    manifests = discover_m1_chunk_manifests(root)

    def rows() -> Iterator[Any]:
        for manifest in manifests:
            _, values = load_verified_m1_chunk(manifest)
            yield from values

    return M1FeatureSeries.from_bars(rows(), tick_size=tick_size, point=point)


def _development_features(
    series: M1FeatureSeries,
    *,
    start: datetime,
    end: datetime,
    profile: BrokerResearchProfile,
) -> dict[str, dict[str, Any]]:
    selected: dict[str, dict[str, Any]] = {}
    for row in generate_m1_feature_rows(
        series, local_offset_resolver=profile.local_offset_resolver
    ):
        checkpoint = datetime.fromisoformat(str(row["checkpoint_time"]))
        if checkpoint >= end:
            break
        if start <= checkpoint and checkpoint.minute % 5 == 0:
            row["fold_roles"] = _fold_roles(checkpoint, horizon_minutes=0)
            selected[checkpoint.isoformat()] = row
    if not selected:
        raise ValueError("no five-minute M1 features overlap development ticks")
    return selected


def _build_barrier_cases(
    features: Mapping[str, Mapping[str, Any]],
    *,
    quotes: Mapping[str, QuoteMinute],
    end: datetime,
    tick_size: float,
    slippage_ticks: float,
) -> tuple[list[BarrierCase], list[PendingTouch], Counter[str]]:
    cases: list[BarrierCase] = []
    pending: list[PendingTouch] = []
    counts: Counter[str] = Counter()
    definitions = (
        ("volatility_15m_stop1_target15_h60", 15, 1.0, 1.5, 60),
        ("volatility_60m_stop1_target2_h240", 60, 1.0, 2.0, 240),
    )
    for key in sorted(features):
        feature = features[key]
        checkpoint = datetime.fromisoformat(key)
        if feature["quality_state"] != "OK" or key not in quotes:
            counts["checkpoint_unusable"] += 1
            continue
        values = feature["features"]
        for candidate_id, lookback, stop_x, target_x, horizon in definitions:
            if checkpoint + timedelta(minutes=horizon) > end:
                counts["candidate_crosses_development_end"] += 1
                continue
            average_ratio = values.get(f"avg_range_{lookback}m")
            close_price = values.get("close_price")
            if average_ratio is None or close_price is None:
                counts["range_feature_missing"] += 1
                continue
            average_ticks = float(average_ratio) * float(close_price) / tick_size
            stop_distance = max(1, math.ceil(average_ticks * stop_x))
            target_distance = max(1, math.ceil(average_ticks * target_x))
            long = _barrier_side(
                side="LONG", checkpoint=checkpoint, horizon=horizon,
                stop_distance=stop_distance, target_distance=target_distance,
                quotes=quotes, tick_size=tick_size, slippage_ticks=slippage_ticks,
            )
            short = _barrier_side(
                side="SHORT", checkpoint=checkpoint, horizon=horizon,
                stop_distance=stop_distance, target_distance=target_distance,
                quotes=quotes, tick_size=tick_size, slippage_ticks=slippage_ticks,
            )
            for value in (long, short):
                touch = value.pop("_pending", None)
                if touch:
                    pending.append(touch)
            cases.append(
                BarrierCase(
                    checkpoint=checkpoint, candidate_id=candidate_id,
                    horizon=horizon, stop_distance=stop_distance,
                    target_distance=target_distance, long=long, short=short,
                )
            )
    counts["cases"] = len(cases)
    counts["pending_touches"] = len(pending)
    return cases, pending, counts


def _barrier_side(
    *, side: str, checkpoint: datetime, horizon: int,
    stop_distance: float, target_distance: float,
    quotes: Mapping[str, QuoteMinute], tick_size: float, slippage_ticks: float,
) -> dict[str, Any]:
    entry_quote = quotes.get(checkpoint.isoformat())
    if entry_quote is None:
        return {"outcome": "CENSORED", "censor_reason": "ENTRY_TICK_MISSING"}
    entry = entry_quote.ask_open / tick_size + slippage_ticks if side == "LONG" else entry_quote.bid_open / tick_size - slippage_ticks
    target = entry + target_distance if side == "LONG" else entry - target_distance
    stop = entry - stop_distance if side == "LONG" else entry + stop_distance
    result: dict[str, Any] = {
        "entry_fill_ticks": _round(entry), "target_ticks": _round(target),
        "stop_ticks": _round(stop), "outcome": None,
    }
    last: QuoteMinute | None = None
    for offset in range(horizon):
        minute = checkpoint + timedelta(minutes=offset)
        quote = quotes.get(minute.isoformat())
        if quote is None:
            result.update(outcome="CENSORED", censor_reason="TICK_MINUTE_MISSING", event_time=minute.isoformat())
            return result
        last = quote
        target_hit = quote.bid_high / tick_size >= target if side == "LONG" else quote.ask_low / tick_size <= target
        stop_hit = quote.bid_low / tick_size <= stop if side == "LONG" else quote.ask_high / tick_size >= stop
        if target_hit or stop_hit:
            result["_pending"] = PendingTouch(
                minute=minute.isoformat(), side=side,
                target_ticks=target, stop_ticks=stop, result=result,
            )
            return result
    assert last is not None
    exit_fill = last.bid_close / tick_size - slippage_ticks if side == "LONG" else last.ask_close / tick_size + slippage_ticks
    net = exit_fill - entry if side == "LONG" else entry - exit_fill
    result.update(
        outcome="TIMEOUT", exit_fill_ticks=_round(exit_fill),
        net_ticks=_round(net),
        event_time=(checkpoint + timedelta(minutes=horizon)).isoformat(),
        censor_reason=None,
    )
    return result


def _finalize_barriers(
    cases: Iterable[BarrierCase], *, slippage_ticks: float
) -> tuple[list[dict[str, Any]], Counter[str]]:
    rows: list[dict[str, Any]] = []
    quality: Counter[str] = Counter()
    for case in cases:
        for side_name, value in (("LONG", case.long), ("SHORT", case.short)):
            touch = value.pop("touch_outcome", None)
            if touch:
                price = float(value.pop("touch_price_ticks"))
                value["event_time"] = value.pop("touch_event_time")
                target, stop, entry = (
                    float(value["target_ticks"]), float(value["stop_ticks"]),
                    float(value["entry_fill_ticks"]),
                )
                if touch == "TARGET_FIRST":
                    exit_fill = target - slippage_ticks if side_name == "LONG" else target + slippage_ticks
                else:
                    exit_fill = min(stop, price) - slippage_ticks if side_name == "LONG" else max(stop, price) + slippage_ticks
                net = exit_fill - entry if side_name == "LONG" else entry - exit_fill
                value.update(
                    outcome=touch, exit_fill_ticks=_round(exit_fill),
                    net_ticks=_round(net), censor_reason=None,
                )
            elif value.get("outcome") is None:
                value.update(outcome="CENSORED", censor_reason="TOUCH_NOT_REPRODUCED")
            quality[f"{side_name}:{value['outcome']}"] += 1
        long_net = _optional_float(case.long.get("net_ticks"))
        short_net = _optional_float(case.short.get("net_ticks"))
        rows.append({
            "schema_version": 1,
            "source": "xauusd_generation2_tick_barrier_label",
            "checkpoint_time": case.checkpoint.isoformat(),
            "candidate_id": case.candidate_id,
            "max_horizon_minutes": case.horizon,
            "stop_distance_ticks": case.stop_distance,
            "target_distance_ticks": case.target_distance,
            "best_action": _best_action(long_net, short_net),
            "long": case.long,
            "short": case.short,
            "feature_checkpoint_time": case.checkpoint.isoformat(),
            "fold_roles": _fold_roles(case.checkpoint, case.horizon),
        })
    quality["rows"] = len(rows)
    return rows, quality


def _build_positions(
    features: Mapping[str, Mapping[str, Any]],
    *, quotes: Mapping[str, QuoteMinute], end: datetime,
    tick_size: float, slippage_ticks: float,
) -> tuple[list[PositionCase], list[PendingTouch], Counter[str]]:
    positions: list[PositionCase] = []
    pending: list[PendingTouch] = []
    counts: Counter[str] = Counter()
    for key in sorted(features):
        checkpoint = datetime.fromisoformat(key)
        if checkpoint.minute != 0 or checkpoint + timedelta(minutes=240) > end:
            continue
        feature, quote = features[key], quotes.get(key)
        if feature["quality_state"] != "OK" or quote is None:
            counts["entry_unusable"] += 1
            continue
        values = feature["features"]
        average_ratio, close_price = values.get("avg_range_60m"), values.get("close_price")
        if average_ratio is None or close_price is None:
            counts["range_missing"] += 1
            continue
        average_ticks = float(average_ratio) * float(close_price) / tick_size
        for candidate_id, multiplier in (("avg_range_60m_x1.5", 1.5), ("avg_range_60m_x2", 2.0)):
            distance = max(1, math.ceil(average_ticks * multiplier))
            for side in ("LONG", "SHORT"):
                entry = quote.ask_open / tick_size + slippage_ticks if side == "LONG" else quote.bid_open / tick_size - slippage_ticks
                stop = entry - distance if side == "LONG" else entry + distance
                touch = _first_stop_minute(
                    checkpoint, side=side, stop=stop, quotes=quotes,
                    end=checkpoint + timedelta(minutes=240), tick_size=tick_size,
                )
                position = PositionCase(
                    position_id=f"{checkpoint.isoformat()}|{side}|{candidate_id}",
                    entry_time=checkpoint, side=side,
                    stop_candidate_id=candidate_id, entry_fill=entry,
                    stop_ticks=stop,
                    maximum_end=checkpoint + timedelta(minutes=240),
                    stop_touch=touch,
                )
                positions.append(position)
                if touch:
                    pending.append(touch)
    counts["positions"] = len(positions)
    counts["pending_stops"] = len(pending)
    return positions, pending, counts


def _first_stop_minute(
    start: datetime, *, side: str, stop: float,
    quotes: Mapping[str, QuoteMinute], end: datetime, tick_size: float,
) -> PendingTouch | None:
    minute = start
    while minute < end:
        quote = quotes.get(minute.isoformat())
        if quote is None:
            return None
        hit = quote.bid_low / tick_size <= stop if side == "LONG" else quote.ask_high / tick_size >= stop
        if hit:
            return PendingTouch(
                minute=minute.isoformat(), side=side,
                target_ticks=None, stop_ticks=stop,
            )
        minute += timedelta(minutes=1)
    return None


def _iter_lifecycle_rows(
    positions: Iterable[PositionCase],
    *, quotes: Mapping[str, QuoteMinute], features: Mapping[str, Mapping[str, Any]],
    development_end: datetime, tick_size: float, slippage_ticks: float,
    quality: Counter[str],
) -> Iterator[dict[str, Any]]:
    horizons = (5, 15, 60)
    margin = 1.0
    for position in positions:
        stop_time = datetime.fromisoformat(position.stop_touch.result["touch_event_time"]) if position.stop_touch and position.stop_touch.result.get("touch_event_time") else None
        stop_price = float(position.stop_touch.result["touch_price_ticks"]) if position.stop_touch and position.stop_touch.result.get("touch_price_ticks") else None
        stop_fill = None
        if stop_price is not None:
            stop_fill = min(position.stop_ticks, stop_price) - slippage_ticks if position.side == "LONG" else max(position.stop_ticks, stop_price) + slippage_ticks
        snapshots, termination = _position_snapshots(
            position, quotes=quotes, tick_size=tick_size,
            slippage_ticks=slippage_ticks, stop_time=stop_time,
            stop_fill=stop_fill,
        )
        for elapsed in range(5, 240, 5):
            state = position.entry_time + timedelta(minutes=elapsed)
            if termination and termination <= state:
                break
            snapshot = snapshots.get(state.isoformat())
            if snapshot is None or state.isoformat() not in features:
                quality["state_missing"] += 1
                break
            labels: dict[str, Any] = {}
            for horizon in horizons:
                horizon_end = state + timedelta(minutes=horizon)
                role = _fold_roles(state, horizon)
                if horizon_end > position.maximum_end or horizon_end > development_end:
                    label = {"action": "CENSORED", "reason": "CROSSES_DATASET_BOUNDARY"}
                elif termination and termination <= horizon_end and stop_fill is not None:
                    hold_net = _position_net(position, stop_fill)
                    label = _utility_label(snapshot["net_ticks"], hold_net, margin, "PROTECTIVE_STOP")
                else:
                    future = snapshots.get(horizon_end.isoformat())
                    label = (
                        {"action": "CENSORED", "reason": "FUTURE_TICK_CHECKPOINT_MISSING"}
                        if future is None
                        else _utility_label(snapshot["net_ticks"], future["net_ticks"], margin, "FIXED_HORIZON_CLOSE")
                    )
                label["fold_roles"] = role
                labels[str(horizon)] = label
                quality[f"label:{horizon}:{label['action']}"] += 1
            quality["rows"] += 1
            yield {
                "schema_version": 1,
                "source": "xauusd_generation2_tick_lifecycle_label",
                "position_id": position.position_id,
                "entry_time": position.entry_time.isoformat(),
                "state_checkpoint_time": state.isoformat(),
                "side": position.side,
                "stop_candidate_id": position.stop_candidate_id,
                "elapsed_minutes": elapsed,
                "entry_fill_ticks": _round(position.entry_fill),
                "protective_stop_ticks": _round(position.stop_ticks),
                "current_exit_fill_ticks": snapshot["exit_fill_ticks"],
                "unrealized_net_ticks": snapshot["net_ticks"],
                "observed_mfe_ticks": snapshot["mfe_ticks"],
                "observed_mae_ticks": snapshot["mae_ticks"],
                "distance_to_protective_stop_ticks": snapshot["distance_to_stop_ticks"],
                "entry_feature_checkpoint_time": position.entry_time.isoformat(),
                "state_feature_checkpoint_time": state.isoformat(),
                "labels": labels,
            }


def _position_snapshots(
    position: PositionCase, *, quotes: Mapping[str, QuoteMinute],
    tick_size: float, slippage_ticks: float,
    stop_time: datetime | None, stop_fill: float | None,
) -> tuple[dict[str, dict[str, float]], datetime | None]:
    snapshots: dict[str, dict[str, float]] = {}
    mfe = mae = 0.0
    minute = position.entry_time
    while minute < position.maximum_end:
        quote = quotes.get(minute.isoformat())
        if quote is None:
            return snapshots, minute
        if stop_time is not None and stop_time < minute + timedelta(minutes=1):
            return snapshots, minute + timedelta(minutes=1)
        if position.side == "LONG":
            mfe = max(mfe, quote.bid_high / tick_size - position.entry_fill)
            mae = max(mae, position.entry_fill - quote.bid_low / tick_size)
            exit_fill = quote.bid_close / tick_size - slippage_ticks
            distance = exit_fill - position.stop_ticks
        else:
            mfe = max(mfe, position.entry_fill - quote.ask_low / tick_size)
            mae = max(mae, quote.ask_high / tick_size - position.entry_fill)
            exit_fill = quote.ask_close / tick_size + slippage_ticks
            distance = position.stop_ticks - exit_fill
        checkpoint = minute + timedelta(minutes=1)
        snapshots[checkpoint.isoformat()] = {
            "exit_fill_ticks": _round(exit_fill),
            "net_ticks": _round(_position_net(position, exit_fill)),
            "mfe_ticks": _round(mfe),
            "mae_ticks": _round(mae),
            "distance_to_stop_ticks": _round(distance),
        }
        minute = checkpoint
    return snapshots, None


def _position_net(position: PositionCase, exit_fill: float) -> float:
    return exit_fill - position.entry_fill if position.side == "LONG" else position.entry_fill - exit_fill


def _utility_label(
    close_now: float, hold_net: float, margin: float, reason: str
) -> dict[str, Any]:
    comparison = hold_net - close_now
    action = "HOLD_BETTER" if comparison > margin else "CLOSE_BETTER" if comparison < -margin else "INDIFFERENT"
    return {
        "action": action,
        "close_now_net_ticks": _round(close_now),
        "hold_net_ticks": _round(hold_net),
        "comparison_ticks": _round(comparison),
        "hold_exit_reason": reason,
        "reason": None,
    }


def _fold_roles(checkpoint: datetime, horizon_minutes: int) -> dict[str, str]:
    """Assign chronological roles only when the complete label stays in a fold."""

    end = checkpoint + timedelta(minutes=horizon_minutes)
    may = datetime(2026, 5, 1, tzinfo=checkpoint.tzinfo)
    june = datetime(2026, 6, 1, tzinfo=checkpoint.tzinfo)
    development_end = datetime(2026, 7, 3, tzinfo=checkpoint.tzinfo)
    fold1 = "TRAIN" if checkpoint < may and end <= may else "VALIDATION" if checkpoint >= may and end <= june else "EXCLUDED"
    fold2 = "TRAIN" if checkpoint < june and end <= june else "VALIDATION" if checkpoint >= june and end <= development_end else "EXCLUDED"
    return {"fold_1": fold1, "fold_2": fold2}


def _require_feature_quote_overlap(
    features: Mapping[str, Any], quotes: Mapping[str, QuoteMinute]
) -> None:
    overlap = sum(key in quotes for key in features)
    if overlap < 1000:
        raise ValueError("too few feature checkpoints overlap verified ticks")


def _write_dataset(
    *, target: Path, request: Mapping[str, Any], report: dict[str, Any],
    feature_rows: Iterable[Mapping[str, Any]],
    barrier_rows: Iterable[Mapping[str, Any]],
    lifecycle_rows: Iterable[Mapping[str, Any]],
    lifecycle_quality: Counter[str],
) -> Path:
    if target.exists():
        raise FileExistsError(f"generation-two dataset already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=target.parent) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        request_path.write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")
        files: dict[str, Any] = {}
        for name, rows in (
            ("features", feature_rows),
            ("barrier_labels", barrier_rows),
            ("lifecycle_labels", lifecycle_rows),
        ):
            path = temporary / f"{name}.jsonl.gz"
            count = _write_rows(path, rows)
            files[name] = {"path": path.name, "sha256": _sha256(path), "row_count": count, "compressed_bytes": path.stat().st_size}
        report["lifecycle_quality"] = dict(sorted(lifecycle_quality.items()))
        report_path = temporary / "quality_report.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "source": request["source"],
            "dataset_id": request["dataset_id"],
            "request_sha256": _sha256(request_path),
            "quality_report_sha256": _sha256(report_path),
            "files": files,
            "holdout_opened": False,
            "ml_training_performed": False,
            "orders_enabled": False,
        }
        (temporary / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        temporary.replace(target)
    return target / "manifest.json"


def _write_rows(path: Path, rows: Iterable[Mapping[str, Any]]) -> int:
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


def _verify_bound_sources(
    protocol: Mapping[str, Any], *, m1_root: Path, tick_root: Path
) -> None:
    if _sha256(m1_root / "request.json") != protocol["source_inventory"]["m1"]["request_sha256"]:
        raise ValueError("generation-two M1 request hash mismatch")
    if _sha256(tick_root / "request.json") != protocol["source_inventory"]["ticks"]["request_sha256"]:
        raise ValueError("generation-two tick request hash mismatch")


def _validate_settings(settings: Settings, protocol: Mapping[str, Any]) -> None:
    expected = (protocol["broker_name"], protocol["broker_server"], protocol["broker_symbol"])
    actual = (settings.broker_name, settings.broker_server, settings.broker_symbol)
    if actual != expected or settings.account_type != "demo":
        raise ValueError("active settings differ from the generation-two ICMarkets demo protocol")


def _best_action(long: float | None, short: float | None) -> str:
    if long is None and short is None:
        return "DATA_INVALID"
    if (long or 0) <= 0 and (short or 0) <= 0:
        return "NO_EDGE"
    return "GOOD_LONG" if short is None or (long is not None and long >= short) else "GOOD_SHORT"


def _optional_float(value: object) -> float | None:
    return None if value is None else float(value)


def _round(value: float) -> float:
    return round(float(value), 6)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest_path = build_generation2_development_dataset(
            load_settings(args.env_file),
            protocol_path=args.protocol,
            dataset_id=args.dataset_id,
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"generation-two dataset failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        "generation-two development "
        f"features={manifest['files']['features']['row_count']} "
        f"barriers={manifest['files']['barrier_labels']['row_count']} "
        f"lifecycle={manifest['files']['lifecycle_labels']['row_count']}"
    )
    print("holdout_opened=False ml_training=False orders=False")
    print(f"wrote generation-two dataset {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
