"""Owner-directed transfer of a verified private terminal between enrolled hosts."""
import base64
import hashlib
from datetime import datetime, timedelta
from types import SimpleNamespace
from django.conf import settings
from pathlib import PureWindowsPath
from uuid import UUID, uuid4

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from trading.models import TradingAccount
from worker_gateway.models import HostConnection, Worker
from worker_gateway.security import Rejected, cipher, issue_key
from . import account_configuration as config
from .account_credentials import SCOPES, scoped_keys
from .capacity import lock_pool, occupied
from billing.background import capacity_changed
from .entry_access import subscription_access
from .models import (AccountConfiguration, AccountExecutionApproval, AccountLease, AccountProcess,
    AccountRuntimeControl, AccountWorker, BrokerAutomationPreset, BrokerEnrollment, BrokerTerminalTemplate, ExecutionCommand,
    ParkedTerminal, PreparationEvent, TerminalPreparation, TerminalSlot, TerminalTransfer, TransferPart,
    WorkerHost)
from .remote_hosts import identity_proof, open_remote, seal_remote
from .services import _root
from .transfer_files import CHUNK, MAX_BYTES


def outstanding(account_id):
    return TerminalTransfer.objects.filter(account_id=account_id,finished_at=None)


def available_hosts(now):
    return WorkerHost.objects.filter(enabled=True,mode='mt5_readonly',hostconnection__worker__active=True,
        workerreleasereport__transfer_protocol=1, heartbeat_at__range=(now-timedelta(seconds=90),now))


def private_path(account):
    return str(PureWindowsPath(r'C:\ProgramData\TradeHum\terminals')/account.pk.hex/'terminal64.exe').casefold()


def target_manifest(move):
    old = move.config.manifest
    if move.source_agent is not None:
        return old
    from .remote_runtime import WORKSPACE
    return {**old,'binding':{**old['binding'],'terminal_path':move.destination_slot.terminal_path},
            'workspace':WORKSPACE,'origin':settings.REMOTE_WORKER_ORIGIN.rstrip('/')}


def move_credentials(move,row):
    if move.source_agent is not None:
        return open_remote(row)
    return open_remote(SimpleNamespace(protected_secret=move.sealed_source_login,
        account_id=move.account_id,host_id=move.destination_id,version=move.pk))


def renewal_preset(config_row, destination_template):
    if not config_row.renewal_preset_id:
        return None
    original = config_row.renewal_preset
    match = BrokerAutomationPreset.objects.filter(template=destination_template,
        server=original.server, actor=original.actor, actor__is_active=True, actor__is_superuser=True,
        renew_while_active=original.renew_while_active).first()
    policy = dict(original.policy)
    if match and match.policy.get('origin') != policy.get('origin'):
        policy['origin'] = settings.REMOTE_WORKER_ORIGIN.rstrip('/')
    if (not match or config.digest(original.policy) != config_row.renewal_policy_digest
            or match.policy != policy):
        raise ValidationError('The destination needs the same approved broker renewal policy.')
    return match


