"""Prepare a publish-only identity for the channels in approved demo manifests."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from worker_gateway.models import Worker, Credential
from worker_gateway.security import issue_key
from .account_supervisor import private_env
from .account_configuration import digest
from .models import AccountConfiguration, InterpretationBinding, LiveSignalRoute
from .services import _root


def validate_collector(mapping, origin, key_id):
    root=settings.BASE_DIR.parent
    with TemporaryDirectory() as folder:
        routes=Path(folder)/'routes.json'
        routes.write_text(json.dumps(mapping),encoding='utf8')
        command=[str(root/'venv/Scripts/python.exe'),'-m','trading_app.services.p2_product_collector',
                 'validate','--routes',str(routes),'--origin',origin,'--key-id',str(key_id)]
        try:
            result = subprocess.run(command, cwd=root, env=private_env(), capture_output=True,
                                    timeout=20, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValidationError('Collector validation could not run. Check the trading Python environment.') from exc
        if result.returncode or b'PRODUCT_COLLECTOR_CONFIG_VALID_NO_CONNECTION' not in result.stdout:
            raise ValidationError('Collector channel allowlist or gateway origin does not match the reviewed routes.')


@transaction.atomic
def prepare(actor, *, validator=validate_collector):
    _root(actor)
    mapping={}
    origins=set()
    routes=list(LiveSignalRoute.objects.select_for_update().filter(enabled=True).select_related('account','stream'))
    for route in routes:
        binding=InterpretationBinding.objects.filter(stream=route.stream).first()
        config=AccountConfiguration.objects.filter(account=route.account,state='APPROVED',
            account__environment='demo', account__owner__is_active=True,
            account__accountexecutionapproval__enabled=True,
            account__accountexecutionapproval__expires_at__gt=timezone.now(),
            account__accountexecutionapproval__manifest_digest=F('digest')).first()
        channel=str(binding.chat_id) if binding else None
        if not binding or not config or digest(config.manifest)!=config.digest or config.manifest['providers'].get(channel)!=binding.provider:
            raise ValidationError('Every enabled route must match an approved demo account manifest.')
        if mapping.setdefault(channel,route.stream_id)!=route.stream_id:
            raise ValidationError('A channel has more than one destination stream.')
        origins.add(config.manifest['origin'])
    if not mapping or len(origins)!=1:
        raise ValidationError('A single reviewed gateway origin and at least one channel are required.')
    ids=sorted(mapping.values())
    identity=uuid5(NAMESPACE_URL,'signaldesk:publisher:'+','.join(map(str,ids)))
    worker,created=Worker.objects.select_for_update().get_or_create(pk=identity,defaults={'label':'Reviewed Telegram publisher'})
    if created:
        worker.streams.set(ids)
    if not worker.active or worker.accounts.exists() or sorted(worker.streams.values_list('pk',flat=True))!=ids:
        raise ValidationError('Publisher identity has unexpected account or stream access.')
    active=Credential.objects.filter(worker=worker,active=True,expires_at__gt=timezone.now())
    if active.exclude(scopes=['signals.publish']).exists():
        raise ValidationError('Publisher identity has unexpected scopes.')
    key=active.order_by('-expires_at').first()
    if key is None:
        key,_=issue_key(worker,['signals.publish'])
    validator(mapping,origins.pop(),key.pk)
    return {'status':'PUBLISHER_CONFIG_VALIDATED','streams':len(ids),'account_routes':len(routes),
            'key_id':str(key.pk),'expires_at':key.expires_at.isoformat(),'orders_sent':0,'collector_started':False}
