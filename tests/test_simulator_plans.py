from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.simulator.models import TradeSide
from trading_app.simulator.plans import load_trade_plans


class SimulatorPlanTests(TestCase):
    def test_loads_and_orders_jsonl_trade_plans(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "plans.jsonl"
            path.write_text(
                _row("later", "2026-06-29T09:10:00+00:00", "SHORT")
                + "\n"
                + _row("earlier", "2026-06-29T09:05:00+00:00", "LONG")
                + "\n",
                encoding="utf-8",
            )

            plans = load_trade_plans(path, source_run_id="source-run")

        self.assertEqual([plan.simulation_id for plan in plans], ["earlier", "later"])
        self.assertEqual(plans[0].side, TradeSide.LONG)
        self.assertEqual({plan.source_run_id for plan in plans}, {"source-run"})

    def test_rejects_duplicate_simulation_ids(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "plans.jsonl"
            path.write_text(
                _row("duplicate", "2026-06-29T09:05:00+00:00", "LONG")
                + "\n"
                + _row("duplicate", "2026-06-29T09:10:00+00:00", "SHORT")
                + "\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "must be unique"):
                load_trade_plans(path, source_run_id="source-run")


def _row(simulation_id: str, signal_time: str, side: str) -> str:
    return (
        '{"simulation_id":"'
        + simulation_id
        + '","signal_time":"'
        + signal_time
        + '","side":"'
        + side
        + '","volume":"0.01","stop_distance":"1.00",'
        '"target_distance":"2.00","latency_ms":250}'
    )
