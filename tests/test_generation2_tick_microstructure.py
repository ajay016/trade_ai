"""Tests for past-only generation-two tick microstructure features."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_mt5_tick_history_collect import _tick
from tests.test_multifidelity_protocol import (
    _correction,
    _fidelity,
    _m1,
    _retired,
)
from trading_app.data_storage.multifidelity_protocols import write_multifidelity_protocol
from trading_app.data_storage.tick_history import (
    prepare_tick_dataset,
    summarize_ticks,
    write_tick_chunk,
)
from trading_app.research.multifidelity_protocol import build_multifidelity_protocol
from trading_app.research.tick_microstructure import (
    TickMinuteAccumulator,
    build_tick_microstructure_row,
)
from trading_app.services.generation2_tick_microstructure import (
    build_generation2_tick_microstructure,
)


class TickMicrostructureFeatureTests(TestCase):
    def test_future_minute_cannot_change_past_checkpoint(self) -> None:
        checkpoint = datetime(2026, 4, 6, 1, tzinfo=UTC)
        minutes = _minute_map(checkpoint)
        before = build_tick_microstructure_row(checkpoint, minutes=minutes)
        future = TickMinuteAccumulator(checkpoint)
        future.add(
            event_time=checkpoint + timedelta(seconds=1),
            bid=4000.0,
            ask=4000.2,
            point=0.01,
            previous=None,
        )
        minutes[checkpoint] = future
        after = build_tick_microstructure_row(checkpoint, minutes=minutes)

        self.assertEqual(before, after)
        self.assertEqual(before["quality_state"], "OK")
        self.assertEqual(before["features"]["tick_count_60m"], 60)


class Generation2TickMicrostructureServiceTests(TestCase):
    def test_writes_hash_bound_features_without_opening_labels(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            checkpoint = datetime(2026, 4, 6, 1, tzinfo=UTC)
            ticks = [_tick(checkpoint - timedelta(minutes=offset)) for offset in range(60, 0, -1)]
            tick_root, inventory = _tick_dataset(root, ticks)
            protocol = _write_protocol(root, inventory)
            generation2 = _generation2_dataset(root, protocol, checkpoint)

            manifest_path = build_generation2_tick_microstructure(
                protocol_path=protocol,
                generation2_dataset=generation2,
                output_root=root / "microstructure",
                dataset_id="microstructure-01",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            report = json.loads(
                (manifest_path.parent / "quality_report.json").read_text(encoding="utf-8")
            )
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )
            with gzip.open(
                manifest_path.parent / "features.jsonl.gz", "rt", encoding="utf-8"
            ) as handle:
                row = json.loads(next(handle))

            self.assertEqual(manifest["features"]["row_count"], 1)
            self.assertEqual(report["quality_counts"], {"OK": 1})
            self.assertEqual(row["features"]["tick_count_60m"], 60)
            self.assertFalse(request["barrier_labels_opened"])
            self.assertFalse(request["lifecycle_labels_opened"])
            self.assertFalse(manifest["holdout_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])
            self.assertEqual(Path(request["tick_source"]), tick_root)
            with self.assertRaises(FileExistsError):
                build_generation2_tick_microstructure(
                    protocol_path=protocol,
                    generation2_dataset=generation2,
                    output_root=root / "microstructure",
                    dataset_id="microstructure-01",
                )


def _minute_map(checkpoint: datetime) -> dict[datetime, TickMinuteAccumulator]:
    result: dict[datetime, TickMinuteAccumulator] = {}
    previous = None
    for offset in range(60, 0, -1):
        minute = checkpoint - timedelta(minutes=offset)
        value = TickMinuteAccumulator(minute)
        value.add(
            event_time=minute + timedelta(seconds=1),
            bid=3300.0 + offset / 100,
            ask=3300.1 + offset / 100,
            point=0.01,
            previous=previous,
        )
        previous = (minute + timedelta(seconds=1), 3300.0 + offset / 100, 3300.1 + offset / 100)
        result[minute] = value
    return result


def _tick_dataset(root: Path, ticks):
    dataset = prepare_tick_dataset(
        root=root / "ticks",
        dataset_id="ticks-01",
        request={
            "dataset_id": "ticks-01",
            "requested_start": "2026-04-06T00:00:00+00:00",
            "requested_end": "2026-07-03T00:00:00+00:00",
            "broker_name": "ICMarkets",
            "broker_server": "ICMarkets-Demo",
            "broker_symbol": "XAUUSD",
            "broker_pricing_type": "STANDARD",
            "tick_time_rule": "BROKER_SEASONAL_OFFSET",
        },
    )
    quality = summarize_ticks(ticks)
    manifest = write_tick_chunk(
        dataset_root=dataset,
        chunk_id="2026-04-06",
        ticks=ticks,
        quality=quality,
        requested_start=datetime(2026, 4, 6, tzinfo=UTC),
        requested_end=datetime(2026, 4, 7, tzinfo=UTC),
    )
    inventory = {
        "path": str(dataset),
        "dataset_id": "ticks-01",
        "request_sha256": _sha256(dataset / "request.json"),
        "manifest_set_sha256": _set_hash([_sha256(manifest)]),
        "chunk_count": 1,
        "tick_count": len(ticks),
        "requested_start": "2026-04-06T00:00:00+00:00",
        "requested_end": "2026-07-03T00:00:00+00:00",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD",
        "broker_pricing_type": "STANDARD",
        "tick_time_rule": "BROKER_SEASONAL_OFFSET",
    }
    return dataset, inventory


def _write_protocol(root: Path, tick_inventory: dict[str, object]) -> Path:
    protocol = build_multifidelity_protocol(
        protocol_id="microstructure-protocol-01",
        created_at=datetime(2026, 7, 4, 12, tzinfo=UTC),
        prospective_holdout_start=datetime(2026, 7, 6, tzinfo=UTC),
        m1_inventory=_m1(),
        tick_inventory=tick_inventory,
        fidelity_inventory=_fidelity(),
        correction_inventory=_correction(),
        retired_protocol_inventory=_retired(),
    )
    return write_multifidelity_protocol(
        output_root=root / "protocols", protocol=protocol
    ).parent


def _generation2_dataset(root: Path, protocol: Path, checkpoint: datetime) -> Path:
    dataset = root / "generation2"
    dataset.mkdir()
    features = dataset / "features.jsonl.gz"
    with gzip.open(features, "wt", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "checkpoint_time": checkpoint.isoformat(),
                    "fold_roles": {"fold_1": "TRAIN", "fold_2": "TRAIN"},
                }
            )
            + "\n"
        )
    request = {
        "source": "xauusd_generation2_multifidelity_development_dataset",
        "protocol_manifest_sha256": _sha256(protocol / "manifest.json"),
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    request_path = dataset / "request.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")
    manifest = {
        "source": "xauusd_generation2_multifidelity_development_dataset",
        "request_sha256": _sha256(request_path),
        "files": {"features": {"path": features.name, "sha256": _sha256(features)}},
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    (dataset / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return dataset


def _set_hash(values: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(values)).encode()).hexdigest()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
