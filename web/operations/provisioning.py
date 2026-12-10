"""Local node terminal preparation. No login, terminal launch or order capability."""
import hashlib
import os
import re
from pathlib import Path
import stat
import uuid
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from .models import (WorkerHost, TerminalSlot, AccountWorker, BrokerTerminalTemplate,
                     TerminalPreparation, PreparationEvent)
from .services import _root
from .capacity import FULL as FULL_HOST

SHARED_BASE = '*'


def check_registration_capacity(broker):
    """A configured but full fleet cannot accept a new terminal. Reserve rechecks under the host lock."""
    from .capacity import occupied
    templates = BrokerTerminalTemplate.objects.filter(broker__in=(broker.casefold(), SHARED_BASE),
        actor__is_active=True, actor__is_superuser=True)
    hosts = WorkerHost.objects.filter(enabled=True, mode='mt5_readonly', pk__in=templates.values('host_id'))
    if hosts.exists() and not any(occupied(host) < host.capacity for host in hosts):
        raise ValidationError(FULL_HOST)


def directory_server(account):
    from trading.models import BrokerServer
    broker=account.broker.strip().casefold()
    server=account.server.strip().casefold()
    if BrokerServer.objects.filter(broker__iexact=broker,server__iexact=server,
                                   environment=account.environment,active=True).exists():
        return True
    # Only MT5 directory identifiers are eligible for automatic cross-broker use.
    # Broker-selected IP addresses, paths and network endpoints require owner review.
    return bool(re.fullmatch(r'[a-z][a-z0-9 _-]{1,119}',server,re.ASCII))


MAX_BINARY = 256 * 1024 * 1024


def storage():
    return Path(settings.PROVISIONING_ROOT)


def safe_path(path):
    path = Path(path)
    if not path.is_absolute() or '..' in path.parts or str(path).startswith(('\\\\', '//')):
        raise ValidationError('Use an absolute local path without traversal')
    # Reject junctions as well as symlinks, including in ancestors. The node's
    # private storage ACL must also exclude untrusted filesystem writers.
    for part in [path, *path.parents]:
        if part.exists() or part.is_symlink():
            info = part.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                raise ValidationError('Linked or redirected paths are not allowed')
    return path


def digest(path):
    path = safe_path(path)
    size = path.stat().st_size
    if not path.is_file() or not 64 <= size <= MAX_BINARY:
        raise ValidationError('Terminal executable must be 64 bytes to 256 MiB')
    result = hashlib.sha256()
    count = 0
    with path.open('rb') as stream:
        if stream.read(2) != b'MZ':
            raise ValidationError('Expected a Windows terminal executable')
        stream.seek(0)
        while chunk := stream.read(1024 * 1024):
            count += len(chunk)
            if count > MAX_BINARY:
                raise ValidationError('Terminal executable exceeds the size limit')
            result.update(chunk)
    if count != size:
        raise ValidationError('Executable changed during inspection; retry')
    return result.hexdigest(), size


def copy_verified(source, target, expected):
    """Publish once; never replace another installation or copy profile files."""
    source, target = safe_path(source), safe_path(target)
    if target.exists():
        if digest(target) != expected:
            raise ValidationError('Existing executable differs; no files overwritten')
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    safe_path(target.parent)
    temporary = target.parent / ('.prepare-'+str(uuid.uuid4()))
    # An interrupted copy leaves only a private staging file. A retry creates a
    # new staging file; abandoned files are never interpreted as installations.
    try:
        with source.open('rb') as src, temporary.open('xb') as dst:
            count = 0
            while chunk := src.read(1024 * 1024):
                count += len(chunk)
                if count > MAX_BINARY:
                    raise ValidationError('Terminal executable exceeds the size limit')
                dst.write(chunk)
            dst.flush()
            os.fsync(dst.fileno())
        if digest(temporary) != expected:
            raise ValidationError('Executable changed; preparation withheld')
        # Hard-link creation fails if the destination already exists. This publishes
        # verified bytes atomically without overwriting another installation.
        os.link(temporary, target)
    finally:
        # Remove only this invocation's staging file, never a terminal/profile.
        temporary.unlink(missing_ok=True)


