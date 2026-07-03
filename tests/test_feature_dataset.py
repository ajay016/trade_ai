"""Tests for past-only feature rows and immutable feature storage."""

from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_specification
from trading_app.config import HistoryOffsetMode, Settings
from trading_app.data_storage.bar_history import (
    prepare_dataset_request,
    summarize_bar_chunk,
    write_bar_chunk,
)
from trading_app.research.features import M1FeatureSeries, generate_m1_feature_rows
from trading_app.schemas import CanonicalSymbol, MarketBar
from trading_app.services.feature_dataset import build_m1_feature_dataset

START = datetime(2025, 6, 23, 8, 0, tzinfo=UTC)


class FeatureRowTests(TestCase):
    def test_future_bar_change_cannot_change_past_feature_row(self) -> None:
        original = [_bar(index) for index in range(8)]
        changed = list(original)
        changed[7] = _bar(
            7,
            open_price="9998.00",
            high="10000.00",
            low="9997.00",
            close="9999.99",
        )

        original_rows = list(
            generate_m1_feature_rows(
                _series(original),
                windows=(5,),
            )
        )
        changed_rows = list(
            generate_m1_feature_rows(
                _series(changed),
                windows=(5,),
            )
        )

        self.assertEqual(original_rows[5], changed_rows[5])
        self.assertNotEqual(original_rows[7], changed_rows[7])

    def test_missing_contiguous_history_degrades_window_features(self) -> None:
        rows = [_bar(0), _bar(1), _bar(2), _bar(10), _bar(11), _bar(12)]
        feature_rows = list(
            generate_m1_feature_rows(
                _series(rows),
                windows=(5,),
            )
        )

        final = feature_rows[-1]

        self.assertEqual(final["quality_state"], "DEGRADED")
        self.assertIsNone(final["features"]["sma_distance_5m"])
        self.assertEqual(
            final["missing_feature_reasons"],
            {
                "5m_contiguous_history_missing": 1,
            },
        )


class FeatureDatasetServiceTests(TestCase):
    def test_writes_compressed_immutable_dataset_without_training(self) -> None:
        with TemporaryDirectory() as name:
            data_dir = Path(name)
            settings = Settings(
                broker_name="ICMarkets",
                broker_server="ICMarkets-Demo",
                data_dir=data_dir,
                mt5_history_time_offset_hours=3,
                mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST,
            )
            source = _write_source(data_dir, [_bar(index) for index in range(12)])

            manifest_path = build_m1_feature_dataset(
                settings,
                source_dataset=source,
                dataset_id="features-test-01",
                windows=(5,),
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )
            features_path = manifest_path.parent / manifest["files"]["features"]["path"]
            with gzip.open(features_path, "rt", encoding="utf-8") as handle:
                rows = [json.loads(line) for line in handle]

            self.assertEqual(manifest["row_count"], 12)
            self.assertEqual(len(rows), 12)
            self.assertIn("sma_distance_5m", manifest["feature_names"])
            self.assertFalse(request["orders_enabled"])
            self.assertFalse(request["ml_training_performed"])
            self.assertIn("NO_TICK_MICROSTRUCTURE_FEATURES_YET", request["feature_limitations"])
            with self.assertRaises(FileExistsError):
                build_m1_feature_dataset(
                    settings,
                    source_dataset=source,
                    dataset_id="features-test-01",
                    windows=(5,),
                )


def _series(rows: list[MarketBar]) -> M1FeatureSeries:
    return M1FeatureSeries.from_bars(
        rows,
        tick_size=Decimal("0.01"),
        point=Decimal("0.01"),
    )


def _bar(
    offset: int,
    *,
    open_price: str = "2330.10",
    high: str = "2331.00",
    low: str = "2329.80",
    close: str = "2330.50",
) -> MarketBar:
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        timeframe="M1",
        start_time=START + timedelta(minutes=offset),
        retrieved_at=START + timedelta(days=1),
        open=Decimal(open_price),
        high=Decimal(high),
        low=Decimal(low),
        close=Decimal(close),
        tick_volume=100 + offset,
        spread_points=2,
        real_volume=Decimal("0"),
    )


def _write_source(data_dir: Path, bars: list[MarketBar]) -> Path:
    dataset_id = "feature-source"
    request = {
        "source": "mt5_bar_history",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "account_type": "demo",
        "canonical_symbol": "XAUUSD",
        "broker_symbol": "XAUUSD",
        "timeframe": "M1",
        "requested_start": START,
        "requested_end": START + timedelta(days=1),
        "chunk_days": 1,
        "history_time_offset_hours": 3,
        "history_time_offset_mode": "ICMARKETS_US_DST",
    }
    root = prepare_dataset_request(data_dir=data_dir, dataset_id=dataset_id, request=request)
    write_bar_chunk(
        dataset_root=root,
        dataset_id=dataset_id,
        chunk_id="feature-chunk-01",
        broker_name="ICMarkets",
        broker_server="ICMarkets-Demo",
        account_type="demo",
        bars=bars,
        quality=summarize_bar_chunk(
            bars,
            requested_start=START,
            requested_end=START + timedelta(days=1),
        ),
        requested_start=START,
        requested_end=START + timedelta(days=1),
        history_time_offset_hours=3,
        history_time_offset_mode="ICMARKETS_US_DST",
        specification=xauusd_specification(),
    )
    return root
