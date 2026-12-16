from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.utils import timezone
from billing.models import Invoice
from .test_entry_access import EntryAccessFixtures
from .account_access_status import access_status
from .account_activity import activities
from .models import AccountRuntimeControl, AccountExecutionApproval


class AccountAccessStatusTests(EntryAccessFixtures, TestCase):
    @override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False, LOCAL_COMPOSE_CONTAINER=False,
                       WORKER_GATEWAY_ENABLED=True, NATIVE_GRANTS_ENABLED=False, LIVE_SIGNALS_ENABLED=True)
    def test_remote_activation_gate_explains_verified_login_to_owner_and_customer(self):
        from worker_gateway.models import HostConnection, Worker
        HostConnection.objects.create(host=self.h, worker=Worker.objects.create(label='read-only'))
        url = f'/accounts/{self.a.pk}/'
        for actor in (self.user, self.root):
            with self.subTest(owner=actor.is_superuser):
                self.a.owner = actor
                self.a.save()
                self.client.force_login(actor)
                text = 'WEB_NATIVE_GRANTS_ENABLED' if actor.is_superuser else 'Trading is paused by TradeHum'
                activity = self.client.get(url+'activity/').json()
                self.assertTrue(activity['login_verified'])
                self.assertTrue(activity['access_notice']['blocked'])
                self.assertFalse(activity['access_notice']['can_resume'])
                self.assertIn(text, activity['access_notice']['message'])
                page = self.client.get('/accounts/')
                self.assertContains(page, text)
                def activate():
                    response = self.client.post(url+'automation/', {'action':'activate'},
                                                HTTP_X_REQUESTED_WITH='XMLHttpRequest')
                    self.assertEqual(response.status_code, 409)
                    return response.json()['error']
                error = activate()
                self.assertIn(text, error)
                if not actor.is_superuser:
                    self.assertNotIn('WEB_', error)
                    self.assertNotContains(page, 'WEB_NATIVE_GRANTS_ENABLED')
                with self.settings(NATIVE_GRANTS_ENABLED=True):
                    explanation = 'broker preset' if actor.is_superuser else 'finish the trading setup'
                    self.assertIn(explanation, activate())
                    self.assertIn(explanation, self.client.get(url+'activity/').json()['access_notice']['message'])
                self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a, desired='running').exists())
                self.assertFalse(AccountExecutionApproval.objects.filter(account=self.a).exists())

    @override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
    def test_verified_login_with_disabled_trading_offers_only_read_only_check(self):
        from .models import BrokerEnrollment
        self.client.force_login(self.user)
        root = f'/accounts/{self.a.pk}/'
        row = BrokerEnrollment.objects.filter(pk=self.a.pk)
        for allowed, expert in ((False, True), (True, False), (False, False), (None, True)):
            with self.subTest(allowed=allowed, expert=expert):
                row.update(capabilities=dict(trade_allowed=allowed, trade_expert=expert, broker_trading_allowed=False))
                data = self.client.get(root+'activity/').json()
                self.assertTrue(data['login_verified'])
                self.assertFalse(data['activated'])
                self.assertFalse(data['execution_connected'])
                notice = data['access_notice']
                self.assertTrue(notice['blocked'] and notice['permission_restricted'])
                self.assertFalse(notice['can_resume'] or notice['can_select'])
                self.assertEqual(notice['action_url'], root+'connection/#mt5-permissions')
                self.assertContains(self.client.get(root+'connection/'), 'Check permissions again')
                with patch('operations.account_access_status.subscription_access', return_value={
                        'eligible':False, 'code':'PACKAGE_ACCOUNT_NOT_SELECTED', 'slots':1, 'remaining':1}):
                    self.assertFalse(self.status()['can_select'])
        row.update(capabilities=dict(trade_allowed=True, trade_expert=True, broker_trading_allowed=True))
        self.assertFalse(self.status()['blocked'])
        self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a).exists())

    @override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
    def test_live_status_and_pages_use_current_proof_even_when_setup_notification_is_late(self):
        import uuid
        from .models import BrokerEnrollment, PendingAccountSetup
        self.client.force_login(self.user)
        PendingAccountSetup.objects.create(account=self.a, state='verifying', protected_details=b'staged-secret',
            expires_at=self.now+timedelta(days=1), retry_at=self.now)
        url = f'/accounts/{self.a.pk}/'
        for path in ('/accounts/', url, url+'connection/'):
            page = self.client.get(path)
            self.assertContains(page, 'Demo login verified')
            self.assertNotContains(page, 'Verifying MT5 login')
            self.assertNotContains(page, 'staged-secret')
        connected = self.client.get(url+'connection/')
        self.assertNotIn('EXECUTION_LEASE_REQUIRED', connected.context['access']['issues'])
        self.assertNotIn('EXECUTION_LEASE_REQUIRED', connected.context['management_access']['issues'])
        self.assertFalse(connected.context['access']['orders_enabled'])
        self.assertNotContains(connected, str(self.worker))
        before = self.client.get(url+'activity/').json()
        self.assertTrue(before['login_verified'])
        self.assertFalse(before['setup_state'])
        self.assertNotIn('worker_state', before)
        self.assertNotIn('last_error', before)
        BrokerEnrollment.objects.filter(pk=self.a.pk).update(token=uuid.uuid4(), lease_until=self.now+timedelta(minutes=1))
        after = self.client.get(url+'activity/').json()
        self.assertFalse(after['login_verified'])
        self.assertTrue(after['checking_login'])
        self.assertNotEqual(before['connection_stamp'], after['connection_stamp'])
        self.assertNotContains(self.client.get(url+'connection/'), 'class="verified-heading"')

    @override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
    def test_activation_failure_does_not_expose_operational_details(self):
        from django.core.exceptions import ValidationError
        self.client.force_login(self.user)
        with patch('operations.automation.set_automation', side_effect=ValidationError('The assigned Windows worker is offline.')):
            response = self.client.post(f'/accounts/{self.a.pk}/automation/', {'action':'activate'},
                                        HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code,409)
        self.assertIn('contact support', response.json()['error'])
        self.assertNotIn('Windows', response.json()['error'])
        self.assertNotIn('worker', response.json()['error'])

    def status(self, **kw):
        return access_status(self.a, at=self.now, **kw)

    def invoice(self, kind='monthly'):
        return Invoice.objects.create(subscription=self.sub, kind=kind, amount=25, currency='USD',
            period_start=self.now-timedelta(days=2), period_end=self.now+timedelta(days=28),
            due_at=self.now-timedelta(days=1), access_end=self.now-timedelta(hours=1),
            maximum_access_end=self.now+timedelta(days=15))

    def test_expired_trial_is_visible_before_and_after_activation(self):
        self.sub.trial_end=self.now-timedelta(seconds=1);self.sub.save()
        for desired in ('stopped','running'):
            AccountRuntimeControl.objects.update_or_create(account=self.a,defaults={'desired':desired})
            result=self.status()
            self.assertEqual(result['title'],'Trial expired')
            self.assertTrue(result['blocked']);self.assertFalse(result['can_resume'])
            self.assertIn('UTC',result['deadline'])

    def test_payment_overdue_links_to_correct_role_without_mutating_billing(self):
        self.sub.paid_through=self.now-timedelta(days=2);self.sub.save()
        invoice=self.invoice()
        for viewer,url in ((self.user,f'/billing/invoices/{invoice.pk}/'),(self.root,f'/billing/invoices/{invoice.pk}/')):
            result=self.status(viewer=viewer)
            self.assertEqual(result['title'],'Trading paused · Payment overdue')
            self.assertEqual(result['action_url'],url)
            self.assertFalse(result['can_resume'])
        invoice.refresh_from_db();self.assertIsNone(invoice.paid_at)

    def test_payment_hold_and_inactive_profile_are_not_mislabelled_expiry(self):
        self.sub.payment_hold=True;self.sub.save()
        self.assertEqual(self.status()['title'],'Payment needs review')
        self.user.is_active=False;self.user.save()
        self.a.owner=self.user
        self.assertEqual(self.status()['title'],'Customer access disabled')

    def test_grace_period_warns_without_claiming_access_has_ended(self):
        from billing.models import AccessInterval
        self.sub.paid_through=self.now-timedelta(days=2);self.sub.save()
        invoice=self.invoice()
        invoice.access_end=self.now+timedelta(hours=1);invoice.save()
        AccessInterval.objects.create(invoice=invoice,start=self.now-timedelta(hours=1),end=invoice.access_end)
        result=self.status()
        self.assertEqual(result['title'],'Payment due · Grace period')
        self.assertFalse(result['blocked'])
        self.assertEqual(result['tone'],'warning')

    def test_real_monthly_invoice_uses_grace_deadline_when_due_at_is_empty(self):
        from billing.services import issue_invoice
        self.sub.paid_through=self.now-timedelta(days=2);self.sub.save()
        invoice=issue_invoice(self.sub.pk,at=self.now)
        self.assertIsNone(invoice.due_at)
        result=self.status()
        self.assertEqual(result['title'],'Trading paused · Payment overdue')
        self.assertIn(invoice.access_end.strftime('%d %b %Y'),result['deadline'])

    def test_owner_exempt_and_other_customer_not_affected(self):
        self.sub.trial_end=self.now-timedelta(days=1);self.sub.save()
        self.a.owner=self.root;self.a.save()
        self.assertFalse(self.status()['blocked'])

    def test_profit_dues_clear_only_after_payment_and_no_monthly_expiry(self):
        from billing.models import PackageVersion
        profit=PackageVersion.objects.create(name='Profit fixture',mode='bundle',billing_type='profit_share',
                                            bundle_size=2,price=100)
        self.sub.package=profit;self.sub.profit_started_at=self.now-timedelta(days=2);self.sub.save()
        invoice=self.invoice('profit')
        self.assertIn('Payment overdue',self.status()['title'])
        invoice.paid_at=self.now;invoice.save()
        self.assertFalse(self.status()['blocked'])

    def test_permission_expiry_is_distinct_from_subscription(self):
        approval=AccountExecutionApproval.objects.create(account=self.a,actor=self.root,
            slot=self.a.terminalpreparation.slot,terminal_path=self.a.terminalpreparation.slot.terminal_path,
            enrollment_version=self.a.brokerenrollment.version,identity_fingerprint=self.a.identity_fingerprint,
            enabled=True,expires_at=self.now-timedelta(seconds=1))
        result=self.status()
        self.assertEqual(result['title'],'Trading permission expired')
        self.assertTrue(result['can_resume']);self.assertIn('MT5 account has not expired',result['message'])
        self.a.owner=self.root;self.a.save(update_fields=['owner'])
        for deadline in (self.now-timedelta(seconds=1), self.now+timedelta(hours=2)):
            approval.expires_at=deadline;approval.save(update_fields=['expires_at'])
            notice=self.status(viewer=self.root)
            self.assertFalse(notice['blocked'])
            self.assertEqual(notice['deadline'],'')
            self.assertNotIn('permission',notice['title'].lower())
        self.a.owner=self.user;self.a.save(update_fields=['owner'])
        self.assertEqual(self.status(viewer=self.root)['title'],'Trading permission expires soon')
        approval.enabled=False;approval.save()
        self.assertEqual(self.status()['title'],'Trading permission withdrawn')
        self.assertFalse(self.status()['can_resume'])

    def test_healthy_worker_cannot_hide_expired_subscription(self):
        self.sub.trial_end=self.now-timedelta(days=1);self.sub.save()
        with patch('operations.account_activity.activity',return_value={'state':'Listening for signals','execution_connected':True}), \
             patch('operations.publisher_setup.reviewed_routes',return_value=({}, {},set(),[])):
            state=activities([self.a])[str(self.a.pk)]
        self.assertEqual(state['state'],'Trial expired')
        self.assertEqual(state['worker_state'],'Listening for signals')
        self.assertFalse(state['execution_connected'])

    @override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
    def test_activity_endpoint_does_not_expose_another_customers_billing(self):
        from django.test import Client
        client=Client();client.force_login(self.user)
        response=client.get(f'/accounts/{self.a.pk}/activity/')
        self.assertEqual(response.status_code,200)
        self.assertIn('access_notice',response.json())
        self.b.owner=self.root;self.b.save()
        response=client.get(f'/accounts/{self.b.pk}/activity/')
        self.assertEqual(response.status_code,404)
