"""Storage layout and injected no-send equivalence for the saved-sequence harness."""
from datetime import datetime,UTC,timedelta
from unittest import TestCase
import numpy as np
from replay_p2_channel_sequence import replay
from replay_p2_week_sequence import run

class SavedSequenceReplayTests(TestCase):
    def source(self):
        start=datetime(2026,10,20,14,tzinfo=UTC)
        rows=[]
        for mid,seconds,text,reply in [
            (1,0,'OPEN NEW GOLD SELLS',None),
            (2,4,'NEW TRADE IDEA\nXAUUSD SELL 3000\nTP 2996\nTP 2 2990\nSL @ 3018\nTrade accordingly and only trade with money you can afford to LOSE',None),
            (3,8,'Close this here',2)]:
            rows.append(dict(provider_id='fxtradingvision_vip',observation=dict(
                message_id=mid,published_at=(start+timedelta(seconds=seconds)).isoformat(),
                text=text,reply_to_message_id=reply)))
        ticks=np.zeros(251,dtype=[('time_msc','i8'),('bid','f8'),('ask','f8')])
        ticks['time_msc']=int(start.timestamp()*1000)+np.arange(251)*50
        ticks['bid']=3000.;ticks['ask']=3000.2
        return rows,ticks

    def test_structured_and_contiguous_columns_preserve_all_decisions(self):
        rows,ticks=self.source()
        original=replay(rows,ticks)
        columns=replay(rows,{k:np.ascontiguousarray(ticks[k]) for k in ticks.dtype.names})
        self.assertEqual(original,columns)
        self.assertEqual(original['simulated_allocations'],2)
        self.assertFalse(original['halted'])
        self.assertEqual(original['assumptions']['max_signal_age_seconds'],'300')
        self.assertEqual(original['assumptions']['max_processing_age_seconds'],'10')

    def test_injected_native_recheck_preserves_entries_and_detail_link(self):
        rows,ticks=self.source();result=run(rows,ticks,inject=True)
        self.assertEqual(result['injected_no_send_checks'],1)
        self.assertEqual(result['simulated_allocations'],2)
        self.assertFalse(result['halted'])
        self.assertEqual(result['decisions'][1]['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual(result['decisions'][-1]['open_positions'],0)
    def test_event_driven_bulk_replay_keeps_entry_details_and_close(self):
        rows,ticks=self.source()
        baseline=replay(rows,ticks)
        bulk=replay(rows,ticks,monitor_idle=False,monitor_events=True)
        fields=('outcome','opens','management_calls','open_positions','halted')
        self.assertEqual([{k:r[k] for k in fields} for r in baseline['decisions']],
                         [{k:r[k] for k in fields} for r in bulk['decisions']])

    def test_event_driven_bulk_still_polls_waiting_entry_exit(self):
        rows,ticks=self.source()
        rows[1]['observation'].update(text='Close this one at entry',reply_to_message_id=1)
        rows[2]['observation'].update(text='Just waiting',reply_to_message_id=None,
                                      published_at='2026-10-20T14:00:12+00:00')
        ticks['bid'][120:]=2999.6;ticks['ask'][120:]=2999.8
        bulk=replay(rows,ticks,monitor_idle=False,monitor_events=True)
        self.assertEqual(bulk['simulated_allocations'],2)
        self.assertEqual(bulk['decisions'][1]['open_positions'],2)
        self.assertEqual(bulk['decisions'][-1]['open_positions'],0,bulk['decisions'])
        self.assertFalse(bulk['halted'])

    def test_monitor_quote_reads_never_replay_already_consumed_ticks(self):
        rows,ticks=self.source()
        rows[1]['observation'].update(text='Close this one at entry',reply_to_message_id=1)
        rows[2]['observation'].update(text='Just waiting',reply_to_message_id=None,
                                      published_at='2026-10-20T14:00:12+00:00')
        result=replay(rows,ticks)
        self.assertGreater(result['consumed_ticks_skipped'],0)
        self.assertLessEqual(result['ticks_processed'],len(ticks))
        self.assertFalse(result['halted'])
