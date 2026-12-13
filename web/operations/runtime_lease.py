"""Authenticated process fencing; does not approve policies or start processes."""
from datetime import timedelta
from pathlib import PureWindowsPath
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import AccountExecutionApproval,AccountWorker,BrokerEnrollment,AccountRuntimeControl
from .services import acquire_lease,checked_lease
from .entry_access import require_dispatch_checks
from .native_authorization import digest


@transaction.atomic
def renew(account_id,worker,epoch,settings_digest,account_key,identity,terminal_path,*,at=None,close_command=None,credential_id=None):
    now=at or timezone.now()
    if (type(epoch) is not int or epoch<0 or timezone.is_naive(now)
        or not all(digest(v) for v in (settings_digest,account_key,identity))
        or not isinstance(terminal_path,str) or len(terminal_path)>500
        or not PureWindowsPath(terminal_path).is_absolute()):
        raise ValidationError('INVALID_RUNTIME_LEASE')
    from .models import TerminalTransfer
    account = TradingAccount.objects.select_for_update().get(pk=account_id)
    # Read after acquiring the account lock so a concurrent transfer is visible.
    if TerminalTransfer.objects.filter(account_id=account_id,finished_at=None).exists():
        raise ValidationError('ACCOUNT_TRANSFER_IN_PROGRESS')
    control=AccountRuntimeControl.objects.filter(pk=account_id).first()
    purpose='close_all' if close_command else 'runtime'
    desired='close_only' if close_command else 'running'
    if not control or control.desired!=desired or (close_command and str(control.close_command_id)!=str(close_command)):
        return dict(status='RUNTIME_STOP_REQUESTED',account_id=str(account_id),orders_sent=0)
    if close_command:
        from .close_all import validate_command
        validate_command(account_id,close_command,now)
    approval=AccountExecutionApproval.objects.select_related('actor','slot').filter(pk=account_id).first()
    if (not approval or not approval.enabled or approval.expires_at<=now
        or not approval.actor.is_active or not approval.actor.is_superuser):
        raise ValidationError('ACCOUNT_EXECUTION_APPROVAL_REQUIRED')
    reader=AccountWorker.objects.filter(pk=account_id).first()
    enrollment=BrokerEnrollment.objects.filter(pk=account_id).first()
    if (not reader or reader.slot_id!=approval.slot_id or not enrollment
        or enrollment.version!=approval.enrollment_version
        or identity!=account.identity_fingerprint or identity!=approval.identity_fingerprint
        or settings_digest!=approval.settings_digest or account_key!=approval.account_key
        or PureWindowsPath(terminal_path)!=PureWindowsPath(approval.terminal_path)
        or PureWindowsPath(terminal_path)!=PureWindowsPath(approval.slot.terminal_path)):
        raise ValidationError('ACCOUNT_EXECUTION_BINDING_CHANGED')
    from worker_gateway.models import HostConnection, Worker
    assigned_host = HostConnection.objects.filter(host_id=enrollment.host_id).values_list('worker_id',flat=True).first()
    if assigned_host and not Worker.objects.filter(pk=worker,host_agent_id=assigned_host,
            active=True,host_agent__active=True,accounts__pk=account_id).exists():
        raise ValidationError('ACCOUNT_EXECUTION_BINDING_CHANGED')
    if epoch:
        # Renewal cannot resurrect an expired epoch or silently fence a newer worker.
        lease=checked_lease(account_id,worker,epoch,now,purpose=purpose,close_command=control.close_command_id if close_command else None)
        lease.expires_at=min(now+timedelta(seconds=30),approval.expires_at)
        lease.save(update_fields=['expires_at'])
    else:
        lease=acquire_lease(account,worker,at=now,purpose=purpose,close_command=control.close_command_id if close_command else None)
        lease.expires_at=min(lease.expires_at,approval.expires_at)
        lease.save(update_fields=['expires_at'])
    # Expired subscriptions must not stop management of already-owned positions.
    # Entries still undergo their own subscription check immediately before send.
    try:
        require_dispatch_checks(account_id,worker,lease.epoch,'management',at=at)
    except ValidationError as exc:
        # A failed independent read is not an HTTP outage. Still roll back
        # the entire renewal. Never turn a binding or identity block into a retry.
        if (not close_command and exc.messages == ['BROKER_OBSERVATION_STALE']
                and reader.state in ('observing','checking','retry_wait')):
            raise ValidationError('BROKER_OBSERVATION_STALE', code='BROKER_OBSERVATION_STALE') from exc
        raise
    replacement = None
    if credential_id is not None:
        from .credential_rollover import rollover
        try:
            with transaction.atomic():
                replacement = rollover(account,approval,worker,credential_id,now)
        except OSError:
            # A temporary manifest write failure must not interrupt a still-valid
            # key/approval. Roll back issuance and retry on the next lease renewal.
            import logging
            logging.getLogger(__name__).warning('Worker key rollover deferred for account %s',account.pk)
            approval.refresh_from_db()
    if epoch and not close_command:
        from .approval_renewal import renew_if_delegated
        # A failed optional renewal must preserve management under the original valid grant.
        try:
            with transaction.atomic():
                renew_if_delegated(account, approval, worker, now)
        except (OSError,ValidationError):
            import logging
            logging.getLogger(__name__).warning('Approval renewal deferred for account %s', account.pk)
            approval.refresh_from_db()

    from .entry_control import group_size
    from .close_all import pending_commands
    return dict(**({'credential_rollover':replacement} if replacement else {}),close_pending=pending_commands(account_id).exists(),policy_expires_at=approval.expires_at.isoformat(),status='RUNTIME_LEASE_GRANTED',account_id=str(account_id),epoch=lease.epoch,
                expires_at=lease.expires_at.isoformat(),trades_per_group=group_size(), lot_overrides=account.lot_overrides,
                channel_lot_increases=account.channel_lot_increases,orders_sent=0)
