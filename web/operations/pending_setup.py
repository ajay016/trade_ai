"""Resume paid MT5 registrations after the allocator supplies an account-bound seat."""
import json
import logging
from datetime import timedelta

from cryptography.fernet import InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ObjectDoesNotExist, ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Exists, F, OuterRef, Q
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from billing.models import Subscription
from billing.services import entitlement
from worker_gateway.security import cipher
from . import enrollment, provisioning
from .account_mode import verified_code
from .automation import connection_template
from .models import BrokerEnrollment, PendingAccountSetup, TerminalPreparation, WindowsSeat

MESSAGES = {
    'waiting': 'We’ve received your MT5 account details. We’ll email you when setup is complete.',
    'verifying': 'Your MT5 account is being verified. You can leave this page.',
    'attention': 'Your MT5 account needs attention. Review your connection details.',
    'cancelled': 'Setup stopped because your package no longer covers this account.',
}


def pending_receipt(account_id):
    state = PendingAccountSetup.objects.filter(pk=account_id).values_list('state', flat=True).first()
    if state in MESSAGES:
        return {'status': 'SETUP_' + state.upper(), 'message': MESSAGES[state], 'verified': False}


@sensitive_variables()
def save_details(account, login, password, now):
    if not isinstance(password, str) or not 1 <= len(password) <= 256 or any(ord(c) < 32 for c in password):
        raise ValidationError('Enter your MT5 trading password.')
    payload = [str(account.pk), str(account.owner_id), account.enrollment_fingerprint, login, password]
    PendingAccountSetup.objects.update_or_create(account=account, defaults={
        'state': 'waiting', 'protected_details': cipher().encrypt(json.dumps(payload).encode()),
        'expires_at': now + timedelta(days=7), 'retry_at': now, 'attempts': 0,
        'completed_email_at': None, 'delivery_started_at': None,
    })
    from billing.background import request_work
    request_work('capacity')


def set_state(job, state):
    job.state = state
    job.protected_details = b''
    job.save(update_fields=['state', 'protected_details'])


def package_covers_setup(account, sub, now):
    if not account.owner.is_active:
        return False
    if account.team_included or settings.LOCAL_COMPOSE:
        from .entry_access import subscription_access
        access = subscription_access(account, at=now)
        if account.team_included or access["state"] in {"owner", "trial", "complimentary"}:
            return access["eligible"]
    if not sub:
        return False
    access = entitlement(sub, now)
    if access['state'] not in ('paid', 'grace'):
        return False
    from billing.models import PackageAccountChoice
    from trading.models import TradingAccount
    choice = PackageAccountChoice.objects.filter(account=account).first()
    if choice:
        return choice.selected if choice.hosting_retained is None else choice.hosting_retained
    return TradingAccount.objects.filter(owner_id=account.owner_id, team_included=False).count() <= access['slots']


def native_target(account_id):
    """An existing Windows-managed installation has no paired remote agent."""
    return (WindowsSeat.objects.filter(account_id=account_id, host__name=settings.LOCAL_MT5_NODE,
                                        host__hostconnection__isnull=True).exists()
            or TerminalPreparation.objects.filter(pk=account_id, slot__host__name=settings.LOCAL_MT5_NODE,
                                                   slot__host__hostconnection__isnull=True).exists())


@sensitive_variables()
@transaction.atomic
def correct_pending(account, login, password):
    sub = Subscription.objects.select_for_update().filter(owner=account.owner).first()
    job = PendingAccountSetup.objects.select_for_update().filter(pk=account.pk).first()
    native = settings.LOCAL_COMPOSE_CONTAINER and native_target(account.pk)
    if not native and (not job or job.state not in ('waiting', 'attention', 'cancelled')):
        return False
    if native:
        from .deletion_check import require_not_deleting
        require_not_deleting(account.pk)
        if enrollment.execution_busy(account.pk) or (job and job.state == 'verifying'):
            raise ValidationError('Disable automation or wait for verification to finish before changing your MT5 connection.')
    enrollment.validate_credentials(account, login, password)
    now = timezone.now()
    if not package_covers_setup(account, sub, now):
        raise ValidationError('This MT5 account needs a place in your active package before setup can continue.')
    if job and job.state == 'cancelled':
        # A renewed entitlement starts a new wait at the time of the new submission.
        PendingAccountSetup.objects.filter(pk=account.pk).update(submitted_at=now)
    save_details(account, login, password, now)
    return True


