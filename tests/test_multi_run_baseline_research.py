from datetime import date, time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_mt5_history_backfill import _gateway_for_dates
from tests.test_mt5_history_recorder import _settings
from trading_app.services.mt5_history_backfill import run_history_backfill
from trading_app.services.multi_run_baseline_research import main


class MultiRunBaselineResearchCLITests(TestCase):
    def test_writes_immutable_chronological_report(self) -> None:
        with TemporaryDirectory() as directory:
            run_history_backfill(
                _settings(directory),
                start_date=date(2026, 6, 22),
                end_date=date(2026, 6, 23),
                session_start=time(8, 0),
                session_end=time(8, 2),
                run_prefix="cli-prefix",
                gateway=_gateway_for_dates(date(2026, 6, 22), date(2026, 6, 23)),
            )
            env_path = Path(directory) / ".env"
            env_path.write_text(f"TRADE_AI_DATA_DIR={directory}\n", encoding="utf-8")
            history_root = Path(directory) / "raw" / "mt5" / "xauusd" / "history"
            arguments = [
                "--env-file",
                str(env_path),
                "--history-root",
                str(history_root),
                "--run-prefix",
                "cli-prefix",
                "--research-id",
                "multi-run-cli-01",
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
                / "multi_run_baselines"
                / "multi-run-cli-01.json"
            )
            self.assertTrue(output.is_file())
            text = output.read_text(encoding="utf-8")
            self.assertIn("chronological_multi_run_baselines", text)
            self.assertIn("cli-prefix-20260622", text)
            self.assertEqual(main(arguments), 2)
