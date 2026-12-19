import json
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from billing.models import PackageVersion, BillingAudit
from billing.trials import queue_alerts
from .capacity_alerts import queue, queue_access_emails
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
                         telegram_enabled='on', telegram_chat='-123', revision=revision(current(self.owner)))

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
