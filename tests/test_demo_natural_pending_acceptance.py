"""Assertions cannot label an unfilled/closed/wrong position as break-even proof."""
from copy import deepcopy
import importlib.util
from pathlib import Path
from unittest import TestCase
from types import SimpleNamespace as Bag

spec=importlib.util.spec_from_file_location('natural_pending',Path(__file__).resolve().parents[1]/'web/scripts/demo_natural_pending_acceptance.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class NaturalPendingTests(TestCase):
    def snapshot(self):
        return dict(quote_status='FRESH_DEMO_QUOTE',pending=0,bid=4100,ask=4100.2,
            tick_size=.001,stops_distance=.1,freeze_distance=.2,
            position_details=[dict(identifier=i,type=1,price_open=4101,sl=4121,volume=.02) for i in (1,2)])

    def test_eligibility_uses_fresh_executable_quote_and_both_allocations(self):
        s=self.snapshot();self.assertTrue(module.can_move_to_entry(s))
        for changes in ({'quote_status':'STALE_QUOTE'},{'pending':1},{'ask':4100.9},{'position_details':[]}):
            self.assertFalse(module.can_move_to_entry(dict(s,**changes)))
        s['position_details'][1]['price_open']=4099
        self.assertFalse(module.can_move_to_entry(s))

    def test_entry_stop_requires_exact_remaining_identity_volume_and_actual_fill(self):
        initial=self.snapshot();s=deepcopy(initial)
        for p in s['position_details']:p['sl']=p['price_open']
        self.assertTrue(module.all_entry_stops(s,initial))
        for field,value in (('sl',4100.999),('identifier',99),('volume',.01),('type',0)):
            bad=deepcopy(s);bad['position_details'][0][field]=value
            self.assertFalse(module.all_entry_stops(bad,initial))
        self.assertFalse(module.all_entry_stops(dict(s,position_details=[]),initial))
        self.assertFalse(module.all_entry_stops(dict(s,pending=1),initial))

    def test_surviving_tp2_can_move_after_tp1_broker_close(self):
        s=self.snapshot();s['position_details']=s['position_details'][1:]
        self.assertTrue(module.can_move_to_entry(s))
        s['position_details'][0]['sl']=4101
        self.assertTrue(module.all_entry_stops(s,self.snapshot()))

    def test_buy_and_sell_limits_preserve_twenty_five_ten_distances(self):
        from decimal import Decimal as D
        snapshots=[self.snapshot(),dict(self.snapshot(),bid=4099,ask=4102)]
        self.assertEqual(module.limit_levels(snapshots,'BUY'),tuple(map(D,('4098','4103','4108','4078'))))
        self.assertEqual(module.limit_levels(snapshots,'SELL'),tuple(map(D,('4103','4098','4093','4123'))))
        with self.assertRaises(ValueError):module.limit_levels(snapshots,'OTHER')

    def test_failed_cancel_delivery_still_attempts_exact_close_and_verifies_flat(self):
        accounts=[Bag(pk=1,broker='A'),Bag(pk=2,broker='B')]
        rows=[dict(status='PENDING',order_ticket=i) for i in (1,2)];sent=[]
        def send(mid,text,reply=None):
            sent.append((text,reply))
            if text=='CANCEL':raise RuntimeError('delivery unavailable')
            if text=='Close this here':
                for row in rows:row['status']='CANCELED'
        def disconnected(seconds):raise RuntimeError('outage not recovered')
        def wait(fn,seconds):self.assertTrue(fn())
        snap=dict(self.snapshot(),status='FRESH_DEMO_QUOTE',positions=0,position_details=[])
        with self.assertRaisesRegex(RuntimeError,'outage not recovered'):
            module.exercise_natural(accounts=accounts,send=send,attempts=lambda a:rows,
                record=lambda *a,**k:None,pump=lambda:None,wait_for=wait,mid=10,
                snapshot=lambda a:snap,disconnect=disconnected)
        self.assertEqual(sent[-2:],[('CANCEL',10),('Close this here',10)])
