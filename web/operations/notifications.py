"""Owner alerts only. Billing and customer transactional mail remain independent."""
import hashlib
import json

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from billing.models import BillingAudit
from .capacity_alerts import CapacitySettingsForm, recipients, queue_many, send_telegram
from .models import CapacitySettings, CapacityDelivery, CapacityNotice, TrialNotification
from .services import _root


def revision(config):
    fields = [config.email_enabled, config.extra_emails, config.telegram_enabled, config.telegram_chat]
    return hashlib.sha256(json.dumps(fields).encode()).hexdigest()


def current(actor):
    _root(actor)
    return CapacitySettings.objects.filter(pk=1).first() or CapacitySettings(pk=1)


def summary(config):
    return dict(email=config.email_enabled, extra=len(config.extra_emails.split()),
                telegram=config.telegram_enabled)


@transaction.atomic
def save(actor, data, expected, *, confirmed=False):
    _root(actor)
    config, _ = CapacitySettings.objects.select_for_update().get_or_create(pk=1)
    if expected != revision(config):
        raise ValidationError('Settings changed elsewhere. Refresh this page and review the latest recipients.')
    before = summary(config)
    previous = set(config.extra_emails.lower().split())
    chat = config.telegram_chat if config.telegram_enabled else ''
    form = CapacitySettingsForm(data, instance=config)
    if not form.is_valid():
        raise ValidationError(dict(form.errors))
    if not confirmed and (previous.difference(config.extra_emails.split()) or
            (before['email'] and not config.email_enabled) or
            (chat and (not config.telegram_enabled or config.telegram_chat != chat))):
        raise ValidationError('Confirm removing recipients or turning off delivery before saving.', code='confirm')
    form.save()
    now = timezone.now()
    # Preserve provider claims and customer-ready/approval emails. Workers
    # recheck destinations on retry in case a provider call was in progress.
    addresses = recipients(config)
    for model, field, email in ((CapacityDelivery, 'channel', 'email'), (TrialNotification, 'kind', 'owner_email')):
        pending = model.objects.filter(sent_at=None, delivery_started_at=None)
        pending.filter(**{field:email}).exclude(destination__in=addresses).delete()
        telegram = pending.filter(**{field:'telegram'})
        if config.telegram_enabled:
            telegram.update(retry_at=now)
        else:
            telegram.delete()
    queue_many(list(CapacityNotice.objects.filter(resolved_at=None)), now)
    BillingAudit.objects.create(actor=actor, action='notification_settings', reason='Owner updated alert delivery',
                                before=before, after=summary(config))
    return config


def test_channel(actor, channel, expected):
    config = current(actor)
    if expected != revision(config):
        raise ValidationError('Refresh this page before testing saved settings.')
    if channel == 'email' and recipients(config):
        targets = recipients(config)
    elif channel == 'telegram' and config.telegram_enabled and config.telegram_chat and settings.CAPACITY_TELEGRAM_BOT_TOKEN:
        targets = [config.telegram_chat]
    else:
        raise ValidationError('Save and enable this channel with a valid destination before testing it.')
    message = 'This is a TradeHum test for hosting and free trial alerts. No action is required.'
    count = 0
    for target in targets:
        try:
            if channel == 'telegram':
                send_telegram(message)
            elif send_mail('TradeHum notification test', message, settings.DEFAULT_FROM_EMAIL, [target]) != 1:
                continue
            count += 1
        except (OSError, ValueError):
            continue
    BillingAudit.objects.create(actor=actor, action='notification_test', reason='Owner tested alert delivery',
                                after=dict(channel=channel, accepted=count, total=len(targets)))
    if count != len(targets):
        raise ValidationError(f'The provider confirmed {count} of {len(targets)} test messages. Check the destination and connection before retrying.')
    return f'The provider accepted {count} test message(s). Check the saved destination for delivery.'
