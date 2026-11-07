"""Owner demo flattening commands, separate from the simulation command path."""
from datetime import timedelta, datetime
from uuid import UUID
import hashlib,json,math
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import (PlatformControl, CommandBatch, ExecutionCommand, CloseAllPlan,
                     CloseAllGrant, CommandTransition, AccountLease)
from .services import _root, checked_lease, transition
from .native_authorization import authorize


@transaction.atomic
def request(actor, request_id, reason, *, confirmed=False, at=None, include_real=False):
    _root(actor)
    if confirmed is not True or not isinstance(reason,str) or not 1<=len(reason.strip())<=300:
        raise ValidationError('CLOSE_ALL_CONFIRMATION_REQUIRED')
    if not settings.NATIVE_GRANTS_ENABLED:
        raise ValidationError('NATIVE_AUTHORIZATION_DISABLED')
    if type(include_real) is not bool:raise ValidationError('CLOSE_ALL_SCOPE_INVALID')
    scope='all_accounts' if include_real else 'all_demo'
    now=at or timezone.now()
    PlatformControl.objects.get_or_create(pk=1)
    control=PlatformControl.objects.select_for_update().get(pk=1)
    old=CommandBatch.objects.filter(actor=actor,request_id=UUID(str(request_id))).first()
    if old:
        if old.simulated or (old.action,old.scope,old.reason)!=('close_all',scope,reason.strip()):
            raise ValidationError('CLOSE_ALL_REQUEST_CHANGED')
        return old,False
    if ExecutionCommand.objects.filter(batch__simulated=False,batch__action='close_all',
            state__in=['queued','dispatching','uncertain']).exists():
        raise ValidationError('CLOSE_ALL_ALREADY_PENDING')
    control.entries_blocked=True;control.stop_epoch+=1;control.save()
    batch=CommandBatch.objects.create(actor=actor,request_id=request_id,action='close_all',
        scope=scope,reason=reason.strip(),simulated=False)
    CloseAllPlan.objects.create(batch=batch,stop_epoch=control.stop_epoch,expires_at=now+timedelta(minutes=30))
    # Include disconnected/stopped accounts: excluding them would falsely imply
    # the owner's entire scope was flat. They remain visibly awaiting a worker.
    for account in TradingAccount.objects.filter(environment__in=('demo','live') if include_real else ('demo',)).order_by('pk'):
        command=ExecutionCommand.objects.create(batch=batch,account=account,result_code='CLOSE_ALL_WAITING_WORKER')
        CommandTransition.objects.create(command=command,state='queued',code='CLOSE_ALL_WAITING_WORKER')
    return batch,True


def _locked(account_id,worker,epoch,now):
    if type(epoch) is not int or epoch<1:raise ValidationError('CLOSE_ALL_EPOCH_INVALID')
    account=TradingAccount.objects.select_for_update().get(pk=account_id)
    if account.environment not in ('demo','live'):raise ValidationError('DEMO_REQUIRED')
    lease=AccountLease.objects.filter(pk=account_id).first()
    if lease and lease.purpose=='close_all':
        checked_lease(account_id,worker,epoch,now,purpose='close_all',close_command=lease.close_command_id)
    else:checked_lease(account_id,worker,epoch,now)
    return lease


def validate_command(account_id,command_id,now):
    command=ExecutionCommand.objects.select_related('batch__actor').filter(pk=command_id,account_id=account_id,
        state__in=['queued','dispatching','uncertain']).first()
    if not command:raise ValidationError('CLOSE_ALL_COMMAND_REQUIRED')
    if _valid(command,now).expires_at<=now:raise ValidationError('CLOSE_ALL_EXPIRED')
    return command


def _command_scope(lease,command_id):
    if lease.purpose=='close_all' and str(lease.close_command_id)!=str(command_id):
        raise ValidationError('CLOSE_ALL_COMMAND_SCOPE_CHANGED')


def _valid(command,now):
    batch=command.batch
    if batch.scope=='all_demo' and command.account.environment!='demo':
        raise ValidationError('CLOSE_ALL_SCOPE_CHANGED')
    plan=CloseAllPlan.objects.filter(batch=batch).first()
    control=PlatformControl.objects.get(pk=1)
    if (batch.simulated or batch.action!='close_all' or batch.scope not in ('all_demo','all_accounts') or not plan
        or not batch.actor.is_active or not batch.actor.is_superuser
        or not control.entries_blocked or control.stop_epoch<plan.stop_epoch):
        raise ValidationError('CLOSE_ALL_AUTHORIZATION_INVALID')
    return plan


@transaction.atomic
def claim(account_id,worker,epoch,*,at=None):
    now=at or timezone.now();lease=_locked(account_id,worker,epoch,now)
    command=ExecutionCommand.objects.select_for_update().select_related('batch__actor').filter(
        account_id=account_id,batch__simulated=False,batch__action='close_all',
        state__in=['queued','dispatching','uncertain']).first()
    if not command:return {'status':'EMPTY'}
    _command_scope(lease,command.pk)
    plan=_valid(command,now)
    # Expiry forbids further sends, but reconciliation must remain possible.
    if command.state=='queued':transition(command,'dispatching','CLOSE_ALL_DISPATCHING')
    command.lease_epoch=epoch;command.save(update_fields=['lease_epoch'])
    return dict(status='OWNER_CLOSE_ALL',account_id=str(account_id),command_id=str(command.pk),
        expires_at=plan.expires_at.isoformat(),ever_authorized=command.close_grants.exists())