@transaction.atomic
def start(actor, account_id, destination_name):
    _root(actor)
    lock_pool()
    account = TradingAccount.objects.select_for_update().get(pk=account_id)
    from .deletion_check import require_not_deleting
    require_not_deleting(account.pk)
    old = outstanding(account.pk).first()
    if old:
        if old.destination.name == destination_name:
            return old
        raise ValidationError('This account already has a transfer in progress.')
    prep = TerminalPreparation.objects.select_related('slot','template').filter(pk=account.pk).first()
    from .provisioning import account_path
    if (not prep or prep.code != 'PREPARED_AWAITING_VERIFIED_LOGIN' or
            PureWindowsPath(prep.slot.terminal_path)!=PureWindowsPath(account_path(prep.slot.host_id,account_id))):
        raise ValidationError('Choose an account with a verified private Windows terminal.')
    now = timezone.now()
    local = Q(pk=prep.slot.host_id,name=settings.LOCAL_MT5_NODE,hostconnection__isnull=True,enabled=True,
              heartbeat_at__range=(now-timedelta(seconds=90),now),mode='mt5_readonly')
    eligible = WorkerHost.objects.filter(local | Q(pk__in=available_hosts(now)))
    hosts = list(eligible.select_for_update(of=('self',)).filter(
        Q(pk=prep.slot.host_id)|Q(name=destination_name)).order_by('pk'))
    if len(hosts)!=2:
        raise ValidationError('Choose two distinct, connected servers with the transfer-capable worker release.')
    source = next(h for h in hosts if h.pk==prep.slot.host_id)
    dest = next(h for h in hosts if h.name==destination_name)
    if not getattr(getattr(dest,"hostconnection",None),"worker_id",None) or not source.draining or dest.draining or occupied(dest)>=dest.capacity:
        raise ValidationError('Pause new assignments on the source and choose a destination with a free slot.')
    template = BrokerTerminalTemplate.objects.filter(host=dest,broker=prep.template.broker,sha256=prep.template.sha256,
        size=prep.template.size,actor__is_active=True,actor__is_superuser=True).first()
    row = BrokerEnrollment.objects.select_for_update().filter(pk=account.pk,host=source,enabled=True,verified_at__isnull=False).first()
    approval = AccountExecutionApproval.objects.select_for_update().filter(pk=account.pk,slot=prep.slot,enabled=True,
        actor__is_active=True,actor__is_superuser=True,expires_at__gt=now+timedelta(minutes=2)).first()
    if (not template or not row or not approval or not subscription_access(account)['eligible']
            or approval.enrollment_version!=row.version or not prep.slot.enabled
            or not AccountWorker.objects.filter(pk=account.pk,enabled=True,slot=prep.slot).exists()
            or AccountRuntimeControl.objects.filter(pk=account.pk,desired='close_only').exists()
            or ExecutionCommand.objects.filter(account=account,state__in=['queued','dispatching','uncertain']).exists()):
        raise ValidationError('Verify account access, matching terminal software and execution approval before transfer.')
    cfg = AccountConfiguration.objects.filter(account=account,digest=approval.manifest_digest,state='APPROVED',
        enrollment_version=row.version,account_key=approval.account_key).first()
    if not cfg or cfg.actor_id!=approval.actor_id or config.digest(cfg.manifest)!=cfg.digest or AccountConfiguration.objects.filter(
            account=account,check_until__gt=now).exists():
        raise ValidationError('Wait for a verified, idle account configuration.')
    renewal_preset(cfg,template)
    if TerminalSlot.objects.filter(host=dest,terminal_path__iexact=private_path(account)).exists():
        raise ValidationError('A prior installation exists at this destination. Reconcile its ownership first.')
    slot = TerminalSlot.objects.create(host=dest,name=prep.slot.name,terminal_path=private_path(account),
        broker=prep.slot.broker,server=prep.slot.server,fingerprint=prep.slot.fingerprint,enabled=False)
    move = TerminalTransfer.objects.create(account=account,actor=actor,source=source,destination=dest,
        source_slot=prep.slot,destination_slot=slot,template=template,config=cfg,version=row.version,
        source_agent=getattr(getattr(source,"hostconnection",None),"worker_id",None),destination_agent=dest.hostconnection.worker_id)
    AccountLease.objects.filter(pk=account.pk,expires_at__gt=now).update(expires_at=now)
    event(move,'TRANSFER_REQUESTED')
    return move


def event(move,code):
    PreparationEvent.objects.create(preparation_id=move.account_id,actor_id=move.actor_id,source='system',
        code=code,detail=f'{move.pk} {move.source_id} to {move.destination_id}')


@transaction.atomic
def cancel(actor, move_id):
    _root(actor)
    move = TerminalTransfer.objects.select_for_update().get(pk=move_id)
    if move.finished_at or move.phase in ('return_source','clean_target'):
        return move
    begin_rollback(move,'TRANSFER_ROLLBACK_REQUESTED')
    return move


def begin_rollback(move,reason):
    move.phase='clean_target' if move.destination_claimed else 'return_source'
    move.issue=reason
    move.save(update_fields=['phase','issue'])
    event(move,reason)


def listing(host,now):
    rows = TerminalTransfer.objects.filter(finished_at=None).filter(
        Q(source=host,phase__in=('export','return_source')) |
        Q(destination=host,phase__in=('import','clean_target'))).filter(created_at__lte=now-timedelta(seconds=6))
    return [dict(id=str(pk),account=str(account),phase=phase) for pk,account,phase in
            rows.order_by('created_at','pk').values_list('pk','account_id','phase')[:host.capacity]]


