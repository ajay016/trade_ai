from datetime import timedelta
from uuid import uuid4
from io import StringIO
import hashlib,json
from django.test import TestCase,override_settings
from django.core.exceptions import PermissionDenied,ValidationError
from django.core.management import call_command
from .test_native_authorization import NativeAuthorizationFixtures
from .models import PlatformControl,ExecutionCommand,CloseAllGrant,AccountLease
from . import close_all


@override_settings(NATIVE_GRANTS_ENABLED=True)
class CloseAllTests(NativeAuthorizationFixtures,TestCase):
    def test_explicit_all_account_scope_includes_real_and_does_not_expand_old_demo_requests(self):
        from .models import BrokerEnrollment
        self.a.environment='live';self.a.save()
        BrokerEnrollment.objects.filter(account=self.a).update(code='LIVE_LOGIN_VERIFIED')
        batch,_=close_all.request(self.root,uuid4(),'All account closure',confirmed=True,include_real=True,at=self.now)
        self.assertEqual(batch.scope,'all_accounts')
        self.assertEqual(batch.commands.count(),2)
        job=self.claim()
        self.assertEqual(self.grant(job)['command_id'],job['command_id'])
        with self.assertRaisesMessage(ValidationError,'CLOSE_ALL_REQUEST_CHANGED'):
            close_all.request(self.root,batch.request_id,batch.reason,confirmed=True,include_real=False)

    def request(self):
        self.batch,_=close_all.request(self.root,uuid4(),'Emergency closure',confirmed=True,at=self.now)
        return self.batch
    def claim(self):
        return close_all.claim(self.a.pk,self.worker,3,at=self.now)
    def grant(self,job,**changes):
        request={'action':8,'order':123}
        digest=hashlib.sha256((json.dumps(request,sort_keys=True,separators=(',',':'))+'\n').encode()).hexdigest()
        values=dict(command_id=job['command_id'],effect_id=uuid4(),request_digest=digest,request=request,
            account_key='a'*64,settings_digest='b'*64,identity=self.a.identity_fingerprint,
            terminal_path=self.approval.terminal_path)
        values.update(changes)
        return close_all.grant(self.a.pk,self.worker,3,**values,at=self.now)
    def test_request_latches_entries_and_includes_disconnected_demo_accounts(self):
        batch=self.request();self.assertFalse(batch.simulated)
        self.assertTrue(PlatformControl.objects.get().entries_blocked)
        self.assertEqual(batch.commands.count(),2)
        self.assertTrue(all(c.state=='queued' for c in batch.commands.all()))
        duplicate,created=close_all.request(self.root,batch.request_id,batch.reason,confirmed=True)
        self.assertFalse(created);self.assertEqual(duplicate.pk,batch.pk)
        with self.assertRaises(ValidationError):close_all.request(self.root,batch.request_id,'Changed',confirmed=True)
        with self.assertRaises(ValidationError):self.request()
    def test_owner_confirmation_and_enabled_flag_required(self):
        with self.assertRaises(PermissionDenied):close_all.request(self.user,uuid4(),'x',confirmed=True)
        with self.assertRaises(ValidationError):close_all.request(self.root,uuid4(),'x')
        with override_settings(NATIVE_GRANTS_ENABLED=False):
            with self.assertRaises(ValidationError):self.request()
        self.assertFalse(ExecutionCommand.objects.exists())
    def test_live_accounts_excluded_and_epoch_fenced(self):
        self.b.environment='live';self.b.save();self.assertEqual(self.request().commands.count(),1)
        with self.assertRaises(ValidationError):close_all.claim(self.a.pk,self.worker,2,at=self.now)
        with self.assertRaises(ValidationError):close_all.claim(self.a.pk,uuid4(),3,at=self.now)
    def test_grant_is_bound_single_use_and_survives_lost_ack(self):
        self.request();job=self.claim();effect=uuid4();self.grant(job,effect_id=effect)
        self.assertTrue(self.claim()['ever_authorized'])
        with self.assertRaises(ValidationError):self.grant(job,effect_id=effect)
        with self.assertRaises(ValidationError):self.grant(job,account_key='d'*64)
        self.assertEqual(CloseAllGrant.objects.count(),1)
    def test_close_path_cannot_authorize_entry_or_modify(self):
        self.request();job=self.claim()
        for request in ({'action':1,'symbol':'XAUUSD','volume':.02},{'action':6,'position':123,'sl':4000}, {'action':8,'order':True}):
            with self.assertRaises(ValidationError):self.grant(job,request=request)
        with self.assertRaises(ValidationError):self.grant(job,request_digest='f'*64)
    def test_flat_ack_requires_fresh_zero_counts_and_matching_account(self):
        self.request();job=self.claim()
        data=dict(status='FLAT',positions=0,pending=0,unresolved=0,observed_at=self.now.isoformat())
        for change in (dict(positions=1),dict(unresolved=1),dict(pending=True),dict(observed_at=(self.now-timedelta(minutes=1)).isoformat())):
            with self.assertRaises(ValidationError):close_all.acknowledge(self.a.pk,self.worker,3,job['command_id'],dict(data,**change),at=self.now)
        close_all.acknowledge(self.a.pk,self.worker,3,job['command_id'],data,at=self.now)
        self.assertEqual(self.claim(),{'status':'EMPTY'})
        self.assertTrue(PlatformControl.objects.get().entries_blocked)
        self.assertEqual(ExecutionCommand.objects.get(pk=job['command_id']).state,'acknowledged')
    def test_expired_command_still_reports_unresolved_and_cannot_send(self):
        self.request();job=self.claim()
        from .models import CloseAllPlan
        CloseAllPlan.objects.update(expires_at=self.now)
        with self.assertRaises(ValidationError):self.grant(job)
        self.assertEqual(self.claim()['status'],'OWNER_CLOSE_ALL')
    def test_cli_status_is_readonly_and_same_service_request(self):
        out=StringIO();call_command('product_close_all','status',owner=self.root.username,stdout=out)
        self.assertEqual(out.getvalue().strip(),'[]')
        call_command('product_close_all','request',owner=self.root.username,request_id=str(uuid4()),
                     reason='CLI closure',confirm_all_demo_exposure=True,stdout=StringIO())
        self.assertEqual(ExecutionCommand.objects.count(),2)
