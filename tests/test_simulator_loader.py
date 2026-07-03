import json
from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import OBSERVED_AT
from tests.test_mt5_history_recorder import _gateway, _settings
from trading_app.services.mt5_history_recorder import collect_historical_xauusd
from trading_app.simulator.loader import load_replay_dataset


class SimulatorLoaderTests(TestCase):
    def test_loads_normalized_history_ticks_and_specification(self) -> None:
        with TemporaryDirectory() as directory:
            history = collect_historical_xauusd(
                _settings(directory),
                start=OBSERVED_AT,
                end=OBSERVED_AT + timedelta(minutes=2),
                run_id="loader-run",
                gateway=_gateway(),
            )

            dataset = load_replay_dataset(history.manifest_path.parent)

        self.assertEqual(dataset.source_run_id, "loader-run")
        self.assertEqual(len(dataset.ticks), 3)
        self.assertEqual(len(dataset.bars), 2)
        self.assertEqual(dataset.specification.broker_symbol, "XAUUSD")

    def test_rejects_legacy_manifest_without_utc_normalization(self) -> None:
        with TemporaryDirectory() as directory:
            history = collect_historical_xauusd(
                _settings(directory),
                start=OBSERVED_AT,
                end=OBSERVED_AT + timedelta(minutes=2),
                run_id="legacy-run",
                gateway=_gateway(),
            )
            manifest = json.loads(history.manifest_path.read_text(encoding="utf-8"))
            manifest.pop("history_time_offset_hours")
            history.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "no UTC normalization"):
                load_replay_dataset(history.manifest_path)
