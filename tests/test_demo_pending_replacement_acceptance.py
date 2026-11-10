"""Acceptance runner must prove both tickets and exact reply ownership."""
from pathlib import Path
import importlib.util
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

folder=Path(__file__).resolve().parents[1]/'web/scripts'
with patch.object(sys,'path',[str(folder),*sys.path]):
    spec=importlib.util.spec_from_file_location('replacement_acceptance',folder/'demo_pending_replacement_acceptance.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class ReplacementAcceptanceTests(TestCase):
    def exercise(self,wrong_target=False,filled=False):
        accounts=[SimpleNamespace(pk=k,broker=k) for k in ('one','two')]
        rows={k:[] for k in ('one','two')};sent=[];notes=[]
        def send(mid,text,reply=None):
            sent.append((mid,text,reply))
            for key,items in rows.items():
                if mid==1 or mid==2:
                    if mid==2:
                        for r in items:r['status']='CANCELED'
                    for i in range(2):items.append(dict(status='PENDING',order_ticket=mid*10+i,request={'client_key':f'{key}:{mid}:{i}'}))
                elif (mid==3 and wrong_target) or mid==4 or mid>=100:
                    for r in items:r['status']='CANCELED'
            if mid==2 and filled:rows['one'][-1]['status']='FILLED'
        def snapshot(a):
            return dict(status='FRESH_DEMO_QUOTE',positions=0,pending=sum(r['status']=='PENDING' for r in rows[a.pk]),ask=4100)
        def wait_for(predicate,seconds):
            if not predicate():raise RuntimeError('Test condition unproven')
        result=module.exercise_replacement(accounts=accounts,send=send,attempts=lambda a:rows[a.pk],
            record=lambda name,**kw:notes.append((name,kw)),wait_for=wait_for,mid=1,snapshot=snapshot)
        return result,sent,notes

    def test_verifies_replacement_and_old_reference_then_cleans_both(self):
        result,sent,notes=self.exercise()
        self.assertEqual(result,{'one':4,'two':4})
        self.assertEqual(len(notes),4)
        self.assertEqual([r[2] for r in sent],[None,1,1,2])
        self.assertFalse(any('OPEN NEW' in r[1] for r in sent))

    def test_rejects_wrong_reference_mutation(self):
        with self.assertRaises(RuntimeError):self.exercise(wrong_target=True)

    def test_rejects_fill_instead_of_claiming_pending_replacement(self):
        with self.assertRaises(RuntimeError):self.exercise(filled=True)
