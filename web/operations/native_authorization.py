"""Internal per-send authorization contract; no broker or public HTTP endpoint.

Activation and native worker transport are separate gates. This module neither
creates approvals nor turns rehearsal intents into executable broker requests.
"""
from datetime import timedelta
from pathlib import PureWindowsPath
import re
from uuid import UUID
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import AccountExecutionApproval, BrokerEnrollment, AccountWorker, NativeGrantEvent,AccountRuntimeControl
from .entry_access import require_dispatch_checks
from .services import checked_lease


def digest(value):
    return isinstance(value,str) and len(value)==64 and all(c in '0123456789abcdef' for c in value)


@transaction.atomic
def _grant(account_id,worker,epoch,operation,request_digest,account_key,settings_digest,identity,terminal_path,now,close_command=None,*,at=None,additional_digests=()):
    from .models import TerminalTransfer
    account = TradingAccount.objects.select_for_update().get(pk=account_id)
    # Read after acquiring the account lock so a concurrent transfer is visible.
    if TerminalTransfer.objects.filter(account_id=account_id,finished_at=None).exists():
        raise ValidationError('ACCOUNT_TRANSFER_IN_PROGRESS')
    control=AccountRuntimeControl.objects.filter(pk=account_id).first()
    emergency=bool(close_command and control and control.desired=='close_only')
    if not control or control.desired not in (('close_only',) if emergency else ('running',)):
        raise ValidationError('RUNTIME_STOP_REQUESTED')
    if emergency and (operation!='management' or str(control.close_command_id)!=str(close_command)):
        raise ValidationError('CLOSE_ONLY_REQUEST_REQUIRED')
    try:lease=checked_lease(account.pk,worker,epoch,now,purpose='close_all' if emergency else 'runtime',
                          close_command=control.close_command_id if emergency else None)
    except ValidationError:raise ValidationError('EXECUTION_LEASE_REQUIRED') from None
    approval=AccountExecutionApproval.objects.select_related('actor','slot').filter(pk=account.pk).first()
    if (not approval or not approval.enabled or approval.expires_at<=now
        or not approval.actor.is_active or not approval.actor.is_superuser):
        raise ValidationError('ACCOUNT_EXECUTION_APPROVAL_REQUIRED')
    reader=AccountWorker.objects.filter(pk=account.pk).first()
    enrollment=BrokerEnrollment.objects.filter(pk=account.pk).first()
    if (not reader or reader.slot_id!=approval.slot_id or not enrollment
        or enrollment.version!=approval.enrollment_version or enrollment.host_id!=approval.slot.host_id
        or identity!=account.identity_fingerprint or identity!=approval.identity_fingerprint
        or account_key!=approval.account_key or settings_digest!=approval.settings_digest
        or PureWindowsPath(terminal_path)!=PureWindowsPath(approval.terminal_path)
        or PureWindowsPath(terminal_path)!=PureWindowsPath(approval.slot.terminal_path)):
        raise ValidationError('ACCOUNT_EXECUTION_BINDING_CHANGED')
    require_dispatch_checks(account.pk,worker,epoch,operation,at=at)
    # A grant cannot outlive the owner approval or the worker's fencing lease.
    expires=min(now+timedelta(seconds=3),lease.expires_at,approval.expires_at)
    NativeGrantEvent.objects.create(account=account,worker=worker,epoch=epoch,operation=operation,
        request_digest=request_digest,code='NATIVE_SEND_GRANT_ISSUED',expires_at=expires)
    if additional_digests:
        NativeGrantEvent.objects.bulk_create([
            NativeGrantEvent(account=account, worker=worker, epoch=epoch, operation=operation,
                             request_digest=d, code='NATIVE_SEND_GRANT_ISSUED', expires_at=expires)
            for d in additional_digests])
    return dict(account_id=str(account.pk),account_key=account_key,settings_digest=settings_digest,
        operation=operation,request_digest=request_digest,expires_at=expires.isoformat())


def authorize(account_id,worker,epoch,operation,request_digest,account_key,settings_digest,identity,terminal_path,*,at=None,close_command=None,additional_digests=()):
    """Trusted worker service only; authenticated transport must bind the caller.

    Denials persist separately from rolled-back authorization transactions.
    Storing only hashes/codes avoids leaking channel text or broker credentials.
    """
    now=at or timezone.now()
    if (timezone.is_naive(now) or type(epoch) is not int or epoch<1
        or not isinstance(operation,str) or operation not in {'entry','management','cancel','replacement_close'}
        or not all(digest(v) for v in (request_digest,account_key,settings_digest,identity))
        or not isinstance(terminal_path,str) or len(terminal_path)>500
        or not PureWindowsPath(terminal_path).is_absolute()):
        raise ValidationError('INVALID_NATIVE_GRANT_REQUEST')
    worker=UUID(str(worker));account_id=UUID(str(account_id))
    try:
        return _grant(account_id,worker,epoch,operation,request_digest,account_key,settings_digest,identity,terminal_path,now,close_command,at=at,additional_digests=additional_digests)
    except ValidationError as error:
        if TradingAccount.objects.filter(pk=account_id).exists():
            # Preserve the actionable reason without persisting exception text,
            # which could contain private connection or database details.
            reason=error.messages[0] if error.messages else ''
            code=reason if re.fullmatch(r'[A-Z][A-Z0-9_]{1,47}',reason) else 'NATIVE_SEND_GRANT_DENIED'
            NativeGrantEvent.objects.create(account_id=account_id,worker=worker,epoch=epoch,
                operation=operation,request_digest=request_digest,code=code)
        raise


def authorize_entry_group(account_id, worker, *, request_digests, operation, **binding):
    if (operation != 'entry' or not isinstance(request_digests, list) or len(request_digests) not in (2, 3)
            or not all(digest(d) for d in request_digests) or len(set(request_digests)) != len(request_digests)):
        raise ValidationError('INVALID_NATIVE_GRANT_REQUEST')
    # All approval, slot, lease, billing and stop checks bind the same account
    # under its row lock. Audit every leg, giving each the same expiry.
    first = authorize(account_id, worker, operation='entry', request_digest=request_digests[0],
                      additional_digests=request_digests[1:], **binding)
    return {'grants':[dict(first, request_digest=d) for d in request_digests]}


def approval_status(account_id):
    from django.conf import settings
    from .models import AccountLease
    connected=settings.NATIVE_GRANTS_ENABLED and AccountLease.objects.filter(account_id=account_id,expires_at__gt=timezone.now()).exists()
    row=AccountExecutionApproval.objects.filter(pk=account_id).first()
    return {'account':str(account_id),'approval_recorded':row is not None,
            'approval_enabled':bool(row and row.enabled),'expires_at':row.expires_at.isoformat() if row else None,
            'orders_enabled':False,'worker_transport':'Worker lease active' if connected else 'No active native worker lease',
            'events':list(NativeGrantEvent.objects.filter(account_id=account_id).order_by('-pk').values(
                'operation','code','recorded_at')[:20])}
