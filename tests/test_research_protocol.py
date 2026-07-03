import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.research.protocol import (
    build_prospective_protocol,
    load_and_verify_protocol,
    write_locked_protocol,
)


class ResearchProtocolTests(TestCase):
    def test_locks_selected_rule_cutoff_and_safety_flags(self) -> None:
        with TemporaryDirectory() as directory:
            source = Path(directory) / "walk.json"
            _write_walk_report(source)

            payload = build_prospective_protocol(
                source,
                protocol_id="protocol-01",
                holdout_run_prefix="future-holdout",
                minimum_holdout_runs=5,
                created_at=datetime(2026, 6, 30, 12, 0, tzinfo=UTC),
            )
            path = write_locked_protocol(Path(directory), payload)
            loaded = load_and_verify_protocol(path)

        self.assertEqual(loaded["selected_fixed_baseline"], "MEAN_REVERSION")
        self.assertEqual(loaded["development_data_cutoff"], "2026-06-26T10:00:00+00:00")
        self.assertFalse(loaded["holdout_rule_changes_allowed"])
        self.assertFalse(loaded["ml_training_allowed"])
        self.assertFalse(loaded["live_trading_allowed"])

    def test_detects_protocol_content_tampering(self) -> None:
        with TemporaryDirectory() as directory:
            source = Path(directory) / "walk.json"
            _write_walk_report(source)
            payload = build_prospective_protocol(
                source,
                protocol_id="protocol-02",
                holdout_run_prefix="future-holdout",
                minimum_holdout_runs=5,
            )
            path = write_locked_protocol(Path(directory), payload)
            changed = json.loads(path.read_text(encoding="utf-8"))
            changed["selected_fixed_baseline"] = "BREAKOUT"
            path.write_text(json.dumps(changed), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_and_verify_protocol(path)


def _write_walk_report(path: Path) -> None:
    runs = [
        {
            "source_run_id": f"run-{day}",
            "requested_start": f"2026-06-{day:02d}T09:00:00+00:00",
            "requested_end": f"2026-06-{day:02d}T10:00:00+00:00",
        }
        for day in range(22, 27)
    ]
    payload = {
        "research_kind": "engineering_walk_forward_fixed_baselines",
        "untouched_final_holdout": False,
        "baseline_config": {
            "lookback_bars": 5,
            "decision_interval_minutes": 5,
            "volume": "0.01",
            "stop_distance": "1.00",
            "target_distance": "2.00",
            "latency_ms": 250,
        },
        "base_costs": {
            "slippage_points": "1",
            "commission_per_lot_per_side": "3.50",
            "max_quote_gap_seconds": "5",
        },
        "multi_run_report": {
            "broker_name": "ICMarkets",
            "broker_server": "ICMarkets-Demo",
            "broker_symbol": "XAUUSD",
            "source_run_ids": [run["source_run_id"] for run in runs],
            "evaluations": [{"baseline": "NO_TRADE", "runs": runs}],
        },
        "walk_forward_report": {
            "config": {"selection_cost_multiplier": "2"},
            "folds": [
                {
                    "selected_baseline": "MEAN_REVERSION",
                    "training_summary": {"total_net_pnl": "1.83"},
                    "validation_summary": {"total_net_pnl": "3.81"},
                    "test_summary": {"total_net_pnl": "-1.38"},
                }
            ],
        },
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
