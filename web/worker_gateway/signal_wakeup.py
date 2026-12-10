"""Short-lived per-account hints. The database remains the authoritative queue."""
import asyncio
from collections import defaultdict
from contextlib import contextmanager
from threading import Lock

_waiters = defaultdict(set)
_lock = Lock()


@contextmanager
def waiting(account_id):
    event = asyncio.Event()
    waiter = (asyncio.get_running_loop(), event)
    with _lock:
        _waiters[account_id].add(waiter)
    try:
        yield event
    finally:
        with _lock:
            _waiters[account_id].discard(waiter)
            if not _waiters[account_id]:
                del _waiters[account_id]


def notify(account_ids):
    with _lock:
        targets = [w for key in account_ids for w in _waiters.get(key, ())]
    for loop, event in targets:
        try:
            loop.call_soon_threadsafe(event.set)
        except RuntimeError:
            pass  # Gateway shutdown. The committed receipt remains claimable.
