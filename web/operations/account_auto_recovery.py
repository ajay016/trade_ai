"""Read-only recovery proofs; no PID adoption and no broker resend."""
from datetime import datetime
import json
import re
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import AccountLease,AccountExecutionApproval,AccountRecoveryEvent


def read_private(path):
    if path.resolve()!=path.absolute():raise ValidationError('RECOVERY_STORAGE_REDIRECTED')
    try:
        if path.stat().st_size>4_000_000:raise ValueError
        value=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(value,dict):raise ValueError
        return value
    except (OSError,ValueError):raise ValidationError('RECOVERY_EVIDENCE_UNAVAILABLE') from None


def recoverable_exit(row,now):
    """Only a child handle observed exiting nonzero can call this predicate."""
    from .account_configuration import runtime_root
    if row.exit_code in (None,0) or row.recovery_attempts>=3:return False
    try:
        filename='close_runtime.json' if row.mode=='close_all' else 'runtime.json'
        value=read_private(runtime_root()/'workspaces'/str(row.account_id)/filename)
        lease=AccountLease.objects.filter(account_id=row.account_id).first()
        observed=datetime.fromisoformat(value['heartbeat_at'])
        transport_failure=value['state']=='FAILED' and value.get('last_error')=='PRODUCT_GRANT_UNAVAILABLE'
        # A specific child has exited without writing a final report. This permits
        # only a read-only check after its lease expires, never an immediate send.
        interrupted=row.mode=='runtime' and value['state']=='RUNNING' and not value.get('last_error')
        return ((transport_failure or interrupted)
            and value['account_id']==str(row.account_id) and lease is not None
            and type(value['epoch']) is int and value['epoch']==lease.epoch
            and timezone.is_aware(observed) and 0<=(now-observed).total_seconds()<=60)
    except (ValidationError,ValueError,KeyError,TypeError):return False


def exit_reason(row,now):
    """Expose a bounded account/epoch-matched code, never raw private stderr."""
    from .account_configuration import runtime_root
    try:
        filename='close_runtime.json' if row.mode=='close_all' else 'runtime.json'
        value=read_private(runtime_root()/'workspaces'/str(row.account_id)/filename)
        lease=AccountLease.objects.filter(account_id=row.account_id).first()
        observed=datetime.fromisoformat(value['heartbeat_at']);code=value['last_error']
        if (value['state']=='FAILED' and value['account_id']==str(row.account_id) and lease
            and type(value['epoch']) is int and value['epoch']==lease.epoch
            and timezone.is_aware(observed) and 0<=(now-observed).total_seconds()<=60
            and isinstance(code,str) and re.fullmatch(r'[A-Z][A-Z0-9_]{1,63}',code)):
            return code
    except (ValidationError,ValueError,KeyError,TypeError):pass
    return 'PROCESS_EXIT_REVIEW_REQUIRED'


def healthy_runtime(row,now):
    """Fresh exact-account lease and heartbeat, not merely a live OS process."""
    from .account_configuration import runtime_root
    if row.mode!='runtime':return False
    try:
        value=read_private(runtime_root()/'workspaces'/str(row.account_id)/'runtime.json')
        lease=AccountLease.objects.filter(account_id=row.account_id,expires_at__gt=now).first()
        stamp=datetime.fromisoformat(value['heartbeat_at'])
        read_at=max(now,timezone.now())
        return bool(lease and lease.expires_at>read_at and value['account_id']==str(row.account_id)
            and type(value['epoch']) is int and value['epoch']==lease.epoch
            and value['state']=='RUNNING' and not value.get('last_error')
            and timezone.is_aware(stamp) and 0<=(read_at-stamp).total_seconds()<=45)
    except (ValidationError,ValueError,KeyError,TypeError):return False


def reconcile(account_id,path,secret,*,runner=None):
    """Read-only IPC, exact reviewed manifest and no unresolved owner closes."""
    from .account_configuration import runtime_root,digest,read_only_command
    approval=AccountExecutionApproval.objects.get(pk=account_id)
    manifest=read_private(path)
    if digest(manifest)!=approval.manifest_digest:raise ValidationError('RECOVERY_MANIFEST_CHANGED')
    if runner is None:
        from .terminal_activation import prepare_terminal
        prepare_terminal(account_id,manifest,recovery=True)
    result=(runner or read_only_command)('reconcile',manifest,secret)
    if (not isinstance(result,dict) or result.get('status')!='ACCOUNT_RECONCILED_START_SEPARATELY'
        or result.get('account_id')!=str(account_id) or result.get('account_key')!=approval.account_key
        or result.get('settings_digest')!=approval.settings_digest
        or type(result.get('orders_sent')) is not int or result['orders_sent']!=0
        or any(type(result.get(k)) is not int or result[k]<0 for k in ('open_position_count','pending_order_count'))):
        raise ValidationError('RECOVERY_BROKER_PROOF_INVALID')
    from .recovery_evidence import validate_closes
    validate_closes(account_id,result)
    if runner is None:
        from .fleet import request_recheck
        # Do not turn reconciliation into invented observer evidence. Remove
        # failure backoff and require the independent observer's fresh read.
        request_recheck(account_id,allow_inflight=True)
    return result


def event(row,code):
    AccountRecoveryEvent.objects.create(account_id=row.account_id,revision=row.revision,
        attempt=row.recovery_attempts,code=code)
