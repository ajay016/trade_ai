"""A bounded read-only capability on the enrolled host channel."""
from datetime import timedelta
import re
from uuid import UUID, uuid4

from django.db import transaction
from django.utils import timezone
from billing.models import BillingAudit
from worker_gateway.security import Rejected
from .models import ServerHealthCheck, WorkerHost
from .services import _root

WINDOW = timedelta(minutes=2)


@transaction.atomic
def request_check(actor, host_id):
    _root(actor)
    host = WorkerHost.objects.select_for_update().get(pk=host_id)
    from worker_gateway.models import HostConnection
    from django.core.exceptions import ValidationError
    if not HostConnection.objects.filter(host=host,worker__active=True).exists():
        raise ValidationError('An enrolled remote worker is required.')
    now = timezone.now()
    current = ServerHealthCheck.objects.filter(host=host).first()
    if current and current.requested_at > now-WINDOW and current.reported_at is None:
        return current
    row, _ = ServerHealthCheck.objects.update_or_create(host=host, defaults=dict(
        challenge=uuid4(), requested_at=now, reported_at=None, facts={}))
    BillingAudit.objects.create(actor=actor, action='server_health_requested', reason='Owner requested worker status',
                                after={'host':str(host_id),'check':str(row.challenge)})
    return row


def pending(host, now):
    return ServerHealthCheck.objects.filter(host=host, reported_at=None, requested_at__gt=now-WINDOW)


def record(host, data, now):
    row = pending(host, now).select_for_update().first()
    if not row or data.get('challenge') != str(row.challenge):
        raise Rejected('STALE_HEALTH_CHECK',409)
    facts = data.get('facts')
    if not isinstance(facts, dict) or set(facts) - {'observation_issues'} != {'agent','python','template_sha256','open_accounts'}:
        raise Rejected('INVALID_HEALTH_REPORT',400)
    issues = facts.get('observation_issues', {})
    if not isinstance(issues, dict) or len(issues)>300:
        raise Rejected('INVALID_HEALTH_REPORT',400)
    if issues:
        from .remote_hosts import assigned
        known = {str(pk) for pk in assigned(host).values_list('account_id',flat=True)}
        allowed = {'desktop','process','attach','timeout','connection','path','account','access','busy','probe','gateway'}
        if any(k not in known or not isinstance(v,str) or v not in allowed for k,v in issues.items()):
            raise Rejected('INVALID_HEALTH_REPORT',400)
    for name in ('agent','python'):
        if not isinstance(facts[name],str) or not re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,3}',facts[name]) or len(facts[name])>32:
            raise Rejected('INVALID_HEALTH_REPORT',400)
    digest = facts['template_sha256']
    if digest is not None and (not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest)):
        raise Rejected('INVALID_HEALTH_REPORT',400)
    opened = facts['open_accounts']
    if opened is not None:
        if not isinstance(opened,list) or len(opened)>300:
            raise Rejected('INVALID_HEALTH_REPORT',400)
        try:
            if any(not isinstance(pk,str) or str(UUID(pk))!=pk for pk in opened):
                raise ValueError()
        except ValueError:
            raise Rejected('INVALID_HEALTH_REPORT',400) from None
    row.reported_at, row.facts = now, facts
    row.save(update_fields=['reported_at','facts'])
    return {'status':'RECORDED'}
