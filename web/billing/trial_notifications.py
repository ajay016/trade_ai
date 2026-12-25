from datetime import datetime
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse
from operations.models import TrialNotification
from operations.capacity_alerts import send_telegram, allowed_destination


def change_message(audit):
    def stamp(value):
        return datetime.fromisoformat(value).strftime('%d %b %Y at %H:%M UTC')

    verb = {'trial_extended': 'extended', 'trial_shortened': 'shortened', 'trial_ended': 'ended'}[audit.action]
    subject = f'Your TradeHum free trial has been {verb}'
    # Use the committed snapshot even when two adjustments arrive before
    # delivery. The internal reason is for the owner only.
    detail = (f'Your {audit.after["package"]} trial started on {stamp(audit.after["trial_start"])}. '
              f'Its previous end was {stamp(audit.before["trial_end"])}. ')
    deadline = stamp(audit.after['trial_end'])
    if verb == 'ended':
        detail += f'Trial access ended on {deadline}. You can choose a package to continue.'
    else:
        detail += f'Your updated trial end is {deadline}.'
    return subject, detail


def transmit(row):
    from .trials import requests
    customer = row.kind in ('requested', 'approved', 'change')
    if not customer and not allowed_destination(row.kind, row.destination):
        return False
    if row.kind == 'change':
        owner = row.change.subscription.owner
    else:
        item = requests().get(pk=row.request_id)
        owner = item.owner
    if customer and (not owner.is_active or not row.destination or owner.email != row.destination or
                     (settings.REQUIRE_VERIFIED_EMAIL and not owner.email_verified_at)):
        return 'Customer email no longer eligible.' if row.kind == 'change' else False
    origin = (settings.IDENTITY_PUBLIC_URL or settings.PUBLIC_WEB_URL).rstrip('/')
    if row.kind == 'change':
        subject, detail = change_message(row.change)
        link, action = origin + reverse('customer-offers'), 'View packages'
    elif row.kind == 'requested':
        if item.status != 'pending':
            return False
        subject = 'We received your TradeHum free trial request'
        detail = (f'Your request for {item.package.name} is waiting for approval. Your trial hasn’t started yet. '
                  'Reviews usually take 1–2 days. If approved, we’ll email you the start and end times '
                  'and a link to add your MT5 account. No action is needed while you wait.')
        link, action = origin + reverse('customer-offers'), 'View packages'
    elif row.kind == 'approved':
        if item.status != 'active':
            return 'Trial ended before delivery.'
        subject = 'Your TradeHum free trial is approved'
        sub = item.owner.subscription
        detail = (f'Your {item.package.name} trial started on {sub.trial_start:%d %b %Y at %H:%M UTC} '
                  f'and ends on {sub.trial_end:%d %b %Y at %H:%M UTC}. '
                  f'You can now add up to {item.slots} MT5 account{"s" if item.slots != 1 else ""}.')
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
        send_telegram(body, row.destination)
    else:
        html = render_to_string('billing/trial_email.html', {'title':subject, 'detail':detail,'action':action,'link':link})
        if send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [row.destination], html_message=html) != 1:
            raise ValueError('Email not accepted')


def deliver(limit):
    from operations.delivery import process_outbox
    process_outbox(TrialNotification.objects.all(), transmit, limit)
