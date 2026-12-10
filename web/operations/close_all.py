"""Owner demo flattening commands, separate from the simulation command path."""
from datetime import timedelta, datetime
from uuid import UUID
import hashlib,json,math
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import (PlatformControl, CommandBatch, ExecutionCommand, CloseAllPlan,
                     CloseAllGrant, CommandTransition, AccountLease)
from .services import _root, checked_lease, transition
from .native_authorization import authorize


@transaction.atomic
def request(actor, request_id, reason, *, confirmed=False, at=None, include_real=False, target='positions'):
    _root(actor)
    if confirmed is not True or not isinstance(reason,str) or not 1<=len(reason.strip())<=300:
        raise ValidationError('CLOSE_ALL_CONFIRMATION_REQUIRED')
    if not settings.NATIVE_GRANTS_ENABLED:
        raise ValidationError('NATIVE_AUTHORIZATION_DISABLED')
    if type(include_real) is not bool:raise ValidationError('CLOSE_ALL_SCOPE_INVALID')
    scope='all_accounts' if include_real else 'all_demo'
    if target not in ('positions','limits'):raise ValidationError('CLOSE_ALL_SCOPE_INVALID')
    scope=target+'_'+scope
    now=at or timezone.now()
    # Serialize overlapping exposure requests without creating an entry permission.
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [85976033141])
    old=CommandBatch.objects.filter(actor=actor,request_id=UUID(str(request_id))).first()
    if old:
        if old.simulated or (old.action,old.scope,old.reason)!=('close_all',scope,reason.strip()):
            raise ValidationError('CLOSE_ALL_REQUEST_CHANGED')
        return old,False
    pending=ExecutionCommand.objects.filter(batch__simulated=False,batch__action='close_all',
            state__in=['queued','dispatching','uncertain'])
    pending=pending.filter(batch__scope__in=['all_accounts','all_demo',target+'_all_accounts',target+'_all_demo'],
                           batch__closeallplan__expires_at__gt=now)
    if pending.exists():
        raise ValidationError('CLOSE_ALL_ALREADY_PENDING')
    batch=CommandBatch.objects.create(actor=actor,request_id=request_id,action='close_all',
        scope=scope,reason=reason.strip(),simulated=False)
    CloseAllPlan.objects.create(batch=batch,stop_epoch=0,expires_at=now+timedelta(minutes=30))
    # Include disconnected/stopped accounts: excluding them would falsely imply
    # the owner's entire scope was flat. They remain visibly awaiting a worker.
    from itertools import batched
    ids=TradingAccount.objects.filter(environment__in=('demo','live') if include_real else ('demo',)).order_by('pk').values_list('pk',flat=True)
    for group in batched(ids.iterator(chunk_size=500),500):
        commands=[ExecutionCommand(batch=batch,account_id=account_id,result_code='CLOSE_ALL_WAITING_WORKER') for account_id in group]
        ExecutionCommand.objects.bulk_create(commands)
        CommandTransition.objects.bulk_create([CommandTransition(command=c,state='queued',code=c.result_code) for c in commands])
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
    if batch.scope.endswith('all_demo') and command.account.environment!='demo':
        raise ValidationError('CLOSE_ALL_SCOPE_CHANGED')
    plan=CloseAllPlan.objects.filter(batch=batch).first()
    legacy=batch.scope in ('all_demo','all_accounts')
    if (batch.simulated or batch.action!='close_all' or not (legacy or batch.scope in
        ('positions_all_demo','limits_all_demo','positions_all_accounts','limits_all_accounts')) or not plan
        or not batch.actor.is_active or not batch.actor.is_superuser
        or legacy and not PlatformControl.objects.filter(pk=1,entries_blocked=True,stop_epoch__gte=plan.stop_epoch).exists()):
        raise ValidationError('CLOSE_ALL_AUTHORIZATION_INVALID')
    return plan


def pending_commands(account_id):
    return ExecutionCommand.objects.filter(
        account_id=account_id,batch__simulated=False,batch__action='close_all',
        state__in=['queued','dispatching','uncertain'])


@transaction.atomic
def claim(account_id,worker,epoch,*,at=None):
    now=at or timezone.now();lease=_locked(account_id,worker,epoch,now)
    commands=pending_commands(account_id).select_for_update().select_related('batch__actor')
    if lease.purpose=='close_all':commands=commands.filter(pk=lease.close_command_id)
    # Rotate across separate requests; an uncertain ticket on one request
    # must not starve reconciliation or the other operation for this account.
    command=commands.order_by('updated_at','created_at','id').first()
    if not command:return {'status':'EMPTY'}
    _command_scope(lease,command.pk)
    plan=_valid(command,now)
    # Expiry forbids further sends, but reconciliation must remain possible.
    if command.state=='queued':transition(command,'dispatching','CLOSE_ALL_DISPATCHING')
    command.lease_epoch=epoch;command.save(update_fields=['lease_epoch','updated_at'])
    target=command.batch.scope.split('_')[0]
    scoped=target in ('positions','limits')
    return dict(status='OWNER_CLOSE_SCOPED' if scoped else 'OWNER_CLOSE_ALL',target=target if scoped else 'legacy',account_id=str(account_id),command_id=str(command.pk),
        requested_at=command.batch.created_at.isoformat(),expires_at=plan.expires_at.isoformat(),ever_authorized=command.close_grants.exists())


