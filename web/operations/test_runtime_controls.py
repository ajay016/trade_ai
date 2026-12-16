from datetime import timedelta
from uuid import uuid4
from io import StringIO
import json
from django.test import TestCase,override_settings
from django.utils import timezone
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

    def test_verified_real_customer_can_resume_while_partner_api_is_down(self):
        from unittest.mock import patch
        from trading.exness_report import ReportUnavailable
        self.a.environment = 'live'
        self.a.partner_status = 'verified'
        self.a.save(update_fields=['environment', 'partner_status'])
        with patch('trading.exness_report.lookup', side_effect=ReportUnavailable) as lookup:
            self.command('resume', actor=self.user, own_account=True)
            self.assertEqual(AccountRuntimeControl.objects.get(pk=self.a.pk).desired, 'running')
            lookup.assert_not_called()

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

    def test_customer_resume_is_own_account_only_and_idempotent(self):
        rid=uuid4()
        first=self.command('resume',actor=self.user,own_account=True,request_id=rid)
        again=self.command('resume',actor=self.user,own_account=True,request_id=rid)
        self.assertEqual(first.pk,again.pk)
        self.assertEqual(RuntimeControlEvent.objects.count(),1)
        self.assertFalse(AccountLease.objects.filter(account=self.a,expires_at__gt=timezone.now()).exists())
        self.b.owner=self.root;self.b.save()
        with self.assertRaises(PermissionDenied):
            self.command('resume',actor=self.user,own_account=True,account_id=self.b.pk)

    def test_card_service_queues_recovery_without_synchronous_broker_calls(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from .automation import resume_automation
        from .models import AccountProcess
        AccountProcess.objects.create(account=self.a,host=self.approval.slot.host,supervisor=uuid4(),state='BLOCKED',revision=0)
        preset=SimpleNamespace(template=SimpleNamespace(host=self.approval.slot.host),actor=self.root)
        with override_settings(WORKER_GATEWAY_ENABLED=True),patch('operations.automation.preset_for',return_value=preset),patch('operations.automation.ensure_host') as host,patch('operations.managed_host.observed',return_value={'account_resume_supported':True}),patch('operations.automation.config.reconcile') as broker:
            message=resume_automation(self.user,self.a.pk,uuid4())
            self.assertIn('Resume requested',message);host.assert_called_once();broker.assert_not_called()
            self.assertIn('already requested',resume_automation(self.user,self.a.pk,uuid4()))
        self.assertEqual(RuntimeControlEvent.objects.get().action,'resume')

    @override_settings(WORKER_GATEWAY_ENABLED=True)
    def test_paired_resume_uses_authenticated_host_instead_of_local_supervisor_files(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from worker_gateway.models import Worker,HostConnection
        from .automation import resume_automation
        host=self.approval.slot.host
        agent=Worker.objects.create(label='paired')
        HostConnection.objects.create(host=host,worker=agent)
        preset=SimpleNamespace(template=SimpleNamespace(host=host),actor=self.root)
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now)
        with patch('operations.automation.preset_for',return_value=preset), \
                patch('operations.managed_host.observed') as local:
            agent.active=False
            agent.save()
            with self.assertRaisesMessage(ValidationError,'Recovery is temporarily unavailable'):
                resume_automation(self.user,self.a.pk,uuid4())
            agent.active=True
            agent.save()
            self.assertIn('Resume requested',resume_automation(self.user,self.a.pk,uuid4()))
            self.assertIn('already requested',resume_automation(self.user,self.a.pk,uuid4()))
            local.assert_not_called()
        self.assertEqual(RuntimeControlEvent.objects.get().action,'resume')

    def test_resume_remains_pending_until_host_observes_new_revision(self):
        from .account_activity import activities
        from .models import AccountProcess
        process=AccountProcess.objects.create(account=self.a,host=self.approval.slot.host,supervisor=uuid4(),
                                              state='BLOCKED',revision=0)
        event=self.command('resume',actor=self.user,own_account=True)
        def snapshot():
            return activities([self.a],include_access=False)[str(self.a.pk)]
        self.assertTrue(snapshot()['resume_pending'])
        process.revision=event.revision
        process.save(update_fields=['revision'])
        self.assertFalse(snapshot()['resume_pending'])
        self.assertEqual(snapshot()['state'],'Needs attention')

    def test_customer_resume_still_requires_subscription(self):
        self.sub.trial_end=self.now;self.sub.save()
        with self.assertRaisesMessage(ValidationError,'SUBSCRIPTION_REQUIRED'):
            self.command('resume',actor=self.user,own_account=True)

    def test_root_can_recover_expired_customer_worker_for_position_management(self):
        self.sub.trial_end=self.now;self.sub.save()
        self.command('restart')
        self.assertEqual(AccountRuntimeControl.objects.get(account=self.a).desired,'running')
        from .entry_access import subscription_access
        self.assertFalse(subscription_access(self.a)['eligible'])

    def test_root_cannot_activate_second_trial_account_but_can_recover_existing(self):
        AccountRuntimeControl.objects.filter(account=self.a).update(desired='stopped')
        AccountRuntimeControl.objects.update_or_create(account=self.b,defaults={'desired':'running'})
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_CAPACITY_REQUIRES_REVIEW'):
            self.command('start')
        from billing.commercial import configure_policy
        from .entry_access import subscription_access
        configure_policy(self.root, trial_account_limit=2)
        self.assertTrue(subscription_access(self.a)['eligible'])
        configure_policy(self.root, trial_account_limit=1)
        AccountRuntimeControl.objects.update_or_create(account=self.a,defaults={'desired':'running'})
        self.command('restart')
        self.assertEqual(AccountRuntimeControl.objects.get(account=self.a).desired,'running')
