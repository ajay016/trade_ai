"""Tests for protocol-bound generation-two feature and tick-label rows."""

from __future__ import annotations

import gzip
import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.services.generation2_development_dataset import (
    BarrierCase,
    PositionCase,
    _barrier_side,
    _finalize_barriers,
    _fold_roles,
    _iter_lifecycle_rows,
    _write_dataset,
)
from trading_app.services.tick_correction_dataset import (
    QuoteMinute,
    _resolve_pending_touches,
)


BASE = datetime(2026, 4, 6, 12, tzinfo=UTC)


class Generation2DevelopmentDatasetTests(TestCase):
    def test_fold_roles_preserve_time_and_purge_crossing_labels(self) -> None:
        self.assertEqual(
            _fold_roles(datetime(2026, 4, 20, tzinfo=UTC), 240),
            {"fold_1": "TRAIN", "fold_2": "TRAIN"},
        )
        self.assertEqual(
            _fold_roles(datetime(2026, 5, 20, tzinfo=UTC), 60),
            {"fold_1": "VALIDATION", "fold_2": "TRAIN"},
        )
        self.assertEqual(
            _fold_roles(datetime(2026, 4, 30, 23, 59, tzinfo=UTC), 5)["fold_1"],
            "EXCLUDED",
        )

    def test_barrier_uses_real_ask_entry_and_ordered_bid_exit(self) -> None:
        quotes = {
            BASE.isoformat(): _quote(BASE, 100.00, 100.10, high=100.05, low=99.99),
            (BASE + timedelta(minutes=1)).isoformat(): _quote(
                BASE + timedelta(minutes=1), 100.00, 100.10,
                high=100.30, low=99.80,
            ),
        }
        value = _barrier_side(
            side="LONG", checkpoint=BASE, horizon=2,
            stop_distance=20, target_distance=10,
            quotes=quotes, tick_size=0.01, slippage_ticks=1,
        )
        pending = value.pop("_pending")
        with TemporaryDirectory() as name:
            path = Path(name) / "ticks.jsonl.gz"
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                for seconds, bid in ((1, 100.00), (2, 100.22), (3, 99.80)):
                    handle.write(json.dumps({
                        "event_time": (BASE + timedelta(minutes=1, seconds=seconds)).isoformat(),
                        "bid": str(bid), "ask": str(bid + 0.10),
                    }) + "\n")
            _resolve_pending_touches(
                [path], pending=[pending], start=BASE,
                end=BASE + timedelta(minutes=2), tick_size=0.01,
            )
        rows, quality = _finalize_barriers(
            [BarrierCase(BASE, "candidate", 2, 20, 10, value, {"outcome": "CENSORED"})],
            slippage_ticks=1,
        )
        self.assertEqual(value["entry_fill_ticks"], 10011)
        self.assertEqual(value["outcome"], "TARGET_FIRST")
        self.assertEqual(rows[0]["best_action"], "GOOD_LONG")
        self.assertEqual(quality["LONG:TARGET_FIRST"], 1)

    def test_lifecycle_rows_reference_past_features_and_tick_close(self) -> None:
        quotes = {}
        features = {}
        for minute in range(71):
            time = BASE + timedelta(minutes=minute)
            quotes[time.isoformat()] = _quote(time, 100 + minute * 0.01, 100.10 + minute * 0.01)
            if minute % 5 == 0:
                features[time.isoformat()] = {"quality_state": "OK", "features": {}}
        position = PositionCase(
            position_id="p1", entry_time=BASE, side="LONG",
            stop_candidate_id="stop-a", entry_fill=10011,
            stop_ticks=9900, maximum_end=BASE + timedelta(minutes=70),
            stop_touch=None,
        )
        quality: Counter[str] = Counter()
        rows = list(
            _iter_lifecycle_rows(
                [position], quotes=quotes, features=features,
                development_end=BASE + timedelta(days=1), tick_size=0.01,
                slippage_ticks=1, quality=quality,
            )
        )
        self.assertGreater(len(rows), 5)
        first = rows[0]
        self.assertEqual(first["state_feature_checkpoint_time"], (BASE + timedelta(minutes=5)).isoformat())
        self.assertNotIn("features", first)
        self.assertIn(first["labels"]["5"]["action"], {"HOLD_BETTER", "CLOSE_BETTER", "INDIFFERENT"})

    def test_writer_hashes_three_files_and_marks_holdout_closed(self) -> None:
        with TemporaryDirectory() as name:
            target = Path(name) / "dataset"
            quality: Counter[str] = Counter({"rows": 1})
            manifest_path = _write_dataset(
                target=target,
                request={"source": "test", "dataset_id": "dataset"},
                report={},
                feature_rows=[{"a": 1}],
                barrier_rows=[{"b": 2}],
                lifecycle_rows=[{"c": 3}],
                lifecycle_quality=quality,
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(set(manifest["files"]), {"features", "barrier_labels", "lifecycle_labels"})
            self.assertFalse(manifest["holdout_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])


def _quote(
    minute: datetime,
    bid: float,
    ask: float,
    *,
    high: float | None = None,
    low: float | None = None,
) -> QuoteMinute:
    spread = ask - bid
    return QuoteMinute(
        first_time=minute.isoformat(),
        last_time=(minute + timedelta(seconds=59)).isoformat(),
        bid_open=bid,
        bid_high=bid if high is None else high,
        bid_low=bid if low is None else low,
        bid_close=bid,
        ask_open=ask,
        ask_high=(bid if high is None else high) + spread,
        ask_low=(bid if low is None else low) + spread,
        ask_close=ask,
        spread_sum_points=spread / 0.01,
        spread_max_points=spread / 0.01,
    )
