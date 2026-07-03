from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_historical_tick, xauusd_m1_bar, xauusd_specification
from tests.test_mt5_history_recorder import _settings
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.services.mt5_history_backfill import (
    BackfillStatus,
    run_history_backfill,
)


class MT5HistoryBackfillTests(TestCase):
    def test_writes_each_weekday_as_a_separate_immutable_run(self) -> None:
        with TemporaryDirectory() as directory:
            summary = run_history_backfill(
                _settings(directory),
                start_date=date(2026, 6, 22),
                end_date=date(2026, 6, 23),
                session_start=time(8, 0),
                session_end=time(8, 2),
                run_prefix="fake-session",
                gateway=_gateway_for_dates(date(2026, 6, 22), date(2026, 6, 23)),
            )

        self.assertEqual(summary.written, 2)
        self.assertEqual(summary.failed, 0)
        self.assertEqual(len({window.run_id for window in summary.windows}), 2)
        self.assertTrue(all(window.manifest_path for window in summary.windows))

    def test_repeated_backfill_skips_existing_runs(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            arguments = {
                "start_date": date(2026, 6, 22),
                "end_date": date(2026, 6, 23),
                "session_start": time(8, 0),
                "session_end": time(8, 2),
                "run_prefix": "repeat-session",
            }
            run_history_backfill(
                settings,
                gateway=_gateway_for_dates(date(2026, 6, 22), date(2026, 6, 23)),
                **arguments,
            )
            repeated = run_history_backfill(
                settings,
                gateway=_gateway_for_dates(date(2026, 6, 22), date(2026, 6, 23)),
                **arguments,
            )

        self.assertEqual(repeated.written, 0)
        self.assertEqual(repeated.skipped_existing, 2)
        self.assertTrue(
            all(window.status == BackfillStatus.SKIPPED_EXISTING for window in repeated.windows)
        )

    def test_weekends_are_skipped_without_requesting_history(self) -> None:
        gateway = _gateway_for_dates()
        summary = run_history_backfill(
            _settings("unused"),
            start_date=date(2026, 6, 27),
            end_date=date(2026, 6, 28),
            session_start=time(8, 0),
            session_end=time(8, 2),
            run_prefix="weekend-session",
            gateway=gateway,
        )

        self.assertEqual(summary.skipped_weekend, 2)
        self.assertEqual(gateway.calls[("get_ticks_range", "XAUUSD")], 0)

    def test_missing_broker_history_is_reported_and_next_date_continues(self) -> None:
        with TemporaryDirectory() as directory:
            summary = run_history_backfill(
                _settings(directory),
                start_date=date(2026, 6, 22),
                end_date=date(2026, 6, 23),
                session_start=time(8, 0),
                session_end=time(8, 2),
                run_prefix="partial-session",
                gateway=_gateway_for_dates(date(2026, 6, 23)),
            )

        self.assertEqual(summary.failed, 1)
        self.assertEqual(summary.written, 1)
        self.assertIn("no ticks", summary.windows[0].error or "")


def _gateway_for_dates(*dates: date) -> FakeMT5Gateway:
    ticks = []
    bars = []
    for session_date in dates:
        start = datetime.combine(session_date, time(8, 0), tzinfo=UTC)
        for seconds in (0, 30, 60, 90):
            source = xauusd_historical_tick(offset_seconds=seconds)
            ticks.append(
                replace(
                    source,
                    event_time=start + timedelta(seconds=seconds),
                    retrieved_at=start + timedelta(hours=1),
                )
            )
        for minute in (0, 1):
            source_bar = xauusd_m1_bar(minute)
            bars.append(
                replace(
                    source_bar,
                    start_time=start + timedelta(minutes=minute),
                    retrieved_at=start + timedelta(hours=1),
                )
            )
    return FakeMT5Gateway(
        specifications={"XAUUSD": xauusd_specification()},
        ticks={"XAUUSD": []},
        historical_ticks={"XAUUSD": ticks},
        bars={("XAUUSD", "M1"): bars},
    )
