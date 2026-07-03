"""Tests for the generation-two prospective multi-fidelity protocol."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.multifidelity_protocols import (
    load_multifidelity_protocol,
    write_multifidelity_protocol,
)
from trading_app.research.multifidelity_protocol import build_multifidelity_protocol
from trading_app.services.lock_multifidelity_protocol import _validate_common_provenance


class MultifidelityProtocolTests(TestCase):
    def test_locks_new_prospective_boundary_and_strict_data_roles(self) -> None:
        protocol = _protocol()
        self.assertEqual(protocol["generation"], 2)
        self.assertTrue(protocol["boundary_reset"]["authorized_by_owner"])
        self.assertEqual(
            protocol["prospective_holdout"]["start"],
            "2026-07-06T00:00:00+00:00",
        )
        self.assertFalse(protocol["prospective_holdout"]["opened"])
        self.assertTrue(
            protocol["label_contract"]["m1_only_executable_labels_forbidden"]
        )
        self.assertFalse(protocol["ml_training_performed"])
        self.assertFalse(protocol["orders_enabled"])

    def test_bundle_is_immutable_and_detects_protocol_tampering(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_multifidelity_protocol(
                output_root=root, protocol=_protocol()
            )
            loaded = load_multifidelity_protocol(manifest.parent)
            self.assertEqual(loaded["protocol_id"], "multifidelity-01")
            with self.assertRaises(FileExistsError):
                write_multifidelity_protocol(output_root=root, protocol=_protocol())
            path = manifest.parent / "protocol.json"
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["orders_enabled"] = True
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "file hash mismatch"):
                load_multifidelity_protocol(manifest.parent)

    def test_rejects_nonprospective_holdout_and_broker_mixing(self) -> None:
        with self.assertRaisesRegex(ValueError, "after protocol creation"):
            build_multifidelity_protocol(
                protocol_id="bad",
                created_at=datetime(2026, 7, 7, tzinfo=UTC),
                prospective_holdout_start=datetime(2026, 7, 6, tzinfo=UTC),
                m1_inventory=_m1(),
                tick_inventory=_ticks(),
                fidelity_inventory=_fidelity(),
                correction_inventory=_correction(),
                retired_protocol_inventory=_retired(),
            )
        ticks = _ticks()
        ticks["broker_symbol"] = "XAUUSDm"
        with self.assertRaisesRegex(ValueError, "broker_symbol"):
            _validate_common_provenance(_m1(), ticks)


def _protocol() -> dict[str, object]:
    return build_multifidelity_protocol(
        protocol_id="multifidelity-01",
        created_at=datetime(2026, 7, 4, 12, tzinfo=UTC),
        prospective_holdout_start=datetime(2026, 7, 6, tzinfo=UTC),
        m1_inventory=_m1(),
        tick_inventory=_ticks(),
        fidelity_inventory=_fidelity(),
        correction_inventory=_correction(),
        retired_protocol_inventory=_retired(),
    )


def _m1() -> dict[str, object]:
    return {
        "requested_start": "2023-09-01T00:00:00+00:00",
        "requested_end": "2026-07-03T00:00:00+00:00",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD",
        "broker_pricing_type": "STANDARD",
    }


def _ticks() -> dict[str, object]:
    return {
        "requested_start": "2026-04-06T00:00:00+00:00",
        "requested_end": "2026-07-03T00:00:00+00:00",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD",
        "broker_pricing_type": "STANDARD",
        "tick_time_rule": "BROKER_SEASONAL_OFFSET",
    }


def _fidelity() -> dict[str, object]:
    return {"path": "fidelity.json", "holdout_opened": False}


def _correction() -> dict[str, object]:
    return {
        "development_start": "2026-04-06T00:00:00+00:00",
        "development_end_exclusive": "2026-04-18T02:12:00+00:00",
    }


def _retired() -> dict[str, object]:
    return {
        "protocol_id": "old-01",
        "status_under_generation_two": "RETIRED_REJECTED_NOT_PROMOTION_ELIGIBLE",
    }