def broker_directory(source_exe):
    # The stock installer carries MetaQuotes' generic discovery list. A verified
    # installation also has its broker-resolved directory under its own profile.
    configured=Path(source_exe).parent
    appdata=os.environ.get('APPDATA')
    if appdata:
        root=Path(appdata)/'MetaQuotes'/'Terminal'
        for origin in root.glob('*/origin.txt'):
            try:
                if origin.stat().st_size>4096:continue
                source=origin.read_text(encoding='utf-16').strip().rstrip('\0')
                directory=safe_path(origin.parent/'config'/'servers.dat')
                if Path(source)==configured and directory.is_file():
                    return directory
            except (OSError,UnicodeError):
                continue
    return safe_path(configured/'config'/'servers.dat')


def seed_server_directory(source_exe, target_exe, *, imported=False):
    """Carry the broker server directory only; never transfer account databases or profiles."""
    source=broker_directory(source_exe) if imported else safe_path(Path(source_exe).parent/'Config'/'servers.dat')
    target=safe_path(Path(target_exe).parent/'Config'/'servers.dat')
    if not source.is_file() or target.exists() and not imported:
        return
    if source.stat().st_size>16*1024*1024:
        raise ValidationError('Broker server directory exceeds the allowed size')
    target.parent.mkdir(parents=True,exist_ok=True)
    tmp=target.parent/(str(uuid.uuid4())+'.tmp')
    try:
        with source.open('rb') as inp,tmp.open('xb') as out:
            data=inp.read(16*1024*1024+1)
            if len(data)>16*1024*1024:raise ValidationError('Broker server directory exceeds the allowed size')
            out.write(data)
        if imported:
            os.replace(tmp,target)
        else:
            try:os.link(tmp,target)
            except FileExistsError:pass
    finally:
        tmp.unlink(missing_ok=True)


def template_path(template):
    return storage() / 'templates' / str(template.pk) / 'terminal64.exe'


def account_path(host_id, account_id):
    from worker_gateway.models import HostConnection
    if HostConnection.objects.filter(host_id=host_id).exists():
        from pathlib import PureWindowsPath
        return PureWindowsPath(r'C:\ProgramData\TradeHum\terminals') / uuid.UUID(str(account_id)).hex / 'terminal64.exe'
    prior=storage()/'accounts'/str(host_id)/str(account_id)/'terminal64.exe'
    if prior.exists():
        return prior
    return storage()/'a'/uuid.UUID(str(account_id)).hex/'terminal64.exe'


@transaction.atomic
def adopt_existing(actor, account_id, template_id, *, source='cli'):
    """Enroll an existing observer installation in place, without copying files."""
    _root(actor)
    if source not in ('cli','web'):raise ValidationError('Invalid request source')
    from .models import AccountLease, AccountRuntimeControl
    worker=AccountWorker.objects.select_for_update(of=('self',)).select_related('account__owner','slot__host').get(pk=account_id)
    account=worker.account
    template=BrokerTerminalTemplate.objects.get(pk=template_id)
    now=timezone.now()
    if not worker.slot_id:raise ValidationError('An assigned observer terminal is required')
    slot=TerminalSlot.objects.select_for_update().get(pk=worker.slot_id)
    if (worker.mode!='mt5_readonly' or not worker.enabled or not account.owner.is_active or account.environment not in ('demo','live')
        or not account.enrollment_fingerprint or not slot.enabled or not worker.slot.host.enabled
        or slot.host_id!=template.host_id or account.broker.casefold()!=template.broker
        or slot.fingerprint!=account.enrollment_fingerprint or slot.server!=account.server.casefold()):
        raise ValidationError('Active matching demo observer, identity and broker template required')
    # Never adopt while a process could be submitting an order or using this IPC binding.
    if (worker.lease_until and worker.lease_until>now or AccountLease.objects.filter(account=account,expires_at__gt=now).exists()
        or AccountRuntimeControl.objects.filter(account=account).exclude(desired='stopped').exists()):
        raise ValidationError('Account worker is busy; wait for the current check or stop its trading worker first')
    if digest(slot.terminal_path)!=(template.sha256,template.size):
        raise ValidationError('Assigned executable does not match the approved broker template')
    old=TerminalPreparation.objects.filter(account=account).first()
    if old and (old.template_id!=template.pk or old.slot_id!=slot.pk):
        raise ValidationError('Account already has a different terminal reservation')
    if old and old.code!='EXISTING_OBSERVER_PREPARED':
        raise ValidationError('Existing preparation cannot be converted in place')
    if not old:
        old=TerminalPreparation.objects.create(account=account,template=template,slot=slot,actor=actor,
            code='EXISTING_OBSERVER_PREPARED',detail='Existing observer retained; secure credentials and verification required')
        PreparationEvent.objects.create(preparation=old,actor=actor,code=old.code,source=source)
    return {'status':old.code,'account':str(account.pk),'terminal_path':slot.terminal_path,
            'terminal_started':False,'orders_sent':0}


