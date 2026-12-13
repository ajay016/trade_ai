"""Host-scoped account processes. No MT5 login, policy creation or halt clearing.

One foreground supervisor owns children by Popen handle, never by an arbitrary
saved PID. Unknown children after supervisor loss require reconciliation rather
than a second account launch. Workers retry briefly; confirmed gateway outages
retain a paced read-only recovery path without spending the crash retry budget.
"""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta
from pathlib import Path, PureWindowsPath
from uuid import uuid4
import hashlib
import json
import logging
import os
import subprocess
from tempfile import TemporaryFile
import re
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, connections, close_old_connections, transaction
from django.utils import timezone
from worker_gateway.models import Credential
from worker_gateway.security import cipher
from .models import AccountProcess, AccountRuntimeControl, AccountExecutionApproval, AccountLease, WorkerHost, AccountConfiguration, RuntimeControlEvent
from .entry_access import operational_issues
from . import account_auto_recovery

TERMINAL_RETRY_CODES = frozenset({
    'ACCOUNT_CONFIG_CHECK_TIMEOUT',
    'ACCOUNT_TERMINAL_PROBE_TIMEOUT',
    'ACCOUNT_TERMINAL_SESSION_BUSY',
    'ACCOUNT_TERMINAL_IPC_UNAVAILABLE', 'P2_MT5_CONNECTION_FAILED', 'P2_MT5_ACCOUNT_INFO_UNAVAILABLE',
    'ACCOUNT_PORTABLE_START_NOT_CONFIRMED', 'ACCOUNT_TERMINAL_START_UNCONFIRMED',
    'ACCOUNT_TERMINAL_START_FAILED', 'ACCOUNT_PORTABLE_START_EXITED',
    'ACCOUNT_READ_ONLY_CHECK_TIMEOUT', 'PRODUCT_WAITING_FOR_FIRST_BROKER_QUOTE',
})

RECOVERY_WAIT_CODES = TERMINAL_RETRY_CODES | {
    'ACCOUNT_LEASE_BUSY', 'ACCOUNT_PREPARATION_BUSY',
    'HOST_HEARTBEAT_STALE', 'BROKER_OBSERVATION_STALE',
}


def recovery_failure_code(error, account_id=None):
    # Validation errors are explicit service codes, not raw subprocess output.
    # Preserve non-ACCOUNT prefixes too (e.g. HOST_HEARTBEAT_STALE).
    if isinstance(error, ValidationError) and len(error.messages) == 1:
        code = error.messages[0]
        if re.fullmatch(r'[A-Z][A-Z0-9_]{1,63}', code):
            return code
    # Retain useful diagnostics without credentials, exception text or locals.
    trace = error.__traceback__
    while trace and trace.tb_next:
        trace = trace.tb_next
    location = f'{Path(trace.tb_frame.f_code.co_filename).name}:{trace.tb_lineno}' if trace else 'unavailable'
    logging.getLogger(__name__).error('Account recovery failed account=%s type=%s location=%s',
                                     account_id, type(error).__name__, location)
    return 'ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED'


def private_env():
    allowed={'SYSTEMROOT','WINDIR','PATH','TEMP','TMP','USERPROFILE','APPDATA','LOCALAPPDATA','PROGRAMDATA'}
    env={**{k:v for k,v in os.environ.items() if k.upper() in allowed},'PYTHONUTF8':'1'}
    if os.name!='nt':env['PYTHONPATH']=str(settings.BASE_DIR.parent/'src')
    if settings.WORKER_CA_FILE:env['PRODUCT_WORKER_CA_FILE']=str(settings.WORKER_CA_FILE)
    return env


def worker_command(action,path):
    import sys
    python=sys.executable if os.name!='nt' and action=='validate' else str(settings.BASE_DIR.parent/'venv/Scripts/python.exe')
    return [python,'-m',
            'trading_app.services.p2_account_worker',action,'--config',str(path)]


