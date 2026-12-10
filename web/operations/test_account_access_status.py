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
