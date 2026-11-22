"""A durable partner claim is granted only after a successful MT5 login for this account."""
from datetime import timedelta

from django.contrib.auth import get_user_model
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


RECOVER_PROFILE = 'Recover your original profile to resolve its outstanding payment before adding or activating accounts.'


def original_payment_due(owner_id, at=None):
    from billing.models import Invoice
    from django.db.models import F, Q
    now = at or timezone.now()
    original_owners = ExnessClientClaim.objects.filter(conflicting_profiles=owner_id).values('owner_id')
    # Posted daily charges remain owed during the original customer's payment window.
    due = Q(kind__in=('profit', 'profit_adjustment'), period_start__lte=now) | Q(
        kind='monthly', period_start=F('subscription__paid_through'), access_end__lte=now)
    return Invoice.objects.filter(due, subscription__owner_id__in=original_owners,
                                  paid_at__isnull=True, review_required=False, amount__gt=0).exists()


def require_verified(account):
    if not account.owner.is_superuser and original_payment_due(account.owner_id):
        raise ValidationError(RECOVER_PROFILE)
    if account.environment == 'demo' and not account.owner.is_superuser:
        from billing.models import Subscription
        from django.db.models import Q
        from operations.models import AccountRuntimeControl
        paid = Subscription.objects.filter(Q(paid_through__isnull=False) | Q(profit_started_at__isnull=False),
                                           owner_id=account.owner_id).exists()
        # A trial demo cannot be newly activated after conversion. Existing workers
        # must still be recoverable to manage positions they already hold.
        if paid and not AccountRuntimeControl.objects.filter(account=account, desired='running').exists():
            raise ValidationError('Use a real Exness MT5 account to activate trading on your paid package.')
    status = account.effective_partner_status
    if status and status != 'verified':
        raise ValidationError(' '.join(MESSAGES.get(status, MESSAGES['unavailable'])))


def check(account_id):
    with transaction.atomic():
        account = TradingAccount.objects.select_for_update().get(pk=account_id)
        status = account.effective_partner_status
        if status in ('', 'verified'):
            return status
        enrollment = BrokerEnrollment.objects.filter(account=account, enabled=True, code='LIVE_LOGIN_VERIFIED',
            verified_at__isnull=False).values_list('version', flat=True).first()
        if not enrollment or not account.identity_fingerprint:
            raise ValidationError('Verify your real MT5 login before checking partner verification.')
        started = timezone.now()
        if account.partner_checked_at and started - account.partner_checked_at < timedelta(seconds=30):
            return status
        account.partner_checked_at = started
        account.save(update_fields=['partner_checked_at'])
    # External I/O must not hold locks on the account, its worker, or customer.
    try:
        uid = exness_report.lookup(account)
        state = 'pending'
    except exness_report.ReportUnavailable:
        uid, state = None, 'unavailable'
    with transaction.atomic():
        # Registration and runtime controls also lock the profile before the account.
        get_user_model().objects.select_for_update().get(pk=account.owner_id)
        current = TradingAccount.objects.select_for_update().get(pk=account_id)
        if (current.partner_checked_at != started or current.owner_id != account.owner_id or
                current.identity_fingerprint != account.identity_fingerprint or
                not BrokerEnrollment.objects.filter(account=current, version=enrollment, enabled=True,
                    code='LIVE_LOGIN_VERIFIED', verified_at__isnull=False).exists()):
            return current.effective_partner_status
        if uid is not None:
            claim, _ = ExnessClientClaim.objects.get_or_create(client_uid=uid, defaults={'owner_id': current.owner_id})
            state = 'verified' if claim.owner_id == current.owner_id else 'conflict'
            if state == 'conflict':
                claim.conflicting_profiles.add(current.owner_id)
        current.partner_status = state
        current.save(update_fields=['partner_status'])
        return state
