"""Shared owner UI/CLI desired state. Never clears broker evidence or a halt."""
from uuid import UUID
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import AccountRuntimeControl,RuntimeControlEvent,AccountExecutionApproval,AccountLease,AccountProcess,AccountConfiguration,AccountRecoveryEvent
from .services import _root


@transaction.atomic
def control(actor,account_id,action,request_id,reason,*,source,own_account=False):
    self_service = own_account and action in ('start','stop','resume') and actor.is_active
    if not self_service:
        _root(actor)
    if (action not in ('start','stop','restart','resume','close_only') or source not in ('web','cli')
        or not isinstance(reason,str) or not 1<=len(reason.strip())<=300):
        raise ValidationError('RUNTIME_CONTROL_INVALID')
    request_id=UUID(str(request_id));now=timezone.now()
    # Serialize both request-id reuse and account state changes. Lock order is
    # owner then account; all worker send/lease paths lock only the account.
    locked_actor=get_user_model().objects.select_for_update().get(pk=actor.pk)
    if not self_service:
        _root(locked_actor)
    account_owner_id=TradingAccount.objects.values_list('owner_id',flat=True).get(pk=account_id)
    if account_owner_id!=locked_actor.pk:
        # Account-wide locks alone cannot prevent two different trial accounts
        # from being activated concurrently by an administrator.
        get_user_model().objects.select_for_update().get(pk=account_owner_id)
    account=TradingAccount.objects.select_for_update().get(pk=account_id)
    from .deletion_check import require_not_deleting
    require_not_deleting(account_id)
    if action in ('start','resume','restart') and not self_service:
        from .entry_access import subscription_access
        access=subscription_access(account)
        already_active=AccountRuntimeControl.objects.filter(account=account,desired='running').exists()
        # Root recovery of an existing worker must remain available to protect
        # positions after billing expiry. Only new trial activations consume a
        # slot here; fresh per-entry checks still enforce all billing deadlines.
        if not already_active and not access['eligible'] and (access['state']=='trial' or
                access['code'] in ('PACKAGE_ACCOUNT_NOT_SELECTED', 'PAID_REAL_ACCOUNT_REQUIRED', 'FREE_ACCOUNT_SELECTION_REQUIRED')):
            raise ValidationError('ACCOUNT_CAPACITY_REQUIRES_REVIEW')
    if self_service:
        from .entry_access import subscription_access
        from django.core.exceptions import PermissionDenied
        if not locked_actor.is_active or account.owner_id!=locked_actor.pk:
            raise PermissionDenied('Account access denied')
        if action in ('start','resume') and not subscription_access(account)['eligible']:
            raise ValidationError('SUBSCRIPTION_REQUIRED')
    old=RuntimeControlEvent.objects.filter(actor=actor,request_id=request_id).first()
    if old:
        if (old.account_id,old.action,old.reason)!=(account.pk,action,reason.strip()):
            raise ValidationError('RUNTIME_REQUEST_CHANGED')
        return old
    if action in ('start','restart','resume'):
        from trading.partner_verification import require_verified
        require_verified(account)
    if action!='stop':
        if AccountConfiguration.objects.filter(account=account,check_until__gt=now).exists():
            raise ValidationError('ACCOUNT_PREPARATION_BUSY')
        if not settings.NATIVE_GRANTS_ENABLED or (action!='close_only' and not settings.LIVE_SIGNALS_ENABLED):
            raise ValidationError('PRODUCT_RUNTIME_NOT_ACTIVATED')
        approval=AccountExecutionApproval.objects.select_related('actor').filter(pk=account.pk).first()
        from billing.services import owner_plan_exempt
        from .approval_renewal import renew_bound_approval
        if owner_plan_exempt(account.owner):
            renew_bound_approval(account,approval,actor,now,owner_maintenance=True)
        elif action=='resume' and AccountRuntimeControl.objects.filter(account=account,desired='running').exists():
            renew_bound_approval(account,approval,actor,now)
        if (account.environment not in ('demo','live') or not approval or not approval.enabled or approval.expires_at<=now
            or not approval.actor.is_active or not approval.actor.is_superuser):
            raise ValidationError('ACCOUNT_EXECUTION_APPROVAL_REQUIRED')
    row,_=AccountRuntimeControl.objects.get_or_create(account=account)
    command=None
    if action=='close_only':
        from .models import ExecutionCommand
        from .close_all import validate_command
        command=ExecutionCommand.objects.filter(account=account,batch__simulated=False,batch__action='close_all',
            state__in=['queued','dispatching','uncertain']).order_by('-batch__closeallplan__expires_at').first()
        if not command:raise ValidationError('CLOSE_ALL_COMMAND_REQUIRED')
        validate_command(account.pk,command.pk,now)
        # Never replace an ordinary worker while it may still hold broker IPC.
        if row.desired=='running' or AccountLease.objects.filter(account=account,expires_at__gt=now).exists():
            raise ValidationError('STOP_WORKER_BEFORE_CLOSE_ONLY')
    already_running=(action=='start' and row.desired=='running' and
        AccountProcess.objects.filter(account=account,state__in=['STARTING','RUNNING','STOPPING','UNKNOWN','ORPHANED']).exists())
    if action != 'stop':
        from .terminal_capacity import reclaim
        reclaim(account.pk)
    row.desired='close_only' if action=='close_only' else 'stopped' if action=='stop' else 'running'
    row.close_command=command
    if not already_running:row.revision+=1
    row.save()
    if action in ('stop','restart','resume'):
        # Fence old processes immediately. Restart is not permission to resend
        # uncertain requests; the new process must respect its saved ledger/halt.
        AccountLease.objects.filter(account=account).update(expires_at=now)
    if action=='stop':
        from .terminal_capacity import release_after_stop
        def release_slot():
            release_after_stop(account.pk)
        transaction.on_commit(release_slot,robust=True)
    return RuntimeControlEvent.objects.create(account=account,actor=actor,request_id=request_id,
        action=action,reason=reason.strip(),source=source,revision=row.revision)


def status(actor,account_id):
    _root(actor)
    account=TradingAccount.objects.get(pk=account_id)
    row=AccountRuntimeControl.objects.filter(pk=account.pk).first()
    lease=AccountLease.objects.filter(pk=account.pk).first()
    now=timezone.now()
    process=AccountProcess.objects.filter(pk=account.pk).first()
    from .account_activity import activities
    activity=activities([account])[str(account.pk)]
    return dict(account_id=str(account.pk),desired=row.desired if row else 'stopped',
        activity=activity,
        close_command=str(row.close_command_id) if row and row.close_command_id else None,
        revision=row.revision if row else 0,lease_active=bool(lease and lease.expires_at>now),
        lease_expires_at=lease.expires_at.isoformat() if lease else None,
        process_launch='EXPLICIT_HOST_SUPERVISOR_REQUIRED',
        process=dict(state=process.state,mode=process.mode,code=process.code,pid=process.pid,revision=process.revision,
                     recovery_attempts=process.recovery_attempts,next_recovery_at=process.next_recovery_at.isoformat() if process.next_recovery_at else None,
                     observed_at=process.observed_at.isoformat(),
                     observation_fresh=0<=(now-process.observed_at).total_seconds()<=10) if process else None,
        interpretation='DESIRED_STATE_AND_LEASE_ARE_NOT_BROKER_READINESS',
        recovery_events=list(AccountRecoveryEvent.objects.filter(account=account).order_by('-pk').values(
            'revision','attempt','code','recorded_at')[:20]),
        events=list(RuntimeControlEvent.objects.filter(account=account).order_by('-pk').values(
            'action','reason','source','revision','recorded_at')[:20]))
