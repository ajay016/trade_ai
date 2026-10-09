"""Bounded cached-report cleanup; financial journals are never cleanup targets."""
import json
import time
from pathlib import Path

from trading_app.p2.config import local_path
from trading_app.p2.storage.diagnostics import log_directory, record_error

MARKER = 'cleanup.pending.json'
LIVE_NAMES = ('live_shadow','stop_study','entry_delay','entry_distance','opposite_signals',
              'day_audit','provider_comparison','vip_study','vip_timeline',
              'exit_comparison','management_audit')
BASE_FILES = ('index.html','report.json','binding.json')


def files_for(name):
    base = BASE_FILES + tuple(f'case_{i:02d}.png' for i in range(1,6)) if name=='signal_paths' else BASE_FILES
    return tuple(n+s for n in base for s in ('','.tmp'))


def clear(directory):
    directory=Path(directory)
    if directory.name not in (*LIVE_NAMES,'signal_paths'):
        raise ValueError('P2_CACHE_DIRECTORY_INVALID')
    marker=local_path(directory,MARKER)
    was_pending=marker.exists()
    pending=[]
    for name in files_for(directory.name):
        target=local_path(directory,name)
        for attempt in range(3):
            try:
                target.unlink(missing_ok=True)
                break
            except OSError as error:
                error.p2_path=target;error.p2_operation='cached_report_unlink'
                # A sharing/lock violation is recoverable. Access control, disk,
                # path and financial-write errors are NOT silently swallowed.
                if getattr(error,'winerror',None) not in (32,33):
                    record_error(log_directory(target),'cached_report_unlink',error)
                    raise
                if attempt<2:
                    time.sleep(.02*(attempt+1))
                    continue
                pending.append(name)
                if not was_pending:
                    record_error(log_directory(target),'cached_report_cleanup_deferred',error)
    if pending:
        # Commit cleanup debt BEFORE permitting the journal mutation. Restart
        # retries these fixed filenames; message text/credentials never enter it.
        from trading_app.p2.storage.journal import atomic_json
        value={'status':'REPORT_UNAVAILABLE_CLEANUP_PENDING','files':pending}
        if not was_pending or json.loads(marker.read_text())!=value:
            atomic_json(marker,value)
        return False
    try:
        marker.unlink(missing_ok=True)
    except OSError as error:
        error.p2_path=marker;error.p2_operation='cached_report_marker_unlink'
        if getattr(error,'winerror',None) not in (32,33):raise
        return False
    return True


def pending(journal_path, *, retry=False):
    path=Path(journal_path)
    if path.name!='journal.jsonl' or path.parent.name!='raw' or path.parent.parent.name!='p2':
        return []
    result=[]
    for name in (*LIVE_NAMES,'signal_paths'):
        directory=local_path(path.parent.parent,'reports/'+name)
        if local_path(directory,MARKER).exists():
            if not retry or not clear(directory):result.append(name)
    return result
