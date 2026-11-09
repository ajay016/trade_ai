"""Fair, bounded report collection from separately bound account terminals."""
import hashlib
from datetime import timedelta
from django.db import connection, transaction
from django.db.models import F,Q
from django.utils import timezone
from django.core.exceptions import ValidationError
from operations.models import AccountWorker, WorkerHost
from operations.services import _root
from .collection import collect_worker_tick
from .models import CollectionProgress


def defer_failure(account, now, code):
    # Invalid bindings must not stay at the head of the queue forever. Preserve
    # imported coverage and any concurrent collector's later retry deadline.
    with transaction.atomic():
        progress,_=CollectionProgress.objects.get_or_create(account=account)
        progress=CollectionProgress.objects.select_for_update().get(pk=progress.pk)
        if not progress.next_due_at or progress.next_due_at<=now:
            progress.attempted_at=now
            progress.next_due_at=now+timedelta(seconds=60)
            progress.status=code
            progress.failure_count+=1
            progress.save()


def tick(actor, host_id, *, collector=None):
    _root(actor)
    lock=int.from_bytes(hashlib.sha256(('fleet-reports:'+str(host_id)).encode()).digest()[:8],'big',signed=True)
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_try_advisory_lock(%s)',[lock])
        if not cursor.fetchone()[0]:return {'status':'FLEET_REPORTS_BUSY','orders_sent':0}
    try:
        host=WorkerHost.objects.get(pk=host_id)
        if not host.enabled or host.mode!='mt5_readonly':return {'status':'HOST_DISABLED','orders_sent':0}
        now=timezone.now()
        candidates=AccountWorker.objects.select_related('account__owner','slot').filter(
            enabled=True,mode='mt5_readonly',slot__host=host,slot__enabled=True,
            account__owner__is_active=True,account__environment__in=('demo','live')).filter(
            Q(account__collectionprogress__next_due_at__isnull=True)|Q(account__collectionprogress__next_due_at__lte=now)
        ).order_by(F('account__collectionprogress__attempted_at').asc(nulls_first=True),'created_at')
        worker=candidates.first()
        if not worker:return {'status':'NO_REPORTS_DUE','orders_sent':0}
        try:
            result=(collector or collect_worker_tick)(worker.account,actor,now=now)
        except ValidationError:
            defer_failure(worker.account,now,'WORKER_REPORT_BINDING_REJECTED')
            result={'status':'WORKER_REPORT_BINDING_REJECTED','orders_sent':0}
        return {'status':'FLEET_REPORT_TICK','account':str(worker.pk),'result':result,'orders_sent':0}
    finally:
        with connection.cursor() as cursor:cursor.execute('SELECT pg_advisory_unlock(%s)',[lock])
