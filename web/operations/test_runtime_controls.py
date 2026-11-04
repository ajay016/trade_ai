from datetime import timedelta
from uuid import uuid4
from io import StringIO
import json
from django.test import TestCase,override_settings
from django.core.exceptions import ValidationError,PermissionDenied
from django.core.management import call_command
from .test_native_authorization import NativeAuthorizationFixtures
from .models import AccountRuntimeControl,AccountLease,RuntimeControlEvent
from .runtime_controls import control,status
from .runtime_lease import renew


@override_settings(NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class RuntimeControlTests(NativeAuthorizationFixtures,TestCase):
    def command(self,action='stop',**kw):
        values=dict(actor=self.root,account_id=self.a.pk,action=action,request_id=uuid4(),reason='Synthetic control',source='cli')
        values.update(kw);return control(**values)

    def test_stop_fences_old_worker_without_changing_approval_or_risk(self):
        self.command();self.assertEqual(status(self.root,self.a.pk)['desired'],'stopped')
        with self.assertRaisesMessage(ValidationError,'RUNTIME_STOP_REQUESTED'):self.grant()
        self.approval.refresh_from_db();self.assertTrue(self.approval.enabled)
        self.assertEqual(self.approval.settings_digest,'b'*64)

    def test_duplicate_and_cross_account_request_id_reuse(self):
        rid=uuid4();first=self.command(request_id=rid)
        self.assertEqual(self.command(request_id=rid).pk,first.pk)
        with self.assertRaisesMessage(ValidationError,'RUNTIME_REQUEST_CHANGED'):
            self.command(request_id=rid,account_id=self.b.pk)
        self.assertEqual(RuntimeControlEvent.objects.count(),1)

    def test_start_needs_explicit_activation_and_approval_restart_fences(self):
        with override_settings(NATIVE_GRANTS_ENABLED=False):
            with self.assertRaises(ValidationError):self.command('start')
        self.approval.enabled=False;self.approval.save()
        with self.assertRaises(ValidationError):self.command('start')
        self.approval.enabled=True;self.approval.save()
        self.command('restart')
        self.assertEqual(status(self.root,self.a.pk)['desired'],'running')
        self.assertFalse(status(self.root,self.a.pk)['lease_active'])

    def test_customer_denied_and_cli_uses_same_audit_service(self):
        with self.assertRaises(PermissionDenied):self.command(actor=self.user)
        output=StringIO()
        call_command('product_account_runtime','stop',owner=self.root.username,account=str(self.a.pk),
            request_id=str(uuid4()),reason='CLI test',stdout=output)
        self.assertEqual(json.loads(output.getvalue())['desired'],'stopped')
        self.assertEqual(RuntimeControlEvent.objects.get().source,'cli')

    def test_web_scope_and_form_request(self):
        path=f'/controllers/accounts/{self.a.pk}/runtime/'
        self.client.force_login(self.user);self.assertEqual(self.client.get(path).status_code,403)
        self.client.force_login(self.root)
        response=self.client.post(path,dict(action='stop',request_id=str(uuid4()),reason='UI test'))
        self.assertEqual(response.status_code,302)
        self.assertEqual(RuntimeControlEvent.objects.get().source,'web')
        self.assertContains(self.client.get(path),'stopped')
