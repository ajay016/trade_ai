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
