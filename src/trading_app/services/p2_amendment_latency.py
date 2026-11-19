"""Report observed protection-amendment latency from local journals and ledgers."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from math import ceil, isfinite
from pathlib import Path

from trading_app.p2.signals.evidence_audit import amendment_timing, instant
from trading_app.services.p2_day_audit import snapshot


def distribution(samples):
    ordered = sorted(samples)
    if not ordered:
        return {'n': 0}
    return {'n': len(ordered), 'p50': ordered[ceil(len(ordered) * .50) - 1],
            'p95': ordered[ceil(len(ordered) * .95) - 1], 'max': ordered[-1]}


def quarter_hour(received):
    return received.replace(minute=received.minute // 15 * 15, second=0, microsecond=0)


def summary(metrics):
    result = {}
    for key, values in sorted(metrics.items()):
        signed = key.endswith('_confirmation_to_deadline')
        measured = [v for v in values if type(v) in (int, float) and isfinite(v) and (signed or v >= 0)]
        result[key] = dict(distribution(measured), unavailable=len(values) - len(measured))
    return result


def measure(workspaces, start, end):
    """Dates are inclusive UTC receipt dates. All joins stay inside each workspace."""
    if start > end:
        raise ValueError('Start date must be on or before end date')
    traffic = defaultdict(set)
    batches = Counter()
    batch_reasons = Counter()
    outcomes = Counter()
    quarter_metrics = defaultdict(lambda: defaultdict(list))
    coverage = Counter()
    seen_paths = set()
    for path in workspaces:
        path = path.resolve()
        if path in seen_paths:
            continue
        seen_paths.add(path)
        rows, _ = snapshot(path / 'messages.jsonl')
        for row in rows.values():
            obs = row['observation']
            if obs['capture_mode'] != 'LIVE_CAPTURE':
                continue
            received = instant(obs['observed_at'])
            if start <= received.date() <= end:
                traffic[quarter_hour(received)].add((row['provider_id'], row['key']))

        provisional = path / 'native.provisional.json'
        if not provisional.is_file():
            coverage['workspaces_without_details_ledger'] += 1
            continue
        details = json.loads(provisional.read_text(encoding='utf-8'))['details']
        native = path / 'native.management.json'
        actions = json.loads(native.read_text(encoding='utf-8'))['actions'] if native.is_file() else {}
        if not native.is_file():
            coverage['workspaces_without_management_ledger'] += 1
        for key, detail in details.items():
            row = rows.get(detail.get('revision'))
            if not row or row['key'] != key:
                coverage['unlinked_details_all_dates'] += 1
                continue
            obs = row['observation']
            received = instant(obs['observed_at'])
            if obs['capture_mode'] != 'LIVE_CAPTURE' or not start <= received.date() <= end:
                continue
            timings = amendment_timing(detail, [row], actions)
            if not timings:
                coverage['details_without_amendments_in_window'] += 1
                continue
            quarter = quarter_hour(received)
            batches[quarter] += 1
            if detail.get('reason'):
                batch_reasons[detail['reason']] += 1
            metrics = quarter_metrics[quarter]
            # One preparation per account/batch, including batches whose legs both expired.
            metrics['receipt_to_prepared'].append(timings[0]['receipt_to_prepared_ms'])
            metrics['receipt_to_handler'].append(timings[0]['receipt_to_handler_ms'])
            for stage in ('guard_and_reconcile', 'resolve_allocations', 'checked_snapshot', 'build_operations'):
                metrics[stage].append(detail.get('preparation_ms', {}).get(stage))
            for leg in timings:
                prefix = 'tp' + str(leg['allocation']) + '_'
                outcomes[prefix + (leg['outcome'] or 'NO_SAVED_OUTCOME')] += 1
                for stage in ('preview', 'prepared_to_intent', 'intent_to_confirmation', 'confirmation_to_deadline'):
                    metrics[prefix + stage].append(leg[stage + '_ms'])
    all_metrics = defaultdict(list)
    for metrics in quarter_metrics.values():
        for name, values in metrics.items():
            all_metrics[name].extend(values)

    def busiest(quarters):
        if quarters:
            quarter = min(quarters, key=lambda q: (-len(traffic[q]), -batches[q], q))
            return {'start_utc': quarter.isoformat(), 'distinct_messages': len(traffic[quarter]),
                    'account_batches': batches[quarter], 'milliseconds': summary(quarter_metrics.get(quarter, {}))}

    return dict(start_utc=str(start), end_utc_inclusive=str(end), workspaces=len(seen_paths),
                account_batches=sum(batches.values()), busiest_observed_quarter_hour=busiest(traffic),
                busiest_quarter_with_amendments=busiest(batches),
                allocation_outcomes=dict(sorted(outcomes.items())), batch_reasons=dict(sorted(batch_reasons.items())),
                coverage=dict(coverage),
                milliseconds=summary(all_metrics))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--root', type=Path, default=Path('data/product_platform/account_runtime/workspaces'))
    source.add_argument('--workspace', type=Path, action='append', help='Measure only this account directory (repeatable)')
    parser.add_argument('--start', type=date.fromisoformat, required=True)
    parser.add_argument('--end', type=date.fromisoformat, required=True)
    args = parser.parse_args()
    paths = args.workspace or sorted(j.parent for j in args.root.glob('*/messages.jsonl'))
    if not paths:
        parser.error('No account journals found under --root')
    if any(not (path / 'messages.jsonl').is_file() for path in paths):
        parser.error('An account workspace is missing its messages.jsonl journal')
    if args.start > args.end:
        parser.error('--start must be on or before --end')
    print(json.dumps(measure(paths, args.start, args.end), indent=2))


if __name__ == '__main__':
    main()
