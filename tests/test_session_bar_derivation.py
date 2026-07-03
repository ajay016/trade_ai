"""Tests for ICMarkets session-aware H4/D1 derivation."""

from __future__ import annotations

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
from trading_app.data_storage.session_bars import sha256_file
from trading_app.research.session_resampling import resample_icmarkets_session_bars
from trading_app.schemas import CanonicalSymbol, MarketBar
from trading_app.services.session_bar_derivation import derive_session_bars

SUMMER_MIDNIGHT = datetime(2025, 6, 22, 21, 0, tzinfo=UTC)


class SessionResamplingTests(TestCase):
    def test_builds_summer_h4_and_d1_on_broker_midnight_boundaries(self) -> None:
        rows = _session_rows(SUMMER_MIDNIGHT, missing={500})
        resolver = lambda _value: timedelta(hours=3)

        h4 = resample_icmarkets_session_bars(rows, "H4", offset_resolver=resolver)
        d1 = resample_icmarkets_session_bars(rows, "D1", offset_resolver=resolver)

        self.assertEqual(h4.complete_bar_count, 6)
        self.assertEqual(d1.complete_bar_count, 1)
        self.assertEqual(h4.bars[0].bar.start_time, SUMMER_MIDNIGHT)
        self.assertEqual(h4.bars[0].source_m1_count, 180)
        self.assertEqual(h4.bars[0].expected_trading_minute_count, 180)
        self.assertEqual(d1.bars[0].source_m1_count, 1379)
        self.assertEqual(d1.bars[0].missing_trading_minute_count, 1)

    def test_winter_broker_midnight_is_2200_utc(self) -> None:
        winter_midnight = datetime(2025, 1, 5, 22, 0, tzinfo=UTC)
        rows = _session_rows(winter_midnight)

        result = resample_icmarkets_session_bars(
            rows,
            "D1",
            offset_resolver=lambda _value: timedelta(hours=2),
        )

        self.assertEqual(result.bars[0].bar.start_time, winter_midnight)

    def test_rejects_bar_with_more_than_declared_missing_minutes(self) -> None:
        rows = _session_rows(SUMMER_MIDNIGHT, missing=set(range(300, 310)))

        result = resample_icmarkets_session_bars(
            rows,
            "D1",
            maximum_missing_trading_minutes=5,
            offset_resolver=lambda _value: timedelta(hours=3),
        )

        self.assertEqual(result.complete_bar_count, 0)
        self.assertEqual(result.rejected_missing_minutes, 1)


class SessionBarDerivationServiceTests(TestCase):
    def test_writes_hash_bound_session_dataset(self) -> None:
        with TemporaryDirectory() as name:
            data_dir = Path(name)
            settings = Settings(
                broker_name="ICMarkets",
                broker_server="ICMarkets-Demo",
                data_dir=data_dir,
                mt5_history_time_offset_hours=3,
                mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST,
            )
            rows = _session_rows(SUMMER_MIDNIGHT, missing={500})
            source = _write_source(data_dir, rows)
            audit = _write_audit(data_dir, source / "request.json")

            manifest_path = derive_session_bars(
                settings,
                source_dataset=source,
                native_audit=audit,
                derivation_id="session-test-01",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )

            self.assertEqual(
                [row["complete_bar_count"] for row in manifest["results"]],
                [6, 1],
            )
            self.assertEqual(request["native_audit_sha256"], sha256_file(audit))
            self.assertFalse(request["orders_enabled"])
            self.assertFalse(request["ml_training_performed"])
            with self.assertRaises(FileExistsError):
                derive_session_bars(
                    settings,
                    source_dataset=source,
                    native_audit=audit,
                    derivation_id="session-test-01",
                )


def _session_rows(
    midnight_utc: datetime,
    *,
    missing: set[int] | None = None,
) -> list[MarketBar]:
    missing = missing or set()
    rows = []
    for minute in range(60, 1440):
        if minute in missing:
            continue
        start = midnight_utc + timedelta(minutes=minute)
        value = Decimal("2300") + Decimal(minute) / Decimal("100")
        rows.append(
            MarketBar(
                canonical_symbol=CanonicalSymbol.XAUUSD,
                broker_symbol="XAUUSD",
                timeframe="M1",
                start_time=start,
                retrieved_at=midnight_utc + timedelta(days=2),
                open=value,
                high=value + Decimal("0.20"),
                low=value - Decimal("0.10"),
                close=value + Decimal("0.05"),
                tick_volume=10,
                spread_points=10,
                real_volume=Decimal("0"),
            )
        )
    return rows


def _write_source(data_dir: Path, bars: list[MarketBar]) -> Path:
    dataset_id = "session-source"
    request = {
        "source": "mt5_bar_history",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "account_type": "demo",
        "canonical_symbol": "XAUUSD",
        "broker_symbol": "XAUUSD",
        "timeframe": "M1",
        "requested_start": SUMMER_MIDNIGHT,
        "requested_end": SUMMER_MIDNIGHT + timedelta(days=1),
        "chunk_days": 1,
        "history_time_offset_hours": 3,
        "history_time_offset_mode": "ICMARKETS_US_DST",
    }
    root = prepare_dataset_request(data_dir=data_dir, dataset_id=dataset_id, request=request)
    write_bar_chunk(
        dataset_root=root,
        dataset_id=dataset_id,
        chunk_id="session-chunk-01",
        broker_name="ICMarkets",
        broker_server="ICMarkets-Demo",
        account_type="demo",
        bars=bars,
        quality=summarize_bar_chunk(
            bars,
            requested_start=SUMMER_MIDNIGHT,
            requested_end=SUMMER_MIDNIGHT + timedelta(days=1),
        ),
        requested_start=SUMMER_MIDNIGHT,
        requested_end=SUMMER_MIDNIGHT + timedelta(days=1),
        history_time_offset_hours=3,
        history_time_offset_mode="ICMARKETS_US_DST",
        specification=xauusd_specification(),
    )
    return root


def _write_audit(data_dir: Path, source_request: Path) -> Path:
    path = data_dir / "native-audit.json"
    payload = {
        "source": "mt5_native_bar_audit",
        "audit_id": "native-test-01",
        "source_request_sha256": sha256_file(source_request),
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD",
        "comparisons": [
            {"timeframe": "H4", "state": "OK"},
            {"timeframe": "D1", "state": "OK"},
        ],
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path
