"""Tests for tick-resolved M1 fidelity and barrier-order measurement."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.tick_history import (
    prepare_tick_dataset,
    summarize_ticks,
    write_tick_chunk,
)
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick
from trading_app.services.tick_m1_fidelity_audit import run_tick_m1_fidelity_audit


class TickM1FidelityAuditTests(TestCase):
    def test_resolves_m1_ambiguity_with_executable_tick_order(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            ticks = _tick_dataset(root)
            m1 = _m1_dataset(root)
            labels = _labels(root)
            report_path = run_tick_m1_fidelity_audit(
                tick_dataset=ticks,
                m1_dataset=m1,
                barrier_labels=labels,
                audit_id="fidelity-01",
                output_root=root / "research",
            )
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["minute_fidelity"]["bid_ohlc_field_match_rate"], 1.0)
            self.assertEqual(report["minute_fidelity"]["ask_ohlc_field_match_rate"], 1.0)
            self.assertEqual(
                report["ambiguous_label_resolution"]["outcomes"],
                {"STOP_FIRST": 1},
            )
            self.assertFalse(report["holdout_opened"])
            self.assertFalse(report["ml_training_performed"])
            self.assertFalse(report["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_tick_m1_fidelity_audit(
                    tick_dataset=ticks, m1_dataset=m1, barrier_labels=labels,
                    audit_id="fidelity-01", output_root=root / "research",
                )


def _tick_dataset(root: Path) -> Path:
    start = datetime(2026, 7, 1, tzinfo=UTC)
    dataset = prepare_tick_dataset(
        root=root / "ticks",
        dataset_id="ticks-01",
        request={
            "broker_name": "ICMarkets", "broker_server": "ICMarkets-Demo",
            "broker_symbol": "XAUUSD", "broker_pricing_type": "STANDARD",
            "requested_start": start, "requested_end": start + timedelta(days=1),
            "tick_time_rule": "BROKER_SEASONAL_OFFSET",
        },
    )
    rows = [
        _tick(start, "100.00", "100.10"),
        _tick(start + timedelta(seconds=10), "99.00", "99.10"),
        _tick(start + timedelta(seconds=20), "101.00", "101.10"),
        _tick(start + timedelta(seconds=50), "100.50", "100.60"),
    ]
    write_tick_chunk(
        dataset_root=dataset, chunk_id="2026-07-01", ticks=rows,
        quality=summarize_ticks(rows), requested_start=start,
        requested_end=start + timedelta(days=1),
    )
    return dataset


def _m1_dataset(root: Path) -> Path:
    dataset = root / "m1"
    chunk = dataset / "chunks/day-01"
    chunk.mkdir(parents=True)
    start = datetime(2026, 7, 1, tzinfo=UTC)
    request = {
        "broker_name": "ICMarkets", "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD", "broker_pricing_type": "STANDARD",
    }
    (dataset / "request.json").write_text(json.dumps(request), encoding="utf-8")
    row = {
        "start_time": start.isoformat(), "open": "100.00", "high": "101.00",
        "low": "99.00", "close": "100.50", "spread_points": 10,
    }
    bars = chunk / "bars_m1.jsonl"
    bars.write_text(json.dumps(row) + "\n", encoding="utf-8")
    manifest = {
        "requested_start": start.isoformat(),
        "requested_end": (start + timedelta(days=1)).isoformat(),
        "quality": {"quality_state": "OK"},
        "files": {"bars": bars.name, "bars_sha256": _sha(bars)},
    }
    (chunk / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return dataset


def _labels(root: Path) -> Path:
    dataset = root / "labels"
    dataset.mkdir()
    request = {
        "broker_name": "ICMarkets", "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD", "point": "0.01", "tick_size": "0.01",
    }
    request_path = dataset / "request.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")
    row = {
        "checkpoint_time": "2026-07-01T00:00:00+00:00",
        "candidate_id": "candidate-a", "censor_reason": "COMPLETE",
        "long": {
            "outcome": "AMBIGUOUS_SAME_BAR", "event_time_minutes": 1,
            "target_price_ticks": "10100", "stop_price_ticks": "9900",
        },
        "short": {"outcome": "STOP_FIRST"},
    }
    labels = dataset / "barrier_labels.jsonl.gz"
    with gzip.open(labels, "wt", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")
    manifest = {
        "request_sha256": _sha(request_path),
        "files": {"barrier_labels": {"path": labels.name, "sha256": _sha(labels)}},
    }
    (dataset / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return dataset


def _tick(time: datetime, bid: str, ask: str) -> HistoricalMarketTick:
    return HistoricalMarketTick(
        canonical_symbol=CanonicalSymbol.XAUUSD, broker_symbol="XAUUSD",
        event_time=time, retrieved_at=time + timedelta(days=1),
        bid=Decimal(bid), ask=Decimal(ask), flags=6,
    )


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