@transaction.atomic
def import_template(actor, host_id, broker, executable):
    _root(actor)
    if not isinstance(broker, str) or not 1 <= len(broker.strip()) <= 80:
        raise ValidationError('Broker name required (up to 80 characters)')
    source = safe_path(executable)
    if source.name.casefold() != 'terminal64.exe':
        raise ValidationError('Select terminal64.exe from a trusted broker installation')
    expected = digest(source)
    host = WorkerHost.objects.select_for_update().get(pk=host_id)
    if host.mode != 'mt5_readonly' or not host.enabled:
        raise ValidationError('An enabled read-only host is required')
    template = BrokerTerminalTemplate.objects.filter(host=host, broker=broker.strip().casefold()).first()
    if template:
        if (template.sha256, template.size) != expected:
            raise ValidationError('Template already pinned to different bytes; review a version upgrade separately')
        copy_verified(source, template_path(template), expected)
        seed_server_directory(source,template_path(template),imported=True)
        return template
    template = BrokerTerminalTemplate(host=host, broker=broker.strip().casefold(),
                                      sha256=expected[0], size=expected[1], actor=actor)
    copy_verified(source, template_path(template), expected)
    seed_server_directory(source,template_path(template),imported=True)
    template.save()
    return template


@transaction.atomic
def reserve(actor, account_id, template_id):
    _root(actor)
    template = BrokerTerminalTemplate.objects.get(pk=template_id)
    host = WorkerHost.objects.select_for_update().get(pk=template.host_id)
    worker = AccountWorker.objects.select_for_update().select_related('account__owner').get(pk=account_id)
    account = worker.account
    if (not host.enabled or host.mode != 'mt5_readonly' or not worker.enabled or
        worker.mode != 'mt5_readonly' or not account.owner.is_active or
        account.environment not in ('demo','live') or not account.enrollment_fingerprint or
        (account.broker.casefold() != template.broker and not (template.broker==SHARED_BASE and directory_server(account)))):
        raise ValidationError('Active matching demo account, observer and host required')
    from .trial_release import require_available_for_setup
    require_available_for_setup(account_id)
    old = TerminalPreparation.objects.filter(account=account).first()
    if old:
        if old.template_id != template.pk:
            raise ValidationError('Account already reserved with another template')
        return old
    if worker.slot_id:
        raise ValidationError('Account already has a terminal; use verified replacement instead')
    from .capacity import consume
    consume(host, account)
    target = str(account_path(host.pk, account.pk)).casefold()
    if len(target) > 500:
        raise ValidationError('Prepared terminal path exceeds storage limit')
    slot = TerminalSlot.objects.create(host=host, name='account-'+str(account.pk),
        terminal_path=target, broker=account.broker.strip().casefold(),
        server=account.server.casefold(), fingerprint=account.enrollment_fingerprint, enabled=False)
    prepared = TerminalPreparation.objects.create(account=account, template=template, slot=slot, actor=actor)
    PreparationEvent.objects.create(preparation=prepared, actor=actor, code=prepared.code, source='system')
    return prepared


