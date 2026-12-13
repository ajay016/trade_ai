"""Bounded per-account subprocesses; independent of the legacy demo controller."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from django.conf import settings
from django.db import connection
from django.utils import timezone
from .fleet import place, claim, finish
from .models import WorkerHost, AccountWorker


def run_probe(job, *, timeout=15):
    python = Path(sys.executable) if job['mode'] == 'simulation' else settings.BASE_DIR.parent/'venv/Scripts/python.exe'
    # Child processes receive no DB password, web signing keys or broker secrets
    # through environment/argv. Only an identity HMAC key is passed on stdin.
    env = {k:v for k,v in os.environ.items() if k.upper() in
           {'SYSTEMROOT','WINDIR','PATH','TEMP','TMP','USERPROFILE','APPDATA','LOCALAPPDATA','PROGRAMDATA'}}
    env['PYTHONUTF8'] = '1'
    try:
        completed = subprocess.run([str(python), str(Path(__file__).with_name('fleet_probe.py'))],
            input=json.dumps({'job':job, 'key':settings.ACCOUNT_FINGERPRINT_KEY if job['mode']=='mt5_readonly' else ''}),
            text=True, capture_output=True, timeout=timeout, env=env,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if completed.returncode:
            return {'status':'WORKER_CRASH', 'orders_sent':0}
        return json.loads(completed.stdout)
    except subprocess.TimeoutExpired:
        # subprocess.run kills and reaps only its child on timeout, never MT5 or
        # another user's worker. This reader cannot leave an uncertain order.
        return {'status':'WORKER_TIMEOUT', 'orders_sent':0}
    except (OSError, ValueError):
        return {'status':'WORKER_CRASH', 'orders_sent':0}


def tick(host_id, *, runner=run_probe):
    lock = int.from_bytes(hashlib.sha256(('fleet-host:'+str(host_id)).encode()).digest()[:8], 'big', signed=True)
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_try_advisory_lock(%s)', [lock])
        if not cursor.fetchone()[0]:
            return {'status':'HOST_BUSY', 'orders_sent':0}
    try:
        host = WorkerHost.objects.get(pk=host_id)
        if not host.enabled:
            return {'status':'HOST_DISABLED', 'orders_sent':0}
        now = timezone.now()
        WorkerHost.objects.filter(pk=host_id).update(heartbeat_at=now)
        assigned = place(host_id, at=now)
        # One wave per tick bounds duration and DB-connection use independently of
        # account count. Order by due time so frequent failures cannot starve peers.
        jobs = []
        query = AccountWorker.objects.filter(slot__host_id=host_id).exclude(state='blocked').order_by('next_attempt_at', 'created_at')
        for account_id in query.values_list('account_id', flat=True):
            job = claim(account_id, host_id, at=now)
            if job:
                jobs.append(job)
                if len(jobs) >= host.concurrency:
                    break
        results = []
        with ThreadPoolExecutor(max_workers=host.concurrency) as pool:
            futures = {pool.submit(runner, job):job for job in jobs}
            for future in as_completed(futures):
                job = futures[future]
                try:
                    result = future.result()
                except Exception:
                    result = {'status':'WORKER_CRASH', 'orders_sent':0}
                accepted = finish(job, result)
                # Report only the validated persisted code, not arbitrary child text.
                saved = AccountWorker.objects.get(pk=job['account'])
                results.append({'account':job['account'], 'code':saved.code, 'accepted':accepted})
        WorkerHost.objects.filter(pk=host_id).update(heartbeat_at=timezone.now())
        return {'status':'READ_ONLY_TICK', 'assigned':assigned, 'checked':len(results), 'results':results, 'orders_sent':0}
    finally:
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_unlock(%s)', [lock])
