"""Short-lived read-only broker checks for retiring stopped, managed terminals."""
import base64
from datetime import timedelta
import os
import subprocess
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from trading.models import TradingAccount
from worker_gateway.models import HostConnection
from . import models as op
from .provisioning import account_path, safe_path, template_path
from .terminal_activation import accepts_vendor_update
from .terminal_process import stop_terminal

CHECK = 'ACCOUNT_DELETION_CHECK'
BUSY = 'Deletion is already in progress for this account.'
BLOCKED = 'TradeHum could not verify open positions and pending orders. Check the MT5 connection before deleting this account.'


def pending():
    return op.AccountConfiguration.objects.filter(code=CHECK, check_until__gt=timezone.now())


def require_not_deleting(account_id):
    if pending().filter(account_id=account_id).exists():
        raise ValidationError(BUSY)


def physical_load(host):
    # Bookings remain owned by their subscribers. A parked terminal can use
    # idle physical capacity for one check, but cannot be counted twice.
    checks = pending().filter(account__terminalpreparation__slot__host=host,
                              account__terminalpreparation__slot__parked__isnull=False)
    return host.used_slots() + checks.count()


def job_for(row, prep):
    account = row.account
    if (not row.enabled or not row.verified_at or not account.identity_fingerprint
            or row.host_id != prep.slot.host_id or row.host_id != prep.template.host_id or row.pk != prep.pk
            or prep.slot.fingerprint != account.identity_fingerprint
            or prep.code == 'EXISTING_OBSERVER_PREPARED'):
        raise ValidationError(BLOCKED)
    return dict(account=str(row.pk), host=str(row.host_id), version=str(row.version),
                terminal_path=prep.slot.terminal_path, sha256=prep.template.sha256,
                broker=account.broker, server=account.server, environment=account.environment)


def remote_probe(host, worker_id, account_id, data, now):
    from uuid import UUID
    from worker_gateway.models import HostCheck
    from worker_gateway.security import Rejected
    from .remote_hosts import identity_proof, open_remote
    try:
        key = UUID(data['job'])
    except (KeyError, AttributeError, TypeError, ValueError):
        raise Rejected('INVALID_CHECK', 400) from None
    job = HostCheck.objects.select_for_update().filter(pk=key,worker_id=worker_id,config__in=pending(),
        config__account_id=account_id,action='delete_check',expires_at__gt=now,result__isnull=True).first()
    if not job or job.config.check_token != job.token or job.config.state != 'APPROVED':
        raise Rejected('STALE_CHECK',409)
    row = op.BrokerEnrollment.objects.filter(pk=account_id,host=host,version=job.config.enrollment_version).first()
    if not row:
        raise Rejected('STALE_CHECK',409)
    if data['action'] == 'claim_delete_check' and not job.claimed:
        prep = row.account.terminalpreparation
        payload = job_for(row, prep)
        credentials = open_remote(row)
        identity, proof = identity_proof(row, credentials)
        job.claimed = True
        job.save(update_fields=['claimed'])
        return dict(**payload, credentials=credentials, key=identity, fingerprint=proof,
                    parked=hasattr(prep.slot,'parked'), accept_vendor_update=accepts_vendor_update(account_id))
    if data['action'] != 'delete_check_result' or not job.claimed or not isinstance(data.get('result'),dict):
        raise Rejected('INVALID_CHECK', 409)
    result = data['result']
    # Never persist credentials or diagnostic output from a host.
    job.result = {'status':'CHECK_FAILED'}
    if result.get('status') == 'BROKER_LOGIN_REJECTED':
        job.result = {'status':'BROKER_LOGIN_REJECTED'}
    snapshot = result.get('snapshot')
    if (result.get('status') in ('LIVE_LOGIN_VERIFIED','DEMO_LOGIN_VERIFIED')
            and type(result.get('orders_sent')) is int and result['orders_sent'] == 0
            and isinstance(snapshot,dict) and all(type(snapshot.get(k)) is int for k in ('positions','pending'))):
        job.result = dict(status=result['status'], orders_sent=0, snapshot={k:snapshot[k] for k in ('positions','pending')})
    job.save(update_fields=['result'])
    return {'status':'RECORDED'}


