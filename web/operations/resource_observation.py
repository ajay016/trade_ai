"""Timed OS sampling driven by the owner page or CLI, never by trading workers."""
import math
import socket
from datetime import timedelta
from uuid import UUID, uuid5

from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.utils import timezone
from .models import ResourceObservation
from .services import _root
from .terminal_resources import collect


@transaction.atomic
def start(actor,request_id,*,seconds=300,interval=15,now=None):
    _root(actor);now=now or timezone.now();request_id=UUID(str(request_id))
    if type(seconds) is not int or seconds not in (30,60,300,900) or type(interval) is not int or interval not in (10,15,30):
        raise ValidationError('RESOURCE_OBSERVATION_WINDOW_INVALID')
    _root(get_user_model().objects.select_for_update().get(pk=actor.pk))
    existing=ResourceObservation.objects.filter(actor=actor,request_id=request_id).first()
    if existing:
        if (existing.ends_at-existing.started_at).total_seconds()!=seconds or existing.interval_seconds!=interval:
            raise ValidationError('RESOURCE_OBSERVATION_REQUEST_CHANGED')
        return existing
    ResourceObservation.objects.filter(actor=actor,state='ACTIVE',ends_at__lte=now).update(state='FINISHED')
    if ResourceObservation.objects.filter(actor=actor,state='ACTIVE').exists():
        raise ValidationError('RESOURCE_OBSERVATION_ALREADY_ACTIVE')
    return ResourceObservation.objects.create(actor=actor,request_id=request_id,machine=socket.gethostname(),
        started_at=now,ends_at=now+timedelta(seconds=seconds),interval_seconds=interval)


def get(actor,identifier):
    _root(get_user_model().objects.get(pk=actor.pk))
    return ResourceObservation.objects.get(actor=actor,pk=UUID(str(identifier)))


def stop(actor,identifier,*,now=None):
    run=get(actor,identifier)
    ResourceObservation.objects.filter(pk=run.pk,state='ACTIVE').update(state='STOPPED',stopped_at=now or timezone.now())
    run.refresh_from_db()
    return run


def tick(actor,identifier,*,sampler=None,now=None):
    run=get(actor,identifier);now=now or timezone.now()
    if run.machine!=socket.gethostname():raise ValidationError('RESOURCE_OBSERVATION_WRONG_MACHINE')
    # Session locks vanish after process death. No trading/account row is locked
    # while the OS probe runs, and another browser tab cannot duplicate a slot.
    key=-(run.pk.int % (2**62))-1
    with connection.cursor() as c:
        c.execute('SELECT pg_try_advisory_lock(%s)',[key]);locked=c.fetchone()[0]
    if not locked:return run
    try:
        run.refresh_from_db()
        if run.state!='ACTIVE':return run
        if now>=run.ends_at:
            ResourceObservation.objects.filter(pk=run.pk,state='ACTIVE').update(state='FINISHED')
            run.refresh_from_db();return run
        if now<run.started_at:raise ValidationError('RESOURCE_OBSERVATION_CLOCK_REVERSED')
        slot=int((now-run.started_at).total_seconds()//run.interval_seconds)
        if slot<=run.last_attempt_slot:return run
        try:
            sample=collect(actor,uuid5(run.pk,str(slot)),sampler=sampler)
        except ValidationError:
            # Probe details may contain machine information. Persist a fixed code;
            # retries happen at the next scheduled slot, never in a tight loop.
            with transaction.atomic():
                current=ResourceObservation.objects.select_for_update().get(pk=run.pk)
                if current.state=='ACTIVE':
                    current.last_attempt_slot=slot;current.failures+=1
                    current.last_error='RESOURCE_SAMPLE_UNAVAILABLE';current.save()
            run.refresh_from_db();return run
        with transaction.atomic():
            current=ResourceObservation.objects.select_for_update().get(pk=run.pk)
            if current.state=='ACTIVE':
                sample.observation=run;sample.observation_slot=slot
                sample.save(update_fields=['observation','observation_slot'])
                current.last_attempt_slot=slot;current.last_error='';current.save()
        run.refresh_from_db();return run
    finally:
        with connection.cursor() as c:c.execute('SELECT pg_advisory_unlock(%s)',[key])


def status(actor,identifier,*,now=None):
    run=get(actor,identifier);now=now or timezone.now()
    seconds=(run.ends_at-run.started_at).total_seconds()
    if run.stopped_at:now=min(now,run.stopped_at)
    expected=math.ceil(seconds/run.interval_seconds)
    elapsed=max(0,min(seconds,(now-run.started_at).total_seconds()))
    due=expected if now>=run.ends_at else min(expected,int(elapsed//run.interval_seconds)+1)
    rows=list(run.samples.order_by('observation_slot'))
    cpu=[];rss=[];available=[];counts=[];changes=0;last=None;empty=0
    for sample in rows:
        report=sample.report;terminals=report['terminals']
        counts.append(len(terminals));empty+=not bool(terminals)
        signature=tuple(sorted((t['pid'],t.get('process_started_at','')) for t in terminals))
        if last is not None and signature!=last:changes+=1
        last=signature
        rss.append(sum(t['rss_bytes'] for t in terminals));available.append(report['available_bytes'])
        if terminals and all(t.get('stable_process') and t.get('machine_cpu_percent') is not None for t in terminals):
            cpu.append(sum(t['machine_cpu_percent'] for t in terminals))
    cpu.sort()
    state='FINISHED' if run.state=='ACTIVE' and now>=run.ends_at else run.state
    # Captured points are not continuous observation. Missing intervals and empty
    # terminal samples must stay explicit, even when the timer finished normally.
    return dict(id=str(run.pk),state=state,machine=run.machine,started_at=run.started_at.isoformat(),ends_at=run.ends_at.isoformat(),
        interval_seconds=run.interval_seconds,elapsed_seconds=round(elapsed),duration_seconds=int(seconds),
        expected_samples=expected,due_samples=due,captured_samples=len(rows),missing_due_samples=max(0,due-len(rows)),
        failures=run.failures,last_error=run.last_error,empty_samples=empty,process_set_changes=changes,
        min_terminals=min(counts,default=0),max_terminals=max(counts,default=0),
        peak_rss_bytes=max(rss,default=None),min_available_bytes=min(available,default=None),
        cpu_samples=len(cpu),peak_cpu_percent=max(cpu,default=None),
        p95_cpu_percent=round(cpu[math.ceil(len(cpu)*.95)-1],3) if cpu else None,
        sampled_seconds=round(sum(s.report['elapsed_seconds'] for s in rows),2),
        capacity_accepted=False,orders_sent=0,controller_changed=False)
