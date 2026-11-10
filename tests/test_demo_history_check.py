from copy import deepcopy
from types import SimpleNamespace as Bag
from unittest import TestCase
from demo_history_check import audit, audit_pending


class HistoryAuditTests(TestCase):
    def setUp(self):
        self.attempts=[dict(status='CLOSED',order_ticket=10,evidence={'deal_tickets':[1,2]})]
        self.deals=[Bag(entry=0,magic=26091801,order=10,position_id=20,ticket=1,profit=0,commission=-.1,swap=0,fee=0),
                    Bag(entry=1,magic=26091801,order=11,position_id=20,ticket=2,profit=1,commission=-.1,swap=0,fee=0)]

    def test_exact_history_counts_and_net(self):
        self.assertEqual(audit(self.deals,self.attempts),dict(expected_entries=1,actual_entries=1,
                         duplicate_entries=0,broker_deals=2,net_usd='0.8'))

    def test_unrecorded_duplicate_entry_fails(self):
        extra=deepcopy(self.deals[0]);extra.order=99;extra.position_id=99;extra.ticket=99
        with self.assertRaisesRegex(ValueError,'entry count'):audit(self.deals+[extra],self.attempts)

    def test_missing_or_duplicate_closing_deal_fails(self):
        for deals in (self.deals[:1],self.deals+[self.deals[1]]):
            with self.assertRaisesRegex(ValueError,'deal history'):audit(deals,self.attempts)

    def test_unsettled_or_duplicate_attempt_fails(self):
        with self.assertRaisesRegex(ValueError,'Duplicate journal'):audit(self.deals,self.attempts*2)
        self.attempts[0]['status']='FILLED'
        with self.assertRaisesRegex(ValueError,'Closed acceptance'):audit(self.deals,self.attempts)

    def test_pending_history_exact_and_unfilled(self):
        self.attempts[0].update(status='CANCELED',evidence={'history_verified':True})
        orders=[Bag(ticket=10,magic=26091801)]
        self.assertEqual(audit_pending(orders,[],self.attempts)['duplicate_orders'],0)
        for rows in ([],orders*2,[Bag(ticket=99,magic=26091801)]):
            with self.assertRaises(ValueError):audit_pending(rows,[],self.attempts)
        with self.assertRaisesRegex(ValueError,'unexpectedly filled'):audit_pending(orders,self.deals,self.attempts)

    def test_partial_exit_history_has_multiple_closes_and_no_single_close_object(self):
        partial=deepcopy(self.deals[1]);partial.ticket=3;partial.profit=.5
        self.attempts[0]['evidence'].update(close=None,deal_tickets=[1,2,3])
        result=audit(self.deals+[partial],self.attempts)
        self.assertEqual(result['broker_deals'],3)
        self.assertEqual(result['duplicate_entries'],0)
        with self.assertRaisesRegex(ValueError,'deal history'):
            audit(self.deals,self.attempts)
