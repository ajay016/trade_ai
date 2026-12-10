"""Tests for real version-two entry and continuation target rows."""

from __future__ import annotations

import gzip
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.dynamic_target_datasets import (
    write_dynamic_target_dataset,
)
from trading_app.research.dynamic_target_labels import (
    DevelopmentTargetConfig,
    RiskBoundaryProbe,
    build_dynamic_target_records,
)
from trading_app.research.two_sided_forecast_labels import WalkForwardFold
from trading_app.services.dynamic_target_development_dataset import _validate_context


@dataclass(frozen=True)
class _Quote:
    bid_open: float
    bid_high: float
    bid_low: float
    bid_close: float
    ask_open: float
    ask_high: float
    ask_low: float
    ask_close: float


class DynamicTargetDevelopmentLabelTests(TestCase):
    def test_builds_independent_entry_and_repeated_continuation_rows(self) -> None:
        checkpoint = datetime(2026, 4, 10, 9, tzinfo=UTC)
        features = _features(checkpoint, horizon=10)
        bundle, reason = build_dynamic_target_records(
            features[checkpoint.isoformat()],
            features_by_checkpoint=features,
            quotes=_quotes(checkpoint, [100 + 0.01 * minute for minute in range(11)]),
            config=_config(),
            folds=_folds(),
        )
        self.assertIsNone(reason)
        assert bundle is not None
        self.assertEqual(len(bundle.entry_rows), 4)
        self.assertEqual(len(bundle.continuation_rows), 4)
        long = next(
            row for row in bundle.entry_rows
            if row["side"] == "LONG" and row["risk_boundary_probe_id"] == "risk-1.5"
        )
        short = next(
            row for row in bundle.entry_rows
            if row["side"] == "SHORT" and row["risk_boundary_probe_id"] == "risk-1.5"
        )
        self.assertGreater(long["target"]["mfe_ticks"], 0)
        self.assertGreater(short["target"]["mae_ticks"], 0)
        self.assertTrue(
            all(row["target"]["recommended_action"] is None for row in bundle.continuation_rows)
        )

    def test_hard_stop_censors_a_later_recovery(self) -> None:
        checkpoint = datetime(2026, 4, 10, 9, tzinfo=UTC)
        features = _features(checkpoint, horizon=10)
        prefix = [100.0, 99.95, 99.9, 99.7]
        recovered = prefix + [100.5] * 7
        collapsed = prefix + [98.0] * 7
        first, _ = build_dynamic_target_records(
            features[checkpoint.isoformat()],
            features_by_checkpoint=features,
            quotes=_quotes(checkpoint, recovered),
            config=_config(single_probe=True),
            folds=_folds(),
        )
        second, _ = build_dynamic_target_records(
            features[checkpoint.isoformat()],
            features_by_checkpoint=features,
            quotes=_quotes(checkpoint, collapsed),
            config=_config(single_probe=True),
            folds=_folds(),
        )
        assert first is not None and second is not None
        long_first = next(row for row in first.entry_rows if row["side"] == "LONG")
        long_second = next(row for row in second.entry_rows if row["side"] == "LONG")
        self.assertEqual(long_first, long_second)
        self.assertTrue(long_first["target"]["hard_stop_touched"])
        self.assertIsNone(long_first["target"]["fixed_horizon_close_net_ticks"])

    def test_missing_minute_fails_closed_and_fold_crossing_is_excluded(self) -> None:
        checkpoint = datetime(2026, 4, 30, 23, 55, tzinfo=UTC)
        features = _features(checkpoint, horizon=10)
        quotes = _quotes(checkpoint, [100.0] * 11)
        missing = dict(quotes)
        del missing[(checkpoint + timedelta(minutes=4)).isoformat()]
        bundle, reason = build_dynamic_target_records(
            features[checkpoint.isoformat()],
            features_by_checkpoint=features,
            quotes=missing,
            config=_config(),
            folds=_folds(),
        )
        self.assertIsNone(bundle)
        self.assertEqual(reason, "EXECUTABLE_PATH_MINUTE_MISSING")
        complete, _ = build_dynamic_target_records(
            features[checkpoint.isoformat()],
            features_by_checkpoint=features,
            quotes=quotes,
            config=_config(),
            folds=_folds(),
        )
        assert complete is not None
        self.assertEqual(complete.entry_rows[0]["fold_roles"]["fold_1"], "EXCLUDED")


