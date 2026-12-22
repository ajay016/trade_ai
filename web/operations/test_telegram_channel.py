import json
from html import escape
from datetime import timedelta
from io import StringIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from billing.models import BillingAudit
from .telegram_channel import ACTION, BODY, CHANNEL, CHANNEL_URL, TITLE, UNCERTAIN


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False,
                   TELEGRAM_CHANNEL_BOT_TOKEN='channel-fixture', CAPACITY_TELEGRAM_BOT_TOKEN='private-fixture')
class ChannelTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser('owner', 'owner@example.test')
        self.user = get_user_model().objects.create_user('customer', 'customer@example.test')
        self.url = reverse('telegram-channel')
        self.client.force_login(self.owner)
        self.data = {'revision': '0', 'confirm': 'publish'}
        connection = patch('operations.telegram_channel.HTTPSConnection')
        self.connect = connection.start()
        self.addCleanup(connection.stop)
        self.api = self.connect.return_value
        self.response = self.api.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = json.dumps({'ok': True, 'result': {
            'chat': {'type': 'channel', 'username': CHANNEL}, 'message_id': 42}}).encode()

    def test_owner_page_and_post_are_private(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        second = get_user_model().objects.create_superuser('other', 'other@example.test')
        for actor in (self.user, second):
            self.client.force_login(actor)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
            self.assertNotContains(self.client.get('/overview/'), self.url)
        self.connect.assert_not_called()

    def test_requires_confirmation_and_csrf(self):
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(csrf.post(self.url, self.data).status_code, 403)
        page = self.client.get(self.url)
        self.assertContains(page, 'Repost welcome message')
        self.assertNotContains(page, 'channel-fixture')
        self.assertContains(self.client.post(self.url, {'revision': '0'}, follow=True), 'Confirm public posting')
        self.assertContains(self.client.post(self.url, {'confirm': 'publish'}, follow=True), 'Another request')
        self.connect.assert_not_called()

    def test_team_editing_help_and_notifications_cannot_publish(self):
        from team.models import Membership
        from team.test_access import enter
        member = Membership.objects.create(owner=self.owner, user=self.user, accepted_at=timezone.now(),
                                           grants={'notifications': 'write', 'help': 'write'})
        staff = Client()
        enter(staff, member)
        self.assertNotContains(staff.get(reverse('team:home')), self.url)
        self.assertEqual(staff.get(self.url).status_code, 403)
        self.assertEqual(staff.post(self.url, self.data).status_code, 403)
        self.connect.assert_not_called()

    @override_settings(TELEGRAM_CHANNEL_BOT_TOKEN='')
    def test_no_bot_has_exact_draft_and_never_falls_back_to_private_bot(self):
        page = self.client.get(self.url)
        self.assertNotContains(page, 'data-repost')
        draft = urlsplit(page.context['draft_url'])
        self.assertEqual(draft.netloc, 't.me')
        self.assertEqual(draft.path, '/' + CHANNEL)
        self.assertEqual(parse_qs(draft.query)['text'], [TITLE + '\n' + BODY])
        self.assertContains(self.client.post(self.url, self.data, follow=True), 'Set up the channel bot')
        self.connect.assert_not_called()

    def test_fixed_welcome_and_recipient_only_and_no_replay(self):
        data = dict(self.data, chat_id='123', text='customer@example.test')
        page = self.client.post(self.url, data, follow=True)
        self.assertContains(page, CHANNEL_URL + '/42')
        self.assertContains(page, 'Welcome message published')
        self.connect.assert_called_once_with('api.telegram.org', timeout=8)
        method, path, payload, headers = self.api.request.call_args.args
        self.assertEqual((method, path), ('POST', '/botchannel-fixture/sendMessage'))
        self.assertEqual(json.loads(payload), {'chat_id': '@TradeHumOfficial', 'parse_mode': 'HTML',
            'text': f'<b>{TITLE}</b>\n{escape(BODY)}', 'disable_notification': True})
        self.assertIn("utm_source=telegram&utm_medium=channel&utm_campaign=welcome&utm_content=repost_home", BODY)
        audit = BillingAudit.objects.get(action=ACTION)
        self.assertEqual(audit.actor, self.owner)
        self.assertEqual(audit.after, {'status': 'published', 'message_id': 42, 'channel': CHANNEL})
        self.assertContains(self.client.post(self.url, self.data, follow=True), 'Another request')
        self.assertContains(self.client.post(self.url, dict(self.data, revision=audit.pk), follow=True), 'last minute')
        self.api.request.assert_called_once()

    def test_timeout_redacts_and_never_retries(self):
        self.api.request.side_effect = TimeoutError('channel-fixture')
        page = self.client.post(self.url, self.data, follow=True)
        self.assertContains(page, UNCERTAIN)
        self.assertNotContains(page, 'channel-fixture')
        self.assertEqual(BillingAudit.objects.get(action=ACTION).after['status'], 'unconfirmed')
        self.client.post(self.url, self.data)
        self.api.request.assert_called_once()

    def test_malformed_or_wrong_chat_response_is_unconfirmed(self):
        for payload in [b'<html>', b'{"ok":true,"result":{"message_id":5,"chat":{"type":"private"}}}']:
            self.response.read.return_value = payload
            page = self.client.get(self.url)
            self.assertContains(self.client.post(self.url, dict(self.data, revision=page.context['revision']),
                                                 follow=True), UNCERTAIN)
            BillingAudit.objects.filter(action=ACTION).update(recorded_at=timezone.now()-timedelta(minutes=2))

    def test_cli_same_authority_revision_and_result(self):
        def run(actor, **kwargs):
            output = StringIO()
            call_command('repost_telegram_welcome', owner_id=actor.pk, stdout=output, **kwargs)
            return output.getvalue()
        with self.assertRaises(CommandError):
            run(self.user, publish_revision='0')
        self.assertIn('revision 0', run(self.owner))
        self.connect.assert_not_called()
        self.response.status = 403
        self.response.read.return_value = b'{"ok":false,"description":"sensitive"}'
        with self.assertRaisesRegex(CommandError, 'Telegram declined'):
            run(self.owner, publish_revision='0')
        audit = BillingAudit.objects.get(action=ACTION)
        self.assertEqual(audit.after['status'], 'declined')
        BillingAudit.objects.filter(pk=audit.pk).update(recorded_at=timezone.now()-timedelta(minutes=2))
        self.response.status = 200
        self.response.read.return_value = b'{"ok":true,"result":{"chat":{"type":"channel","username":"tradehumofficial"},"message_id":45}}'
        self.assertIn(CHANNEL_URL + '/45', run(self.owner, publish_revision=str(audit.pk)))
        self.assertEqual(BillingAudit.objects.filter(action=ACTION).count(), 2)
