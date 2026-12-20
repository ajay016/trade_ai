"""Owner alerts only. Billing and customer transactional mail remain independent."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from billing.models import BillingAudit
from .capacity_alerts import CapacitySettingsForm, recipients, queue_many, send_telegram, telegram_recipients
from .models import CapacitySettings, CapacityDelivery, CapacityNotice, TrialNotification
from .services import _root


def revision(config):
    fields = [config.email_enabled, config.extra_emails, config.telegram_enabled, config.telegram_chat]
    return hashlib.sha256(json.dumps(fields).encode()).hexdigest()


def current(actor):
    _root(actor)
    return CapacitySettings.objects.filter(pk=1).first() or CapacitySettings(pk=1)


def summary(config):
    chats = telegram_recipients(config)
    return dict(email=config.email_enabled, extra=len(config.extra_emails.split()),
                telegram=bool(chats), telegram_count=len(chats))


@transaction.atomic
def save(actor, data, expected, *, confirmed=False):
    _root(actor)
    config, _ = CapacitySettings.objects.select_for_update().get_or_create(pk=1)
    if expected != revision(config):
        raise ValidationError('Settings changed elsewhere. Refresh this page and review the latest recipients.')
    before = summary(config)
    previous = set(config.extra_emails.lower().split())
    previous_chats = set(telegram_recipients(config))
    form = CapacitySettingsForm(data, instance=config)
    if not form.is_valid():
        raise ValidationError(dict(form.errors))
    chats = telegram_recipients(config)
    if not confirmed and (previous.difference(config.extra_emails.split()) or
            (before['email'] and not config.email_enabled) or
            previous_chats.difference(chats)):
        raise ValidationError('Confirm removing recipients or turning off delivery before saving.', code='confirm')
    form.save()
    now = timezone.now()
    # Preserve provider claims and customer-ready/approval emails. Workers
    # recheck destinations on retry in case a provider call was in progress.
    addresses = recipients(config)
    for model, field, email in ((CapacityDelivery, 'channel', 'email'), (TrialNotification, 'kind', 'owner_email')):
        pending = model.objects.filter(sent_at=None, delivery_started_at=None)
        pending.filter(**{field:email}).exclude(destination__in=addresses).delete()
        pending.filter(**{field:'telegram'}).exclude(destination__in=chats).delete()
    queue_many(list(CapacityNotice.objects.filter(resolved_at=None)), now, previous_chats=previous_chats)
    BillingAudit.objects.create(actor=actor, action='notification_settings', reason='Owner updated alert delivery',
                                before=before, after=summary(config))
    return config


def test_channel(actor, channel, expected):
    config = current(actor)
    if expected != revision(config):
        raise ValidationError('Refresh this page before testing saved settings.')
    if channel == 'email' and recipients(config):
        targets = recipients(config)
    elif channel == 'telegram' and settings.CAPACITY_TELEGRAM_BOT_TOKEN and telegram_recipients(config):
        targets = telegram_recipients(config)
    else:
        raise ValidationError('Save and enable this channel with a valid destination before testing it.')
    message = 'This is a TradeHum test for hosting and free trial alerts. No action is required.'
    def send_test(target):
        try:
            if channel == 'telegram':
                send_telegram(message, target)
            elif send_mail('TradeHum notification test', message, settings.DEFAULT_FROM_EMAIL, [target]) != 1:
                return False
            return True
        except (OSError, ValueError):
            return False

    if channel == 'telegram':
        # Only the fixed test message uses parallel HTTP calls. No worker thread
        # needs a DB connection. Real alerts use the durable outbox.
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(send_test, targets))
    else:
        results = list(map(send_test, targets))
    count = sum(results)
    BillingAudit.objects.create(actor=actor, action='notification_test', reason='Owner tested alert delivery',
                                after=dict(channel=channel, accepted=count, total=len(targets)))
    if count != len(targets):
        if channel == 'telegram':
            failed = ', '.join(str(i) for i, accepted in enumerate(results, 1) if not accepted)
            raise ValidationError(f'Telegram confirmed {count} of {len(targets)} private messages. '
                                  f'Check recipient numbers {failed} in your saved list. '
                                  'Each person must start the bot in a private chat.')
        raise ValidationError(f'The provider confirmed {count} of {len(targets)} test messages. Check the destination and connection before retrying.')
    if channel == 'telegram':
        return f'Telegram accepted {count} of {len(targets)} private test messages. Check each private chat.'
    return f'The provider accepted {count} test message(s). Check the saved destination for delivery.'
