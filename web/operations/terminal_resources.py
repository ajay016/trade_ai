"""Bounded local OS measurements, never MT5 IPC or configured capacity changes."""
import json,math,os,socket,subprocess,time
from pathlib import Path,PureWindowsPath
from uuid import UUID
from django.core.exceptions import ValidationError
from django.db import connection
from .models import TerminalSlot,TerminalResourceSample
from .services import _root


# Fixed program text: no owner input, credentials, process command lines or
# broker login information is passed to or returned from PowerShell.
SCRIPT=r'''
$ErrorActionPreference='Stop'
$osInfo=Get-CimInstance Win32_OperatingSystem
$terminals=@(Get-Process -Name terminal64 -ErrorAction SilentlyContinue | ForEach-Object {
  try { [pscustomobject]@{pid=$_.Id;started=$_.StartTime.ToUniversalTime().ToString('o');path=$_.Path;cpu=$_.CPU;rss=$_.WorkingSet64;private=$_.PrivateMemorySize64;handles=$_.HandleCount} }
  catch { throw 'TERMINAL_PROCESS_READ_FAILED' }
})
[pscustomobject]@{cores=[Environment]::ProcessorCount;total=[long]$osInfo.TotalVisibleMemorySize*1024;available=[long]$osInfo.FreePhysicalMemory*1024;processes=$terminals} | ConvertTo-Json -Depth 4 -Compress
'''


