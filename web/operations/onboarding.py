"""Bounded local node loop: prepare one account and verify/recover one login."""
from datetime import timedelta
import hashlib
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.models import Q
from django.utils import timezone
from .enrollment import connect_once, PERMANENT
from .models import WorkerHost, BrokerEnrollment, AccountWorker
from .provisioning import prepare_next
from .services import _root


def tick(actor, host_id, *, runner=None):
    _root(actor)
    lock=int.from_bytes(hashlib.sha256(('onboarding:'+str(host_id)).encode()).digest()[:8],'big',signed=True)
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_try_advisory_lock(%s)',[lock])
        if not cursor.fetchone()[0]: return {'status':'ONBOARDING_BUSY','orders_sent':0}
    try:
        host=WorkerHost.objects.get(pk=host_id)
        if not host.enabled or host.mode!='mt5_readonly':
            return {'status':'HOST_DISABLED','orders_sent':0}
        try:
            preparation=prepare_next(actor,host_id)['status']
        except ValidationError:
            # A full preparation pool must not prevent recovery of accounts
            # whose terminal slots were already reserved.
            preparation='PREPARATION_WAITING_REVIEW_OR_CAPACITY'
        now=timezone.now()
        candidates=BrokerEnrollment.objects.filter(host=host,enabled=True).exclude(code__in=PERMANENT).filter(
            Q(next_attempt_at__isnull=True)|Q(next_attempt_at__lte=now)).order_by('next_attempt_at','created_at')
        checked=[]
        for row in candidates[:300]:
            worker=AccountWorker.objects.get(pk=row.pk)
            fresh=worker.code=='READ_ONLY_READY' and worker.last_success_at and timedelta(0)<=now-worker.last_success_at<timedelta(seconds=90)
            if fresh or not worker.enabled: continue
            result=connect_once(actor,row.pk,runner=runner)
            if result['status']=='NOT_DUE_OR_BLOCKED': continue
            checked.append({'account':str(row.pk),**result})
            break
        return {'status':'ONBOARDING_TICK','preparation':preparation,'connections':checked,'orders_sent':0}
    finally:
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_unlock(%s)',[lock])
