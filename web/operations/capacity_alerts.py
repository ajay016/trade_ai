"""Durable per-recipient delivery of Windows capacity incidents."""
import json
import re
from urllib import request as http
from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.urls import reverse
from .models import CapacityDelivery, CapacityNotice, CapacitySettings, WindowsSeat


MAX_TELEGRAM_RECIPIENTS = 20


def private_user_id(value):
    # Bot API dialog IDs for groups, supergroups and channels are negative.
    # https://core.telegram.org/api/bots/ids
    return bool(re.fullmatch(r'[1-9][0-9]{0,12}', value)) and int(value) <= 0xffffffffff


def telegram_recipients(config):
    if not config.telegram_enabled:
        return []
    # Validate stored values too, including settings written before this feature.
    return list(dict.fromkeys(chat for chat in config.telegram_chat.splitlines() if private_user_id(chat)))


class CapacitySettingsForm(forms.ModelForm):
    class Meta:
        model = CapacitySettings
        fields = ['email_enabled', 'extra_emails', 'telegram_enabled', 'telegram_chat']
        labels = {'email_enabled': 'Send email alerts', 'extra_emails': 'Additional email recipients', 'telegram_chat': 'Private Telegram user IDs',
                  'telegram_enabled': 'Send Telegram alerts'}
        widgets = {'extra_emails': forms.Textarea(attrs={'rows': 3, 'maxlength': 3000}),
                   'telegram_chat': forms.Textarea(attrs={'rows': 4, 'maxlength': 500, 'spellcheck': 'false',
                                                          'placeholder': 'One private user ID per line'})}

    def clean_extra_emails(self):
        values = [x.lower() for x in re.split(r'[,;\s]+', self.cleaned_data['extra_emails']) if x]
        if len(values) != len(set(values)):
            raise ValidationError('Each email address should appear only once.')
        if len(values) > 20:
            raise ValidationError('Enter up to 20 recipients.')
        for value in values:
            forms.EmailField(max_length=254).clean(value)
        return '\n'.join(values)

    def clean_telegram_chat(self):
        values = [v.strip() for v in re.split(r'[,;\r\n]', self.cleaned_data['telegram_chat']) if v.strip()]
        if len(values) > MAX_TELEGRAM_RECIPIENTS:
            raise ValidationError(f'Enter up to {MAX_TELEGRAM_RECIPIENTS} private Telegram user IDs.')
        for index, value in enumerate(values, 1):
            if not private_user_id(value):
                raise ValidationError(f'Recipient {index} must be a positive numeric Telegram user ID. '
                                      'Groups, channels and usernames are not allowed.')
        if len(set(values)) != len(values):
            raise ValidationError('Enter each private Telegram user ID only once.')
        return '\n'.join(values)

    def clean(self):
        data = super().clean()
        if data.get('telegram_enabled'):
            if 'telegram_chat' in data and not data['telegram_chat']:
                self.add_error('telegram_chat', 'Enter at least one private Telegram user ID to enable alerts.')
            if not settings.CAPACITY_TELEGRAM_BOT_TOKEN:
                self.add_error('telegram_enabled', 'Configure the Telegram bot token before enabling alerts.')
        return data


def recipients(config):
    if not config.email_enabled:
        return []
    emails = get_user_model().objects.filter(is_superuser=True, is_active=True).values_list('email', flat=True)
    return sorted({s.strip().lower() for s in [*emails, *config.extra_emails.split()] if s.strip()})


def allowed_destination(channel, destination):
    config = CapacitySettings.objects.filter(pk=1).first() or CapacitySettings()
    return destination in telegram_recipients(config) if channel == 'telegram' else destination.lower() in recipients(config)


def queue(item, now):
    queue_many([item], now)


def queue_many(items, now, *, previous_chats=()):
    if not items:
        return
    config = CapacitySettings.objects.filter(pk=1).first() or CapacitySettings()
    destinations = [('email', email) for email in recipients(config)]
    # A settings edit should not replay old incidents to unchanged recipients.
    destinations.extend(('telegram', chat) for chat in telegram_recipients(config) if chat not in previous_chats)
    CapacityDelivery.objects.bulk_create([CapacityDelivery(notice=item, channel=channel, destination=destination,
                                                          retry_at=now) for item in items for channel, destination in destinations],
                                         batch_size=500, ignore_conflicts=True)
    from billing.background import request_work
    request_work("capacity_mail")


def queue_access_emails(items, channel, now):
    """Customer mail is independent of the owner's optional alert destinations."""
    if not items:
        return
    addresses = dict(get_user_model().objects.filter(pk__in=[item.owner_id for item in items],
        is_active=True).values_list('pk', 'email'))
    CapacityDelivery.objects.bulk_create([
        CapacityDelivery(notice=item, channel=channel, destination=addresses[item.owner_id], retry_at=now)
        for item in items if addresses.get(item.owner_id)
    ], batch_size=500, ignore_conflicts=True)
    from billing.background import request_work
    request_work("capacity_mail")


