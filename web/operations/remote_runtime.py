"""Account-specific read-only RPC and delivery of already-approved runtime intent."""
from datetime import timedelta
from pathlib import PureWindowsPath
import time
from django.core.exceptions import ValidationError
from django.utils import timezone
from worker_gateway.models import HostCheck, HostConnection, Credential
from worker_gateway.security import Rejected, cipher
from .models import AccountConfiguration, AccountExecutionApproval, AccountRuntimeControl
from .remote_hosts import identity_proof, open_remote

WORKSPACE = r'C:\ProgramData\TradeHum\worker\workspaces'


def connection(account_id):
    return HostConnection.objects.filter(host__brokerenrollment__account_id=account_id).first()


def check(action, manifest):
    config = AccountConfiguration.objects.get(account_id=manifest['binding']['account_id'],
                                              check_token__isnull=False, manifest=manifest)
    host = connection(config.account_id)
    if not host or not host.worker_id or action not in ('prepare','reconcile','activate'):
        raise ValidationError('ACCOUNT_REMOTE_HOST_UNAVAILABLE')
    job = HostCheck.objects.create(config=config, token=config.check_token, worker_id=host.worker_id,
                                  action=action, expires_at=config.check_until)
    try:
        deadline = time.monotonic() + max(0, (config.check_until-timezone.now()).total_seconds()-2)
        while time.monotonic() < deadline:
            job.refresh_from_db(fields=['result'])
            if job.result is not None:
                return job.result
            time.sleep(.25)
        raise ValidationError('ACCOUNT_REMOTE_CHECK_TIMEOUT')
    finally:
        job.delete()


def local_ledger_secret(account_id):
    import hashlib
    import hmac
    from django.conf import settings
    return hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),str(account_id).encode(),hashlib.sha256).hexdigest()


def payload(row, worker_id, config):
    from .account_configuration import digest
    from .account_credentials import SCOPES
    manifest = config.manifest
    key = Credential.objects.filter(pk=manifest['key_id'],worker__accounts=row.account,
        worker__host_agent_id=worker_id, worker__active=True,active=True,expires_at__gt=timezone.now(),
        scopes=sorted(SCOPES)).first()
    if (not key or key.worker.accounts.count()!=1 or config.digest!=digest(manifest)
            or config.enrollment_version!=row.version or not row.verified_at
            or manifest['binding']['account_id']!=str(row.pk)
            or manifest['binding']['identity_fingerprint']!=row.account.identity_fingerprint
            or PureWindowsPath(manifest['binding']['terminal_path'])!=PureWindowsPath(row.account.terminalpreparation.slot.terminal_path)
            or PureWindowsPath(manifest['workspace'])!=PureWindowsPath(WORKSPACE)):
        raise Rejected('ASSIGNMENT_CHANGED',409)
    identity,proof=identity_proof(row,open_remote(row))
    from .terminal_activation import accepts_vendor_update
    return {'manifest':manifest,'sha256':row.account.terminalpreparation.template.sha256,
            'accept_vendor_update':accepts_vendor_update(row.pk),
            'secrets':{'identity':identity,'identity_proof':proof,
                       **({'ledger_secret':local_ledger_secret(row.pk)} if row.local_ledger_origin else {}),
                       'transport':cipher().decrypt(key.encrypted_secret.encode()).decode()}}


def terminal_activation(row):
    return {'account':str(row.pk),'host':str(row.host_id),'version':str(row.version),
            'broker':row.account.broker,'server':row.account.server,'environment':row.account.environment,
            'existing_observer':False,'credentials':open_remote(row)}


def _renewed_launch(config, launch_digest, worker, now):
    """A renewal keeps the original preparation. A new approval must not inherit its status."""
    from .account_configuration import digest
    from .native_authorization import digest as valid_digest

    if (config.code not in {'ACCOUNT_PERMISSION_RENEWED', 'ACTIVE_POLICY_RENEWED', 'WORKER_KEY_ROLLED_OVER'}
            or not valid_digest(launch_digest) or not config.prepared_at):
        return False
    original = AccountConfiguration.objects.filter(
        account_id=config.account_id, digest=launch_digest, state='SUPERSEDED',
        enrollment_version=config.enrollment_version, actor_id=config.actor_id,
        account_key=config.account_key, prepared_at=config.prepared_at,
        renewal_preset_id=config.renewal_preset_id, renewal_policy_digest=config.renewal_policy_digest,
    ).values_list('manifest', flat=True).first()
    if not isinstance(original, dict) or digest(original) != launch_digest:
        return False
    # A long-running process can span several renewals and automatic key handovers.
    # Reconstruct the only allowed successor, preserving every other field exactly.
    current = config.manifest
    if (not isinstance(current, dict) or digest(current) != config.digest
            or digest(dict(original, expires_at=current.get('expires_at'), key_id=current.get('key_id'))) != config.digest):
        return False
    try:
        keys = Credential.objects.filter(worker_id=worker)
        if original['key_id'] != current['key_id'] and not keys.filter(pk=original['key_id']).exists():
            return False
        return keys.filter(pk=current['key_id'], active=True, expires_at__gt=now).exists()
    except (KeyError, ValidationError):
        return False


