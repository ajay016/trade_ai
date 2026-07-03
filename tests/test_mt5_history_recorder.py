import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import (
    OBSERVED_AT,
    xauusd_historical_tick,
    xauusd_m1_bar,
    xauusd_specification,
)
from trading_app.config import load_settings
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.services.mt5_history_recorder import collect_historical_xauusd


class MT5HistoryRecorderTests(TestCase):
    def test_saves_immutable_tick_bar_and_manifest_files(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            gateway = _gateway()

            result = collect_historical_xauusd(
                settings,
                start=OBSERVED_AT,
                end=OBSERVED_AT + timedelta(minutes=2),
                run_id="fake-history-01",
                gateway=gateway,
            )

            run_directory = result.manifest_path.parent
            self.assertTrue((run_directory / "ticks.jsonl").is_file())
            self.assertTrue((run_directory / "bars_m1.jsonl").is_file())
            manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
            ticks = (run_directory / "ticks.jsonl").read_text(encoding="utf-8").splitlines()
            bars = (run_directory / "bars_m1.jsonl").read_text(encoding="utf-8").splitlines()

            self.assertEqual(manifest["run_id"], "fake-history-01")
            self.assertEqual(manifest["range_semantics"], "start_inclusive_end_exclusive")
            self.assertFalse(manifest["live_latency_available"])
            self.assertEqual(manifest["history_time_offset_hours"], 0)
            self.assertEqual(manifest["quality"]["tick_count"], 3)
            self.assertEqual(manifest["quality"]["bar_count"], 2)
            self.assertEqual(len(ticks), 3)
            self.assertEqual(len(bars), 2)
            self.assertEqual(gateway.calls[("get_ticks_range", "XAUUSD")], 1)
            self.assertEqual(gateway.calls[("get_bars_range", "XAUUSD:M1")], 1)

    def test_refuses_to_overwrite_an_existing_run_id(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            arguments = {
                "start": OBSERVED_AT,
                "end": OBSERVED_AT + timedelta(minutes=2),
                "run_id": "same-run",
            }
            collect_historical_xauusd(settings, gateway=_gateway(), **arguments)

            with self.assertRaises(FileExistsError):
                collect_historical_xauusd(settings, gateway=_gateway(), **arguments)

    def test_rejects_more_than_one_day_per_command(self) -> None:
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "24 hours"):
                collect_historical_xauusd(
                    _settings(directory),
                    start=OBSERVED_AT,
                    end=OBSERVED_AT + timedelta(days=2),
                    run_id="too-large",
                    gateway=_gateway(),
                )


def _settings(directory: str):
    return load_settings(
        env_file=None,
        environ={
            "TRADE_AI_DATA_DIR": directory,
            "TRADE_AI_BROKER_NAME": "Fake Broker",
            "TRADE_AI_BROKER_SERVER": "Fake-Demo",
        },
    )


def _gateway() -> FakeMT5Gateway:
    return FakeMT5Gateway(
        specifications={"XAUUSD": xauusd_specification()},
        ticks={"XAUUSD": []},
        historical_ticks={
            "XAUUSD": [
                xauusd_historical_tick(ask="2330.25", offset_seconds=0),
                xauusd_historical_tick(ask="2330.30", offset_seconds=30),
                xauusd_historical_tick(ask="2330.35", offset_seconds=60),
            ]
        },
        bars={
            ("XAUUSD", "M1"): [xauusd_m1_bar(0), xauusd_m1_bar(1)],
        },
    )
