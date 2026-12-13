"""A durable partner claim is granted only after a successful MT5 login for this account."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from operations.models import BrokerEnrollment
from . import exness_report
from .models import ExnessClientClaim, TradingAccount


MESSAGES = {
    'pending': ('Pending partner verification', 'TradeHum checks the Exness partner report automatically after MT5 accepts your login. New referrals can take time to appear.'),
    'not_listed': ('Exness partner link required', 'Your MT5 login is verified. This account does not appear in TradeHum’s Exness partner report yet. Trading is blocked until it appears. After a partner change, use the new real MT5 login created after approval. We will check again automatically.'),
    'unavailable': ('Verification temporarily unavailable', 'TradeHum could not read the complete Exness partner report. Trading is blocked until the automatic check succeeds.'),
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


def retry_due_partner_check(host):
    """Retry one proven customer login per host pass, including after a restart."""
    cutoff = timezone.now() - timedelta(minutes=5)
    due = TradingAccount.objects.filter(
        broker__iexact='Exness', environment='live', owner__is_superuser=False,
        partner_status__in=('', 'pending', 'not_listed', 'unavailable'), identity_fingerprint__isnull=False,
        brokerenrollment__host=host, brokerenrollment__enabled=True,
        brokerenrollment__code='LIVE_LOGIN_VERIFIED', brokerenrollment__verified_at__isnull=False,
    ).filter(Q(partner_checked_at__isnull=True) | Q(partner_checked_at__lte=cutoff))
    pk = due.order_by(F('partner_checked_at').asc(nulls_first=True), 'pk').values_list('pk', flat=True).first()
    if pk is not None:
        try:
            check(pk, retry_before=cutoff)
        except (TradingAccount.DoesNotExist, ValidationError):
            # Removal or credential rotation can win the race with the queued check.
            pass


def check(account_id, *, retry_before=None):
    with transaction.atomic():
        account = TradingAccount.objects.select_for_update().get(pk=account_id)
        status = account.effective_partner_status
        if status in ('', 'verified'):
            return status
        if retry_before is not None and (status not in ('pending', 'not_listed', 'unavailable') or
                (account.partner_checked_at and account.partner_checked_at > retry_before)):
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
        state = 'not_listed'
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
            from .admission import lock_client
            lock_client(uid)
            claim, _ = ExnessClientClaim.objects.get_or_create(client_uid=uid, defaults={'owner_id': current.owner_id})
            state = 'verified' if claim.owner_id == current.owner_id else 'conflict'
            if state == 'conflict':
                claim.conflicting_profiles.add(current.owner_id)
        if state == 'verified':
            from .models import PartnerAdmission
            PartnerAdmission.objects.filter(account=current).delete()
        current.partner_status = state
        current.save(update_fields=['partner_status'])
        return state