def valid(move,now):
    cfg=move.config
    return (cfg and move.actor.is_active and move.actor.is_superuser and cfg.state=='APPROVED'
        and cfg.digest==config.digest(cfg.manifest) and cfg.enrollment_version==move.version
        and move.source.draining and not move.destination.draining and move.destination.enabled
        and move.source_slot_id and move.destination_slot_id
        and move.source_slot.enabled and not move.destination_slot.enabled
        and move.source_slot.fingerprint == move.destination_slot.fingerprint == move.account.identity_fingerprint
        and not ParkedTerminal.objects.filter(slot_id__in=(move.source_slot_id,move.destination_slot_id)).exists()
        and getattr(getattr(move.source,"hostconnection",None),"worker_id",None) == move.source_agent
        and move.destination.hostconnection.worker_id == move.destination_agent
        and move.template.actor.is_active and move.template.actor.is_superuser
        and subscription_access(move.account,at=now)['eligible']
        and AccountWorker.objects.filter(pk=move.account_id,enabled=True,slot_id=move.source_slot_id).exists()
        and BrokerEnrollment.objects.filter(pk=move.account_id,enabled=True,host=move.source,version=move.version).exists()
        and TerminalPreparation.objects.filter(pk=move.account_id,slot_id=move.source_slot_id,
            template__sha256=move.template.sha256,template__size=move.template.size).exists()
        and AccountExecutionApproval.objects.filter(pk=move.account_id,slot_id=move.source_slot_id,
            enrollment_version=move.version,manifest_digest=cfg.digest,account_key=cfg.account_key,enabled=True,
            actor__is_superuser=True,actor__is_active=True,expires_at__gt=now).exists()
        and not ExecutionCommand.objects.filter(account=move.account,state__in=['queued','dispatching','uncertain']).exists())


def finish(move,result,now):
    from .recovery_evidence import validate_closes
    cfg=move.config
    if (not isinstance(result,dict) or result.get('status')!='ACCOUNT_RECONCILED_START_SEPARATELY'
            or result.get('account_id')!=str(move.account_id) or result.get('account_key')!=cfg.account_key
            or result.get('settings_digest')!=cfg.manifest['settings_digest']
            or type(result.get('orders_sent')) is not int or result['orders_sent']!=0
            or any(type(result.get(k)) is not int or not 0<=result[k]<=10000 for k in ('open_position_count','pending_order_count'))):
        raise ValidationError('Destination account reconciliation failed.')
    try:
        checked_at=datetime.fromisoformat(result['checked_at'])
        if not now-timedelta(seconds=120)<=checked_at<=now+timedelta(seconds=5):
            raise ValueError
    except (KeyError,TypeError,ValueError):
        raise ValidationError('Repeat the destination broker check to obtain a current result.') from None
    validate_closes(move.account_id,result)
    row=BrokerEnrollment.objects.select_for_update().get(pk=move.account_id)
    credentials=move_credentials(move,row)
    account=move.account
    version=uuid4()
    worker=Worker.objects.create(label='Account '+str(account.pk),host_agent_id=move.destination.hostconnection.worker_id)
    worker.accounts.add(account)
    expiry=AccountExecutionApproval.objects.get(pk=account.pk).expires_at
    key,_=issue_key(worker,SCOPES,days=30)
    manifest={**target_manifest(move),'key_id':str(key.pk)}
    preset=renewal_preset(cfg,move.template)
    # Settings, account/terminal path, ledger epoch and the owner's approval deadline follow the source.
    digest=config.digest(manifest)
    new=AccountConfiguration.objects.create(account=account,actor=cfg.actor,manifest=manifest,digest=digest,
        enrollment_version=version,state='APPROVED',account_key=cfg.account_key,prepared_at=now,
        renewal_preset=preset,renewal_policy_digest=config.digest(preset.policy) if preset else "",
        code='ACCOUNT_RECONCILED_START_SEPARATELY',recovery_result={k:result[k] for k in
        ('status','orders_sent','open_position_count','pending_order_count')})
    new.recovery_result['checked_at']=checked_at.isoformat()
    new.save(update_fields=['recovery_result'])
    cfg.state='SUPERSEDED'
    cfg.save(update_fields=['state'])
    AccountExecutionApproval.objects.filter(pk=account.pk).update(slot=move.destination_slot,
        manifest_digest=digest,enrollment_version=version,expires_at=expiry,terminal_path=move.destination_slot.terminal_path)
    scoped_keys(account.pk).filter(worker__host_agent_id=move.source_agent).update(active=False)
    row.local_ledger_origin = row.local_ledger_origin or move.source_agent is None
    row.protected_secret=seal_remote(credentials,account.pk,move.destination_id,version)
    row.version,row.host,row.verified_at,row.token,row.lease_until=version,move.destination,now,None,None
    row.save()
    TerminalPreparation.objects.filter(pk=account.pk).update(slot=move.destination_slot,template=move.template)
    TerminalSlot.objects.filter(pk=move.source_slot_id).update(enabled=False)
    ParkedTerminal.objects.get_or_create(slot_id=move.source_slot_id,defaults={'was_enabled':True})
    TerminalSlot.objects.filter(pk=move.destination_slot_id).update(enabled=True)
    AccountWorker.objects.filter(pk=account.pk).update(slot=move.destination_slot,token=None,lease_until=None,
        generation=F('generation')+1,failures=0,code='READ_ONLY_READY',last_success_at=now,snapshot={'positions':result['open_position_count'],'pending':result['pending_order_count']})
    AccountProcess.objects.filter(pk=account.pk).update(host=move.destination,pid=None,state='RECONCILED',
        code='ACCOUNT_RECONCILED_START_SEPARATELY',observed_at=now,next_recovery_at=None)
    move.phase='complete'
    close(move,now)


