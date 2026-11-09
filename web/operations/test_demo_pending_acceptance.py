from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as Bag
from unittest.mock import Mock,patch
from django.test import SimpleTestCase

spec=importlib.util.spec_from_file_location('pending_runner',Path(__file__).resolve().parents[1]/'scripts/demo_pending_acceptance.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)


class DemoPendingRunnerTests(SimpleTestCase):
    def exercise(self,wrong_cancel=False):
        accounts=[Bag(pk='a',broker='first'),Bag(pk='b',broker='second')]
        rows={a.pk:[] for a in accounts};epochs={a.pk:1 for a in accounts}
        positions={a.pk:[] for a in accounts};children={};sent=[];records=[]
        def child(key):
            result=Mock();result.poll.return_value=None
            def terminate():epochs[key]+=1;children[key]=child(key)
            result.terminate.side_effect=terminate
            return result
        for a in accounts:children[a.pk]=child(a.pk)
        def send(mid,text,reply=None):
            sent.append((mid,text,reply))
            for a in accounts:
                if mid==100:
                    rows[a.pk]=[dict(status='PENDING',order_ticket=i,request={'client_key':str(i)}) for i in (1,2)]
                elif mid==101 and wrong_cancel:rows[a.pk][0]['status']='CANCELED'
                elif text=='CANCEL' and reply==100:
                    for r in rows[a.pk][:2]:r['status']='CANCELED'
                elif mid==103:
                    rows[a.pk]+=[dict(status='FILLED',order_ticket=i,request={'client_key':str(i)}) for i in (3,4)]
                    positions[a.pk]=[dict(identifier=i,type=0,volume=.02,price_open=4100.,sl=4080.) for i in (3,4)]
                elif mid==104:
                    rows[a.pk][2]['status']='CLOSED';positions[a.pk]=positions[a.pk][1:]
                    if 'move SL' in text:positions[a.pk][0]['sl']=4100.
                elif mid==105 or (text=='Close this here' and reply==103):
                    for r in rows[a.pk][2:]:r['status']='CLOSED'
                    positions[a.pk]=[]
        def snapshot(a):
            pending=sum(r['status']=='PENDING' for r in rows[a.pk])
            return dict(status='ACCOUNT_NOT_FLAT' if pending or positions[a.pk] else 'FRESH_DEMO_QUOTE',
                quote_status='FRESH_DEMO_QUOTE',pending=pending,positions=len(positions[a.pk]),
                position_details=deepcopy(positions[a.pk]),tick_size=.001,stops_distance=.1,freeze_distance=0,
                bid=4102.,ask=4102.2)
        def wait_for(fn,seconds):
            if not fn():raise RuntimeError('fixture stage not satisfied')
        def read(path,*args,**kwargs):
            key=path.parent.name
            return json.dumps(dict(state='RUNNING',epoch=epochs[key],account_id=key))
        self.sent=sent;self.records=records
        with patch('operations.models.AccountLease.objects') as leases,patch.object(runner.Path,'read_text',read):
            leases.get.side_effect=lambda pk:Bag(epoch=epochs[pk])
            leases.filter.return_value.exists.return_value=True
            result=runner.exercise_pending(accounts=accounts,send=send,attempts=lambda a:rows[a.pk],
                record=lambda stage,**kw:records.append((stage,kw)),pump=lambda:None,wait_for=wait_for,
                supervisor=Bag(children=children),mid=100,snapshot=snapshot)
        return result,rows,epochs

    def test_complete_runner_requires_pending_identity_recovery_and_closure(self):
        result,rows,epochs=self.exercise()
        self.assertEqual(result,{'a':4,'b':4});self.assertEqual(epochs,{'a':2,'b':2})
        self.assertTrue(all([r['status'] for r in values]==['CANCELED','CANCELED','CLOSED','CLOSED'] for values in rows.values()))
        proof=next(value for stage,value in self.records if stage=='broker break-even evidence')
        self.assertEqual(proof['brokers'],{'first':'CONFIRMED','second':'CONFIRMED'})
        self.assertEqual(len(self.sent),6)

    def test_wrong_target_failure_attempts_only_test_owned_cleanup(self):
        with self.assertRaisesRegex(RuntimeError,'Expected two verified'):self.exercise(wrong_cancel=True)
        self.assertEqual(self.sent[-2:],[(200,'CANCEL',100),(201,'Close this here',100)])
