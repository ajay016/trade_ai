"""Owner-reviewed account manifests. No defaults, trading start, or policy migration."""
from .account_mode import verified_code
from datetime import datetime, timedelta
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from uuid import uuid4
import hashlib
import json
import os
import re
import subprocess
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from worker_gateway.models import Credential
from worker_gateway.security import cipher
from .services import _root
from .models import (AccountConfiguration, ConfigurationEvent, AccountExecutionApproval,
                     AccountRuntimeControl, AccountProcess, AccountLease, AccountWorker, BrokerEnrollment)
from .account_supervisor import inspect_config, worker_command, private_env
from .entry_access import operational_issues


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def failure_code(error, fallback):
    value=error.messages[0] if isinstance(error,ValidationError) and error.messages else ''
    return value if re.fullmatch(r'(?:P2|PRODUCT|ACCOUNT)_[A-Z0-9_]{1,55}',value) else fallback


def require_check_status(result, expected):
    """A failed probe carries no position journal. Only validate proof on success."""
    from .worker_diagnostics import CHECK_FAILURES
    status = result.get('status') if isinstance(result, dict) else None
    if status != expected:
        if isinstance(status, str) and status in CHECK_FAILURES:
            raise ValidationError(status)
        raise ValueError


def runtime_root():
    path=Path(getattr(settings,'ACCOUNT_RUNTIME_ROOT',settings.BASE_DIR.parent/'data/product_platform/account_runtime'))
    if not path.is_absolute() or path.resolve()!=path.absolute():
        raise ValidationError('PRIVATE_RUNTIME_DIRECTORY_REQUIRED')
    return path


def parse(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError
            result[key]=value
        return result
    try:
        if len(raw)>32768:raise ValueError
        value=json.loads(raw,object_pairs_hook=unique)
        if not isinstance(value,dict):raise ValueError
        encoded(value)
        return value
    except (ValueError,TypeError,UnicodeError):raise ValidationError('ACCOUNT_CONFIG_INVALID') from None


def inspect_manifest(value):
    # Only the trading venv understands the policy schema. Validation imports no
    # MT5 terminal and does not read the legacy demo environment.
    root=runtime_root();root.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root) as folder:
        path=Path(folder)/'manifest.json';path.write_bytes(encoded(value))
        return inspect_config(path)


def stopped(account,now,*,recovery=False):
    if (AccountRuntimeControl.objects.filter(account=account).exclude(desired='stopped').exists()
        or AccountLease.objects.filter(account=account,expires_at__gt=now).exists()
        or (not recovery and AccountProcess.objects.filter(account=account,state__in=['STARTING','RUNNING','STOPPING','UNKNOWN','ORPHANED']).exists())):
        raise ValidationError('ACCOUNT_MUST_BE_STOPPED')


def manifest_workspace(account):
    from .remote_runtime import WORKSPACE, connection
    return WORKSPACE if connection(account.pk) else str(runtime_root()/'workspaces')


def binding(account,value,now):
    try:
        enrollment=BrokerEnrollment.objects.get(account=account,enabled=True,code=verified_code(account))
        worker=AccountWorker.objects.select_related('slot__host').get(account=account)
        slot=worker.slot
        if (value['binding'].get('environment','demo')!=account.environment or not enrollment.verified_at or not slot
            or enrollment.host_id!=slot.host_id or not worker.enabled or not slot.enabled
            or value['binding']['account_id']!=str(account.pk)
            or value['binding']['identity_fingerprint']!=account.identity_fingerprint
            or PureWindowsPath(value['binding']['terminal_path'])!=PureWindowsPath(slot.terminal_path)
            or value['settings']['expected_server']!=account.server
            or value['settings']['broker_name']!=account.broker
            or value['workspace']!=manifest_workspace(account)):
            raise ValueError
        expiry=datetime.fromisoformat(value['expires_at'])
        if timezone.is_naive(expiry) or expiry<=now:raise ValueError
        from worker_gateway.models import HostConnection
        from .host_transfer import outstanding
        if outstanding(account.pk).exists():
            raise ValidationError('Account transfer in progress.')
        connection = HostConnection.objects.filter(host_id=slot.host_id).first()
        key=Credential.objects.select_related('worker').get(pk=value['key_id'])
        if (connection and not connection.worker_id) or key.worker.host_agent_id != (connection.worker_id if connection else None):
            raise ValueError
        if (not key.active or not key.worker.active or key.expires_at<expiry
            or set(key.scopes)!={'native.authorize','signals.consume','runtime.lease'}
            or list(key.worker.accounts.values_list('pk',flat=True))!=[account.pk]
            or key.worker.streams.exists()):raise ValueError
        return enrollment,slot,key,expiry
    except (KeyError,TypeError,ValueError,BrokerEnrollment.DoesNotExist,AccountWorker.DoesNotExist,Credential.DoesNotExist):
        raise ValidationError('ACCOUNT_CONFIG_BINDING_INVALID') from None