@transaction.atomic
def begin(account_id, config_id):
    account = TradingAccount.objects.select_for_update().get(pk=account_id)
    cfg = op.AccountConfiguration.objects.select_for_update().get(pk=config_id, account=account, state='APPROVED')
    worker = op.AccountWorker.objects.select_for_update().get(pk=account_id)
    row = op.BrokerEnrollment.objects.select_for_update().get(pk=account_id)
    host = op.WorkerHost.objects.select_for_update().get(pk=row.host_id)
    prep = op.TerminalPreparation.objects.select_related('slot','template').get(pk=account_id)
    now = timezone.now()
    if (not host.enabled or worker.slot_id != prep.slot_id or cfg.enrollment_version != row.version
            or account.environment not in ('demo','live') or worker.mode != 'mt5_readonly'
            or not prep.template.actor.is_active or not prep.template.actor.is_superuser):
        raise ValidationError(BLOCKED)
    require_not_deleting(account_id)
    if (op.AccountRuntimeControl.objects.filter(pk=account_id).exclude(desired='stopped').exists()
            or op.AccountLease.objects.filter(pk=account_id,expires_at__gt=now).exists()
            or op.AccountProcess.objects.filter(pk=account_id).exclude(
                state__in=['BLOCKED','EXITED','RECONCILED','WAITING','RECOVER_WAIT']).exists()
            or op.AccountConfiguration.objects.filter(account_id=account_id,check_until__gt=now).exists()
            or op.TerminalTransfer.objects.filter(account_id=account_id,finished_at=None).exists()
            or (row.lease_until and row.lease_until > now)
            or (worker.lease_until and worker.lease_until > now)):
        raise ValidationError('Disable automation and wait for this account’s checks and workers to finish.')
    parked = hasattr(prep.slot, 'parked')
    if parked and physical_load(host) >= host.capacity:
        raise ValidationError('The broker check is busy. Wait for another check or terminal to finish, then retry deletion.')
    job = job_for(row, prep)
    remote = HostConnection.objects.filter(host=host).exists()
    if not remote:
        if os.name != 'nt' or host.name != settings.LOCAL_MT5_NODE:
            raise ValidationError('The Windows worker is unavailable for the deletion check.')
        target = safe_path(account_path(host.pk, account_id))
        if target != safe_path(prep.slot.terminal_path):
            raise ValidationError(BLOCKED)
        from .account_configuration import runtime_root
        workspace = safe_path(runtime_root() / 'workspaces')
        safe_path(workspace / str(account_id) / 'session.lock')
        job.update(deletion_workspace=str(workspace),protected_secret=base64.b64encode(bytes(row.protected_secret)).decode(),
                   fingerprint=account.identity_fingerprint)
        if accepts_vendor_update(account_id):
            job['update_reference'] = str(template_path(prep.template))
    elif not op.WorkerHost.objects.filter(pk=host.pk,hostconnection__worker__active=True,
            heartbeat_at__gte=now-timedelta(seconds=90)).exists():
        raise ValidationError('The Windows worker is offline. Reconnect it before retrying deletion.')
    token = uuid4()
    deadline = now + timedelta(seconds=155)
    op.AccountConfiguration.objects.filter(pk=cfg.pk).update(code=CHECK,check_token=token,check_until=deadline)
    op.AccountWorker.objects.filter(pk=account_id).update(token=token,lease_until=deadline)
    return cfg, token, job, parked, remote


@transaction.atomic
def release(cfg, token):
    op.AccountWorker.objects.filter(pk=cfg.account_id,token=token).update(token=None,lease_until=None)
    op.AccountConfiguration.objects.filter(pk=cfg.pk,check_token=token).update(
        code=cfg.code if cfg.code != CHECK else 'ACCOUNT_CHECK_EXPIRED',check_token=None,check_until=None)


def check_and_remove(actor, account, cfg, label):
    from .enrollment import run_connection
    from .remote_runtime import check
    from trading.account_removal import _remove
    original, token, job, parked, remote = begin(account.pk, cfg.pk)
    finished = False
    try:
        if remote:
            try:
                result = check('delete_check', original.manifest)
            except ValidationError as exc:
                raise ValidationError('The Windows worker did not complete the deletion check. Check its connection and try again.') from exc
        else:
            try:
                result = run_connection(job)
            finally:
                if parked:
                    stop_terminal(safe_path(job['terminal_path']))
        expected = 'LIVE_LOGIN_VERIFIED' if account.environment == 'live' else 'DEMO_LOGIN_VERIFIED'
        if isinstance(result, dict) and result.get('status') == 'BROKER_LOGIN_REJECTED':
            raise ValidationError('MT5 rejected the saved login. Update the account connection before retrying deletion.')
        if (not isinstance(result, dict) or result.get('status') != expected
                or type(result.get('orders_sent')) is not int or result['orders_sent'] != 0
                or not isinstance(result.get('snapshot'), dict)):
            raise ValidationError(BLOCKED)
        counts = [result['snapshot'].get(key) for key in ('positions','pending')]
        if any(type(n) is not int or n < 0 for n in counts):
            raise ValidationError(BLOCKED)
        if any(counts):
            raise ValidationError(f'Open positions: {counts[0]}. Pending orders: {counts[1]}. '
                                  'Deletion requires both counts to be zero.')
        with transaction.atomic():
            TradingAccount.objects.select_for_update().get(pk=account.pk)
            if (not pending().select_for_update().filter(pk=cfg.pk,check_token=token,state='APPROVED',
                    enrollment_version=original.enrollment_version).exists()
                    or not op.AccountWorker.objects.select_for_update().filter(pk=account.pk,token=token,
                        slot__terminal_path=job['terminal_path'],slot__host_id=job['host']).exists()
                    or not op.BrokerEnrollment.objects.select_for_update().filter(pk=account.pk,
                        version=original.enrollment_version,enabled=True).exists()):
                raise ValidationError('The account changed or the deletion check expired. Please check the account again.')
            release(original, token)
            cleanup = _remove(actor, account.pk, label, verified_config=cfg.pk)
        finished = True
        return cleanup
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValidationError(BLOCKED) from exc
    finally:
        if not finished:
            release(original, token)
