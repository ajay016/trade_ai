from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from config.local_tunnel import LocalTunnelMiddleware


@override_settings(LOCAL_NGROK_HOST='example.ngrok-free.dev', ALLOWED_HOSTS=['example.ngrok-free.dev', 'localhost'])
class LocalTunnelTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

        def report_scheme(request):
            response = HttpResponse(request.scheme)
            response.set_cookie('csrftoken', 'fixture')
            return response

        self.handler = LocalTunnelMiddleware(report_scheme)
        self.host = 'example.ngrok-free.dev'

    def test_loopback_agent_https(self):
        request = self.factory.post('/', HTTP_HOST=self.host, HTTP_X_FORWARDED_PROTO='https')
        response = self.handler(request)
        self.assertEqual(response.content, b'https')
        self.assertTrue(response.cookies['csrftoken']['secure'])

    def test_direct_http_submission_rejected(self):
        for value in ('', 'http', 'https, http'):
            with self.subTest(value=value):
                request = self.factory.post('/', HTTP_HOST=self.host, HTTP_X_FORWARDED_PROTO=value)
                self.assertEqual(self.handler(request).status_code, 400)

    def test_insecure_navigation_offers_https_before_credentials(self):
        request = self.factory.get('/accounts/?q=1', HTTP_HOST=self.host, HTTP_X_FORWARDED_PROTO='http')
        response = self.handler(request)
        self.assertEqual(response['Location'], 'https://' + self.host + '/accounts/?q=1')

    def test_only_exact_host_and_local_peer(self):
        remote = self.factory.post('/', HTTP_HOST=self.host, REMOTE_ADDR='192.0.2.1', HTTP_X_FORWARDED_PROTO='https')
        self.assertEqual(self.handler(remote).status_code, 400)
        local = self.factory.post('/', HTTP_HOST='localhost', HTTP_X_FORWARDED_PROTO='https')
        self.assertEqual(self.handler(local).content, b'http')
        with self.settings(LOCAL_NGROK_HOST=''):
            request = self.factory.post('/', HTTP_HOST=self.host, HTTP_X_FORWARDED_PROTO='https')
            self.assertEqual(self.handler(request).content, b'http')

    @override_settings(DEBUG=True)
    def test_tunnel_server_error_hides_diagnostics(self):
        def failure(request):
            response = HttpResponse('internal diagnostics', status=500)
            response.set_cookie('csrftoken', 'fixture')
            return response

        handler = LocalTunnelMiddleware(failure)
        response = handler(self.factory.get('/', HTTP_HOST=self.host, HTTP_X_FORWARDED_PROTO='https'))
        self.assertEqual(response.status_code, 500)
        self.assertNotIn(b'internal diagnostics', response.content)
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertTrue(response.cookies['csrftoken']['secure'])
        self.assertIn(b'internal diagnostics', handler(self.factory.get('/', HTTP_HOST='localhost')).content)


@override_settings(LOCAL_NGROK_HOST='example.ngrok-free.dev', ALLOWED_HOSTS=['example.ngrok-free.dev'],
                   REQUIRE_VERIFIED_EMAIL=False, REQUIRE_ROOT_MFA=False)
