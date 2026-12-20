from tests.partner_fixtures import eligible_partner_report
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
import json
from threading import Barrier
from unittest.mock import patch
from uuid import UUID, uuid4

from django.core import mail
from django.core.management import call_command, CommandError
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from billing.models import BillingAudit, PackageVersion, Subscription
from trading.services import create_draft_account
from trading.tests import KEY, paid_payload
from worker_gateway.models import HostConnection, Worker
from . import test_capacity_reservations as reservations
from .capacity import reconcile
from .capacity_alerts import deliver
from .distribution import distribute, review
from .host_setup import resize_host
from .models import BrokerTerminalTemplate, CapacityNotice, CapacitySettings, WindowsSeat, WorkerHost
from .placement import choose
from .provisioning import reserve


class LayoutTests(SimpleTestCase):
    def test_existing_servers_fill_in_registration_order_not_account_order(self):
        result = choose(5, {'first':2, 'second':2}, Counter({'second':1, 'first':1}), Counter(), review=True)
        self.assertEqual(result.layout, {'first':3,'second':2})

    def test_matches_exhaustive_fifo_and_minimum_host_reference(self):
        from itertools import combinations, product
        for sizes in product(range(4), repeat=4):
            free = dict(enumerate(sizes))
            options = [group for n in range(1,5) for group in combinations(free, n)]
            for target in range(1, 9):
                expected = next((group for group in options if sum(free[h] for h in group) >= target), ())
                result = choose(target, free, Counter(), Counter(), review=True)
                self.assertEqual(tuple(result.layout), expected, (sizes,target))
                self.assertEqual(sum(result.layout.values()), target if expected else 0)
                self.assertTrue(all(0 < n <= free[h] for h,n in result.layout.items()))

    def test_fifo_among_minimum_server_plans(self):
        for rooms, expected in [([3,4,2], {1:3,2:2}), ([1,2,3], {2:2,3:3}), ([1,1,1], {}),
                                ([1,2,6,7], {3:5}), ([1,2,2], {1:1,2:2,3:2})]:
            with self.subTest(rooms=rooms):
                free = dict(enumerate(rooms, 1))
                result = choose(5, free, Counter(), Counter(), review=True)
                self.assertEqual(result.layout, expected)
                auto = choose(5, free, Counter(), Counter())
                self.assertLessEqual(len(auto.layout), 1)


def add_host(root, name, size, **kwargs):
    host = WorkerHost.objects.create(name=name, capacity=size, mode='mt5_readonly',
                                     heartbeat_at=timezone.now(), **kwargs)
    BrokerTerminalTemplate.objects.create(host=host, broker='*', actor=root, size=100)
    HostConnection.objects.create(host=host, worker=Worker.objects.create(label=name))
    return host


@override_settings(LOCAL_MT5_NODE='host-a', CAPACITY_HOSTLESS_FIXTURE=False, REQUIRE_ROOT_MFA=False,
                   REQUIRE_VERIFIED_EMAIL=False, ACCOUNT_FINGERPRINT_KEY=KEY)
