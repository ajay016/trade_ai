"""Tests for development-only tick-aware execution-label corrections."""

from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.services.tick_correction_dataset import (
    LifecyclePosition,
    PendingTouch,
    QuoteMinute,
    _build_barrier_side,
    _finalize_barriers,
    _finalize_lifecycle,
    _resolve_pending_touches,
    _write_dataset,
)


BASE = datetime(2026, 4, 6, 12, 0, tzinfo=UTC)


class TickCorrectionDatasetTests(TestCase):
    def test_real_ask_entry_and_tick_order_correct_barrier_outcome(self) -> None:
        quotes = {
            BASE.isoformat(): _quote(BASE, 100.00, 100.10),
            (BASE + timedelta(minutes=1)).isoformat(): _quote(
                BASE + timedelta(minutes=1), 100.00, 100.10,
                bid_high=100.25, bid_low=99.95,
            ),
        }
        side = _build_barrier_side(
            side="LONG", checkpoint=BASE, horizon=2,
            stop_distance=20, target_distance=10,
            old_side={"outcome": "AMBIGUOUS_SAME_BAR", "net_price_ticks": None},
            quotes=quotes, tick_size=0.01, slippage_ticks=1,
            commission_ticks=0,
        )
        touch = side.pop("_pending_touch")
        rows = [{
            "candidate_id": "candidate-a", "spread_regime": "NORMAL_LE_10",
            "old_best_action": "AMBIGUOUS", "corrected_best_action": None,
            "long": side,
            "short": {
                "old_outcome": "STOP_FIRST", "old_net_ticks": -5,
                "corrected_outcome": "TIMEOUT", "corrected_net_ticks": -3,
                "utility_delta_ticks": None,
            },
        }]
        with TemporaryDirectory() as name:
            tick_file = Path(name) / "ticks.jsonl.gz"
            _write_ticks(
                tick_file,
                [
                    (BASE + timedelta(minutes=1, seconds=1), 100.00, 100.10),
                    # Long target is reached before its corrected stop.
                    (BASE + timedelta(minutes=1, seconds=2), 100.22, 100.32),
                    (BASE + timedelta(minutes=1, seconds=3), 99.80, 99.90),
                ],
            )
            _resolve_pending_touches(
                [tick_file], pending=[touch], start=BASE,
                end=BASE + timedelta(minutes=2), tick_size=0.01,
            )
        report = _finalize_barriers(rows, slippage_ticks=1, commission_ticks=0)
        self.assertEqual(rows[0]["long"]["corrected_outcome"], "TARGET_FIRST")
        self.assertEqual(rows[0]["corrected_best_action"], "GOOD_LONG")
        self.assertEqual(report["row_count"], 1)

    def test_lifecycle_censors_state_after_tick_resolved_stop(self) -> None:
        quotes = {
            BASE.isoformat(): _quote(BASE, 100.00, 100.10),
            (BASE + timedelta(minutes=1)).isoformat(): _quote(
                BASE + timedelta(minutes=1), 99.70, 99.80,
            ),
        }
        stop_touch = PendingTouch(
            minute=BASE.isoformat(), side="LONG", target_ticks=None,
            stop_ticks=9990,
            result={
                "touch_outcome": "STOP_FIRST",
                "touch_event_time": (BASE + timedelta(seconds=30)).isoformat(),
                "touch_price_ticks": 9985,
            },
        )
        old_row = {
            "split": "TEST", "position_id": "p1", "entry_time": BASE.isoformat(),
            "state_checkpoint_time": (BASE + timedelta(minutes=1)).isoformat(),
            "side": "LONG", "stop_candidate_id": "stop-a", "elapsed_minutes": 1,
            "entry_fill_ticks": 10011, "protective_stop_ticks": 9991,
            "current_exit_fill_ticks": 10000, "unrealized_net_ticks": -11,
            "labels": {"1": {"action": "HOLD_BETTER", "comparison_ticks": 5}},
        }
        position = LifecyclePosition(
            position_id="p1", side="LONG", entry_time=BASE,
            stop_distance_ticks=20, old_rows=[old_row],
            entry_fill_ticks=10011, stop_ticks=9991, stop_touch=stop_touch,
        )
        rows, report = _finalize_lifecycle(
            [position], quotes=quotes, cutoff=BASE + timedelta(hours=1),
            tick_size=0.01, slippage_ticks=1, commission_ticks=0,
            indifference_margin=1,
        )
        self.assertEqual(rows[0]["labels"]["1"]["action"], "CENSORED")
        self.assertEqual(
            rows[0]["labels"]["1"]["reason"], "POSITION_STOPPED_BEFORE_STATE"
        )
        self.assertIn(
            "1:LONG:HOLD_BETTER->CENSORED", report["action_transitions"]
        )

    def test_atomic_artifact_records_hashes_and_safety_flags(self) -> None:
        with TemporaryDirectory() as name:
            target = Path(name) / "correction-01"
            manifest_path = _write_dataset(
                target=target,
                request={"dataset_id": "correction-01", "holdout_opened": False},
                report={"orders_enabled": False, "ml_training_performed": False},
                barrier_rows=[{"row": 1}], lifecycle_rows=[{"row": 2}],
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertFalse(manifest["holdout_opened"])
            self.assertFalse(manifest["orders_enabled"])
            self.assertFalse(manifest["ml_training_performed"])
            with self.assertRaises(FileExistsError):
                _write_dataset(
                    target=target, request={"dataset_id": "correction-01"},
                    report={}, barrier_rows=[], lifecycle_rows=[],
                )


def _quote(
    minute: datetime,
    bid: float,
    ask: float,
    *,
    bid_high: float | None = None,
    bid_low: float | None = None,
) -> QuoteMinute:
    return QuoteMinute(
        first_time=minute.isoformat(), last_time=(minute + timedelta(seconds=59)).isoformat(),
        bid_open=bid, bid_high=bid if bid_high is None else bid_high,
        bid_low=bid if bid_low is None else bid_low, bid_close=bid,
        ask_open=ask,
        ask_high=(bid if bid_high is None else bid_high) + (ask - bid),
        ask_low=(bid if bid_low is None else bid_low) + (ask - bid),
        ask_close=ask, spread_sum_points=(ask - bid) / 0.01,
        spread_max_points=(ask - bid) / 0.01,
    )


def _write_ticks(path: Path, rows: list[tuple[datetime, float, float]]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for timestamp, bid, ask in rows:
            handle.write(
                json.dumps(
                    {"event_time": timestamp.isoformat(), "bid": str(bid), "ask": str(ask)}
                )
                + "\n"
            )
