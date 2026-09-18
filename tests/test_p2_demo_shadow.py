"""Invented signal/native API fixtures; these tests place no trades."""
from copy import deepcopy
import asyncio
from dataclasses import replace
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo as core
import test_p2_exness as exness
from trading_app.p2.demo.coordinator import ShadowRecorder
from trading_app.p2.demo.engine import candidate, plans
from trading_app.p2.demo.native_checks import NativeChecks
from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.shadow.quote_capture import LocalMT5Source
from trading_app.p2.shadow.synthetic import NOW, message
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.storage.journal import Journal
from trading_app.p2.telegram_gateway.fake_recorder import FakeRecorderSource
from trading_app.services.p2_demo_shadow import run


class NativeTests(TestCase):
    def setUp(self):
        self.fixture = core.DemoTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        ex = exness.ExnessTests(); ex.setUp()
        self.module, self.clock = ex.module, ex.clock
        m = self.module
        m.account.trade_allowed = m.account.trade_expert = True
        m.account.equity = 1000; m.account.margin_free = 1000
        m.terminal_info = lambda: SimpleNamespace(connected=True, trade_allowed=True, tradeapi_disabled=False)
        m.positions_get = lambda: (); m.orders_get = lambda: ()
        m.spec.filling_mode = 1
        m.TRADE_ACTION_DEAL = 1; m.ORDER_TYPE_BUY = 0; m.ORDER_TYPE_SELL = 1
        m.ORDER_FILLING_FOK = 0; m.ORDER_TIME_GTC = 0
        self.calls = []
        m.order_check = lambda r: self.calls.append(r) or SimpleNamespace(retcode=0)
        m.order_calc_margin = lambda *args: 10
        m.order_calc_profit = lambda *args: -11.1
        self.source = LocalMT5Source(ex.settings, module=m, clock=self.clock.now)
        self.source.initialize()
        self.broker = NativeChecks(self.source)
        self.settings = replace(self.fixture.settings, expected_server=ex.settings.broker_server)
        self.requests = plans(candidate(self.fixture.row, self.fixture.now, self.settings),
                              self.fixture.facts, self.fixture.settings, self.fixture.now)

    def test_native_two_leg_calculations_and_private_fields(self):
        snapshot = self.broker.snapshot()
        result = self.broker.check_pair(self.requests, snapshot, self.settings)
        self.assertFalse(result['blockers'])
        self.assertEqual(result['combined_margin_usd'], '20')
        self.assertEqual(float(result['broker_stop_risk_with_buffer_usd']), 23.2)
        self.assertEqual(len(self.calls), 2)
        self.assertNotIn('SECRET', json.dumps(snapshot))
        self.assertFalse(hasattr(self.broker, 'submit'))

    def test_combined_margin_not_each_leg_alone(self):
        self.module.account.margin_free = 35
        result = self.broker.check_pair(self.requests, self.broker.snapshot(), self.settings)
        self.assertIn('P2_DEMO_COMBINED_MARGIN_LIMIT', result['blockers'])

    def test_missing_native_calculation_or_exposure_is_unknown(self):
        self.module.positions_get = lambda: None
        with self.assertRaisesRegex(ValueError, 'EXPOSURE_UNKNOWN'): self.broker.snapshot()
        self.module.positions_get = lambda: ()
        self.module.order_calc_margin = lambda *args: None
        with self.assertRaisesRegex(ValueError, 'CALCULATION_UNAVAILABLE'):
            self.broker.check_pair(self.requests, self.broker.snapshot(), self.settings)

    def test_native_reject_risk_and_fok(self):
        self.module.order_check = lambda r: SimpleNamespace(retcode=10016)
        self.module.order_calc_profit = lambda *args: -30
        result = self.broker.check_pair(self.requests, self.broker.snapshot(), self.settings)
        self.assertIn('P2_DEMO_BROKER_CHECK_REJECTED', result['blockers'])
        self.assertIn('P2_DEMO_BROKER_RISK_LIMIT', result['blockers'])
        self.module.spec.filling_mode = 0
        with self.assertRaisesRegex(ValueError, 'FOK_NOT_SUPPORTED'):
            self.broker.check_pair(self.requests, self.broker.snapshot(), self.settings)

    def test_account_switch_and_real_account_fail(self):
        self.module.account.login = 'OTHER_PRIVATE'
        with self.assertRaisesRegex(RuntimeError, 'IDENTITY_CHANGED'): self.broker.snapshot()
        self.module.account.trade_mode = 2
        with self.assertRaisesRegex(RuntimeError, 'IDENTITY_MISMATCH'): self.broker.snapshot()

    def test_equity_decline_does_not_become_negative_loss(self):
        self.assertEqual(self.broker.snapshot()['loss_used_usd'], '0')
        self.module.account.equity = 950
        self.assertEqual(self.broker.snapshot()['loss_used_usd'], '50')
        self.module.account.equity = 1050
        self.assertEqual(self.broker.snapshot()['loss_used_usd'], '0')