@eligible_partner_report
class GroupPlacementTests(TransactionTestCase):
    setUp = reservations.ReservationTests.setUp
    pay = reservations.ReservationTests.pay

    def pending(self):
        return CapacityNotice.objects.get(owner=self.user, stage='payment', resolved_at=None)

    def fragmented(self):
        resize_host(self.root, self.host.name, 1, 2)
        second = add_host(self.root, 'second', 1)
        self.pay()
        return second, self.pending()

    def test_first_registered_even_with_smaller_capacity_and_higher_uuid(self):
        newer = add_host(self.root, 'aaa', 10, id=UUID(int=1))
        self.assertGreater(self.host.pk, newer.pk)
        self.host.refresh_from_db()
        self.assertLess(self.host.registration_order, newer.registration_order)
        self.pay()
        self.assertEqual(WindowsSeat.objects.filter(host=self.host, owner=self.user).count(), 2)
        account, _ = create_draft_account(self.user, paid_payload())
        self.assertEqual(account.windowsseat.host_id, self.host.pk)

    def test_only_whole_fit_moves_waiting_group_without_approval(self):
        second, item = self.fragmented()
        preview = review(self.root, item.pk)
        self.assertEqual(preview['state'], 'split')
        self.assertFalse(WindowsSeat.objects.exists())
        with self.assertRaises(ValidationError):
            create_draft_account(self.user, paid_payload())
        WorkerHost.objects.filter(pk=second.pk).update(capacity=2)
        with self.assertRaises(ValidationError):
            distribute(self.root, item.pk, preview['token'])
        self.assertFalse(WindowsSeat.objects.exists())
        reconcile()
        self.assertEqual(WindowsSeat.objects.filter(host=second).count(), 2)
        self.assertFalse(CapacityNotice.objects.filter(resolved_at=None, stage='payment').exists())

    def test_owner_registration_prefers_home_and_never_silently_splits(self):
        from trading.models import Broker
        Broker.objects.create(name='Exness')
        second = add_host(self.root,'second',1)
        def details(number):
            return dict(paid_payload(), request_id=str(uuid4()), login=str(900000+number),label=f'Owner {number}')
        for n in [1,2]:
            account, _ = create_draft_account(self.root, details(n))
            self.assertEqual(account.windowsseat.host_id, self.host.pk)
        self.client.force_login(self.root)
        page = self.client.get(reverse('account-register'))
        self.assertContains(page, 'name="placement_approval"')
        token = page.context['placement']['token']
        third = details(3)
        with self.assertRaises(ValidationError):
            create_draft_account(self.root, third)
        with self.assertRaises(ValidationError):
            create_draft_account(self.root, third, placement_approval=token)
        third['request_id'] = page.context['form']['request_id']
        form = dict(third, broker_id=str(Broker.objects.get(name='Exness').pk), password='fixture',
                    placement_approval=token)
        with patch('operations.account_onboarding.connect_registered', return_value={'status':'REMOTE_VERIFICATION_PENDING'}):
            response = self.client.post(reverse('account-register'), form, secure=True,
                                        HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 200, response.content)
        account = self.root.tradingaccount_set.get(creation_request_id=third['request_id'])
        self.assertEqual(account.windowsseat.host_id, second.pk)
        _, created = create_draft_account(self.root, third, placement_approval=token)
        self.assertFalse(created)
        self.assertEqual(WindowsSeat.objects.filter(owner=self.root).count(), 3)
        self.assertEqual(CapacityNotice.objects.get(stage='distribution').owner, self.root)

    def test_uninstalled_owner_reservations_can_move_together(self):
        resize_host(self.root, self.host.name, 1, 2)
        first, _ = create_draft_account(self.root, paid_payload('770001'))
        self.assertEqual(first.windowsseat.host_id, self.host.pk)
        newer = add_host(self.root, 'larger', 2)
        create_draft_account(self.root, dict(paid_payload('770002'),label='New owner account'))
        self.assertEqual(WindowsSeat.objects.filter(owner=self.root, host=newer).count(), 2)
        self.assertFalse(CapacityNotice.objects.filter(stage='distribution').exists())

    def test_review_is_scoped_and_commits_once_with_outbox(self):
        CapacitySettings.objects.create(pk=1, telegram_enabled=True, telegram_chat='12345\n67890')
        second, item = self.fragmented()
        url = reverse('hosting-placement', args=[item.pk])
        with self.assertRaises(PermissionDenied):
            review(self.user, item.pk)
        self.client.force_login(self.user)
        self.assertIn(self.client.post(url).status_code, (302,403))
        self.client.force_login(self.root)
        self.assertContains(self.client.get(reverse('hosting-overview')), url)
        response = self.client.get(url)
        self.assertContains(response, 'Allocate across multiple servers')
        token = response.context['placement']['token']
        self.assertEqual(self.client.post(url, {'approval':'forged'}).status_code, 409)
        self.assertFalse(WindowsSeat.objects.exists())
        self.assertRedirects(self.client.post(url, {'approval':token}), reverse('hosting-overview'))
        self.assertEqual(self.client.post(url, {'approval':token}).status_code, 409)
        reconcile()
        self.assertCountEqual(WindowsSeat.objects.values_list('host_id',flat=True), [self.host.pk,second.pk])
        audit = BillingAudit.objects.get(action='allocate_across_servers')
        self.assertEqual((audit.actor_id, audit.subscription_id), (self.root.pk, self.sub.pk))
        event = CapacityNotice.objects.get(stage='distribution')
        self.assertEqual(event.allocation, audit.after)
        archive = reverse('hosting-placement',args=[event.pk])
        self.assertContains(self.client.get(reverse('capacity-alerts')), archive)
        history = self.client.get(archive)
        self.assertContains(history, 'Approved distribution')
        self.assertNotContains(history, 'Allocate across multiple servers')
        self.assertEqual(self.client.post(archive, {'approval':token}).status_code, 409)
        self.assertEqual(event.deliveries.count(), 3)
        with patch('operations.capacity_alerts.send_telegram') as send:
            deliver()
            deliver()
        sent = [call.args for call in send.call_args_list if 'owner approved' in call.args[0]]
        self.assertCountEqual([chat for body, chat in sent], ['12345', '67890'])
        for body, chat in sent:
            self.assertNotIn(self.user.email, body)
        self.assertEqual(len([m for m in mail.outbox if 'Multi-server' in m.subject]), 1)
        self.assertFalse(event.deliveries.filter(sent_at=None).exists())

    def test_no_fragment_on_shortage_or_disconnection(self):
        second, item = self.fragmented()
        preview = review(self.root, item.pk)
        WorkerHost.objects.filter(pk=second.pk).update(draining=True)
        current = review(self.root, item.pk)
        self.assertEqual((current['state'], current['token']), ('waiting',''))
        with self.assertRaises(ValidationError):
            distribute(self.root, item.pk, preview['token'])
        self.assertFalse(WindowsSeat.objects.exists())

    def test_cli_uses_same_permission_review_and_stale_checks(self):
        _, item = self.fragmented()
        def command(action, user, **options):
            output = StringIO()
            call_command('product_host_setup', action, owner=user.username, notice=item.pk,
                         stdout=output, **options)
            return json.loads(output.getvalue())
        with self.assertRaises(CommandError):
            command('review-placement', self.user)
        plan = command('review-placement', self.root)
        self.assertEqual(plan['token'], review(self.root, item.pk)['token'])
        completed = command('allocate-across-servers', self.root, approval=plan['token'])
        self.assertEqual(completed['servers'],plan['servers'])
        with self.assertRaises(CommandError):
            command('allocate-across-servers', self.root, approval=plan['token'])

    def test_local_compose_routes_native_setup_and_remote_setup_separately(self):
        from cryptography.fernet import Fernet
        from .models import PendingAccountSetup
        from .pending_setup import dispatch, process_pending
        second, item = self.fragmented()
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            local, remote = [create_draft_account(self.user, paid_payload(str(890000+i)), setup_password='fixture')[0]
                             for i in range(2)]
            distribute(self.root, item.pk, review(self.root, item.pk)['token'])
            reconcile()
            self.assertEqual(WindowsSeat.objects.get(account=local).host, self.host)
            self.assertEqual(WindowsSeat.objects.get(account=remote).host, second)
            with self.settings(LOCAL_COMPOSE=True, LOCAL_COMPOSE_CONTAINER=True):
                dispatch(local.pk, timezone.now())
                process_pending(limit=1, notifications=False)
            self.assertEqual(PendingAccountSetup.objects.get(pk=remote.pk).state, 'verifying')
            self.assertEqual(PendingAccountSetup.objects.get(pk=local.pk).state, 'waiting')
            with patch('operations.pending_setup.dispatch') as claim:
                process_pending(limit=1, notifications=False, native_only=True)
                self.assertEqual(claim.call_args.args[0], local.pk)
                self.assertTrue(claim.call_args.kwargs['native_only'])

    @override_settings(LOCAL_COMPOSE=True)
    def test_linux_owner_registration_waits_for_windows_without_creating_capacity_alert(self):
        from cryptography.fernet import Fernet
        from .models import PendingAccountSetup
        from .pending_setup import correct_pending, process_pending, package_covers_setup
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode(), LOCAL_COMPOSE_CONTAINER=True):
            details = dict(paid_payload('890012'), request_id=str(uuid4()))
            account, _ = create_draft_account(self.root, details, setup_password='fixture-setup')
            self.assertTrue(package_covers_setup(account, None, timezone.now()))
            with self.assertRaises(ValidationError):
                correct_pending(account, '999999', 'fixture')
            self.assertTrue(correct_pending(account, '890012', 'fixture-updated'))
            process_pending(notifications=False)
            job = PendingAccountSetup.objects.get(pk=account.pk)
            self.assertEqual(job.state, 'waiting')
            self.assertNotIn(b'fixture', bytes(job.protected_details))
            self.assertFalse(CapacityNotice.objects.filter(owner=self.root).exists())
            self.assertEqual(account.windowsseat.host, self.host)

    def test_owner_approval_dispatches_already_submitted_accounts_once(self):
        from cryptography.fernet import Fernet
        from .models import PendingAccountSetup, SetupPlacementEvent
        from .pending_setup import process_pending
        second, item = self.fragmented()
        # Both hosts use the remote preparation protocol in this isolated test.
        HostConnection.objects.create(host=self.host,worker=Worker.objects.create(label='remote-first'))
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            accounts = [create_draft_account(self.user, paid_payload(str(880000+i)), setup_password='fixture')[0]
                        for i in range(2)]
            self.assertFalse(WindowsSeat.objects.exists())
            distribute(self.root, item.pk, review(self.root, item.pk)['token'])
            reconcile()
            self.assertEqual(SetupPlacementEvent.objects.count(),2)
            self.assertCountEqual(WindowsSeat.objects.values_list('account_id', 'host_id'),
                                  [(accounts[0].pk,self.host.pk),(accounts[1].pk,second.pk)])
            process_pending()
            self.assertEqual(PendingAccountSetup.objects.filter(state='verifying').count(),2)
            self.assertEqual(self.host.used_slots(),1)
            self.assertEqual(second.used_slots(),1)

    def test_two_concurrent_confirmations_only_one_audit(self):
        _, item = self.fragmented()
        token = review(self.root, item.pk)['token']
        start = Barrier(2)
        def approve():
            close_old_connections()
            try:
                start.wait(timeout=20)
                distribute(self.root, item.pk, token)
                return True
            except ValidationError:
                return False
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual([f.result(timeout=40) for f in [pool.submit(approve) for _ in range(2)]],
                                  [True, False])
        self.assertEqual(BillingAudit.objects.filter(action='allocate_across_servers').count(), 1)
        self.assertEqual(WindowsSeat.objects.count(), 2)

    def test_expansion_respects_existing_terminal_and_controlled_transfer(self):
        self.pay()
        account, _ = create_draft_account(self.user, paid_payload())
        reserve(self.root, account.pk, self.template.pk)
        larger = add_host(self.root, 'larger', 3)
        plan = PackageVersion.objects.create(name='Three', mode='fixed', bundle_size=3, price=75)
        Subscription.objects.filter(pk=self.sub.pk).update(slots=3, package=plan)
        reconcile()
        result = review(self.root, self.pending().pk)
        self.assertEqual((result['state'], result['token']), ('transfer',''))
        self.assertEqual(result['servers'][0]['name'], larger.name)
        self.assertEqual(self.host.used_slots(), 1)
        self.assertFalse(WindowsSeat.objects.filter(host=larger).exists())
        resize_host(self.root, self.host.name, 3, 2)
        self.assertEqual(WindowsSeat.objects.filter(host=self.host).count(), 2)
        self.assertFalse(CapacityNotice.objects.filter(stage='payment',resolved_at=None).exists())

    def test_paged_distribution_preview_does_not_reserve_anything(self):
        resize_host(self.root, self.host.name, 1, 2)
        for i in range(10):
            add_host(self.root, f'node-{i:02}', 1)
        self.sub.package = PackageVersion.objects.create(name='Eleven', mode='fixed', bundle_size=11, price=155)
        self.sub.slots = 11
        self.sub.save()
        self.pay()
        self.client.force_login(self.root)
        url = reverse('hosting-placement', args=[self.pending().pk])
        page = self.client.get(url, {'page':2})
        self.assertContains(page, 'node-09')
        self.assertNotContains(page, 'node-08')
        self.assertEqual(page.context['paging']['start'], 11)
        self.assertFalse(WindowsSeat.objects.exists())
