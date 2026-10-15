"""Demo reversal fault tests against fake native MT5 shapes; never real orders."""
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal
import json
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch
import test_p2_native_broker as fixtures
from trading_app.p2.demo.engine import Engine
from trading_app.p2.demo.replacement import preview
from trading_app.p2.demo.controller import seal
from trading_app.p2.storage.journal import atomic_json
from trading_app.services.p2_demo_run import paths, adopt_replacement, replacement_mode


class ReplacementTests(TestCase):
    def setUp(self):
        self.f=fixtures.NativeBrokerTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        f=self.f;f.execute()
        for p in f.positions:p.profit=-2
        self.closes=[];self.close_behaviors=[]
        f.broker.replacement_enabled=True;f.engine.replacement_enabled=True
        f.m.order_send=self.send
        self.row=deepcopy(f.row);self.row['key']+=':opposite';self.row['revision']='f'*64
        self.row['signal_parse'].update(source_key=self.row['key'],source_revision=self.row['revision'],
            side='SELL',stop_loss='3020',targets=[[1,'2990'],[2,'2980']])
    def send(self,request):
        f=self.f
        if 'position' not in request:
            # New SELL exposure must never coexist with the old BUY pair.
            if request['type']==f.m.ORDER_TYPE_SELL:self.assertFalse(any(p.type==f.m.ORDER_TYPE_BUY for p in f.positions))
            return f.send(request)
        self.closes.append(deepcopy(request));behavior=self.close_behaviors.pop(0) if self.close_behaviors else 'closed'
        if behavior=='reject':return Bag(retcode=10006,order=0)
        index=next(i for i,p in enumerate(f.positions) if p.ticket==request['position']);p=f.positions[index]
        if behavior=='partial':
            f.deals.append(Bag(ticket=9000+len(f.deals),order=8000,position_id=p.identifier,entry=1,
                type=1-p.type,symbol=p.symbol,magic=26091801,volume=p.volume/2,price=request['price'],
                profit=0,commission=0,swap=0,fee=0));p.volume/=2
            return Bag(retcode=10010,order=8000)
        f.close(index,(request['price']-p.price_open)*(1 if p.type==0 else -1)*100*p.volume)
        if behavior=='lost_ack':raise TimeoutError('SYNTHETIC_CLOSE_ACK_LOST')
        if behavior=='stop':f.engine.stop()
        if behavior=='switch_account':f.m.account.login='OTHER_ACCOUNT'
        return Bag(retcode=10009,order=8000)
    def execute(self):return self.f.engine.execute(self.row,self.f.broker,self.f.settings.digest)
    def test_close_both_before_opening_new_pair_and_no_duplicate(self):
        result=self.execute();self.assertEqual(result['state'],'OPEN_PAIR')
        self.assertEqual(len(self.closes),2);self.assertEqual(len(self.f.sends),4)
        tx=next(iter(self.f.engine.read()['replacements'].values()))
        self.assertEqual(tx['state'],'REPLACEMENT_OPENED');self.assertIn('loss_used_after_close_usd',tx)
        self.execute();self.assertEqual(len(self.closes),2);self.assertEqual(len(self.f.sends),4)
        self.assertEqual([p.type for p in self.f.positions],[1,1])
        self.assertGreater(Decimal(self.f.broker.snapshot()['loss_used_usd']),0)
    def test_shadow_qualifies_without_closing_or_opening(self):
        self.f.engine.replacement_enabled=False;self.f.engine.replacement_shadow=True
        with self.assertRaisesRegex(ValueError,'SHADOW_QUALIFIED'):self.execute()
        self.assertFalse(self.closes);self.assertEqual(len(self.f.sends),2)
        self.assertFalse(self.f.engine.read()['halted'])
    def test_disabled_policy_keeps_old_pair(self):
        self.f.engine.replacement_enabled=False
        with self.assertRaisesRegex(ValueError,'RECONCILIATION_REQUIRED'):self.execute()
        self.assertFalse(self.closes)
    def test_positive_and_flat_floating_do_not_replace(self):
        for value in (0,2):
            for p in self.f.positions:p.profit=value
            with self.assertRaisesRegex(ValueError,'NOT_LOSING'):self.execute()
        self.assertFalse(self.closes)
    def test_same_direction_does_not_replace(self):
        self.row['signal_parse']['side']='BUY'
        with self.assertRaisesRegex(ValueError,'SAME_DIRECTION'):self.execute()
        self.assertFalse(self.closes)
    def test_limit_cannot_reverse_an_active_pair(self):
        self.f.engine.pending_enabled=True;self.row['signal_parse']['entry_kind']='LIMIT'
        with self.assertRaisesRegex(ValueError,'MARKET_ONLY'):self.execute()
        self.assertFalse(self.closes)
    def test_unchanged_risk_limit_blocks_before_close(self):
        self.row['signal_parse']['stop_loss']='3100'
        with self.assertRaisesRegex(ValueError,'RISK_LIMIT'):self.execute()
        self.assertFalse(self.closes);self.assertFalse(self.f.engine.read()['halted'])
    def test_historical_loss_does_not_block_qualified_replacement(self):
        original=self.f.broker.snapshot
        self.f.broker.snapshot=lambda **kw:dict(original(**kw),loss_used_usd='1000')
        self.assertEqual(self.execute()['state'],'OPEN_PAIR')
        self.assertEqual(len(self.closes),2)
    def test_margin_and_new_order_check_fail_without_closing(self):
        self.f.m.account.margin_free=1
        with self.assertRaisesRegex(ValueError,'CHECK_REJECTED'):self.execute()
        self.f.m.account.margin_free=100;self.f.m.order_check=lambda r:Bag(retcode=10016)
        with self.assertRaisesRegex(ValueError,'CHECK_REJECTED'):self.execute()
        self.assertFalse(self.closes)
    def test_unknown_external_position_blocks(self):
        extra=deepcopy(self.f.positions[0]);extra.identifier=999;extra.ticket=999;self.f.positions.append(extra)
        with self.assertRaisesRegex(ValueError,'EXPOSURE_UNKNOWN'):self.execute()
        self.assertFalse(self.closes)
    def test_closed_tp1_only_remaining_allocation_is_closed(self):
        self.f.close(0,9)
        self.execute();self.assertEqual(len(self.closes),1);self.assertEqual(len(self.f.sends),4)
    def test_lost_close_reply_halts_and_never_resends(self):
        self.close_behaviors=['lost_ack']
        with self.assertRaises(TimeoutError):self.execute()
        self.assertEqual(len(self.f.positions),1);self.assertEqual(len(self.f.sends),2)
        with self.assertRaisesRegex(ValueError,'HALTED'):self.execute()
        self.assertEqual(len(self.closes),1)
        attempt=next(a for a in self.f.broker.read()['attempts'].values() if a.get('replacement_close'))
        self.assertEqual(attempt['replacement_close']['status'],'UNCERTAIN')
    def test_partial_close_is_unknown_and_blocks_new_pair(self):
        self.close_behaviors=['partial']
        with patch('trading_app.p2.demo.native_broker.time.sleep'):
            with self.assertRaisesRegex(ValueError,'CLOSE_UNCONFIRMED'):self.execute()
        self.assertEqual(len(self.f.sends),2);self.assertTrue(self.f.engine.read()['halted'])
    def test_second_close_rejected_keeps_one_protected_and_no_new_entry(self):
        self.close_behaviors=['closed','reject']
        with patch('trading_app.p2.demo.native_broker.time.sleep'):
            with self.assertRaisesRegex(ValueError,'CLOSE_UNCONFIRMED'):self.execute()
        self.assertEqual(len(self.f.positions),1);self.assertEqual(self.f.positions[0].sl,2990)
        self.assertEqual(len(self.f.sends),2)
    def test_stop_between_closes_blocks_rest(self):
        self.close_behaviors=['stop']
        with self.assertRaisesRegex(ValueError,'HALTED'):self.execute()
        self.assertEqual(len(self.closes),1);self.assertEqual(len(self.f.sends),2)
    def test_account_switch_after_close_blocks_rest(self):
        self.close_behaviors=['switch_account']
        with self.assertRaisesRegex(RuntimeError,'IDENTITY_CHANGED'):self.execute()
        self.assertEqual(len(self.closes),1);self.assertEqual(len(self.f.sends),2)
    def test_close_api_requires_own_durable_transaction_and_permission(self):
        request=next(iter(self.f.broker.read()['attempts'].values()))['request']
        with self.assertRaisesRegex(ValueError,'DURABLE_INTENT'):self.f.broker.close_for_replacement(request,'forged')
        self.f.broker.replacement_enabled=False
        with self.assertRaisesRegex(ValueError,'NOT_APPROVED'):self.f.broker.close_for_replacement(request,'forged')
        self.assertFalse(self.closes)
    def test_late_close_check_rejection_is_skip_before_any_send(self):
        self.f.m.order_check=lambda r:Bag(retcode=10016 if 'position' in r else 0)
        with self.assertRaisesRegex(ValueError,'CLOSE_REJECTED'):self.execute()
        self.assertFalse(self.closes);self.assertFalse(self.f.engine.read()['halted'])
        self.assertEqual(next(iter(self.f.engine.read()['replacements'].values()))['state'],'SKIPPED_BEFORE_CLOSE')
    def test_stale_signal_never_closes(self):
        self.row['observation']['observed_at']=(self.f.clock.now()-timedelta(seconds=20)).isoformat()
        with self.assertRaisesRegex(ValueError,'STALE_SIGNAL'):self.execute()
        self.assertFalse(self.closes)
    def test_close_freeze_blocks_before_native_send(self):
        self.f.m.spec.trade_freeze_level=100000
        with self.assertRaisesRegex(ValueError,'POSITION_FROZEN'):self.execute()
        self.assertFalse(self.closes);self.assertFalse(self.f.engine.read()['halted'])
    def test_first_new_entry_rejection_does_not_restore_old_trade(self):
        self.f.behaviors=['reject']
        with patch('trading_app.p2.demo.native_broker.time.sleep'):
            with self.assertRaisesRegex(ValueError,'FILL_UNCONFIRMED'):self.execute()
        self.assertEqual(len(self.closes),2);self.assertFalse(self.f.positions)
        self.assertTrue(self.f.engine.read()['halted'])
    def test_recovery_after_lost_close_never_enters_old_incoming_signal(self):
        from trading_app.p2.demo.run_control import recover_halt
        from trading_app.p2.demo.controller import consent,bind_consent
        f=self.f;secret=b'invented-private-key-for-tests-only';approval=f.root/'approved.json'
        # Existing signed account consent is constructed without rebinding/resetting it.
        from dataclasses import asdict
        atomic_json(approval,seal(dict(version=1,scope='owner_demo',settings_digest=f.settings.digest,
                                     settings=asdict(f.settings),account_key=f.broker.account_key()),secret))
        self.close_behaviors=['lost_ack']
        with self.assertRaises(TimeoutError):self.execute()
        f.close(0,-1)
        recover_halt(f.broker,f.settings,approval,secret,f.root/'recovery.json',f.clock.now)
        self.assertFalse(f.engine.read()['halted'])
        self.assertEqual(next(iter(f.engine.read()['replacements'].values()))['state'],'RECOVERED_NO_REENTRY')
        with self.assertRaisesRegex(ValueError,'ALREADY_ATTEMPTED'):self.execute()
        self.assertEqual(len(f.sends),2)
    def test_server_exit_before_close_is_not_sent_again(self):
        original=self.f.broker.close_for_replacement;first=True
        def wrapped(request,key):
            nonlocal first
            if first:self.f.close(0,-.2);first=False
            return original(request,key)
        self.f.broker.close_for_replacement=wrapped
        self.execute();self.assertEqual(len(self.closes),1);self.assertEqual(len(self.f.sends),4)
    def test_post_close_entry_recheck_can_leave_flat(self):
        original=self.f.broker.reconcile
        def changed():
            result=original();self.f.m.raw.bid=2900;self.f.m.raw.ask=2900.2;return result
        self.f.broker.reconcile=changed
        with self.assertRaisesRegex(ValueError,'ENTRY_DISTANCE'):self.execute()
        self.assertFalse(self.f.positions);self.assertFalse(self.f.engine.read()['halted'])
        self.assertEqual(next(iter(self.f.engine.read()['replacements'].values()))['state'],'FLAT_CONFIRMED')
        with self.assertRaisesRegex(ValueError,'ALREADY_ATTEMPTED'):self.execute()
        self.assertEqual(len(self.f.sends),2)
    def test_restart_during_closing_never_automatically_resumes(self):
        state=self.f.engine.read();next(iter(state['signals'].values()))['state']='CLOSING_FOR_REPLACEMENT'
        atomic_json(self.f.engine.path,state)
        self.f.engine.reconcile(self.f.broker)
        self.assertTrue(self.f.engine.read()['halted']);self.assertFalse(self.closes)
    def test_sell_reversal_closes_with_buy_at_ask(self):
        self.execute()
        for p in self.f.positions:p.profit=-2
        row=deepcopy(self.f.row);row['key']+=':third';row['revision']='e'*64
        row['signal_parse'].update(source_key=row['key'],source_revision=row['revision'])
        self.f.engine.execute(row,self.f.broker,self.f.settings.digest)
        self.assertEqual([r['type'] for r in self.closes[-2:]],[0,0])
        self.assertEqual([r['price'] for r in self.closes[-2:]],[3001,3001])
    def test_signed_configuration_does_not_connect_or_reset_ledger(self):
        from dataclasses import asdict
        f=self.f;root=f.root;p=paths(root);secret=b'invented-private-key-for-tests-only'
        (root/'pyproject.toml').write_text('test')
        proposal=root/'data/p2/demo/settings.proposed.json';proposal.parent.mkdir(parents=True)
        atomic_json(proposal,dict(proposal=asdict(f.settings),settings_digest=f.settings.digest))
        p['key'].parent.mkdir(parents=True);p['key'].write_bytes(secret)
        atomic_json(p['approval'],seal(dict(settings_digest=f.settings.digest,account_key=f.broker.account_key()),secret))
        before=f.broker.path.read_bytes();out=adopt_replacement(root)
        self.assertFalse(out['orders_enabled']);self.assertEqual(replacement_mode(p,f.settings,secret),'EXECUTE')
        self.assertEqual(f.broker.path.read_bytes(),before);self.assertFalse(self.closes)
        adopt_replacement(root,'SHADOW');self.assertEqual(replacement_mode(p,f.settings,secret),'SHADOW')
        data=json.loads(p['replacement_approval'].read_text());data['value']['mode']='EXECUTE';atomic_json(p['replacement_approval'],data)
        with self.assertRaisesRegex(ValueError,'APPROVAL_INVALID'):replacement_mode(p,f.settings,secret)
