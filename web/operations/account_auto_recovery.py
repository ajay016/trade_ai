"""Narrow recovery of an observed gateway-loss exit, never unknown process loss."""
from datetime import datetime
import json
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
        value=read_private(runtime_root()/'workspaces'/str(row.account_id)/'runtime.json')
        lease=AccountLease.objects.filter(account_id=row.account_id).first()
        observed=datetime.fromisoformat(value['heartbeat_at'])
        return (value['state']=='FAILED' and value['last_error']=='PRODUCT_GRANT_UNAVAILABLE'
            and value['account_id']==str(row.account_id) and lease is not None
            and type(value['epoch']) is int and value['epoch']==lease.epoch
            and timezone.is_aware(observed) and 0<=(now-observed).total_seconds()<=60)
    except (ValidationError,ValueError,KeyError,TypeError):return False


def reconcile(account_id,path,secret,*,runner=None):
    """Read-only IPC, exact reviewed manifest and no unresolved owner closes."""
    from .account_configuration import runtime_root,digest,read_only_command
    approval=AccountExecutionApproval.objects.get(pk=account_id)
    manifest=read_private(path)
    if digest(manifest)!=approval.manifest_digest:raise ValidationError('RECOVERY_MANIFEST_CHANGED')
    workspace=runtime_root()/'workspaces'/str(account_id)
    journal=workspace/'owner_close_all.json'
    if journal.exists():
        value=read_private(journal)
        expected=dict(account_id=str(account_id),account_key=approval.account_key,settings_digest=approval.settings_digest)
        if value.get('binding')!=expected:raise ValidationError('RECOVERY_CLOSE_BINDING_CHANGED')
        try:
            if any(e['state'] not in ('PROVEN','UNSENT','REJECTED')
                for c in value['commands'].values() for e in c['effects']):
                raise ValidationError('RECOVERY_OWNER_CLOSE_UNRESOLVED')
        except (KeyError,TypeError):raise ValidationError('RECOVERY_EVIDENCE_UNAVAILABLE') from None
    result=(runner or read_only_command)('reconcile',manifest,secret)
    if (result.get('status')!='ACCOUNT_RECONCILED_START_SEPARATELY'
        or result.get('account_id')!=str(account_id) or result.get('account_key')!=approval.account_key
        or result.get('settings_digest')!=approval.settings_digest
        or type(result.get('orders_sent')) is not int or result['orders_sent']!=0
        or any(type(result.get(k)) is not int or result[k]<0 for k in ('open_position_count','pending_order_count'))):
        raise ValidationError('RECOVERY_BROKER_PROOF_INVALID')
    return result


def event(row,code):
    AccountRecoveryEvent.objects.create(account_id=row.account_id,revision=row.revision,
        attempt=row.recovery_attempts,code=code)