@transaction.atomic
def grant(account_id,worker,epoch,command_id,effect_id,request_digest,request,account_key,settings_digest,
          identity,terminal_path,*,at=None,limit_type=None):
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
                and type(request['type_filling']) is int and request['type_filling'] in (0,1)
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
    if ((command.batch.scope.startswith('positions_') and request['action']!=1)
        or (command.batch.scope.startswith('limits_') and (request['action']!=8 or type(limit_type) is not int or limit_type not in (2,3)))):
        raise ValidationError('CLOSE_ALL_SCOPE_CHANGED')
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
    scoped=isinstance(snapshot,dict) and 'affected' in snapshot
    if scoped:fields|={'affected','matched','remaining'}
    if (not isinstance(snapshot,dict) or set(snapshot)!=fields
        or any(type(snapshot[k]) is not int or snapshot[k]<0 for k in ('positions','pending','unresolved'))
        or scoped and (any(type(snapshot[k]) is not int or snapshot[k]<0 for k in ('affected','matched','remaining'))
                       or max(snapshot['affected'],snapshot['remaining'])>snapshot['matched'])
        or snapshot['status'] not in ('PENDING','UNCERTAIN','FLAT','EXPIRED','BLOCKED','COMPLETE')):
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
    if scoped!=(command.batch.scope.split('_')[0] in ('positions','limits')) or (
        scoped and snapshot['status']=='FLAT' or snapshot['status']=='COMPLETE' and
        (not scoped or snapshot['remaining'] or snapshot['unresolved'])):
        raise ValidationError('CLOSE_ALL_SNAPSHOT_INVALID')
    if command.state=='acknowledged':
        if snapshot['status']!=command.result_snapshot.get('status') or (
            scoped and any(snapshot[k]!=command.result_snapshot.get(k) for k in ('matched','affected'))):
            raise ValidationError('CLOSE_ALL_ALREADY_FINISHED')
        return {'status':snapshot['status']}
    if command.state not in ('dispatching','uncertain'):raise ValidationError('CLOSE_ALL_COMMAND_REQUIRED')
    if scoped:
        old=command.result_snapshot
        if (snapshot['affected']+snapshot['remaining']>snapshot['matched']
            or snapshot['affected']>command.close_grants.count()
            or old and (snapshot['matched']!=old['matched'] or snapshot['affected']<old['affected'])):
            raise ValidationError('CLOSE_ALL_SNAPSHOT_INVALID')
    state={'COMPLETE':'acknowledged','FLAT':'acknowledged','UNCERTAIN':'uncertain','EXPIRED':'uncertain','BLOCKED':'uncertain','PENDING':'dispatching'}[snapshot['status']]
    if scoped and snapshot['status'] in ('EXPIRED','BLOCKED') and not snapshot['unresolved']:state='failed'
    code='CLOSE_ALL_'+snapshot['status']
    command.result_snapshot=snapshot;command.save(update_fields=['result_snapshot'])
    if (command.state,command.result_code)!=(state,code):transition(command,state,code)
    return {'status':snapshot['status']}


def status(actor):
    _root(actor)
    return list(ExecutionCommand.objects.filter(batch__simulated=False,batch__action='close_all').select_related(
        'account','batch').order_by('-created_at')[:300])


def progress(actor,batch):
    from django.db.models import Case, When, Value, CharField, Count, Sum, IntegerField, Q, F
    from django.db.models.functions import Cast, Coalesce
    _root(actor)
    if batch.actor_id!=actor.pk:raise ValidationError('CLOSE_ALL_SCOPE_CHANGED')
    expired=batch.closeallplan.expires_at<=timezone.now()
    finished=Q(state='acknowledged')
    failed=Q(state='failed')
    if expired:failed|=~finished
    category=Case(
        When(finished & Q(result_snapshot__matched=0),then=Value('empty')),
        When(finished & Q(result_snapshot__affected__gt=0) & Q(result_snapshot__affected=F('result_snapshot__matched')),then=Value('affected')),
        When((failed|finished) & Q(result_snapshot__affected__gt=0),then=Value('partial')),
        When(finished,then=Value('already_gone')),
        When(failed,then=Value('failed')),default=Value('pending'),output_field=CharField())
    counts=dict(affected=0,partial=0,failed=0,pending=0,empty=0,already_gone=0)
    effects=0
    for row in batch.commands.order_by().annotate(category=category).values('category').annotate(
            accounts=Count('id'),effects=Sum(Coalesce(Cast('result_snapshot__affected',IntegerField()),0))):
        counts[row['category']]=row['accounts']
        effects+=row['effects']
    return dict(batch=str(batch.pk),counts=counts,effects=effects,expired=expired)
