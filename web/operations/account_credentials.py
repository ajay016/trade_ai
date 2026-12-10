"""Owner-only scoped worker credentials, retained encrypted on the server."""
from .account_mode import verified_code
from datetime import timedelta
from django.db import transaction
from django.db.models import Count
from django.core.exceptions import ValidationError
from django.utils import timezone
from billing.models import BillingAudit
from trading.models import TradingAccount
from worker_gateway.models import Worker,Credential
from worker_gateway.security import issue_key
from .services import _root
from .account_configuration import stopped
from .models import BrokerEnrollment

SCOPES={'native.authorize','signals.consume','runtime.lease'}


def scoped_keys(account_id):
    # A worker shared with another account/channel is not an account credential.
    workers=Worker.objects.annotate(account_count=Count('accounts',distinct=True),
        stream_count=Count('streams',distinct=True)).filter(account_count=1,stream_count=0,
            accounts__pk=account_id,active=True)
    return Credential.objects.filter(worker__in=workers,active=True,
        expires_at__gt=timezone.now(),scopes=sorted(SCOPES)).order_by('-expires_at')


def credential_records(actor,account_id):
    _root(actor)
    TradingAccount.objects.get(pk=account_id)
    return scoped_keys(account_id).values('id','expires_at','scopes','replaces_id','handover_at').order_by('-expires_at','pk')


def rows(actor,account_id):
    return list(credential_records(actor,account_id))


@transaction.atomic
def create(actor,account_id):
    _root(actor)
    account=TradingAccount.objects.select_for_update().get(pk=account_id)
    now=timezone.now();stopped(account,now)
    if account.environment not in ('demo','live') or not BrokerEnrollment.objects.filter(
        account=account,enabled=True,verified_at__isnull=False,code=verified_code(account)).exists():
        raise ValidationError('VERIFIED_DEMO_CONNECTION_REQUIRED')
    # Account locking makes repeated clicks/CLI retries return the same key.
    from worker_gateway.models import HostConnection
    connection = HostConnection.objects.filter(host_id=account.brokerenrollment.host_id).first()
    if connection and not connection.worker_id:
        raise ValidationError('Enroll the assigned Windows machine first.')
    host_agent_id = connection.worker_id if connection else None
    key=scoped_keys(account.pk).filter(worker__host_agent_id=host_agent_id, expires_at__gt=now+timedelta(minutes=5)).first()
    reused=key is not None
    if not reused:
        worker=Worker.objects.create(label='Account '+str(account.pk), host_agent_id=host_agent_id)
        worker.accounts.add(account)
        key,_secret=issue_key(worker,SCOPES,days=30)
        BillingAudit.objects.create(actor=actor,action='account_worker_credential_created',
            reason='Owner provisioned a dedicated account transport credential',
            after={'account':str(account.pk),'key_id':str(key.pk)})
    return dict(status='ACCOUNT_CREDENTIAL_REUSED' if reused else 'ACCOUNT_CREDENTIAL_CREATED',
        key_id=str(key.pk),expires_at=key.expires_at.isoformat(),scopes=key.scopes,
        secret_exposed=False,orders_sent=0,worker_started=False)
