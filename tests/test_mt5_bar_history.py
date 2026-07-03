import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_m1_bar, xauusd_specification
from trading_app.config import load_settings
from trading_app.data_storage.bar_history import summarize_bar_chunk
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.services.mt5_bar_history import (
    collect_m1_bar_history,
    probe_m1_bar_history,
)


class MT5BarHistoryTests(TestCase):
    def test_probe_reports_available_and_unavailable_chunks_without_ticks(self) -> None:
        with TemporaryDirectory() as directory:
            gateway = _gateway(date(2026, 6, 29))
            summary = probe_m1_bar_history(
                _settings(directory),
                start_date=date(2026, 6, 27),
                end_date=date(2026, 6, 29),
                probe_id="five-year-probe-test",
                chunk_days=1,
                gateway=gateway,
                clock=_clock,
            )
            payload = json.loads(summary.report_path.read_text(encoding="utf-8"))

        self.assertEqual(summary.available, 1)
        self.assertEqual(summary.unavailable, 2)
        self.assertEqual(summary.bar_count, 2)
        self.assertEqual(payload["available_chunks"], 1)
        self.assertEqual(payload["estimated_jsonl_bytes"], 2 * 512)
        self.assertEqual(gateway.calls[("get_ticks_range", "XAUUSD")], 0)

    def test_collects_immutable_chunks_and_resumes_by_skipping_them(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            first_gateway = _gateway(date(2026, 6, 22), date(2026, 6, 23))
            arguments = {
                "start_date": date(2026, 6, 22),
                "end_date": date(2026, 6, 23),
                "dataset_id": "two-year-bars-test",
                "chunk_days": 1,
                "clock": _clock,
            }
            first = collect_m1_bar_history(
                settings,
                gateway=first_gateway,
                **arguments,
            )
            resumed_gateway = _gateway()
            resumed = collect_m1_bar_history(
                settings,
                gateway=resumed_gateway,
                **arguments,
            )
            manifests = sorted(
                Path(directory).rglob("bar_history/**/chunks/*/manifest.json")
            )
            first_manifest = json.loads(manifests[0].read_text(encoding="utf-8"))

        self.assertEqual(first.written, 2)
        self.assertEqual(first.failed, 0)
        self.assertEqual(resumed.skipped_existing, 2)
        self.assertEqual(resumed_gateway.calls[("get_bars_range", "XAUUSD:M1")], 0)
        self.assertEqual(len(manifests), 2)
        self.assertEqual(first_manifest["source"], "mt5_bar_history")
        self.assertEqual(
            first_manifest["history_time_offset_mode"],
            "ICMARKETS_US_DST",
        )
        self.assertEqual(first_manifest["quality"]["quality_state"], "OK")
        self.assertEqual(len(first_manifest["files"]["bars_sha256"]), 64)
        self.assertEqual(first_gateway.calls[("get_ticks_range", "XAUUSD")], 0)

    def test_resume_rejects_a_tampered_saved_chunk(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            arguments = {
                "start_date": date(2026, 6, 22),
                "end_date": date(2026, 6, 22),
                "dataset_id": "tamper-test",
                "chunk_days": 1,
                "clock": _clock,
            }
            collect_m1_bar_history(
                settings,
                gateway=_gateway(date(2026, 6, 22)),
                **arguments,
            )
            bars_path = next(Path(directory).rglob("bar_history/**/bars_m1.jsonl"))
            bars_path.write_text("modified\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                collect_m1_bar_history(
                    settings,
                    gateway=_gateway(),
                    **arguments,
                )

    def test_same_dataset_id_cannot_change_the_request(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            collect_m1_bar_history(
                settings,
                start_date=date(2026, 6, 22),
                end_date=date(2026, 6, 23),
                dataset_id="locked-request",
                chunk_days=1,
                gateway=_gateway(date(2026, 6, 22), date(2026, 6, 23)),
                clock=_clock,
            )

            with self.assertRaisesRegex(ValueError, "different bars-history request"):
                collect_m1_bar_history(
                    settings,
                    start_date=date(2026, 6, 22),
                    end_date=date(2026, 6, 23),
                    dataset_id="locked-request",
                    chunk_days=2,
                    gateway=_gateway(date(2026, 6, 22), date(2026, 6, 23)),
                    clock=_clock,
                )

    def test_quality_blocks_duplicate_and_out_of_order_start_times(self) -> None:
        start = datetime(2026, 6, 22, tzinfo=UTC)
        later = _bar(start + timedelta(minutes=1))
        earlier = _bar(start)
        quality = summarize_bar_chunk(
            [later, earlier, earlier],
            requested_start=start,
            requested_end=start + timedelta(days=1),
        )

        self.assertEqual(quality.duplicate_start_count, 1)
        self.assertEqual(quality.out_of_order_count, 1)
        self.assertEqual(quality.quality_state, "BLOCKED")

    def test_rejects_current_or_future_dates(self) -> None:
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "completed UTC date"):
                probe_m1_bar_history(
                    _settings(directory),
                    start_date=date(2026, 6, 30),
                    end_date=date(2026, 6, 30),
                    probe_id="unfinished-date",
                    gateway=_gateway(date(2026, 6, 30)),
                    clock=_clock,
                )

    def test_icmarkets_requires_seasonal_history_normalization(self) -> None:
        with TemporaryDirectory() as directory:
            settings = load_settings(
                env_file=None,
                environ={
                    "TRADE_AI_DATA_DIR": directory,
                    "TRADE_AI_BROKER_NAME": "ICMarkets",
                    "TRADE_AI_BROKER_SERVER": "ICMarkets-Demo",
                },
            )

            with self.assertRaisesRegex(ValueError, "ICMARKETS_US_DST"):
                probe_m1_bar_history(
                    settings,
                    start_date=date(2026, 6, 22),
                    end_date=date(2026, 6, 23),
                    probe_id="missing-seasonal-mode",
                    gateway=_gateway(date(2026, 6, 22), date(2026, 6, 23)),
                    clock=_clock,
                )


def _settings(directory: str):
    return load_settings(
        env_file=None,
        environ={
            "TRADE_AI_DATA_DIR": directory,
            "TRADE_AI_BROKER_NAME": "ICMarkets",
            "TRADE_AI_BROKER_SERVER": "ICMarkets-Demo",
            "TRADE_AI_BROKER_SYMBOL": "XAUUSD",
            "TRADE_AI_ACCOUNT_TYPE": "demo",
            "TRADE_AI_MT5_HISTORY_OFFSET_MODE": "ICMARKETS_US_DST",
        },
    )


def _gateway(*dates: date) -> FakeMT5Gateway:
    bars = []
    for session_date in dates:
        start = datetime.combine(session_date, datetime.min.time(), tzinfo=UTC)
        bars.extend((_bar(start), _bar(start + timedelta(minutes=1))))
    return FakeMT5Gateway(
        specifications={"XAUUSD": xauusd_specification()},
        ticks={"XAUUSD": []},
        bars={("XAUUSD", "M1"): bars},
    )


def _bar(start_time: datetime):
    return replace(
        xauusd_m1_bar(),
        start_time=start_time,
        retrieved_at=start_time + timedelta(days=1),
    )


def _clock() -> datetime:
    return datetime(2026, 6, 30, 12, 0, tzinfo=UTC)