def send_access_email(row):
    from billing.models import Subscription
    from billing.services import entitlement
    from trading.models import TradingAccount
    owner = row.notice.owner
    sub = Subscription.objects.filter(owner=owner).select_related('package').first()
    access = entitlement(sub) if sub else {}
    accounts = TradingAccount.objects.filter(owner=owner)
    if (not owner.is_active or not owner.email or owner.email != row.destination
            or (settings.REQUIRE_VERIFIED_EMAIL and not owner.email_verified_at)
            or access.get('state') not in ('paid', 'grace')):
        return False
    remaining = access['slots'] - accounts.count()
    if remaining <= 0 or accounts.filter(created_at__gte=row.notice.created_at).exists():
        return False
    package = sub.active_package() or sub.package
    origin = (settings.IDENTITY_PUBLIC_URL or settings.PUBLIC_WEB_URL).rstrip('/')
    if row.channel == 'wait_email':
        if row.notice.resolved_at:
            return False
        subject = 'We’re preparing your TradeHum package'
        detail = (f'Your {package.name} subscription is active. We’re preparing space for your MT5 accounts. '
                  'We’ll email you when we’ve reserved enough space for your entire package and you can '
                  'add your accounts. No action is needed while you wait.')
        link, action = origin + reverse('customer-offers'), 'View packages'
    else:
        if (not row.notice.resolved_at or CapacityNotice.objects.filter(
                owner=owner, stage__in=('payment', 'account'), pk__gt=row.notice_id).exists()):
            return False
        from .capacity import accepting_hosts
        # A delayed send must still match the customer's own usable reservations.
        if WindowsSeat.objects.filter(owner=owner, account=None, host__in=accepting_hosts()).count() < remaining:
            raise ValueError('Waiting for account access')
        subject = 'You can now add your MT5 account'
        detail = (f'Your {package.name} package is ready. We’ve reserved space for your MT5 accounts. '
                  'Sign in to TradeHum and enter your MT5 account details to connect.')
        link, action = origin + reverse('account-register'), 'Add your MT5 account'
    body = f'{subject}\n\n{detail}\n\n{action}: {link}'
    html = render_to_string('operations/account_ready_email.html', {
        'subject':subject, 'detail':detail, 'link':link, 'action':action})
    if send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [owner.email], html_message=html) != 1:
        raise ValueError('Email not accepted')
    return True


def transmit(row):
    from .capacity import STAGES
    if row.notice.stage == 'distribution':
        item = row.notice
        layout = item.allocation['servers']
        servers = ', '.join(f"{s['name']} ({s['slots']})" for s in layout[:20])
        if len(layout) > 20:
            servers += f" and {len(layout)-20} more servers"
        subject = 'TradeHum · Multi-server allocation approved'
        origin = (settings.IDENTITY_PUBLIC_URL or settings.PUBLIC_WEB_URL).rstrip('/')
        link = origin + reverse('hosting-placement', args=[item.pk])
        body = (f"An owner approved {item.required} slots across {servers}. "
                f"MT5 verification is separate. View allocation #{item.pk} at {link}")
        if row.channel == 'telegram':
            send_telegram(body, row.destination)
        elif send_mail(subject, f'{item.owner.email}\n\n{body}', settings.DEFAULT_FROM_EMAIL, [row.destination]) != 1:
            raise ValueError('Email not accepted')
        return
    if row.channel == 'email':
        item = row.notice
        stage = STAGES[item.stage]
        summary = {
            'signup': 'A customer signed up while all available MT5 capacity was committed.',
            'payment': 'The customer’s package is waiting for a server that can accommodate all their accounts.',
            'account': 'An MT5 account is waiting for a suitable server allocation.',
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
            raise ValueError('Email not accepted')
        return
    subject = 'TradeHum · Windows terminal capacity needed'
    body = (f'{STAGES[row.notice.stage]} requires {row.notice.required} Windows slot(s). '
            f'Capacity alert #{row.notice_id}. Open Operations → Capacity alerts in the owner panel.')
    if row.notice.resolved_at:
        body += ' Capacity has since been restored.'
    send_telegram(body, row.destination)


def send_telegram(body, destination):
    # Only explicit Bot API user IDs can cross this boundary, never a channel
    # username, group ID, recipient list, or the legacy "configured chat" marker.
    if not private_user_id(destination) or not settings.CAPACITY_TELEGRAM_BOT_TOKEN:
        raise ValueError('Telegram setup required')
    url = f'https://api.telegram.org/bot{settings.CAPACITY_TELEGRAM_BOT_TOKEN}/sendMessage'
    payload = json.dumps({'chat_id': int(destination), 'text': body}).encode()
    req = http.Request(url, data=payload, headers={'Content-Type': 'application/json'})
    with http.urlopen(req, timeout=5) as response:
        try:
            result = json.load(response)
        except ValueError as exc:
            raise OSError('Telegram delivery unconfirmed') from exc
        if isinstance(result, dict) and result.get('ok') is False:
            raise ValueError('Message not accepted')
        if not isinstance(result, dict) or result.get('ok') is not True:
            raise OSError('Telegram delivery unconfirmed')


def send_delivery(row):
    if row.channel in ('ready_email', 'wait_email'):
        if not send_access_email(row):
            return False
    elif allowed_destination(row.channel, row.destination):
        transmit(row)
    else:
        return False


def deliver(limit=20):
    from billing.trial_notifications import deliver as deliver_trials
    from .delivery import process_outbox
    deliver_trials(limit)
    process_outbox(CapacityDelivery.objects.select_related("notice__owner"), send_delivery, limit)
