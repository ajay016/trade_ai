"""Local Windows execution host: one supervised gateway and publisher for the assigned accounts."""
from datetime import timedelta
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import time
from contextlib import contextmanager
from threading import Event, Thread, RLock
from uuid import uuid4
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from worker_gateway.models import Credential
from worker_gateway.security import cipher
from . import gateway_tls
from .account_configuration import runtime_root
from .account_supervisor import Supervisor, host_lock, private_env
from .fleet_runtime import tick
from .models import AccountRuntimeControl, InterpretationBinding, WorkerHost
from .publisher_setup import prepare, reviewed_routes

_status_lock=RLock()


def state_file(host_id):
    return runtime_root()/('host-'+str(host_id)+'.json')


def observed(host_id):
    try:
        value=json.loads(state_file(host_id).read_text(encoding='utf8'))
        from datetime import datetime
        age=timezone.now()-datetime.fromisoformat(value['at'])
        return value if timedelta(0)<=age<timedelta(seconds=45) else {}
    except (ValueError,OSError,KeyError):
        return {}


def save_status(host_id,state,**details):
    with _status_lock:
        path=state_file(host_id)
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix('.'+uuid4().hex+'.tmp')
        tmp.write_text(json.dumps(dict(state=state,at=timezone.now().isoformat(),pid=os.getpid(),**details)),encoding='utf8')
        os.replace(tmp,path)


@contextmanager
def host_heartbeat(host_id):
    """A bounded broker recovery must not expire healthy peers' host freshness."""
    done=Event()
    def pulse():
        from django.db import connections
        try:
            while not done.wait(5):
                try:
                    WorkerHost.objects.filter(pk=host_id,enabled=True).update(heartbeat_at=timezone.now())
                    with _status_lock:
                        value=json.loads(state_file(host_id).read_text(encoding='utf8'))
                        state=value.pop('state');value.pop('at',None);value.pop('pid',None)
                        save_status(host_id,state,**value)
                except Exception:
                    # Unavailable storage/DB must expire normally, never invent health.
                    connections.close_all()
        finally:connections.close_all()
    thread=Thread(target=pulse,daemon=True,name='execution-host-heartbeat');thread.start()
    try:yield
    finally:done.set();thread.join(timeout=10)


def require_execution_services():
    from .execution_readiness import disabled_services
    if disabled_services():
        raise ValidationError('Trading activation is disabled by the platform.', code='execution_disabled')


def ensure_host(host,actor):
    require_execution_services()
    from worker_gateway.models import HostConnection
    if HostConnection.objects.filter(host=host).exists():
        from datetime import timedelta
        host.refresh_from_db(fields=['heartbeat_at'])
        if not host.heartbeat_at or host.heartbeat_at<timezone.now()-timedelta(seconds=90):
            raise ValidationError('The assigned Windows worker is offline.', code='execution_offline')
        return
    if settings.LOCAL_COMPOSE_CONTAINER:
        if host.name == settings.LOCAL_MT5_NODE and observed(host.pk).get('state') in ('STARTING', 'SERVING'):
            return
        raise ValidationError('The assigned Windows service is offline. Start it on the Windows computer.', code='execution_offline')
    # Startup owns renewal, including when the machine was off past expiry.
    gateway_tls.status(allow_expired=True)
    previous=observed(host.pk)
    if previous.get('state') in ('STARTING','SERVING'):
        return
    if os.name=='nt':
        schedule_recovery(host,actor,'Start')
        return
    # Concurrent starters converge through the host advisory lock in serve().
    with (runtime_root()/'managed-host.log').open('ab') as log:
        subprocess.Popen([sys.executable,str(settings.BASE_DIR/'manage.py'),'product_managed_host',
                          '--host',str(host.pk),'--owner',actor.username],cwd=settings.BASE_DIR.parent,
                         stdin=subprocess.DEVNULL,stdout=log,stderr=log,close_fds=True,
                         creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))


def active_controls(host):
    from django.db.models import Q
    # Windows central still publishes signals after its final local terminal moves.
    scope = Q(account__accountworker__slot__host=host)
    if host.name == settings.LOCAL_MT5_NODE:
        scope |= Q(account__accountworker__slot__host__enabled=True,
                   account__accountworker__slot__host__hostconnection__worker__active=True)
    return AccountRuntimeControl.objects.filter(scope).exclude(desired='stopped')


def recover_host(host, actor):
    """Only already-activated accounts may bring a stopped host back online."""
    if not host.enabled or host.name != settings.LOCAL_MT5_NODE:
        raise ValidationError('Select this machine’s enabled Windows host.')
    if not active_controls(host).exists():
        return 'ALL_ACCOUNTS_DISABLED'
    ensure_host(host,actor)
    return 'HOST_CHECK_COMPLETED'