def restore_source(move,now):
    dst=move.destination_slot
    move.phase='cancelled'
    close(move,now)
    dst.delete()
    if move.source_agent is None and AccountRuntimeControl.objects.filter(pk=move.account_id,desired='running').exists():
        AccountProcess.objects.filter(pk=move.account_id,pid=None,host=move.source).update(
            state='RECOVER_WAIT',code='WAITING_FOR_READ_ONLY_RECOVERY',next_recovery_at=now)
    return {'status':'cancelled'}


def close(move,now):
    move.finished_at,move.issue=now,''
    move.sealed_source_login=b''
    move.save(update_fields=['phase','finished_at','issue','sealed_source_login'])
    move.parts.all().delete()
    event(move,'TRANSFER_COMPLETE' if move.phase=='complete' else 'TRANSFER_ROLLED_BACK')
    capacity_changed()


def number(data,limit):
    n=data.get('number')
    if type(n) is not int or not 0<=n<limit:
        raise Rejected('INVALID_TRANSFER_PART',400)
    return n


@transaction.atomic
def exchange(host_id,worker_id,data):
    # Acquire the global pool before either host on state changes that free capacity.
    op=data.get('op')
    if op in ('accept','returned'):
        lock_pool()
    try:
        pk=UUID(data['move'])
        move=TerminalTransfer.objects.select_for_update(of=('self',)).get(pk=pk)
    except (KeyError,TypeError,AttributeError,ValueError,TerminalTransfer.DoesNotExist):
        raise Rejected('UNKNOWN_TRANSFER',404) from None
    source=host_id==move.source_id
    if (worker_id is None or not source and host_id!=move.destination_id or worker_id != (move.source_agent if source else move.destination_agent)
            or not HostConnection.objects.filter(host_id=host_id,
            worker_id=worker_id,worker__active=True,host__enabled=True).exists()):
        raise Rejected('TRANSFER_HOST_MISMATCH',403)
    now=timezone.now()
    if move.finished_at:
        return {'status':move.phase}
    if op=='issue':
        issues=('TRANSFER_SOURCE_BUSY','TRANSFER_EXPORT_FAILED','TRANSFER_IMPORT_FAILED','TRANSFER_CLEANUP_FAILED')
        if data.get('code') in issues:
            move.issue=data['code']
            move.save(update_fields=['issue'])
        return {'status':'recorded'}
    if op=='cleanup' and not source and move.phase=='clean_target':
        return {'status':'clean_target'}
    if op=='cleaned' and not source and move.phase=='clean_target':
        move.phase='return_source'
        move.save(update_fields=['phase'])
        return {'status':'recorded'}
    if op=='returned' and source and move.phase=='return_source':
        return restore_source(move,now)
    if (source and move.phase!='export' or not source and move.phase!='import'
            or now-move.created_at<timedelta(seconds=6)):
        raise Rejected('TRANSFER_PHASE_CHANGED',409)
    if not valid(move,now):
        begin_rollback(move,'TRANSFER_BINDING_CHANGED')
        return {'status':'rolling_back'}
    cfg=move.config
    base=dict(account=str(move.account_id),fingerprint=move.account.identity_fingerprint,
        settings_digest=cfg.manifest['settings_digest'],path=move.source_slot.terminal_path)
    if op=='source' and source:
        return {**base,'stored':move.parts.count()}
    if op=='upload' and source:
        n=number(data,(MAX_BYTES+CHUNK-1)//CHUNK)
        try:
            raw=base64.b64decode(data['bytes'],validate=True)
        except (KeyError,ValueError,TypeError):
            raise Rejected('INVALID_TRANSFER_PART',400) from None
        if not 0<len(raw)<=CHUNK:
            raise Rejected('INVALID_TRANSFER_PART',400)
        digest=hashlib.sha256(raw).hexdigest()
        part=move.parts.filter(number=n).only('digest').first()
        if part is None:
            if n!=move.parts.count():
                raise Rejected('TRANSFER_PART_MISSING',409)
            TransferPart.objects.create(transfer=move,number=n,digest=digest,encrypted=cipher().encrypt(raw))
        elif part.digest!=digest:
            raise Rejected('TRANSFER_PART_CHANGED',409)
        return {'status':'stored'}
    if op=='exported' and source:
        digest=hashlib.sha256()
        size=0
        for expected,(i,blob) in enumerate(move.parts.order_by('number').values_list('number','encrypted').iterator()):
            if expected!=i:
                raise Rejected('TRANSFER_PART_MISSING',409)
            raw=cipher().decrypt(bytes(blob))
            size+=len(raw)
            digest.update(raw)
        if not size or size!=data.get('size') or digest.hexdigest()!=data.get('sha256'):
            raise Rejected('TRANSFER_CHECKSUM_MISMATCH',409)
        move.phase,move.archive_hash,move.size,move.issue='import',digest.hexdigest(),size,''
        move.save(update_fields=['phase','archive_hash','size','issue'])
        return {'status':'recorded'}
    if op=='destination' and not source:
        renewal_preset(cfg,move.template)
        row=BrokerEnrollment.objects.get(pk=move.account_id)
        creds=move_credentials(move,row)
        identity,proof=identity_proof(row,creds)
        move.destination_claimed=True
        move.save(update_fields=['destination_claimed'])
        from .remote_runtime import local_ledger_secret
        return {**base,'path':move.destination_slot.terminal_path,'source_path':move.source_slot.terminal_path,
            **({'ledger_secret':local_ledger_secret(row.pk)} if move.source_agent is None or row.local_ledger_origin else {}),
            'rewrite_path':move.source_agent is None,'manifest':target_manifest(move),
            'identity':identity,'proof':proof,'hash':move.archive_hash,
            'parts':move.parts.count(),'probe':dict(account=str(move.account_id),host=str(host_id),
            version=str(move.pk),credentials=creds,broker=move.account.broker,server=move.account.server,
            environment=move.account.environment,terminal_path=move.destination_slot.terminal_path,
            discover_server=move.template.broker=='*',initial_login=True,sha256=move.template.sha256,
            key=identity,fingerprint=proof)}
    if op=='download' and not source and move.destination_claimed:
        n=number(data,(MAX_BYTES+CHUNK-1)//CHUNK)
        part=move.parts.filter(number=n).first()
        if not part:
            raise Rejected('TRANSFER_PART_MISSING',409)
        return {'bytes':base64.b64encode(cipher().decrypt(bytes(part.encrypted))).decode()}
    if op=='accept' and not source and move.destination_claimed and data.get('sha256')==move.archive_hash:
        TradingAccount.objects.select_for_update().get(pk=move.account_id)
        if not valid(move,now):
            begin_rollback(move,'TRANSFER_BINDING_CHANGED')
            return {'status':'rolling_back'}
        finish(move,data.get('result'),now)
        return {'status':'complete'}
    raise Rejected('INVALID_TRANSFER_OPERATION',409)