def stage(actor,account_id,raw,*,inspector=inspect_manifest):
    _root(actor);value=parse(raw)
    inspector(value)  # pure validation outside transaction; never initializes MT5
    with transaction.atomic():
        account=TradingAccount.objects.select_for_update().get(pk=account_id)
        stopped(account,timezone.now())
        enrollment,_,_,_=binding(account,value,timezone.now())
        row,created=AccountConfiguration.objects.get_or_create(account=account,digest=digest(value),
            defaults=dict(actor=actor,manifest=value,enrollment_version=enrollment.version))
        if row.enrollment_version!=enrollment.version:raise ValidationError('CONFIGURATION_ENROLLMENT_CHANGED')
        if created:ConfigurationEvent.objects.create(configuration=row,actor=actor,action='stage',code=row.code)
        return row


def checked_row(actor,account_id,configuration_id,*,recovery=False):
    _root(actor)
    account=TradingAccount.objects.select_for_update().get(pk=account_id)
    row=AccountConfiguration.objects.get(pk=configuration_id,account=account)
    if digest(row.manifest)!=row.digest:raise ValidationError('CONFIGURATION_CHANGED')
    stopped(account,timezone.now(),recovery=recovery)
    enrollment,slot,key,expiry=binding(account,row.manifest,timezone.now())
    if enrollment.version!=row.enrollment_version:raise ValidationError('CONFIGURATION_ENROLLMENT_CHANGED')
    return account,row,slot,key,expiry


def read_only_prepare(value,secret):
    return read_only_command('prepare',value,secret)


