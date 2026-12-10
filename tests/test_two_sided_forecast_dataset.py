"""Tests for development-only independent LONG/SHORT forecast targets."""

from __future__ import annotations

import gzip
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.two_sided_forecast_datasets import (
    write_two_sided_forecast_dataset,
)
from trading_app.research.two_sided_forecast_labels import (
    ForecastLabelConfig,
    WalkForwardFold,
    build_two_sided_forecast_row,
)


@dataclass
class _Quote:
    bid_open: float
    bid_high: float
    bid_low: float
    bid_close: float
    ask_open: float
    ask_high: float
    ask_low: float
    ask_close: float


class TwoSidedForecastDatasetTests(TestCase):
    def test_rising_path_rewards_long_and_penalizes_short_after_costs(self) -> None:
        checkpoint = datetime(2026, 4, 10, 9, tzinfo=UTC)
        row, reason = build_two_sided_forecast_row(
            _feature(checkpoint),
            quotes=_quotes(checkpoint, [100.0, 100.2, 100.4, 100.6]),
            config=_config(),
            folds=_folds(),
        )
        self.assertIsNone(reason)
        assert row is not None
        self.assertGreater(row["long"]["horizons"]["4"]["horizon_close_net_ticks"], 0)
        self.assertLess(row["short"]["horizons"]["4"]["horizon_close_net_ticks"], 0)
        self.assertEqual(row["estimated_round_trip_cost_ticks"], 4.0)

    def test_falling_path_rewards_short_without_requiring_timeframe_alignment(self) -> None:
        checkpoint = datetime(2026, 5, 10, 9, tzinfo=UTC)
        feature = _feature(checkpoint)
        feature["features"]["d1_trend_direction"] = 1
        row, _ = build_two_sided_forecast_row(
            feature,
            quotes=_quotes(checkpoint, [100.0, 99.8, 99.6, 99.4]),
            config=_config(),
            folds=_folds(),
        )
        assert row is not None
        self.assertGreater(row["short"]["horizons"]["4"]["horizon_close_net_ticks"], 0)
        self.assertLess(row["long"]["horizons"]["4"]["horizon_close_net_ticks"], 0)

    def test_missing_executable_minute_censors_the_checkpoint(self) -> None:
        checkpoint = datetime(2026, 4, 10, 9, tzinfo=UTC)
        quotes = _quotes(checkpoint, [100.0, 100.2, 100.4, 100.6])
        del quotes[(checkpoint + timedelta(minutes=2)).isoformat()]
        row, reason = build_two_sided_forecast_row(
            _feature(checkpoint), quotes=quotes, config=_config(), folds=_folds()
        )
        self.assertIsNone(row)
        self.assertEqual(reason, "EXECUTABLE_PATH_MINUTE_MISSING")

    def test_stop_touch_and_fold_boundary_are_horizon_specific(self) -> None:
        checkpoint = datetime(2026, 4, 30, 23, 57, tzinfo=UTC)
        row, _ = build_two_sided_forecast_row(
            _feature(checkpoint, average_range=4),
            quotes=_quotes(checkpoint, [100.0, 99.7, 99.5, 99.3]),
            config=_config(),
            folds=_folds(),
        )
        assert row is not None
        long_stop = row["long"]["horizons"]["4"]["protective_stop_paths"][0]
        short_stop = row["short"]["horizons"]["4"]["protective_stop_paths"][0]
        self.assertTrue(long_stop["touched"])
        self.assertFalse(short_stop["touched"])
        self.assertEqual(row["fold_roles"]["2"]["fold_1"], "TRAIN")
        self.assertEqual(row["fold_roles"]["4"]["fold_1"], "EXCLUDED")

    def test_storage_is_immutable_compressed_and_safety_bound(self) -> None:
        flags = {
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "pnl_calculated": False,
            "orders_enabled": False,
        }
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = write_two_sided_forecast_dataset(
                output_root=root,
                dataset_id="forecast-01",
                request={"source": "test", **flags},
                quality_report={"source": "test", **flags},
                rows=[{"checkpoint_time": "2026-04-01T00:00:00+00:00"}],
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["files"]["forecast_rows"]["row_count"], 1)
            with gzip.open(manifest_path.parent / "forecast_rows.jsonl.gz", "rt") as handle:
                self.assertEqual(json.loads(handle.readline())["checkpoint_time"], "2026-04-01T00:00:00+00:00")
            with self.assertRaises(FileExistsError):
                write_two_sided_forecast_dataset(
                    output_root=root,
                    dataset_id="forecast-01",
                    request={"source": "test", **flags},
                    quality_report={"source": "test", **flags},
                    rows=[],
                )


def _config() -> ForecastLabelConfig:
    return ForecastLabelConfig(
        tick_size=0.1,
        slippage_ticks_per_side=1,
        commission_ticks_per_side=0,
        horizons_minutes=(2, 4),
        stop_range_multipliers=(1.5, 2.0),
    )


def _feature(checkpoint: datetime, *, average_range: float = 2) -> dict:
    return {
        "checkpoint_time": checkpoint.isoformat(),
        "quality_state": "OK",
        "features": {
            "h1_avg_m1_range_ticks": average_range,
            "h1_trend_direction": -1,
            "h4_trend_direction": 1,
            "d1_trend_direction": -1,
        },
    }


def _quotes(checkpoint: datetime, bids: list[float]) -> dict[str, _Quote]:
    result = {}
    for offset, bid in enumerate(bids):
        ask = bid + 0.2
        result[(checkpoint + timedelta(minutes=offset)).isoformat()] = _Quote(
            bid_open=bid,
            bid_high=bid + 0.05,
            bid_low=bid - 0.05,
            bid_close=bid,
            ask_open=ask,
            ask_high=ask + 0.05,
            ask_low=ask - 0.05,
            ask_close=ask,
        )
    return result


def _folds() -> tuple[WalkForwardFold, ...]:
    return (
        WalkForwardFold(
            "fold_1",
            datetime(2026, 5, 1, tzinfo=UTC),
            datetime(2026, 5, 1, tzinfo=UTC),
            datetime(2026, 6, 1, tzinfo=UTC),
        ),
    )
