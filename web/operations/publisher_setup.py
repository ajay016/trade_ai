"""Prepare a publish-only identity for the channels in approved demo manifests."""
from datetime import timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from dotenv import dotenv_values
from worker_gateway.models import Worker, Credential
from worker_gateway.security import issue_key
from .account_supervisor import private_env
from .account_configuration import digest
from .models import AccountConfiguration, InterpretationBinding, LiveSignalRoute
from .services import _root


COLLECTOR_SETTINGS = Path('/etc/tradehum/collector.env')
TELEGRAM_FIELDS = ('P2_API_ID', 'P2_API_HASH', 'P2_CHANNELS', 'P2_RETENTION_DAYS', 'P2_TERMS_REVIEWED_ON')


def telegram_process():
    """Run the Telegram client with just its own application and channel settings."""
    env = private_env()
    if os.name == 'nt':
        return str(settings.BASE_DIR.parent / 'venv/Scripts/python.exe'), env
    # Linux uses the web virtualenv. An installed collector can have publisher
    # keys too. Never pass those, or the Django environment, to a login step.
    values = dotenv_values(COLLECTOR_SETTINGS, interpolate=False) if COLLECTOR_SETTINGS.is_file() else {}
    for name in TELEGRAM_FIELDS:
        value = os.environ.get(name, values.get(name))
        if value is not None:
            env[name] = value
    return sys.executable, env


def validate_collector(mapping, origin, key_id):
    root=settings.BASE_DIR.parent
    with TemporaryDirectory() as folder:
        routes=Path(folder)/'routes.json'
        routes.write_text(json.dumps(mapping),encoding='utf8')
        interpreter, env = telegram_process()
        command=[interpreter,'-m','trading_app.services.p2_product_collector',
                 'validate','--routes',str(routes),'--origin',origin,'--key-id',str(key_id)]
        try:
            result = subprocess.run(command, cwd=root, env=env, capture_output=True,
                                    timeout=20, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValidationError('Collector validation could not run. Check the trading Python environment.') from exc
        if result.returncode or b'PRODUCT_COLLECTOR_CONFIG_VALID_NO_CONNECTION' not in result.stdout:
            raise ValidationError('Collector channel allowlist or gateway origin does not match the reviewed routes.')


def reviewed_routes(account_ids=None):
    routes=LiveSignalRoute.objects.filter(enabled=True)
    if account_ids is not None:
        routes=routes.filter(account_id__in=account_ids)
    pairs=list(routes.values_list('account_id','stream_id'))
    bindings={row.stream_id:row for row in InterpretationBinding.objects.filter(stream_id__in={stream for _,stream in pairs})}
    configs={row.account_id:row for row in AccountConfiguration.objects.filter(account_id__in={key for key,_ in pairs},
        state='APPROVED',account__environment__in=('demo','live'),account__owner__is_active=True,
        account__accountexecutionapproval__enabled=True,account__accountexecutionapproval__actor__is_active=True,
        account__accountexecutionapproval__actor__is_superuser=True,
        account__accountexecutionapproval__expires_at__gt=timezone.now(),
        account__accountexecutionapproval__manifest_digest=F('digest'))}
    mapping,eligible,origins,unavailable={}, {},set(),[]
    for account_id,stream in pairs:
        binding=bindings.get(stream)
        row=configs.get(account_id)
        channel=str(binding.chat_id) if binding else None
        if not binding or not row or digest(row.manifest)!=row.digest or row.manifest.get('providers',{}).get(channel)!=binding.provider:
            unavailable.append(str(account_id))
            continue
        if mapping.setdefault(channel,stream)!=stream:
            raise ValidationError('A channel has more than one destination stream.')
        eligible.setdefault(account_id,set()).add(stream)
        origins.add(row.manifest['origin'])
    return mapping,eligible,origins,unavailable


def publisher_identity(ids):
    return uuid5(NAMESPACE_URL,'signaldesk:publisher:'+','.join(map(str,sorted(ids))))


def prepared_publisher():
    """Read only. Only the owner's separate prepare action can create a credential."""
    routes, _, origins, _ = reviewed_routes()
    if not routes:
        return 'waiting_for_routes', None
    if origins != {settings.REMOTE_WORKER_ORIGIN} or not settings.REMOTE_WORKER_ORIGIN:
        return 'gateway_mismatch', None
    ids = sorted(routes.values())
    worker = Worker.objects.filter(pk=publisher_identity(ids), active=True, host_agent=None).first()
    if not worker:
        return 'waiting_for_owner', None
    if worker.accounts.exists() or sorted(worker.streams.values_list('pk', flat=True)) != ids:
        return 'scope_mismatch', None
    active = Credential.objects.filter(worker=worker, active=True, expires_at__gt=timezone.now())
    if active.exclude(scopes=['signals.publish']).exists():
        return 'scope_mismatch', None
    key = active.order_by('-expires_at').first()
    if not key:
        return 'waiting_for_owner', None
    return 'prepared', (routes, key)


@transaction.atomic
def prepare(actor, *, validator=validate_collector):
    _root(actor)
    mapping,eligible,origins,unavailable=reviewed_routes()
    if not mapping or len(origins)!=1:
        raise ValidationError('A single reviewed gateway origin and at least one channel are required.')
    ids=sorted(mapping.values())
    identity=publisher_identity(ids)
    worker,created=Worker.objects.select_for_update().get_or_create(pk=identity,defaults={'label':'Reviewed Telegram publisher'})
    if created:
        worker.streams.set(ids)
    if not worker.active or worker.accounts.exists() or sorted(worker.streams.values_list('pk',flat=True))!=ids:
        raise ValidationError('Publisher identity has unexpected account or stream access.')
    active=Credential.objects.filter(worker=worker,active=True,expires_at__gt=timezone.now())
    if active.exclude(scopes=['signals.publish']).exists():
        raise ValidationError('Publisher identity has unexpected scopes.')
    key=active.filter(expires_at__gt=timezone.now()+timedelta(hours=1)).order_by('-expires_at').first()
    if key is None:
        key,_=issue_key(worker,['signals.publish'])
    validator(mapping,origins.pop(),key.pk)
    return {'status':'PUBLISHER_CONFIG_VALIDATED','streams':len(ids),'account_routes':sum(map(len,eligible.values())),'unavailable_accounts':unavailable,
            'routes':mapping,
            'key_id':str(key.pk),'expires_at':key.expires_at.isoformat(),'orders_sent':0,'collector_started':False}
