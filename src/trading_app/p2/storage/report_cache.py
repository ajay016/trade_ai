"""Known-file report cache, invalidated before source mutations; no recursive deletes."""

import hashlib
import json
from pathlib import Path

from trading_app.p2.config import local_path
from trading_app.p2.storage.cache_cleanup import clear, MARKER

FILES = ('index.html','report.json','binding.json',*(f'case_{i:02d}.png' for i in range(1,6)))


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()


def directory(journal_path):
    path = Path(journal_path)
    if path.name!='journal.jsonl' or path.parent.name!='raw' or path.parent.parent.name!='p2':
        return None
    return local_path(path.parent.parent,'reports/signal_paths')


def invalidate(journal_path):
    folder = directory(journal_path)
    if folder is None or not folder.exists():
        return
    clear(folder)


def reconcile(journal_path, source, replay):
    folder = directory(journal_path)
    if folder is None or not folder.exists():
        return
    try:
        path = local_path(folder,'binding.json')
        if path.stat().st_size>10000:
            raise ValueError()
        binding=json.loads(path.read_text(encoding='utf-8'))
        valid=(not local_path(folder,MARKER).exists() and
               binding['source_fingerprint']==source and binding['replay_digest']==digest(replay))
    except (OSError,ValueError,KeyError,TypeError):
        valid=False
    if not valid:
        invalidate(journal_path)
