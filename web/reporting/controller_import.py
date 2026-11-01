"""Read saved files only; never import or call the trading controller/MT5 client."""
from collections import Counter
from datetime import datetime, timedelta, timezone as tz
import hashlib
import json
from pathlib import Path
import re
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import ControllerEvidence

MAX_BYTES = 32 * 1024 * 1024
MAX_ROWS = 50000
OPERATIONS = {'demo_session', 'demo_command', 'demo_controller', 'demo_broker_monitor',
              'group_reconciliation', 'account_report_refresh', 'exit_comparison_report_refresh', 'exit_comparison'}


def stamp(value):
    try:
        at = datetime.fromisoformat(value)
        if timezone.is_naive(at) or at > timezone.now() + timedelta(seconds=30):
            raise ValueError
        return at.astimezone(tz.utc)
    except (ValueError, TypeError, OverflowError):
        raise ValidationError('Invalid controller evidence timestamp') from None


def token(value, pattern=r'[A-Z][A-Z0-9_]{0,99}'):
    return value if isinstance(value, str) and re.fullmatch(pattern, value) else 'DETAILS_SUPPRESSED'


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def load_json(raw):
    try:
        result = json.loads(raw, object_pairs_hook=unique_object)
        if not isinstance(result, dict):
            raise ValueError
        return result
    except (ValueError, UnicodeError):
        raise ValidationError('Malformed controller evidence; no import performed') from None


def collect(root):
    """Bounded stable reads. Partial JSONL tail is deferred, not consumed as evidence."""
    root = Path(root).resolve()
    paths = [('status', root/'reports/demo_controller.json'),
             ('halt', root/'demo/owner_demo/engine.json'), ('recovery', root/'reports/demo_restart.json')]
    logs = sorted((root/'logs').glob('errors-*.jsonl'))
    if len(logs) > 512:
        raise ValidationError('Controller log file bound exceeded')
    paths += [('diagnostic', p) for p in logs]
    rows, warnings, total, lines = [], [], 0, 0
    for kind, path in paths:
        if not path.exists():
            if kind != 'diagnostic': warnings.append('MISSING_' + kind.upper())
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValidationError('Controller source must remain inside its workspace')
        before = path.stat()
        total += before.st_size
        if total > MAX_BYTES:
            raise ValidationError('Controller evidence byte bound exceeded')
        with path.open('rb') as handle:
            raw = handle.read(before.st_size + 1)
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or len(raw) != before.st_size:
            raise ValidationError('Controller source changed during read; retry later')
        if kind == 'diagnostic':
            complete = raw.splitlines(keepends=True)
            if complete and not complete[-1].endswith(b'\n'):
                complete.pop(); warnings.append('INCOMPLETE_LOG_TAIL')
            for line in complete:
                lines += 1
                if lines > MAX_ROWS: raise ValidationError('Controller evidence row bound exceeded')
                data = load_json(line)
                if data.get('operation') not in OPERATIONS:
                    continue  # Shared logs include collectors and research, not just trading.
                locations = data.get('code_locations', [])
                if not isinstance(locations, list): raise ValidationError('Invalid diagnostic locations')
                locations = [v for v in locations if isinstance(v, str) and '..' not in v and
                             re.fullmatch(r'trading_app/[A-Za-z0-9_/]+\.py:[0-9]{1,7}', v)][:8]
                details = {'operation': data['operation'],
                           'error_type': token(data.get('error_type'), r'[A-Za-z][A-Za-z0-9_]{0,79}'),
                           'code_locations': locations}
                for name in ('os_error_number', 'windows_error_number'):
                    value = data.get(name)
                    if type(value) is int and 0 <= value <= 2**31-1: details[name] = value
                rows.append((kind, stamp(data.get('at')), details))
        else:
            data = load_json(raw)
            if kind == 'status':
                details = {'state': token(data.get('state')), 'mode': token(data.get('mode')) if data.get('mode') else 'UNREPORTED',
                           'reason': token(data.get('last_error')) if data.get('last_error') else 'NONE_REPORTED',
                           'orders_enabled': data.get('orders_enabled') is True}
                at = stamp(data.get('heartbeat_at'))
            elif kind == 'recovery':
                details = {'result': token(data.get('status')), 'orders_enabled': data.get('orders_enabled') is True}
                at = stamp(data.get('checked_at'))
            else:
                if type(data.get('halted')) is not bool: raise ValidationError('Invalid saved halt state')
                details = {'halted': data['halted'], 'reason': token(data.get('halt_reason')) if data.get('halt_reason') else 'NONE_REPORTED',
                           'time_basis': 'source_file_modified'}
                at = stamp(datetime.fromtimestamp(before.st_mtime, tz.utc).isoformat())
            rows.append((kind, at, details))
    return rows, sorted(set(warnings)), total


@transaction.atomic
def import_workspace(owner, root):
    # This is explicitly owner-only. Legacy files have no verifiable tenant ID.
    owner = type(owner).objects.select_for_update().get(pk=owner.pk)
    if not owner.is_active or not owner.is_superuser:
        raise ValidationError('Active owner required for workspace diagnostics')
    rows, warnings, size = collect(root)
    added = 0
    for kind, at, payload in rows:
        body = json.dumps([kind, at.isoformat(), payload], sort_keys=True, separators=(',', ':'))
        source = hashlib.sha256(body.encode()).hexdigest()
        if not ControllerEvidence.objects.filter(owner=owner, source_id=source).exists():
            ControllerEvidence(owner=owner, source_id=source, kind=kind, occurred_at=at, payload=payload).save()
            added += 1
    return {'status': 'CONTROLLER_REPORT_IMPORTED', 'source_rows': len(rows), 'new_rows': added,
            'kinds': dict(Counter(r[0] for r in rows)), 'warnings': warnings, 'bytes_read': size,
            'orders_sent': 0, 'controller_changed': False, 'current_process_verified': False}
