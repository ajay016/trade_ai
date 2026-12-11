"""Real adapter path with injected MT5 module only; no terminal connections."""
from dataclasses import asdict,replace
from datetime import timedelta
import json
import uuid
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace as Bag
from concurrent.futures import ThreadPoolExecutor
from trading_app.p2.demo.account_adapter import AccountFeatures,AccountSettings,AccountBinding,AccountNativeBroker,SendGrant,identity_fingerprint
from trading_app.p2.demo.engine import Engine,Settings
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.storage.journal import atomic_json
import test_p2_native_broker as native_fixtures


class AccountAdapterTests(TestCase):
    def setUp(self):
        self.f=native_fixtures.NativeBrokerTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.root=self.f.root/'product';self.source=self.f.source;self.clock=self.f.clock
        self.source.module.account_info().login=123456
        self.source._account_token=None
        self.terminal=self.f.root/'terminal64.exe';self.terminal.touch()
        self.source.settings=replace(self.source.settings,mt5_terminal_path=self.terminal)
        terminal=self.source.module.terminal_info();terminal.path=str(self.terminal.parent)
        self.source.module.terminal_info=lambda:terminal
        self.settings=AccountSettings(**asdict(self.f.settings),features=AccountFeatures(management_enabled=True))
        self.secret=b'private-synthetic-product-key-32bytes'
        self.binding=AccountBinding(str(uuid.uuid4()),identity_fingerprint(self.settings,123456,self.secret),str(self.terminal))
        self.calls=[];self.deny_second=False
        self.broker=self.make()

    def test_moved_local_ledger_keeps_account_key_with_scoped_remote_identity(self):
        import hashlib
        import hmac
        scoped=b'new-host-scoped-identity-material'
        proof=identity_fingerprint(self.settings,123456,scoped)
        ledger=hmac.new(self.secret,self.binding.account_id.encode(),hashlib.sha256).digest()
        fresh=AccountNativeBroker(self.source,self.settings,self.binding,self.root,scoped,self.broker.authorize_product,
            clock=self.clock.now,identity_proof=proof,ledger_secret=ledger)
        self.assertEqual(fresh.account_key(),self.broker.account_key())
        with self.assertRaisesRegex(ValueError,'BINDING_CHANGED'):
            AccountNativeBroker(self.source,self.settings,self.binding,self.root,scoped,self.broker.authorize_product,
                clock=self.clock.now,identity_proof=proof,ledger_secret=b'x'*32)

    def test_discovered_gold_on_another_demo_broker_is_bound_to_the_verified_identity(self):
        from trading_app.p2.demo.product_source import ProductMT5Source
        from trading_app.p2.shadow.quote_capture import CaptureError
        from unittest.mock import Mock
        settings=replace(self.source.settings,broker_name='OtherBroker',broker_server='OtherBroker-Trial',
                         broker_symbol='GOLD.demo')
        module=Mock()
        info=Bag(login=123456,server=settings.broker_server,trade_mode=0,currency='USD',margin_mode=2)
        module.account_info.return_value=info
        source=ProductMT5Source(settings,module=module,clock=self.clock.now)
        self.assertIs(source.check_identity(),info)
        module.symbol_info.return_value=Bag(currency_base='XAU')
        with patch('trading_app.p2.shadow.quote_capture.LocalMT5Source.specification',return_value={'symbol':'GOLD.demo'}):
            self.assertEqual(source.specification()['symbol'],'GOLD.demo')
        module.symbol_info.return_value.currency_base='EUR'
        with self.assertRaises(CaptureError):source.specification()
        info.login+=1
        with self.assertRaises(CaptureError):source.check_identity()
        info.trade_mode=2
        with self.assertRaises(CaptureError):source.check_identity()

    def grant(self,binding,key,digest,operation,request):
        self.calls.append((operation,request))
        if self.deny_second and request.get('allocation')==2:raise ValueError('SUBSCRIPTION_EXPIRED')
        return SendGrant(binding.account_id,key,digest,operation,fingerprint(request),
                         (self.clock.now()+timedelta(seconds=3)).isoformat())

    def test_product_disconnected_terminal_rejects_cached_account_and_preserves_identity(self):
        from trading_app.p2.demo.product_source import ProductMT5Source
        from trading_app.p2.shadow.quote_capture import AccountInfoUnavailable,CaptureError
        source=ProductMT5Source(self.source.settings,module=self.source.module,clock=self.clock.now)
        source.check_identity()
        self.source.module.terminal_info().connected=False
        with self.assertRaises(AccountInfoUnavailable):source.check_identity()
        self.source.module.terminal_info().connected=True
        self.source.module.account_info().login+=1
        with self.assertRaisesRegex(CaptureError,'IDENTITY_CHANGED'):source.check_identity()

    def make(self,binding=None):
        return AccountNativeBroker(self.source,self.settings,binding or self.binding,self.root,self.secret,self.grant,clock=self.clock.now)

    def execute(self,broker=None):
        broker=broker or self.broker
        return Engine(broker.engine_path,self.settings,self.clock.now).execute(self.f.row,broker,self.settings.digest)

    def test_actual_native_entry_path_uses_private_ledger_and_fresh_each_allocation(self):
        self.assertEqual(self.execute()['state'],'OPEN_PAIR')
        self.assertEqual(len(self.f.sends),2)
        self.assertTrue({1,2}<={r['allocation'] for op,r in self.calls if op=='entry'})
        self.assertEqual(self.broker.read()['scope'],'product_demo:'+self.binding.account_id)
        self.assertIsNone(self.broker.permit)
        self.assertNotIn('123456',self.broker.path.read_text())
        self.assertEqual(self.make().account_key(),self.broker.account_key())

    def test_demo_pair_submits_tp2_before_tp1_returns(self):
        from threading import Event
        second = Event()
        send = self.f.m.order_send
        def delayed(request):
            if request['tp'] == 3010:
                self.assertTrue(second.wait(3), 'TP2 waited for the TP1 acknowledgement')
            else:
                second.set()
            return send(request)
        self.f.m.order_send = delayed
        self.assertEqual(self.execute()['state'], 'OPEN_PAIR')
        self.assertEqual(self.execute()['state'], 'OPEN_PAIR')
        self.assertEqual(sorted(r['tp'] for r in self.f.sends), [3010,3020])

    def test_pair_rechecks_transient_quote_before_either_send(self):
        original = self.broker.check
        checked = []
        def check(request, **kwargs):
            checked.append(request['allocation'])
            if checked == [1, 2]:
                self.assertFalse(self.f.sends)
                raise ValueError('P2_DEMO_STALE_QUOTE')
            return original(request, **kwargs)
        self.broker.check = check
        result = self.execute()
        self.assertEqual(result['state'], 'OPEN_PAIR')
        self.assertEqual(checked, [1, 2, 1, 2])
        self.assertEqual(len(self.f.sends), 2)
        self.assertEqual(len(result['quote_rejections']), 1)

    def test_pair_samples_one_executable_quote_after_slow_history_checks(self):
        collect = self.broker._entry_snapshot
        def slow_history(request):
            snapshot = collect(request)
            self.clock.sleep(2.1)
            self.f.m.raw.time_msc = int(self.clock.now().timestamp() * 1000)
            return snapshot
        with patch.object(self.broker, '_entry_snapshot', side_effect=slow_history) as snapshots:
            result = self.execute()
        self.assertEqual(result['state'], 'OPEN_PAIR')
        self.assertEqual(snapshots.call_count, 1)
        self.assertFalse(result.get('quote_rejections'))
        self.assertCountEqual([r['tp'] for r in self.f.sends], [3010,3020])

    def test_price_outside_entry_range_on_shared_quote_withholds_both_orders(self):
        collect = self.broker._entry_snapshot
        def moved_quote(request):
            snapshot = collect(request)
            self.f.m.raw.bid, self.f.m.raw.ask = 3005.0, 3005.2
            return snapshot
        with patch.object(self.broker, '_entry_snapshot', side_effect=moved_quote):
            result = self.execute()
        self.assertEqual(result['retry_rejection'], 'P2_DEMO_ENTRY_DISTANCE')
        self.assertEqual(result['unsent_allocations'], [1,2])
        self.assertFalse(self.broker.read()['attempts'])
        self.assertFalse(self.f.sends)

    def test_legacy_settings_and_ledger_scope_are_unchanged(self):
        self.assertTrue(self.broker.paired_entries)
        self.assertFalse(getattr(self.f.broker, 'paired_entries', False))
        legacy=self.f.settings
        self.assertEqual(legacy.digest,fingerprint(asdict(legacy)))
        self.assertNotIn('broker_name',asdict(legacy))
        self.assertEqual(self.f.broker.read()['scope'],'owner_demo')
        with self.assertRaisesRegex(ValueError,'CONFIG_INVALID'):
            replace(legacy,expected_server='ICMarkets-Demo')

    def test_pair_denied_second_grant_records_both_unsent(self):
        self.deny_second=True
        record=self.execute()
        self.assertEqual(record['unsent_allocations'],[1,2])
        self.assertEqual(record['retry_rejection'],'SUBSCRIPTION_EXPIRED')
        self.assertEqual(self.f.sends,[])
        self.assertFalse(self.broker.read()['attempts'])
        engine=Engine(self.broker.engine_path,self.settings,self.clock.now)
        self.assertFalse(engine.reconcile(self.broker)['halted'])

    def test_restart_after_rejected_pair_requires_both_unsent(self):
        from trading_app.p2.demo.run_control import recover_verified_broker
        self.deny_second = True
        self.assertEqual(self.execute()['completion'], 'PAIR_PREFLIGHT_REJECTED')
        audit = self.root / 'recovery.json'
        result = recover_verified_broker(self.broker, self.settings, audit, self.clock.now)
        self.assertEqual(result['status'], 'P2_DEMO_RESTART_CHECK_PASSED')
        engine = Engine(self.broker.engine_path, self.settings, self.clock.now)
        state = engine.read()
        record = next(iter(state['signals'].values()))
        record['unsent_allocations'] = [1]
        atomic_json(engine.path, state)
        with self.assertRaisesRegex(ValueError, 'RECONCILIATION_REQUIRED'):
            recover_verified_broker(self.broker, self.settings, audit, self.clock.now)
        self.assertFalse(self.f.sends)

    def test_grant_expiry_after_journaling_withholds_the_whole_pair(self):
        def slow_journal(path, state):
            atomic_json(path, state)
            if path == self.broker.path and len(state.get('attempts', {})) == 2:
                self.clock.sleep(4)
        with patch('trading_app.p2.demo.native_broker.atomic_json', side_effect=slow_journal):
            record = self.execute()
        self.assertEqual(record['unsent_allocations'], [1, 2])
        self.assertEqual(record['retry_rejection'], 'PAIR_AUTHORIZATION_OR_ENTRY_WINDOW_EXPIRED')
        self.assertFalse(self.broker.read()['attempts'])
        self.assertFalse(self.f.sends)

    def test_owner_stop_records_both_unsent_without_a_retry(self):
        from trading_app.p2.demo.quote_guard import OwnerEntriesStopped
        from unittest.mock import Mock
        denied=Mock(side_effect=OwnerEntriesStopped())
        self.broker.authorize_product=denied
        record=self.execute()
        self.assertEqual(record['retry_rejection'],'OWNER_ENTRIES_STOPPED')
        self.assertEqual(record['unsent_allocations'],[1,2])
        self.assertEqual(denied.call_count,1)
        self.assertEqual(self.f.sends,[])
        self.assertEqual(self.execute()['state'],'SETTLED')
        self.assertEqual(denied.call_count,1)

    def test_owner_stop_on_second_grant_withholds_both_legs(self):
        from trading_app.p2.demo.quote_guard import OwnerEntriesStopped
        denied=[]
        def gate(binding,account_key,digest,operation,request):
            if request['allocation']==2:
                denied.append(2)
                raise OwnerEntriesStopped()
            return self.grant(binding,account_key,digest,operation,request)
        self.broker.authorize_product=gate
        result=self.execute()
        self.assertEqual((result['state'],result['unsent_allocations']),('SETTLED',[1,2]))
        self.assertEqual(result['retry_rejection'],'OWNER_ENTRIES_STOPPED')
        self.assertEqual((len(self.f.sends),denied),(0,[2]))

    def test_owner_stop_before_concurrent_pair_leaves_both_orders_unsent(self):
        from trading_app.p2.demo.quote_guard import OwnerEntriesStopped
        from unittest.mock import Mock
        self.broker.authorize_product=Mock(side_effect=OwnerEntriesStopped())
        result=self.execute()
        self.assertEqual(result['retry_rejection'],'OWNER_ENTRIES_STOPPED')
        self.assertEqual(result['unsent_allocations'],[1,2])
        self.assertEqual(self.broker.authorize_product.call_count,1)
        self.assertFalse(self.f.sends)

    def test_independent_pair_one_rejected_keeps_other_fill_and_no_duplicate(self):
        send=self.f.m.order_send
        self.f.m.order_send=lambda r: Bag(retcode=10006,deal=0,order=0) if r['tp']==3010 else send(r)
        result=self.execute()
        self.assertEqual((result['state'],[leg['status'] for leg in result['legs']]),('OPEN_PARTIAL',['REJECTED','FILLED']))
        self.execute()
        self.assertEqual(len(self.f.sends),1)
        engine=Engine(self.broker.engine_path,self.settings,self.clock.now)
        self.assertEqual(next(iter(engine.reconcile(self.broker)['signals'].values()))['state'],'OPEN_PARTIAL')

    def test_icmarkets_explicit_profile_executes_without_impersonating_exness(self):
        self.source.settings=replace(self.source.settings,broker_name='ICMarkets',broker_server='ICMarkets-Demo',broker_symbol='XAUUSD')
        self.source.module.account_info().server='ICMarkets-Demo'
        self.settings=replace(self.settings,broker_name='ICMarkets',expected_server='ICMarkets-Demo',broker_symbol='XAUUSD')
        self.binding=AccountBinding(str(uuid.uuid4()),identity_fingerprint(self.settings,123456,self.secret),str(self.terminal))
        self.broker=self.make()
        self.assertEqual(self.broker.snapshot()['broker'],'ICMarkets')
        self.assertEqual(self.execute()['state'],'OPEN_PAIR')
        self.assertEqual(len(self.f.sends),2)

    def test_wrong_account_terminal_and_workspace_are_rejected(self):
        with self.assertRaisesRegex(ValueError,'ACCOUNT_IDENTITY_CHANGED'):
            self.make(replace(self.binding,identity_fingerprint='a'*64))
        with self.assertRaisesRegex(ValueError,'TERMINAL_BINDING_CHANGED'):
            self.make(replace(self.binding,terminal_path=str(self.f.root/'another.exe')))
        settings=replace(self.settings,max_spread='9')
        with self.assertRaisesRegex(ValueError,'WORKSPACE_BINDING_CHANGED'):
            AccountNativeBroker(self.source,settings,self.binding,self.root,self.secret,self.grant,clock=self.clock.now)
        state=self.broker.read();state['scope']='owner_demo';atomic_json(self.broker.path,state)
        with self.assertRaisesRegex(ValueError,'LEDGER_SCOPE_CHANGED'):self.broker.read()

    def test_expiry_between_allocations_and_foreign_grant_never_authorize_send(self):
        self.deny_second=True
        self.assertEqual(self.execute()['retry_rejection'], 'SUBSCRIPTION_EXPIRED')
        self.assertEqual(len(self.f.sends),0)
        self.assertIsNone(self.broker.permit)
        with self.broker._operation('entry',{'allocation':1}):
            with patch.object(self.broker,'authorize_product',return_value=SendGrant(str(uuid.uuid4()),'x','x','entry','x',self.clock.now().isoformat())):
                with self.assertRaisesRegex(ValueError,'FRESH_SEND_GRANT_REQUIRED'):self.broker.authorized()
        self.assertEqual(len(self.f.sends),0)

    def test_context_cannot_be_reused_or_mixed_between_operations(self):
        with self.assertRaisesRegex(ValueError,'CONTEXT_REQUIRED'):self.broker.authorized()
        with self.broker._operation('management',{'target':'fixture'}):
            self.broker.authorized();self.assertEqual(self.calls[-1][0],'management')
            with self.assertRaisesRegex(ValueError,'OPERATION_BUSY'):
                with self.broker._operation('entry',{}):pass
            permit=self.broker.permit
            with ThreadPoolExecutor(max_workers=1) as pool:
                with self.assertRaisesRegex(ValueError,'OPERATION_BUSY'):
                    pool.submit(self.broker.submit,{}).result()
            self.assertIs(self.broker.permit,permit)
        self.assertIsNone(self.broker.permit)

    def test_two_product_accounts_have_distinct_native_and_engine_keys(self):
        other=self.make(replace(self.binding,account_id=str(uuid.uuid4())))
        self.assertNotEqual(other.path,self.broker.path)
        self.assertNotEqual(other.engine_path,self.broker.engine_path)
        self.assertNotEqual(other.account_key(),self.broker.account_key())

    def test_lost_ack_restart_never_replays_unknown_entry(self):
        self.f.behaviors=['lost_ack']
        with self.assertRaisesRegex(ValueError,'UNCONFIRMED'):self.execute()
        reopened=self.make()
        with self.assertRaisesRegex(ValueError,'RECONCILIATION_REQUIRED'):reopened.snapshot()
        with self.assertRaisesRegex(ValueError,'HALTED'):self.execute(reopened)
        self.assertEqual(len(self.f.sends),2)

    def test_independent_pair_lost_ack_survives_restart_without_resubmission(self):
        self.f.behaviors=['lost_ack']
        with self.assertRaisesRegex(ValueError,'UNCONFIRMED'):self.execute()
        reopened=self.make()
        with self.assertRaisesRegex(ValueError,'HALTED'):self.execute(reopened)
        self.assertEqual(len(self.f.sends),2)
        self.assertEqual(len(reopened.read()['attempts']),2)

    def test_partial_and_unprotected_fills_require_reconciliation(self):
        for behavior in ('partial','unprotected'):
            with self.subTest(behavior=behavior):
                fixture=AccountAdapterTests();fixture.setUp()
                try:
                    fixture.f.behaviors=[behavior]
                    with self.assertRaisesRegex(ValueError,'UNCONFIRMED'):fixture.execute()
                    self.assertEqual(len(fixture.f.sends),2)
                    self.assertIsNone(fixture.broker.permit)
                finally:fixture.doCleanups()

    def test_halted_account_does_not_halt_another_terminal_account(self):
        self.f.behaviors=['lost_ack']
        with self.assertRaisesRegex(ValueError,'UNCONFIRMED'):self.execute()
        other=AccountAdapterTests();other.setUp()
        try:
            other.source.module.account_info().login=654321;other.source._account_token=None
            other.binding=replace(other.binding,account_id=str(uuid.uuid4()),
                identity_fingerprint=identity_fingerprint(other.settings,654321,other.secret))
            other.broker=other.make()
            self.assertEqual(other.execute()['state'],'OPEN_PAIR')
            self.assertEqual(len(other.f.sends),2)
        finally:other.doCleanups()

    def test_expired_long_lived_changed_operation_and_request_grants_rejected(self):
        request={'allocation':1}
        good=self.grant(self.binding,self.broker.account_key(),self.settings.digest,'entry',request)
        invalid=[replace(good,expires_at=(self.clock.now()+timedelta(seconds=s)).isoformat()) for s in (0,6)]
        invalid += [replace(good,operation='management'),replace(good,request_digest='f'*64),
                    replace(good,settings_digest='f'*64),replace(good,account_key='other')]
        for value in invalid:
            with self.subTest(grant=value),self.broker._operation('entry',request):
                with patch.object(self.broker,'authorize_product',return_value=value):
                    with self.assertRaisesRegex(ValueError,'FRESH_SEND_GRANT_REQUIRED'):self.broker.authorized()
        self.assertFalse(self.f.sends)

    def test_terminal_change_after_construction_prevents_native_send(self):
        self.source.module.terminal_info().path=str(self.f.root/'wrong-terminal')
        with self.assertRaisesRegex(ValueError,'TERMINAL_BINDING_CHANGED'):self.execute()
        self.assertFalse(self.f.sends)

    def test_product_bootstrap_uses_verified_account_balance_not_owner_100_fixture(self):
        self.f.m.account.balance=self.f.m.account.equity=self.f.m.account.margin_free=624.04
        self.binding=replace(self.binding,account_id=str(uuid.uuid4()))
        self.broker=self.make()
        self.assertEqual(self.execute()['state'],'OPEN_PAIR')
        self.assertEqual([r['volume'] for r in self.f.sends],[.01,.01])
        self.assertEqual(self.broker.read()['starting_balance'],'624.04')

    def test_product_pending_pair_cancel_and_restart_do_not_duplicate_orders(self):
        import test_p2_pending_native as pending_fixtures
        f=pending_fixtures.PendingNativeTests();f.setUp();self.addCleanup(f.doCleanups)
        source=f.f.source;source.module.account_info().login=123456;source._account_token=None
        exe=f.f.root/'terminal64.exe';exe.touch()
        source.settings=replace(source.settings,mt5_terminal_path=exe)
        terminal=source.module.terminal_info();terminal.path=str(exe.parent)
        source.module.terminal_info=lambda:terminal
        environment=getattr(self,'pending_environment','demo')
        from trading_app.p2.demo.product_source import ProductMT5Source
        source.module.account_info().trade_mode=2 if environment=='live' else 0
        source=ProductMT5Source(source.settings,module=source.module,clock=f.f.clock.now,environment=environment)
        settings=AccountSettings(**asdict(f.f.settings),features=AccountFeatures(pending_enabled=True))
        binding=AccountBinding(str(uuid.uuid4()),identity_fingerprint(settings,123456,self.secret),str(exe),environment)
        def make():
            return AccountNativeBroker(source,settings,binding,f.f.root/'product',self.secret,self.grant,
                                       clock=f.f.clock.now)
        broker=make();engine=Engine(broker.engine_path,settings,f.f.clock.now,pending_enabled=True)
        self.assertEqual(engine.execute(f.row,broker,settings.digest)['state'],'PENDING_PAIR')
        requests=[a['request'] for a in broker.read()['attempts'].values()]
        engine.cancel_pending(f.row['key'],broker,settings.digest)
        self.assertEqual(f.pending,[])
        self.assertEqual(len(f.calls),4)
        reopened=make()
        Engine(reopened.engine_path,settings,f.f.clock.now,pending_enabled=True).cancel_pending(
            f.row['key'],reopened,settings.digest)
        self.assertEqual(len(f.calls),4)
        self.assertIn('cancel',[op for op,_ in self.calls])

    def test_tp1_close_sl_to_entry_tp2_update_and_close_are_account_owned(self):
        self.execute()
        requests={a['request']['allocation']:a['request'] for a in self.broker.read()['attempts'].values()}
        self.f.m.TRADE_ACTION_SLTP=6
        self.f.m.raw.bid=3012;self.f.m.raw.ask=3012.2
        self.f.m.spec.trade_tick_size=.001
        calls=[]
        def send(request):
            calls.append(request)
            index=next(i for i,p in enumerate(self.f.positions) if p.ticket==request['position'])
            if request['action']==6:
                self.f.positions[index].sl=request['sl'];self.f.positions[index].tp=request['tp']
            else:
                self.f.close(index,5)
                self.f.deals[-1].comment=request['comment']
                self.f.deals[-1].time_msc=int(self.clock.now().timestamp()*1000)
            return Bag(retcode=10009)
        self.f.m.order_send=send
        deadline=(self.clock.now()+timedelta(seconds=10)).isoformat()
        for index,changes in enumerate(({'client_key':'foreign-account'},
                {'client_key':requests[2]['client_key']},{'volume':'0.02'})):
            with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_NOT_OWNED'):
                self.broker.manage(dict(requests[1],**changes),{'action':'CLOSE'},f'wrong-{index}',deadline)
        self.assertEqual(calls,[])
        for allocation,operation,key in [(1,{'action':'CLOSE'},'tp1'),
                (2,{'action':'MOVE_SL_TO_ENTRY'},'be'),(2,{'action':'AMEND_TP','price':'3025'},'tp'),
                (2,{'action':'CLOSE'},'tp2')]:
            self.assertEqual(self.broker.manage(requests[allocation],operation,key,deadline),'CONFIRMED')
        self.assertEqual(len(calls),4)
        self.assertEqual(calls[1]['sl'],3001)
        self.assertEqual(calls[2]['tp'],3025)
        self.assertEqual(self.f.positions,[])
        self.assertEqual(self.broker.manage(requests[2],{'action':'CLOSE'},'tp2',deadline),'CONFIRMED')
        self.assertEqual(len(calls),4)

    def test_features_are_digest_bound_and_runtime_changes_cannot_authorize(self):
        changed=replace(self.settings,features=replace(self.settings.features,max_active_groups=2))
        self.assertNotEqual(changed.digest,self.settings.digest)
        self.broker.max_active_groups=2
        with self.assertRaisesRegex(ValueError,'FEATURE_POLICY_CHANGED'):self.execute()
        self.assertFalse(self.f.sends)
        with self.assertRaisesRegex(ValueError,'FEATURE_POLICY_INVALID'):
            replace(self.settings,features={'management_enabled':True})
        with self.assertRaisesRegex(ValueError,'FEATURE_POLICY_INVALID'):
            AccountFeatures(linked_entries_enabled=True)


    def test_explicit_three_group_multi_child_policy_preserves_limits_and_restart(self):
        from trading_app.p2.demo.native_groups import NativeGroups
        features=AccountFeatures(management_enabled=True,linked_entries_enabled=True,
            max_active_groups=3,multiple_linked_children=True)
        original=asdict(self.settings)
        self.settings=replace(self.settings,features=features)
        self.binding=replace(self.binding,account_id=str(uuid.uuid4()))
        self.broker=self.make();self.broker.snapshot()
        self.assertEqual({k:v for k,v in asdict(self.settings).items() if k!='features'},
                         {k:v for k,v in original.items() if k!='features'})
        store=NativeGroups(self.broker).store()
        self.assertEqual(store.binding['max_groups'],3)
        self.assertTrue(store.binding['multiple_linked_children'])
        snap=dict(account_key=self.broker.account_key(),demo=True,complete=True,unowned_exposure=False,
            sequence=1,at=self.clock.now().isoformat(),equity='100',free_margin='100',floating_by_group={'parent':'0'})
        evidence={}
        def reserve(key,role,parent,side):
            legs=[dict(client_key=key+str(n),allocation=n,request_digest=key+str(n),risk='1',margin='1') for n in (1,2)]
            result=store.reserve(key,role=role,parent=parent,side=side,legs=legs,snapshot=snap,now=self.clock.now())
            evidence.update({key+str(n):dict(request_digest=key+str(n),state='OPEN',verified=True,risk='1',margin='1') for n in (1,2)})
            snap['sequence']+=1;store.reconcile(evidence,snapshot=snap,now=self.clock.now())
            return result
        reserve('parent','ORIGINAL',None,'SELL')
        reserve('extra1','ADDON','parent','SELL')
        reserve('hedge','HEDGE','parent','BUY')
        store=NativeGroups(self.make()).store()
        self.assertEqual(len(store.read()['groups']),3)
        with self.assertRaisesRegex(ValueError,'COUNT_LIMIT'):reserve('fourth','ORIGINAL',None,'SELL')
        self.broker.group_capacity_limit=4
        with self.assertRaisesRegex(ValueError,'FEATURE_POLICY_CHANGED'):self.broker.verify_policy()
        self.assertFalse(self.f.sends)

    def test_implicit_or_unlimited_capacity_override_cannot_change_product_policy(self):
        from trading_app.p2.demo.native_groups import NativeGroups
        self.broker.snapshot()
        self.assertEqual(NativeGroups(self.broker).store().binding['max_groups'],1)
        for value in (None,3):
            self.broker.group_capacity_limit=value
            with self.assertRaisesRegex(ValueError,'FEATURE_POLICY_CHANGED'):self.broker.verify_policy()
        with self.assertRaisesRegex(ValueError,'FEATURE_POLICY_INVALID'):
            AccountFeatures(multiple_linked_children=True)
        with self.assertRaisesRegex(ValueError,'FEATURE_POLICY_INVALID'):
            AccountFeatures(multiple_linked_children=1)
        self.assertFalse(self.f.sends)


    def test_registered_ic_markets_spelling_keeps_identity_and_known_native_profile(self):
        from trading_app.p2.demo.account_launcher import native_source
        self.source.settings=replace(self.source.settings,broker_name='ICMarkets',broker_server='ICMarketsSC-Demo',broker_symbol='XAUUSD')
        self.source.module.account_info().server='ICMarketsSC-Demo'
        self.settings=replace(self.settings,broker_name='IC Markets',expected_server='ICMarketsSC-Demo',broker_symbol='XAUUSD')
        self.binding=AccountBinding(str(uuid.uuid4()),identity_fingerprint(self.settings,123456,self.secret),str(self.terminal))
        self.broker=self.make()
        self.assertEqual(self.broker.snapshot()['broker'],'IC Markets')
        self.assertEqual(self.execute()['state'],'OPEN_PAIR')
        with patch('trading_app.p2.demo.product_source.ProductMT5Source') as factory:
            native_source(Bag(settings=self.settings,binding=self.binding,source_clock='icmarkets-server'))
            self.assertEqual(factory.call_args.args[0].broker_name,'ICMarkets')
        self.source.settings=replace(self.source.settings,broker_name='Exness')
        from trading_app.p2.shadow.quote_capture import CaptureError
        with self.assertRaisesRegex(CaptureError,'IDENTITY_MISMATCH'):self.broker.snapshot()
        self.assertEqual(len(self.f.sends),2)
