"""Explain saved quote quality without connecting or inferring missing prices."""

from collections import Counter

from trading_app.p2.shadow.inputs import timestamp
from trading_app.p2.shadow.quote_capture import materialize, read_log


def inspect_readiness(directory):
    """Reverify the raw log/export and expose only whitelisted diagnostic facts."""
    report = materialize(directory)
    rows, _, _ = read_log(directory)
    samples = [row['payload'] for row in rows if row['kind'] == 'SAMPLE']
    ages = [(timestamp(s['received_at']) - timestamp(s['event_at'])).total_seconds()
            for s in samples if s.get('event_at')]
    reasons = list(report['issues'])
    if not report['quotes_exported']:
        reasons.append('NO_CLEAN_QUOTE_EXPORT')
    if report['distinct_quotes'] < 2:
        reasons.append('SOURCE_ADVANCEMENT_NOT_ESTABLISHED')
    # This is an inspection of that window, never a certificate of current
    # connectivity. Historical logs lack connection observations; keep unknowns.
    connections = Counter('CONNECTED' if s.get('terminal_connected') is True else
                          'DISCONNECTED' if s.get('terminal_connected') is False else
                          'UNKNOWN' for s in samples)
    def clocks(sample):
        return {key: sample.get(key) for key in
                ('received_at', 'event_at', 'original_source_at', 'source_clock_offset_seconds')}
    return {
        'status': 'P2_CAPTURE_WINDOW_READY' if not reasons else 'P2_CAPTURE_WINDOW_REQUIRES_REVIEW',
        'run_id': report['run_id'], 'capture_digest': report['capture_digest'],
        'started_at': report['started_at'], 'ended_at': report['ended_at'],
        'samples': len(samples), 'distinct_quotes': report['distinct_quotes'],
        'quality_counts': dict(Counter(s['quality'] for s in samples)),
        'connection_counts': dict(connections), 'reasons': sorted(set(reasons)),
        'source_clock': report['source_clock'],
        'first_sample_clocks': clocks(samples[0]) if samples else None,
        'last_sample_clocks': clocks(samples[-1]) if samples else None,
        'source_age_seconds_min': min(ages) if ages else None,
        'source_age_seconds_max': max(ages) if ages else None,
        'quotes_exported': report['quotes_exported'],
        'scope': 'SAVED_CAPTURE_WINDOW_ONLY_NOT_CURRENT_CONNECTION',
        'telegram_coverage_verified': False, 'shadow_settings_verified': False,
        'orders_enabled': False,
    }
