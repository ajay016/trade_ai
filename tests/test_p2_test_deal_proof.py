import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4
from trading_app.p2.demo.test_deal_proof import register


class TestDealProofTests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.src=Path(temp.name)/str(uuid4());self.dst=Path(temp.name)/str(uuid4())
        for path in (self.src,self.dst):
            path.mkdir()
            (path/'binding.json').write_text(json.dumps(dict(account_id=path.name,identity_fingerprint='same-demo')))
            (path/'native.json').write_text(json.dumps(dict(scope='product_demo:'+path.name,binding='test',epoch=1,attempts={})))
        self.canceled=dict(status='CANCELED',order_ticket=42,position_id=None,deal_ticket=None,
            request=dict(entry_kind='LIMIT',client_key='c'),evidence=dict(status='CANCELED',client_key='c',
            history_verified=True,net_realized_usd='0'))
        self.closed=dict(status='CLOSED',order_ticket=43,position_id=44,request=dict(symbol='GOLD'),
            evidence=dict(history_verified=True,position_id=44,deal_tickets=[45,46]))

    def save(self,rows):
        path=self.src/'native.json';value=json.loads(path.read_text());value['attempts']=rows
        path.write_text(json.dumps(value))

    def test_verified_unfilled_cancellation_does_not_block_closed_trade_import(self):
        self.save(dict(canceled=self.canceled,closed=self.closed))
        self.assertEqual(register(self.src,self.dst,b'synthetic-test-secret-only'),2)
        self.assertEqual(register(self.src,self.dst,b'synthetic-test-secret-only'),2)

    def test_unknown_or_filled_cancellation_cannot_be_discarded(self):
        for change in ('unknown','position','deal','cashflow','wrong_client'):
            row=deepcopy(self.canceled)
            if change=='unknown':row['evidence']['history_verified']=False
            elif change=='position':row['position_id']=88
            elif change=='deal':row['evidence']['deal_tickets']=[88]
            elif change=='cashflow':row['evidence']['net_realized_usd']='1'
            else:row['evidence']['client_key']='other'
            self.save(dict(canceled=row,closed=self.closed))
            with self.assertRaises(ValueError):register(self.src,self.dst,b'synthetic-test-secret-only')
