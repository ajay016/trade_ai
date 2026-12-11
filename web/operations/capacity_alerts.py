"""Durable per-recipient delivery of Windows capacity incidents."""
from datetime import timedelta
import json
import re
import smtplib
from urllib import request as http
from urllib.error import URLError
from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.core.exceptions import ValidationError
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from .models import CapacityDelivery, CapacityNotice, CapacitySettings, WindowsSeat


class CapacitySettingsForm(forms.ModelForm):
    class Meta:
        model = CapacitySettings
        fields = ['extra_emails', 'telegram_enabled', 'telegram_chat']
        labels = {'extra_emails': 'Additional email recipients', 'telegram_chat': 'Telegram chat ID',
                  'telegram_enabled': 'Send Telegram alerts'}
        widgets = {'extra_emails': forms.Textarea(attrs={'rows': 3, 'maxlength': 3000})}

    def clean_extra_emails(self):
        values = dict.fromkeys(x.lower() for x in re.split(r'[,;\s]+', self.cleaned_data['extra_emails']) if x)
        if len(values) > 20:
            raise ValidationError('Enter up to 20 recipients.')
        for value in values:
            forms.EmailField(max_length=254).clean(value)
        return '\n'.join(values)

    def clean_telegram_chat(self):
        chat = self.cleaned_data['telegram_chat'].strip()
        if chat and not re.fullmatch(r'-?[1-9][0-9]{0,19}', chat):
            raise ValidationError('Enter the numeric chat ID, including the minus sign for a group.')
        return chat


def queue(item, now):
    queue_many([item], now)


def queue_many(items, now):
    if not items:
        return
    config = CapacitySettings.objects.filter(pk=1).first() or CapacitySettings()
    emails = get_user_model().objects.filter(is_superuser=True, is_active=True).exclude(email='').values_list('email', flat=True)
    destinations = [('email', email) for email in sorted({s.strip().lower() for s in [*emails, *config.extra_emails.split()] if s.strip()})]
    if config.telegram_enabled:
        destinations.append(('telegram', 'configured chat'))
    CapacityDelivery.objects.bulk_create([CapacityDelivery(notice=item, channel=channel, destination=destination,
                                                          retry_at=now) for item in items for channel, destination in destinations],
                                         batch_size=500, ignore_conflicts=True)


def queue_account_ready(item, now):
    CapacityDelivery.objects.get_or_create(
        notice=item, channel='ready_email', destination=item.owner.email, defaults={'retry_at': now}
    )


def send_account_ready(row):
    from billing.models import Subscription
    from billing.services import entitlement
    from trading.models import TradingAccount
    owner = row.notice.owner
    sub = Subscription.objects.filter(owner=owner).select_related('package').first()
    access = entitlement(sub) if sub else {}
    accounts = TradingAccount.objects.filter(owner=owner)
    if (not owner.is_active or not owner.email or access.get('state') not in ('paid', 'grace')
            or accounts.count() >= access['slots'] or accounts.filter(created_at__gte=row.notice.created_at).exists()):
        return False
    if CapacityNotice.objects.filter(owner=owner, stage='account', pk__gt=row.notice_id).exists():
        return False
    from .capacity import accepting_hosts
    if not WindowsSeat.objects.filter(owner=owner, account=None, host__in=accepting_hosts()).exists():
        raise ValueError('Waiting for account access')
    origin = (settings.IDENTITY_PUBLIC_URL or settings.PUBLIC_WEB_URL).rstrip('/')
    link = origin + reverse('account-register')
    subject = 'You can now add your MT5 account'
    body = f'Thank you for your patience. Your TradeHum package is ready for you to add your MT5 account.\n\nAdd your MT5 account: {link}'
    html = render_to_string('operations/account_ready_email.html', {'link': link})
    row.destination = owner.email
    if send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [owner.email], html_message=html) != 1:
        raise OSError('Email not accepted')
    return True