def windows_snapshot():
    if os.name!='nt':raise ValidationError('WINDOWS_RESOURCE_PROBE_REQUIRED')
    exe=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    try:
        result=subprocess.run([str(exe),'-NoProfile','-NonInteractive','-Command',SCRIPT],
            capture_output=True,text=True,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode or len(result.stdout)>1_000_000:raise ValueError
        return json.loads(result.stdout)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        raise ValidationError('TERMINAL_RESOURCE_PROBE_FAILED') from None


def checked(value):
    try:
        for field in ('cores','total','available'):
            if type(value[field]) is not int or value[field]<0:raise ValueError
        if not 1<=value['cores']<=4096 or not 0<=value['available']<=value['total'] or value['total']==0:raise ValueError
        if not isinstance(value['processes'],list) or len(value['processes'])>1000:raise ValueError
        seen=set()
        for process in value['processes']:
            if type(process['pid']) is not int or process['pid']<1 or process['pid'] in seen:raise ValueError
            seen.add(process['pid'])
            if not isinstance(process['started'],str) or not process['started']:raise ValueError
            if not isinstance(process['path'],str) or not PureWindowsPath(process['path']).is_absolute():raise ValueError
            for field in ('cpu','rss','private','handles'):
                if type(process[field]) not in (int,float) or not math.isfinite(process[field]) or process[field]<0:raise ValueError
        return value
    except (TypeError,ValueError,KeyError):raise ValidationError('TERMINAL_RESOURCE_DATA_INVALID') from None


def measure(*,probe=None,sleep=time.sleep,clock=time.monotonic):
    probe=probe or windows_snapshot
    before=checked(probe());start=clock();sleep(2);after=checked(probe());elapsed=clock()-start
    if not 1<=elapsed<=40 or before['cores']!=after['cores']:raise ValidationError('TERMINAL_RESOURCE_INTERVAL_INVALID')
    previous={(p['pid'],p['started']):p for p in before['processes']}
    slots={}
    for slot in TerminalSlot.objects.select_related('host').all():
        slots.setdefault(str(PureWindowsPath(slot.terminal_path)).casefold(),[]).append(
            {'slot_id':str(slot.pk),'slot':slot.name,'host':slot.host.name})
    rows=[]
    for p in after['processes']:
        old=previous.get((p['pid'],p['started']));cpu=None
        if old and p['cpu']>=old['cpu']:
            cpu=round(100*(p['cpu']-old['cpu'])/elapsed/after['cores'],3)
            if cpu>100:cpu=None
        rows.append(dict(pid=p['pid'],process_started_at=p['started'],machine_cpu_percent=cpu,rss_bytes=p['rss'],private_bytes=p['private'],
            handles=p['handles'],stable_process=old is not None,
            matching_slots=slots.get(str(PureWindowsPath(p['path'])).casefold(),[])))
    return dict(status='RESOURCE_SAMPLE_RECORDED',machine=socket.gethostname(),elapsed_seconds=round(elapsed,3),
        logical_processors=after['cores'],physical_bytes=after['total'],available_bytes=after['available'],
        terminal_count=len(rows),terminals=rows,orders_sent=0,broker_connected=False,capacity_changed=False,
        capacity_accepted=False,execution_latency_measured=False,
        interpretation='LOCAL_RESOURCE_SAMPLE_ONLY_NOT_ACCOUNT_CAPACITY_ACCEPTANCE')


def collect(actor,request_id,*,sampler=None):
    _root(actor);request_id=UUID(str(request_id))
    # One bounded sample at a time on this Django database; no long row locks.
    key=81764032
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_try_advisory_lock(%s)',[key]);acquired=cursor.fetchone()[0]
    if not acquired:raise ValidationError('TERMINAL_RESOURCE_SAMPLE_BUSY')
    try:
        previous=TerminalResourceSample.objects.filter(actor=actor,request_id=request_id).first()
        if previous:return previous
        return TerminalResourceSample.objects.create(actor=actor,request_id=request_id,report=(sampler or measure)())
    finally:
        with connection.cursor() as cursor:cursor.execute('SELECT pg_advisory_unlock(%s)',[key])


def sample_history(actor):
    _root(actor)
    return TerminalResourceSample.objects.order_by('-pk')


def history(actor):
    return sample_history(actor)[:20]


def baselines(samples):
    groups={}
    for sample in samples:
        terminals=sample.report['terminals']
        if not terminals or not all(t.get('stable_process') for t in terminals):
            continue
        key=(sample.report['machine'],tuple(sorted((t['pid'], t.get('process_started_at') or 'single-sample-'+str(sample.pk), tuple(
            sorted(str(slot['slot_id']) for slot in t.get('matching_slots',[]) if 'slot_id' in slot)
        )) for t in terminals)))
        group=groups.setdefault(key,dict(machine=key[0],terminals=len(terminals),samples=0,
            first=sample.recorded_at,last=sample.recorded_at,min_rss=None,max_rss=None,peak_cpu=None))
        total=sum(t['rss_bytes'] for t in terminals)
        group['samples']+=1
        group['first']=min(group['first'],sample.recorded_at)
        group['last']=max(group['last'],sample.recorded_at)
        group['min_rss']=min(total,group['min_rss']) if group['min_rss'] is not None else total
        group['max_rss']=max(total,group['max_rss']) if group['max_rss'] is not None else total
        if all(t['machine_cpu_percent'] is not None for t in terminals):
            cpu=sum(t['machine_cpu_percent'] for t in terminals)
            group['peak_cpu']=round(max(cpu,group['peak_cpu'] or 0),3)
    return sorted(groups.values(),key=lambda row:row['last'],reverse=True)

def dispatch_summary(actor, *, now=None):
    """Project-wide receipt-to-attempt latency, separate from a broker's fill time."""
    from datetime import datetime,timedelta
    from django.utils import timezone
    from .models import LiveSignalDelivery
    _root(actor)
    now=now or timezone.now()
    samples=[]
    summary=dict(deliveries=0,unfinished=0,clock_exclusions=0,missing_timing=0,
                 samples=0,p50_ms=None,p95_ms=None,scan_limit=1000,
                 window_start=(now-timedelta(days=1)).isoformat(),window_end=now.isoformat())
    # Index-backed primary-key scan bounds dashboard work independently of retained history.
    # Fetch one sentinel row, never an unbounded count. At larger fleets a
    # capped sample must not look like the complete day's backlog/latency.
    rows=list(LiveSignalDelivery.objects.order_by('-pk').values_list(
        'receipt__received_at','completed_at','decision')[:summary['scan_limit']+1])
    summary['scan_capped']=len(rows)>summary['scan_limit']
    rows=rows[:summary['scan_limit']]
    summary['scanned_deliveries']=len(rows)
    for received,completed,decision in rows:
        if not now-timedelta(days=1)<=received<=now:continue
        summary['deliveries']+=1
        if completed is None:
            summary['unfinished']+=1
            continue
        # Only take the first native entry attempt for a given account/message. Missing evidence
        # is neither a zero latency nor evidence that the broker accepted the request.
        # Historical/imported evidence can predate the current acknowledgement schema.
        # A malformed row must not take the owner monitoring page offline or be counted as zero.
        try:
            stamps=[datetime.fromisoformat(leg['attempted_at']) for leg in decision.get('legs',[]) if leg.get('attempted_at')]
            if any(timezone.is_naive(stamp) for stamp in stamps):raise ValueError
        except (ValueError,TypeError,AttributeError):
            summary['clock_exclusions']+=1
            continue
        if stamps:
            first=min(stamps)
            if received<=first<=completed:
                samples.append((first-received).total_seconds()*1000)
            else:summary['clock_exclusions']+=1
        else:summary['missing_timing']+=1
    if samples:
        samples.sort()
        summary.update(samples=len(samples),p50_ms=round(samples[math.ceil(len(samples)*.50)-1],1),
                       p95_ms=round(samples[math.ceil(len(samples)*.95)-1],1))
    return summary
