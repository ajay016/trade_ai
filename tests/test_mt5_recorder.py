import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_specification, xauusd_tick
from trading_app.config import load_settings
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.mt5_gateway.real import MT5UnavailableError
from trading_app.services.mt5_recorder import run_loop, run_once


class MT5RecorderTests(TestCase):
    def test_run_once_writes_xauusd_jsonl_observation(self) -> None:
        with TemporaryDirectory() as directory:
            settings = load_settings(
                env_file=None,
                environ={
                    "TRADE_AI_DATA_DIR": directory,
                    "TRADE_AI_BROKER_NAME": "Fake Broker",
                    "TRADE_AI_BROKER_SERVER": "Fake-Demo",
                },
            )
            gateway = FakeMT5Gateway(
                specifications={"XAUUSD": xauusd_specification()},
                ticks={"XAUUSD": [xauusd_tick()]},
            )

            result = run_once(settings, gateway=gateway, collection_run_id="unit-once")

            self.assertEqual(result.output_path.parent, Path(directory) / "raw" / "mt5" / "xauusd")
            lines = result.output_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)

        record = json.loads(lines[0])
        self.assertEqual(result.collection_run_id, "unit-once")
        self.assertEqual(record["source"], "mt5")
        self.assertEqual(record["collection_run_id"], "unit-once")
        self.assertEqual(record["collection_mode"], "once")
        self.assertIn("collection_started_at", record)
        self.assertEqual(record["canonical_symbol"], "XAUUSD")
        self.assertEqual(record["broker_symbol"], "XAUUSD")
        self.assertEqual(record["broker_name"], "Fake Broker")
        self.assertEqual(record["account_type"], "demo")
        self.assertEqual(record["bid"], "2330.10")
        self.assertEqual(record["ask"], "2330.25")
        self.assertEqual(record["spread_price"], "0.15")
        self.assertEqual(record["spread_points"], "15")
        self.assertIsNone(record["source_event_time"])
        self.assertEqual(record["source_timestamp_status"], "MISSING")
        self.assertIsNone(record["source_time_offset_ms"])
        self.assertEqual(record["source_time_raw"], {})

    def test_run_once_is_xauusd_only(self) -> None:
        settings = load_settings(
            env_file=None,
            environ={"TRADE_AI_CANONICAL_SYMBOL": "BTCUSD"},
        )
        gateway = FakeMT5Gateway(
            specifications={"XAUUSD": xauusd_specification()},
            ticks={"XAUUSD": [xauusd_tick()]},
        )

        with self.assertRaisesRegex(ValueError, "XAUUSD only"):
            run_once(settings, gateway=gateway)

    def test_real_gateway_requires_explicit_read_only_flag(self) -> None:
        settings = load_settings(env_file=None, environ={})

        with self.assertRaisesRegex(ValueError, "ALLOW_REAL_MT5"):
            run_once(settings)

    def test_run_loop_collects_multiple_samples_without_sleeping_in_tests(self) -> None:
        with TemporaryDirectory() as directory:
            settings = load_settings(
                env_file=None,
                environ={
                    "TRADE_AI_DATA_DIR": directory,
                    "TRADE_AI_BROKER_NAME": "Fake Broker",
                    "TRADE_AI_BROKER_SERVER": "Fake-Demo",
                },
            )
            gateway = FakeMT5Gateway(
                specifications={"XAUUSD": xauusd_specification()},
                ticks={"XAUUSD": [xauusd_tick(offset_seconds=1), xauusd_tick(offset_seconds=2)]},
            )

            summary = run_loop(
                settings,
                interval_seconds=1,
                max_samples=2,
                gateway=gateway,
                sleep=lambda _seconds: None,
                collection_run_id="unit-loop",
            )

            self.assertEqual(summary.attempts, 2)
            self.assertEqual(summary.written, 2)
            self.assertEqual(summary.failures, 0)
            self.assertFalse(summary.stopped_by_user)
            self.assertEqual(summary.collection_run_id, "unit-loop")
            self.assertIsNotNone(summary.last_output_path)
            lines = summary.last_output_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            records = [json.loads(line) for line in lines]
            self.assertEqual({record["collection_run_id"] for record in records}, {"unit-loop"})
            self.assertEqual({record["collection_mode"] for record in records}, {"loop"})

    def test_run_loop_counts_safe_failures_and_continues(self) -> None:
        with TemporaryDirectory() as directory:
            settings = load_settings(
                env_file=None,
                environ={"TRADE_AI_DATA_DIR": directory},
            )
            gateway = OneFailureThenSuccessGateway()
            errors: list[Exception] = []

            summary = run_loop(
                settings,
                interval_seconds=1,
                max_samples=1,
                gateway=gateway,
                sleep=lambda _seconds: None,
                on_error=errors.append,
            )

            self.assertEqual(summary.attempts, 2)
            self.assertEqual(summary.written, 1)
            self.assertEqual(summary.failures, 1)
            self.assertEqual(len(errors), 1)

    def test_run_loop_supports_keyboard_interrupt_summary(self) -> None:
        settings = load_settings(env_file=None, environ={})
        gateway = FakeMT5Gateway(
            specifications={"XAUUSD": xauusd_specification()},
            ticks={"XAUUSD": [xauusd_tick()]},
        )

        summary = run_loop(
            settings,
            interval_seconds=1,
            gateway=gateway,
            sleep=_raise_keyboard_interrupt,
        )

        self.assertEqual(summary.written, 1)
        self.assertTrue(summary.stopped_by_user)


class OneFailureThenSuccessGateway:
    def __init__(self) -> None:
        self._calls = 0

    def get_symbol_specification(self, _broker_symbol: str):
        return xauusd_specification()

    def get_latest_tick(self, _broker_symbol: str):
        self._calls += 1
        if self._calls == 1:
            raise MT5UnavailableError("fake temporary disconnect")
        return xauusd_tick()


def _raise_keyboard_interrupt(_seconds: float) -> None:
    raise KeyboardInterrupt
