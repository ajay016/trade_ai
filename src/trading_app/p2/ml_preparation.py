"""Bounded metadata inventory and immutable research registration; no training."""
from collections import Counter
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path

from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import WriterLock, atomic_json

MAX_FILES = 256
MAX_FILE_BYTES = 2_000_000
MAX_TOTAL_BYTES = 16_000_000
PATTERNS = (
    ('history/*/manifest.json', 'PROVIDER_SELECTED_HISTORY'),
    ('stop_study/*/plan.json', 'PROVIDER_SELECTED_STOP_STUDY'),
    ('day_audit/*/metadata.json', 'PROVIDER_SELECTED_DAY_AUDIT'),
    ('*/summary.json', 'CAPTURE_SELECTION_UNVERIFIED'),
    ('loops/*/summary.json', 'CAPTURE_SELECTION_UNVERIFIED'),
)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def read_metadata(path):
    before = path.stat()
    if before.st_size > MAX_FILE_BYTES:
        raise ValueError('P2_ML_METADATA_TOO_LARGE')
    with path.open('rb') as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    after = path.stat()
    if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
        raise ValueError('P2_ML_METADATA_CHANGED_DURING_READ')
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError('P2_ML_METADATA_TOO_LARGE')
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError('P2_ML_METADATA_NOT_OBJECT')
    return value, hashlib.sha256(raw).hexdigest(), len(raw)


def inventory(root):
    """Inspect only known P2 metadata, never message bodies, tick arrays or outcomes.

    Market prices do not establish independent sampling: existing history/day jobs
    chose their windows from channel signals. Unknown provenance stays unknown.
    """
    root = Path(root).resolve()
    market = local_path(root, 'data/p2/market')
    result = []; seen = set(); total = 0; truncated = False
    for pattern, category in PATTERNS:
        for path in market.glob(pattern):
            if path in seen:
                continue
            if len(result) >= MAX_FILES:
                truncated = True
                break
            seen.add(path)
            # Reject links outside the workspace before reading any content.
            relative = path.relative_to(root).as_posix()
            local_path(root, relative)
            item = {'path': relative, 'category': category, 'training_eligible': False}
            try:
                size = path.stat().st_size
                if total + min(size, MAX_FILE_BYTES + 1) > MAX_TOTAL_BYTES:
                    truncated = True
                    break
                # Charge failed parses to the bound too; corrupt files cannot
                # turn a bounded scan into unlimited input consumption.
                total += min(size, MAX_FILE_BYTES + 1)
                value, sha, _ = read_metadata(path)
                item['metadata_sha256'] = sha
                # Export only known scalar metadata; do not copy nested signal/spec data.
                if category == 'PROVIDER_SELECTED_HISTORY':
                    count = value.get('manifest', {}).get('signals')
                    if type(count) is int and count >= 0:
                        item['declared_signal_count_not_unique'] = count
                elif category == 'PROVIDER_SELECTED_DAY_AUDIT':
                    for key in ('start', 'end'):
                        at = datetime.fromisoformat(value[key])
                        if at.tzinfo is None:
                            raise ValueError('P2_ML_TIMEZONE_REQUIRED')
                        item[key + '_utc'] = at.astimezone(UTC).isoformat()
                    if item['start_utc'] >= item['end_utc']:
                        raise ValueError('P2_ML_INVALID_INTERVAL')
                    count = value.get('tick_count')
                    if type(count) is int and count >= 0:
                        item['declared_ticks_not_verified'] = count
                elif category == 'CAPTURE_SELECTION_UNVERIFIED':
                    for key in ('started_at', 'ended_at'):
                        if value.get(key):
                            at = datetime.fromisoformat(value[key])
                            if at.tzinfo is None:
                                raise ValueError('P2_ML_TIMEZONE_REQUIRED')
                            item[key + '_utc'] = at.astimezone(UTC).isoformat()
                item['metadata_valid'] = True
            except (ValueError, KeyError, TypeError, AttributeError, OSError):
                # Exception text could contain source content. Export a fixed code only.
                item['metadata_valid'] = False
                item['issue'] = 'METADATA_UNREADABLE_OR_INVALID'
            result.append(item)
        if truncated:
            break
    return {'items': sorted(result, key=lambda r: r['path']), 'metadata_byte_budget_used': total,
            'bounded_scan_complete': not truncated,
            'categories': dict(Counter(r['category'] for r in result)),
            'files_inspected': len(result), 'verified_training_datasets': 0,
            'scope': 'Known P2 market metadata only; not a whole-repository inventory or tick-quality audit'}


def prepare(root, *, now=None):
    root = Path(root).resolve()
    protocol, _, _ = read_metadata(root / 'docs/p2_ml_protocol.json')
    protocol_digest = digest(protocol)
    output = local_path(root, 'data/p2/reports/ml_preparation')
    with WriterLock(local_path(root, '.secrets/p2/ml_preparation.lock')):
        frozen = output / 'protocol.json'
        if frozen.exists():
            registered, _, _ = read_metadata(frozen)
            if registered.get('digest') != digest(registered.get('protocol')):
                raise ValueError('P2_ML_FROZEN_PROTOCOL_CORRUPT')
            if registered['digest'] != protocol_digest:
                raise ValueError('P2_ML_PROTOCOL_CHANGED_REQUIRES_NEW_EXPERIMENT')
        else:
            atomic_json(frozen, {'digest': protocol_digest, 'protocol': protocol})
        sources = inventory(root)
        # This inventory cannot certify a dataset or fabricate decision counts.
        # READY requires a separately built and verified independent episode dataset.
        report = {
            'status': 'NOT_READY', 'generated_at': (now or datetime.now(UTC)).isoformat(),
            'protocol_version': protocol['version'], 'protocol_digest': protocol_digest,
            'inventory': sources, 'training_fits': 0, 'orders_sent': 0,
            'independent_decision_frequency': None,
            'missing_evidence': ['NO_VERIFIED_INDEPENDENT_CALENDAR_DATASET',
                                 'NO_CAUSAL_HOLD_REPLACE_EPISODES',
                                 'NO_SPLIT_SAMPLE_OR_CENSORING_COUNTS',
                                 'NO_COMPLETE_HISTORICAL_BROKER_COST_AND_CONSTRAINT_AUDIT'],
            'conclusion': 'Phase 3 preparation closes NOT_READY. Do not start Phase 4 training. Demo baseline continues unchanged.',
            'next': 'Continue Phase 2 observation. A separately scoped single bounded independent broker-data acquisition can address this gap; no automatic download or P1 reuse.',
        }
        atomic_json(output / 'report.json', report)
        return report
