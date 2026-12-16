from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from operations.fleet import register_host
from operations.models import BrokerTerminalTemplate, ServerHealthCheck, WorkerHost
from worker_gateway.models import HostConnection, Worker


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False, LOCAL_MT5_NODE='main-test',
                   REMOTE_WORKER_ORIGIN='https://gateway.example.test:18445', LOCAL_COMPOSE_CONTAINER=False,
                   NOWPAYMENTS_ENVIRONMENT='production', NOWPAYMENTS_ENABLED=True)
class ConnectionGuideTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.url = reverse('hosting-guide')
        cls.owner = get_user_model().objects.create(username='guide-owner', email='owner@example.test', is_superuser=True)
        cls.user = get_user_model().objects.create(username='guide-user', email='customer@example.test')

    @override_settings(GUIDE_LINUX_IP='192.0.2.4', GUIDE_LINUX_HOST='ubuntu-example',
                       GUIDE_LINUX_HOST_KEY='SHA256:' + 'A'*43, GUIDE_WINDOWS_IP='192.0.2.5',
                       GUIDE_WINDOWS_HOST='win-example', GUIDE_WINDOWS_THUMBPRINT='a'*40)
    def test_server_access_requires_owner_session_and_has_private_navigation(self):
        url = reverse('server-access')
        self.assertRedirects(self.client.get(url), '/login/', fetch_redirect_response=False)
        self.client.force_login(self.user)
        for staff in (False, True):
            self.user.is_staff = staff
            self.user.save(update_fields=['is_staff'])
            denied = self.client.get(url)
            self.assertEqual(denied.status_code, 403)
            self.assertNotContains(denied, '192.0.2.', status_code=403)
            self.assertNotContains(self.client.get('/overview/'), url)
        self.client.force_login(self.owner)
        with override_settings(REQUIRE_ROOT_MFA=True):
            self.assertRedirects(self.client.get(url), '/login/', fetch_redirect_response=False)
        self.assertEqual(self.client.post(url).status_code, 405)
        page = self.client.get(url, {'host': 'attacker.invalid'})
        self.assertIn('no-store', page['Cache-Control'])
        self.assertContains(page, 'plink.exe -ssh -share -P 22 -hostkey "SHA256:' + 'A'*43 + '" root@192.0.2.4')
        self.assertContains(page, 'plink.exe -shareexists -ssh -P 22 root@192.0.2.4')
        self.assertContains(page, 'mstsc /v:192.0.2.5 /prompt')
        self.assertContains(page, 'win-example')
        self.assertContains(page, 'a'*40)
        self.assertNotContains(page, 'attacker.invalid')
        self.assertEqual([i['label'] for i in page.context['panel_nav'] if i['active']], ['Server access'])
        self.assertContains(self.client.get(self.url), url)

    @override_settings(GUIDE_LINUX_IP='192.0.2.4 | echo invalid', GUIDE_LINUX_HOST='ubuntu-example',
                       GUIDE_LINUX_HOST_KEY='SHA256:' + 'A'*43, GUIDE_WINDOWS_IP='192.0.2.5',
                       GUIDE_WINDOWS_HOST='win-example', GUIDE_WINDOWS_THUMBPRINT='')
    def test_server_access_omits_unsafe_or_incomplete_commands(self):
        self.client.force_login(self.owner)
        page = self.client.get(reverse('server-access'))
        self.assertContains(page, 'Linux details unavailable')
        self.assertContains(page, 'Windows details unavailable')
        for text in ('plink.exe -ssh', 'mstsc /v:', 'echo invalid', '192.0.2.5'):
            self.assertNotContains(page, text)

    def test_owner_only_read_only_and_environment_specific(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        self.assertEqual(self.client.get(self.url, {'machine':'pc2'}).status_code, 403)
        self.assertNotContains(self.client.get('/overview/'), self.url)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.url).status_code, 405)
        page = self.client.get(self.url)
        self.assertIn('no-store', page['Cache-Control'])
        self.assertContains(page, 'gateway.example.test')
        self.assertContains(page, '-Port 18445')
        for text in ('docker compose', 'reset_sandbox_customer', 'Simulate full payment', '127.0.0.1'):
            self.assertNotContains(page, text)
        with self.settings(DEBUG=True, LOCAL_COMPOSE_CONTAINER=True, NOWPAYMENTS_ENVIRONMENT='sandbox',
                           REMOTE_WORKER_ORIGIN='https://wrong.test:badport'):
            page = self.client.get(self.url)
            self.assertContains(page, 'Simulate full payment')
            self.assertContains(page, 'reset_sandbox_customer')
            self.assertNotContains(page, 'wrong.test')

    def test_machine_lookup_distinguishes_new_paired_offline_paused_and_ready(self):
        self.client.force_login(self.owner)
        def destination(machine='PC2'):
            return self.client.get(self.url, {'machine':machine}).context['step']
        self.assertEqual(destination(), 'register-server')
        host = register_host('pc2','mt5_readonly',1,1)
        self.assertEqual(destination(), 'pair')
        worker = Worker.objects.create(label='paired')
        HostConnection.objects.create(host=host, worker=worker, enrolled_at=timezone.now())
        self.assertEqual(destination(), 'reconnect')
        host.heartbeat_at = timezone.now()-timedelta(seconds=100)
        host.save(update_fields=['heartbeat_at'])
        self.assertEqual(destination(), 'reconnect')
        host.heartbeat_at = timezone.now()
        host.save(update_fields=['heartbeat_at'])
        self.assertEqual(destination(), 'assign')
        BrokerTerminalTemplate.objects.create(host=host, actor=self.owner, broker='*', size=10, sha256='a'*64)
        self.assertEqual(destination(), 'verify')
        host.draining = True
        host.save(update_fields=['draining'])
        self.assertEqual(destination(), 'assign')
        worker.active = False
        worker.save(update_fields=['active'])
        self.assertEqual(destination(), 'reconnect')
        local = register_host('main-test','mt5_readonly',1,1)
        self.assertEqual(destination('main-test'), 'reconnect')
        WorkerHost.objects.filter(pk=local.pk).update(heartbeat_at=timezone.now())
        self.assertEqual(destination('main-test'), 'assign')
        self.assertEqual(destination('other-pc'), 'register-server')
        self.assertEqual(WorkerHost.objects.count(), 2)
        self.assertFalse(ServerHealthCheck.objects.exists())
        self.assertEqual(HostConnection.objects.get(host=host).worker_id,worker.pk)
