"""Bounded saved-source integrity and calendar feasibility; no outcome/model access."""
from datetime import UTC, datetime, timedelta
import hashlib
import re

from trading_app.p2.config import local_path
from trading_app.p2.ml_preparation import read_metadata

MAX_PAGES = 1464
MAX_BYTES = 4_000_000_000


def coverage(first, last, protocol):
    from trading_app.p2.tp_exit_preparation import calendar_splits, utc
    first, last = utc(first), utc(last)
    if first > last:
        raise ValueError('P2_EXIT_INVALID_SOURCE_INTERVAL')
    # An optimistic enclosing calendar window, NOT a new dataset registration.
    # Partial days and weekends count here: even this upper bound may fail.
    start = first.replace(hour=0, minute=0, second=0, microsecond=0)
    end = last.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    days = (end - start).days
    test_days = days - days * 4 // 5
    splits = None
    if protocol['split']['minimum_window_days'] <= days <= protocol['dataset']['maximum_window_days']:
        splits = calendar_splits(start, end, protocol)
    minimum = protocol['readiness']['minimum_test_market_dates']
    return dict(source_interval_start=first.isoformat(), source_interval_end=last.isoformat(),
                enclosing_calendar_days=days, optimistic_test_calendar_days=test_days,
                required_test_market_dates=minimum,
                calendar_capacity_passes_necessary_bound=test_days >= minimum,
                hypothetical_splits_not_registered=splits,
                interpretation='Calendar days include weekends, partial days and gaps; not verified market dates')


def verify_archive(root, manifest):
    pages = manifest.get('pages')
    if not isinstance(pages, list) or not 1 <= len(pages) <= MAX_PAGES:
        raise ValueError('P2_EXIT_ARCHIVE_PAGE_BOUND')
    seen = set(); total_bytes = total_rows = verified = 0
    for page in pages:
        name = page.get('file', '')
        if not isinstance(name, str) or not re.fullmatch(r'p[0-9]{4}\.npz', name) or name in seen:
            raise ValueError('P2_EXIT_ARCHIVE_FILE_INVALID')
        seen.add(name)
        size, rows, expected = page.get('bytes'), page.get('rows'), page.get('sha256')
        if (type(size) is not int or size < 0 or type(rows) is not int or rows < 0
                or not isinstance(expected, str) or not re.fullmatch('[0-9a-f]{64}', expected)):
            raise ValueError('P2_EXIT_ARCHIVE_METADATA_INVALID')
        total_bytes += size; total_rows += rows
        if total_bytes > MAX_BYTES:
            raise ValueError('P2_EXIT_ARCHIVE_BYTE_BOUND')
        path = local_path(root, 'data/p2/market/independent_v1/' + name)
        before = path.stat()
        if before.st_size != size:
            raise ValueError('P2_EXIT_ARCHIVE_SIZE_MISMATCH')
        sha = hashlib.sha256(); consumed = 0
        with path.open('rb') as stream:
            while chunk := stream.read(min(1024 * 1024, size - consumed + 1)):
                consumed += len(chunk)
                if consumed > size:
                    raise ValueError('P2_EXIT_ARCHIVE_CHANGED_DURING_READ')
                sha.update(chunk)
        after = path.stat()
        if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
            raise ValueError('P2_EXIT_ARCHIVE_CHANGED_DURING_READ')
        if sha.hexdigest() != expected:
            raise ValueError('P2_EXIT_ARCHIVE_HASH_MISMATCH')
        verified += 1
    if total_rows != manifest.get('rows') or total_bytes != manifest.get('payload_bytes'):
        raise ValueError('P2_EXIT_ARCHIVE_TOTAL_MISMATCH')
    return dict(status='HASHES_MATCH', files_verified=verified, bytes_verified=total_bytes,
                declared_rows_reconciled=total_rows, tick_values_revalidated=False)


def audit_sources(root, protocol):
    result = dict(status='CLOSED_NOT_READY', training_fits=0, orders_sent=0, sources=[],
                  limits='Known saved sources only; hashes prove integrity, not price quality or training eligibility')
    sources = [('INDEPENDENT_BROKER', 'data/p2/market/independent_v1/manifest.json'),
               ('VIP_BACKFILL', 'data/p2/reports/vip_history.json')]
    for kind, relative in sources:
        row = dict(source=kind, path=relative)
        try:
            value, sha, _ = read_metadata(local_path(root, relative))
            row['metadata_sha256'] = sha
            if kind == 'INDEPENDENT_BROKER':
                if value.get('selection') != 'CONTIGUOUS_CALENDAR_BROKER_ONLY':
                    raise ValueError('P2_EXIT_SOURCE_SELECTION_MISMATCH')
                row['coverage'] = coverage(value['first_event_at'], value['last_event_at'], protocol)
                row['integrity'] = verify_archive(root, value)
                _, after_sha, _ = read_metadata(local_path(root, relative))
                if after_sha != sha:
                    raise ValueError('P2_EXIT_MANIFEST_CHANGED_DURING_AUDIT')
                # Export only fixed numeric quality fields, never account specs.
                row['reported_quality_not_recomputed'] = {
                    k: value.get('quality', {}).get(k) for k in (
                        'conflicting_same_timestamp', 'gaps_over_5_seconds', 'empty_pages')
                    if type(value.get('quality', {}).get(k)) is int}
                row['remaining'] = ['NO_REGISTERED_RUNNER_SETUP_OR_EPISODES',
                                    'HISTORICAL_COSTS_AND_QUALITY_NOT_AUDITED',
                                    'NO_VERIFIED_UNTOUCHED_EXIT_HOLDOUT']
            else:
                # Requested window is an upper bound, not proof messages existed
                # throughout it; no raw messages or old outcome report is opened.
                row['coverage'] = coverage(value['from_utc'], value['until_utc'], protocol)
                row['coverage']['basis'] = 'REQUESTED_HISTORY_ENVELOPE_NOT_PRICE_COVERAGE'
                row['remaining'] = ['ALREADY_INSPECTED_COHORT_NOT_UNTOUCHED_TEST',
                                    'NO_VERIFIED_TRAINING_ELIGIBILITY',
                                    'ORIGINAL_RECEIPTS_AND_COSTS_NOT_VERIFIED']
            if not row['coverage']['calendar_capacity_passes_necessary_bound']:
                row['remaining'].insert(0, 'INSUFFICIENT_TEST_CALENDAR_CAPACITY')
            row['status'] = 'NOT_READY'
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
            code = str(error)
            row['status'] = 'UNAVAILABLE_OR_INVALID'
            row['error'] = code if re.fullmatch(r'P2_[A-Z0-9_]+', code) else 'P2_EXIT_SOURCE_UNAVAILABLE_OR_INVALID'
        result['sources'].append(row)
    result['conclusion'] = ('No known saved source qualifies for this frozen experiment. '
        'Close this source attempt without fitting, changing dates or downloading more data. '
        'Continue Phase 2 demo evidence; revisit ML only with a genuinely new eligible source.')
    result['checked_at'] = datetime.now(UTC).isoformat()
    return result
