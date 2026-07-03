from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_research_protocol import _write_walk_report
from trading_app.services.lock_research_protocol import main


class LockResearchProtocolCLITests(TestCase):
    def test_writes_protocol_once(self) -> None:
        with TemporaryDirectory() as directory:
            source = Path(directory) / "walk.json"
            _write_walk_report(source)
            env_path = Path(directory) / ".env"
            env_path.write_text(f"TRADE_AI_DATA_DIR={directory}\n", encoding="utf-8")
            arguments = [
                "--env-file",
                str(env_path),
                "--walk-forward-report",
                str(source),
                "--protocol-id",
                "cli-protocol-01",
                "--holdout-run-prefix",
                "future-holdout",
                "--minimum-holdout-runs",
                "5",
            ]

            self.assertEqual(main(arguments), 0)
            output = (
                Path(directory)
                / "research_protocols"
                / "xauusd"
                / "cli-protocol-01.json"
            )
            self.assertTrue(output.is_file())
            self.assertEqual(main(arguments), 2)