def dispatch(account_id, now, *, native_only=False):
    # Only old, unproven registrations can lack a preflight receipt. Recheck
    # before touching credentials or provisioning, outside all allocator locks.
    from trading.admission import screen
    from trading.models import TradingAccount
    old = TradingAccount.objects.filter(
        pk=account_id, environment='live', owner__is_superuser=False,
        identity_fingerprint__isnull=True, partneradmission__isnull=True,
        pendingaccountsetup__state='waiting', pendingaccountsetup__expires_at__gt=now,
        pendingaccountsetup__retry_at__lte=now).first()
    proof = None
    if old:
        try:
            proof = screen(old.broker, old.server, old.enrollment_fingerprint)
        except ValidationError as exc:
            if exc.code != 'partner_missing':
                raise
            proof = (old.enrollment_fingerprint, None)
    return _dispatch(account_id, now, native_only=native_only, proof=proof)


@sensitive_variables()
@transaction.atomic
def _dispatch(account_id, now, *, native_only, proof):
    from .capacity import lock_pool
    from trading.models import PartnerAdmission
    from trading.admission import check_owner
    lock_pool()
    # Match settlement's subscription-before-request order when both race at the boundary.
    sub = Subscription.objects.select_for_update(of=('self',)).filter(owner__tradingaccount__pk=account_id).first()
    job = PendingAccountSetup.objects.select_for_update(of=('self',), skip_locked=True).select_related(
        'account__owner').filter(pk=account_id, state='waiting', retry_at__lte=now).first()
    if not job:
        return
    account = job.account
    if not package_covers_setup(account, sub, now):
        set_state(job, 'cancelled')
        return
    if job.expires_at <= now:
        set_state(job, 'attention')
        return
    if account.environment == 'live' and not account.owner.is_superuser and not account.identity_fingerprint:
        # A different customer may have proved ownership while this package waited.
        receipt = PartnerAdmission.objects.filter(account=account).first()
        if receipt:
            uid = receipt.client_uid
        elif proof and proof[0] == account.enrollment_fingerprint:
            uid = proof[1]
        else:
            raise ValidationError('Partner check must be repeated.')
        if uid:
            try:
                check_owner(uid, account.owner_id)
            except ValidationError as exc:
                if exc.code != 'partner_conflict':
                    raise
                uid = None
        if not uid:
            # Only discard an untouched draft. Never remove an installed account.
            if not (TerminalPreparation.objects.filter(pk=account.pk).exists()
                    or BrokerEnrollment.objects.filter(pk=account.pk).exists()):
                from trading.account_removal import _remove
                WindowsSeat.objects.filter(account=account).update(account=None)
                _remove(account.owner, account.pk, account.label)
            else:
                set_state(job, 'attention')
            return
        if not receipt:
            PartnerAdmission.objects.create(account=account, client_uid=uid, checked_at=now)
    seat = WindowsSeat.objects.filter(account=account).first()
    prep = TerminalPreparation.objects.filter(pk=account.pk).first()
    if not seat and not prep:
        job.retry_at = now + timedelta(minutes=1)
        job.save(update_fields=['retry_at'])
        return
    from .capacity import accepting_hosts
    host_id = seat.host_id if seat else prep.slot.host_id
    # Recheck after locking. A seat can move between the batch scan and dispatch.
    if native_only or settings.LOCAL_COMPOSE_CONTAINER:
        from .models import WorkerHost
        local = WorkerHost.objects.filter(pk=host_id, name=settings.LOCAL_MT5_NODE,
                                          hostconnection__isnull=True).exists()
        if local != native_only:
            return
    if not accepting_hosts(now).filter(pk=host_id).exists():
        job.retry_at = now + timedelta(minutes=1)
        job.save(update_fields=['retry_at'])
        return
    try:
        identity, owner, fingerprint, login, password = json.loads(cipher().decrypt(bytes(job.protected_details)))
    except (InvalidToken, ValueError, UnicodeError):
        set_state(job, 'attention')
        return
    if (identity, owner, fingerprint) != (str(account.pk), str(account.owner_id), account.enrollment_fingerprint):
        set_state(job, 'attention')
        return
    template = connection_template(account)
    if template.host_id != host_id:
        raise ValidationError('The reserved machine has changed.')
    if not prep or prep.code not in enrollment.READY_PREPARATIONS:
        result = provisioning.prepare(template.actor, account.pk, template.pk, source='web')
        if result['status'] not in enrollment.READY_PREPARATIONS:
            raise ValidationError('Terminal preparation will be retried.')
    enrollment.enroll(account.owner, account.pk, login, password)
    # Commit the host-bound enrollment and removal of the staging ciphertext together.
    # The existing local onboarding loop or remote agent performs the broker check.
    set_state(job, 'verifying')


