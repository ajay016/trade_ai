from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import OBSERVED_AT
from tests.test_mt5_history_recorder import _gateway, _settings
from trading_app.services.mt5_history_recorder import collect_historical_xauusd
from trading_app.services.simulator_batch import main


class SimulatorBatchCLITests(TestCase):
    def test_writes_immutable_cost_stress_report(self) -> None:
        with TemporaryDirectory() as directory:
            history = collect_historical_xauusd(
                _settings(directory),
                start=OBSERVED_AT,
                end=OBSERVED_AT + timedelta(minutes=2),
                run_id="batch-cli-history",
                gateway=_gateway(),
            )
            env_path = Path(directory) / ".env"
            env_path.write_text(f"TRADE_AI_DATA_DIR={directory}\n", encoding="utf-8")
            plans_path = Path(directory) / "plans.jsonl"
            plans_path.write_text(
                '{"simulation_id":"plan-1","signal_time":"'
                + OBSERVED_AT.isoformat()
                + '","side":"LONG","volume":"0.01","stop_distance":"1.00",'
                '"target_distance":"1.00","latency_ms":250}\n',
                encoding="utf-8",
            )
            arguments = [
                "--env-file",
                str(env_path),
                "--input",
                str(history.manifest_path.parent),
                "--plans",
                str(plans_path),
                "--batch-id",
                "batch-cli-01",
                "--slippage-points",
                "1",
                "--commission-per-lot-per-side",
                "3.50",
                "--max-quote-gap-seconds",
                "40",
                "--cost-multipliers",
                "1,1.5,2",
            ]

            self.assertEqual(main(arguments), 0)
            output = (
                Path(directory)
                / "simulations"
                / "xauusd"
                / "batches"
                / "batch-cli-01.json"
            )
            self.assertTrue(output.is_file())
            self.assertIn('"cost_multiplier": "2"', output.read_text(encoding="utf-8"))
            self.assertEqual(main(arguments), 2)