class CoordinatorTests(TestCase):
    def setUp(self):
        self.fixture = core.DemoTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.journal = Journal(self.root/'raw.jsonl', {CHAT: PROVIDER})
        self.now = NOW
        self.calls = []
        def check(requests, snapshot, settings):
            self.calls.append(deepcopy(requests))
            return {'checks': [{'check_passed': True}]*2, 'blockers': []}
        self.broker = SimpleNamespace(snapshot=lambda: self.fixture.facts, check_pair=check)
        self.recorder = self.new_recorder()
        self.recorder.last_roundtrip = NOW.isoformat()
        self.now = NOW + timedelta(seconds=1)

    def new_recorder(self):
        return ShadowRecorder(FakeRecorderSource(), self.journal, self.root/'recorder.json', 10,
                              broker=self.broker, settings=self.fixture.settings,
                              report_path=self.root/'report.json', clock=lambda: self.now)

    def test_fresh_signal_persisted_before_checks_and_no_duplicate_restart(self):
        self.recorder.persist([message()])
        row = next(iter(self.journal.rows.values()))
        self.assertEqual(row['demo_shadow']['status'], 'PASSED_REQUEST_CHECKS')
        self.assertEqual(len(self.calls), 1)
        self.recorder.persist([message()])
        self.new_recorder().persist([message()])
        self.assertEqual(len(self.calls), 1)
        self.recorder.status('STOPPED')
        report = json.loads((self.root/'report.json').read_text())
        self.assertTrue(report['fresh_signal_shadow_verified'])
        self.assertEqual(report['orders_sent'], 0)
        self.assertNotIn('3001', json.dumps(report))

    def test_backfill_and_preexisting_rows_cannot_become_candidates(self):
        self.recorder.persist([message(capture_mode=CaptureMode.BACKFILL)])
        self.recorder.persist([message()])
        self.assertFalse(self.calls)

    def test_edit_in_same_batch_supersedes_initial(self):
        self.recorder.persist([message(), message(kind=MessageEventKind.EDIT, edited_at=self.now,
            body=message().text.replace('2990','2989'))])
        self.assertFalse(self.calls)
        results = [r['demo_shadow'] for r in self.journal.rows.values() if 'demo_shadow' in r]
        self.assertTrue(all('P2_DEMO_REVISED_SIGNAL' in r['blockers'] for r in results))

    def test_identical_instruction_edit_does_not_block_initial_or_count_twice(self):
        self.recorder.persist([message(), message(kind=MessageEventKind.EDIT, edited_at=self.now)])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.recorder.evaluated, 1)

    def test_stale_and_pre_session_signal(self):
        self.recorder.persist([message(seconds=-1)])
        self.assertFalse(self.calls)
        self.now += timedelta(seconds=30)
        self.recorder.persist([message(mid=2)])
        self.assertFalse(self.calls)

    def test_slow_native_call_does_not_certify_stale_quote(self):
        def slow(*args):
            self.now += timedelta(seconds=4)
            return {'checks': [], 'blockers': []}
        self.broker.check_pair = slow
        self.recorder.persist([message()])
        result = next(iter(self.journal.rows.values()))['demo_shadow']
        self.assertEqual(result['status'], 'REJECTED')
        self.assertIn('P2_DEMO_STALE_QUOTE', result['blockers'])

    def test_delete_scrubs_derived_requests_and_same_batch_delete_wins(self):
        self.recorder.persist([message()])
        self.recorder.persist([message(kind=MessageEventKind.DELETE, text=None)])
        self.assertFalse(self.journal.rows)
        self.assertNotIn('demo_shadow', self.journal.path.read_text())
        self.recorder.status('STOPPED')
        self.assertFalse(json.loads((self.root/'report.json').read_text())['fresh_signal_shadow_verified'])
        self.recorder.persist([message(mid=2), message(mid=2, kind=MessageEventKind.DELETE, text=None)])
        self.assertEqual(len(self.calls), 1)

    def test_private_exception_is_sanitized_and_unknown_exposure_blocks(self):
        def broken(): raise RuntimeError('PRIVATE_SECRET_ACCOUNT')
        self.broker.snapshot = broken
        self.recorder.persist([message()])
        self.assertNotIn('PRIVATE_SECRET_ACCOUNT', self.journal.path.read_text())
        self.assertFalse(self.calls)

    def test_shadow_annotation_cannot_be_marked_executable(self):
        self.journal.commit([message()])
        rev = next(iter(self.journal.rows))
        with self.assertRaisesRegex(ValueError, 'SOURCE_MISMATCH'):
            self.journal.save_demo_check(rev, {'orders_sent': 0, 'execution_eligible': True})

    def test_cli_duration_validation_precedes_connections(self):
        (self.root/'pyproject.toml').touch()
        with self.assertRaisesRegex(ValueError, 'DURATION_INVALID'): run(self.root, 3601)

    def test_recorder_lifecycle_delivers_live_event_and_closes_source(self):
        self.recorder.source.batches = [(message(),)]
        with patch('trading_app.p2.storage.journal.utcnow', return_value=self.now):
            asyncio.run(self.recorder.run(history_pages=1, history_only=True))
        self.assertTrue(self.recorder.source.closed)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(json.loads((self.root/'report.json').read_text())['state'], 'STOPPED')

    def test_expiry_scrubs_shadow_annotation(self):
        self.recorder.persist([message()])
        self.journal.expire(1, now=NOW+timedelta(days=2))
        self.assertFalse(self.journal.rows)
        self.assertNotIn('demo_shadow', self.journal.path.read_text())

    def test_never_connected_is_failed_not_quiet_success(self):
        self.recorder.last_roundtrip = None
        self.recorder.last_error = 'DISCONNECTED'
        self.recorder.status('STOPPED')
        report = json.loads((self.root/'report.json').read_text())
        self.assertEqual(report['state'], 'FAILED')
        self.assertFalse(report['telegram_connected_once'])
        self.assertEqual(report['last_error'], 'DISCONNECTED')
