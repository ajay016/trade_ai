from datetime import date, time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_mt5_history_backfill import _gateway_for_dates
from tests.test_mt5_history_recorder import _settings
from trading_app.services.mt5_history_backfill import run_history_backfill
from trading_app.services.walk_forward_research import main


class WalkForwardResearchCLITests(TestCase):
    def test_writes_engineering_walk_forward_report(self) -> None:
        dates = tuple(date(2026, 6, day) for day in range(22, 27))
        with TemporaryDirectory() as directory:
            run_history_backfill(
                _settings(directory),
                start_date=dates[0],
                end_date=dates[-1],
                session_start=time(8, 0),
                session_end=time(8, 2),
                run_prefix="walk-prefix",
                gateway=_gateway_for_dates(*dates),
            )
            env_path = Path(directory) / ".env"
            env_path.write_text(f"TRADE_AI_DATA_DIR={directory}\n", encoding="utf-8")
            arguments = [
                "--env-file",
                str(env_path),
                "--history-root",
                str(Path(directory) / "raw" / "mt5" / "xauusd" / "history"),
                "--run-prefix",
                "walk-prefix",
                "--research-id",
                "walk-cli-01",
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
                "--minimum-training-runs",
                "3",
                "--validation-runs",
                "1",
                "--test-runs",
                "1",
                "--selection-cost-multiplier",
                "2",
            ]

            self.assertEqual(main(arguments), 0)
            output = (
                Path(directory)
                / "simulations"
                / "xauusd"
                / "walk_forward"
                / "walk-cli-01.json"
            )
            self.assertTrue(output.is_file())
            text = output.read_text(encoding="utf-8")
            self.assertIn("engineering_walk_forward_fixed_baselines", text)
            self.assertIn('"untouched_final_holdout": false', text)
            self.assertEqual(main(arguments), 2)