def read_only_command(action,value,secret):
    if action not in ('prepare','reconcile'):raise ValidationError('READ_ONLY_ACTION_REQUIRED')
    from .remote_runtime import check, connection
    if connection(value['binding']['account_id']):
        return check(action,value)
    root=runtime_root();root.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root) as folder:
        path=Path(folder)/'manifest.json';path.write_bytes(encoded(value))
        try:
            result=subprocess.run(worker_command(action,path)+['--secrets-stdin'],
                cwd=settings.BASE_DIR.parent,env=private_env(),capture_output=True,text=True,timeout=30,
                input=json.dumps(dict(identity=settings.ACCOUNT_FINGERPRINT_KEY,transport=secret)),
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if result.returncode:
                raise ValidationError(failure_code(ValidationError(result.stdout.strip()),'ACCOUNT_PREPARE_FAILED_CHECK_TERMINAL'))
            if len(result.stdout)>4_000_000:raise ValueError
            return json.loads(result.stdout)
        except subprocess.TimeoutExpired:
            raise ValidationError('ACCOUNT_READ_ONLY_CHECK_TIMEOUT') from None
        except (OSError,ValueError):
            raise ValidationError('ACCOUNT_PREPARE_FAILED_CHECK_TERMINAL') from None


def prepare(actor,account_id,configuration_id,*,runner=read_only_prepare):
    with transaction.atomic():
        account,row,slot,key,expiry=checked_row(actor,account_id,configuration_id)
        if row.state=='APPROVED':raise ValidationError('CONFIGURATION_ALREADY_APPROVED')
        if AccountConfiguration.objects.filter(account=account,check_until__gt=timezone.now()).exists():
            raise ValidationError('ACCOUNT_PREPARATION_BUSY')
        token=uuid4();row.check_token=token;row.check_until=timezone.now()+timedelta(seconds=60)
        row.state='CHECKING';row.prepared_at=None;row.account_key='';row.save()
        try:secret=cipher().decrypt(key.encrypted_secret.encode()).decode()
        except Exception:raise ValidationError('ACCOUNT_CREDENTIAL_UNAVAILABLE') from None
        value=row.manifest
    # The native process has account/terminal OS locks and can only snapshot.
    # Never hold a database transaction while waiting for broker IPC.
    code='ACCOUNT_PREPARE_FAILED_CHECK_TERMINAL';result=None
    try:
        result=runner(value,secret)
        require_check_status(result, 'ACCOUNT_PREPARED_NO_ORDERS')
        if (result.get('account_id')!=str(account_id)
            or result.get('settings_digest')!=value['settings_digest'] or type(result.get('orders_sent')) is not int
            or result['orders_sent']!=0 or len(result.get('account_key',''))!=64
            or any(c not in '0123456789abcdef' for c in result['account_key'])):raise ValueError
        code='ACCOUNT_PREPARED_NO_ORDERS'
    except Exception as error:code=failure_code(error,code)
    with transaction.atomic():
        account,row,_,_,_=checked_row(actor,account_id,configuration_id)
        if row.check_token!=token or not row.check_until or row.check_until<=timezone.now():
            raise ValidationError('PREPARATION_RESULT_EXPIRED')
        row.check_token=None;row.check_until=None;row.code=code
        row.state='PREPARED' if code=='ACCOUNT_PREPARED_NO_ORDERS' else 'FAILED'
        if row.state=='PREPARED':row.account_key=result['account_key'];row.prepared_at=timezone.now()
        row.save();ConfigurationEvent.objects.create(configuration=row,actor=actor,action='prepare',code=code)
        return row


@transaction.atomic
def routes(actor, account_id, configuration_id, reviewed_digest):
    from .interpretation import bind
    from .live_signals import configure_route
    from .models import InterpretationBinding, LiveSignalRoute, SignalStream

    account,row,_,_,_=checked_row(actor,account_id,configuration_id)
    if row.digest != reviewed_digest or row.state not in ('PREPARED','APPROVED'):
        raise ValidationError('REVIEWED_PREPARED_CONFIGURATION_REQUIRED')
    mappings=row.manifest.get('providers')
    if not isinstance(mappings,dict) or not mappings:
        raise ValidationError('MANIFEST_PROVIDER_REQUIRED')
    wanted=set()
    for channel,provider in sorted(mappings.items()):
        matches=list(InterpretationBinding.objects.filter(chat_id=int(channel),provider=provider)[:2])
        if len(matches)>1:
            raise ValidationError('AMBIGUOUS_STREAM_BINDING')
        if matches:
            stream=matches[0].stream
        else:
            name='demo-'+digest([channel,provider])[:20]
            stream,_=SignalStream.objects.get_or_create(name=name)
            bind(actor,name,provider,int(channel))
        wanted.add(stream.pk)
    current=set(LiveSignalRoute.objects.filter(account=account,enabled=True).values_list('stream_id',flat=True))
    if current-wanted:
        raise ValidationError('EXISTING_ROUTE_OUTSIDE_REVIEWED_MANIFEST')
    for stream_id in sorted(wanted-current):
        configure_route(actor,stream_id,account.pk,True)
    return {'status':'ACCOUNT_ROUTES_CONFIGURED','streams':len(wanted),'orders_sent':0}


@transaction.atomic
def approve(actor,account_id,configuration_id,reviewed_digest):
    account,row,slot,key,expiry=checked_row(actor,account_id,configuration_id)
    if reviewed_digest!=row.digest:raise ValidationError('REVIEWED_CONFIGURATION_REQUIRED')
    if row.state=='APPROVED':return row
    if (row.state!='PREPARED' or not row.prepared_at
        or (timezone.now()-row.prepared_at).total_seconds()>300):
        raise ValidationError('FRESH_PREPARATION_REQUIRED')
    issues=[x for x in operational_issues(account,timezone.now(),None,None) if x!='EXECUTION_LEASE_REQUIRED']
    if issues:raise ValidationError(issues[0])
    # An approval is permission for later explicit start, never a start command.
    from .live_signals import retire_expired_permission_deliveries
    retire_expired_permission_deliveries(account.pk, at=timezone.now())
    AccountExecutionApproval.objects.update_or_create(account=account,defaults=dict(actor=actor,slot=slot,
        terminal_path=slot.terminal_path,enrollment_version=row.enrollment_version,
        identity_fingerprint=account.identity_fingerprint,account_key=row.account_key,
        settings_digest=row.manifest['settings_digest'],manifest_digest=row.digest,enabled=True,expires_at=expiry))
    AccountConfiguration.objects.filter(account=account,state='APPROVED').exclude(pk=row.pk).update(state='SUPERSEDED')
    row.state='APPROVED';row.code='APPROVED_START_SEPARATELY';row.save()
    ConfigurationEvent.objects.create(configuration=row,actor=actor,action='approve',code=row.code)
    return row


@transaction.atomic
def revoke(actor,account_id,configuration_id):
    _root(actor);account=TradingAccount.objects.select_for_update().get(pk=account_id)
    row=AccountConfiguration.objects.get(pk=configuration_id,account=account)
    AccountExecutionApproval.objects.filter(account=account,manifest_digest=row.digest).update(enabled=False)
    # Only revoke this configuration; do not fence a different, newer approval.
    if AccountExecutionApproval.objects.filter(account=account,manifest_digest=row.digest).exists():
        AccountLease.objects.filter(account=account).update(expires_at=timezone.now())
    row.state='REVOKED';row.code='CONFIGURATION_REVOKED';row.check_token=None;row.check_until=None;row.save()
    ConfigurationEvent.objects.create(configuration=row,actor=actor,action='revoke',code=row.code)
    return row


def write_manifest(row,name):
    folder=runtime_root()/'configs';folder.mkdir(parents=True,exist_ok=True)
    path=folder/name
    if folder.resolve()!=folder.absolute() or path.resolve()!=path.absolute():raise ValidationError('CONFIGURATION_PATH_REDIRECTED')
    temporary=folder/(str(uuid4())+'.tmp')
    try:
        with temporary.open('xb') as stream:stream.write(encoded(row.manifest));stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
    finally:temporary.unlink(missing_ok=True)
    return path


@transaction.atomic
def export(actor,account_id,configuration_id):
    account,row,_,_,_=checked_row(actor,account_id,configuration_id)
    if row.state!='APPROVED' or not AccountExecutionApproval.objects.filter(
        account=account,manifest_digest=row.digest,enabled=True).exists():raise ValidationError('APPROVAL_REQUIRED')
    path=write_manifest(row,str(account.pk)+'.json')
    ConfigurationEvent.objects.create(configuration=row,actor=actor,action='export',code='CONFIGURATION_EXPORTED')
    return path


def reconcile(actor,account_id,configuration_id,*,runner=None,activate_terminal=False):
    """Prove process exclusion and broker state before retiring an orphan record."""
    with transaction.atomic():
        account,row,_,key,_=checked_row(actor,account_id,configuration_id,recovery=True)
        if row.state!='APPROVED' or not AccountExecutionApproval.objects.filter(account=account,
                manifest_digest=row.digest,enabled=True).exists():raise ValidationError('APPROVAL_REQUIRED')
        if AccountConfiguration.objects.filter(account=account,check_until__gt=timezone.now()).exists():
            raise ValidationError('ACCOUNT_PREPARATION_BUSY')
        token=uuid4();row.check_token=token;row.check_until=timezone.now()+timedelta(seconds=150 if activate_terminal else 60);row.save()
        try:secret=cipher().decrypt(key.encrypted_secret.encode()).decode()
        except Exception:raise ValidationError('ACCOUNT_CREDENTIAL_UNAVAILABLE') from None
        value=row.manifest;account_key=row.account_key
    result={};code='ACCOUNT_RECONCILIATION_BLOCKED'
    try:
        from .remote_runtime import connection
        if activate_terminal and not connection(account_id):
            from .terminal_activation import prepare_terminal
            prepare_terminal(account_id, value)
        if activate_terminal and connection(account_id) and runner is None:
            from .remote_runtime import check
            result=check('activate',value)
        else:
            result=(runner or (lambda value,secret:read_only_command('reconcile',value,secret)))(value,secret)
        from .recovery_evidence import validate_closes
        require_check_status(result, 'ACCOUNT_RECONCILED_START_SEPARATELY')
        validate_closes(account_id,result)
        if (result.get('account_id')!=str(account_id) or result.get('settings_digest')!=value['settings_digest']
            or result.get('account_key')!=account_key or type(result.get('orders_sent')) is not int or result['orders_sent']!=0
            or any(type(result.get(k)) is not int or result[k]<0 for k in ('open_position_count','pending_order_count'))):
            raise ValueError
        code='ACCOUNT_RECONCILED_START_SEPARATELY'
    except Exception as error:failure=failure_code(error,'ACCOUNT_RECONCILIATION_BLOCKED')
    with transaction.atomic():
        account,row,_,_,_=checked_row(actor,account_id,configuration_id,recovery=True)
        if row.check_token!=token or not row.check_until or row.check_until<=timezone.now():
            raise ValidationError('RECONCILIATION_RESULT_EXPIRED')
        row.check_token=None;row.check_until=None;row.code=code
        row.recovery_result=dict(status=code,checked_at=timezone.now().isoformat(),orders_sent=0)
        if code!='ACCOUNT_RECONCILED_START_SEPARATELY':row.recovery_result['failure_code']=failure;row.code=failure
        if code=='ACCOUNT_RECONCILED_START_SEPARATELY':
            row.recovery_result.update({k:result[k] for k in ('open_position_count','pending_order_count')})
            # The child acquired the account AND terminal OS locks. It has exited
            # without arming orders. A saved PID alone never permits this update.
            AccountProcess.objects.filter(account=account).update(state='RECONCILED',
                code=code,pid=None,observed_at=timezone.now())
        row.save();ConfigurationEvent.objects.create(configuration=row,actor=actor,action='reconcile',code=row.code)
        return row