class TunnelRegistrationTests(TestCase):
    @override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40)
    def test_renamed_retry_returns_original_registration_without_reconnecting(self):
        from uuid import uuid4
        from unittest.mock import patch
        from billing.models import PackageVersion
        from tests.trial_fixtures import legacy_trial as grant_trial
        from trading.models import Broker, TradingAccount

        users = get_user_model().objects
        customer = users.create_user('applicant', 'applicant@example.test')
        plan = PackageVersion.objects.create(name='Trial', mode='fixed', price=1)
        grant_trial(users.create_superuser('operator', 'operator@example.test'), customer, plan)
        self.client.force_login(customer)
        tunnel = dict(HTTP_HOST='example.ngrok-free.dev', HTTP_X_FORWARDED_PROTO='https',
                      HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        broker, _ = Broker.objects.get_or_create(name='Exness')
        form = dict(request_id=str(uuid4()), label='Original', environment='demo', broker_id=str(broker.pk),
                    server='Exness-Demo', login='123456', password='fixture-password')
        with patch('operations.account_onboarding.connect_registered', return_value={'status':'DEMO_LOGIN_VERIFIED'}) as connect:
            first = self.client.post(reverse('account-register'), form, **tunnel)
            self.assertEqual(first.status_code, 200, first.content)
            retry = self.client.post(reverse('account-register'), {**form, 'label':'Edited label'}, **tunnel)
            self.assertEqual(retry.status_code, 409, retry.content)
            self.assertTrue(retry.json()['check_registration'])
            receipt = self.client.get(reverse('registration-status', args=[form['request_id']]), **tunnel)
            self.assertEqual(receipt.json()['url'], first.json()['url'])
            self.assertIn('Original', receipt.json()['message'])
            connect.assert_called_once()
        self.assertEqual(TradingAccount.objects.filter(owner=customer).count(), 1)

    def test_recovered_receipt_tracks_remote_queue_and_retry_but_respects_rejection(self):
        from datetime import timedelta
        from uuid import uuid4
        from django.utils import timezone
        from operations.models import BrokerEnrollment, WorkerHost
        from trading.models import TradingAccount
        from worker_gateway.models import HostConnection, Worker

        user = get_user_model().objects.create_user('remote', 'remote@example.test')
        account = TradingAccount.objects.create(owner=user, label='Remote', masked_login='***1234',
            environment='live', server='Exness-MT5Real29', broker='Exness', creation_request_id=uuid4())
        machine = WorkerHost.objects.create(name='paired', heartbeat_at=timezone.now())
        HostConnection.objects.create(host=machine, worker=Worker.objects.create(label=machine.name))
        row = BrokerEnrollment.objects.create(account=account, host=machine, protected_secret=b'fixture')
        self.client.force_login(user)
        host = {'HTTP_HOST':'example.ngrok-free.dev', 'secure':True}
        url = reverse('registration-status', args=[account.creation_request_id])
        def receipt():
            return self.client.get(url, **host).json()

        queued = receipt()
        self.assertTrue(queued['follow_verification'])
        self.assertFalse(queued['verified'])
        self.assertIn('MT5 login verification pending', queued['message'])
        detail = self.client.get(reverse('account-connection', args=[account.pk]), **host)
        self.assertContains(detail, 'MT5 login verification pending')
        self.assertNotContains(detail, 'Enter your login for')
        row.code = 'ENROLLMENT_CHECK_FAILED'
        row.next_attempt_at = timezone.now() + timedelta(minutes=1)
        row.save()
        self.assertTrue(receipt()['follow_verification'])
        self.assertIn('MT5 connection retry scheduled', receipt()['message'])
        row.code = 'BROKER_LOGIN_REJECTED'
        row.next_attempt_at = None
        row.save()
        rejected = receipt()
        self.assertFalse(rejected['follow_verification'])
        self.assertFalse(rejected['verified'])
        row.code = 'LIVE_LOGIN_VERIFIED'
        row.verified_at = timezone.now()
        row.save()
        pending = receipt()
        self.assertTrue(pending['follow_verification'])
        self.assertFalse(pending['verified'])
        self.assertIn('MT5 login verified.', pending['message'])
        self.assertEqual(pending['partner_title'], 'Pending partner verification')
        account.partner_status = 'verified'
        account.save(update_fields=['partner_status'])
        complete = receipt()
        self.assertTrue(complete['verified'])
        self.assertFalse(complete['follow_verification'])

    def test_saved_registration_receipt_is_private_and_independent_of_subscription(self):
        from uuid import uuid4
        from django.utils import timezone
        from operations.models import BrokerEnrollment, WorkerHost
        from trading.models import TradingAccount

        users = get_user_model().objects
        customer = users.create_user('applicant', 'applicant@example.test')
        key = uuid4()
        account = TradingAccount.objects.create(owner=customer, label='Original label', masked_login='***1623',
            environment='live', server='Exness-MT5Real29', broker='Exness', creation_request_id=key)
        host = {'HTTP_HOST':'example.ngrok-free.dev', 'secure':True}
        url = reverse('registration-status', args=[key])
        self.assertEqual(self.client.get(url, **host).status_code, 403)
        self.client.force_login(customer)
        pending = self.client.get(url, **host)
        self.assertIn('no-store', pending['Cache-Control'])
        self.assertFalse(pending.json()['verified'])
        self.assertIn('Original label (***1623)', pending.json()['message'])
        row = BrokerEnrollment.objects.create(account=account, host=WorkerHost.objects.create(name='fixture'),
                                              code='LIVE_LOGIN_VERIFIED', protected_secret=b'never-in-receipt')
        account.partner_status = 'not_listed'
        account.save(update_fields=['partner_status'])
        incomplete = self.client.get(url, **host).json()
        self.assertFalse(incomplete['verified'])
        self.assertFalse(incomplete['partner_guide_url'])
        self.assertNotIn('MT5 login verified.', incomplete['message'])
        row.verified_at = timezone.now()
        row.save(update_fields=['verified_at'])
        blocked = self.client.get(url, **host).json()
        self.assertFalse(blocked['verified'])
        self.assertTrue(blocked['partner_guide_url'])
        account.partner_status = 'verified'
        account.save(update_fields=['partner_status'])
        verified = self.client.get(url, **host)
        self.assertTrue(verified.json()['verified'])
        self.assertNotIn(b'never-in-receipt', verified.content)
        self.assertEqual(self.client.post(url, **host).status_code, 405)
        self.client.force_login(users.create_user('another-customer', 'another@example.test'))
        denied = self.client.get(url, **host)
        absent = self.client.get(reverse('registration-status', args=[uuid4()]), **host)
        self.assertEqual((denied.status_code, denied.json()), (404, absent.json()))

    def test_customer_form_post_reaches_password_validation_through_tunnel(self):
        from billing.models import PackageVersion
        from tests.trial_fixtures import legacy_trial as grant_trial
        from trading.models import TradingAccount

        users = get_user_model().objects
        customer = users.create_user('customer', 'customer@example.test')
        package = PackageVersion.objects.create(name='Trial fixture', mode='fixed', price=1)
        grant_trial(users.create_superuser('operator', 'owner@example.test'), customer, package)
        self.client.force_login(customer)
        response = self.client.post(reverse('account-register'), {}, HTTP_HOST='example.ngrok-free.dev',
                                    HTTP_X_FORWARDED_PROTO='https', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.json()['error'], 'Enter your MT5 trading password')
        self.assertFalse(TradingAccount.objects.filter(owner=customer).exists())
