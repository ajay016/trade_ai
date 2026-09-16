"""Invented broker facts; no native terminal, login, orders or external calls."""
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from test_p2_capture import Module, settings
from trading_app.p2.shadow.quote_capture import LocalMT5Source, capture, read_log
from trading_app.p2.shadow.history import HistoricalSource
from trading_app.p2.shadow.account_costs import CostSource
from trading_app.p2.shadow.broker_feasibility import FeasibilitySource
from trading_app.p2.shadow.scenario import draft, bind
from trading_app.p2.shadow.synthetic import assumptions, quote
from trading_app.p2.shadow.replay import replay
from trading_app.services.p2_capture_selftest import FakeClock
from trading_app.services.p2_capture import run as collect
from trading_app.services.p2_exness_check import inspect_terminal, bounded_worker


class ExnessModule(Module):
    COPY_TICKS_ALL = 0

    def __init__(self, clock):
        super().__init__(clock)
        self.account.server = 'Exness-MT5Trial'
        self.account.margin_mode = 2
        self.spec.currency_base = 'XAU'
        self.history_calls = []

    def symbols_get(self, **kwargs):
        return [SimpleNamespace(name='XAUUSDm'), SimpleNamespace(name='BTCUSDm')]

    def copy_ticks_range(self, symbol, start, end, flags):
        self.history_calls.append((symbol, start, end))
        return [1, 2]

    def copy_ticks_from(self, symbol, start, count, flags):
        from datetime import timedelta
        self.history_calls.append((symbol, start, start+timedelta(minutes=1)))
        return [{'time':int(start.timestamp()), 'time_msc':int(start.timestamp()*1000),
                 'bid':3000, 'ask':3001, 'flags':6}]