def transmit(row):
    from .capacity import STAGES
    if row.channel == 'email':
        item = row.notice
        stage = STAGES[item.stage]
        summary = {
            'signup': 'A customer signed up while all available MT5 capacity was committed.',
            'payment': 'There was insufficient MT5 capacity to cover a customer’s paid account allowance.',
            'account': 'A customer tried to add an MT5 account while all available capacity was committed.',
            'checkout': 'A capacity alert was recorded during checkout.',
        }[item.stage]
        status = 'Capacity restored' if item.resolved_at else 'Waiting for capacity'
        action = ('The request has been resolved.' if item.resolved_at else
                  'Review the customer’s reservations and available capacity in Windows hosting.')
        origin = (settings.IDENTITY_PUBLIC_URL or settings.PUBLIC_WEB_URL).rstrip('/')
        link = f"{origin}{reverse('capacity-alerts')}?request={item.pk}#request-{item.pk}"
        seats = f"{item.required} terminal {'slot' if item.required == 1 else 'slots'}"
        requested = item.created_at.strftime('%d %b %Y at %H:%M UTC')
        subject = f'TradeHum · {status} · Request #{item.pk}'
        body = (f'{summary}\n\nCustomer: {item.owner.email}\nAction: {stage}\nRequested capacity: {seats}\n'
                f'Requested: {requested}\nStatus: {status}\n\n{action}\nOpen request #{item.pk}: {link}')
        html = render_to_string('operations/capacity_email.html', {
            'item':item, 'summary':summary, 'status':status, 'stage':stage, 'seats':seats,
            'requested':requested, 'action':action, 'link':link,
        })
        if send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [row.destination], html_message=html) != 1:
            raise OSError('Email not accepted')
        return
    subject = 'TradeHum · Windows terminal capacity needed'
    body = (f'{STAGES[row.notice.stage]} requires {row.notice.required} Windows slot(s). '
            f'Capacity alert #{row.notice_id}. Open Operations → Capacity alerts in the owner panel.')
    if row.notice.resolved_at:
        body += ' Capacity has since been restored.'
    send_telegram(body)


def send_telegram(body):
    config = CapacitySettings.objects.filter(pk=1).first() or CapacitySettings()
    if not config.telegram_enabled:
        raise ValueError('Telegram disabled')
    if not config.telegram_chat or not settings.CAPACITY_TELEGRAM_BOT_TOKEN:
        raise ValueError('Telegram setup required')
    url = f'https://api.telegram.org/bot{settings.CAPACITY_TELEGRAM_BOT_TOKEN}/sendMessage'
    payload = json.dumps({'chat_id': config.telegram_chat, 'text': body}).encode()
    req = http.Request(url, data=payload, headers={'Content-Type': 'application/json'})
    with http.urlopen(req, timeout=5) as response:
        if json.load(response).get('ok') is not True:
            raise OSError('Message not accepted')


def deliver(limit=20):
    """Skip locked deliveries so two schedulers cannot send the same row concurrently."""
    from billing.trial_notifications import deliver as deliver_trials
    deliver_trials(limit)
    for _ in range(limit):
        now = timezone.now()
        with transaction.atomic():
            row = CapacityDelivery.objects.select_for_update(skip_locked=True, of=('self',)).select_related('notice').filter(
                sent_at=None, retry_at__lte=now).order_by('retry_at', 'pk').first()
            if not row:
                return
            row.attempts += 1
            try:
                if row.channel == 'ready_email':
                    if not send_account_ready(row):
                        row.delete()
                        continue
                else:
                    transmit(row)
            except (OSError, smtplib.SMTPException, URLError, ValueError) as exc:
                row.issue = ('Telegram setup required' if row.channel == 'telegram' and isinstance(exc, ValueError)
                             else 'Delivery failed. Retry scheduled.')
                row.retry_at = now + timedelta(minutes=min(60, 2 ** min(6, row.attempts - 1)))
            else:
                row.sent_at = now
                row.issue = ''
            row.save()
