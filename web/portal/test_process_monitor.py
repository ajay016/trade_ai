from datetime import timedelta
import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from billing.models import BillingAudit
from operations.fleet import register_host
from operations.models import AccountWorker, ServerHealthCheck, TerminalSlot
from operations.remote_hosts import sync
from operations.server_health import request_check
from trading.models import TradingAccount
from worker_gateway.models import HostConnection, Worker


def monitored_server(name, account):
    host = register_host(name, 'mt5_readonly', 20, 1)
    host.heartbeat_at = timezone.now()
    host.save(update_fields=['heartbeat_at'])
    HostConnection.objects.create(host=host, worker=Worker.objects.create(label=name))
    attach(host, account, 'slot-00')
    return host


def attach(host, account, name):
    slot = TerminalSlot.objects.create(host=host, name=name, terminal_path=f'{name}/terminal64.exe',
                                       broker='Exness', server='Trial')
    AccountWorker.objects.create(account=account, slot=slot)


def respond(host, opened):
    worker_id = HostConnection.objects.get(host=host).worker_id
    challenge = sync(host.pk, worker_id, b'{"action":"list"}')['health_check']
    message = dict(action='health_report', challenge=challenge, facts=dict(
        agent='1.4', python='3.13.17', template_sha256=None, open_accounts=opened))
    sync(host.pk, worker_id, json.dumps(message).encode())


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False, LOCAL_MT5_NODE='local')
class ProcessMonitorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create(username='owner', email='owner@example.test', is_superuser=True)
        cls.customer = get_user_model().objects.create(username='user', email='user@example.test', is_staff=True)
        cls.account = TradingAccount.objects.create(owner=cls.customer, label='Demo A', broker='Exness')
        cls.host = monitored_server('remote-a', cls.account)
        cls.server = reverse('hosting-server', args=[cls.host.pk])
        cls.inventory = reverse('host-terminals')
        cls.action = {'action': 'refresh-processes'}

    def setUp(self):
        self.client.force_login(self.owner)

    def test_refresh_needs_owner_csrf_and_post(self):
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(self.owner)
        for url in (self.server, self.inventory):
            self.assertContains(self.client.get(url, self.action), 'data-process-monitor')
            self.assertEqual(protected.post(url, self.action).status_code, 403)
        self.client.force_login(self.customer)
        for url in (self.server, self.inventory):
            self.assertEqual(self.client.post(url, self.action).status_code, 403)
        self.assertFalse(ServerHealthCheck.objects.exists())

    def test_requests_shared_between_pages_and_manual_check(self):
        self.assertContains(self.client.post(self.server, self.action), 'data-process-pending')
        first = ServerHealthCheck.objects.get(host=self.host)
        self.assertContains(self.client.post(self.inventory, self.action), 'data-process-pending')
        self.assertEqual(request_check(self.owner, self.host.pk).challenge, first.challenge)
        respond(self.host, [str(self.account.pk)])
        for url in (self.server, self.inventory):
            response = self.client.post(url, self.action)
            self.assertContains(response, 'Open at ')
            self.assertNotContains(response, 'data-process-pending')
            self.assertNotContains(response, '<html')
            self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(request_check(self.owner, self.host.pk, automatic=True).challenge, first.challenge)
        self.assertFalse(BillingAudit.objects.filter(action='server_health_requested').exists())
        self.assertNotEqual(request_check(self.owner, self.host.pk).challenge, first.challenge)
        respond(self.host, [])
        self.assertContains(self.client.post(self.server, self.action), 'Closed at ')

    def test_stale_pre_assignment_incomplete_and_offline_do_not_imply_closed(self):
        check = request_check(self.owner, self.host.pk)
        respond(self.host, None)
        self.assertContains(self.client.post(self.server, self.action), 'data-process-cell>Unknown')
        checks = ServerHealthCheck.objects.filter(host=self.host)
        checks.update(requested_at=self.account.created_at - timedelta(seconds=1), facts={'open_accounts': []})
        self.assertNotContains(self.client.get(self.server), 'Closed at ')
        old = timezone.now() - timedelta(hours=2)
        checks.update(requested_at=old, reported_at=old)
        self.assertNotContains(self.client.get(self.inventory), 'Closed at ')
        self.assertContains(self.client.post(self.inventory, self.action), 'data-process-pending')
        self.assertNotEqual(checks.get().challenge, check.challenge)
        checks.update(requested_at=old)
        self.host.heartbeat_at = old
        self.host.save(update_fields=['heartbeat_at'])
        self.assertContains(self.client.post(self.server, self.action), 'data-process-cell>Unknown')
        self.assertEqual(checks.get().requested_at, old)
        self.host.heartbeat_at = timezone.now()
        self.host.save(update_fields=['heartbeat_at'])
        self.assertContains(self.client.post(self.server, self.action), 'data-process-pending')

    def test_only_visible_hosts_polled_with_later_page_and_filter(self):
        for index in range(1, 11):
            account = TradingAccount.objects.create(owner=self.customer, label=f'Demo {index}', broker='Exness')
            attach(self.host, account, f'slot-{index:02}')
        other = TradingAccount.objects.create(owner=self.customer, label='Other', broker='Exness')
        host = monitored_server('remote-b', other)
        response = self.client.post(self.inventory + '?slot_page=2&slot_search=Demo', self.action)
        self.assertContains(response, 'Demo 10')
        self.assertNotContains(response, 'Demo A')
        self.assertContains(response, 'slot_search=Demo')
        self.assertFalse(ServerHealthCheck.objects.filter(host=host).exists())
        response = self.client.post(self.server + '?page=2&q=Demo', self.action)
        self.assertContains(response, 'Demo 10')
        self.assertNotContains(response, 'Demo A')
        self.assertContains(self.client.post(self.inventory + '?machine=remote-b', self.action), 'Other')
        self.assertTrue(ServerHealthCheck.objects.filter(host=host).exists())

    def test_replacement_is_never_marked_closed_by_previous_accounts_report(self):
        self.client.post(self.server, self.action)
        respond(self.host, [str(self.account.pk)])
        self.assertContains(self.client.get(self.server), 'Open at ')
        slot = AccountWorker.objects.get(account=self.account).slot
        AccountWorker.objects.filter(account=self.account).update(slot=None)
        replacement = TradingAccount.objects.create(owner=self.customer, label='Replacement', broker='Exness')
        AccountWorker.objects.create(account=replacement, slot=slot)
        response = self.client.post(self.server, self.action)
        self.assertContains(response, 'Replacement')
        self.assertNotContains(response, 'Demo A')
        self.assertContains(response, 'data-process-cell>Unknown')
        self.host.draining = True
        self.host.save(update_fields=['draining'])
        old = timezone.now() - timedelta(minutes=1)
        ServerHealthCheck.objects.filter(host=self.host).update(requested_at=old, reported_at=old)
        self.assertContains(self.client.post(self.server, self.action), 'data-process-pending')
        respond(self.host, [str(replacement.pk)])
        self.assertContains(self.client.post(self.server, self.action), 'Open at ')