class ExnessTests(TestCase):
    def setUp(self):
        self.clock = FakeClock(); self.module = ExnessModule(self.clock)
        self.settings = replace(settings(), broker_name='Exness', broker_server='Exness-MT5Trial', broker_symbol='XAUUSDm')

    def test_exness_capture_preserves_broker_suffix_and_raw_utc(self):
        source = LocalMT5Source(self.settings, module=self.module, clock=self.clock.now)
        with TemporaryDirectory() as temp:
            report = capture(source, Path(temp), seconds=2, interval=1, stop=Event(),
                             clock=self.clock.now, monotonic=lambda:self.clock.seconds, sleep=self.clock.sleep)
            directory = Path(temp)/report['run_id']
            self.assertTrue(report['quotes_exported'])
            self.assertEqual((report['broker'], report['broker_symbol']), ('Exness', 'XAUUSDm'))
            self.assertEqual(json.loads((directory/'quotes.jsonl').read_text().splitlines()[0])['broker'], 'Exness')
            sample = read_log(directory)[0][1]['payload']
            self.assertEqual(sample['source_clock_offset_seconds'], 0)
            self.assertEqual(sample['event_at'], sample['original_source_at'])
        self.assertTrue(self.module.closed)

    def test_wrong_server_live_account_cent_symbol_and_ic_clock_rejected(self):
        for changes in ({'broker_symbol':'XAUUSDc'}, {'broker_symbol':'BTCUSDm'}):
            with self.assertRaises(RuntimeError):
                LocalMT5Source(replace(self.settings, **changes), module=self.module)
        with self.assertRaisesRegex(RuntimeError, 'CLOCK_CONFIG'):
            LocalMT5Source(self.settings, module=self.module, source_clock='icmarkets-server')
        source = LocalMT5Source(self.settings, module=self.module)
        self.module.account.trade_mode = 2
        with self.assertRaisesRegex(RuntimeError, 'IDENTITY_MISMATCH'): source.initialize()
        self.module.account.trade_mode = 0; self.module.account.server = 'ICMarketsSC-Demo'
        with self.assertRaisesRegex(RuntimeError, 'IDENTITY_MISMATCH'): source.initialize()

    def test_gold_currency_verified_and_draft_does_not_copy_icmarkets_label(self):
        source = LocalMT5Source(self.settings, module=self.module)
        facts = source.specification()
        plan = draft('fxtradingvision', facts)
        self.assertEqual(plan['parameters']['broker'], 'Exness')
        plan['parameters'] = {k:v for k,v in assumptions(evidence='UNVERIFIED_SCENARIO').to_dict().items()
                              if k not in {'valid_from','valid_until'}}
        with self.assertRaisesRegex(ValueError, 'BROKER_MISMATCH'):
            bind(plan, facts, self.clock.now().isoformat())
        self.module.spec.currency_base = 'BTC'
        with self.assertRaisesRegex(RuntimeError, 'GOLD_CONTRACT'): source.specification()

    def test_replay_cannot_mix_exness_quotes_and_icmarkets_assumptions(self):
        journal = SimpleNamespace(source_fingerprint=lambda:'same')
        with self.assertRaisesRegex(ValueError, 'BROKER_MISMATCH'):
            replay(journal, {'source_fingerprint':'same'}, [replace(quote(0, '3000', '3001'), broker='Exness')], assumptions(), synthetic=True)

    def test_history_old_collector_cannot_mislabel_exness(self):
        for source_class in (HistoricalSource, CostSource, FeasibilitySource):
            with self.assertRaisesRegex(RuntimeError, 'CONFIG_INVALID'):
                source_class(self.settings, module=self.module)

    def test_capture_overrides_are_local_and_do_not_edit_shared_env(self):
        with TemporaryDirectory() as temp:
            root = Path(temp); (root/'pyproject.toml').touch()
            env = root/'.env'; env.write_text('SHARED_P1_PLACEHOLDER=unchanged')
            with patch('trading_app.services.p2_capture.load_settings', return_value=settings()), \
                    patch('trading_app.services.p2_capture.LocalMT5Source') as factory, \
                    patch('trading_app.services.p2_capture.capture', return_value={'run_id':'synthetic'}):
                collect(root, seconds=1, interval=1, quotes_only=True, broker='Exness',
                        broker_symbol='XAUUSDm', expected_server='Exness-MT5Trial')
                actual = factory.call_args.args[0]
                self.assertEqual((actual.broker_name, actual.broker_symbol), ('Exness','XAUUSDm'))
                self.assertEqual(actual.mt5_history_time_offset_hours, 0)
            self.assertEqual(env.read_text(), 'SHARED_P1_PLACEHOLDER=unchanged')

    def test_probe_is_bounded_private_and_not_full_coverage(self):
        report = inspect_terminal(self.module, self.settings, clock=self.clock.now)
        self.assertEqual(report['status'], 'P2_EXNESS_CHECK_OK')
        self.assertEqual(report['margin_mode'], 'HEDGING')
        self.assertEqual(len(self.module.history_calls), 3)
        self.assertTrue(all((end-start).total_seconds()==60 for _,start,end in self.module.history_calls))
        self.assertIn('NOT_THREE_MONTH_COVERAGE', report['coverage'])
        self.assertNotIn('SECRET', json.dumps(report))
        self.assertTrue(self.module.closed)

    def test_probe_wrong_account_and_ambiguous_symbol_do_not_download(self):
        self.module.account.trade_mode = 2
        report = inspect_terminal(self.module, self.settings, clock=self.clock.now)
        self.assertEqual(report['error'], 'P2_EXNESS_USD_DEMO_REQUIRED')
        self.assertEqual(self.module.history_calls, [])
        self.module.account.trade_mode = 0
        self.module.symbols_get = lambda **kwargs:[SimpleNamespace(name='XAUUSDm'),SimpleNamespace(name='XAUUSD')]
        report = inspect_terminal(self.module, self.settings, clock=self.clock.now)
        self.assertEqual(report['error'], 'P2_EXNESS_SELECT_BROKER_SYMBOL')
        self.assertEqual(self.module.history_calls, [])

    def test_skip_history_only_checks_current_identity_and_quote(self):
        report = inspect_terminal(self.module, self.settings, clock=self.clock.now, skip_history=True)
        self.assertEqual(report['status'], 'P2_EXNESS_CHECK_OK')
        self.assertEqual(self.module.history_calls, [])

    def test_native_timeout_and_interrupt_stop_worker_and_preserve_phase(self):
        class Worker:
            exitcode = None
            alive = True
            def start(self): pass
            def join(self, timeout=None): pass
            def is_alive(self): return self.alive
            def terminate(self): self.alive = False
        with TemporaryDirectory() as temp:
            path = Path(temp)/'report.json'
            path.write_text(json.dumps({'phase':'HISTORY_89_DAYS','orders_enabled':False}))
            worker = Worker()
            result = bounded_worker(worker, path, timeout=0)
            self.assertFalse(worker.is_alive())
            self.assertEqual(result['error'], 'P2_MT5_CHECK_TIMEOUT')
            self.assertEqual(result['phase'], 'HISTORY_89_DAYS')
            worker = Worker()
            def interrupt(timeout=None):
                if worker.alive: raise KeyboardInterrupt()
            worker.join = interrupt
            with self.assertRaises(KeyboardInterrupt): bounded_worker(worker, path, timeout=0)
            self.assertFalse(worker.is_alive())
            self.assertEqual(json.loads(path.read_text())['error'], 'P2_EXNESS_CHECK_INTERRUPTED')