def verify_native_setups(limit=20):
    """Run on Windows only. A container must never open a terminal or use DPAPI."""
    from .terminal_capacity import verification_slot
    if settings.LOCAL_COMPOSE_CONTAINER:
        return
    now = timezone.now()
    submitted = PendingAccountSetup.objects.filter(pk=OuterRef('pk'), state='verifying', retry_at__lte=now)
    waiting = BrokerEnrollment.objects.filter(
        host__name=settings.LOCAL_MT5_NODE, host__hostconnection__isnull=True, enabled=True,
    ).exclude(code__in=enrollment.PERMANENT).filter(
        Q(next_attempt_at=None) | Q(next_attempt_at__lte=now),
        Q(code='REMOTE_VERIFICATION_PENDING') | (Q(verified_at=None) & Exists(submitted)),
    ).order_by('next_attempt_at', 'pk')
    for key in list(waiting.values_list('pk', flat=True)[:limit]):
        try:
            account = BrokerEnrollment.objects.defer('protected_secret').select_related('account__owner').get(pk=key).account
            sub = Subscription.objects.filter(owner_id=account.owner_id).first()
            if not package_covers_setup(account, sub, now):
                continue
            with verification_slot(key):
                if native_target(key) and waiting.filter(pk=key).exists():
                    enrollment.connect_once(connection_template(account).actor, key)
        except (OSError, ValidationError, ObjectDoesNotExist, ImproperlyConfigured):
            PendingAccountSetup.objects.filter(pk=key, state='verifying').update(
                retry_at=now + timedelta(minutes=1), attempts=F('attempts') + 1)


@transaction.atomic
def claim_result(account_id, now):
    job = PendingAccountSetup.objects.select_for_update(skip_locked=True, of=('self',)).select_related(
        'account__owner').filter(pk=account_id, completed_email_at=None, delivery_started_at=None, retry_at__lte=now).first()
    if not job:
        return
    row = BrokerEnrollment.objects.filter(pk=account_id).first()
    if job.state == 'verifying' and row:
        if row.code == verified_code(job.account) and row.verified_at:
            partner = job.account.effective_partner_status
            if partner in ('pending', 'unavailable'):
                job.retry_at = now + timedelta(minutes=1)
                job.save(update_fields=['retry_at'])
                return
            set_state(job, 'connected' if partner in ('', 'verified') else 'attention')
        elif row.code in enrollment.PERMANENT:
            set_state(job, 'attention')
    if job.state not in ('connected', 'attention') or not job.account.owner.is_active:
        return
    job.delivery_started_at = now
    job.save(update_fields=['delivery_started_at'])
    return job


def notify_result(account_id, now):
    from .delivery import ambiguous
    rejected = PendingAccountSetup.objects.filter(
        pk=account_id, state='verifying', account__partner_status='conflict',
        account__creation_request_id__isnull=False, account__partneradmission__isnull=False
    ).select_related('account__owner').first()
    if rejected:
        from trading.account_removal import discard_registration
        discard_registration(rejected.account.owner, account_id)
        return
    job = claim_result(account_id, now)
    if job is None:
        return
    claim = PendingAccountSetup.objects.filter(pk=account_id, delivery_started_at=now)
    subject = 'Your MT5 account is connected' if job.state == 'connected' else 'Your MT5 account needs attention'
    origin = (settings.IDENTITY_PUBLIC_URL or settings.PUBLIC_WEB_URL).rstrip('/')
    link = origin + reverse('account-connection', args=[account_id])
    from django.template.loader import render_to_string
    html = render_to_string('operations/account_setup_email.html', {'subject':subject, 'account':job.account.label,
                                                                     'link':link})
    try:
        sent = send_mail(subject, f'{subject}. Open the connection details for {job.account.label}: {link}',
                         settings.DEFAULT_FROM_EMAIL, [job.account.owner.email], html_message=html)
        if sent != 1:
            raise ValueError('Email was not accepted.')
    except (OSError, ValueError, ImproperlyConfigured) as exc:
        if ambiguous(exc):
            return
        # SMTP availability cannot undo a broker verification or hide a required correction.
        claim.update(delivery_started_at=None, retry_at=now + timedelta(minutes=2), attempts=F('attempts') + 1)
        logging.getLogger(__name__).warning('Deferred account setup notification for %s', account_id)
        return
    claim.update(completed_email_at=now, delivery_started_at=None)


