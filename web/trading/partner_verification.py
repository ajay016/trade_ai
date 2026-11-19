"""A durable partner claim is granted only after a successful MT5 login for this account."""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from operations.models import BrokerEnrollment
from . import exness_report
from .models import ExnessClientClaim, TradingAccount


MESSAGES = {
    'pending': ('Pending partner verification', 'Verify your MT5 login, then check whether Exness lists it under our partner account. New referrals can take time to appear.'),
    'unavailable': ('Verification temporarily unavailable', 'Retry the partner check shortly. Contact support if the problem continues.'),
    'conflict': ('Account recovery required', 'This Exness client is already linked to another profile. Sign in to your original profile or contact support.'),
    'verified': ('Exness partner verified', 'This MT5 login is linked to your customer profile.'),
}


def require_verified(account):
    if account.partner_status and account.partner_status != 'verified':
        raise ValidationError(' '.join(MESSAGES.get(account.partner_status, MESSAGES['unavailable'])))


def check(account_id):
    with transaction.atomic():
        account = TradingAccount.objects.select_for_update().get(pk=account_id)
        if account.partner_status in ('', 'verified'):
            return account.partner_status
        enrollment = BrokerEnrollment.objects.filter(account=account, enabled=True, code='LIVE_LOGIN_VERIFIED',
            verified_at__isnull=False).values_list('version', flat=True).first()
        if not enrollment or not account.identity_fingerprint:
            raise ValidationError('Verify your real MT5 login before checking partner verification.')
        started = timezone.now()
        if account.partner_checked_at and started - account.partner_checked_at < timedelta(seconds=30):
            return account.partner_status
        account.partner_checked_at = started
        account.save(update_fields=['partner_checked_at'])
    # External I/O must not hold locks on the account, its worker, or customer.
    try:
        uid = exness_report.lookup(account)
        state = 'pending'
    except exness_report.ReportUnavailable:
        uid, state = None, 'unavailable'
    with transaction.atomic():
        current = TradingAccount.objects.select_for_update().get(pk=account_id)
        if (current.partner_checked_at != started or current.owner_id != account.owner_id or
                current.identity_fingerprint != account.identity_fingerprint or
                not BrokerEnrollment.objects.filter(account=current, version=enrollment, enabled=True,
                    code='LIVE_LOGIN_VERIFIED', verified_at__isnull=False).exists()):
            return current.partner_status
        if uid is not None:
            claim, _ = ExnessClientClaim.objects.get_or_create(client_uid=uid, defaults={'owner_id': current.owner_id})
            state = 'verified' if claim.owner_id == current.owner_id else 'conflict'
        current.partner_status = state
        current.save(update_fields=['partner_status'])
        return state
