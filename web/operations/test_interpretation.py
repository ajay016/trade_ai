from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
import threading
from unittest.mock import patch
from django.core.exceptions import ValidationError,PermissionDenied
from django.core.management import call_command
from django.db import connections
from django.test import TestCase,TransactionTestCase,override_settings
from django.utils import timezone
from .test_signal_inbox import Fixtures,message
from .signal_inbox import ingest,route,replay_once
from .interpretation import bind,process_once,retry,probe,tick
from .models import AccountInterpretation,InterpretationResult,SignalDelivery,InterpretationAttempt


def contract(side='BUY'):
    tp,tp2,sl=('3010','3020','2990') if side=='BUY' else ('2990','2980','3010')
    return f'NEW TRADE IDEA\nXAUUSD {side} 3000\nTP {tp}\nTP 2 {tp2}\nSL @ {sl}\nTrade accordingly and only trade with money you can afford to LOSE.'


class BoundFixtures(Fixtures):
    def setUp(self):
        super().setUp();bind(self.root,'replay','fxtradingvision_vip',-100123)

    def add(self,n,text,reply=None,kind='new'):
        ingest(self.root,'replay',message(n,kind,text,reply))

    def step(self,account=None):return process_once(self.root,(account or self.a).pk,'replay')

    def result(self,number,account=None):
        return InterpretationResult.objects.get(interpretation__account=account or self.a,
            delivery__envelope__provider_message_id=number).result


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class InterpretationTests(BoundFixtures,TestCase):
    def test_real_interpreter_full_sequence_and_wrong_reference(self):
        rows=[(1,'OPEN GOLD BUYS',None),(2,contract(),1),(3,'OPEN EXTRA GOLD SELLS',None),
              (4,contract('SELL'),3),(5,'Close TP1 here',2),(6,'Move SL to entry',2),
              (7,'Move SL to 3011',4),(8,'Close TP2 here',4),(9,'Close TP2 here',999)]
        for n,text,reply in rows:self.add(n,text,reply)
        for n,_,_ in rows:
            result=self.step();self.assertEqual(result['sequence'],n);self.assertEqual(result['orders_sent'],0)
        self.assertEqual(self.result(1)['links'][0]['operation']['action'],'PRECURSOR')
        self.assertEqual(self.result(3)['links'][0]['operation']['action'],'ADD')
        for n,target in [(5,'2'),(6,'2'),(7,'4'),(8,'4')]:
            self.assertEqual(self.result(n)['links'][0]['targets'],[target])
        self.assertEqual(self.result(9)['links'][0]['targets'],[])
        self.assertEqual(self.step()['status'],'NO_INTERPRETATION_DUE')
        self.assertEqual(self.step(self.b)['sequence'],1)
        self.assertEqual(InterpretationResult.objects.filter(interpretation__account=self.b).count(),1)
        self.assertFalse(any(r.result['execution_eligible'] for r in InterpretationResult.objects.all()))

    def test_new_account_does_not_inherit_another_accounts_context(self):
        route(self.root,'replay',self.b.pk,False)
        self.add(1,contract());self.step()
        route(self.root,'replay',self.b.pk,True)
        self.add(2,'Close TP2 here',1);self.step();self.step(self.b)
        self.assertEqual(self.result(2)['links'][0]['targets'],['1'])
        self.assertEqual(self.result(2,self.b)['links'][0]['targets'],[])

    def test_receipts_do_not_suppress_interpretation_and_binding_is_immutable(self):
        self.add(1,contract());replay_once(self.root,self.a.pk,'replay')
        self.assertEqual(self.step()['sequence'],1)
        self.assertEqual(self.step()['status'],'NO_INTERPRETATION_DUE')
        with self.assertRaises(ValidationError):bind(self.root,'replay','fxtradingvision_vip',-999)
        with self.assertRaises(PermissionDenied):process_once(self.auser,self.a.pk,'replay')

    def test_deleted_and_revised_source_does_not_retarget_other_idea(self):
        self.add(1,contract());self.add(2,contract('SELL'));self.add(1,'',kind='delete')
        self.add(3,'Close TP2 here',1)
        for _ in range(4):self.step()
        self.assertEqual(self.result(3)['links'][0]['targets'],[])
        state=AccountInterpretation.objects.get(account=self.a)
        self.assertNotIn('1',state.context['ideas']);self.assertIn('2',state.context['ideas'])
        # Original imported evidence remains intact; no rewriting of old receipts.
        self.assertEqual(SignalDelivery.objects.filter(account=self.a,envelope__kind='new').first().envelope.text,contract())

    def test_timeout_retry_backoff_and_other_account_continues(self):
        self.add(1,contract());now=timezone.now()
        with patch('operations.interpretation.probe',return_value={'error':'INTERPRETER_TIMEOUT'}):
            self.assertEqual(process_once(self.root,self.a.pk,'replay',at=now)['status'],'INTERPRETER_TIMEOUT')
        self.assertEqual(self.step()['status'],'INTERPRETER_BACKOFF')
        self.assertEqual(self.step(self.b)['sequence'],1)
        retry(self.root,self.a.pk,'replay');self.assertEqual(self.step()['sequence'],1)
        self.assertEqual(InterpretationResult.objects.filter(interpretation__account=self.a).count(),1)
        self.assertEqual(list(InterpretationAttempt.objects.filter(interpretation__account=self.a).order_by('pk').values_list('code',flat=True)),
                         ['INTERPRETER_TIMEOUT','RETRY_REQUESTED','INTERPRETATION_RECORDED'])

    def test_fair_tick_backs_off_failed_account_and_does_not_drop_queued_route(self):
        self.add(1,contract());self.add(2,'Close TP1 here',1)
        with patch('operations.interpretation.probe',return_value={'error':'INTERPRETER_TIMEOUT'}):
            failed=tick(self.root,'replay')
        next_tick=tick(self.root,'replay')
        self.assertNotEqual(failed['account'],next_tick['account'])
        self.assertEqual(next_tick['result']['sequence'],1)
        route(self.root,'replay',next_tick['account'],False)
        self.assertEqual(tick(self.root,'replay')['result']['sequence'],2)
        self.assertEqual(tick(self.root,'replay')['status'],'NO_INTERPRETATION_DUE_OR_BUSY')

    def test_repeat_failures_require_review_without_advancing(self):
        self.add(1,contract());now=timezone.now()
        with patch('operations.interpretation.probe',return_value={'error':'INTERPRETER_FAILED'}):
            for offset in (0,61,122):process_once(self.root,self.a.pk,'replay',at=now+timedelta(seconds=offset))
        self.assertEqual(self.step()['status'],'INTERPRETER_REVIEW_REQUIRED')
        self.assertEqual(AccountInterpretation.objects.get(account=self.a).sequence,0)
        self.assertEqual(InterpretationAttempt.objects.count(),3)

    def test_edited_contract_keeps_revisions_and_blocks_wrong_target(self):
        self.add(1,contract());self.step();self.add(1,contract('SELL'),kind='edit');self.step()
        self.add(2,'Close TP2 here',1);self.step()
        self.assertEqual(self.result(2)['links'][0]['targets'],[])
        self.assertEqual(InterpretationResult.objects.count(),3)

    def test_invalid_child_scope_and_version_change_never_advance(self):
        self.add(1,contract())
        def wrong(payload):
            result=probe(payload);result['scope']['account']=str(self.b.pk);return result
        with patch('operations.interpretation.probe',side_effect=wrong):
            self.assertEqual(self.step()['status'],'INTERPRETER_RESULT_INVALID')
        self.assertEqual(AccountInterpretation.objects.get(account=self.a).sequence,0)
        with self.assertRaises(ValidationError):retry(self.root,self.a.pk,'replay')
        self.step(self.b);state=AccountInterpretation.objects.get(account=self.b)
        state.grammar='unreviewed-version';state.save();self.add(2,'Close TP1 here',1)
        self.assertEqual(self.step(self.b)['status'],'INTERPRETER_VERSION_CHANGED')
        self.assertEqual(InterpretationResult.objects.count(),1)

    def test_result_insert_failure_rolls_back_checkpoint_and_retries_once(self):
        self.add(1,contract())
        with patch('operations.interpretation.InterpretationResult.objects.create',side_effect=RuntimeError('crash')):
            with self.assertRaises(RuntimeError):self.step()
        self.assertEqual(InterpretationResult.objects.count(),0)
        self.assertEqual(self.step()['sequence'],1)
        self.assertEqual(self.step()['status'],'NO_INTERPRETATION_DUE')

    def test_cli_ui_permission_mfa_and_csrf(self):
        self.add(1,contract());out=StringIO()
        call_command('product_interpretation','step',owner='owner',stream='replay',account=str(self.a.pk),stdout=out)
        self.assertIn('INTERPRETATION_RECORDED',out.getvalue())
        self.client.force_login(self.root)
        self.assertContains(self.client.get('/controllers/message-inbox/'),'NEW_IDEA_NOT_ORDER')
        with override_settings(REQUIRE_ROOT_MFA=True):
            self.assertEqual(self.client.post('/controllers/message-inbox/',{'action':'interpret'}).status_code,302)
        self.client.force_login(self.auser)
        self.assertEqual(self.client.post('/controllers/message-inbox/',{'action':'interpret'}).status_code,403)
        from django.test import Client
        client=Client(enforce_csrf_checks=True);client.force_login(self.root)
        self.assertEqual(client.post('/controllers/message-inbox/',{'action':'interpret'}).status_code,403)


class InterpretationConcurrencyTests(BoundFixtures,TransactionTestCase):
    def test_two_workers_same_account_only_one_result(self):
        self.add(1,contract());entered=threading.Event();release=threading.Event()
        original=probe
        def slow(payload):
            entered.set();release.wait(10);return original(payload)
        def first():
            try:return self.step()
            finally:connections.close_all()
        with patch('operations.interpretation.probe',side_effect=slow),ThreadPoolExecutor(max_workers=1) as pool:
            job=pool.submit(first);self.assertTrue(entered.wait(10))
            try:self.assertEqual(self.step()['status'],'INTERPRETER_BUSY')
            finally:release.set()
            self.assertEqual(job.result(timeout=25)['sequence'],1)
        self.assertEqual(InterpretationResult.objects.count(),1)