def prepare(actor, account_id, template_id, *, source='cli'):
    _root(actor)
    if source not in ('web', 'cli'):
        raise ValidationError('Invalid request source')
    reserved = reserve(actor, account_id, template_id)
    from worker_gateway.models import HostConnection
    if HostConnection.objects.filter(host_id=reserved.slot.host_id).exists():
        # The enrolled agent verifies the local publisher and pinned hash before launch.
        TerminalPreparation.objects.filter(pk=reserved.pk, code='PREPARATION_RESERVED').update(
            code='PREPARED_AWAITING_VERIFIED_LOGIN')
        reserved.refresh_from_db()
        return {'status':reserved.code, 'detail':'Terminal reserved on the assigned Windows machine.', 'orders_sent':0}
    # Reservation commits before copying. The row lock serializes retries, and
    # a crash after publication can recover by verifying the same pinned bytes.
    with transaction.atomic():
        item = TerminalPreparation.objects.select_for_update().select_related('template', 'slot').get(pk=reserved.pk)
        worker = AccountWorker.objects.select_for_update().get(pk=account_id)
        if worker.slot_id or item.slot.enabled:
            raise ValidationError('Terminal is already bound; preparation cannot modify it')
        expected = (item.template.sha256, item.template.size)
        target = account_path(item.slot.host_id, item.account_id)
        detail = ''
        try:
            if str(target).casefold() != item.slot.terminal_path:
                raise ValidationError('Storage location changed; review the existing reservation')
            copy_verified(template_path(item.template), target, expected)
            seed_server_directory(template_path(item.template),target)
            code = 'PREPARED_AWAITING_VERIFIED_LOGIN'
        except (OSError, ValidationError) as exc:
            # Persist a sanitized failure, keep capacity reserved and never
            # enable this slot. Other account observers are unaffected.
            code = 'PREPARATION_FAILED_RETRYABLE'
            # Our validation messages are fixed text; raw OS exceptions can
            # contain private paths. Keep actionable causes without that data.
            detail = (' '.join(exc.messages) if isinstance(exc, ValidationError) else
                      'Required local file is missing' if isinstance(exc, FileNotFoundError) else
                      'File operation failed; check disk space, permissions and file locks')
        item.attempts += 1
        item.code = code
        item.detail = detail
        item.next_attempt_at = (timezone.now()+timedelta(seconds=min(300, 5*2**min(item.attempts, 6)))
                                if code == 'PREPARATION_FAILED_RETRYABLE' else None)
        item.save()
        PreparationEvent.objects.create(preparation=item, actor=actor, code=code, detail=detail, source=source)
    return {'account':str(item.pk), 'status':code, 'terminal_path':str(target),
            'detail':detail, 'orders_sent':0, 'terminal_started':False, 'slot_enabled':False}


def prepare_next(actor, host_id, *, source='cli'):
    """One queued account per invocation; no unbounded installation fan-out."""
    _root(actor)
    templates = BrokerTerminalTemplate.objects.filter(host_id=host_id).order_by('created_at')
    # Prefer explicit installations before the host-wide fallback.
    for template in sorted(templates,key=lambda t:t.broker==SHARED_BASE):
        workers = AccountWorker.objects.filter(enabled=True, slot__isnull=True, mode='mt5_readonly',
            account__owner__is_active=True, account__environment__in=('live','demo')
        ).filter(Q(account__terminalpreparation__isnull=True) | Q(account__terminalpreparation__template=template)
        ).filter(Q(account__terminalpreparation__next_attempt_at__isnull=True) |
                 Q(account__terminalpreparation__next_attempt_at__lte=timezone.now())
        ).exclude(account__terminalpreparation__code='PREPARED_AWAITING_VERIFIED_LOGIN').order_by('created_at')
        # The durable dispatcher owns preparation until it has bound the credentials to this host.
        workers = workers.exclude(account__pendingaccountsetup__isnull=False).exclude(account__packageaccountchoice__hosting_retained=False)
        if template.broker!=SHARED_BASE:
            workers=workers.filter(account__broker__iexact=template.broker)
        for worker in workers.select_related('account'):
            if template.broker==SHARED_BASE and not directory_server(worker.account):continue
            from .capacity import fits
            if not fits(template.host, worker.account):continue
            return prepare(actor, worker.pk, template.pk, source=source)
    return {'status':'NO_PENDING_PREPARATION', 'orders_sent':0}
