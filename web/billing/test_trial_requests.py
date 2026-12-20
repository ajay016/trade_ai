from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import close_old_connections
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from operations.capacity import lock_pool, reconcile, seat_for_registration
from operations.models import CapacitySettings, TrialNotification, TrialRequest, WindowsSeat
from tests.trial_fixtures import trial_host
from .commercial import choose_plan, request_paid_access
from .models import PackageVersion, Subscription
from .services import settle_verified_invoice
from .trial_notifications import deliver
from .trials import decide, pending, request_trial, requests


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=True, LOCAL_MT5_NODE='test-host',
                   CAPACITY_HOSTLESS_FIXTURE=False)
class TrialApprovals(TransactionTestCase):
    def setUp(self):
        users = get_user_model().objects
        self.root = users.create_superuser('owner','owner@example.test')
        self.user = users.create_user('first','first@example.test',email_verified_at=timezone.now())
        self.other = users.create_user('second','second@example.test',email_verified_at=timezone.now())
        self.plan = PackageVersion.objects.create(name='Solo', mode='per_account', price=10)
        self.root,self.host = trial_host(self.root,capacity=1)
        CapacitySettings.objects.create(pk=1, extra_emails='alerts@example.test',
                                        telegram_enabled=True, telegram_chat='12345\n67890')

    def request(self,user):
        return request_trial(user,self.plan.pk)

    def test_one_request_no_access_until_approved_and_delivery_retry(self):
        item = self.request(self.user)
        self.assertEqual(self.request(self.user).pk,item.pk)
        reconcile()
        self.assertFalse(Subscription.objects.filter(owner=self.user).exists())
        self.assertEqual(WindowsSeat.objects.count(),0)
        self.assertEqual(TrialNotification.objects.count(),5)
        with patch('billing.trial_notifications.send_telegram') as telegram:
            deliver(8)
            self.assertCountEqual([call.args[1] for call in telegram.call_args_list], ['12345', '67890'])
        self.assertEqual(len(mail.outbox),3)
        receipt, = [m for m in mail.outbox if m.to == [self.user.email]]
        for part in (receipt.body, receipt.alternatives[0].content):
            self.assertIn('waiting for approval', part)
            self.assertIn('we’ll email you the start and end times', part)
            self.assertNotIn('/accounts/new/', part)
        alert, = [m for m in mail.outbox if m.to == [self.root.email]]
        self.assertIn('Free trial awaiting approval',alert.subject)
        self.assertIn(self.user.email,alert.body)
        decide(self.root,item.pk,'approve',self.host.pk)
        decide(self.root,item.pk,'approve',self.host.pk)
        reconcile()
        self.assertEqual(WindowsSeat.objects.get(owner=self.user).host_id,self.host.pk)
        self.assertEqual(seat_for_registration(self.user).host_id,self.host.pk)
        self.assertEqual(requests().get(pk=item.pk).status,'active')
        with patch('billing.trial_notifications.send_mail',side_effect=ConnectionRefusedError()):
            deliver(2)
        alert=TrialNotification.objects.get(kind='approved')
        self.assertTrue(alert.issue)
        self.assertIsNone(alert.sent_at)
        TrialNotification.objects.filter(pk=alert.pk).update(retry_at=timezone.now())
        deliver(1)
        self.assertEqual(mail.outbox[-1].to,[self.user.email])
        sub = Subscription.objects.get(owner=self.user)
        for part in (mail.outbox[-1].body, mail.outbox[-1].alternatives[0].content):
            self.assertIn(f'started on {sub.trial_start:%d %b %Y at %H:%M UTC}', part)
            self.assertIn(f'ends on {sub.trial_end:%d %b %Y at %H:%M UTC}', part)
            self.assertIn('/accounts/new/', part)
        Subscription.objects.filter(owner=self.user).update(trial_end=timezone.now()-timedelta(seconds=1))
        reconcile()
        self.assertFalse(WindowsSeat.objects.filter(owner=self.user).exists())
        self.assertEqual(requests().get(pk=item.pk).status,'expired')

    def test_customer_receipt_is_independent_of_alert_settings_and_skips_stale_requests(self):
        CapacitySettings.objects.update(email_enabled=False, telegram_enabled=False)
        self.request(self.user)
        other = self.request(self.other)
        decide(self.root, other.pk, 'approve')
        deliver(10)
        deliver(10)
        self.assertCountEqual([(m.to[0], m.subject) for m in mail.outbox], [
            (self.user.email, 'We received your TradeHum free trial request'),
            (self.other.email, 'Your TradeHum free trial is approved')])
        self.assertFalse(WindowsSeat.objects.filter(owner=self.user).exists())
        self.client.force_login(self.root)
        self.assertContains(self.client.get(reverse('trial-queue')), 'Request email · Accepted by mail server')
        active = self.client.get(reverse('trial-queue'), {'status':'active'})
        self.assertContains(active, 'Approval email · Accepted by mail server')
        self.assertNotContains(active, 'Request email')

    def test_fragmented_trial_requires_explicit_approval_and_keeps_its_layout(self):
        from .models import BillingPolicy, BillingAudit
        from operations.test_group_placement import add_host
        from operations.models import WorkerHost
        BillingPolicy.objects.update_or_create(pk=1, defaults={'trial_account_limit':2})
        second = add_host(self.root, 'second', 1)
        item = self.request(self.user)
        self.client.force_login(self.root)
        url = reverse('trial-decision',args=[item.pk])
        choices = self.client.get(reverse('trial-servers',args=[item.pk])).json()
        self.assertEqual(choices['servers'], [])
        token = choices['split']['token']
        self.assertEqual(self.client.post(url, {'action':'approve'}).status_code, 409)
        WorkerHost.objects.filter(pk=second.pk).update(capacity=2)
        approval = {'action':'approve','split_token':token}
        self.assertEqual(self.client.post(url, approval).status_code, 409)
        self.assertFalse(WindowsSeat.objects.exists())
        WorkerHost.objects.filter(pk=second.pk).update(capacity=1)
        self.assertEqual(self.client.post(url, approval).status_code, 200)
        self.assertEqual(self.client.post(url, approval).status_code, 200)
        item.refresh_from_db()
        self.assertEqual(item.host_layout, {str(self.host.pk):1,str(second.pk):1})
        self.assertEqual(BillingAudit.objects.filter(action='allocate_across_servers').count(), 1)
        self.assertEqual(TrialNotification.objects.filter(kind='approved').count(), 1)
        WindowsSeat.objects.filter(host=second).delete()
        reconcile()
        self.assertCountEqual(WindowsSeat.objects.values_list('host_id',flat=True), [self.host.pk,second.pk])
        Subscription.objects.filter(owner=self.user).update(trial_end=timezone.now()-timedelta(seconds=1))
        reconcile()
        self.assertFalse(WindowsSeat.objects.exists())

    def test_distribution_over_one_page_and_cli_approval(self):
        import json
        from io import StringIO
        from django.core.management import call_command, CommandError
        from .models import BillingPolicy
        from operations.test_group_placement import add_host
        BillingPolicy.objects.update_or_create(pk=1, defaults={'trial_account_limit':26})
        for i in range(25):
            add_host(self.root, f'node-{i}', 1)
        item = self.request(self.user)
        self.client.force_login(self.root)
        url = reverse('trial-servers',args=[item.pk])
        first = self.client.get(url).json()['split']
        last = self.client.get(url, {'page':2}).json()['split']
        self.assertEqual((len(first['servers']),first['next'],first['count']), (25,2,26))
        self.assertEqual((last['start'],last['servers'][0]['name'],last['next']), (26,'node-24',None))
        out = StringIO()
        with self.assertRaises(CommandError):
            call_command('product_trial_review','review-placement',owner=self.user.username,request=item.pk)
        call_command('product_trial_review','review-placement',owner=self.root.username,request=item.pk,stdout=out)
        preview = json.loads(out.getvalue())['split']
        self.assertEqual(preview['token'], last['token'])
        call_command('product_trial_review','approve',owner=self.root.username,request=item.pk,
                     approval=preview['token'],stdout=StringIO())
        self.assertEqual(WindowsSeat.objects.filter(owner=self.user).count(), 26)

    def test_auto_assignment_manual_choice_and_paged_host_search(self):
        from operations.models import BrokerTerminalTemplate, WorkerHost
        from worker_gateway.models import Worker, HostConnection
        now = timezone.now()
        for i in range(27):
            host = WorkerHost.objects.create(name=f'server-{i:02}', capacity=i+2, heartbeat_at=now,
                                             mode='mt5_readonly', enabled=True)
            BrokerTerminalTemplate.objects.create(host=host, broker='*', actor=self.root, size=100)
            HostConnection.objects.create(host=host, worker=Worker.objects.create(label=host.name))
        first, second = self.request(self.user), self.request(self.other)
        self.client.force_login(self.root)
        url = reverse('trial-servers', args=[first.pk])
        results = self.client.get(url).json()
        self.assertEqual(len(results['servers']), 25)
        self.assertEqual(results['next'], 2)
        self.assertEqual(len(self.client.get(url, {'page':2}).json()['servers']), 3)
        match = self.client.get(url, {'q':'server-07'}).json()['servers']
        self.assertEqual(len(match), 1)
        self.assertEqual(decide(self.root, first.pk, 'approve').host_id, self.host.pk)
        manual = decide(self.root, second.pk, 'approve', match[0]['id'])
        self.assertEqual(manual.host.name, 'server-07')
        WindowsSeat.objects.filter(owner=self.other).delete()
        reconcile()
        self.assertEqual(WindowsSeat.objects.get(owner=self.other).host_id, manual.host_id)

    def test_direct_owner_grant_uses_real_capacity_and_owner_permissions(self):
        from django.core.exceptions import PermissionDenied
        from .services import grant_trial
        with self.assertRaises(PermissionDenied):
            grant_trial(self.other, self.user, self.plan)
        grant_trial(self.root, self.user, self.plan)
        self.assertTrue(TrialRequest.objects.filter(owner=self.user, state='approved').exists())
        with self.assertRaises(ValidationError):
            grant_trial(self.root, self.other, self.plan)
        self.assertFalse(Subscription.objects.filter(owner=self.other).exists())

    def test_disabled_policy_and_full_server_preserve_wait(self):
        from .models import BillingPolicy
        item = self.request(self.user)
        BillingPolicy.objects.filter(pk=1).update(trial_enabled=False)
        with self.assertRaises(ValidationError):
            decide(self.root,item.pk,'approve')
        self.assertFalse(Subscription.objects.filter(owner=self.user).exists())
        BillingPolicy.objects.filter(pk=1).update(trial_enabled=True)
        other = self.request(self.other)
        decide(self.root,other.pk,'approve')
        self.client.force_login(self.root)
        rejected = self.client.post(reverse('trial-decision',args=[item.pk]), {'action':'approve','server':str(self.host.pk)})
        self.assertEqual(rejected.status_code,409)
        self.assertIn('still pending',rejected.json()['error'])
        self.assertEqual(pending().get().pk,item.pk)
        self.assertFalse(WindowsSeat.objects.filter(owner=self.user).exists())

    def test_two_reviewers_competing_for_last_slot(self):
        barrier=Barrier(2)
        items=[self.request(user).pk for user in (self.user,self.other)]
        def approve(pk):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                try:
                    return decide(self.root,pk,'approve').state
                except ValidationError:
                    return 'waiting'
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(approve,items),['approved','waiting'])
        self.assertEqual((pending().count(),WindowsSeat.objects.count(),Subscription.objects.count()),(1,1,1))

    def test_waiting_review_and_reconciliation_see_the_trial_that_won_the_slot(self):
        winner, waiting = self.request(self.user), self.request(self.other)
        started = timezone.now()
        decide(self.root, winner.pk, 'approve', at=started)
        # Simulate a request that arrived just before the winner took the lock.
        # Force the timing in both paths without relying on thread scheduling.
        for module in ('operations.capacity', 'billing.trials'):
            with self.subTest(module=module), patch(module + '.timezone') as clock:
                clock.now.return_value = started - timedelta(milliseconds=1)

                def acquire():
                    lock_pool()
                    clock.now.return_value = started + timedelta(milliseconds=1)

                with patch(module + '.lock_pool', side_effect=acquire):
                    if module == 'operations.capacity':
                        reconcile()
                    else:
                        with self.assertRaisesMessage(ValidationError, 'still pending'):
                            decide(self.root, waiting.pk, 'approve')
                self.assertEqual(WindowsSeat.objects.get().owner_id, self.user.pk)
                self.assertEqual(TrialNotification.objects.get(kind='approved').request_id, winner.pk)

    def test_approval_racing_verified_payment_preserves_paid_access(self):
        sub = choose_plan(self.user,self.plan.pk)
        invoice = sub.invoices.get()
        item = self.request(self.user)
        start = Barrier(2)
        def change(action):
            close_old_connections()
            try:
                start.wait(timeout=5)
                if action == 'pay':
                    settle_verified_invoice(invoice.pk, 'verified-fixture', invoice.amount, invoice.currency, timezone.now())
                else:
                    try:
                        decide(self.root, item.pk, 'approve')
                    except ValidationError:
                        pass  # Payment can acquire the subscription first.
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(change, ['pay','approve']))
        reconcile()
        sub.refresh_from_db()
        self.assertIsNotNone(sub.paid_through)
        self.assertEqual(requests().get(pk=item.pk).status,'subscribed')
        with patch('billing.trial_notifications.send_telegram'):
            deliver(10)
        self.assertFalse(any(self.user.email in m.to for m in mail.outbox))
        self.assertEqual(WindowsSeat.objects.filter(owner=self.user).count(),1)
        self.assertFalse(pending().exists())

    def test_paid_conversion_and_offline_host(self):
        item=self.request(self.user)
        self.host.draining=True
        self.host.save(update_fields=['draining'])
        with self.assertRaises(ValidationError):decide(self.root,item.pk,'approve',self.host.pk)
        sub=choose_plan(self.user,self.plan.pk)
        self.assertEqual(requests().get(pk=item.pk).status,'pending')
        invoice=sub.invoices.get()
        settle_verified_invoice(invoice.pk,'fixture-paid',invoice.amount,invoice.currency,timezone.now())
        self.assertEqual(requests().get(pk=item.pk).status,'subscribed')
        self.assertFalse(pending().exists())
        with self.assertRaises(ValidationError):decide(self.root,item.pk,'approve')

    def test_active_trial_converts_to_paid_and_retains_its_slot_after_trial_expiry(self):
        item = self.request(self.user)
        decide(self.root,item.pk,'approve')
        sub = Subscription.objects.get(owner=self.user)
        invoice = request_paid_access(self.user,sub.pk)
        self.assertEqual(requests().get(pk=item.pk).status,'active')
        now = timezone.now()
        settle_verified_invoice(invoice.pk,'paid-after-approval',invoice.amount,invoice.currency,now)
        reconcile(now + timedelta(days=8))
        self.assertEqual(requests(now+timedelta(days=8)).get(pk=item.pk).status,'subscribed')
        self.assertEqual(WindowsSeat.objects.get(owner=self.user).host_id,self.host.pk)

    def test_access_decline_and_pagination(self):
        item=self.request(self.user)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('trial-queue')).status_code,403)
        self.assertEqual(self.client.post(reverse('trial-decision',args=[item.pk]),{'action':'approve'}).status_code,403)
        self.client.force_login(self.root)
        csrf=Client(enforce_csrf_checks=True)
        csrf.force_login(self.root)
        self.assertEqual(csrf.post(reverse('trial-decision',args=[item.pk]),{'action':'approve'}).status_code,403)
        self.assertContains(self.client.get(reverse('trial-queue')),self.user.email)
        self.assertEqual(self.client.get(reverse('trial-servers',args=[item.pk])).json()['servers'][0]['free'],1)
        self.assertEqual(self.client.post(reverse('trial-decision',args=[item.pk]),{'action':'decline'}).json()['pending'],0)
        self.assertContains(self.client.get(reverse('trial-queue')+'?status=declined'),self.user.email)
        users = get_user_model().objects.bulk_create([get_user_model()(username=f'q{i}',email=f'q{i}@example.test') for i in range(505)])
        TrialRequest.objects.bulk_create([TrialRequest(owner=u,package=self.plan,slots=1) for u in users])
        page=self.client.get(reverse('trial-queue')+'?page=51')
        self.assertEqual(page.context['paging']['start'],501)
        self.assertEqual(len(page.context['rows']),5)
