"""Read-only acceptance bookkeeping; synthetic signals, no MT5 or Telegram."""
from copy import deepcopy
from datetime import timedelta
from unittest import TestCase
from trading_app.p2.demo.acceptance import summarize,add_sample
from trading_app.services.p2_demo_acceptance import render
import test_p2_demo as fixtures


class AcceptanceTests(TestCase):
    def setUp(self):
        self.f=fixtures.DemoTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        f=self.f;self.now=f.now;self.start=(f.now-timedelta(hours=1)).isoformat();self.rows={f.row['revision']:deepcopy(f.row)}
        self.engine={'settings_digest':f.settings.digest,'signals':{},'halted':False}
        self.native={'settings_digest':f.settings.digest,'attempts':{}}
        self.controller={'state':'CONNECTED_IDLE','quote_quality':'OK','orders_enabled':True,
            'settings_digest':f.settings.digest,
            'last_error':None,'heartbeat_at':self.now.isoformat(),'last_reconciled_at':self.now.isoformat(),
            'started_at':self.start,'equity_usd':'100','balance_usd':'100'}
        self.samples=[]

    def report(self):
        return summarize(self.rows,self.engine,self.native,self.controller,self.samples,
            phase_start=self.start,settings_digest=self.f.settings.digest,now=self.now,retention_days=10)

    def pair(self,key='signal',*,kind='PROVIDER_PRICE',statuses=('CLOSED','CLOSED'),legacy=False):
        legs=[]
        for i,status in enumerate(statuses,1):
            client=key+str(i);req={'client_key':client,'signal_key':key,'allocation':i,'entry_kind':kind}
            ev={'status':status,'client_key':client,'history_verified':status=='CLOSED','pending_verified':status=='PENDING',
                'net_realized_usd':'4.5','broker_amounts_signed':{'profit':'5','commission':'-0.5','swap':'0','fee':'0'}}
            self.native['attempts'][client]={'request':req,'attempted_at':(self.now-timedelta(days=1) if legacy else self.now).isoformat(),
                'order_ticket':100+len(self.native['attempts']),'status':status,'evidence':ev}
            legs.append({'request':req,'status':status})
        self.engine['signals'][key]={'legs':legs,'state':'SETTLED' if all(s=='CLOSED' for s in statuses) else 'OPEN_PAIR'}

    def test_empty_evidence_is_insufficient_not_failure_or_pass(self):
        r=self.report();self.assertEqual(r['status'],'INSUFFICIENT_OBSERVATIONS')
        self.assertEqual(r['phase_realized_net_usd'],'0');self.assertFalse(r['trading_approved'])

    def test_missing_live_decision_has_grace_then_needs_review(self):
        self.assertEqual(self.report()['counts']['decisions_in_flight'],1)
        self.now+=timedelta(seconds=31)
        self.assertEqual(self.report()['counts']['missing_decisions'],1)
        self.assertIn('RETAINED_LIVE_SIGNALS_WITHOUT_DECISIONS',self.report()['missing_evidence'])

    def test_backfill_is_not_live_missing_decision(self):
        next(iter(self.rows.values()))['observation']['capture_mode']='HISTORICAL_BACKFILL'
        r=self.report();self.assertEqual(r['counts']['history_only_initials'],1)
        self.assertNotIn('missing_decisions',r['counts'])

    def test_rejection_counts_as_decision_not_execution_failure(self):
        next(iter(self.rows.values()))['demo_decision']={'outcome':'P2_DEMO_ENTRY_DISTANCE','settings_digest':self.f.settings.digest}
        r=self.report();self.assertFalse(r['issues']);self.assertEqual(r['outcomes']['P2_DEMO_ENTRY_DISTANCE'],1)

    def test_legacy_loss_is_separate_from_phase_pairs(self):
        self.pair(legacy=True)
        r=self.report();self.assertEqual(r['legacy_realized_net_usd'],'9.0')
        self.assertEqual(r['phase_realized_net_usd'],'0');self.assertEqual(r['phase_native_attempts'],0)
        self.assertEqual(r['pairs']['complete_closed_pairs'],0)

    def test_both_allocations_must_close_with_verified_history(self):
        self.pair();self.assertEqual(self.report()['pairs']['complete_closed_pairs'],1)
        self.native['attempts']['signal1']['evidence']['history_verified']=False
        r=self.report();self.assertEqual(r['status'],'FAIL');self.assertEqual(r['pairs']['complete_closed_pairs'],0)

    def test_one_closed_one_open_is_not_completed_pair(self):
        self.pair(statuses=('CLOSED','FILLED'))
        r=self.report();self.assertEqual(r['pairs']['active_pairs'],1)
        self.assertEqual(r['pairs']['complete_closed_pairs'],0)

    def test_duplicate_ticket_and_unmapped_order_fail(self):
        self.pair();self.native['attempts']['signal2']['order_ticket']=self.native['attempts']['signal1']['order_ticket']
        self.engine['signals'].clear()
        r=self.report();self.assertEqual(r['status'],'FAIL')
        self.assertIn('DUPLICATE_BROKER_ORDER',r['issues']);self.assertIn('UNMAPPED_NATIVE_ATTEMPT',r['issues'])

    def test_missing_cost_is_unknown_not_zero(self):
        self.pair();self.native['attempts']['signal1']['evidence']['broker_amounts_signed']['commission']=None
        r=self.report();self.assertIsNone(r['phase_realized_net_usd']);self.assertIn('BROKER_COSTS_UNKNOWN',r['missing_evidence'])

    def test_cost_total_mismatch_fails(self):
        self.pair();self.native['attempts']['signal1']['evidence']['net_realized_usd']='99'
        self.assertIn('BROKER_COST_TOTAL_MISMATCH',self.report()['issues'])

    def test_sampling_idempotent_stale_or_inactive_not_counted(self):
        points=add_sample([],self.controller,self.now,self.start)
        self.assertEqual(len(points),1)
        self.assertEqual(add_sample(points,self.controller,self.now,self.start),points)
        self.assertEqual(add_sample([],self.controller,self.now+timedelta(minutes=1),self.start),[])
        self.controller['orders_enabled']=False
        self.assertEqual(add_sample([],self.controller,self.now,self.start),[])

    def test_overnight_gap_never_becomes_uptime(self):
        self.start=(self.now-timedelta(days=2)).isoformat()
        for delta in (timedelta(days=1),timedelta(seconds=60),timedelta()):
            self.samples.append(self.controller|{'heartbeat_at':(self.now-delta).isoformat()})
        r=self.report();self.assertEqual(r['sampled_connected_minutes'],1)
        self.assertEqual(r['observed_market_dates'],2)

    def test_ten_dates_ten_pairs_only_ready_for_review_not_pass(self):
        self.rows={};self.start=(self.now-timedelta(days=9,hours=1)).isoformat()
        for i in range(10):
            self.pair(key='p'+str(i),kind='LIMIT' if i%2 else 'PROVIDER_PRICE')
            self.samples.append(self.controller|{'heartbeat_at':(self.now-timedelta(days=9-i)).isoformat()})
        r=self.report();self.assertEqual(r['status'],'READY_FOR_ACCEPTANCE_REVIEW');self.assertTrue(r['review_due'])
        self.assertFalse(r['trading_approved'])

    def test_retention_loss_is_visible_not_silently_complete(self):
        self.rows={};self.start=(self.now-timedelta(days=15)).isoformat()
        self.assertIn('EARLY_SOURCE_DECISIONS_OUTSIDE_RETENTION_WINDOW',self.report()['missing_evidence'])

    def test_timeline_separates_publication_receipt_and_decision(self):
        row=next(iter(self.rows.values()))
        row['observation']['published_at']=(self.now-timedelta(seconds=60)).isoformat()
        row['observation']['observed_at']=self.now.isoformat()
        row['demo_decision']={'outcome':'P2_DEMO_ENTRY_DISTANCE','decided_at':self.now.isoformat(),
                              'settings_digest':self.f.settings.digest}
        item=self.report()['signal_timeline'][0]
        self.assertEqual(item['receipt_delay_seconds'],60)
        self.assertIn('approved distance',item['explanation'])
        self.assertEqual(item['legs'],[])
        self.assertIsNone(item['verified_closed_net_usd'])

    def test_backfill_does_not_manufacture_delivery_latency(self):
        next(iter(self.rows.values()))['observation']['capture_mode']='HISTORICAL_BACKFILL'
        item=self.report()['signal_timeline'][0]
        self.assertEqual(item['outcome'],'HISTORY_ONLY')
        self.assertIsNone(item['receipt_delay_seconds'])

    def test_negative_receipt_delay_is_flagged_not_clamped(self):
        row=next(iter(self.rows.values()))
        row['observation']['observed_at']=(self.now-timedelta(seconds=5)).isoformat()
        item=self.report()['signal_timeline'][0]
        self.assertLess(item['receipt_delay_seconds'],0)
        self.assertTrue(item['receipt_clock_warning'])

    def test_partial_intent_and_pending_never_become_two_fills(self):
        from trading_app.p2.shadow.inputs import fingerprint
        key=fingerprint(next(iter(self.rows.values()))['key'])
        self.pair(key=key,statuses=('PENDING','PENDING'))
        del self.native['attempts'][key+'2']
        item=self.report()['signal_timeline'][0]
        self.assertEqual([x['state'] for x in item['legs']],['PENDING','NOT_SUBMITTED'])
        self.assertIsNone(item['verified_closed_net_usd'])

    def test_historical_submission_failure_kept_alongside_later_verified_close(self):
        from trading_app.p2.shadow.inputs import fingerprint
        row=next(iter(self.rows.values()));key=fingerprint(row['key'])
        self.pair(key=key)
        row['demo_decision']={'outcome':'P2_DEMO_FILL_UNCONFIRMED','settings_digest':self.f.settings.digest}
        item=self.report()['signal_timeline'][0]
        self.assertEqual(item['outcome'],'P2_DEMO_FILL_UNCONFIRMED')
        self.assertEqual(item['verified_closed_net_usd'],'9.0')
        self.assertEqual(item['legs'][0]['realized_signed_usd']['commission'],'-0.5')
        self.native['attempts'][key+'1']['evidence']['broker_amounts_signed']['fee']=None
        self.assertIsNone(self.report()['signal_timeline'][0]['verified_closed_net_usd'])

    def test_timeline_omits_message_and_broker_identifiers(self):
        import json
        from trading_app.p2.shadow.inputs import fingerprint
        row=next(iter(self.rows.values()));self.pair(key=fingerprint(row['key']))
        text=json.dumps(self.report()['signal_timeline'])
        for field in ('client_key','order_ticket','position_id','message_id','body','signal_key'):
            self.assertNotIn('"'+field+'"',text)

    def test_timeline_html_escapes_values_and_reports_local_timezone(self):
        report=self.report();report['signal_timeline'][0]['provider']='<script>bad()</script>'
        page=render(report)
        self.assertNotIn('<script>',page);self.assertIn('&lt;script&gt;',page)
        self.assertIn('Asia/Dhaka',page);self.assertIn('No recorded attempt',page)

    def test_html_escapes_external_values_and_has_no_account_identifiers(self):
        r=self.report();r['outcomes']={'<script>bad()</script>':1}
        page=render(r);self.assertNotIn('<script>',page);self.assertIn('&lt;script&gt;',page)
        self.assertNotIn('client_key',page);self.assertNotIn('order_ticket',page)

    def test_execution_claim_without_record_requires_investigation(self):
        next(iter(self.rows.values()))['demo_decision']={'outcome':'OPEN_PAIR','settings_digest':self.f.settings.digest}
        self.assertIn('EXECUTION_DECISION_WITHOUT_ENGINE_RECORD',self.report()['issues'])

    def build_fixture(self):
        from dataclasses import asdict
        from trading_app.services.p2_demo_run import paths
        from trading_app.p2.demo.controller import seal
        from trading_app.p2.shadow.inputs import fingerprint
        from trading_app.p2.storage.journal import atomic_json
        root=self.f.root;p=paths(root);secret=b'acceptance-fixture-secret-not-real-123'
        (root/'pyproject.toml').touch();(root/'.env').write_text('P2_RETENTION_DAYS=10')
        p['key'].parent.mkdir(parents=True,exist_ok=True);p['key'].write_bytes(secret)
        atomic_json(root/'data/p2/demo/settings.proposed.json',{'proposal':asdict(self.f.settings),'settings_digest':self.f.settings.digest})
        atomic_json(p['pending_approval'],seal({'policy':'PENDING_V1','approved_at':self.start,
            'settings_digest':self.f.settings.digest,'scope':'owner_demo','expiry_seconds':3600,'entry_endpoint':'near'},secret))
        self.native.update(binding='fake-binding',epoch='fake-epoch')
        self.engine['account_key']=fingerprint(['fake-binding','fake-epoch'])
        atomic_json(p['engine'],self.engine);atomic_json(p['ledger'],self.native);atomic_json(p['report'],self.controller)
        raw=root/'data/p2/raw/journal.jsonl';raw.parent.mkdir(parents=True,exist_ok=True)
        import json
        raw.write_text(json.dumps({'rows':list(self.rows.values())})+'\n',encoding='utf-8')
        return root,p,raw

    def test_real_file_build_is_idempotent_and_does_not_write_execution_inputs(self):
        from trading_app.services.p2_demo_acceptance import build
        root,p,raw=self.build_fixture()
        originals={v:v.read_bytes() for v in [p['engine'],p['ledger'],p['report'],p['pending_approval'],raw]}
        first,page=build(root,now=self.now);second,_=build(root,now=self.now)
        self.assertTrue(page.exists());self.assertEqual(first['day_samples'],second['day_samples'])
        self.assertEqual(first['observed_market_dates'],1)
        for path,value in originals.items():self.assertEqual(path.read_bytes(),value)

    def test_redaction_removes_signal_counts_on_next_refresh(self):
        from trading_app.services.p2_demo_acceptance import build
        import json
        root,p,raw=self.build_fixture()
        first,_=build(root,now=self.now);self.assertEqual(first['counts']['live_initials'],1)
        with raw.open('a',encoding='utf-8') as stream:
            stream.write(json.dumps({'redact':[self.f.row['key']]})+'\n')
        second,_=build(root,now=self.now)
        self.assertEqual(second['counts'].get('live_initials',0),0)
        self.assertEqual(second['signal_timeline'],[])

    def test_changed_phase_cannot_silently_reset_observations(self):
        from trading_app.services.p2_demo_acceptance import build
        from trading_app.p2.demo.controller import unseal,seal
        from trading_app.p2.storage.journal import atomic_json
        root,p,raw=self.build_fixture();build(root,now=self.now)
        secret=p['key'].read_bytes();policy=unseal(p['pending_approval'],secret)
        policy['approved_at']=(self.now-timedelta(minutes=1)).isoformat()
        atomic_json(p['pending_approval'],seal(policy,secret))
        with self.assertRaisesRegex(ValueError,'PHASE_CHANGED'):build(root,now=self.now)

    def test_fresh_status_from_different_settings_does_not_count_as_observation(self):
        from trading_app.services.p2_demo_acceptance import build
        from trading_app.p2.storage.journal import atomic_json
        root,p,raw=self.build_fixture()
        atomic_json(p['report'],self.controller | {'settings_digest':'old-configuration'})
        result,_=build(root,now=self.now)
        self.assertEqual(result['observed_market_dates'],0)
        self.assertFalse(result['controller_healthy_now'])
        self.assertEqual(result['controller_state'],'SETTINGS_NOT_RUNNING')

    def test_first_signal_wait_counts_observation_without_claiming_execution(self):
        from trading_app.services.p2_demo_acceptance import build
        from trading_app.p2.storage.journal import atomic_json
        root,p,raw=self.build_fixture()
        atomic_json(p['report'],self.controller | {
            'controller_version':'signal-risk-5','mode':'WAITING_FOR_FRESH_SHADOW',
            'orders_enabled':False,'fresh_signal_shadow_verified':False,
            'owner_approved':True,'telegram_connected_once':True,'stop_requested':False,
            'group_reservations':{'status':'RECONCILED'},
            'last_telegram_roundtrip_at':self.now.isoformat()})
        before={v:v.read_bytes() for v in (p['report'],p['engine'],p['ledger'],raw)}
        result,page=build(root,now=self.now)
        self.assertEqual(result['observed_market_dates'],1)
        self.assertTrue(result['controller_inline_validation_ready'])
        self.assertFalse(result['controller_orders_enabled'])
        self.assertEqual(result['orders_sent'],0)
        self.assertEqual(result['pairs']['complete_closed_pairs'],0)
        self.assertEqual(result['status'],'INSUFFICIENT_OBSERVATIONS')
        self.assertIn('READY_FOR_SIGNAL_VALIDATION',page.read_text())
        for path,content in before.items():self.assertEqual(path.read_bytes(),content)

    def test_watch_read_race_retries_bounded_without_touching_demo(self):
        from trading_app.services.p2_demo_acceptance import build
        from unittest.mock import patch
        with patch('trading_app.services.p2_demo_acceptance.build_once',side_effect=ValueError('P2_ACCEPTANCE_SOURCE_CHANGING')) as call, \
             patch('trading_app.services.p2_demo_acceptance.time.sleep') as wait:
            with self.assertRaisesRegex(ValueError,'SOURCE_CHANGING'):build(self.f.root)
        self.assertEqual(call.call_count,3);self.assertEqual(wait.call_count,2)

    def test_watcher_ctrl_c_stops_reporting_only(self):
        from trading_app.services.p2_demo_acceptance import main
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        output=StringIO();result=self.report()
        with patch('trading_app.services.p2_demo_acceptance.Path.cwd',return_value=self.f.root), \
             patch('trading_app.services.p2_demo_acceptance.build',return_value=(result,self.f.root/'index.html')) as build, \
             patch('trading_app.services.p2_demo_acceptance.time.sleep',side_effect=KeyboardInterrupt),redirect_stdout(output):
            self.assertEqual(main(['--watch']),0)
        self.assertEqual(build.call_count,1)
        self.assertIn('demo controller unaffected',output.getvalue())
        self.assertFalse((self.f.root/'data/p2/demo/owner_demo/stop_request.json').exists())
