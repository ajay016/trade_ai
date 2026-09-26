"""Prospective comparison tests use invented quotes/deals, never MT5/network."""
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Bag
from unittest import TestCase

from trading_app.p2.demo.exit_comparison import START, PROVIDER, ExitComparison, advance, ms, stamp, deal_chronology, read_ticks
from trading_app.p2.shadow.inputs import timestamp, fingerprint
from trading_app.p2.shadow.synthetic import message
from trading_app.p2.signals.synthetic import CHAT
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_exit_comparison import summarize, render


class ComparisonTests(TestCase):
    def setUp(self):
        self.now=timestamp(START)+timedelta(hours=9)
        self.t=ms(self.now.isoformat())
        self.leg=dict(allocation=1, side='BUY', entry_at=stamp(self.t), entry_price='3000',
            sl='2990',tp1='3010',unit='1',outcome='OPEN',gross_usd=None,exit_at=None)

    def step(self, ticks, end=4000, **kw):
        return advance(self.leg,[(self.t+t,b,a) for t,b,a in ticks],self.t+end,after=self.t,**kw)

    def test_tp1_and_stop_first_never_reversed_by_later_price(self):
        self.assertEqual(self.step([(1000,3010,3010.2),(2000,2980,2980.2)])['outcome'],'SIM_TP1')
        loss=self.step([(1000,2988,2988.2),(2000,3020,3020.2)])
        self.assertEqual(loss['outcome'],'SIM_SL');self.assertEqual(loss['gross_usd'],'-12.1')

    def test_sell_exits_use_ask(self):
        self.leg.update(side='SELL',sl='3010',tp1='2990')
        self.assertEqual(self.step([(1000,2990,2990.2)])['outcome'],'OPEN')
        result=self.step([(1000,2989.8,2990)])
        self.assertEqual(result['gross_usd'],'9.9')

    def test_gap_before_tp_is_unknown_but_gap_after_tp_does_not_erase_it(self):
        self.assertEqual(self.step([(6000,3010,3010.2)],end=6000)['outcome'],'UNKNOWN')
        self.assertEqual(self.step([(1000,3010,3010.2),(9000,3020,3020.2)],end=9000)['outcome'],'SIM_TP1')

    def test_conflicting_same_ms_invalid_and_future_quotes_are_unknown(self):
        for ticks in [[(1000,3010,3011),(1000,2980,2981)],[(1000,3000,2999)],[(5000,3010,3011)],[(1000,float('nan'),3001)]]:
            self.assertEqual(self.step(ticks)['outcome'],'UNKNOWN')

    def test_prefill_tick_never_awards_tp(self):
        self.assertEqual(self.step([(0,3010,3011)])['outcome'],'OPEN')

    def test_actual_close_caps_counterfactual_horizon(self):
        close=dict(at=stamp(self.t+2000),price='2995')
        result=self.step([(1000,2998,2999),(3000,3010,3011)],close=close)
        self.assertEqual(result['outcome'],'ACTUAL_CLOSE_BEFORE_SIM_TP1');self.assertEqual(result['gross_usd'],'-5')

    def test_tp_before_actual_close_is_preserved(self):
        result=self.step([(1000,3010,3011)],close=dict(at=stamp(self.t+2000),price='2989'))
        self.assertEqual(result['outcome'],'SIM_TP1')

    def test_no_quotes_and_long_pause_are_not_flat_winners(self):
        for end in (6000,31000):self.assertEqual(self.step([],end=end)['outcome'],'UNKNOWN')

    def test_quiet_quote_gap_accumulates_across_polls(self):
        first=self.step([],end=4000)
        second=advance(first,[],self.t+8000,after=self.t+4000)
        self.assertEqual(second['reason'],'QUOTE_GAP')

    def test_optional_deal_chronology_never_invents_time(self):
        entry=Bag(price=3000,volume=.01)
        self.assertIsNone(deal_chronology(entry,[])['fill'])
        entry.time_msc=self.t
        self.assertEqual(deal_chronology(entry,[])['fill']['at'],stamp(self.t))
        self.assertIsNone(deal_chronology(entry,[entry,entry])['close'])

    def setup_monitor(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.journal=Journal(self.root/'data/p2/raw/journal.jsonl',{CHAT:PROVIDER})
        self.journal.commit([message(observed_at=self.now,published_at=self.now)])
        self.rev=next(iter(self.journal.rows));row=self.journal.rows[self.rev]
        self.key=fingerprint(row['key'])
        self.journal.save_signal_parses({self.rev:dict(source_revision=self.rev,source_key=row['key'],provider_id=PROVIDER,
            execution_eligible=False,status='PARSED',action='NEW_SIGNAL',side='BUY')})
        self.native={'attempts':{}}
        for i in (1,2):
            client=str(i);r=dict(client_key=client,signal_key=self.key,allocation=i,side='BUY',sl='2990',tp=str(3000+10*i))
            self.native['attempts'][client]=dict(request=r,status='FILLED',evidence=dict(client_key=client,status='FILLED',
                fill=dict(at=stamp(self.t+100),price='3000',volume='.01')))
        self.quotes=[(self.t+1000,3001,3001.2)]
        self.calls=[]
        def fetch(a,b):self.calls.append((a,b));return [q for q in self.quotes if a<=q[0]<=b]
        self.monitor=ExitComparison(self.journal,Bag(slippage_buffer='0.1',digest='test'),fetch,self.now)

    def monitor_step(self, seconds):
        self.monitor.step(self.native,dict(contract_size='100'),self.now+timedelta(seconds=seconds))
        return self.journal.rows[self.rev].get('demo_exit_comparison')

    def test_monitor_enrolls_actual_pair_not_requested_price_and_is_idempotent(self):
        self.setup_monitor();self.native['attempts']['2']['evidence']['fill']['price']='3000.2'
        s=self.monitor_step(2);self.assertEqual(s['legs'][1]['entry_price'],'3000.2')
        self.quotes.append((self.t+3000,3010,3010.2));s=self.monitor_step(4)
        self.assertEqual([l['outcome'] for l in s['legs']],['SIM_TP1']*2)
        self.assertEqual(s['legs'][1]['gross_usd'],'9.700')
        count=self.journal.transactions;self.monitor_step(6);self.assertEqual(count,self.journal.transactions)

    def test_before_monday_never_fetches_or_enrolls(self):
        self.setup_monitor();self.monitor.step(self.native,{},timestamp(START)-timedelta(seconds=1))
        self.assertFalse(self.calls);self.assertNotIn('demo_exit_comparison',self.journal.rows[self.rev])

    def test_partial_pair_never_becomes_full_comparison(self):
        self.setup_monitor();self.native['attempts'].pop('2');self.assertIsNone(self.monitor_step(2))
        r=summarize(self.journal.rows,self.native,self.now+timedelta(seconds=2),10)
        self.assertEqual(r['matched_pairs'],0);self.assertIn('NOT_ENROLLED',r['rows'][0]['shadow_state'])

    def test_restart_marks_open_unknown_and_preserves_closed(self):
        self.setup_monitor();self.monitor_step(2)
        self.monitor=ExitComparison(self.journal,self.monitor.settings,self.monitor.fetch,self.now+timedelta(seconds=3))
        s=self.monitor_step(4);self.assertTrue(all(l['reason']=='MONITOR_RESTART_GAP' for l in s['legs']))

    def test_error_does_not_bridge_missing_quotes(self):
        self.setup_monitor();self.monitor_step(2);self.monitor.mark_error()
        self.assertEqual(self.monitor.status,'DEGRADED')
        s=self.monitor_step(4);self.assertTrue(all(l['outcome']=='UNKNOWN' for l in s['legs']))

    def test_existing_old_fill_never_becomes_live_comparison(self):
        self.setup_monitor()
        for a in self.native['attempts'].values():a['evidence']['fill']['at']=stamp(self.t-10000)
        s=self.monitor_step(2);self.assertTrue(all(l['reason']=='FILL_BEFORE_MONITOR_START' for l in s['legs']))

    def test_second_fill_already_past_tp1_is_not_a_valid_tp1_target(self):
        self.setup_monitor();self.native['attempts']['2']['evidence']['fill']['price']='3011'
        s=self.monitor_step(2);self.assertEqual(s['legs'][1]['reason'],'TP1_NOT_AHEAD_OF_FILL')

    def test_missing_broker_close_time_is_unknown(self):
        self.setup_monitor();self.monitor_step(2)
        for a in self.native['attempts'].values():a.update(status='CLOSED');a['evidence']['history_verified']=True
        s=self.monitor_step(4);self.assertTrue(all(l['reason']=='CLOSE_CHRONOLOGY_UNAVAILABLE' for l in s['legs']))

    def test_privacy_deletion_removes_tracking_and_cached_report(self):
        self.setup_monitor();self.monitor_step(2)
        folder=self.root/'data/p2/reports/exit_comparison';folder.mkdir(parents=True)
        for n in ('index.html','report.json','binding.json'):(folder/n).write_text('{}')
        key=self.journal.rows[self.rev]['key'];self.journal.redact([key])
        self.assertFalse(self.journal.rows);self.assertFalse((folder/'index.html').exists())

    def test_summary_separates_actual_net_and_shadow_gross(self):
        self.setup_monitor();self.quotes=[(self.t+1000,3010,3010.2)];self.monitor_step(2)
        for a in self.native['attempts'].values():
            a['status']='CLOSED';a['evidence'].update(status='CLOSED',history_verified=True,
                broker_amounts_signed=dict(profit='10',commission='-1',swap='0',fee='0'),net_realized_usd='9')
        r=summarize(self.journal.rows,self.native,self.now+timedelta(seconds=3),10)
        self.assertEqual(r['matched_pairs'],1);self.assertEqual(r['actual_net_usd'],'18')
        self.assertEqual(r['actual_gross_usd'],'20');self.assertEqual(Decimal(r['shadow_gross_usd']),Decimal('19.8'))
        self.assertIsNone(r['shadow_net_usd']);self.assertIn('simulation',render(r))

    def test_retention_and_free_provider_are_excluded(self):
        self.setup_monitor()
        self.assertEqual(summarize(self.journal.rows,self.native,self.now+timedelta(days=11),10)['observed_signals'],0)
        rows=deepcopy(self.journal.rows);rows[self.rev]['provider_id']='fxtradingvision'
        self.assertEqual(summarize(rows,self.native,self.now,10)['observed_signals'],0)

    def test_future_receipts_do_not_enter_current_review(self):
        self.setup_monitor()
        self.assertEqual(summarize(self.journal.rows,self.native,self.now-timedelta(seconds=1),10)['observed_signals'],0)

    def test_tick_reader_is_bounded_and_read_only(self):
        self.setup_monitor()
        source=Bag(settings=Bag(broker_symbol='XAUUSDm'),check_identity=lambda:None,
            module=Bag(COPY_TICKS_ALL=0,copy_ticks_range=lambda *a:[dict(time_msc=self.t+1000,bid=3001,ask=3002)]))
        self.assertEqual(len(read_ticks(source,self.t,self.t+2000)),1)
        with self.assertRaisesRegex(ValueError,'WINDOW_INVALID'):read_ticks(source,self.t,self.t+31000)


class ControllerIntegrationTests(TestCase):
    def test_optional_research_failure_does_not_stop_demo_or_send_extra_orders(self):
        import test_p2_demo_controller as fixtures
        fixture=fixtures.ControllerTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        calls=[]
        class Observer:
            status='MONITORING';last_error=None
            def step(self,*args):calls.append('read');raise ValueError('invented tick read failure')
            def mark_error(self):self.status='DEGRADED';self.last_error='P2_EXIT_COMPARISON_UNAVAILABLE'
        fixture.controller.exit_observer=Observer()
        fixture.rehearse();fixture.controller.persist([fixture.event(2)])
        self.assertFalse(calls)  # Research work is outside the incoming order path.
        self.assertEqual(len(fixture.f.sends),2)
        fixture.controller.last_roundtrip=fixture.f.clock.now().isoformat()
        fixture.controller.status('CONNECTED_IDLE')
        self.assertEqual(calls,['read']);self.assertIsNone(fixture.controller.execution_error)
        self.assertEqual(len(fixture.f.sends),2)
        status=json.loads(fixture.controller.report_path.read_text())
        self.assertEqual(status['exit_comparison_state'],'DEGRADED')

    def test_native_chronology_is_saved_without_changing_request(self):
        import test_p2_native_broker as fixtures
        fixture=fixtures.NativeBrokerTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        send=fixture.m.order_send
        def stamped(request):
            result=send(request)
            fixture.deals[-1].time_msc=int(fixture.clock.now().timestamp()*1000)
            return result
        fixture.m.order_send=stamped
        fixture.execute()
        attempts=fixture.broker.read()['attempts']
        self.assertEqual(len(fixture.sends),2)
        self.assertEqual(sorted(ms(a['evidence']['fill']['at']) for a in attempts.values()),
                         sorted(d.time_msc for d in fixture.deals))
