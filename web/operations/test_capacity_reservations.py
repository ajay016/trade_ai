from tests.partner_fixtures import eligible_partner_report
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import close_old_connections, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from billing.models import PackageVersion, Subscription
from billing.services import issue_invoice, settle_verified_invoice
from trading.services import create_draft_account
from trading.tests import KEY, paid_payload, payload
from .capacity import check_signup, occupied, reconcile
from .capacity_alerts import CapacitySettingsForm, deliver
from .fleet import register_host, register_slot
from .host_setup import resize_host
from .models import BrokerTerminalTemplate, CapacityDelivery, CapacityNotice, CapacitySettings, WindowsSeat
from .provisioning import reserve


@override_settings(LOCAL_MT5_NODE='host-a', CAPACITY_HOSTLESS_FIXTURE=False, REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False,
                   ACCOUNT_FINGERPRINT_KEY=KEY)
@eligible_partner_report
class ReservationTests(TransactionTestCase):
    def setUp(self):
        User = get_user_model()
        self.root = User.objects.create_superuser('owner', 'owner@example.test')
        self.user = User.objects.create_user('customer', 'customer@example.test')
        self.other = User.objects.create_user('second', 'second@example.test')
        self.plan = PackageVersion.objects.create(name='Duo', mode='fixed', bundle_size=2, price=55)
        self.sub = Subscription.objects.create(owner=self.user, package=self.plan, slots=2)
        self.host = register_host('host-a', 'mt5_readonly', 2, 1)
        self.template = BrokerTerminalTemplate.objects.create(host=self.host, broker='*', actor=self.root, size=100)
        self.now = timezone.now()
        self.host.heartbeat_at = self.now
        self.host.save(update_fields=['heartbeat_at'])

    def test_heartbeat_committing_while_signup_locks_host_is_not_an_outage(self):
        from . import capacity
        hosts = capacity.eligible_hosts
        heartbeat = self.now + timedelta(milliseconds=100)
        # Reproduce a worker writing just after the pool lock, before the host lock.
        with patch('operations.capacity.timezone.now', return_value=self.now) as clock:
            def during_lock():
                self.host.heartbeat_at = heartbeat
                self.host.save(update_fields=['heartbeat_at'])
                clock.return_value = heartbeat + timedelta(milliseconds=1)
                return hosts()
            with patch('operations.capacity.eligible_hosts', side_effect=during_lock):
                check_signup(self.other)
        self.assertFalse(CapacityNotice.objects.filter(owner=self.other).exists())
        self.assertFalse(CapacityDelivery.objects.exists())
        self.assertFalse(WindowsSeat.objects.filter(owner=self.other).exists())

    def test_genuine_stale_or_future_heartbeat_still_blocks_new_signups_capacity(self):
        for seconds in (-91, 30):
            self.host.heartbeat_at = self.now + timedelta(seconds=seconds)
            self.host.save(update_fields=['heartbeat_at'])
            with patch('operations.capacity.timezone.now', return_value=self.now):
                check_signup(self.other)
            self.assertTrue(CapacityNotice.objects.filter(owner=self.other, resolved_at=None).exists())
            self.host.heartbeat_at = self.now
            self.host.save(update_fields=['heartbeat_at'])
            reconcile()
            self.assertFalse(CapacityNotice.objects.filter(owner=self.other, resolved_at=None).exists())

    def pay(self):
        inv = issue_invoice(self.sub.pk)
        return settle_verified_invoice(inv.pk, 'test-manual-reference', inv.amount, inv.currency, self.now)

    def test_signup_alert_closes_for_fully_placed_customer_when_pool_fills(self):
        self.host.draining = True
        self.host.save(update_fields=['draining'])
        check_signup(self.user)
        check_signup(self.other)
        self.pay()
        self.host.draining = False
        self.host.save(update_fields=['draining'])
        reconcile()
        self.assertEqual(occupied(self.host), self.host.capacity)
        self.assertIsNotNone(CapacityNotice.objects.get(owner=self.user, stage='signup').resolved_at)
        self.assertIsNone(CapacityNotice.objects.get(owner=self.other, stage='signup').resolved_at)

    def test_verified_payment_reserves_unused_seats_and_installation_converts_one(self):
        inv = self.pay()
        self.assertEqual(WindowsSeat.objects.filter(owner=self.user).count(), 2)
        settle_verified_invoice(inv.pk, inv.payment_reference, inv.amount, inv.currency, self.now)
        self.assertEqual(occupied(self.host), 2)
        acc, _ = create_draft_account(self.user, paid_payload())
        reserve(self.root, acc.pk, self.template.pk)
        self.assertEqual(self.host.used_slots(), 1)
        self.assertEqual(WindowsSeat.objects.filter(owner=self.user).count(), 1)
        reconcile()
        self.assertEqual(occupied(self.host), 2)
        with self.assertRaises(ValidationError):
            resize_host(self.root, self.host.name, 1, 2)

    def test_disconnected_worker_keeps_promises_and_admits_only_after_heartbeat(self):
        from worker_gateway.models import HostConnection, Worker
        from .capacity import accepting_hosts
        self.host.heartbeat_at = None
        self.host.save(update_fields=['heartbeat_at'])
        worker = Worker.objects.create(label='remote')
        HostConnection.objects.create(host=self.host,worker=worker)
        self.pay()
        self.assertFalse(WindowsSeat.objects.exists())
        self.host.heartbeat_at = timezone.now()
        self.host.save(update_fields=['heartbeat_at'])
        reconcile()
        self.assertEqual(WindowsSeat.objects.filter(host=self.host).count(),2)
        self.host.heartbeat_at -= timedelta(minutes=3)
        self.host.save(update_fields=['heartbeat_at'])
        reconcile()
        self.assertFalse(accepting_hosts().filter(pk=self.host.pk).exists())
        self.assertEqual(WindowsSeat.objects.filter(host=self.host).count(),2)

    def test_panel_distinguishes_installed_held_available_and_running(self):
        from .models import ParkedTerminal
        self.pay()
        self.client.force_login(self.root)
        url='/controllers/capacity/'
        first=self.client.get(url)
        self.assertContains(first,'MT5 accounts by customer')
        self.assertEqual((first.context['reserved'],first.context['allocations'][0]['available']), (2,2))
        account,_=create_draft_account(self.user,paid_payload())
        bound=self.client.get(url).context['allocations'][0]
        self.assertEqual((bound['held'],bound['available'],bound['linked']), (2,1,[account.label]))
        reserve(self.root,account.pk,self.template.pk)
        resize_host(self.root,self.host.name,4,2)
        parked=register_slot(self.host,'parked','C:/parked/terminal64.exe','exness','Exness-Real','b'*64)
        ParkedTerminal.objects.create(slot=parked,was_enabled=True)
        with patch('portal.capacity.local_terminal_paths', return_value=None):
            response=self.client.get(url)
        self.assertEqual(tuple(response.context[k] for k in ('limit','committed','installed','reserved','free')), (4,2,1,1,2))
        self.assertEqual((response.context['windows_open'],response.context['windows_unknown']),(0,2))
        row,=response.context['allocations']
        self.assertEqual((row['owner'],row['used'],row['available'],row['held']), (self.user,1,1,1))
        page=self.client.get('/controllers/hosts/')
        host,=page.context['hosts']
        self.assertEqual((host.counts['installed'],host.counts['reserved'],host.counts['available']),(1,1,2))
        self.host.enabled=False
        self.host.save(update_fields=['enabled'])
        outside=self.client.get(url)
        self.assertEqual((outside.context['limit'],outside.context['free'],len(outside.context['excluded'])),(0,0,1))

    def test_customer_can_see_plan_limit_ready_accounts_and_shortfall(self):
        resize_host(self.root,self.host.name,5,2)
        for n in (1,2):
            register_slot(self.host,f'owner-{n}',f'C:/owner{n}/terminal64.exe','exness','Exness-Real',str(n)*64)
        self.sub.package=PackageVersion.objects.create(name='Studio',mode='fixed',bundle_size=4,price=125)
        self.sub.slots=4
        self.sub.save(update_fields=['slots','package'])
        self.pay()
        self.client.force_login(self.root)
        def summary():
            page=self.client.get('/controllers/capacity/')
            row=next(r for r in page.context['customer_rows'] if r['user']==self.user)
            return (row['limit'],row['registered'],row['can_add'],row['waiting'])
        self.assertEqual(summary(),(4,0,0,4))
        with self.assertRaises(ValidationError):
            create_draft_account(self.user,paid_payload())
        resize_host(self.root,self.host.name,6,5)
        account,_=create_draft_account(self.user,paid_payload())
        reserve(self.root,account.pk,self.template.pk)
        self.assertEqual(summary(),(4,1,3,0))
        self.assertEqual(WindowsSeat.objects.count(),3)  # Capacity increase wakes the allocator after commit.
        self.host.enabled=False
        self.host.save(update_fields=['enabled'])
        self.assertEqual(summary(),(4,1,0,3))

    def test_shortage_does_not_reject_receipt_and_fills_after_expansion(self):
        resize_host(self.root, self.host.name, 1, 2)
        inv = self.pay()
        self.assertTrue(inv.paid_at)
        self.assertEqual(WindowsSeat.objects.count(), 0)
        self.assertTrue(CapacityNotice.objects.filter(stage='payment', resolved_at=None).exists())
        resize_host(self.root, self.host.name, 2, 1)
        reconcile()
        self.assertEqual(WindowsSeat.objects.count(), 2)
        self.assertFalse(CapacityNotice.objects.filter(resolved_at=None).exists())

    def test_paid_customer_without_account_attempt_gets_wait_then_ready_only_for_own_reservations(self):
        from worker_gateway.models import HostConnection, Worker
        from .remote_hosts import sync
        CapacitySettings.objects.create(pk=1, email_enabled=False, telegram_enabled=False)
        self.host.draining = True
        self.host.save(update_fields=['draining'])
        check_signup(self.user)
        check_signup(self.other)
        self.pay()
        reconcile()
        deliver()
        deliver()
        wait, = mail.outbox
        self.assertEqual(wait.to, [self.user.email])
        for part in (wait.body, wait.alternatives[0].content):
            self.assertIn('Duo subscription is active', part)
            self.assertIn('We’ll email you when we’ve reserved', part)
            self.assertNotIn('/accounts/new/', part)
        host = register_host('new-server', 'mt5_readonly', 2, 1)
        worker = Worker.objects.create(label='new worker')
        HostConnection.objects.create(host=host, worker=worker)
        BrokerTerminalTemplate.objects.create(host=host, broker='*', actor=self.root, size=100)
        reconcile()
        deliver()
        self.assertFalse(WindowsSeat.objects.exists())
        self.assertEqual(len(mail.outbox), 1)
        sync(host.pk, worker.pk, b'{"action":"list"}')
        reconcile()
        self.assertEqual(WindowsSeat.objects.filter(owner=self.user, host=host, account=None).count(), 2)
        self.assertFalse(WindowsSeat.objects.filter(owner=self.other).exists())
        deliver()
        reconcile()
        deliver()
        self.assertEqual(len(mail.outbox), 2)
        ready = mail.outbox[-1]
        self.assertEqual(ready.to, [self.user.email])
        self.assertEqual(ready.subject, 'You can now add your MT5 account')
        self.assertIn('/accounts/new/', ready.alternatives[0].content)
        self.assertEqual(CapacityDelivery.objects.filter(channel='ready_email', sent_at__isnull=False).count(), 1)
        self.client.force_login(self.root)
        page = self.client.get('/controllers/capacity/')
        self.assertContains(page, f'Customer waiting email · {self.user.email} · Accepted by mail server')
        self.assertContains(page, f'Customer access email · {self.user.email} · Accepted by mail server')

    def test_ready_email_rechecks_entire_package_after_disconnection_and_skips_outdated_wait(self):
        other_host = self.split_paid_reservations()
        other_host.heartbeat_at = timezone.now() - timedelta(minutes=5)
        other_host.save(update_fields=['heartbeat_at'])
        deliver()
        self.assertFalse(any(self.user.email in m.to for m in mail.outbox))
        queued = CapacityDelivery.objects.get(channel='ready_email')
        self.assertIsNone(queued.sent_at)
        self.assertTrue(queued.issue)
        other_host.heartbeat_at = timezone.now()
        other_host.save(update_fields=['heartbeat_at'])
        CapacityDelivery.objects.filter(pk=queued.pk).update(retry_at=timezone.now())
        deliver()
        deliver()
        self.assertEqual([m.subject for m in mail.outbox if self.user.email in m.to],
                         ['You can now add your MT5 account'])

    def test_signup_alone_never_reserves_space_or_receives_a_paid_package_email(self):
        self.host.draining = True
        self.host.save(update_fields=['draining'])
        check_signup(self.other)
        self.host.draining = False
        self.host.save(update_fields=['draining'])
        reconcile()
        deliver()
        self.assertFalse(WindowsSeat.objects.filter(owner=self.other).exists())
        self.assertFalse(any(self.other.email in m.to for m in mail.outbox))

    def test_hosting_overview_groups_requests_and_distinguishes_paid_waiters(self):
        resize_host(self.root,self.host.name,1,2)
        self.pay()
        CapacityNotice.objects.create(owner=self.user,stage='account')
        CapacityNotice.objects.create(owner=self.other,stage='signup')
        self.client.force_login(self.other)
        url='/controllers/hosting/'
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.root)
        result=self.client.get(url,{'queue':'paid'})
        self.assertEqual(result.context['counts'],{'waiting':2,'paid':1})
        customer,=result.context['customers']
        self.assertEqual((customer.email,customer.needed,customer.reserved,customer.in_use),
                         (self.user.email,2,0,0))
        self.assertIsNotNone(customer.receipt.paid_at)
        self.assertContains(result,'Account addition')
        result=self.client.get(url,{'email':self.other.email})
        self.assertContains(result,'No settled package charge')
        self.assertNotContains(result,self.user.email)

    def test_expiry_releases_bookings_and_preserves_physical_terminals(self):
        self.pay()
        acc, _ = create_draft_account(self.user, paid_payload())
        reserve(self.root, acc.pk, self.template.pk)
        Subscription.objects.filter(pk=self.sub.pk).update(paid_through=self.now - timedelta(seconds=1))
        reconcile()
        self.assertEqual(WindowsSeat.objects.count(), 0)
        self.assertEqual(self.host.used_slots(), 1)

    def test_paid_shortfalls_across_customers_fill_when_another_host_joins(self):
        self.pay()
        larger = PackageVersion.objects.create(name='Ten', mode='fixed', bundle_size=10, price=150)
        sub = Subscription.objects.create(owner=self.other, package=larger, slots=10)
        invoice = issue_invoice(sub.pk)
        settle_verified_invoice(invoice.pk, 'second-payment', invoice.amount, invoice.currency, self.now)
        with self.assertRaisesMessage(ValidationError, 'We’ll email you as soon as you can add your MT5 account'):
            create_draft_account(self.other, paid_payload())
        deliver()
        self.assertEqual([m.subject for m in mail.outbox if self.other.email in m.to],
                         ['We’re preparing your TradeHum package'])
        mail.outbox.clear()
        extra = register_host('host-b', 'mt5_readonly', 3, 1)
        from worker_gateway.models import HostConnection, Worker
        from .remote_hosts import sync
        agent = Worker.objects.create(label='new host')
        HostConnection.objects.create(host=extra,worker=agent)
        BrokerTerminalTemplate.objects.create(host=extra, broker='*', actor=self.root, size=100)
        sync(extra.pk, agent.pk, b'{"action":"list"}')
        self.assertEqual(WindowsSeat.objects.filter(host=self.host,owner=self.user).count(), 2)
        self.assertFalse(WindowsSeat.objects.filter(host=extra,owner=self.other).exists())
        self.assertFalse(CapacityDelivery.objects.filter(channel='ready_email').exists())
        resize_host(self.root,extra.name,10,3)
        self.assertEqual(WindowsSeat.objects.filter(host=extra,owner=self.other).count(), 10)
        reconcile()
        with patch('operations.capacity_alerts.send_mail', side_effect=ConnectionRefusedError('offline')):
            deliver()
        queued = CapacityDelivery.objects.get(channel='ready_email')
        self.assertIsNone(queued.sent_at)
        CapacityDelivery.objects.filter(pk=queued.pk).update(retry_at=timezone.now())
        deliver()
        deliver()
        ready = [message for message in mail.outbox if self.other.email in message.to]
        self.assertEqual(len(ready), 1)
        self.assertEqual(ready[0].subject, 'You can now add your MT5 account')
        self.assertIn('/accounts/new/', ready[0].alternatives[0].content)
        account, _ = create_draft_account(self.other, paid_payload())
        self.assertTrue(WindowsSeat.objects.filter(host=extra, account=account).exists())
        self.assertFalse(CapacityNotice.objects.filter(owner=self.other,stage='payment',resolved_at=None).exists())

    def split_paid_reservations(self):
        from .distribution import review, distribute
        from worker_gateway.models import HostConnection, Worker
        resize_host(self.root,self.host.name,1,2)
        host = register_host('second-node','mt5_readonly',1,1)
        HostConnection.objects.create(host=host,worker=Worker.objects.create(label='second worker'))
        BrokerTerminalTemplate.objects.create(host=host,broker='*',actor=self.root,size=100)
        host.heartbeat_at=self.now
        host.save(update_fields=['heartbeat_at'])
        self.pay()
        self.assertFalse(WindowsSeat.objects.filter(owner=self.user).exists())
        item = CapacityNotice.objects.get(owner=self.user, stage='payment',resolved_at=None)
        distribute(self.root, item.pk, review(self.root, item.pk)['token'])
        return host

    def test_refund_with_access_revoked_removes_both_bookings_and_suppresses_wait_email(self):
        from billing.adjustments import record_refund
        from .capacity import notice
        from decimal import Decimal
        host = self.split_paid_reservations()
        invoice=self.sub.invoices.get()
        self.assertEqual(set(WindowsSeat.objects.values_list('host_id',flat=True)),{self.host.pk,host.pk})
        notice(self.user.pk,'account',1,self.now)
        reconcile()
        self.assertTrue(CapacityDelivery.objects.filter(channel='ready_email').exists())
        refund=dict(amount=Decimal('1.00'),reference='returned-1',reason='Correction',refunded_at=timezone.now())
        record_refund(self.root,invoice.pk,**refund)
        reconcile()
        self.assertEqual(WindowsSeat.objects.filter(owner=self.user).count(),2)
        refund.update(reference='returned-2',revoke_access=True)
        for _ in range(2):
            record_refund(self.root,invoice.pk,**refund)
            reconcile()
        deliver()
        self.assertFalse(WindowsSeat.objects.filter(owner=self.user).exists())
        self.assertFalse(any(self.user.email in message.to for message in mail.outbox))
        invoice.refresh_from_db()
        self.assertIsNotNone(invoice.paid_at)
        self.assertEqual(invoice.adjustments.count(),2)

    def test_cancel_preserves_monthly_entitlement_to_boundary_and_ends_profit_share_immediately(self):
        from billing.commercial import cancel_subscription
        from .capacity import notice
        self.split_paid_reservations()
        self.sub.refresh_from_db()
        cancel_subscription(self.user,self.sub.pk)
        reconcile()
        self.assertEqual(WindowsSeat.objects.filter(owner=self.user).count(),2)
        share=PackageVersion.objects.create(name='Share',mode='fixed',billing_type='profit_share',price=19)
        other=Subscription.objects.create(owner=self.other,package=share,slots=1)
        joining=issue_invoice(other.pk)
        settle_verified_invoice(joining.pk,'share-joining',joining.amount,joining.currency,self.now)
        notice(self.other.pk,'account',1,self.now)
        cancel_subscription(self.other,other.pk)
        reconcile()
        self.assertFalse(CapacityNotice.objects.filter(owner=self.other,stage='account',resolved_at=None).exists())
        self.assertFalse(CapacityDelivery.objects.filter(notice__owner=self.other,channel='ready_email').exists())
        reconcile(self.sub.paid_through)
        self.assertFalse(WindowsSeat.objects.exists())
        self.assertTrue(other.invoices.filter(paid_at__isnull=False).exists())

    def test_no_space_preserves_unpaid_account_wait(self):
        self.pay()
        from .capacity import notice
        notice(self.other.pk,'account',1,self.now)
        reconcile()
        self.assertTrue(CapacityNotice.objects.filter(owner=self.other,stage='account',resolved_at=None).exists())

    def test_two_host_grace_retains_existing_places_until_interval_ends(self):
        from billing.models import BillingPolicy
        self.split_paid_reservations()
        before=set(WindowsSeat.objects.values_list('id','host_id'))
        self.sub.refresh_from_db()
        BillingPolicy.objects.update_or_create(pk=1,defaults={'automatic_grace_days':1})
        renewal=issue_invoice(self.sub.pk,at=self.sub.paid_through)
        reconcile(self.sub.paid_through)
        self.assertEqual(set(WindowsSeat.objects.values_list('id','host_id')),before)
        reconcile(renewal.access_end)
        self.assertFalse(WindowsSeat.objects.exists())
        deliver()
        self.assertFalse(any(self.user.email in message.to for message in mail.outbox))

    def test_unconfigured_fleet_fails_closed_signup_still_available(self):
        self.template.delete()
        check_signup(self.other)
        self.assertTrue(CapacityNotice.objects.filter(owner=self.other, stage='signup').exists())
        self.assertTrue(get_user_model().objects.filter(pk=self.other.pk).exists())
        self.assertEqual(reconcile()[0], {})

    def test_customer_who_already_added_the_account_does_not_receive_ready_email(self):
        self.host.enabled = False
        self.host.save(update_fields=['enabled'])
        self.pay()
        with self.assertRaisesMessage(ValidationError, 'We’ll email you'):
            create_draft_account(self.user, paid_payload())
        self.host.enabled = True
        self.host.save(update_fields=['enabled'])
        reconcile()
        self.assertTrue(CapacityDelivery.objects.filter(channel='ready_email').exists())
        create_draft_account(self.user, paid_payload())
        deliver()
        self.assertFalse(any(self.user.email in message.to for message in mail.outbox))

    def test_per_recipient_retry_and_owner_access(self):
        self.pay()
        CapacitySettings.objects.create(pk=1, extra_emails='ops@example.test\nowner@example.test',
                                        telegram_enabled=True, telegram_chat='12345')
        check_signup(self.other)
        check_signup(self.other)
        self.assertEqual(CapacityNotice.objects.filter(stage='signup').count(), 1)
        self.assertEqual(CapacityDelivery.objects.count(), 3)
        with patch('operations.capacity_alerts.http.urlopen', side_effect=ConnectionRefusedError('offline')), self.settings(CAPACITY_TELEGRAM_BOT_TOKEN='test'):
            deliver()
        self.assertEqual(len(mail.outbox), 2)
        incident = CapacityNotice.objects.get(stage='signup',owner=self.other)
        link = f'/controllers/capacity/?request={incident.pk}#request-{incident.pk}'
        for message in mail.outbox:
            self.assertIn(self.other.email,message.body)
            self.assertIn('1 terminal slot',message.body)
            self.assertIn(link,message.body)
            self.assertEqual(message.alternatives[0].mimetype,'text/html')
            self.assertIn(link,message.alternatives[0].content)
        self.assertTrue(CapacityDelivery.objects.filter(channel='telegram', attempts=1, sent_at=None).exists())
        deliver()
        self.assertEqual(len(mail.outbox), 2)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get('/controllers/capacity/').status_code, 403)
        self.client.force_login(self.root)
        self.assertContains(self.client.get(link.split('#')[0]), f'id="request-{incident.pk}"')
        self.assertContains(self.client.get('/controllers/capacity/'), 'ops@example.test')
        self.assertFalse(CapacitySettingsForm({'extra_emails':'bad@', 'telegram_chat':'https://example.test'}).is_valid())
        self.client.post('/controllers/capacity/', {'extra_emails':'ops@example.test, backup@example.test',
                                                    'telegram_chat':'12345', 'confirm':'yes'})
        self.assertEqual(CapacityDelivery.objects.filter(channel='telegram', sent_at=None).count(), 0)
        deliver()
        self.assertEqual([message.to for message in mail.outbox[2:]], [['backup@example.test']])

    def test_downgrade_releases_only_excess_bookings(self):
        self.pay()
        acc, _ = create_draft_account(self.user, paid_payload())
        Subscription.objects.filter(pk=self.sub.pk).update(slots=1)
        free, coverage = reconcile()
        self.assertEqual((free[self.host.pk], coverage[self.user.pk]), (1, 1))
        self.assertEqual(WindowsSeat.objects.get().account_id, acc.pk)

    def test_telegram_accepted_delivery_is_not_sent_twice(self):
        self.pay()
        CapacitySettings.objects.create(pk=1, telegram_enabled=True, telegram_chat='12345')
        check_signup(self.other)
        from io import BytesIO
        with self.settings(CAPACITY_TELEGRAM_BOT_TOKEN='fixture'), patch(
                'operations.capacity_alerts.http.urlopen', return_value=BytesIO(b'{"ok":true}')) as post:
            deliver()
            deliver()
        self.assertEqual(post.call_count, 1)
        self.assertTrue(CapacityDelivery.objects.filter(channel='telegram', sent_at__isnull=False).exists())

    def test_two_trial_registrations_compete_for_one_remaining_slot(self):
        register_slot(self.host, 'owner-slot', 'C:/owner/terminal64.exe', 'exness', 'Exness-Real', 'a'*64)
        self.sub.trial_start = self.now
        self.sub.trial_end = self.now + timedelta(days=3)
        self.sub.save()
        Subscription.objects.create(owner=self.other, package=self.plan, slots=1,
                                    trial_start=self.sub.trial_start, trial_end=self.sub.trial_end)

        def register(pair):
            owner, number = pair
            close_old_connections()
            try:
                create_draft_account(owner, payload(number))
                return True
            except ValidationError as exc:
                self.assertEqual(exc.code, 'windows_capacity_full')
                return False
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(register, [(self.user, '1111'), (self.other, '2222')]))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(occupied(self.host), 2)
        self.assertEqual(CapacityNotice.objects.filter(stage='account').count(), 1)

    def test_new_permanent_claim_blocks_earlier_waiting_draft_without_consuming_the_paid_seat(self):
        from cryptography.fernet import Fernet
        from trading.models import ExnessClientClaim, PartnerAdmission, TradingAccount
        from .pending_setup import dispatch
        self.pay()
        sub = Subscription.objects.create(owner=self.other, package=self.plan, slots=2)
        invoice = issue_invoice(sub.pk)
        settle_verified_invoice(invoice.pk, 'overlap-payment', invoice.amount, invoice.currency, self.now)
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            account, _ = create_draft_account(self.other, paid_payload('999222'), setup_password='test-only')
        receipt = PartnerAdmission.objects.get(account=account)
        ExnessClientClaim.objects.create(owner=self.user, client_uid=receipt.client_uid)
        host = register_host('extra-host', 'mt5_readonly', 2, 1)
        WindowsSeat.objects.create(owner=self.other, host=host, account=account)
        dispatch(account.pk, timezone.now())
        self.assertFalse(TradingAccount.objects.filter(pk=account.pk).exists())
        self.assertTrue(WindowsSeat.objects.filter(owner=self.other, host=host, account=None).exists())
        self.assertTrue(ExnessClientClaim.objects.filter(owner=self.user, client_uid=receipt.client_uid).exists())

    def test_legacy_unverified_setup_is_screened_before_using_a_new_slot(self):
        from cryptography.fernet import Fernet
        from trading.models import PartnerAdmission, TradingAccount
        from trading.exness_report import ReportUnavailable
        from .models import PendingAccountSetup
        from .pending_setup import dispatch
        self.pay()
        sub = Subscription.objects.create(owner=self.other, package=self.plan, slots=2)
        invoice = issue_invoice(sub.pk)
        settle_verified_invoice(invoice.pk, 'legacy-payment', invoice.amount, invoice.currency, self.now)
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            account, _ = create_draft_account(self.other, paid_payload('888222'), setup_password='test-only')
        PartnerAdmission.objects.filter(account=account).delete()
        with patch('trading.exness_report.lookup_fingerprint', side_effect=ReportUnavailable):
            with self.assertRaises(ValidationError):
                dispatch(account.pk, timezone.now())
        self.assertTrue(PendingAccountSetup.objects.filter(pk=account.pk,state='waiting').exists())
        with patch('trading.exness_report.lookup_fingerprint',return_value=None):
            dispatch(account.pk, timezone.now())
        self.assertFalse(TradingAccount.objects.filter(pk=account.pk).exists())
        self.assertFalse(PendingAccountSetup.objects.filter(pk=account.pk).exists())
        self.assertTrue(Subscription.objects.filter(pk=sub.pk).exists())

    def test_complete_submission_waits_and_enrolls_on_new_worker_without_resubmission(self):
        from cryptography.fernet import Fernet
        from .models import BrokerEnrollment, PendingAccountSetup
        from .pending_setup import process_pending
        from .remote_hosts import sync
        from worker_gateway.models import HostConnection, Worker
        self.pay()
        sub = Subscription.objects.create(owner=self.other, package=self.plan, slots=2)
        invoice = issue_invoice(sub.pk)
        settle_verified_invoice(invoice.pk, 'queue-payment', invoice.amount, invoice.currency, self.now)
        data = paid_payload('828244')
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            account, created = create_draft_account(self.other, data, setup_password='synthetic-password')
            self.assertTrue(created)
            retry, created = create_draft_account(self.other, data, setup_password='ignored-replay')
            self.assertEqual((retry.pk, created), (account.pk, False))
            from .pending_setup import correct_pending
            with self.assertRaises(ValidationError):
                correct_pending(account, '22', 'wrong-account')
            self.assertTrue(correct_pending(account, data['login'], 'updated-password'))
            self.client.force_login(self.other)
            self.assertEqual(self.client.get('/controllers/hosting/requests/').status_code, 403)
            self.client.force_login(self.root)
            page = self.client.get('/controllers/hosting/requests/', {'q': self.other.email})
            self.assertContains(page, 'Waiting for setup')
            self.assertNotContains(page, 'updated-password')
            job = PendingAccountSetup.objects.get(account=account)
            self.assertNotIn(b'synthetic-password', bytes(job.protected_details))
            host = register_host('new-worker', 'mt5_readonly', 2, 1)
            BrokerTerminalTemplate.objects.create(host=host, broker='*', actor=self.root, size=100)
            reconcile()
            self.assertFalse(WindowsSeat.objects.filter(host=host).exists())
            agent = Worker.objects.create(label='fixture')
            HostConnection.objects.create(host=host,worker=agent)
            sync(host.pk, agent.pk, b'{"action":"list"}')
            self.assertTrue(WindowsSeat.objects.filter(account=account, host=host).exists())
            deliver()
            self.assertFalse(any(self.other.email in m.to for m in mail.outbox))
            mail.outbox.clear()
            history = '/controllers/hosting/requests/' + str(account.pk) + '/history/'
            self.assertContains(self.client.get(history), 'Reserved for this submitted account')
            self.assertContains(self.client.get(history), host.label)
            self.client.force_login(self.user)
            self.assertEqual(self.client.get(history).status_code, 403)
            process_pending()
            job.refresh_from_db()
            self.assertEqual((job.state,bytes(job.protected_details)), ('verifying',b''))
            enrollment = BrokerEnrollment.objects.get(account=account)
            self.assertEqual(enrollment.host_id, host.pk)
            self.assertEqual(host.used_slots(), 1)
            process_pending()
            self.assertFalse(mail.outbox)
            BrokerEnrollment.objects.filter(pk=account.pk).update(code='LIVE_LOGIN_VERIFIED',verified_at=self.now)
            process_pending()
            self.assertFalse(mail.outbox)
            type(account).objects.filter(pk=account.pk).update(partner_status='verified')
            PendingAccountSetup.objects.filter(pk=job.pk).update(retry_at=timezone.now())
            with patch('operations.pending_setup.send_mail', side_effect=ConnectionRefusedError('offline')):
                process_pending()
            job.refresh_from_db()
            self.assertEqual(job.state, 'connected')
            self.assertIsNone(job.completed_email_at)
            self.assertGreater(job.retry_at, timezone.now())
            PendingAccountSetup.objects.filter(pk=job.pk).update(retry_at=timezone.now())
            process_pending()
            process_pending()
            self.assertEqual([m.subject for m in mail.outbox], ['Your MT5 account is connected'])
            self.assertEqual(mail.outbox[0].to,[self.other.email])

    def test_owner_ends_trial_immediately_but_physical_slot_waits_for_worker(self):
        from billing.services import subscription_revision
        from billing.trial_schedule import adjust
        from .models import AccountRuntimeControl, AccountWorker, TrialTerminalRelease
        self.sub.trial_start = self.now - timedelta(days=1)
        self.sub.trial_end = self.now + timedelta(days=2)
        self.sub.save()
        account, _ = create_draft_account(self.user, payload('555123'))
        reserve(self.root, account.pk, self.template.pk)
        AccountRuntimeControl.objects.create(account=account, desired='running')
        changed, _ = adjust(self.root, self.sub.pk, action='end', confirmed=True,
                            expected_revision=subscription_revision(self.sub), reason='Requested by customer')
        self.assertEqual(AccountRuntimeControl.objects.get(pk=account.pk).desired, 'stopped')
        self.assertFalse(AccountWorker.objects.get(pk=account.pk).enabled)
        self.assertEqual(TrialTerminalRelease.objects.get(pk=account.pk).deadline, changed.trial_end)
        self.assertEqual(self.host.used_slots(), 1)

    def test_expired_trial_stops_only_its_worker_and_waits_for_remote_confirmation(self):
        from .trial_release import sweep, remote_jobs, claim_remote, confirm_remote
        from .models import AccountRuntimeControl, AccountWorker, ParkedTerminal
        from worker_gateway.security import Rejected
        self.sub.trial_start = self.now - timedelta(days=1)
        self.sub.trial_end = self.now + timedelta(seconds=30)
        self.sub.save()
        account, _ = create_draft_account(self.user, payload('555123'))
        prep = reserve(self.root, account.pk, self.template.pk)
        AccountRuntimeControl.objects.create(account=account, desired='running')
        sweep(self.sub.trial_end - timedelta(microseconds=1))
        self.assertFalse(remote_jobs(self.host).exists())
        sweep(self.sub.trial_end)
        sweep(self.sub.trial_end)
        self.assertEqual(AccountRuntimeControl.objects.get(pk=account.pk).desired, 'stopped')
        self.assertFalse(AccountWorker.objects.get(pk=account.pk).enabled)
        self.assertEqual(self.host.used_slots(), 1)
        receipt = remote_jobs(self.host).get()
        with transaction.atomic():
            claim_remote(self.host, account.pk, receipt.revision, self.sub.trial_end)
            confirm_remote(self.host, account.pk, receipt.revision, self.sub.trial_end)
        self.assertTrue(ParkedTerminal.objects.filter(slot=prep.slot).exists())
        self.assertEqual(self.host.used_slots(), 0)
        with transaction.atomic():
            self.assertEqual(confirm_remote(self.host, account.pk, receipt.revision, self.sub.trial_end), {'status':'RELEASED'})
        self.assertEqual(ParkedTerminal.objects.filter(slot=prep.slot).count(), 1)
        self.sub.trial_end += timedelta(days=1)
        self.sub.save()
        sweep(self.now)
        self.assertTrue(AccountWorker.objects.get(pk=account.pk).enabled)

    def test_imported_release_requires_correct_host_path_and_separate_confirmation(self):
        from .models import TerminalPreparation
        from .trial_release import sweep
        from .remote_hosts import sync
        from worker_gateway.models import HostConnection, Worker
        from worker_gateway.security import Rejected
        import json
        self.sub.trial_start,self.sub.trial_end = self.now-timedelta(days=1),self.now+timedelta(seconds=20)
        self.sub.save()
        account,_ = create_draft_account(self.user,payload('555127'))
        prep = reserve(self.root,account.pk,self.template.pk)
        TerminalPreparation.objects.filter(pk=account.pk).update(code='EXISTING_OBSERVER_PREPARED')
        agent = Worker.objects.create(label='authenticated')
        HostConnection.objects.create(host=self.host,worker=agent)
        sweep(self.sub.trial_end)
        def post(action, **data):
            return sync(self.host.pk, agent.pk, json.dumps(dict(action=action,**data)).encode())
        listing = post('list')
        self.assertNotIn('trial_releases',listing)
        record, = listing['imported_releases']
        record.pop('reason')
        with patch('operations.remote_hosts.timezone.now',return_value=self.sub.trial_end):
            with self.assertRaises(Rejected):
                post('claim_trial_release',account=record['account'],revision=record['revision'])
            with self.assertRaises(Rejected):
                post('claim_trial_import',**{**record,'path':record['path']+'wrong'})
            self.assertEqual(post('claim_trial_import',**record)['status'],'RELEASE_AUTHORIZED')
            self.assertEqual(self.host.used_slots(),1)
            for _ in range(2):
                self.assertEqual(post('confirm_trial_import',**record)['status'],'RELEASED')
            self.assertEqual(self.host.used_slots(),0)

    def test_settlement_during_claimed_shutdown_fences_reactivation_until_receipt(self):
        from .trial_release import claim_remote, confirm_remote, remote_jobs, sweep
        from .terminal_capacity import reclaim
        from .models import AccountWorker
        self.sub.trial_start = self.now - timedelta(days=1)
        self.sub.trial_end = self.now + timedelta(seconds=30)
        self.sub.save()
        account, _ = create_draft_account(self.user, paid_payload('555125'))
        reserve(self.root, account.pk, self.template.pk)
        now = self.sub.trial_end
        sweep(now)
        job = remote_jobs(self.host).get()
        with transaction.atomic():
            claim_remote(self.host, account.pk, job.revision, now)
        invoice = issue_invoice(self.sub.pk, at=now)
        settle_verified_invoice(invoice.pk, 'fixture-renew-during-shutdown', invoice.amount, invoice.currency, now)
        sweep(now)
        with self.assertRaisesMessage(ValidationError, 'finishing shutdown'):
            reclaim(account.pk)
        self.assertEqual(self.host.used_slots(), 1)
        with transaction.atomic():
            confirm_remote(self.host, account.pk, job.revision, now)
        sweep(now)
        self.assertTrue(AccountWorker.objects.get(pk=account.pk).enabled)
        self.assertTrue(reclaim(account.pk))
        with transaction.atomic():
            self.assertEqual(confirm_remote(self.host,account.pk,job.revision,now),{'status':'RELEASED'})
        self.assertEqual(self.host.used_slots(), 1)

    def test_downgrade_on_an_offline_host_requires_recent_flat_evidence_and_matching_receipt(self):
        from uuid import uuid4
        from billing.models import PackageAccountChoice
        from .models import AccountWorker, TrialTerminalRelease
        from .trial_release import claim_remote, confirm_remote, remote_jobs
        from worker_gateway.security import Rejected
        self.pay()
        account, _ = create_draft_account(self.user, paid_payload('555126'))
        reserve(self.root,account.pk,self.template.pk)
        PackageAccountChoice.objects.update_or_create(pk=account.pk, defaults={'hosting_retained':False})
        job = TrialTerminalRelease.objects.create(account=account, reason='downgrade', deadline=self.now)
        self.assertFalse(remote_jobs(self.host).exists())
        for facts, observed in [({'positions':1,'pending':0},self.now), ({'positions':0,'pending':1},self.now),
                ({'positions':0,'pending':0},self.now-timedelta(minutes=3))]:
            AccountWorker.objects.filter(pk=account.pk).update(snapshot=facts,last_success_at=observed,code='READ_ONLY_READY')
            with self.assertRaises(Rejected), transaction.atomic():
                claim_remote(self.host,account.pk,job.revision,self.now,'downgrade')
        self.assertEqual(self.host.used_slots(),1)
        AccountWorker.objects.filter(pk=account.pk).update(snapshot={'positions':0,'pending':0},last_success_at=self.now)
        with transaction.atomic():
            claim_remote(self.host,account.pk,job.revision,self.now,'downgrade')
        with self.assertRaises(Rejected),transaction.atomic():
            confirm_remote(self.host,account.pk,uuid4(),self.now,'downgrade')
        self.assertEqual(self.host.used_slots(),1)
        with transaction.atomic():
            for _ in range(2):
                self.assertEqual(confirm_remote(self.host,account.pk,job.revision,self.now,'downgrade')['status'],'RELEASED')
        self.assertEqual(self.host.used_slots(),0)

    def test_downgrade_unverified_private_preparation_can_be_released_without_starting_mt5(self):
        from billing.models import PackageAccountChoice
        from .trial_release import claim_remote,confirm_remote
        from .models import TrialTerminalRelease,AccountWorker
        self.pay()
        account, _ = create_draft_account(self.user,paid_payload('555129'))
        reserve(self.root,account.pk,self.template.pk)
        PackageAccountChoice.objects.update_or_create(pk=account.pk,defaults={'hosting_retained':False})
        job = TrialTerminalRelease.objects.create(account=account,reason='downgrade',deadline=self.now)
        self.assertIsNone(AccountWorker.objects.get(pk=account.pk).last_success_at)
        with transaction.atomic():
            claim_remote(self.host,account.pk,job.revision,self.now,'downgrade')
            confirm_remote(self.host,account.pk,job.revision,self.now,'downgrade')
        self.assertEqual(self.host.used_slots(),0)

    def test_offline_trial_release_claim_waits_for_a_concurrent_extension(self):
        from threading import Event
        from .trial_release import claim_remote, remote_jobs, sweep
        from worker_gateway.security import Rejected
        self.sub.trial_start = self.now-timedelta(days=1)
        self.sub.trial_end = self.now+timedelta(seconds=30)
        self.sub.save()
        account, _ = create_draft_account(self.user,payload('555199'))
        reserve(self.root,account.pk,self.template.pk)
        expired = self.sub.trial_end
        sweep(expired)
        revision = remote_jobs(self.host).get().revision
        started = Event()
        def reconnect():
            close_old_connections()
            try:
                with transaction.atomic():
                    started.set()
                    claim_remote(self.host,account.pk,revision,expired)
                return 'claimed'
            except Rejected:
                return 'stale'
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                sub = Subscription.objects.select_for_update().get(pk=self.sub.pk)
                future = pool.submit(reconnect)
                self.assertTrue(started.wait(5))
                sub.trial_end = expired+timedelta(days=1)
                sub.save(update_fields=['trial_end'])
            self.assertEqual(future.result(timeout=15),'stale')
        self.assertEqual(self.host.used_slots(),1)
        sweep(expired)
        self.assertFalse(remote_jobs(self.host).exists())

    def test_extended_trial_rejects_a_release_listed_before_the_extension(self):
        from .trial_release import sweep, claim_remote, remote_jobs
        from .models import AccountWorker
        from worker_gateway.security import Rejected
        self.sub.trial_start = self.now - timedelta(days=1)
        self.sub.trial_end = self.now + timedelta(seconds=30)
        self.sub.save()
        account, _ = create_draft_account(self.user, payload('555124'))
        reserve(self.root, account.pk, self.template.pk)
        at = self.sub.trial_end
        sweep(at)
        revision = remote_jobs(self.host).get().revision
        self.sub.trial_end = at + timedelta(days=2)
        self.sub.save()
        with self.assertRaises(Rejected), transaction.atomic():
            claim_remote(self.host, account.pk, revision, at)
        sweep(at)
        self.assertTrue(AccountWorker.objects.get(pk=account.pk).enabled)
        self.assertFalse(remote_jobs(self.host).exists())
        self.assertEqual(self.host.used_slots(), 1)

    def test_paid_customer_can_submit_from_https_form_and_reopen_receipt_when_fleet_is_full(self):
        from cryptography.fernet import Fernet
        from django.urls import reverse
        from trading.models import Broker
        from .models import PendingAccountSetup
        self.pay()
        sub = Subscription.objects.create(owner=self.other, package=self.plan, slots=2)
        inv = issue_invoice(sub.pk)
        settle_verified_invoice(inv.pk, 'paid-waiter', inv.amount, inv.currency, self.now)
        broker, _ = Broker.objects.get_or_create(name='Exness')
        self.client.force_login(self.other)
        data = paid_payload('882134')
        form = {**data, 'broker_id': str(broker.pk), 'password': 'synthetic-pw'}
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            response = self.client.post(reverse('account-register'), form, secure=True,
                                        HTTP_X_REQUESTED_WITH='XMLHttpRequest')
            self.assertEqual(response.status_code, 200, response.content)
            self.assertEqual(response.json()['status'], 'SETUP_WAITING')
            details = self.client.get(response.json()['url'])
            self.assertContains(details, 'Waiting for setup')
            self.assertNotContains(details, form['password'])
            receipt = self.client.get(reverse('registration-status', args=[data['request_id']]))
            self.assertEqual(receipt.json()['status'], 'SETUP_WAITING')
            self.assertTrue(PendingAccountSetup.objects.filter(account__owner=self.other).exists())
            self.client.force_login(self.user)
            self.assertEqual(self.client.get(reverse('registration-status', args=[data['request_id']])).status_code,404)

    def test_unstarted_paid_request_can_move_offline_reservation_without_moving_an_installation(self):
        from cryptography.fernet import Fernet
        from worker_gateway.models import HostConnection, Worker
        from .models import TerminalPreparation
        self.pay()
        self.host.heartbeat_at = self.now - timedelta(minutes=4)
        self.host.save(update_fields=['heartbeat_at'])
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            account, _ = create_draft_account(self.user, paid_payload('999101'), setup_password='fixture')
        host = register_host('pc-next', 'mt5_readonly', 1, 1)
        BrokerTerminalTemplate.objects.create(host=host, broker='*', actor=self.root, size=100)
        HostConnection.objects.create(host=host,worker=Worker.objects.create(label='pc-next'))
        host.heartbeat_at = timezone.now()
        host.save(update_fields=['heartbeat_at'])
        reconcile()
        self.assertFalse(WindowsSeat.objects.filter(account=account).exists())
        self.assertEqual(WindowsSeat.objects.filter(host=self.host, owner=self.user).count(), 2)
        resize_host(self.root,host.name,2,1)
        reconcile()
        self.assertEqual(WindowsSeat.objects.get(account=account).host, host)
        self.assertEqual(WindowsSeat.objects.filter(host=host, owner=self.user).count(), 2)
        self.assertFalse(TerminalPreparation.objects.filter(account=account).exists())

    def test_unassigned_paid_request_drops_staged_secret_on_payment_hold(self):
        from django.urls import reverse
        from cryptography.fernet import Fernet
        from .models import PendingAccountSetup
        from .pending_setup import process_pending
        self.pay()
        sub = Subscription.objects.create(owner=self.other, package=self.plan, slots=2)
        invoice = issue_invoice(sub.pk)
        settle_verified_invoice(invoice.pk, 'before-hold', invoice.amount, invoice.currency, self.now)
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            account, _ = create_draft_account(self.other, paid_payload('999102'), setup_password='fixture')
            self.assertFalse(WindowsSeat.objects.filter(account=account).exists())
            Subscription.objects.filter(pk=sub.pk).update(payment_hold=True)
            process_pending()
            job = PendingAccountSetup.objects.get(pk=account.pk)
            self.assertEqual((job.state, bytes(job.protected_details)), ('cancelled', b''))
            from .pending_setup import correct_pending
            with self.assertRaises(ValidationError):
                correct_pending(account, '999102', 'corrected')
            Subscription.objects.filter(pk=sub.pk).update(payment_hold=False)
            self.client.force_login(self.other)
            self.assertContains(self.client.get(reverse('account-connection', args=[account.pk])), 'Resume account setup')
            self.assertTrue(correct_pending(account, '999102', 'corrected'))
            job.refresh_from_db()
            self.assertEqual(job.state, 'waiting')
            self.assertTrue(job.protected_details)

    def test_drain_blocks_new_work_and_preserves_existing_use_and_bookings(self):
        from django.urls import reverse
        from .capacity import accepting_hosts
        from .models import TerminalPreparation
        self.pay()
        account, _ = create_draft_account(self.user, paid_payload('990015'))
        reserve(self.root, account.pk, self.template.pk)
        url = reverse('hosting-server', args=[self.host.pk])
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url, {'action':'drain'}).status_code, 403)
        self.client.force_login(self.root)
        self.assertContains(self.client.post(url, {'action':'drain'}, follow=True), 'New assignments paused')
        self.assertFalse(accepting_hosts().filter(pk=self.host.pk).exists())
        self.assertTrue(TerminalPreparation.objects.filter(account=account,slot__host=self.host).exists())
        self.assertEqual((self.host.used_slots(), self.host.bookings.count()), (1,1))
        self.assertContains(self.client.post(url, {'action':'resume-admission'}, follow=True), 'Ready for assignments')
        self.assertTrue(accepting_hosts().filter(pk=self.host.pk).exists())

    def test_concurrent_reconciliation_defers_both_submissions_until_package_fits(self):
        from cryptography.fernet import Fernet
        from .models import PendingAccountSetup
        from .pending_setup import process_pending
        from worker_gateway.models import HostConnection, Worker
        self.pay()
        sub = Subscription.objects.create(owner=self.other, package=self.plan, slots=2)
        inv = issue_invoice(sub.pk)
        settle_verified_invoice(inv.pk, 'concurrent-queue', inv.amount, inv.currency, self.now)
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            a, _ = create_draft_account(self.other, paid_payload('990011'), setup_password='fixture')
            b, _ = create_draft_account(self.other, paid_payload('990012'), setup_password='fixture')
            host = register_host('one-new-place', 'mt5_readonly', 1, 1)
            BrokerTerminalTemplate.objects.create(host=host, broker='*', actor=self.root, size=100)
            HostConnection.objects.create(host=host, worker=Worker.objects.create(label='fixture'))
            host.heartbeat_at = timezone.now()
            host.save(update_fields=['heartbeat_at'])
            def run(task):
                close_old_connections()
                try:
                    task()
                finally:
                    close_old_connections()
            with ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(run, [reconcile]*3))
                list(pool.map(run, [process_pending]*3))
            self.assertEqual((occupied(host), occupied(self.host)), (0, 2))
            self.assertEqual(PendingAccountSetup.objects.get(pk=a.pk).state, 'waiting')
            self.assertEqual(PendingAccountSetup.objects.get(pk=b.pk).state, 'waiting')
            resize_host(self.root,host.name,2,1)
            with ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(run, [reconcile]*3))
                list(pool.map(run, [process_pending]*3))
            self.assertEqual((occupied(host), occupied(self.host)), (2, 2))
            self.assertEqual(PendingAccountSetup.objects.filter(pk__in=[a.pk,b.pk],state='verifying').count(),2)
