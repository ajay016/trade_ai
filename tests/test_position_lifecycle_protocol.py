"""Tests for the immutable, no-training position-lifecycle protocol."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.lifecycle_protocols import (
    load_position_lifecycle_protocol,
    write_position_lifecycle_protocol,
)
from trading_app.research.position_lifecycle_protocol import (
    PositionLifecycleProtocolConfig,
    build_position_lifecycle_protocol,
)
from trading_app.services.lock_position_lifecycle_protocol import main


class PositionLifecycleProtocolTests(TestCase):
    def test_builds_and_verifies_cost_aware_no_holdout_protocol(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            audit = _write_source_bundle(root)
            protocol = build_position_lifecycle_protocol(
                audit,
                protocol_id="lifecycle-01",
                created_at=datetime(2026, 7, 2, tzinfo=UTC),
            )

            self.assertEqual(
                protocol["development_splits"], ["TRAIN", "VALIDATION", "TEST"]
            )
            self.assertTrue(protocol["holdout_file_must_remain_unopened"])
            self.assertFalse(protocol["holdout_file_opened"])
            self.assertFalse(protocol["ml_training_performed"])
            self.assertFalse(protocol["orders_enabled"])
            self.assertFalse(protocol["position_state"]["profit_target_enabled"])
            self.assertEqual(
                protocol["label_specification"]["utility_horizons_minutes"],
                [5, 15, 60],
            )
            # One tick of slippage plus 3.5 commission ticks rounds up to a
            # five-tick neutral band instead of labelling tiny noise as skill.
            self.assertEqual(
                protocol["label_specification"]["indifference_margin_ticks"], 5
            )

            manifest = write_position_lifecycle_protocol(
                output_root=root / "protocols", protocol=protocol
            )
            loaded = load_position_lifecycle_protocol(manifest.parent)
            self.assertEqual(loaded["protocol_sha256"], protocol["protocol_sha256"])
            with self.assertRaises(FileExistsError):
                write_position_lifecycle_protocol(
                    output_root=root / "protocols", protocol=protocol
                )

    def test_rejects_tampered_geometry_report(self) -> None:
        with TemporaryDirectory() as name:
            audit = _write_source_bundle(Path(name))
            (audit / "report.json").write_text("{}\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                build_position_lifecycle_protocol(audit, protocol_id="lifecycle-01")

    def test_rejects_edited_locked_protocol(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            protocol = build_position_lifecycle_protocol(
                _write_source_bundle(root), protocol_id="lifecycle-01"
            )
            manifest = write_position_lifecycle_protocol(
                output_root=root / "protocols", protocol=protocol
            )
            protocol_path = manifest.parent / "protocol.json"
            payload = json.loads(protocol_path.read_text(encoding="utf-8"))
            payload["live_trading_allowed"] = True
            protocol_path.write_text(json.dumps(payload), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "file hash mismatch"):
                load_position_lifecycle_protocol(manifest.parent)

    def test_rejects_misaligned_horizons(self) -> None:
        with self.assertRaisesRegex(ValueError, "align"):
            PositionLifecycleProtocolConfig(
                decision_interval_minutes=5,
                utility_horizons_minutes=(7, 15),
            )

    def test_cli_writes_once_and_fails_closed_on_duplicate(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            arguments = [
                "--geometry-audit",
                str(_write_source_bundle(root)),
                "--protocol-id",
                "lifecycle-cli-01",
                "--output-root",
                str(root / "protocols"),
            ]

            self.assertEqual(main(arguments), 0)
            self.assertEqual(main(arguments), 2)


def _write_source_bundle(root: Path) -> Path:
    model = _write_dataset(
        root / "model",
        request={
            "boundaries": {"holdout_start": "2026-03-20T00:00:00+00:00"},
            "orders_enabled": False,
            "ml_training_performed": False,
        },
    )
    paths = _write_dataset(root / "paths", request={})
    barrier = _write_dataset(
        root / "barrier",
        request={
            "broker_name": "ICMarkets",
            "broker_server": "ICMarkets-Demo",
            "broker_symbol": "XAUUSD",
            "point": "0.01",
            "tick_size": "0.01",
            "tick_value_per_lot": "1.0",
            "slippage_points_per_side": "1",
            "commission_per_lot_per_side": "3.50",
            "orders_enabled": False,
            "ml_training_performed": False,
        },
    )
    audit = root / "audit"
    audit.mkdir()
    request = {
        "source": "xauusd_fixed_barrier_geometry_continuation_audit",
        "diagnostic_id": "geometry-01",
        "model_dataset": str(model),
        "model_manifest_sha256": _sha256(model / "manifest.json"),
        "path_label_dataset": str(paths),
        "path_manifest_sha256": _sha256(paths / "manifest.json"),
        "barrier_label_dataset": str(barrier),
        "barrier_manifest_sha256": _sha256(barrier / "manifest.json"),
        "development_splits_opened": ["TRAIN", "VALIDATION", "TEST"],
        "holdout_file_opened": False,
        "cross_holdout_horizons_included": False,
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    report = {
        "source": "xauusd_fixed_barrier_geometry_continuation_audit",
        "row_count": 100,
        "orders_enabled": False,
        "ml_training_performed": False,
        "holdout_file_opened": False,
    }
    request_path = _write_json(audit / "request.json", request)
    report_path = _write_json(audit / "report.json", report)
    _write_json(
        audit / "manifest.json",
        {
            "source": "xauusd_fixed_barrier_geometry_continuation_audit",
            "files": {
                "request": {"path": request_path.name, "sha256": _sha256(request_path)},
                "report": {"path": report_path.name, "sha256": _sha256(report_path)},
            },
            "orders_enabled": False,
            "ml_training_performed": False,
            "holdout_file_opened": False,
        },
    )
    return audit


def _write_dataset(path: Path, *, request: dict[str, object]) -> Path:
    path.mkdir()
    _write_json(path / "request.json", request)
    _write_json(path / "manifest.json", {"schema_version": 1})
    return path


def _write_json(path: Path, payload: dict[str, object]) -> Path:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
