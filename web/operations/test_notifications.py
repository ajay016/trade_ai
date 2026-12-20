import json
from importlib import import_module
from io import BytesIO, StringIO
from unittest.mock import patch

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command, CommandError
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone

from billing.models import PackageVersion, BillingAudit
from billing.trials import queue_alerts
from .capacity_alerts import deliver, queue, queue_access_emails, send_telegram
from .models import CapacitySettings, CapacityDelivery, CapacityNotice, TrialNotification, TrialRequest
from .notifications import current, revision


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False, CAPACITY_TELEGRAM_BOT_TOKEN='fixture',
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class OwnerAlertTests(TestCase):
    url = '/controllers/notifications/'

    def setUp(self):
        self.owner = get_user_model().objects.create_superuser('admin','owner@example.test')
        self.user = get_user_model().objects.create_user('trial','trial@example.test')
        self.client.force_login(self.owner)
        self.data = dict(email_enabled='on', extra_emails='a@example.test, B@example.test',
                         telegram_enabled='on', telegram_chat='123', revision=revision(current(self.owner)))

    def test_permissions_invalid_input_and_stale_update(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_login(self.owner)
        for changes in [dict(extra_emails='a@example.test,A@example.test'),dict(telegram_chat='-abc'),
                        dict(telegram_chat=''),dict(extra_emails='aa@')]:
            self.assertEqual(self.client.post(self.url, dict(self.data,**changes)).status_code, 400)
        with self.settings(CAPACITY_TELEGRAM_BOT_TOKEN=''):
            self.assertEqual(self.client.post(self.url, self.data).status_code, 400)
        self.assertFalse(CapacitySettings.objects.exists())
        self.assertEqual(self.client.post(self.url,self.data).status_code,200)
        self.assertEqual(self.client.post(self.url,self.data).status_code,400)
        self.assertEqual(CapacitySettings.objects.get().extra_emails,'a@example.test\nb@example.test')

    def test_owner_changes_do_not_cancel_customer_messages(self):
        version = self.client.post(self.url,self.data).json()['revision']
        now = timezone.now()
        item = TrialRequest.objects.create(owner=self.user,slots=1, package=PackageVersion.objects.create(
            name='Trial',mode='fixed',price=5,bundle_size=1))
        incident = CapacityNotice.objects.create(owner=self.user,stage='payment')
        queue_alerts(item,now)
        queue(incident,now)
        self.assertEqual(TrialNotification.objects.count(),4)
        self.assertEqual(CapacityDelivery.objects.count(),4)
        TrialNotification.objects.create(request=item,kind='approved',destination=self.user.email,retry_at=now)
        queue_access_emails([incident], 'ready_email', now)
        self.assertTrue(self.client.post(self.url,dict(revision=version)).json()['confirm'])
        self.assertEqual(self.client.post(self.url,dict(revision=version,confirm='yes')).status_code,200)
        queue(incident,now)
        queue_alerts(item,now)
        self.assertEqual(TrialNotification.objects.get().kind,'approved')
        self.assertEqual(CapacityDelivery.objects.get().channel,'ready_email')

    @patch('operations.capacity_alerts.http.urlopen')
    def test_private_ids_only_in_settings_and_provider_requests(self, post):
        for invalid in ['-123', '-1001234567890', '@public', '0', '0123', '1099511627776',
                        '１２３', 'configured chat', '123 456']:
            with self.subTest(invalid=invalid):
                data = dict(self.data, telegram_chat='456\n' + invalid)
                self.assertEqual(self.client.post(self.url, data).status_code, 400)
                with self.assertRaises(ValueError):
                    send_telegram('fixture', invalid)
        post.assert_not_called()
        ids = [str(0xffffffffff - i) for i in range(20)]
        for invalid in ['123,123', '\n'.join(ids + ['123'])]:
            self.assertEqual(self.client.post(self.url, dict(self.data, telegram_chat=invalid)).status_code, 400)
        self.assertFalse(CapacitySettings.objects.exists())
        data = dict(self.data, telegram_chat=', '.join(ids))
        self.assertEqual(self.client.post(self.url, data).status_code, 200)
        self.assertEqual(CapacitySettings.objects.get().telegram_chat, '\n'.join(ids))

    def test_individual_attempts_retry_only_the_failed_recipient(self):
        CapacitySettings.objects.create(pk=1, email_enabled=False, telegram_enabled=True, telegram_chat='123\n456')
        incident = CapacityNotice.objects.create(owner=self.user, stage='payment')
        for _ in range(2):
            queue(incident, timezone.now())
        self.assertEqual(CapacityDelivery.objects.count(), 2)
        sent = []

        def respond(request, timeout):
            chat = json.loads(request.data)['chat_id']
            sent.append(chat)
            if chat == 456 and sent.count(456) == 1:
                raise ConnectionRefusedError()
            return BytesIO(b'{"ok":true}')

        with patch('operations.capacity_alerts.http.urlopen', side_effect=respond):
            deliver()
            deliver()
            self.assertCountEqual(sent, [123, 456])
            self.assertEqual(CapacityDelivery.objects.get(sent_at=None).destination, '456')
            CapacityDelivery.objects.filter(sent_at=None).update(retry_at=timezone.now())
            deliver()
        self.assertCountEqual(sent, [123, 456, 456])
        self.assertEqual(CapacityDelivery.objects.exclude(sent_at=None).count(), 2)

    @patch('operations.capacity_alerts.http.urlopen')
    def test_removal_cancels_queued_alerts_and_rechecks_claims_without_redirecting(self, post):
        post.side_effect = lambda *a, **kw: BytesIO(b'{"ok":true}')
        version = self.client.post(self.url, dict(self.data, telegram_chat='123; 456')).json()['revision']
        now = timezone.now()
        item = TrialRequest.objects.create(owner=self.user, slots=1, package=PackageVersion.objects.create(
            name='Trial', mode='fixed', price=5, bundle_size=1))
        incident = CapacityNotice.objects.create(owner=self.user, stage='payment')
        queue_alerts(item, now)
        queue(incident, now)
        trials = TrialNotification.objects.filter(kind='telegram')
        capacity = CapacityDelivery.objects.filter(channel='telegram')
        trials.filter(destination='123').update(delivery_started_at=now)
        data = dict(self.data, revision=version, telegram_chat='456\n789')
        self.assertTrue(self.client.post(self.url, data).json()['confirm'])
        self.assertEqual(self.client.post(self.url, dict(data, confirm='yes')).status_code, 200)
        self.assertCountEqual(capacity.values_list('destination', flat=True), ['456', '789'])
        self.assertCountEqual(trials.values_list('destination', flat=True), ['123', '456'])
        self.assertIsNotNone(trials.get(destination='123').delivery_started_at)
        trials.filter(destination='123').update(delivery_started_at=None)
        for stale in ['configured chat', '-1001234567890', '123']:
            CapacityDelivery.objects.create(notice=incident, channel='telegram', destination=stale, retry_at=now)
        deliver()
        self.assertCountEqual([json.loads(call.args[0].data)['chat_id'] for call in post.call_args_list],
                              [456, 456, 789])
        self.assertEqual(trials.get().destination, '456')
        self.assertEqual(capacity.count(), 2)

    def test_cli_and_partial_test_delivery_report_only_saved_recipients(self):
        output = StringIO()
        call_command('product_notification_settings', 'save', '--chat', '123', '--chat', '456',
                     owner='admin', enable_telegram=True, enable_email=True, revision=self.data['revision'],
                     stdout=output)
        saved = json.loads(output.getvalue())
        self.assertEqual(saved['chats'], ['123', '456'])
        self.assertEqual(saved['telegram_count'], 2)

        def respond(message, destination):
            if destination == '456':
                raise ValueError('private error')

        with patch('operations.notifications.send_telegram', side_effect=respond) as send:
            result = self.client.post(self.url, dict(action='telegram', revision=saved['revision'], telegram_chat='789'))
        self.assertEqual(result.status_code, 400)
        self.assertIn('1 of 2', result.json()['error'])
        self.assertIn('recipient numbers 2', result.json()['error'])
        self.assertNotIn('private error', result.json()['error'])
        self.assertCountEqual([call.args[1] for call in send.call_args_list], ['123', '456'])
        self.assertEqual(BillingAudit.objects.get(action='notification_test').after,
                         dict(channel='telegram', accepted=1, total=2))

    def test_upgrade_binds_only_pending_private_destinations(self):
        migrate = import_module('operations.migrations.0048_private_telegram_recipients').bind_private_deliveries
        settings = CapacitySettings.objects.create(pk=1, telegram_enabled=True, telegram_chat='123')
        now = timezone.now()
        item = TrialRequest.objects.create(owner=self.user, slots=1, package=PackageVersion.objects.create(
            name='Trial', mode='fixed', price=5, bundle_size=1))
        trial = TrialNotification.objects.create(request=item, kind='telegram', destination='configured chat', retry_at=now)
        for stage, extra in [('signup', {}), ('payment', {'sent_at': now}), ('account', {'delivery_started_at': now})]:
            incident = CapacityNotice.objects.create(owner=self.user, stage=stage)
            CapacityDelivery.objects.create(notice=incident, channel='telegram', destination='configured chat',
                                            retry_at=now, **extra)
        migrate(apps, connection.schema_editor())
        trial.refresh_from_db()
        self.assertEqual(trial.destination, '123')
        self.assertEqual(CapacityDelivery.objects.get(destination='123').notice.stage, 'signup')
        self.assertEqual(CapacityDelivery.objects.filter(destination='configured chat').count(), 2)
        CapacitySettings.objects.update(telegram_chat='-1001234567890')
        TrialNotification.objects.update(destination='configured chat')
        migrate(apps, connection.schema_editor())
        settings.refresh_from_db()
        self.assertFalse(settings.telegram_enabled)
        self.assertEqual(settings.telegram_chat, '')
        with patch('operations.capacity_alerts.http.urlopen') as post:
            deliver()
            post.assert_not_called()

    def test_test_delivery_and_cli_use_saved_destinations(self):
        version = self.client.post(self.url,self.data).json()['revision']
        with patch('operations.notifications.send_telegram') as telegram:
            self.assertEqual(self.client.post(self.url,dict(revision=version,action='telegram')).status_code,200)
            telegram.assert_called_once()
        output = StringIO()
        call_command('product_notification_settings','show',owner='admin',stdout=output)
        self.assertEqual(json.loads(output.getvalue())['revision'],version)
        call_command('product_notification_settings','email',owner='admin',revision=version,stdout=output)
        self.assertCountEqual([m.to[0] for m in mail.outbox], ['owner@example.test','a@example.test','b@example.test'])
        with self.assertRaises(CommandError):
            call_command('product_notification_settings','show',owner='trial')
        self.assertEqual(BillingAudit.objects.filter(action='notification_test').count(),2)
