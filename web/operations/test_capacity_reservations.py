from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import close_old_connections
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


@override_settings(CAPACITY_HOSTLESS_FIXTURE=False, REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False,
                   ACCOUNT_FINGERPRINT_KEY=KEY, EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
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

    def pay(self):
        inv = issue_invoice(self.sub.pk)
        return settle_verified_invoice(inv.pk, 'test-manual-reference', inv.amount, inv.currency, self.now)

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
        account,_=create_draft_account(self.user,paid_payload())
        reserve(self.root,account.pk,self.template.pk)
        self.client.force_login(self.root)
        def summary():
            page=self.client.get('/controllers/capacity/')
            row=next(r for r in page.context['customer_rows'] if r['user']==self.user)
            return (row['limit'],row['registered'],row['can_add'],row['waiting'])
        self.assertEqual(summary(),(4,1,2,1))
        resize_host(self.root,self.host.name,6,5)
        self.assertEqual(summary(),(4,1,3,0))
        self.assertEqual(WindowsSeat.objects.count(),2)  # Reading a preview does not book seats.
        self.host.enabled=False
        self.host.save(update_fields=['enabled'])
        self.assertEqual(summary(),(4,1,0,3))

    def test_shortage_does_not_reject_receipt_and_fills_after_expansion(self):
        resize_host(self.root, self.host.name, 1, 2)
        inv = self.pay()
        self.assertTrue(inv.paid_at)
        self.assertEqual(WindowsSeat.objects.count(), 1)
        self.assertTrue(CapacityNotice.objects.filter(stage='payment', resolved_at=None).exists())
        resize_host(self.root, self.host.name, 2, 1)
        reconcile()
        self.assertEqual(WindowsSeat.objects.count(), 2)
        self.assertFalse(CapacityNotice.objects.filter(resolved_at=None).exists())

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
                         (self.user.email,1,1,0))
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
        self.assertFalse(any(self.other.email in message.to for message in mail.outbox))
        extra = register_host('host-b', 'mt5_readonly', 3, 1)
        BrokerTerminalTemplate.objects.create(host=extra, broker='*', actor=self.root, size=100)
        reconcile()
        self.assertEqual(WindowsSeat.objects.filter(host=self.host,owner=self.user).count(), 2)
        self.assertEqual(WindowsSeat.objects.filter(host=extra,owner=self.other).count(), 3)
        reconcile()
        with patch('operations.capacity_alerts.send_mail', side_effect=OSError('offline')):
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
        self.assertTrue(CapacityNotice.objects.filter(owner=self.other,stage='payment',resolved_at=None).exists())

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
        CapacitySettings.objects.create(pk=1, extra_emails='ops@example.test\nowner@example.test', telegram_chat='-12345')
        check_signup(self.other)
        check_signup(self.other)
        self.assertEqual(CapacityNotice.objects.filter(stage='signup').count(), 1)
        self.assertEqual(CapacityDelivery.objects.count(), 3)
        with patch('operations.capacity_alerts.http.urlopen', side_effect=OSError('offline')), self.settings(CAPACITY_TELEGRAM_BOT_TOKEN='test'):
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
                                                    'telegram_chat':'-12345'})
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
        CapacitySettings.objects.create(pk=1, telegram_chat='-12345')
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
