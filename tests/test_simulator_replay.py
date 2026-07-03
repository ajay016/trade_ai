from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import OBSERVED_AT
from tests.test_mt5_history_recorder import _gateway, _settings
from trading_app.services.mt5_history_recorder import collect_historical_xauusd
from trading_app.services.simulator_replay import main


class SimulatorReplayCLITests(TestCase):
    def test_writes_auditable_offline_result(self) -> None:
        with TemporaryDirectory() as directory:
            history = collect_historical_xauusd(
                _settings(directory),
                start=OBSERVED_AT,
                end=OBSERVED_AT + timedelta(minutes=2),
                run_id="cli-history",
                gateway=_gateway(),
            )
            env_path = Path(directory) / ".env"
            env_path.write_text(f"TRADE_AI_DATA_DIR={directory}\n", encoding="utf-8")

            exit_code = main(
                [
                    "--env-file",
                    str(env_path),
                    "--input",
                    str(history.manifest_path.parent),
                    "--simulation-id",
                    "cli-simulation",
                    "--signal-time",
                    OBSERVED_AT.isoformat(),
                    "--side",
                    "long",
                    "--volume",
                    "0.01",
                    "--stop-distance",
                    "1.00",
                    "--target-distance",
                    "1.00",
                    "--slippage-points",
                    "1",
                    "--commission-per-lot-per-side",
                    "3.50",
                    "--max-quote-gap-seconds",
                    "40",
                ]
            )

            output_path = Path(directory) / "simulations" / "xauusd" / "cli-simulation.json"
            self.assertEqual(exit_code, 0)
            self.assertTrue(output_path.is_file())
            self.assertIn("offline_tick_replay", output_path.read_text(encoding="utf-8"))

            duplicate_exit_code = main(
                [
                    "--env-file",
                    str(env_path),
                    "--input",
                    str(history.manifest_path.parent),
                    "--simulation-id",
                    "cli-simulation",
                    "--signal-time",
                    OBSERVED_AT.isoformat(),
                    "--side",
                    "long",
                    "--volume",
                    "0.01",
                    "--stop-distance",
                    "1.00",
                    "--target-distance",
                    "1.00",
                    "--slippage-points",
                    "1",
                    "--commission-per-lot-per-side",
                    "3.50",
                    "--max-quote-gap-seconds",
                    "40",
                ]
            )
            self.assertEqual(duplicate_exit_code, 2)
