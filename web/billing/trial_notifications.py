from datetime import timedelta
from urllib.error import URLError
import smtplib
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from operations.models import TrialNotification
from operations.capacity_alerts import send_telegram


def transmit(row):
    from .trials import requests
    item = requests().get(pk=row.request_id)
    origin = (settings.IDENTITY_PUBLIC_URL or settings.PUBLIC_WEB_URL).rstrip('/')
    if row.kind == 'approved':
        if item.status != 'active':
            return 'Trial ended before delivery.'
        subject = 'Your TradeHum free trial is approved'
        detail = f'Your trial is ready. You can now add up to {item.slots} MT5 account(s). Your trial ends {item.owner.subscription.trial_end:%d %b %Y at %H:%M UTC}.'
        link, action = origin + reverse('account-register'), 'Add your MT5 account'
    else:
        subject = ('TradeHum · Free trial awaiting approval' if item.status == 'pending' else
                   'TradeHum · Free trial request reviewed')
        detail = (f'{item.owner.email} requested a free trial for {item.package.name}. '
                  f'Request #{item.pk} · {item.slots} account(s) · {item.submitted_at:%d %b %Y at %H:%M UTC}.')
        if item.status != 'pending':
            detail += f' Current status: {item.status}.'
        link, action = origin + reverse('trial-queue') + f'?status={item.status}&request={item.pk}', 'View trial request'
    body = f'{subject}\n\n{detail}\n\n{action}: {link}'
    if row.kind == 'telegram':
        send_telegram(body)
    else:
        html = render_to_string('billing/trial_email.html', {'title':subject, 'detail':detail,'action':action,'link':link})
        if send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [row.destination], html_message=html) != 1:
            raise OSError('Email not accepted')


def deliver(limit):
    for _ in range(limit):
        now = timezone.now()
        with transaction.atomic():
            row = TrialNotification.objects.select_for_update(skip_locked=True).filter(
                sent_at=None, retry_at__lte=now).order_by('retry_at','pk').first()
            if row is None:
                return
            row.attempts += 1
            try:
                issue = transmit(row)
            except (OSError, smtplib.SMTPException, URLError, ValueError):
                row.issue = 'Delivery failed. Retry scheduled.'
                row.retry_at = now + timedelta(minutes=min(60, 2 ** min(row.attempts - 1, 6)))
            else:
                row.sent_at, row.issue = now, issue or ''
            row.save()