def schedule_recovery(host, actor, action):
    from .services import _root
    _root(actor)
    if os.name!='nt' or host.name!=settings.LOCAL_MT5_NODE or action not in ('Install','Start','Disable','Status'):
        raise ValidationError('Select this local Windows host.')
    command=['powershell.exe','-NoProfile','-NonInteractive','-File',
              str(settings.BASE_DIR/'scripts'/'product_host_recovery.ps1'),
              '-Action',action,'-Node',str(host.pk),'-OwnerId',str(actor.pk)]
    result=subprocess.run(command,capture_output=True,text=True,timeout=40,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:
        raise ValidationError('Windows could not update the recovery task for this signed-in service user.')
    return result.stdout.strip()


def publisher(actor):
    report=prepare(actor)
    key=Credential.objects.select_related('worker').get(pk=report['key_id'])
    pairs=report['routes']
    path=runtime_root()/('routes-'+str(key.pk)+'.json')
    path.write_text(json.dumps(dict(pairs)),encoding='utf8')
    path.with_suffix('.reload').unlink(missing_ok=True)
    env=private_env()
    env['PRODUCT_PUBLISHER_HMAC_SECRET']=cipher().decrypt(key.encrypted_secret.encode()).decode()
    origin=gateway_tls.status()['origin']
    root=settings.BASE_DIR.parent
    args=[str(root/'venv/Scripts/python.exe'),'-m','trading_app.services.p2_product_collector','run',
          '--key-id',str(key.pk),'--origin',origin,'--routes',str(path)]
    with (runtime_root()/'publisher.log').open('ab') as log:
        process=subprocess.Popen(args,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    return process,path,pairs,key.expires_at


def request_publisher_reload(source_path,previous,expires_at):
    mapping,_,_,_=reviewed_routes()
    if mapping!=previous or timezone.now()+timedelta(hours=1)>=expires_at:
        source_path.with_suffix('.reload').touch()



def serve(host_id, actor):
    host=WorkerHost.objects.get(pk=host_id, enabled=True)
    supervisor=Supervisor(str(host.pk),runtime_root()/'configs')
    gateway=source=None
    with host_lock(host.pk) as acquired:
        if not acquired:
            return
        with host_heartbeat(host.pk), paid_activation_checks(host):
            _serve_locked(host,actor,supervisor)


@contextmanager
def paid_activation_checks(host):
    """A slow MT5 permission check must not stall supervision of other accounts."""
    from django.db import close_old_connections, connections
    from .terminal_cleanup import process_cleanup

    if host.name != settings.LOCAL_MT5_NODE:
        yield
        return
    stopped = Event()

    def check():
        try:
            while not stopped.is_set():
                try:
                    close_old_connections()
                    if WorkerHost.objects.filter(pk=host.pk, enabled=True).exists():
                        process_cleanup(host)
                        from .terminal_capacity import release_stopped
                        release_stopped(host)
                        check_customer_accounts(host)
                        from .local_transfer import process_local_moves
                        process_local_moves(host)
                except Exception as exc:
                    logging.getLogger(__name__).warning('Paid account activation check deferred (%s)', type(exc).__name__)
                stopped.wait(30)
        finally:
            connections.close_all()

    thread = Thread(target=check, name='paid-account-activation', daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join()


def check_customer_accounts(host):
    from billing.account_choices import process_due
    from trading.partner_verification import retry_due_partner_check

    activated = process_due(host)
    retry_due_partner_check(host)
    return activated


def _serve_locked(host,actor,supervisor):
    gateway=source=fallback=None
    try:
        save_status(host.pk,'STARTING')
        with (runtime_root()/'gateway.log').open('ab') as log:
            gateway=subprocess.Popen([sys.executable,str(settings.BASE_DIR/'manage.py'),'product_gateway_tls','serve'],
                    cwd=settings.BASE_DIR.parent,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        idle_since=None
        source_retry=0
        fallback_retry=0
        inspect_routes_at=0
        publisher_issue=None
        while True:
            if gateway.poll() is not None:
                raise ValidationError('Managed HTTPS gateway exited; inspect gateway.log.')
            active=active_controls(host).exists()
            if (active and settings.SIGNAL_FALLBACK_MODE in {'observe','demo','execute'}
                    and (fallback is None or fallback.poll() is not None) and time.monotonic()>=fallback_retry):
                fallback_retry=time.monotonic()+30
                try:
                    with (runtime_root()/'signal-fallback.log').open('ab') as log:
                        fallback=subprocess.Popen([sys.executable,str(settings.BASE_DIR/'manage.py'),'product_signal_fallback'],
                            cwd=settings.BASE_DIR.parent,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                except (OSError,subprocess.SubprocessError):
                    logging.getLogger(__name__).warning('Signal interpreter startup deferred')
            if active and (source is None or source.poll() is not None) and time.monotonic()>=source_retry:
                try:
                    source,source_path,source_mapping,source_expiry=publisher(actor)
                    publisher_issue=None
                except (ValidationError,OSError,subprocess.SubprocessError):
                    # A Telegram setup failure must not fence healthy account workers.
                    publisher_issue='PUBLISHER_START_FAILED'
                source_retry=time.monotonic()+30
            if active and source and source.poll() is None and time.monotonic()>=inspect_routes_at:
                try:
                    request_publisher_reload(source_path,source_mapping,source_expiry)
                except (OSError,ValidationError):
                    publisher_issue='PUBLISHER_ROUTE_CHECK_FAILED'
                inspect_routes_at=time.monotonic()+30
            tick(host.pk)
            supervisor.step()
            save_status(host.pk,'SERVING',publisher_alive=bool(source and source.poll() is None),
                        fallback_alive=bool(fallback and fallback.poll() is None),fallback_mode=settings.SIGNAL_FALLBACK_MODE,
                        worker_count=len(supervisor.children),publisher_issue=publisher_issue,account_resume_supported=True)
            if active or supervisor.children:
                idle_since=None
            elif idle_since is None:
                idle_since=time.monotonic()
            elif time.monotonic()-idle_since>30:
                break
            time.sleep(2)
    finally:
        supervisor.fence_owned()
        for process in (source,gateway,fallback):
            if process is not None and process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
        save_status(host.pk,'STOPPED')
