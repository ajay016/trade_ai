"""Pending replay chronology; synthetic prices, no MT5/order APIs."""
from copy import deepcopy
from unittest import TestCase
from trading_app.p2.shadow.day_audit import simulate,iso
from trading_app.services.p2_demo import proposed
from test_p2_day_audit import signal,quotes,BASE


class PendingStudyTests(TestCase):
    def setUp(self):
        self.settings=proposed('Exness-Test','XAUUSDm')
        self.facts=dict(broker='Exness',server='Exness-Test',symbol='XAUUSDm',currency='USD',
            demo=True,hedging=True,connected=True,trade_allowed=True,volume_min='0.01',
            volume_max='100',volume_step='0.01',stops_distance='0.1',tick_size='0.01',contract_size='100')
        self.pending=signal(side='SELL',entry=3020)
        self.pending['parsed'].update(entry_kind='LIMIT',source_key='synthetic:pending')

    def run_case(self,signals,rows,**kw):
        return simulate(signals,quotes(rows),self.settings,self.facts,delay=0,pending_entry='near',**kw)

    def test_far_from_market_limit_waits_and_fills_at_limit(self):
        r=self.run_case([self.pending],[(0,3000,3000.2),(1,3020,3020.2),(2,3014.8,3015),(3,3009.8,3010)])
        self.assertEqual(r['events'][0]['decision'],'PLACE_PENDING')
        self.assertEqual(r['pending_records'][0]['status'],'ACTIVATED')
        self.assertEqual([l['entry'] for l in r['legs']],[3020,3020])
        self.assertAlmostEqual(r['realized_pnl'],14.8)

    def test_buy_limit_uses_ask_to_enter_and_bid_to_exit(self):
        s=signal(entry=2980);s['parsed']['entry_kind']='LIMIT'
        r=self.run_case([s],[(0,3000,3000.2),(1,2979.9,2980.1),(2,2979.8,2980),(3,2990,2990.2)])
        self.assertEqual(r['legs'][0]['entry_at'],iso(BASE+2000))
        self.assertEqual([l['outcome'] for l in r['legs']],['TP','TP'])

    def test_range_endpoints_are_selected_before_results(self):
        s=deepcopy(self.pending);s['parsed']['entry_high']='3021'
        q=quotes([(0,3000,3000.2),(1,3020,3020.2),(2,3021,3021.2)])
        for endpoint,entry,at in [('near',3020,1000),('far',3021,2000)]:
            r=simulate([s],q,self.settings,self.facts,delay=0,pending_entry=endpoint)
            self.assertEqual(r['legs'][0]['entry'],entry)
            self.assertEqual(r['legs'][0]['entry_at'],iso(BASE+at))

    def test_expiry_precedes_touch_at_same_timestamp(self):
        r=self.run_case([self.pending],[(0,3000,3000.2),(5,3020,3020.2)],pending_ttl_seconds=5)
        self.assertEqual(r['pending_records'][0]['status'],'EXPIRED');self.assertFalse(r['legs'])

    def test_expiry_does_not_close_an_activated_trade(self):
        r=self.run_case([self.pending],[(0,3000,3000.2),(4,3020,3020.2),(6,3009.8,3010)],pending_ttl_seconds=5)
        self.assertEqual(r['pending_records'][0]['status'],'ACTIVATED')
        self.assertEqual([l['outcome'] for l in r['legs']],['TP','TP'])

    def test_provider_expiry_can_shorten_owner_timeout(self):
        s=deepcopy(self.pending);s['parsed']['expires_at']=iso(BASE+2000)
        r=self.run_case([s],[(0,3000,3000.2),(3,3020,3020.2)],pending_ttl_seconds=60)
        self.assertEqual(r['pending_records'][0]['finished_at'],iso(BASE+2000));self.assertFalse(r['legs'])

    def test_pending_pair_reserves_the_only_slot(self):
        r=self.run_case([self.pending,signal(1)],[(0,3000,3000.2),(1,3000,3000.2)])
        self.assertEqual(r['events'][1]['decision'],'PENDING_PAIR_RESERVED')
        self.assertEqual(r['pending_legs_at_cutoff'],2)

    def test_qualified_new_signal_cancels_unfilled_pair(self):
        r=self.run_case([self.pending,signal(1)],[(0,3000,3000.2),(1,3000,3000.2)],cancel_pending_on_new=True)
        self.assertEqual(r['pending_records'][0]['status'],'REPLACED_WHILE_UNFILLED')
        self.assertEqual(r['events'][1]['decision'],'ENTER');self.assertEqual(r['open_legs'],2)

    def test_rejected_or_expired_new_signal_cannot_cancel_old_pending(self):
        expired_market=signal(1);expired_market['parsed']['expires_at']=iso(BASE)
        for new in (signal(1,entry=3050),deepcopy(self.pending),expired_market):
            if new['parsed']['entry_kind']=='LIMIT':
                new['available_at']=iso(BASE+1000);new['parsed']['expires_at']=iso(BASE)
            r=self.run_case([self.pending,new],[(0,3000,3000.2),(1,3000,3000.2),(2,3020,3020.2)],cancel_pending_on_new=True)
            self.assertEqual(r['pending_records'][0]['status'],'ACTIVATED')
            self.assertEqual(len(r['pending_records']),1)

    def test_new_signal_never_closes_activated_pair(self):
        r=self.run_case([self.pending,signal(2,entry=3020)],[(0,3000,3000.2),(1,3020,3020.2),(2,3020,3020.2)],cancel_pending_on_new=True)
        self.assertEqual(r['events'][1]['decision'],'OPEN_PAIR');self.assertEqual(r['open_legs'],2)

    def test_only_matching_provider_cancellation_retires_pending(self):
        for key,status in [('synthetic:pending','PROVIDER_CANCELLED'),('wrong','ACTIVATED')]:
            r=self.run_case([self.pending],[(0,3000,3000.2),(1,3000,3000.2),(2,3020,3020.2)],
                cancellations=[{'cancel_key':key,'available_at':iso(BASE+1000)}])
            self.assertEqual(r['pending_records'][0]['status'],status)

    def test_touch_at_cancellation_time_is_conservatively_a_fill_first(self):
        r=self.run_case([self.pending],[(0,3000,3000.2),(1,3020,3020.2)],
            cancellations=[{'cancel_key':'synthetic:pending','available_at':iso(BASE+1000)}])
        self.assertEqual(r['pending_records'][0]['status'],'ACTIVATED');self.assertEqual(r['open_legs'],2)

    def test_cancellation_after_price_coverage_cannot_prove_no_fill(self):
        r=self.run_case([self.pending],[(0,3000,3000.2),(1,3000,3000.2)],
            cancellations=[{'cancel_key':'synthetic:pending','available_at':iso(BASE+3000)}])
        self.assertEqual(r['events'][-1]['decision'],'CANCEL_COVERAGE_UNKNOWN')
        self.assertEqual(r['pending_legs_at_cutoff'],2)

    def test_activation_gap_can_hit_stop_before_any_target(self):
        r=self.run_case([self.pending],[(0,3000,3000.2),(1,3035,3035.2),(2,3000,3000.2)])
        self.assertEqual([l['outcome'] for l in r['legs']],['SL','SL'])
        self.assertAlmostEqual(r['realized_pnl'],-30.6)

    def test_marketable_limit_is_not_silently_a_market_order(self):
        r=self.run_case([self.pending],[(0,3021,3021.2)])
        self.assertEqual(r['events'][0]['decision'],'P2_PENDING_ALREADY_MARKETABLE_OR_TOO_CLOSE')
        self.assertFalse(r['legs'])

    def test_pending_checks_combined_risk_and_margin(self):
        for reason,change in [('P2_DEMO_COMBINED_RISK_LIMIT','risk'),('P2_DEMO_COMBINED_MARGIN_LIMIT','margin')]:
            s=deepcopy(self.pending)
            if change=='risk':s['parsed']['stop_loss']='3060'
            else:s['margin_per_leg']=100
            r=self.run_case([s],[(0,3000,3000.2)])
            self.assertEqual(r['events'][0]['decision'],reason);self.assertFalse(r['pending_records'])