@transaction.atomic
def grant(account_id,worker,epoch,command_id,effect_id,request_digest,request,account_key,settings_digest,
          identity,terminal_path,*,at=None):
    now=at or timezone.now();lease=_locked(account_id,worker,epoch,now);_command_scope(lease,command_id)
    # This privileged path can only authorize cancellation or a close tied to
    # an existing position ticket, never an entry or SL/TP change.
    valid=False
    if isinstance(request,dict):
        if set(request)=={'action','order'}:
            valid=type(request['action']) is int and request['action']==8 and type(request['order']) is int and request['order']>0
        elif set(request)=={'action','position','symbol','volume','type','price','deviation','type_filling','comment'}:
            valid=(type(request['action']) is int and request['action']==1
                and type(request['position']) is int and request['position']>0
                and type(request['type']) is int and request['type'] in (0,1)
                and type(request['type_filling']) is int and request['type_filling']==0
                and type(request['deviation']) is int and request['deviation']>=0
                and isinstance(request['symbol'],str) and 1<=len(request['symbol'])<=64
                and request['comment']=='Owner close all'
                and all(type(request[k]) in (int,float) and math.isfinite(request[k]) and request[k]>0 for k in ('price','volume')))
    if not valid:raise ValidationError('CLOSE_ONLY_REQUEST_REQUIRED')
    calculated=hashlib.sha256((json.dumps(request,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n').encode()).hexdigest()
    if calculated!=request_digest:raise ValidationError('CLOSE_REQUEST_DIGEST_INVALID')
    command=ExecutionCommand.objects.select_for_update().select_related('batch__actor').filter(
        pk=command_id,account_id=account_id,lease_epoch=epoch,state__in=['dispatching','uncertain']).first()
    if not command:raise ValidationError('CLOSE_ALL_COMMAND_REQUIRED')
    plan=_valid(command,now)
    if plan.expires_at<=now:raise ValidationError('CLOSE_ALL_EXPIRED')
    result=authorize(account_id,worker,epoch,'management',request_digest,account_key,settings_digest,
                     identity,terminal_path,at=now,close_command=command.pk)
    try:effect_id=UUID(str(effect_id))
    except (ValueError,TypeError):raise ValidationError('CLOSE_EFFECT_ID_INVALID') from None
    previous=CloseAllGrant.objects.filter(command=command,effect_id=effect_id).first()
    if previous:
        # Grants are single-use send intents. A caller with an unknown previous
        # result must query broker history, never obtain a resend grant.
        raise ValidationError('CLOSE_ALL_EFFECT_ALREADY_AUTHORIZED')
    CloseAllGrant.objects.create(command=command,effect_id=effect_id,request_digest=request_digest,
                                worker=worker,epoch=epoch)
    result.update(command_id=str(command.pk),effect_id=str(effect_id))
    result['expires_at']=min(datetime.fromisoformat(result['expires_at']),plan.expires_at).isoformat()
    return result


@transaction.atomic
def acknowledge(account_id,worker,epoch,command_id,snapshot,*,at=None):
    now=at or timezone.now();lease=_locked(account_id,worker,epoch,now);_command_scope(lease,command_id)
    fields={'positions','pending','unresolved','observed_at','status'}
    if (not isinstance(snapshot,dict) or set(snapshot)!=fields
        or any(type(snapshot[k]) is not int or snapshot[k]<0 for k in ('positions','pending','unresolved'))
        or snapshot['status'] not in ('PENDING','UNCERTAIN','FLAT','EXPIRED','BLOCKED')):
        raise ValidationError('CLOSE_ALL_SNAPSHOT_INVALID')
    try:observed=datetime.fromisoformat(snapshot['observed_at'])
    except (ValueError,TypeError):raise ValidationError('CLOSE_ALL_SNAPSHOT_INVALID') from None
    if timezone.is_naive(observed) or not 0<=(now-observed).total_seconds()<=10:
        raise ValidationError('CLOSE_ALL_SNAPSHOT_STALE')
    if snapshot['status']=='FLAT' and any(snapshot[k] for k in ('positions','pending','unresolved')):
        raise ValidationError('CLOSE_ALL_NOT_FLAT')
    command=ExecutionCommand.objects.select_for_update().select_related('batch__actor').filter(
        pk=command_id,account_id=account_id,lease_epoch=epoch).first()
    if not command:raise ValidationError('CLOSE_ALL_COMMAND_REQUIRED')
    _valid(command,now)
    if command.state=='acknowledged':
        if snapshot['status']!='FLAT':raise ValidationError('CLOSE_ALL_ALREADY_FINISHED')
        return {'status':'FLAT'}
    if command.state not in ('dispatching','uncertain'):raise ValidationError('CLOSE_ALL_COMMAND_REQUIRED')
    state={'FLAT':'acknowledged','UNCERTAIN':'uncertain','EXPIRED':'uncertain','BLOCKED':'uncertain','PENDING':'dispatching'}[snapshot['status']]
    code='CLOSE_ALL_'+snapshot['status']
    command.result_snapshot=snapshot;command.save(update_fields=['result_snapshot'])
    if (command.state,command.result_code)!=(state,code):transition(command,state,code)
    return {'status':snapshot['status']}


def status(actor):
    _root(actor)
    return list(ExecutionCommand.objects.filter(batch__simulated=False,batch__action='close_all').select_related(
        'account','batch').order_by('-created_at')[:300])
