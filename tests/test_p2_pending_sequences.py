"""Pending-to-filled controller streams; no real broker access."""
from datetime import datetime,UTC,timedelta
from unittest import TestCase
from unittest.mock import patch
import numpy as np
from replay_p2_channel_sequence import replay

class PendingSequenceTests(TestCase):
    def test_limit_becomes_marketable_before_first_send_then_next_open_executes(self):
        from trading_app.p2.demo import engine
        original=engine.plans;count=[0]
        def moving(signal,snapshot,settings,now):
            if signal.get('entry_kind')=='LIMIT':
                count[0]+=1
                if count[0]==2:
                    snapshot=dict(snapshot,bid='2999.7',ask='2999.9')
            return original(signal,snapshot,settings,now)
        with patch.object(engine,'plans',side_effect=moving):
            r=self.stream([(1,0,self.idea(),None),(2,5,'OPEN GOLD SELLS',None)],fill=False)
        self.assertFalse(r['halted'])
        self.assertEqual(r['pending_events'],[])
        self.assertEqual(r['decisions'][0]['opens'],0)
        self.assertEqual(r['decisions'][1]['opens'],2,r['decisions'])

    def test_limit_becomes_marketable_before_second_send_preserves_first_then_expires(self):
        from trading_app.p2.demo import engine
        original=engine.plans;count=[0]
        def moving(signal,snapshot,settings,now):
            if signal.get('entry_kind')=='LIMIT':
                count[0]+=1
                if count[0]==3:
                    snapshot=dict(snapshot,bid='2999.7',ask='2999.9')
            return original(signal,snapshot,settings,now)
        with patch.object(engine,'plans',side_effect=moving):
            r=self.stream([(1,0,self.idea(),None),(2,5,'Keep buys open',1),
                           (3,3610,'OPEN GOLD SELLS',None)],fill=False,duration=3611)
        self.assertFalse(r['halted'],r['decisions'])
        self.assertEqual([x['event'] for x in r['pending_events']],['PLACED','EXPIRED'])
        self.assertEqual(r['decisions'][0]['opens'],1)
        self.assertEqual(r['decisions'][-1]['opens'],2,r['decisions'])

    def stream(self, events, *, fill=True, duration=20, fill_second=2):
        start=datetime(2026,10,12,tzinfo=UTC)
        rows=[dict(provider_id='fxtradingvision_vip',observation=dict(message_id=mid,
              published_at=(start+timedelta(seconds=at)).isoformat(),text=text,
              reply_to_message_id=reply)) for mid,at,text,reply in events]
        ticks=np.zeros(duration*10+1,dtype=[('time_msc','i8'),('bid','f8'),('ask','f8')])
        ticks['time_msc']=int(start.timestamp()*1000)+np.arange(len(ticks))*100
        ticks['bid']=3001.;ticks['ask']=3001.2
        if fill:
            i=fill_second*10
            ticks['bid'][i:i+10]=2999.7;ticks['ask'][i:i+10]=2999.9
            ticks['bid'][i+10:]=3002.;ticks['ask'][i+10:]=3002.2
        return replay(rows,ticks,pending=True,monitor_idle=False,monitor_events=True,diagnostics=True)

    def idea(self):
        return 'NEW TRADE IDEA\nXAUUSD BUY LIMIT 3000\nTP 3005\nTP 2 3010\nSL @ 2982\nTrade accordingly and only trade with money you can afford to LOSE'

    def test_pending_fill_tp1_entry_stop_tp2_then_next_open(self):
        r=self.stream([(1,0,self.idea(),None),(2,4,'Close tp 1 here\nMove SL to breakeven',1),
                       (3,8,'Close tp 2 here',1),(4,10,'OPEN GOLD SELLS',None)])
        self.assertEqual([x['event'] for x in r['pending_events']],['PLACED','PLACED','FILLED','FILLED'])
        self.assertEqual(r['decisions'][1]['open_positions'],1,r['decisions'])
        self.assertEqual(r['decisions'][2]['open_positions'],0)
        self.assertEqual(r['decisions'][3]['open_positions'],2)
        self.assertFalse(r['halted'])

    def test_unfilled_pending_never_receives_position_management(self):
        r=self.stream([(1,0,self.idea(),None),(2,4,'Close tp 1 here',1)],fill=False)
        self.assertEqual(r['decisions'][1]['management_calls'],0)
        self.assertFalse(r['halted'])

    def test_pending_expiry_does_not_fill_on_later_cross(self):
        r=self.stream([(1,0,self.idea(),None),(2,3610,'Close tp 2 here',1)],fill=True,duration=3611,fill_second=3605)
        self.assertEqual([x['event'] for x in r['pending_events']],['PLACED','PLACED','EXPIRED','EXPIRED'])
        self.assertFalse(r['halted'])

    def test_wrong_reply_cannot_close_filled_pending_pair(self):
        r=self.stream([(1,0,self.idea(),None),(2,4,'Close this here',999)])
        self.assertEqual(r['decisions'][1]['management_calls'],0)
        self.assertEqual(r['decisions'][1]['open_positions'],2)
        self.assertFalse(r['halted'])

    def test_pending_fill_overlap_amend_and_close_correct_group(self):
        r=self.stream([(1,0,self.idea(),None),(2,4,'OPEN GOLD SELLS',None),
                       (3,6,'Move TP2 to 3012',1),(4,8,'Move SL to entry',1),
                       (5,10,'Close this here',1),(6,12,'Close this here',2)])
        self.assertEqual(r['decisions'][1]['open_positions'],4)
        self.assertEqual(r['decisions'][2]['management_calls'],1)
        self.assertEqual(r['decisions'][3]['management_calls'],2)
        self.assertEqual(r['decisions'][4]['open_positions'],2)
        self.assertEqual(r['decisions'][5]['open_positions'],0)
        self.assertFalse(r['halted'])

    def test_cancel_pending_before_activation_and_next_signal(self):
        r=self.stream([(1,0,self.idea(),None),(2,1,'CANCEL',1),(3,4,'OPEN GOLD SELLS',None)])
        self.assertEqual([x['event'] for x in r['pending_events']],['PLACED','PLACED','CANCELED','CANCELED'])
        self.assertEqual(r['decisions'][2]['open_positions'],2)
        self.assertFalse(r['halted'])

    def test_duplicate_pending_message_does_not_place_again(self):
        r=self.stream([(1,0,self.idea(),None),(1,0,self.idea(),None),
                       (2,4,'Close this here',1)])
        self.assertEqual(r['simulated_allocations'],2)
        self.assertEqual([x['event'] for x in r['pending_events']],['PLACED','PLACED','FILLED','FILLED'])
        self.assertEqual(r['decisions'][-1]['open_positions'],0)
        self.assertFalse(r['halted'])