@transaction.atomic
def retry_setup(actor, request_id, *, now=None):
    from .services import _root
    from billing.models import BillingAudit
    _root(actor)
    now = now or timezone.now()
    job = PendingAccountSetup.objects.select_for_update().get(pk=request_id)
    if job.state != 'waiting' or not job.protected_details or job.expires_at <= now:
        raise ValidationError('Only a waiting request with current credentials can be retried.')
    if job.retry_at > now:
        job.retry_at = now
        job.save(update_fields=['retry_at'])
        BillingAudit.objects.create(actor=actor, action='mt5_setup_retry', reason='Owner requested a setup retry',
                                    after={'account':str(request_id)})
    from billing.background import capacity_changed
    capacity_changed()
    return job


def process_pending(limit=20, *, setups=True, notifications=True, native_only=False):
    now = timezone.now()
    seats = WindowsSeat.objects.filter(account_id=OuterRef('pk'))
    prepared = TerminalPreparation.objects.filter(pk=OuterRef('pk'))
    from billing.services import overdue_profit_invoices
    changed_access = Subscription.objects.filter(owner_id=OuterRef('account__owner_id')).filter(
        Q(paid_through__lte=now, profit_started_at=None) | Q(payment_hold=True) |
        Q(profit_started_at__isnull=False, cancelled_at__isnull=False))
    overdue = overdue_profit_invoices(now).filter(subscription__owner_id=OuterRef('account__owner_id'))
    due = PendingAccountSetup.objects.filter(retry_at__lte=now)
    waiting = due.filter(state='waiting').filter(Exists(seats) | Exists(prepared) | Exists(changed_access) |
        Exists(overdue) | Q(account__owner__subscription__isnull=True) |
        Q(account__packageaccountchoice__selected=False,account__packageaccountchoice__hosting_retained__isnull=True) |
        Q(account__packageaccountchoice__hosting_retained=False) | Q(expires_at__lte=now) | Q(account__owner__is_active=False))
    if native_only or settings.LOCAL_COMPOSE_CONTAINER:
        # Local terminal preparation requires the Windows filesystem and DPAPI.
        # Exclude it before slicing so it cannot obstruct remote work.
        local = Exists(seats.filter(host__name=settings.LOCAL_MT5_NODE, host__hostconnection__isnull=True)) | Exists(
            prepared.filter(slot__host__name=settings.LOCAL_MT5_NODE, slot__host__hostconnection__isnull=True))
        waiting = waiting.filter(local if native_only else ~local)
    finished = BrokerEnrollment.objects.filter(pk=OuterRef('pk')).filter(
        Q(verified_at__isnull=False) | Q(code__in=enrollment.PERMANENT))
    alerts = due.filter(account__owner__is_active=True, completed_email_at=None, delivery_started_at=None).filter(
        Q(state__in=['attention', 'connected']) | (Q(state='verifying') & Exists(finished)))
    for enabled, query, handler in ((setups, waiting, dispatch), (notifications, alerts, notify_result)):
        if not enabled:
            continue
        ids = list(query.order_by('retry_at', 'submitted_at', 'pk').values_list('pk', flat=True)[:limit])
        for pk in ids:
            try:
                if native_only and handler is dispatch:
                    dispatch(pk, now, native_only=True)
                else:
                    handler(pk, now)
            except (OSError, ValidationError, ObjectDoesNotExist, ImproperlyConfigured):
                PendingAccountSetup.objects.filter(pk=pk).update(
                    retry_at=now + timedelta(minutes=2), attempts=F('attempts') + 1)
                logging.getLogger(__name__).warning('Deferred MT5 setup retry for account %s', pk)
        if len(ids) == limit:
            from billing.background import request_work
            request_work('capacity' if handler is dispatch else 'capacity_mail')
