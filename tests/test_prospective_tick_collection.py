"""Tests for outcome-sealed prospective tick collection and quality status."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_mt5_tick_history_collect import _Gateway, _audit, _settings, _tick
from tests.test_multifidelity_protocol import _protocol
from trading_app.data_storage.multifidelity_protocols import write_multifidelity_protocol
from trading_app.services.prospective_tick_collection import (
    build_prospective_tick_status,
    collect_prospective_ticks,
)


class ProspectiveTickCollectionTests(TestCase):
    def test_appends_completed_days_and_exposes_only_operational_quality(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            protocol = write_multifidelity_protocol(
                output_root=root / "protocols", protocol=_protocol()
            ).parent
            settings = _settings(root)
            audit = _audit(root)
            monday = datetime(2026, 7, 6, 12, tzinfo=UTC)
            tuesday = datetime(2026, 7, 7, 12, tzinfo=UTC)
            gateway = _Gateway(
                [
                    _tick(monday),
                    _tick(monday + timedelta(seconds=1)),
                    _tick(tuesday),
                    _tick(tuesday + timedelta(seconds=1)),
                ]
            )

            first = collect_prospective_ticks(
                settings,
                protocol_path=protocol,
                timestamp_audit=audit,
                start_date=date(2026, 7, 6),
                end_date=date(2026, 7, 6),
                gateway=gateway,
                as_of=datetime(2026, 7, 8, tzinfo=UTC),
            )
            second = collect_prospective_ticks(
                settings,
                protocol_path=protocol,
                timestamp_audit=audit,
                start_date=date(2026, 7, 7),
                end_date=date(2026, 7, 7),
                gateway=gateway,
                as_of=datetime(2026, 7, 8, tzinfo=UTC),
            )
            status = build_prospective_tick_status(
                settings, protocol_path=protocol
            )

            self.assertEqual(first["summary"]["WRITTEN"], 1)
            self.assertEqual(second["summary"]["WRITTEN"], 1)
            self.assertEqual(status["completed_quality_ok_trading_days"], 2)
            self.assertEqual(status["blocked_trading_days"], 0)
            self.assertFalse(status["minimum_collection_gate_reached"])
            self.assertFalse(status["outcome_labels_created"])
            self.assertFalse(status["models_scored"])
            self.assertFalse(status["holdout_outcomes_opened"])
            self.assertNotIn("utility", str(status).lower())
            self.assertNotIn("profit", str(status).lower())

            resumed = collect_prospective_ticks(
                settings,
                protocol_path=protocol,
                timestamp_audit=audit,
                start_date=date(2026, 7, 6),
                end_date=date(2026, 7, 7),
                gateway=gateway,
                as_of=datetime(2026, 7, 8, tzinfo=UTC),
            )
            self.assertEqual(resumed["summary"]["SKIPPED_EXISTING"], 2)
            self.assertEqual(gateway.range_calls, 2)

    def test_rejects_pre_holdout_and_unfinished_days(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            protocol = write_multifidelity_protocol(
                output_root=root / "protocols", protocol=_protocol()
            ).parent
            settings = _settings(root)
            audit = _audit(root)
            with self.assertRaisesRegex(ValueError, "predates"):
                collect_prospective_ticks(
                    settings,
                    protocol_path=protocol,
                    timestamp_audit=audit,
                    start_date=date(2026, 7, 5),
                    end_date=date(2026, 7, 5),
                    gateway=_Gateway([]),
                    as_of=datetime(2026, 7, 8, tzinfo=UTC),
                )
            with self.assertRaisesRegex(ValueError, "completed UTC days"):
                collect_prospective_ticks(
                    settings,
                    protocol_path=protocol,
                    timestamp_audit=audit,
                    start_date=date(2026, 7, 8),
                    end_date=date(2026, 7, 8),
                    gateway=_Gateway([]),
                    as_of=datetime(2026, 7, 8, tzinfo=UTC),
                )
