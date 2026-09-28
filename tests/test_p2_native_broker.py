"""Fault-injected native API shapes; no installed MT5 or real order calls."""
from dataclasses import replace
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace as Bag
from unittest import TestCase

import test_p2_demo_shadow as fixtures
from trading_app.p2.demo.engine import Engine
from trading_app.p2.demo.native_broker import DemoPermit, NativeBroker
from trading_app.services.p2_demo_account import inspect


class NativeBrokerTests(TestCase):
    def setUp(self):
        f = fixtures.NativeTests(); f.setUp(); self.addCleanup(f.doCleanups)
        self.f = f; self.m = f.module; self.root = f.fixture.root
        self.settings = f.settings; self.source = f.source; self.clock = f.clock
        self.m.account.balance = self.m.account.equity = self.m.account.margin_free = 100
        self.m.raw.bid = 3000.8; self.m.raw.ask = 3001
        self.positions = []; self.deals = []; self.sends = []; self.behaviors = []
        self.m.positions_get = lambda: tuple(self.positions)
        self.m.history_deals_get = lambda *args, **kw: tuple(d for d in self.deals if
            ('ticket' not in kw or d.order == kw['ticket']) and
            ('position' not in kw or d.position_id == kw['position']))
        self.m.order_send = self.send
        self.broker = self.make_broker()
        self.engine = Engine(self.root/'engine.json', self.settings, self.clock.now)
        self.row = f.fixture.row
        self.arm()

    def make_broker(self):
        return NativeBroker(self.source, self.settings, self.root/'native.json', self.root/'engine.json',
                            b'invented-private-key-for-tests-only', clock=self.clock.now)

    def arm(self):
        self.broker.permit = DemoPermit(self.broker.account_key(), self.settings.digest,
                                        (self.clock.now()+timedelta(hours=1)).isoformat(), True, True)

    def send(self, request):
        self.sends.append(request)
        behavior = self.behaviors.pop(0) if self.behaviors else 'filled'
        if behavior == 'reject':
            return Bag(retcode=10006, order=0)
        ticket = 100+len(self.sends)
        volume = request['volume']/2 if behavior == 'partial' else request['volume']
        self.positions.append(Bag(identifier=ticket, ticket=ticket+1000, type=request['type'],
            symbol=request['symbol'], volume=volume, price_open=request['price'],
            sl=0 if behavior == 'unprotected' else request['sl'], tp=request['tp'], profit=0, swap=0))
        self.deals.append(Bag(ticket=ticket+2000, order=ticket, position_id=ticket, entry=0,
            type=request['type'], symbol=request['symbol'], magic=request['magic'], volume=volume,
            price=request['price'], profit=0, commission=-0.05, swap=0, fee=0))
        self.m.account.balance -= .05; self.m.account.equity = self.m.account.balance
        if behavior == 'lost_ack':
            raise TimeoutError('invented lost reply')
        return Bag(retcode=10009, order=ticket)

    def execute(self):
        return self.engine.execute(self.row, self.broker, self.settings.digest)

    def close(self, index, profit):
        p = self.positions.pop(index)
        self.deals.append(Bag(ticket=9000+len(self.deals), order=8000+len(self.deals), position_id=p.identifier,
            entry=1, type=1-p.type, symbol=p.symbol, magic=26091801, volume=p.volume,
            price=3010, profit=profit, commission=-.05, swap=-.02, fee=-.01))
        self.m.account.balance += profit-.08; self.m.account.equity = self.m.account.balance

    def test_two_native_requests_protection_and_durable_mapping(self):
        self.assertEqual(self.execute()['state'], 'OPEN_PAIR')
        self.assertEqual(len(self.sends), 2)
        self.assertEqual([r['volume'] for r in self.sends], [.01,.01])
        self.assertEqual([r['tp'] for r in self.sends], [3010,3020])
        self.assertTrue(all(r['sl'] == 2990 for r in self.sends))
        self.assertTrue(all(a['position_id'] for a in self.broker.read()['attempts'].values()))
        self.assertNotIn('SECRET', self.broker.path.read_text())

    def test_disarmed_expired_wrong_account_or_missing_shadow_never_sends(self):
        good = self.broker.permit
        for p in (None, replace(good, owner_approved=False), replace(good, fresh_shadow_verified=False),
                  replace(good, account_key='different'), replace(good, expires_at=self.clock.now().isoformat())):
            self.broker.permit = p
            with self.assertRaisesRegex(ValueError, 'NOT_ARMED'): self.broker.authorized()
        self.assertFalse(self.sends)

    def test_disarmed_engine_submission_halts_without_native_call(self):
        self.broker.permit = None
        with self.assertRaisesRegex(ValueError, 'NOT_ARMED'): self.execute()
        self.assertFalse(self.sends)
        self.assertTrue(self.engine.read()['halted'])

    def test_one_close_preserves_other_sl_and_both_closed_need_deals(self):
        self.execute(); self.close(0, 9)
        state = self.engine.reconcile(self.broker)
        self.assertEqual(next(iter(state['signals'].values()))['state'], 'OPEN_PAIR')
        self.assertEqual(self.positions[0].sl, 2990)
        self.close(0, 19)
        state = self.engine.reconcile(self.broker)
        self.assertEqual(next(iter(state['signals'].values()))['state'], 'SETTLED')
        snapshot = self.broker.snapshot()
        self.assertEqual(Decimal(snapshot['realized_net_usd']), Decimal('27.74'))
        self.assertEqual(len(self.sends), 2)

    def test_persistent_loss_budget_survives_restart_and_repeat_reads(self):
        self.execute(); self.close(0, -11); self.close(0, -11)
        first = self.broker.snapshot()['loss_used_usd']
        restart = self.make_broker()
        self.assertEqual(restart.snapshot()['loss_used_usd'], first)
        self.assertEqual(restart.snapshot()['loss_used_usd'], first)
        self.assertGreater(Decimal(first), Decimal(22))
        self.assertEqual(len(self.sends), 2)

    def test_lost_ack_never_resent_even_if_position_exists(self):
        self.behaviors = ['lost_ack']
        with self.assertRaises(TimeoutError): self.execute()
        with self.assertRaisesRegex(ValueError, 'RECONCILIATION_REQUIRED'): self.make_broker().snapshot()
        self.assertEqual(len(self.sends), 1)
        with self.assertRaisesRegex(ValueError, 'HALTED'): self.execute()

    def test_partial_or_unprotected_fill_blocks_second_leg(self):
        self.behaviors = ['unprotected']
        with self.assertRaisesRegex(ValueError, 'UNCONFIRMED'): self.execute()
        self.assertEqual(len(self.sends), 1)
        self.assertTrue(self.engine.read()['halted'])

    def test_partial_fill_unknown_and_not_resent(self):
        self.behaviors = ['partial']
        with self.assertRaisesRegex(ValueError, 'UNCONFIRMED'): self.execute()
        self.assertEqual(len(self.sends), 1)

    def test_second_reject_halts_with_first_still_protected(self):
        self.behaviors = ['filled','reject']
        with self.assertRaisesRegex(ValueError, 'UNCONFIRMED'): self.execute()
        self.assertEqual(len(self.positions), 1)
        self.assertEqual(self.positions[0].sl, 2990)

    def test_missing_history_or_duplicate_deal_is_not_closed(self):
        self.execute(); request = next(iter(self.broker.read()['attempts'].values()))['request']
        self.m.history_deals_get = lambda *args, **kw: None
        self.assertEqual(self.broker.evidence(request)['status'], 'UNKNOWN')
        self.assertEqual(len(self.sends), 2)

    def test_deposit_or_external_balance_change_cannot_reset_budget(self):
        self.m.account.balance = 200
        with self.assertRaisesRegex(ValueError, 'UNRECONCILED_BALANCE'): self.execute()
        self.assertFalse(self.sends)

    def test_evidenced_deposit_and_external_loss_preserve_budget_after_restart(self):
        self.m.account.balance = self.m.account.equity = 390.46
        at = int(self.clock.now().timestamp()*1000)
        self.deals = [Bag(ticket=81, type=2, profit=300, commission=0, swap=0, fee=0,
                          time_msc=at, order=0, position_id=0, magic=0),
                      Bag(ticket=82, type=1, profit=-9.54, commission=0, swap=0, fee=0,
                          time_msc=at, order=12, position_id=12, magic=0)]
        self.broker.permit = None; self.broker.review_account_movements = True
        facts = self.broker.snapshot()
        self.assertEqual(Decimal(facts['loss_used_usd']), Decimal('9.54'))
        self.assertEqual(facts['realized_net_usd'], '0')
        self.assertEqual(facts['external_realized_net_usd'], '-9.54')
        self.assertEqual(self.broker.read()['starting_balance'], '100')
        restarted = self.make_broker()
        self.assertEqual(restarted.snapshot()['loss_used_usd'], facts['loss_used_usd'])
        self.assertFalse(self.sends)

    def test_wrong_account_or_netting_fails_before_send(self):
        self.m.account.margin_mode = 0
        with self.assertRaisesRegex(ValueError, 'ACCOUNT_OR_TERMINAL'): self.execute()
        self.assertFalse(self.sends)

    def test_direct_send_without_engine_intent_fails(self):
        self.execute()
        request = dict(next(iter(self.broker.read()['attempts'].values()))['request'], client_key='new')
        with self.assertRaisesRegex(ValueError, 'DURABLE_INTENT'): self.broker.submit(request)
        self.assertEqual(len(self.sends), 2)

    def test_ledger_replacement_changes_binding(self):
        before = self.broker.account_key()
        self.broker.path.unlink()
        after = self.make_broker().account_key()
        self.assertNotEqual(before, after)

    def test_duplicate_native_attempt_and_stop_marker_never_resend(self):
        self.execute()
        request = next(iter(self.broker.read()['attempts'].values()))['request']
        with self.assertRaisesRegex(ValueError, 'ALREADY_ATTEMPTED'): self.broker.submit(request)
        self.engine.stop()
        with self.assertRaisesRegex(ValueError, 'HALTED'): self.broker.submit(request)
        self.assertEqual(len(self.sends), 2)

    def test_account_change_after_first_fill_blocks_second(self):
        send = self.m.order_send
        def changed(request):
            result = send(request)
            self.m.account.login = 'OTHER_ACCOUNT'
            return result
        self.m.order_send = changed
        with self.assertRaisesRegex(RuntimeError, 'IDENTITY_CHANGED'): self.execute()
        self.assertEqual(len(self.sends), 1)

    def test_live_account_and_wrong_starting_balance_cannot_arm(self):
        self.m.account.trade_mode = 2
        with self.assertRaisesRegex(RuntimeError, 'IDENTITY_MISMATCH'): self.execute()
        self.m.account.trade_mode = 0
        state = self.broker.read(); state['starting_balance'] = '5000'
        from trading_app.p2.storage.journal import atomic_json
        atomic_json(self.broker.path, state)
        with self.assertRaisesRegex(ValueError, '100_START_BALANCE'): self.broker.authorized()
        self.assertFalse(self.sends)

    def test_missing_close_deal_and_duplicate_history_do_not_prove_closed(self):
        self.execute()
        request = next(iter(self.broker.read()['attempts'].values()))['request']
        self.positions.clear()
        self.assertEqual(self.broker.evidence(request)['status'], 'UNKNOWN')
        self.deals.append(deepcopy(self.deals[0]))
        self.assertEqual(self.broker.evidence(request)['status'], 'UNKNOWN')

    def test_native_sell_requests_keep_original_stop(self):
        self.row = deepcopy(self.row)
        self.row['signal_parse'].update(side='SELL', stop_loss='3020', targets=[[1,'2990'],[2,'2980']])
        self.assertEqual(self.execute()['state'], 'OPEN_PAIR')
        self.assertTrue(all(r['type'] == 1 and r['sl'] == 3020 for r in self.sends))

    def test_inspection_creates_no_execution_ledger_and_sends_nothing(self):
        report = inspect(self.source, self.settings, self.root)
        self.assertEqual(report['status'], 'P2_DEMO_ACCOUNT_INSPECTED')
        self.assertTrue(report['balance_matches_requested_start'])
        self.assertFalse(report['ledger_exists'])
        self.assertIsNone(report['tracked_commission_usd'])
        self.assertFalse((self.root/'data/p2/demo/owner_demo/native.json').exists())
        self.assertFalse(self.sends)

    def test_inspection_reconciles_scoped_engine_and_reports_signed_costs(self):
        self.execute(); self.close(0, 9); self.close(0, 19)
        folder = self.root/'data/p2/demo/owner_demo'; folder.mkdir(parents=True)
        (folder/'native.json').write_text(self.broker.path.read_text())
        (folder/'engine.json').write_text(self.engine.path.read_text())
        key = self.root/'.secrets/p2/owner_demo.key'; key.parent.mkdir(parents=True)
        key.write_bytes(self.broker.secret)
        report = inspect(self.source, self.settings, self.root)
        self.assertEqual(Decimal(report['tracked_commission_usd']), Decimal('-0.20'))
        self.assertEqual(Decimal(report['realized_net_usd']), Decimal('27.74'))
        import json
        state = json.loads((folder/'engine.json').read_text())
        self.assertEqual(next(iter(state['signals'].values()))['state'], 'SETTLED')
        self.assertEqual(len(self.sends), 2)
