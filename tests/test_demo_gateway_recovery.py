"""No broker calls: exact account, epoch and post-outage heartbeat proofs."""
from datetime import datetime,timezone,timedelta
import importlib.util
from pathlib import Path
from unittest import TestCase

spec=importlib.util.spec_from_file_location('gateway_recovery',Path(__file__).resolve().parents[1]/'web/scripts/demo_gateway_recovery.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class GatewayRecoveryProof(TestCase):
    def test_readiness_rejects_stale_future_wrong_epoch_or_account_reports(self):
        now=datetime(2026,11,10,tzinfo=timezone.utc);restored=now-timedelta(seconds=10)
        good=dict(account_id='a',state='RUNNING',epoch=2,heartbeat_at=now.isoformat(),last_error=None)
        self.assertTrue(module.ready_report(good,'a',restored,now,2))
        for change in ({'account_id':'b'},{'epoch':1},{'epoch':True},{'state':'FAILED'},
                {'last_error':'PRODUCT_GRANT_UNAVAILABLE'},
                {'heartbeat_at':(restored-timedelta(seconds=1)).isoformat()},
                {'heartbeat_at':(now+timedelta(seconds=1)).isoformat()},
                {'heartbeat_at':'bad'},{'heartbeat_at':now.replace(tzinfo=None).isoformat()}):
            with self.subTest(change=change):
                self.assertFalse(module.ready_report({**good,**change},'a',restored,now,2))
        self.assertFalse(module.ready_report({},'a',restored,now,2))
        self.assertFalse(module.ready_report(good,'a',now-timedelta(seconds=100),now+timedelta(seconds=46),2))

    def test_extended_outage_requires_explicit_no_order_setup(self):
        for n in (90,180):
            self.assertEqual(module.validate_outage(n,True),n)
            with self.assertRaises(ValueError):module.validate_outage(n,False)
        for n in (-1,181,True,'90'):
            with self.assertRaises(ValueError):module.validate_outage(n,True)
        self.assertEqual(module.validate_outage(0,False),0)

    def test_no_order_claim_requires_unchanged_native_and_gateway_evidence(self):
        before={'a':set(),'b':set()};flat=[dict(positions=0,pending=0)]*2
        self.assertEqual(module.no_order_proof(before,before,(0,0),(0,0),flat)['orders_sent'],0)
        cases=[({'a':{'new'},'b':set()},(0,0),flat),
               (before,(1,0),flat),(before,(0,1),flat),(before,(0,0),[]),
               (before,(0,0),[dict(positions=1,pending=0)]),
               (before,(0,0),[dict(positions=None,pending=0)])]
        for after,counts,exposure in cases:
            with self.assertRaises(RuntimeError):module.no_order_proof(before,after,(0,0),counts,exposure)
