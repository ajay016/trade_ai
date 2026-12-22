"""Owner-initiated public welcome only. No access to alerts or customer data."""
import json
from datetime import timedelta
from html import escape
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from billing.models import BillingAudit
from team.services import require_owner

CHANNEL = 'TradeHumOfficial'
CHANNEL_URL = f'https://t.me/{CHANNEL}'
TITLE = 'Welcome to TradeHum'
BODY = (
    'Automate your gold trading on MT5 with customizable lot rules, trading controls and detailed performance reports.\n'
    'Start with a demo account and explore our free trial.\n'
    '🌐 https://tradehum.com/?utm_source=telegram&utm_medium=channel&utm_campaign=welcome&utm_content=repost_home\n'
    'Trading involves risk. Returns are not guaranteed.'
)
ACTION = 'telegram_welcome'
UNCERTAIN = 'Delivery is unconfirmed. Check the channel before trying again. No automatic retry will run.'
REJECTED = 'Telegram declined the post. Check the channel bot token and its Post Messages permission.'


def last_attempt():
    return BillingAudit.objects.filter(action=ACTION).order_by('-pk').first()


def preview(actor):
    require_owner(actor)
    last = last_attempt()
    return dict(channel=CHANNEL, channel_url=CHANNEL_URL, heading=TITLE, body=BODY,
                draft_url=CHANNEL_URL + '?' + urlencode({'text': f'{TITLE}\n{BODY}'}),
                configured=bool(settings.TELEGRAM_CHANNEL_BOT_TOKEN),
                last=last, revision=str(last.pk if last else 0))


@sensitive_variables()
def _send():
    # Fixed destination, never follow redirects or expose the token-bearing path.
    connection = HTTPSConnection('api.telegram.org', timeout=8)
    try:
        payload = {'chat_id': '@' + CHANNEL, 'disable_notification': True,
                   'text': f'<b>{escape(TITLE)}</b>\n{escape(BODY)}', 'parse_mode': 'HTML'}
        connection.request('POST', f'/bot{settings.TELEGRAM_CHANNEL_BOT_TOKEN}/sendMessage',
                           json.dumps(payload), {'Content-Type': 'application/json'})
        response = connection.getresponse()
        data = json.loads(response.read(65536))
        if isinstance(data, dict) and data.get('ok') is False and 400 <= response.status < 500:
            return {'status': 'declined'}
        if response.status == 200 and isinstance(data, dict) and data.get('ok') is True:
            result = data.get('result')
            if isinstance(result, dict):
                chat = result.get('chat')
                mid = result.get('message_id')
                if (isinstance(chat, dict) and chat.get('type') == 'channel'
                        and str(chat.get('username')).lower() == CHANNEL.lower()
                        and type(mid) is int and mid > 0):
                    return {'status': 'published', 'message_id': mid}
    except (HTTPException, OSError, ValueError, RecursionError):
        pass
    finally:
        connection.close()
    return {'status': 'unconfirmed'}


def repost(actor, *, revision, confirmed):
    with transaction.atomic():
        actor = get_user_model().objects.select_for_update().get(pk=actor.pk)
        require_owner(actor)
        if not confirmed:
            raise ValidationError('Confirm public posting before continuing.')
        if not settings.TELEGRAM_CHANNEL_BOT_TOKEN:
            raise ValidationError('Set up the channel bot first or open the welcome draft in Telegram.')
        last = last_attempt()
        if revision != str(last.pk if last else 0):
            raise ValidationError('Another request was recorded. Check the latest result before reposting.')
        if last and timezone.now() - last.recorded_at < timedelta(minutes=1):
            raise ValidationError('A post was requested in the last minute. Check the channel before trying again.')
        # Persist the attempt before sending, and release the lock during Telegram I/O.
        attempt = BillingAudit.objects.create(actor=actor, action=ACTION, reason='Repost public welcome',
            after={'status': 'pending', 'channel': CHANNEL})
    result = _send()
    attempt.after = {**result, 'channel': CHANNEL}
    attempt.save(update_fields=['after'])
    if result['status'] != 'published':
        raise ValidationError(REJECTED if result['status'] == 'declined' else UNCERTAIN)
    return f"{CHANNEL_URL}/{result['message_id']}"
