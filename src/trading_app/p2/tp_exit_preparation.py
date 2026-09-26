"""Register the runner-exit experiment offline; never certify metadata as training data."""
from datetime import UTC, datetime, timedelta
from html import escape
from pathlib import Path

from trading_app.p2.config import local_path
from trading_app.p2.ml_preparation import digest, inventory, read_metadata
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

PROTOCOL = 'docs/p2_tp_exit_ml_protocol.json'
OUTPUT = 'data/p2/reports/tp_exit_preparation'


def utc(value):
    at = datetime.fromisoformat(value) if isinstance(value, str) else value
    if not isinstance(at, datetime) or at.tzinfo is None or at.utcoffset() is None:
        raise ValueError('P2_EXIT_TIMEZONE_REQUIRED')
    return at.astimezone(UTC)


def calendar_splits(start, end, protocol):
    """Derive boundaries from dates only, before reading any episode outcomes."""
    start, end = utc(start), utc(end)
    if any((at.hour, at.minute, at.second, at.microsecond) != (0, 0, 0, 0)
           for at in (start, end)):
        raise ValueError('P2_EXIT_UTC_MIDNIGHT_REQUIRED')
    days = (end - start).days
    if not protocol['split']['minimum_window_days'] <= days <= protocol['dataset']['maximum_window_days']:
        raise ValueError('P2_EXIT_WINDOW_OUT_OF_BOUNDS')
    boundaries = [start, start + timedelta(days=days * 3 // 5),
                  start + timedelta(days=days * 4 // 5), end]
    return {name: {'start': boundaries[i].isoformat(), 'end': boundaries[i + 1].isoformat()}
            for i, name in enumerate(('train', 'validation', 'test'))}


def episode_split(splits, *, warmup_at, entry_at, actionable_at,
                  last_feature_available_at, outcome_end_at, embargo_minutes):
    """Check chronology only. This does not validate values, costs or independent counts."""
    warmup, entry, action, feature = map(utc, (
        warmup_at, entry_at, actionable_at, last_feature_available_at))
    if not warmup <= entry <= action or feature > action:
        return None, 'INVALID_OR_FUTURE_INFORMATION'
    if outcome_end_at is None:
        return None, 'UNRESOLVED'
    end = utc(outcome_end_at)
    if end < action:
        return None, 'OUTCOME_PRECEDES_DECISION'
    for name in ('train', 'validation', 'test'):
        interval = splits[name]
        lower, upper = utc(interval['start']), utc(interval['end'])
        if name != 'train':
            lower += timedelta(minutes=embargo_minutes)
        # Both branch outcomes and feature warmup stay inside one split. Touching
        # its end is purged, so a later quote cannot leak across the boundary.
        if lower <= warmup and end < upper:
            return name, 'CHRONOLOGY_ONLY_PASSED'
    return None, 'BOUNDARY_OR_EMBARGO_PURGED'


def render(report, protocol):
    missing = ''.join('<li>' + escape(item) + '</li>' for item in report['missing_evidence'])
    features = ''.join('<li>' + escape(item) + '</li>' for item in protocol['features'])
    audit = report.get('source_audit')
    evidence = ''
    if audit:
        rows = []
        for source in audit['sources']:
            window = source.get('coverage', {})
            integrity = source.get('integrity', {})
            rows.append('<tr>' + ''.join('<td>' + escape(str(value)) + '</td>' for value in (
                source['source'], source['status'], window.get('enclosing_calendar_days', 'Unknown'),
                window.get('optimistic_test_calendar_days', 'Unknown'),
                integrity.get('files_verified', 'Not applicable'))) + '</tr>')
        evidence = ('<h2>Saved-source audit: ' + escape(audit['status']) + '</h2><p>'
                    + escape(audit['conclusion']) + '</p><table><tr><th>Source</th><th>Status</th>'
                    '<th>Calendar envelope</th><th>Maximum test calendar days</th><th>File hashes checked</th></tr>'
                    + ''.join(rows) + '</table><p>Required: 30 actual test market dates. Calendar days '
                    'include weekends and gaps, so these are optimistic upper bounds, not observed market dates. '
                    'Hashes do not validate tick prices, fills or costs. Full evidence: '
                    '<a href="source_audit.json">source audit JSON</a>.</p>')
    return f'''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>P2 runner exit: experiment readiness</title>
<style>body{{font:17px system-ui;max-width:950px;margin:32px auto;padding:0 20px;line-height:1.6}}
strong{{color:#913c00}}code{{overflow-wrap:anywhere}}li{{margin:8px 0}}</style>
<h1>P2 runner exit: experiment readiness</h1>
<p><strong>{escape(report['status'])}</strong> — protocol registered; model training has not started.</p>
<p>{escape(report['conclusion'])}</p>
<p>Checked {escape(report['checked_at'])}. Zero fits, zero orders, no broker or Telegram connection.</p>
<h2>The decision</h2><p>{escape(protocol['question'])}</p>
<p>Closing after observing TP1 uses a later executable price. It cannot claim the earlier
TP1 fill. Keeping both targets at TP1 from entry is a different, fixed-policy experiment.</p>
<h2>Missing evidence</h2><ul>{missing}</ul>
{evidence}
<p>Metadata files inspected: {report['inventory']['files_inspected']}. Declared tick or signal
counts do not establish eligible independent training examples. No outcome arrays were read.</p>
<h2>Seven causal inputs</h2><ul>{features}</ul>
<h2>Frozen limits</h2><p>Chronological calendar split 60/20/20; purge crossing episodes;
60-minute embargo. Independent resolved floors: 300 train / 100 validation / 185 test.
At least 30 test market dates. Exact dates remain unbound until an eligible source is selected.</p>
<p>Two model families; six candidate fits, one selected refit, absolute cap twelve.
Always-hold and delayed always-close baselines. One untouched evaluation; rejection or
inconclusive results end the attempt. No automatic extensions or trading changes.</p>
<p>Machine-readable details: <a href="protocol.json">frozen protocol</a>;
<a href="report.json">readiness evidence</a>.</p>
<h2>Monday demo</h2><p>Continue the existing TP1/TP2 demo and TP1-only observer.
This readiness result does not block that session. Daily visible results are research
observations; they do not automatically form an untouched ML holdout.</p></html>'''


def prepare(root, *, now=None, audit_data=False):
    root = Path(root).resolve()
    protocol, _, _ = read_metadata(local_path(root, PROTOCOL))
    output = local_path(root, OUTPUT)
    with WriterLock(local_path(root, '.secrets/p2/tp_exit_preparation.lock')):
        frozen = local_path(root, OUTPUT + '/protocol.json')
        sha = digest(protocol)
        if frozen.exists():
            registered, _, _ = read_metadata(frozen)
            if registered.get('digest') != digest(registered.get('protocol')):
                raise ValueError('P2_EXIT_FROZEN_PROTOCOL_CORRUPT')
            if registered['digest'] != sha:
                raise ValueError('P2_EXIT_PROTOCOL_CHANGED_REQUIRES_NEW_EXPERIMENT')
        else:
            atomic_json(frozen, {'digest': sha, 'protocol': protocol})
        sources = inventory(root)
        # Presence of research artifacts is provenance, not proof of eligibility,
        # causal features or costs. No manifest boolean can turn this into READY.
        report = {
            'status': 'NOT_READY', 'preparation_status': 'PROTOCOL_REGISTERED',
            'checked_at': utc(now or datetime.now(UTC)).isoformat(),
            'protocol_version': protocol['version'], 'protocol_digest': sha,
            'dataset_binding': None, 'training_fits': 0, 'orders_sent': 0,
            'inventory': sources,
            'missing_evidence': [
                'Eligible runner-exit dataset with verified source identity and selection rights',
                'Frozen exact UTC dates and an unexamined final test source',
                'Audited causal TP1 features and delayed-close / hold branch labels',
                'Verified broker costs, executable quotes and order constraints',
                'Independent cluster counts, action balance, censoring and test-date coverage',
                'Independent dataset audit; metadata-only inspection cannot authorize fitting',
            ],
            'conclusion': 'The experiment is specified, but the saved datasets have not been '
                          'audited for this decision. Continue deterministic demo collection; '
                          'do not fit, change trading settings or infer new profitability.',
        }
        if not sources['bounded_scan_complete']:
            report['missing_evidence'].append('Metadata inventory reached its bound; inventory is incomplete')
        if audit_data:
            from trading_app.p2.tp_exit_source_audit import audit_sources
            report['source_audit'] = audit_sources(root, protocol)
            report['preparation_status'] = 'SOURCE_ATTEMPT_CLOSED_NOT_READY'
            report['conclusion'] = report['source_audit']['conclusion']
            atomic_json(local_path(root, OUTPUT + '/source_audit.json'), report['source_audit'])
        atomic_json(local_path(root, OUTPUT + '/report.json'), report)
        temporary = local_path(root, OUTPUT + '/index.html.tmp')
        temporary.write_text(render(report, protocol), encoding='utf-8')
        replace_with_retry(temporary, local_path(root, OUTPUT + '/index.html'))
    return report
