from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import OBSERVED_AT
from tests.test_mt5_history_recorder import _gateway, _settings
from trading_app.data_storage.history import load_historical_manifests
from trading_app.services.mt5_history_recorder import collect_historical_xauusd
from trading_app.services.mt5_history_report import format_history_table


class MT5HistoryReportTests(TestCase):
    def test_formats_saved_manifest_quality(self) -> None:
        with TemporaryDirectory() as directory:
            result = collect_historical_xauusd(
                _settings(directory),
                start=OBSERVED_AT,
                end=OBSERVED_AT + timedelta(minutes=2),
                run_id="report-run",
                gateway=_gateway(),
            )
            manifests = load_historical_manifests(result.manifest_path.parent.parent)

        table = format_history_table(manifests)
        self.assertIn("report-run", table)
        self.assertIn("Fake Broker", table)
        self.assertIn("p99", table)
        self.assertIn("offset_h", table)
        self.assertIn("2/2", table)
