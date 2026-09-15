import asyncio
import contextlib
from dataclasses import replace
from datetime import timedelta
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import patch

from trading_app.config import HistoryOffsetMode, Settings
from trading_app.p2.shadow.inputs import Assumptions
from trading_app.p2.shadow.quote_capture import CaptureError, CaptureLog, LocalMT5Source, capture, materialize, read_log
from trading_app.p2.storage.journal import WriterLock
from trading_app.services.p2_capture import main, paired_jobs, run, selected_run
from trading_app.services.p2_capture_selftest import FakeClock, FakeQuoteSource, run_selftest


class Module:
    """Explicit receive-only fake; missing execution/history methods are intentional."""
    def __init__(self, clock):
        self.clock, self.closed = clock, False
        self.account = SimpleNamespace(trade_mode=0, server="ICMarketsSC-Demo", currency="USD", login="SECRET")
        self.spec = SimpleNamespace(visible=True, currency_profit="USD", point=.01, trade_contract_size=100,
                                    volume_min=.01, volume_max=100, volume_step=.01, trade_tick_size=.01,
                                    trade_stops_level=10, trade_freeze_level=5, trade_mode=4)
        self.raw = SimpleNamespace(time_msc=int(clock.now().timestamp()*1000), time=int(clock.now().timestamp()),
                                   bid=3000, ask=3001)

    def initialize(self, **kwargs): return True
    def shutdown(self): self.closed = True
    def account_info(self): return self.account
    def terminal_info(self): return SimpleNamespace(connected=True)
    def symbol_info(self, symbol): return self.spec
    def symbol_select(self, symbol, selected): return True
    def symbol_info_tick(self, symbol):
        self.clock.sleep(.05)
        return self.raw


def settings():
    return Settings(allow_real_mt5=True, broker_name="ICMarkets", broker_server="ICMarketsSC-Demo",
                    mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST)


