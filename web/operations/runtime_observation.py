"""Minimal status shared by a paired Windows worker and its Linux gateway."""
from datetime import datetime, timedelta
import json


def valid(value, account, now):
    if not isinstance(value, dict) or value.get('account_id') != str(account):
        return False
    if value.get('state') not in ('RUNNING', 'EXECUTION_PAUSED', 'WAITING_FOR_GATEWAY',
                                  'WAITING_FOR_MT5', 'FAILED', 'STOPPED'):
        return False
    if type(value.get('epoch')) is not int or not 0 < value['epoch'] < 2**63:
        return False
    try:
        stamp = datetime.fromisoformat(value['heartbeat_at'])
        return timedelta(0) <= now - stamp < timedelta(seconds=45)
    except (KeyError, ValueError, TypeError, OverflowError):
        return False


def observation(root, account, now):
    """Copy only the four public activity fields from this account's own file."""
    path = root / 'workspaces' / account / 'runtime.json'
    try:
        if path.resolve() != path or path.stat().st_size > 65536:
            return None
        with path.open('rb') as stream:
            data = json.loads(stream.read(65537))
        if valid(data, account, now):
            return {key:data[key] for key in ('account_id', 'state', 'epoch', 'heartbeat_at')}
    except (OSError, RuntimeError, ValueError):
        pass
    return None
