from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from trading_app.p2.demo.engine import Engine, candidate, plans
from trading_app.p2.demo.fake import FakeBroker
from trading_app.p2.shadow.synthetic import NOW, message, at
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_demo import proposed, inspect


class DemoTests(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        j=Journal(self.root/'journal.jsonl',{CHAT:PROVIDER}); j.commit([message()]); parse_journal(j,PROVIDER)
        self.row=next(iter(j.rows.values()))
        self.settings=replace(proposed('Exness-Test','XAUUSDm'),max_signal_age_seconds=getattr(self,'signal_age_seconds','10')); self.now=NOW+timedelta(seconds=1)
        self.engine=Engine(self.root/'state.json',self.settings,lambda:self.now)
        self.facts={'broker':'Exness','server':'Exness-Test','symbol':'XAUUSDm','currency':'USD',
            'demo':True,'hedging':True,'connected':True,'trade_allowed':True,'loss_used_usd':'0',
            'quote_at':at(1),'bid':'3000.8','ask':'3001','volume_min':'0.01','volume_max':'100',
            'volume_step':'0.01','stops_distance':'0.1','tick_size':'0.01','contract_size':'100',
            'positions':[],'pending_orders':[],'account_key':'invented-private-account-binding'}
        self.broker=FakeBroker(self.facts)

    def execute(self):
        return self.engine.execute(self.row,self.broker,self.settings.digest)

    def test_pending_stop_has_distinct_rejection_and_no_order(self):
        from trading_app.p2.demo.engine import candidate
        self.row['signal_parse']['entry_kind'] = 'STOP'
        for enabled in (True, False):
            with self.assertRaisesRegex(ValueError, 'P2_PENDING_STOP_UNSUPPORTED'):
                candidate(self.row, self.now, self.settings, pending_enabled=enabled)
        self.assertFalse(self.broker.requests)

    def test_two_equal_allocations_original_stop_and_idempotence(self):
        with patch.object(self.broker, 'evidence', wraps=self.broker.evidence) as evidence:
            result = self.execute()
        self.assertEqual(result['state'], 'OPEN_PAIR')
        evidence.assert_called_once_with(self.broker.requests[0])
        self.assertEqual(len(self.broker.requests),2)
        self.assertEqual([r['volume'] for r in self.broker.requests],['0.01','0.01'])
        self.assertEqual([r['tp'] for r in self.broker.requests],['3010','3020'])
        self.assertEqual(self.broker.requests[0]['sl'],self.broker.requests[1]['sl'])
        restarted=Engine(self.engine.path,self.settings,lambda:self.now)
        restarted.execute(self.row,self.broker,self.settings.digest)
        self.assertEqual(len(self.broker.requests),2)

    def test_approval_and_settings_change_block(self):
        with self.assertRaisesRegex(ValueError,'NOT_APPROVED'):
            self.engine.execute(self.row,self.broker,'not-approved')
        self.execute()
        other=Engine(self.engine.path,replace(self.settings,max_combined_risk_usd='51'),lambda:self.now)
        with self.assertRaisesRegex(ValueError,'SETTINGS_CHANGED'): other.read()

    def test_three_target_pair_keeps_chosen_prices_on_redelivery(self):
        from trading_app.p2.signals.synthetic import envelope
        journal = Journal(self.root/'three-target.jsonl', {CHAT: PROVIDER})
        body = 'XAUUSD BUY 3001\nTP 1 3005\nTP 2 3006\nTP 3 3025\nSL @ 2991'
        journal.commit([message(body=envelope(body))])
        parse_journal(journal, PROVIDER)
        row = next(iter(journal.rows.values()))
        self.engine.execute(row, self.broker, self.settings.digest)
        restarted = Engine(self.engine.path, self.settings, lambda: self.now)
        restarted.execute(row, self.broker, self.settings.digest)
        self.assertEqual([(r['allocation'], r['tp']) for r in self.broker.requests], [(1, '3005'), (2, '3025')])

    def test_target_gap_only_selects_between_three_provider_targets(self):
        from trading_app.p2.signals.synthetic import envelope
        from trading_app.p2.signals.parser import parse_observation
        cases = product(('BUY', 'SELL'), (2, 3, 4), map(Decimal, ('4.99', '5.00', '5.01')), ('MARKET', 'LIMIT'))
        for side, count, gap, kind in cases:
            with self.subTest(side=side, count=count, gap=gap, kind=kind):
                entry, sign = (3000, 1) if side == 'BUY' else (3002, -1)
                first = Decimal(entry + sign * 10)
                levels = [first, first + sign * gap, first + sign * 20, first + sign * 30][:count]
                header = side + (' LIMIT' if kind == 'LIMIT' else '') + f' GOLD {entry}'
                lines = [header, f'SL: {entry - sign * 10}']
                lines += [f'TP{i}: {value}' for i, value in enumerate(levels, 1)]
                event = message(body=envelope('\n'.join(lines)))
                parsed = parse_observation(event, PROVIDER, self.row['revision']).to_dict()
                signal = candidate(dict(self.row, signal_parse=parsed), self.now, self.settings, pending_enabled=True)
                requests = plans(signal, self.facts, self.settings, self.now)
                self.assertEqual([r['allocation'] for r in requests], [1, 2])
                expected = levels[2] if count == 3 and gap < 5 else levels[1]
                self.assertEqual([Decimal(r['tp']) for r in requests], [first, expected])
                self.assertEqual(len(parsed['targets']), count)

    def test_delivery_delay_is_distinct_from_processing_backlog(self):
        settings=replace(self.settings,max_signal_age_seconds='300')
        row=deepcopy(self.row)
        row['observation']['published_at']=(self.now-timedelta(seconds=60)).isoformat()
        row['observation']['observed_at']=self.now.isoformat()
        result=candidate(row,self.now,settings)
        self.assertEqual(result['valid_until'],(self.now+timedelta(seconds=10)).isoformat())
        row['observation']['observed_at']=(self.now-timedelta(seconds=11)).isoformat()
        with self.assertRaisesRegex(ValueError,'STALE_SIGNAL'): candidate(row,self.now,settings)
        row['observation']['observed_at']=self.now.isoformat()
        row['observation']['published_at']=(self.now-timedelta(seconds=301)).isoformat()
        with self.assertRaisesRegex(ValueError,'STALE_SIGNAL'): candidate(row,self.now,settings)

    def test_backfill_invalid_edit_stale_and_expired_are_not_orders(self):
        for change in ({'capture_mode':'HISTORICAL_BACKFILL'},{'kind':'EDIT'},{'edited_at':at(-1)}, {'published_at':at(-60)}, {'observed_at':at(2)}):
            row=deepcopy(self.row); row['observation'].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError): self.engine.execute(row,self.broker,self.settings.digest)
        row=deepcopy(self.row); row['signal_parse']['expires_at']=at(0)
        with self.assertRaisesRegex(ValueError,'EXPIRED'): self.engine.execute(row,self.broker,self.settings.digest)
        self.assertFalse(self.broker.requests)

    def test_first_fresh_edit_snapshot_preserves_original_age(self):
        # Fresh edits are already supported by delivery.py. Transport EDIT alone
        # is invalid, but a chronological first snapshot is not a blanket veto.
        row=deepcopy(self.row);row['observation'].update(kind='EDIT',edited_at=at(0))
        self.assertEqual(candidate(row,self.now,self.settings)['valid_until'],at(10))
        row['observation']['published_at']=at(-60)
        with self.assertRaisesRegex(ValueError,'STALE_SIGNAL'):candidate(row,self.now,self.settings)

    def test_account_quote_geometry_lot_and_exposure_reject(self):
        signal=candidate(self.row,self.now,self.settings)
        for changes in ({'demo':False},{'hedging':False},{'connected':False},{'server':'Different'},
                {'quote_at':at(-10)},{'ask':'3002'},{'volume_step':'0.02'}, {'stops_distance':'100'},
                {'pending_orders':[1]}, {'positions':[{'signal_key':'foreign'}]}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                plans(signal,self.facts|changes,self.settings,self.now)

    def test_pair_risk_stays_enforced_and_historical_losses_do_not_block(self):
        signal=candidate(self.row,self.now,self.settings)
        with self.assertRaisesRegex(ValueError,'RISK_LIMIT'):
            plans(signal,self.facts,replace(self.settings,max_combined_risk_usd='10'),self.now)
        for loss in ('88.94','100','1000'):
            self.assertEqual(len(plans(signal,self.facts|{'loss_used_usd':loss},self.settings,self.now)),2)

    def test_second_leg_reject_keeps_first_and_halts(self):
        self.broker.behaviors=['filled','reject']
        with self.assertRaisesRegex(ValueError,'UNCONFIRMED'): self.execute()
        self.assertEqual(len(self.broker.facts['positions']),1)
        self.assertTrue(self.engine.read()['halted'])
        with self.assertRaisesRegex(ValueError,'HALTED'): self.execute()
        self.assertEqual(len(self.broker.requests),2)

    def test_lost_ack_is_not_resent_after_restart(self):
        self.broker.behaviors=['lost_ack']
        with self.assertRaises(TimeoutError): self.execute()
        self.engine.reconcile(self.broker)
        with self.assertRaisesRegex(ValueError,'HALTED'): self.execute()
        self.assertEqual(len(self.broker.requests),1)

    def test_partial_or_missing_protection_still_halts(self):
        for behavior in ('partial','unprotected'):
            self.engine=Engine(self.root/(behavior+'.json'),self.settings,lambda:self.now)
            self.broker=FakeBroker(self.facts,[behavior])
            with self.assertRaisesRegex(ValueError,'UNCONFIRMED'): self.execute()
            self.assertEqual(len(self.broker.requests),1)
            self.assertTrue(self.engine.read()['halted'])

    def test_second_fill_slippage_does_not_hide_two_protected_positions(self):
        self.broker.behaviors=['filled','slippage']
        record=self.execute()
        self.assertEqual(record['state'],'OPEN_PAIR')
        self.assertEqual(len(self.broker.requests),2)
        self.assertEqual(record['legs'][1]['fill_warning'],'P2_DEMO_SLIPPAGE_EXCEEDED')
        self.assertFalse(self.engine.reconcile(self.broker)['halted'])

    def test_first_fill_slippage_continues_pair_and_restart_never_resends(self):
        self.broker.behaviors=['slippage']
        record=self.execute()
        self.assertEqual(record['state'],'OPEN_PAIR')
        self.assertEqual(record['legs'][0]['fill_warning'],'P2_DEMO_SLIPPAGE_EXCEEDED')
        restarted=Engine(self.engine.path,self.settings,lambda:self.now)
        self.assertFalse(restarted.reconcile(self.broker)['halted'])
        self.assertEqual(restarted.execute(self.row,self.broker,self.settings.digest)['state'],'OPEN_PAIR')
        self.assertEqual(len(self.broker.requests),2)

    def test_tp1_close_does_not_move_survivor_stop(self):
        self.execute(); sl=self.broker.requests[1]['sl']
        self.broker.settle(1); state=self.engine.reconcile(self.broker)
        self.assertEqual(next(iter(state['signals'].values()))['state'],'OPEN_PAIR')
        self.assertEqual(self.broker.facts['positions'][0]['sl'],sl)
        self.broker.settle(2); state=self.engine.reconcile(self.broker)
        self.assertEqual(next(iter(state['signals'].values()))['state'],'SETTLED')

    def test_missing_history_and_stop_switch_remain_halted(self):
        self.execute(); self.broker.results.clear(); state=self.engine.reconcile(self.broker)
        self.assertTrue(state['halted']); self.assertEqual(len(self.broker.requests),2)
        other=Engine(self.root/'stopped.json',self.settings,lambda:self.now); other.stop()
        with self.assertRaisesRegex(ValueError,'HALTED'): other.execute(self.row,self.broker,self.settings.digest)

    def test_account_change_and_corrupt_state_fail_closed(self):
        self.execute(); self.broker.facts['account_key']='different-account'
        with self.assertRaisesRegex(ValueError,'ACCOUNT_CHANGED'): self.engine.reconcile(self.broker)
        self.engine.path.write_text('{broken')
        with self.assertRaises(ValueError): self.execute()
        self.assertEqual(len(self.broker.requests),2)

    def test_crash_after_fill_before_ack_commit_never_resends(self):
        submit=self.broker.submit
        def crash(request):
            submit(request)
            raise SystemExit('invented process crash')
        self.broker.submit=crash
        with self.assertRaises(SystemExit): self.execute()
        restarted=Engine(self.engine.path,self.settings,lambda:self.now)
        self.assertEqual(restarted.execute(self.row,self.broker,self.settings.digest)['state'],'SUBMITTING')
        restarted.reconcile(self.broker)
        self.assertTrue(restarted.read()['halted']); self.assertEqual(len(self.broker.requests),1)

    def test_stop_during_first_submission_blocks_second(self):
        submit=self.broker.submit
        def stopping(request):
            result=submit(request); self.engine.stop(); return result
        self.broker.submit=stopping
        with self.assertRaisesRegex(ValueError,'HALTED'): self.execute()
        self.assertEqual(len(self.broker.requests),1)

    def test_sell_direction_uses_bid_and_ask_protection(self):
        row=deepcopy(self.row)
        row['signal_parse'].update(side='SELL',stop_loss='3020',targets=[[1,'2990'],[2,'2980']])
        reqs=plans(candidate(row,self.now,self.settings),self.facts,self.settings,self.now)
        self.assertEqual(reqs[0]['price'],'3000.8'); self.assertEqual(reqs[1]['tp'],'2980')

    def test_preflight_uses_checks_not_submission(self):
        import test_p2_exness as fixtures
        from trading_app.p2.shadow.quote_capture import LocalMT5Source
        fixture=fixtures.ExnessTests(); fixture.setUp()
        module=fixture.module
        module.account.trade_allowed=module.account.trade_expert=True
        module.spec.filling_mode=1; module.spec.digits=2
        module.TRADE_ACTION_DEAL=1; module.ORDER_TYPE_BUY=0; module.ORDER_TYPE_SELL=1
        module.ORDER_FILLING_FOK=0; module.ORDER_TIME_GTC=0
        module.terminal_info=lambda:SimpleNamespace(connected=True,trade_allowed=True,tradeapi_disabled=False)
        checks=[]
        module.order_check=lambda req: checks.append(req) or SimpleNamespace(retcode=0)
        report=inspect(LocalMT5Source(fixture.settings,module=module,clock=fixture.clock.now))
        self.assertEqual(report['status'],'P2_DEMO_PREFLIGHT_READY'); self.assertEqual(len(checks),4)
        self.assertEqual(report['orders_sent'],0); self.assertFalse(report['proposal_approved'])