class AdapterTests(TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.module = Module(self.clock)
        self.source = LocalMT5Source(settings(), module=self.module, clock=self.clock.now)

    def test_receipt_after_call_and_no_account_leak(self):
        self.source.initialize()
        sample = self.source.poll()
        self.assertEqual(sample["quality"], "OK")
        self.assertEqual(sample["received_at"], self.clock.now().isoformat())
        self.assertNotEqual(sample["received_at"], sample["event_at"])
        spec = self.source.specification()
        self.assertNotIn("SECRET", json.dumps(spec))
        self.assertEqual(spec["stops_distance"], "0.10")
        self.assertEqual(spec["freeze_distance"], "0.05")
        self.assertIsNone(spec["commission_per_lot_per_side"])
        self.source.close()
        self.assertTrue(self.module.closed)

    def test_strict_identity_missing_live_wrong_server_currency(self):
        for key, value in [("trade_mode", None), ("trade_mode", 2), ("server", "Other-Demo"), ("currency", "EUR")]:
            self.module = Module(self.clock)
            setattr(self.module.account, key, value)
            source = LocalMT5Source(settings(), module=self.module, clock=self.clock.now)
            with self.assertRaisesRegex(CaptureError, "IDENTITY_MISMATCH"):
                source.initialize()

    def test_config_rejects_non_icmarkets_or_unapproved_connection(self):
        for changes in ({"allow_real_mt5": False}, {"broker_name": "Exness"}, {"broker_symbol": "BTCUSD"}):
            with self.assertRaises(CaptureError):
                LocalMT5Source(replace(settings(), **changes), module=self.module)

    def test_cached_fresh_quote_is_not_usable_without_connection(self):
        for connected, quality in ((False, 'TERMINAL_DISCONNECTED'), (None, 'TERMINAL_CONNECTION_UNKNOWN')):
            self.module.terminal_info = lambda: SimpleNamespace(connected=connected, private='SECRET')
            sample = self.source.poll()
            self.assertEqual(sample['quality'], quality)
            self.assertEqual(sample['terminal_connected'], connected)
            self.assertIsNotNone(sample['event_at'])
            self.assertNotIn('SECRET', json.dumps(sample))

    def test_same_server_account_switch_is_detected_without_persistence(self):
        self.source.initialize()
        self.module.account.login = "DIFFERENT_PRIVATE_ACCOUNT"
        with self.assertRaisesRegex(CaptureError, "IDENTITY_CHANGED"):
            self.source.specification()

    def test_missing_future_stale_and_raw_clock_preserved(self):
        self.module.raw.time_msc = None
        self.module.raw.time = None
        self.assertEqual(self.source.poll()["quality"], "SOURCE_TIME_MISSING")
        self.module.raw.time_msc = int((self.clock.now()+timedelta(hours=3)).timestamp()*1000)
        raw = self.source.poll()
        self.assertEqual(raw["quality"], "SOURCE_TIME_FUTURE")
        self.assertNotEqual(raw["received_at"], raw["event_at"])
        self.module.raw.time_msc = int((self.clock.now()-timedelta(seconds=400)).timestamp()*1000)
        self.assertEqual(self.source.poll()["quality"], "STALE_QUOTE")

    def test_explicit_server_normalization_does_not_hide_pc_clock_skew(self):
        source = LocalMT5Source(settings(), module=self.module, clock=self.clock.now, source_clock="icmarkets-server")
        self.module.raw.time_msc += 10_800_000
        sample = source.poll()
        self.assertEqual(sample["quality"], "OK")
        self.assertEqual(sample["source_clock_offset_seconds"], 10800)
        self.assertNotEqual(sample["event_at"], sample["original_source_at"])
        self.module.raw.time_msc += 30000
        self.assertEqual(source.poll()["quality"], "SOURCE_TIME_FUTURE")

    def test_unsupported_clock_mode_and_currency_blocked(self):
        with self.assertRaises(CaptureError):
            LocalMT5Source(replace(settings(), mt5_history_offset_mode=HistoryOffsetMode.FIXED),
                           module=self.module, source_clock="icmarkets-server")
        self.module.spec.currency_profit = "EUR"
        with self.assertRaises(CaptureError):
            self.source.specification()


class CaptureTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.clock = FakeClock()
        self.source = FakeQuoteSource(self.clock)

    def collect(self):
        report = capture(self.source, self.root, seconds=4, interval=1, stop=Event(),
                         clock=self.clock.now, monotonic=lambda:self.clock.seconds, sleep=self.clock.sleep)
        self.directory = self.root / report["run_id"]
        return report

    def test_dedupe_first_receipt_export_and_hash_rebuild(self):
        report = self.collect()
        self.assertEqual(report["distinct_quotes"], 3)
        self.assertEqual(report["duplicate_snapshots"], 1)
        self.assertEqual(materialize(self.directory), report)
        quotes = [json.loads(line) for line in (self.directory/"quotes.jsonl").read_text().splitlines()]
        self.assertEqual(quotes[0]["received_at"], quotes[0]["event_at"])
        self.assertEqual(quotes[0]["provenance"], "SYNTHETIC")
        template = json.loads((self.directory/"replay_assumptions.template.json").read_text())
        self.assertIsNone(template["max_combined_risk_usd"])
        self.assertIsNone(template["commission_per_lot_per_side"])
        with self.assertRaises(ValueError):
            Assumptions(**template)

    def test_hash_tamper_rejected(self):
        self.collect()
        path = self.directory/"capture.jsonl"
        path.write_text(path.read_text().replace('"bid":"3000"', '"bid":"3009"'))
        with self.assertRaisesRegex(CaptureError, "HASH_MISMATCH"):
            materialize(self.directory)

    def test_torn_tail_invalidates_export_without_changing_source(self):
        self.collect()
        path = self.directory/"capture.jsonl"
        with path.open("ab") as stream: stream.write(b'{"partial":')
        before = path.read_bytes()
        report = materialize(self.directory)
        self.assertIn("INTERRUPTED_CAPTURE", report["issues"])
        self.assertFalse((self.directory/"quotes.jsonl").exists())
        self.assertEqual(path.read_bytes(), before)

    def test_future_clock_blocks_export_but_preserves_raw(self):
        poll = self.source.poll
        self.source.poll = lambda: poll() | {"quality":"SOURCE_TIME_FUTURE"}
        report = self.collect()
        self.assertFalse(report["quotes_exported"])
        self.assertEqual(report["samples"], 4)
        self.assertEqual(len(read_log(self.directory)[0]), 6)

    def test_crossed_and_conflicting_tied_quotes_block_export(self):
        poll = self.source.poll
        self.source.poll = lambda: poll() | {"ask":"2999"}
        self.assertIn("INVALID_BID_ASK", self.collect()["issues"])
        self.source = FakeQuoteSource(self.clock)
        poll = self.source.poll
        self.source.poll = lambda: poll() | {"bid":str(3000+self.source.calls/100)}
        report = self.collect()
        self.assertIn("AMBIGUOUS_OR_REGRESSING_QUOTE", report["issues"])

    def test_spec_change_and_bounded_retry_close_source(self):
        spec = self.source.specification
        self.source.specification = lambda: spec() | {"contract_size":str(100+self.source.calls)}
        with self.assertRaisesRegex(CaptureError,"SPEC_CHANGED"):
            self.collect()
        self.assertTrue(self.source.closed)
        self.source = FakeQuoteSource(self.clock)
        def unavailable(): raise CaptureError("P2_MT5_QUOTE_UNAVAILABLE")
        self.source.poll = unavailable
        with self.assertRaises(CaptureError):
            self.collect()
        self.assertTrue(self.source.closed)

    def test_invalid_bounds_do_not_connect(self):
        self.source.initialize = lambda: self.fail("must not connect")
        with self.assertRaises(CaptureError):
            capture(self.source,self.root,seconds=0,interval=1,stop=Event())

    def test_stop_event_ends_loop_and_missing_quotes_not_exported(self):
        stop = Event(); stop.set()
        report = capture(self.source,self.root,seconds=4,interval=1,stop=stop,
                         clock=self.clock.now,monotonic=lambda:self.clock.seconds,sleep=self.clock.sleep)
        self.assertFalse(report["quotes_exported"])
        self.assertTrue(self.source.closed)

    def test_disk_failure_is_not_a_success(self):
        with patch("trading_app.p2.shadow.quote_capture.os.fsync",side_effect=OSError("disk")):
            with self.assertRaises(OSError): self.collect()
        self.assertTrue(self.source.closed)

    def test_cli_private_errors_status_and_path_guard(self):
        output = io.StringIO()
        with patch("trading_app.services.p2_capture.run",side_effect=RuntimeError("SECRET")), contextlib.redirect_stdout(output):
            self.assertEqual(main(["record"]),2)
        self.assertNotIn("SECRET",output.getvalue())
        with self.assertRaises(ValueError): selected_run(self.root,"../../.env")
        with patch("trading_app.services.p2_capture.LocalMT5Source",return_value=self.source), \
                patch("trading_app.services.p2_capture.load_settings",return_value=settings()):
            (self.root/"pyproject.toml").write_text("")
            with WriterLock(self.root/".secrets/p2/quotes.lock"):
                with self.assertRaisesRegex(RuntimeError,"P2_ALREADY_RUNNING"):
                    run(self.root,seconds=1,interval=1,quotes_only=True)

    def test_selftest_saved_file(self):
        report = run_selftest(self.root)
        self.assertEqual(report["status"],"P2_CAPTURE_SYNTHETIC_OK")
        self.assertEqual(json.loads((self.root/"data/p2/reports/capture_selftest.json").read_text()),report)


class PairTests(IsolatedAsyncioTestCase):
    async def test_both_finish(self):
        stop = Event()
        async def telegram(): await asyncio.sleep(.01)
        result = await paired_jobs(lambda:{"quotes":3},telegram(),stop,1)
        self.assertEqual(result,{"quotes":3})
        self.assertTrue(stop.is_set())

    async def test_failure_cancels_telegram(self):
        stopped = Event(); stop = Event()
        async def telegram():
            try: await asyncio.sleep(30)
            finally: stopped.set()
        def fail(): raise CaptureError("P2_MT5_CONNECTION_FAILED")
        with self.assertRaises(CaptureError):
            await paired_jobs(fail,telegram(),stop,1)
        self.assertTrue(stopped.is_set())
        self.assertTrue(stop.is_set())