class DynamicTargetDevelopmentStorageTests(TestCase):
    def test_writes_immutable_nontrading_tables(self) -> None:
        flags = _flags()
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = write_dynamic_target_dataset(
                output_root=root,
                dataset_id="dynamic-01",
                request={"source": "test", **flags},
                quality_report={"source": "test", **flags},
                feature_rows=[_stored_feature()],
                entry_rows=[_stored_entry()],
                continuation_rows=[_stored_continuation()],
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["files"]["entry_targets"]["row_count"], 1)
            self.assertFalse(manifest["orders_enabled"])
            with gzip.open(
                manifest_path.parent / "continuation_targets.jsonl.gz",
                "rt",
                encoding="utf-8",
            ) as handle:
                self.assertIsNone(json.loads(handle.readline())["target"]["recommended_action"])
            with self.assertRaises(FileExistsError):
                write_dynamic_target_dataset(
                    output_root=root,
                    dataset_id="dynamic-01",
                    request={"source": "test", **flags},
                    quality_report={"source": "test", **flags},
                    feature_rows=[_stored_feature()],
                    entry_rows=[_stored_entry()],
                    continuation_rows=[_stored_continuation()],
                )

    def test_accepts_legacy_manifest_only_when_verified_request_is_safe(self) -> None:
        protocol = {
            "broker_name": "ICMarkets",
            "broker_server": "ICMarkets-Demo",
            "broker_symbol": "XAUUSD",
            "source_inventory": {"m1": {"path": "m1-source"}},
        }
        request = {
            "broker_name": "ICMarkets",
            "broker_server": "ICMarkets-Demo",
            "broker_symbol": "XAUUSD",
            "source_dataset": "m1-source",
            "holdout_opened": False,
            "orders_enabled": False,
        }
        _validate_context(protocol, request, {"source": "xauusd_multitimeframe_context"})
        request["holdout_opened"] = True
        with self.assertRaisesRegex(ValueError, "opened holdout"):
            _validate_context(
                protocol, request, {"source": "xauusd_multitimeframe_context"}
            )


def _config(*, single_probe: bool = False) -> DevelopmentTargetConfig:
    probes = (RiskBoundaryProbe("risk-1.5", 1.5),)
    if not single_probe:
        probes += (RiskBoundaryProbe("risk-2", 2.0),)
    return DevelopmentTargetConfig(
        tick_size=0.01,
        slippage_ticks_per_side=1,
        commission_ticks_per_side=0,
        maximum_horizon_minutes=10,
        continuation_interval_minutes=5,
        risk_boundary_probes=probes,
    )


def _features(checkpoint: datetime, *, horizon: int) -> dict[str, dict]:
    result = {}
    for minute in range(0, horizon + 1, 5):
        timestamp = (checkpoint + timedelta(minutes=minute)).isoformat()
        result[timestamp] = {
            "checkpoint_time": timestamp,
            "quality_state": "OK",
            "features": {"h1_avg_m1_range_ticks": 10.0},
        }
    return result


def _quotes(checkpoint: datetime, bids: list[float]) -> dict[str, _Quote]:
    result = {}
    for minute, bid in enumerate(bids):
        ask = bid + 0.02
        result[(checkpoint + timedelta(minutes=minute)).isoformat()] = _Quote(
            bid_open=bid,
            bid_high=bid + 0.01,
            bid_low=bid - 0.01,
            bid_close=bid,
            ask_open=ask,
            ask_high=ask + 0.01,
            ask_low=ask - 0.01,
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


def _flags() -> dict[str, bool]:
    return {
        "real_market_data_opened": True,
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }


def _stored_feature() -> dict:
    return {
        "record_type": "FEATURE_SNAPSHOT",
        "feature_checkpoint_time": "2026-04-01T00:00:00+00:00",
        "features": {"x": 1},
    }


def _stored_entry() -> dict:
    return {
        "record_type": "ENTRY_TARGET",
        "entry_time": "2026-04-01T00:00:00+00:00",
        "target": {"mfe_ticks": 2},
    }


def _stored_continuation() -> dict:
    return {
        "record_type": "CONTINUATION_TARGET",
        "checkpoint_time": "2026-04-01T00:05:00+00:00",
        "target": {"recommended_action": None, "best_exit_minute_label": None},
    }