def inspect_config(path):
    try:
        result=subprocess.run(worker_command('validate',path),cwd=settings.BASE_DIR.parent,
            env=private_env(),capture_output=True,text=True,timeout=15,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode or len(result.stdout)>8192:raise ValueError
        value=json.loads(result.stdout)
        if value.get('status')!='CONFIG_VALID':raise ValueError
        return value
    except subprocess.TimeoutExpired:
        raise ValidationError('ACCOUNT_CONFIG_CHECK_TIMEOUT') from None
    except (OSError,ValueError):
        raise ValidationError('ACCOUNT_CONFIG_UNAVAILABLE') from None


def launch(path,secret,*,close_command=None,profile=None):
    args=worker_command('close-all' if close_command else 'run',path)+['--secrets-stdin']
    if close_command:args+=['--close-command',str(close_command)]
    if profile is not None:
        args[2]='trading_app.services.p2_account_worker_profile'
        args[3:3]=['--profile-output',str(profile)]
    diagnostic=TemporaryFile()
    try:
        process=subprocess.Popen(args,
            cwd=settings.BASE_DIR.parent,env=private_env(),stdin=subprocess.PIPE,
            stdout=diagnostic,stderr=subprocess.DEVNULL,text=True,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except BaseException:
        diagnostic.close();raise
    process.signaldesk_diagnostic=diagnostic
    try:
        process.stdin.write(json.dumps({'identity':settings.ACCOUNT_FINGERPRINT_KEY,'transport':secret}))
        process.stdin.close()
    except (OSError,ValueError):
        # EOF makes the child fail credential parsing. Do not lose its handle,
        # kill a broker terminal, or retry an uncertain launch.
        try:process.stdin.close()
        except OSError:pass
    return process


def child_failure(process):
    """Only consume our exited child's bounded, sanitized CLI result."""
    stream=getattr(process,'signaldesk_diagnostic',None)
    if stream is None:return None
    process.signaldesk_diagnostic=None
    try:
        stream.seek(0);raw=stream.read(8193)
        code=raw.decode('ascii').strip()
        return code if re.fullmatch(r'[A-Z][A-Z0-9_]{1,63}',code) else None
    except (OSError,ValueError,UnicodeError):return None
    finally:stream.close()


@contextmanager
def host_lock(host_id):
    key=int.from_bytes(hashlib.sha256(('execution-supervisor:'+str(host_id)).encode()).digest()[:8],'big',signed=True)
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_try_advisory_lock(%s)',[key]);acquired=cursor.fetchone()[0]
    try:yield acquired
    finally:
        if acquired:
            with connection.cursor() as cursor:cursor.execute('SELECT pg_advisory_unlock(%s)',[key])


class Supervisor:
    def __init__(self,host_id,config_dir,*,inspector=inspect_config,launcher=launch,recovery=account_auto_recovery.reconcile,close_launcher=None,recovery_executor=None):
        self.host_id=host_id;self.directory=Path(config_dir)
        if not self.directory.is_absolute() or self.directory.resolve()!=self.directory.absolute():
            raise ValidationError('PRIVATE_CONFIG_DIRECTORY_REQUIRED')
        self.identity=uuid4();self.children={};self.inspector=inspector;self.launcher=launcher
        self.recovery=recovery
        self.recovery_executor=recovery_executor
        self.recovery_jobs={}
        self.owns_recovery_executor=False
        self.healthy_since={}
        self.close_launcher=close_launcher or (lambda path,secret,command:launch(path,secret,close_command=command))

    def _reconcile_in_thread(self,account_id,path,secret):
        close_old_connections()
        try:return self.recovery(account_id,path,secret)
        finally:connections.close_all()

    def _submit_recovery(self,host,row,path,secret):
        if self.recovery_executor is None:
            self.recovery_executor=ThreadPoolExecutor(max_workers=max(1,host.concurrency),thread_name_prefix='account-recovery')
            self.owns_recovery_executor=True
        callback=self._reconcile_in_thread if self.owns_recovery_executor else self.recovery
        self.recovery_jobs[row.account_id]=self.recovery_executor.submit(callback,row.account_id,path,secret)

    def _finish_recovery(self,row,desired,host):
        future=self.recovery_jobs.pop(row.account_id)
        try:
            future.result()  # Called only after done(); never blocks peer supervision.
            desired.refresh_from_db()
            host.refresh_from_db()
            if (not host.enabled or desired.desired!=('close_only' if row.mode=='close_all' else 'running')
                    or desired.revision!=row.revision):
                raise ValidationError('RECOVERY_INTENT_CHANGED')
            try:
                self.prepared(row.account_id,host,timezone.now(),close_only=desired.desired=='close_only')
            except ValidationError as error:
                if error.messages!=['BROKER_OBSERVATION_STALE']:raise
                row.state='WAITING';row.code='RECOVERY_PROVED_WAITING_OBSERVATION'
                row.save();account_auto_recovery.event(row,row.code)
                return False
            row.state='WAITING';row.code='RECOVERY_PROVED_START_PENDING'
            row.save();account_auto_recovery.event(row,row.code)
            return True
        except Exception as error:
            row.state='BLOCKED';row.code=recovery_failure_code(error, row.account_id)
            # IPC can remain offline longer than a single probe. Retry only
            # connection establishment; failed identity/proof/credentials stay
            # blocked and no worker is launched until reconciliation succeeds.
            if row.code in RECOVERY_WAIT_CODES:
                row.state='RECOVER_WAIT';row.code='WAITING_FOR_BROKER_RECOVERY'
                row.next_recovery_at=timezone.now()+timedelta(seconds=60)
            row.save();account_auto_recovery.event(row,row.code)
            return False

    def prepared(self,account_id,host,now,*,close_only=False,for_recovery=False):
        from .host_transfer import outstanding
        if outstanding(account_id).exists():
            raise ValidationError('ACCOUNT_TRANSFER_IN_PROGRESS')
        if AccountConfiguration.objects.filter(account_id=account_id,check_until__gt=now).exists():
            raise ValidationError('ACCOUNT_PREPARATION_BUSY')
        if not (settings.WORKER_GATEWAY_ENABLED and settings.NATIVE_GRANTS_ENABLED and (close_only or settings.LIVE_SIGNALS_ENABLED)):
            raise ValidationError('PRODUCT_RUNTIME_NOT_ACTIVATED')
        approval_query=AccountExecutionApproval.objects.select_related('account__owner','actor','slot')
        approval=approval_query.filter(pk=account_id).first()
        # A host may have been offline when the worker would normally refresh
        # its certificate. Renew under the same account lock as heartbeat and stop.
        from billing.services import owner_plan_exempt
        if (approval and approval.enabled and approval.slot.host_id==host.pk and
                approval.expires_at<=now and owner_plan_exempt(approval.account.owner)):
            from trading.models import TradingAccount
            from .approval_renewal import renew_bound_approval
            with transaction.atomic():
                account=TradingAccount.objects.select_for_update().get(pk=account_id)
                approval=approval_query.filter(pk=account_id).first()
                if (approval and approval.slot.host_id==host.pk and
                        AccountRuntimeControl.objects.filter(account=account,desired='close_only' if close_only else 'running').exists()):
                    renew_bound_approval(account,approval,approval.actor,now,owner_maintenance=True)
        if (not approval or not approval.enabled or approval.expires_at<=now or approval.slot.host_id!=host.pk
            or not approval.actor.is_active or not approval.actor.is_superuser or approval.account.environment not in ('demo','live')):
            raise ValidationError('ACCOUNT_EXECUTION_APPROVAL_REQUIRED')
        path=self.directory/(str(account_id)+'.'+approval.manifest_digest+'.json') if approval.manifest_digest else None
        if path is None or not path.is_file():
            path=self.directory/(str(account_id)+'.json')
        if path.resolve()!=path.absolute():raise ValidationError('ACCOUNT_CONFIG_REDIRECTED')
        data=self.inspector(path)
        if not approval.manifest_digest or data.get('manifest_digest')!=approval.manifest_digest:
            raise ValidationError('ACCOUNT_MANIFEST_REVIEW_REQUIRED')
        if (data.get('environment','demo')!=approval.account.environment or data['account_id']!=str(account_id) or data['settings_digest']!=approval.settings_digest
            or data['identity']!=approval.identity_fingerprint
            or PureWindowsPath(data['terminal_path'])!=PureWindowsPath(approval.terminal_path)):
            raise ValidationError('ACCOUNT_CONFIG_BINDING_CHANGED')
        expiry=datetime.fromisoformat(data['expires_at'])
        if timezone.is_naive(expiry) or not now<expiry<=approval.expires_at:
            raise ValidationError('ACCOUNT_CONFIG_EXPIRY_INVALID')
        key=Credential.objects.select_related('worker').filter(pk=data['key_id']).first()
        if (not key or not key.active or not key.worker.active or key.expires_at<=now
            or set(key.scopes)!={'native.authorize','signals.consume','runtime.lease'}
            or list(key.worker.accounts.values_list('pk',flat=True))!=[account_id]
            or key.worker.streams.exists()):
            raise ValidationError('DEDICATED_ACCOUNT_CREDENTIAL_REQUIRED')
        # Reuse operational checks without manufacturing an execution lease.
        issues=[item for item in operational_issues(approval.account,now,None,None,current=True)
                if item!='EXECUTION_LEASE_REQUIRED' and not (for_recovery and item=='BROKER_OBSERVATION_STALE')]
        if issues:raise ValidationError(issues[0])
        if AccountLease.objects.filter(account_id=account_id,expires_at__gt=now).exists():
            raise ValidationError('ACCOUNT_LEASE_BUSY')
        try:secret=cipher().decrypt(key.encrypted_secret.encode()).decode()
        except Exception:raise ValidationError('ACCOUNT_CREDENTIAL_UNAVAILABLE') from None
        return path,secret

    @transaction.atomic
    def observe_child(self,account_id,process,now):
        from django.db.models import Exists, OuterRef
        from .models import AccountDeletion
        from trading.models import TradingAccount
        row = (AccountProcess.objects.select_for_update().filter(pk=account_id, host_id=self.host_id)
               .annotate(deleting=Exists(AccountDeletion.objects.filter(pk=OuterRef('pk')))).first())
        if ((row and row.deleting)
                or (row is None and not TradingAccount.objects.filter(
                    pk=account_id, accountdeletion__isnull=True).exists())):
            # The request can be purged between supervisor cycles. Only signal
            # the child this supervisor actually launched, never a recorded PID.
            try:
                if process.poll() is None:
                    process.terminate()
                    return
            except OSError:
                logging.getLogger(__name__).warning('Worker shutdown deferred for %s', account_id)
                return
            self.children.pop(account_id, None)
            self.healthy_since.pop(account_id, None)
            return
        if row is None:
            # Old process evidence must never overwrite the destination's record.
            self.children.pop(account_id,None)
            self.healthy_since.pop(account_id,None)
            return
        try:result=process.poll()
        except OSError:
            row.state='UNKNOWN';row.code='PROCESS_OBSERVATION_UNAVAILABLE';row.save()
            AccountLease.objects.filter(account_id=account_id).update(expires_at=now)
            return
        if result is None:
            row.state='RUNNING';row.code='PROCESS_ALIVE_READINESS_SEPARATE'
            if row.recovery_attempts and account_auto_recovery.healthy_runtime(row,now):
                since=self.healthy_since.setdefault(account_id,now)
                if now-since>=timedelta(minutes=5):
                    row.recovery_attempts=0
                    account_auto_recovery.event(row,'RECOVERY_BUDGET_RESET_AFTER_HEALTHY_RUN')
                    self.healthy_since.pop(account_id,None)
            else:self.healthy_since.pop(account_id,None)
        else:
            self.healthy_since.pop(account_id,None)
            row.state='EXITED';row.exit_code=result
            failure=child_failure(process)
            row.code=(failure or account_auto_recovery.exit_reason(row,now)) if result else 'PROCESS_ENDED_CHECK_ACCOUNT_STATUS'
            if result:account_auto_recovery.event(row,row.code)
            del self.children[account_id]
            # A confirmed control-plane outage is not a crashed trading
            # process budget. Keep a paced read-only recovery path alive
            # until connectivity returns, even after a long outage. This
            # cannot authorize a send: reconciliation and a new lease are
            # still required, and unknown broker effects still block.
            startup_transport=bool(result and failure=='PRODUCT_GRANT_UNAVAILABLE')
            expired_lease=bool(result and failure=='PRODUCT_LEASE_EXPIRED')
            observation_wait=bool(result and failure in {
                'PRODUCT_OBSERVATION_UNAVAILABLE','PRODUCT_OBSERVATION_EXPIRED'})
            broker_transport=bool(result and failure in {
                'P2_MT5_CONNECTION_FAILED','P2_MT5_ACCOUNT_INFO_UNAVAILABLE','PRODUCT_BROKER_UNAVAILABLE'})
            # An owned child killed before its first report has no receipt.
            # Like host loss, permit only reconciliation after lease expiry;
            # unresolved effects still block the replacement process.
            interrupted_child=(result and failure is None and row.recovery_attempts<3)
            if (startup_transport or broker_transport or observation_wait or expired_lease
                    or interrupted_child or account_auto_recovery.recoverable_exit(row,now)):
                row.state='RECOVER_WAIT'
                row.code=('WAITING_FOR_MT5_OBSERVATION' if observation_wait else
                          'WAITING_FOR_LEASE_RECOVERY' if expired_lease else
                          'WAITING_FOR_GATEWAY_RECOVERY' if startup_transport else
                          'WAITING_FOR_BROKER_RECOVERY' if broker_transport else 'WAITING_FOR_READ_ONLY_RECOVERY')
                delay = 60 if startup_transport or broker_transport or observation_wait else 15*(2**row.recovery_attempts)
                row.next_recovery_at=now+timedelta(seconds=2 if expired_lease else delay)
                account_auto_recovery.event(row,row.code)
        row.save()

    def step(self):
        host=WorkerHost.objects.get(pk=self.host_id);now=timezone.now()
        # Existing child handles are observed even when the host is disabled.
        for account_id,process in list(self.children.items()):
            self.observe_child(account_id,process,now)
        if not host.enabled:
            AccountLease.objects.filter(account_id__in=self.children,account__accountworker__slot__host_id=self.host_id).update(expires_at=now)
            return dict(status='HOST_DISABLED',active=len(self.children))
        from .models import TerminalTransfer
        query=AccountRuntimeControl.objects.filter(account__accountworker__slot__host=host,
            account__accountdeletion__isnull=True).exclude(
            account_id__in=TerminalTransfer.objects.filter(finished_at=None).values('account_id')).order_by('updated_at')
        launches=0
        for desired in query:
            account_id=desired.account_id
            row=AccountProcess.objects.filter(pk=account_id).first()
            # Older supervisors permanently blocked a timed-out terminal update.
            # Requeue only known connection/startup failures for unchanged active
            # intent. This proves identity, OS locks and broker effects again;
            # it does not adopt the old PID or clear an execution halt blindly.
            if (row and row.state=='BLOCKED' and row.code in TERMINAL_RETRY_CODES
                    and row.revision==desired.revision
                    and desired.desired==('close_only' if row.mode=='close_all' else 'running')):
                row.state='RECOVER_WAIT';row.code='WAITING_FOR_BROKER_RECOVERY'
                row.next_recovery_at=now+timedelta(seconds=60)
                row.save();account_auto_recovery.event(row,row.code)
            if account_id in self.recovery_jobs:
                if not self.recovery_jobs[account_id].done():continue
                if not self._finish_recovery(row,desired,host):continue
            if account_id in self.children:
                if desired.desired!=('close_only' if row.mode=='close_all' else 'running') or desired.revision!=row.revision:
                    AccountLease.objects.filter(account_id=account_id).update(expires_at=now)
                    row.state='STOPPING';row.code='WAITING_FOR_WORKER_EXIT';row.save()
                continue
            if (row and desired.desired=='running' and desired.revision>row.revision
                    and RuntimeControlEvent.objects.filter(account_id=account_id,revision=desired.revision,action='resume').exists()):
                # A card resume is a request for proof, never a direct relaunch.
                # Owned children have exited above; foreign/unknown writers are
                # excluded by the account and terminal locks in reconciliation.
                row.state='RECOVER_WAIT';row.code='WAITING_FOR_READ_ONLY_RECOVERY'
                row.revision=desired.revision;row.mode='runtime';row.recovery_attempts=0
                row.next_recovery_at=now;row.save();account_auto_recovery.event(row,row.code)
            if row and row.state in ('STARTING','RUNNING','STOPPING','UNKNOWN','ORPHANED','RECOVERING'):
                # Never adopt or kill a saved PID. After host/supervisor loss,
                # only a separate read-only process taking both OS locks can
                # prove the old writer is gone and its broker effects resolved.
                row.state='ORPHANED';row.code='PREVIOUS_PROCESS_RECONCILIATION_REQUIRED'
                eligible=(row.revision==desired.revision and row.recovery_attempts<3 and
                    desired.desired==('close_only' if row.mode=='close_all' else 'running'))
                if eligible and not row.next_recovery_at:
                    row.next_recovery_at=now+timedelta(seconds=15*(2**row.recovery_attempts))
                    account_auto_recovery.event(row,'HOST_LOSS_READ_ONLY_CHECK_SCHEDULED')
                if eligible and row.next_recovery_at<=now:
                    row.state='RECOVER_WAIT';row.code='HOST_LOSS_READ_ONLY_CHECK_DUE'
                row.save()
                if row.state!='RECOVER_WAIT':continue
            recovering=bool(row and row.state=='RECOVER_WAIT' and desired.revision==row.revision)
            close_only=desired.desired=='close_only'
            if desired.desired not in ('running','close_only'):
                if recovering:
                    row.state='EXITED';row.code='RECOVERY_CANCELLED_BY_STOP';row.save()
                continue
            if recovering:
                if not row.next_recovery_at:continue
                if row.next_recovery_at>now:
                    # A successful, independent observation can wake a broker
                    # wait early. A real outage retains a paced recovery probe.
                    # prepared() still fences an unexpired lease and reconcile()
                    # still checks the exact terminal and all outstanding effects.
                    if row.code not in {'WAITING_FOR_MT5_OBSERVATION','WAITING_FOR_BROKER_RECOVERY'}:
                        continue
                    from .models import AccountWorker
                    since = (now-timedelta(seconds=30) if row.code=='WAITING_FOR_MT5_OBSERVATION'
                             else row.observed_at)
                    if not AccountWorker.objects.filter(pk=account_id, slot__host=host,
                            enabled=True, state='observing', code='READ_ONLY_READY',
                            last_success_at__gt=since,
                            last_success_at__lte=now).exists():
                        continue
                    row.next_recovery_at = now
                # Bound both active work and queued jobs; another account keeps
                # its observation/lease checks while broker IPC waits here.
                if len(self.recovery_jobs)>=max(1,host.concurrency):continue
                try:
                    path,secret=self.prepared(account_id,host,now,close_only=close_only,for_recovery=True)
                except ValidationError as error:
                    row.code=error.messages[0][:64]
                    if row.code=='ACCOUNT_CONFIG_CHECK_TIMEOUT':
                        row.next_recovery_at=now+timedelta(seconds=60)
                    elif row.code not in {'ACCOUNT_LEASE_BUSY','HOST_HEARTBEAT_STALE','BROKER_OBSERVATION_STALE'}:
                        row.state='BLOCKED';account_auto_recovery.event(row,row.code)
                    row.save();continue
                transport_wait=row.code in {'WAITING_FOR_GATEWAY_RECOVERY','WAITING_FOR_BROKER_RECOVERY',
                    'WAITING_FOR_MT5_OBSERVATION','WAITING_FOR_LEASE_RECOVERY','ACCOUNT_CONFIG_CHECK_TIMEOUT'}
                row.state='RECOVERING'
                if not transport_wait:row.recovery_attempts+=1
                row.code='READ_ONLY_RECOVERY_STARTED';row.save()
                account_auto_recovery.event(row,row.code)
                try:self._submit_recovery(host,row,path,secret)
                except RuntimeError:
                    row.state='BLOCKED';row.code='RECOVERY_SCHEDULER_UNAVAILABLE'
                    row.save();account_auto_recovery.event(row,row.code);continue
                if not self.recovery_jobs[account_id].done():continue
                if not self._finish_recovery(row,desired,host):continue
            if row and desired.revision<=row.revision and row.state!='WAITING':continue
            # Host capacity bounds resident account workers. Concurrency limits
            # each startup wave so a busy account cannot keep later accounts waiting forever.
            if len(self.children)>=host.capacity or launches>=host.concurrency:continue
            # Record a launch intent BEFORE Popen. Any supervisor loss between
            # this write and observing exit becomes an orphan, not a duplicate.
            row,_=AccountProcess.objects.update_or_create(account_id=account_id,defaults=dict(
                host=host,supervisor=self.identity,revision=desired.revision,pid=None,exit_code=None,
                state='STARTING',code='VALIDATING_LAUNCH',next_recovery_at=None,
                mode='close_all' if close_only else 'runtime',
                recovery_attempts=row.recovery_attempts if row and row.revision==desired.revision else 0))
            try:
                path,secret=self.prepared(account_id,host,now,close_only=close_only)
                launches+=1
                if close_only:
                    from .close_all import validate_command
                    validate_command(account_id,desired.close_command_id,timezone.now())
                    process=self.close_launcher(path,secret,desired.close_command_id)
                else:process=self.launcher(path,secret)
                self.children[account_id]=process
                row.pid=process.pid;row.code='PROCESS_STARTED_READINESS_SEPARATE'
            except ValidationError as error:
                row.code=error.messages[0][:64]
                # These checks happen before Popen: retrying cannot duplicate an
                # order. Unknown process exits and binding changes never use it.
                row.state='WAITING' if row.code in {'ACCOUNT_LEASE_BUSY','HOST_HEARTBEAT_STALE',
                    'BROKER_OBSERVATION_STALE'} else 'BLOCKED'
                if row.code=='ACCOUNT_CONFIG_CHECK_TIMEOUT':
                    row.state='RECOVER_WAIT';row.next_recovery_at=now+timedelta(seconds=60)
            except Exception:
                row.state='BLOCKED';row.code='ACCOUNT_PROCESS_LAUNCH_FAILED'
            row.save()
        return dict(status='SUPERVISOR_OBSERVED',active=len(self.children),broker_readiness_claimed=False)

    def fence_owned(self):
        """Graceful supervisor exit: revoke new grants, never kill or liquidate."""
        AccountLease.objects.filter(account_id__in=self.children,account__accountworker__slot__host_id=self.host_id).update(expires_at=timezone.now())
        for future in self.recovery_jobs.values():future.cancel()
        if self.owns_recovery_executor:
            self.recovery_executor.shutdown(wait=False,cancel_futures=True)
