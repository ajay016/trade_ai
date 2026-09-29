"""Fixed-file privacy invalidation for the live-capture shadow report."""

import json
from pathlib import Path
from trading_app.p2.config import local_path


def folder(path, name='live_shadow'):
    path=Path(path)
    if path.name!='journal.jsonl' or path.parent.name!='raw' or path.parent.parent.name!='p2':
        return None
    return local_path(path.parent.parent,'reports/'+name)


def invalidate(path):
    for name in ('live_shadow','stop_study','entry_delay','entry_distance','opposite_signals','day_audit','provider_comparison','vip_study','vip_timeline','exit_comparison','management_audit'):
        _invalidate(path,name)


def _invalidate(path,name):
    directory=folder(path,name)
    if directory is None or not directory.exists():
        return
    for name in ('index.html','report.json','binding.json'):
        for suffix in ('','.tmp'):
            item=local_path(directory,name+suffix)
            if item.exists():
                item.unlink()


def reconcile(path,source):
    for name in ('live_shadow','stop_study','entry_delay','entry_distance','opposite_signals','day_audit','provider_comparison','vip_study','vip_timeline','exit_comparison','management_audit'):
        _reconcile(path,source,name)


def _reconcile(path,source,name):
    directory=folder(path,name)
    if directory is None or not directory.exists():
        return
    try:
        binding=local_path(directory,'binding.json')
        if binding.stat().st_size>10000:
            raise ValueError()
        valid=json.loads(binding.read_text())['source_fingerprint']==source
    except (OSError,ValueError,KeyError,TypeError):
        valid=False
    if not valid:
        _invalidate(path,name)
