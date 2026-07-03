from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import OBSERVED_AT
from tests.test_mt5_history_recorder import _gateway, _settings
from trading_app.services.baseline_research import main
from trading_app.services.mt5_history_recorder import collect_historical_xauusd


class BaselineResearchCLITests(TestCase):
    def test_writes_immutable_offline_baseline_report(self) -> None:
        with TemporaryDirectory() as directory:
            history = collect_historical_xauusd(
                _settings(directory),
                start=OBSERVED_AT,
                end=OBSERVED_AT + timedelta(minutes=2),
                run_id="baseline-cli-history",
                gateway=_gateway(),
            )
            env_path = Path(directory) / ".env"
            env_path.write_text(f"TRADE_AI_DATA_DIR={directory}\n", encoding="utf-8")
            arguments = [
                "--env-file",
                str(env_path),
                "--input",
                str(history.manifest_path.parent),
                "--research-id",
                "baseline-cli-01",
                "--lookback-bars",
                "2",
                "--decision-interval-minutes",
                "1",
                "--volume",
                "0.01",
                "--stop-distance",
                "1.00",
                "--target-distance",
                "2.00",
                "--latency-ms",
                "250",
                "--slippage-points",
                "1",
                "--commission-per-lot-per-side",
                "3.50",
                "--max-quote-gap-seconds",
                "40",
            ]

            self.assertEqual(main(arguments), 0)
            output = (
                Path(directory)
                / "simulations"
                / "xauusd"
                / "baselines"
                / "baseline-cli-01.json"
            )
            self.assertTrue(output.is_file())
            text = output.read_text(encoding="utf-8")
            self.assertIn('"baseline": "NO_TRADE"', text)
            self.assertIn('"baseline": "BREAKOUT"', text)
            self.assertEqual(main(arguments), 2)
