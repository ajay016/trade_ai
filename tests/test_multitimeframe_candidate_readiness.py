"""Tests for the no-outcome multi-timeframe readiness audit."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.features import write_feature_dataset
from trading_app.data_storage.multitimeframe_candidate_protocols import (
    write_multitimeframe_candidate_protocol,
)
from trading_app.data_storage.tick_history import (
    prepare_tick_dataset,
    summarize_ticks,
    write_tick_chunk,
)
from trading_app.research.multitimeframe_candidate_protocol import protocol_sha256
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick
from trading_app.services.multitimeframe_candidate_readiness import (
    run_candidate_readiness,
)

START = datetime(2026, 4, 20, tzinfo=UTC)


class MultiTimeframeCandidateReadinessTests(TestCase):
    def test_verifies_context_ticks_and_never_opens_outcome_file(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            context = _context_dataset(root)
            split = _split_reference(root)
            protocol = _protocol(root, context=context, split=split)
            ticks = _tick_dataset(root)
            # The readiness service must never touch this declared outcome file.
            (split / "holdout.jsonl.gz").write_bytes(b"not a gzip file")

            manifest = run_candidate_readiness(
                protocol_path=protocol, tick_dataset=ticks,
                output_root=root / "readiness", audit_id="ready-01",
            )
            report = json.loads((manifest.parent / "report.json").read_text())
            request = json.loads((manifest.parent / "request.json").read_text())
            self.assertTrue(report["readiness_passed"])
            self.assertEqual(report["tick_scan"]["safe_full_hold_windows"], 1)
            self.assertFalse(request["outcome_files_opened"])
            self.assertIn("MODEL_READY_HOLDOUT_ROWS", request["source_files_forbidden"])
            with self.assertRaises(FileExistsError):
                run_candidate_readiness(
                    protocol_path=protocol, tick_dataset=ticks,
                    output_root=root / "readiness", audit_id="ready-01",
                )

    def test_tampered_tick_chunk_fails_before_readiness(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            context = _context_dataset(root)
            split = _split_reference(root)
            protocol = _protocol(root, context=context, split=split)
            ticks = _tick_dataset(root)
            data = next((ticks / "chunks").glob("*/ticks.jsonl.gz"))
            data.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                run_candidate_readiness(
                    protocol_path=protocol, tick_dataset=ticks,
                    output_root=root / "readiness", audit_id="ready-01",
                )

    def test_schema2_separates_entry_freshness_from_in_position_gap(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            context = _context_dataset(root)
            split = _split_reference(root)
            protocol = _protocol(
                root, context=context, split=split, execution_aware=True
            )
            ticks = _tick_dataset(
                root, seconds=(0, 30, 60), dataset_id="ticks-aware-01"
            )
            manifest = run_candidate_readiness(
                protocol_path=protocol, tick_dataset=ticks,
                output_root=root / "readiness", audit_id="aware-01",
            )
            report = json.loads((manifest.parent / "report.json").read_text())

            self.assertEqual(report["schema_version"], 2)
            self.assertEqual(report["tick_scan"]["gap_policy"], "EXECUTION_AWARE_V1")
            self.assertEqual(report["tick_scan"]["safe_full_hold_windows"], 1)
            self.assertEqual(
                report["tick_scan"]["in_position_max_unobserved_seconds"], "30"
            )
            self.assertFalse(report["price_values_used"])
            # One safe window is still below the unchanged production gate.
            self.assertFalse(report["readiness_passed"])

    def test_schema2_blocks_untrusted_gap_over_thirty_seconds(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            context = _context_dataset(root)
            split = _split_reference(root)
            protocol = _protocol(
                root, context=context, split=split, execution_aware=True
            )
            ticks = _tick_dataset(
                root, seconds=(0, 31, 61), dataset_id="ticks-gap-01"
            )
            manifest = run_candidate_readiness(
                protocol_path=protocol, tick_dataset=ticks,
                output_root=root / "readiness", audit_id="aware-gap-01",
            )
            report = json.loads((manifest.parent / "report.json").read_text())
            self.assertEqual(report["tick_scan"]["safe_full_hold_windows"], 0)
            self.assertEqual(report["tick_scan"]["untrusted_gap_blocked_windows"], 1)


def _context_dataset(root: Path) -> Path:
    output = root / "context"
    write_feature_dataset(
        output_root=output, dataset_id="context-01",
        request={
            "broker_name": "ICMarkets", "broker_server": "ICMarkets-Demo",
            "broker_symbol": "XAUUSD", "holdout_opened": False,
            "ml_training_performed": False, "orders_enabled": False,
        },
        rows=[{
            "checkpoint_time": START.isoformat(), "quality_state": "OK",
            "missing_feature_reasons": {},
            "features": {
                "h1_trend_direction": 1, "h4_trend_direction": 1,
                "d1_trend_direction": 1, "m15_trend_direction": 1,
                "m30_trend_direction": 1, "spread_points": 2,
            },
        }],
        feature_names=(
            "h1_trend_direction", "h4_trend_direction", "d1_trend_direction",
            "m15_trend_direction", "m30_trend_direction", "spread_points",
        ),
        source="xauusd_multitimeframe_context",
    )
    return output / "context-01"


def _split_reference(root: Path) -> Path:
    target = root / "split"
    target.mkdir()
    (target / "request.json").write_text(json.dumps({
        "boundaries": {
            "holdout_start": START.isoformat(),
            "last_checkpoint": (START + timedelta(minutes=15)).isoformat(),
        },
        "orders_enabled": False, "ml_training_performed": False,
    }), encoding="utf-8")
    (target / "manifest.json").write_text(json.dumps({
        "files": {"HOLDOUT": {"path": "holdout.jsonl.gz", "sha256": "unopened"}}
    }), encoding="utf-8")
    return target


def _protocol(
    root: Path, *, context: Path, split: Path, execution_aware: bool = False,
) -> Path:
    payload = {
        "schema_version": 1, "source": "xauusd_multitimeframe_candidate_protocol",
        "protocol_id": "protocol-01", "status": "LOCKED",
        "broker_name": "ICMarkets", "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD", "account_pricing_type": "ICMARKETS_STANDARD",
        "source_context_dataset": str(context),
        "source_context_manifest_sha256": _sha(context / "manifest.json"),
        "split_reference": str(split),
        "split_reference_manifest_sha256": _sha(split / "manifest.json"),
        "untouched_holdout_start": START.isoformat(),
        "candidate": {
            "side": "LONG", "decision_interval_minutes": 15,
            "entry_rule": {
                "required_trend_directions": {
                    "h1_trend_direction": 1, "h4_trend_direction": 1,
                    "d1_trend_direction": 1,
                },
                "maximum_spread_points": 6, "latency_milliseconds": 0,
            },
            "protective_stop": {"may_widen_after_entry": False},
            "exit_rule_for_first_evaluation": {"maximum_holding_minutes": 1},
        },
        "execution_assumptions": {"max_quote_gap_seconds": 5},
        "one_time_acceptance_gate": {
            "minimum_independent_positions": 100 if execution_aware else 1
        },
        "holdout_file_opened": False, "prospective_outcomes_opened": False,
        "ml_training_performed": False, "ml_training_allowed_by_this_protocol": False,
        "orders_enabled": False, "shadow_mode_allowed": False,
        "demo_execution_allowed": False, "live_trading_allowed": False,
    }
    if execution_aware:
        payload["schema_version"] = 2
        payload["execution_assumptions"] = {
            "legacy_blanket_max_quote_gap_seconds": 5,
            "gap_policy": {
                "version": "EXECUTION_AWARE_V1",
                "entry_quote_freshness_seconds": 5,
                "in_position_max_unobserved_seconds": 30,
                "scheduled_closure_gap_action": "CENSOR_SEPARATELY",
                "unexplained_gap_above_limit_action": "CENSOR",
                "known_stop_breach_after_gap_action": "FIRST_EXECUTABLE_BID",
                "stop_breach_precedes_uncertainty_censor": True,
                "threshold_selected_without_price_or_outcome_metrics": True,
            },
        }
    payload["protocol_sha256"] = protocol_sha256(payload)
    manifest = write_multitimeframe_candidate_protocol(
        output_root=root / "protocols", protocol=payload
    )
    return manifest.parent


def _tick_dataset(
    root: Path, *, seconds=range(0, 62), dataset_id: str = "ticks-01",
) -> Path:
    ticks = [_tick(START + timedelta(seconds=value)) for value in seconds]
    target = prepare_tick_dataset(
        root=root / "ticks", dataset_id=dataset_id,
        request={
            "source": "mt5_compressed_tick_history", "broker_name": "ICMarkets",
            "broker_server": "ICMarkets-Demo", "broker_symbol": "XAUUSD",
            "broker_pricing_type": "STANDARD", "requested_start": START,
            "requested_end": START + timedelta(minutes=16), "orders_enabled": False,
        },
    )
    write_tick_chunk(
        dataset_root=target, chunk_id="day-01", ticks=ticks,
        quality=summarize_ticks(ticks), requested_start=START,
        requested_end=START + timedelta(minutes=16),
    )
    return target


def _tick(timestamp: datetime) -> HistoricalMarketTick:
    return HistoricalMarketTick(
        canonical_symbol=CanonicalSymbol.XAUUSD, broker_symbol="XAUUSD",
        event_time=timestamp, retrieved_at=timestamp + timedelta(days=1),
        bid=Decimal("100"), ask=Decimal("100.02"),
    )


def _sha(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()
