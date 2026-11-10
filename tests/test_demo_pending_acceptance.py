"""Acceptance predicates must distinguish broker proof from delivery/price hope."""
from copy import deepcopy
import importlib.util
from pathlib import Path
from unittest import TestCase

spec=importlib.util.spec_from_file_location('pending_acceptance',Path(__file__).resolve().parents[1]/'web/scripts/demo_pending_acceptance.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class PendingAcceptanceTests(TestCase):
    def snapshot(self):
        return dict(quote_status='FRESH_DEMO_QUOTE',pending=0,bid=4101,ask=4101.2,
            tick_size=.001,stops_distance=.1,freeze_distance=.2,
            position_details=[dict(identifier=i,type=0,price_open=4100.,sl=4080.,volume=.02) for i in (1,2)])

    def test_both_allocations_need_fresh_executable_room(self):
        s=self.snapshot();self.assertTrue(module.favorable_entry_stop(s))
        for changes in ({'quote_status':'STALE_QUOTE'},{'pending':1},{'bid':4100.201},
                        {'position_details':s['position_details'][:1]}):
            self.assertFalse(module.favorable_entry_stop(dict(s,**changes)))
        s['position_details'][1]['price_open']=4102
        self.assertFalse(module.favorable_entry_stop(s))

    def test_sell_uses_ask_and_freeze_distance(self):
        s=self.snapshot()
        for p in s['position_details']:p.update(type=1,price_open=4102)
        self.assertTrue(module.favorable_entry_stop(s))
        s['ask']=4101.9;self.assertFalse(module.favorable_entry_stop(s))

    def test_break_even_requires_same_remaining_broker_position_and_exact_stop(self):
        initial=self.snapshot();s=deepcopy(initial);s['position_details']=s['position_details'][1:]
        p=s['position_details'][0];p.update(price_open=4100.000000000001,sl=4100)
        self.assertTrue(module.entry_stop_confirmed(s,initial))
        for changes in ({'sl':4099.999},{'identifier':99},{'volume':.01},{'type':1}):
            changed=deepcopy(s);changed['position_details'][0].update(changes)
            self.assertFalse(module.entry_stop_confirmed(changed,initial))
        self.assertFalse(module.entry_stop_confirmed(initial,initial))

    def test_pending_signature_rejects_partial_unknown_and_filled_pairs(self):
        rows=[dict(status='PENDING',order_ticket=i,request={'client_key':str(i)}) for i in (1,2)]
        self.assertEqual(module.pending_signature(rows),[(1,'1'),(2,'2')])
        for changed in (rows[:1],[rows[0],dict(rows[1],status='FILLED')],
                        [rows[0],dict(rows[1],order_ticket=None)]):
            with self.assertRaises(RuntimeError):module.pending_signature(changed)


    def test_bounded_entry_stop_sequence_requires_broker_proof_and_always_cleans_up(self):
        from types import SimpleNamespace
        from unittest.mock import Mock,patch
        account=SimpleNamespace(pk='a',broker='fixture')
        for favorable in (True,False):
            for side in ('BUY','SELL'):
                state={'stage':'flat'};messages=[]
                initial=self.snapshot();initial['positions']=2
                if side=='SELL':
                    for p in initial['position_details']:p.update(type=1,price_open=4102)
                def snapshot(a):
                    s=deepcopy(initial)
                    if state['stage']=='flat':s.update(positions=0,position_details=[])
                    if state['stage']=='runner':
                        s['position_details']=s['position_details'][1:]
                        if favorable:s['position_details'][0]['sl']=s['position_details'][0]['price_open']
                    return s
                def send(mid,text,reply=None):
                    messages.append(text)
                    state['stage']='pair' if text.startswith('OPEN') else 'runner' if text.startswith('Close TP1') else 'flat'
                record=Mock()
                with patch.object(module,'favorable_entry_stop',return_value=favorable),patch.object(module.time,'monotonic',side_effect=[0,181]):
                    result=module.exercise_entry_stop(accounts=[account],send=send,attempts=lambda a:[{'status':'CLOSED'}]*2,
                        record=record,pump=Mock(),wait_for=lambda fn,seconds:self.assertTrue(fn()),mid=1,snapshot=snapshot,side=side)
                self.assertEqual(result,{'a':2})
                self.assertEqual('move SL to entry' in messages[1],favorable)
                self.assertEqual(messages[-1],'Close TP2 here')
                self.assertEqual(record.call_args_list[0].kwargs['brokers']['fixture'],'CONFIRMED' if favorable else 'NOT_CONFIRMED')
        send=Mock()
        with self.assertRaisesRegex(RuntimeError,'Expected one filled pair'):
            module.exercise_entry_stop(accounts=[account],send=send,attempts=Mock(),record=Mock(),pump=Mock(),wait_for=Mock(),
                mid=1,snapshot=lambda a:dict(positions=0,pending=0,position_details=[]),side='SELL')
        self.assertEqual(send.call_args.args,(101,'Close this here',1))

    def test_pending_reply_coverage_accepts_done_and_placed_but_not_rejections_or_duplicates(self):
        from demo_pending_reply_acceptance import verify_reply_loss
        for code in (10008,10009):
            f={'pending_'+str(i):dict(retcode=code,order=i,deal=0) for i in range(1,5)}
            f['cancel']=dict(retcode=10009,order=1)
            verify_reply_loss([f],1)
            for key,change in [('pending_1',{'retcode':10013}),('pending_1',{'deal':12}),
                               ('pending_2',{'order':1}),('cancel',{'order':9})]:
                bad=deepcopy(f);bad[key].update(change)
                with self.assertRaises(ValueError):verify_reply_loss([bad],1)
            with self.assertRaises(ValueError):verify_reply_loss([f],2)