def record_runtime(account_id, host_agent, revision, evidence, now, *, renewed=None, launch_digest=None):
    """Display only a current runtime lease's signed, account-scoped observation."""
    from worker_gateway.models import Worker
    from .models import AccountLease
    from .runtime_observation import valid
    if not valid(evidence, account_id, now) or set(evidence) != {'account_id','epoch','state','heartbeat_at'}:
        return
    scoped = Worker.objects.filter(active=True, host_agent_id=host_agent, accounts=account_id)
    lease = AccountLease.objects.filter(pk=account_id, worker__in=scoped.values('pk'),
        epoch=evidence['epoch'], purpose='runtime', expires_at__gt=now)
    snapshot = lease.values_list('worker', 'remote_status').first()
    if not snapshot:
        return
    worker, previous = snapshot
    if valid(previous, account_id, now) and previous.get('revision') == revision:
        from datetime import datetime
        delta = datetime.fromisoformat(evidence['heartbeat_at']) - datetime.fromisoformat(previous['heartbeat_at'])
        if delta <= timedelta(0) or (previous['state'] == evidence['state'] and delta < timedelta(seconds=10)):
            return
    if renewed is not None and not _renewed_launch(renewed, launch_digest, worker, now):
        return
    lease.filter(worker=worker).update(remote_status=dict(evidence,revision=revision))


def work(row, worker_id, data):
    now=timezone.now()
    jobs=HostCheck.objects.filter(worker_id=worker_id,config__account=row.account,
        expires_at__gt=now,result__isnull=True,config__enrollment_version=row.version).exclude(action='delete_check')
    if data.get('action')=='result':
        from uuid import UUID
        try:
            job_id=UUID(data['job'])
        except (KeyError,ValueError,TypeError,AttributeError):
            raise Rejected('INVALID_CHECK',400) from None
        job=jobs.select_for_update().filter(pk=job_id,claimed=True).first()
        if not job or job.config.check_token!=job.token or not isinstance(data.get('result'),dict):
            raise Rejected('STALE_CHECK',409)
        job.result=data['result']
        job.save(update_fields=['result'])
        return {'status':'RECORDED'}
    job=jobs.select_for_update().filter(claimed=False).order_by('expires_at').first()
    if job and job.config.check_token==job.token:
        body=payload(row,worker_id,job.config)
        if job.action=='activate':
            approval=AccountExecutionApproval.objects.filter(account=row.account,slot=row.account.accountworker.slot,
                enabled=True,actor__is_active=True,actor__is_superuser=True,expires_at__gt=now,
                enrollment_version=row.version,manifest_digest=job.config.digest).exists()
            if not approval or job.config.state!='APPROVED':
                raise Rejected('ACCOUNT_EXECUTION_APPROVAL_REQUIRED',409)
            body['activation']=terminal_activation(row)
        job.claimed=True
        job.save(update_fields=['claimed'])
        return {'action':job.action,'job':str(job.pk),**body}
    control=AccountRuntimeControl.objects.filter(pk=row.pk).first()
    if control and control.desired in ('running','close_only'):
        approval=AccountExecutionApproval.objects.filter(account=row.account,slot=row.account.accountworker.slot,
            enabled=True,actor__is_active=True,actor__is_superuser=True,expires_at__gt=now,
            enrollment_version=row.version).first()
        if approval:
            config=AccountConfiguration.objects.filter(account=row.account,state='APPROVED',digest=approval.manifest_digest).first()
            if config:
                marker=f'{control.revision}:{config.digest}'
                if data.get('running')==marker:
                    if control.desired == 'running' and 'runtime' in data:
                        record_runtime(row.pk,worker_id,control.revision,data['runtime'],now)
                    return {'action':'continue','revision':marker}
                from .models import AccountLease
                if AccountLease.objects.filter(account=row.account,expires_at__gt=now).exists():
                    # Windows keeps its launch marker for the life of the process. Only
                    # display evidence can cross a renewal, never a command or lease.
                    running = data.get('running')
                    prefix = f'{control.revision}:'
                    if (control.desired == 'running' and 'runtime' in data and isinstance(running, str)
                            and running.startswith(prefix) and config.enrollment_version == row.version):
                        record_runtime(row.pk, worker_id, control.revision, data['runtime'], now,
                                       renewed=config, launch_digest=running[len(prefix):])
                    return {'action':'existing'}
                return {'action':'close-all' if control.desired=='close_only' else 'run',
                        'activation':terminal_activation(row),'account_key':approval.account_key,
                        'revision':marker,'close_command':str(control.close_command_id or ''),
                        **payload(row,worker_id,config)}
    return {'action':'idle'}
