"""Versioned HMAC protocol with persistent, cross-process replay protection."""
import hashlib
import hmac
import re
import secrets
from datetime import timedelta
from uuid import UUID
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.db import transaction, IntegrityError
from django.utils import timezone
from .models import Worker, Credential, Nonce, SecurityEvent, RequestBudget

SCOPES={'commands.read','simulation.execute','native.authorize','signals.publish','signals.consume','runtime.lease','host.sync'}
WINDOW=60


class Rejected(Exception):
    def __init__(self,code,status=401):self.code,self.status=code,status


def cipher():
    try:return Fernet(settings.WORKER_ENCRYPTION_KEY.encode())
    except (ValueError,TypeError,AttributeError):raise ImproperlyConfigured('Worker encryption key not configured') from None


def canonical(key_id,method,target,timestamp,nonce,body):
    return '\n'.join(['signaldesk-worker-v1',str(key_id),method.upper(),target,str(timestamp),nonce,hashlib.sha256(body).hexdigest()]).encode()


def signature(secret,key_id,method,target,timestamp,nonce,body=b''):
    return hmac.new(secret.encode(),canonical(key_id,method,target,timestamp,nonce,body),hashlib.sha256).hexdigest()


@transaction.atomic
def issue_key(worker,scopes,days=30):
    if not worker.active or not scopes or set(scopes)-SCOPES or type(days) is not int or not 1<=days<=90:
        raise ValidationError('Active worker, allowed scopes and 1–90 day validity required')
    secret=secrets.token_hex(32)
    key=Credential.objects.create(worker=worker,scopes=sorted(set(scopes)),encrypted_secret=cipher().encrypt(secret.encode()).decode(),expires_at=timezone.now()+timedelta(days=days))
    SecurityEvent.objects.create(credential=key,code='KEY_ISSUED')
    return key,secret


@transaction.atomic
def revoke(key_id):
    key=Credential.objects.select_for_update().get(pk=key_id)
    key.active=False;key.save(update_fields=['active'])
    SecurityEvent.objects.create(credential=key,code='KEY_REVOKED')


def verify(headers,method,target,body,account_id,scope,now=None):
    now=now or timezone.now()
    try:
        key_id=UUID(headers['x-worker-key']);stamp=headers['x-worker-timestamp'];nonce=headers['x-worker-nonce'];supplied=headers['x-worker-signature']
        if not re.fullmatch(r'[0-9]{10,11}',stamp) or not re.fullmatch(r'[0-9a-f]{32,64}',nonce) or not re.fullmatch(r'[0-9a-f]{64}',supplied):raise ValueError
        if abs(now.timestamp()-int(stamp))>WINDOW:raise Rejected('STALE_REQUEST')
    except (KeyError,ValueError,TypeError):raise Rejected('INVALID_AUTH') from None
    failure=None
    request_limit=120
    # Lock worker then key consistently. Revocation/account-scope changes take
    # effect at authentication; nonce consumption commits BEFORE business work.
    with transaction.atomic():
        source=Credential.objects.filter(pk=key_id).first()
        if not source:raise Rejected('INVALID_AUTH')
        worker=Worker.objects.select_for_update().get(pk=source.worker_id)
        key=Credential.objects.select_for_update().get(pk=key_id)
        if not worker.active or not key.active or key.expires_at<=now:failure=Rejected('KEY_UNAVAILABLE')
        if not failure:
            try:secret=cipher().decrypt(key.encrypted_secret.encode()).decode()
            except (InvalidToken,ImproperlyConfigured,UnicodeError):failure=Rejected('AUTH_UNAVAILABLE',503)
        if not failure and not hmac.compare_digest(signature(secret,key.id,method,target,stamp,nonce,body),supplied):failure=Rejected('INVALID_SIGNATURE')
        if not failure:
            if scope == 'host.sync':
                from .models import HostConnection
                capacity = HostConnection.objects.filter(worker=worker, host_id=account_id,
                    host__enabled=True).values_list('host__capacity',flat=True).first()
                allowed = capacity is not None
                if allowed:
                    request_limit += 60*capacity
            else:
                resources = worker.streams if scope=='signals.publish' else worker.accounts
                selected = resources.filter(pk=account_id)
                if worker.host_agent_id and scope=='signals.publish':
                    raise Rejected('SCOPE_DENIED',403)
                if worker.host_agent_id:
                    selected = selected.filter(accountworker__slot__host__enabled=True,
                        accountworker__slot__host__hostconnection__worker_id=worker.host_agent_id,
                        accountworker__slot__host__hostconnection__worker__active=True)
                elif scope in ('signals.consume','runtime.lease','native.authorize'):
                    selected = selected.filter(accountworker__slot__host__hostconnection__isnull=True)
                allowed = selected.exists()
            if scope not in key.scopes or not allowed:
                failure=Rejected('SCOPE_DENIED',403)
        if not failure:
            if key.window_started is None or now-key.window_started>=timedelta(minutes=1):key.window_started=now;key.requests=0
            # Heartbeats and message polling must not exhaust the allowance for
            # protective operations. Each authenticated scope remains bounded;
            # the locked credential serializes creation/increment across processes.
            budget,_=RequestBudget.objects.get_or_create(credential=key,scope=scope,defaults={'window_started':now})
            if now-budget.window_started>=timedelta(minutes=1):budget.window_started=now;budget.requests=0
            if budget.requests>=request_limit:failure=Rejected('RATE_LIMITED',429)
            else:
                budget.requests+=1;budget.save(update_fields=['requests','window_started'])
                key.requests+=1;key.save(update_fields=['requests','window_started'])
                try:
                    with transaction.atomic():Nonce.objects.create(credential=key,value=nonce,expires_at=now+timedelta(seconds=WINDOW*2))
                except IntegrityError:failure=Rejected('REPLAYED_REQUEST',409)
        SecurityEvent.objects.create(credential=key,code=failure.code if failure else 'AUTHENTICATED')
    if failure:raise failure
    return worker.id
