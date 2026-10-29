"""Saved-status observations, not inferred controller uptime or broker inquiries."""
from collections import Counter
import re

from trading_app.p2.demo.acceptance import healthy_sample, inline_validation_ready
from trading_app.p2.shadow.inputs import timestamp


def safe_stamp(value):
    try:
        return timestamp(value).isoformat()
    except (TypeError, ValueError, AttributeError):
        return None


def observe(controller, now):
    heartbeat = safe_stamp(controller.get('heartbeat_at'))
    reconciled = safe_stamp(controller.get('last_reconciled_at'))
    age = (now-timestamp(heartbeat)).total_seconds() if heartbeat else None
    state = controller.get('state')
    if heartbeat is None:
        status = 'STATUS_UNAVAILABLE'
    elif age < 0:
        status = 'CLOCK_WARNING'
    elif age > 30:
        status = 'STALE_STATUS'
    elif state == 'FAILED' or controller.get('mode') == 'HALTED':
        status = 'HALTED'
    elif state == 'STOPPED':
        status = 'STOPPED'
    elif controller.get('mode') == 'EXECUTION_PAUSED':
        status = 'EXECUTION_PAUSED'
    elif controller.get('mode') == 'WAITING_FOR_MT5':
        status = 'WAITING_FOR_MT5'
    elif inline_validation_ready(controller, now):
        status = 'READY_FOR_SIGNAL_VALIDATION'
    elif healthy_sample(controller, now):
        status = 'READY'
    else:
        status = 'NOT_READY'
    error = controller.get('last_error')
    # Never copy exception text, credentials, account IDs or arbitrary status
    # fields into the history/page. Unknown strings receive fixed labels.
    error = (error if isinstance(error, str) and re.fullmatch(r'P2_[A-Z0-9_]{1,96}', error)
             else 'ERROR_DETAILS_SUPPRESSED' if error else None)
    reason = error or status
    if status == 'NOT_READY' and not error:
        if controller.get('quote_quality') != 'OK':
            reason = 'QUOTE_NOT_READY'
        elif reconciled is None or not 0 <= (now-timestamp(reconciled)).total_seconds() <= 30:
            reason = 'RECONCILIATION_NOT_RECENT'
        elif controller.get('mode') == 'WAITING_FOR_FRESH_SHADOW':
            reason = 'FRESH_SHADOW_REQUIRED'
        elif controller.get('orders_enabled') is not True:
            reason = 'ORDERS_DISABLED'
    return {'observed_at': now.isoformat(), 'heartbeat_at': heartbeat,
            'last_reconciled_at': reconciled, 'session_started_at': safe_stamp(controller.get('started_at')),
            'status': status, 'orders_enabled': controller.get('orders_enabled') is True,
            'error': error, 'reason': reason}


def add_observation(points, controller, now, phase_start):
    if now < timestamp(phase_start):
        raise ValueError('P2_ACCEPTANCE_START_IN_FUTURE')
    result = list(points)
    point = observe(controller, now)
    if result:
        previous = result[-1]
        last = timestamp(previous['observed_at'])
        if now < last:
            raise ValueError('P2_ACCEPTANCE_OBSERVER_CLOCK_REGRESSION')
        # Keep state/error/session transitions even inside a sampling minute.
        fields = ('status', 'reason', 'session_started_at', 'orders_enabled')
        if now.replace(second=0, microsecond=0) == last.replace(second=0, microsecond=0) and all(
                point[k] == previous[k] for k in fields):
            return result
    if len(result) >= 50000:
        raise ValueError('P2_ACCEPTANCE_HEALTH_BOUND_REACHED')
    result.append(point)
    return result


def summarize_health(points, phase_start):
    timeline = []
    previous = None
    counts = Counter()
    gaps = 0
    for point in points:
        at = timestamp(point['observed_at'])
        before = timestamp(previous['observed_at']) if previous else timestamp(phase_start)
        if at < before:
            raise ValueError('P2_ACCEPTANCE_HEALTH_CHRONOLOGY_INVALID')
        # The watcher may have been stopped while trading continued. Gaps are
        # explicitly unknown; they never become downtime or healthy uptime.
        gap = (at-before).total_seconds()
        if gap > 90:
            timeline.append({'status': 'UNOBSERVED', 'first_observed_at': before.isoformat(),
                'last_observed_at': at.isoformat(), 'observations': 0, 'error': None,
                'reason': 'NO_DETAILED_HEALTH_OBSERVATIONS'})
            gaps += 1
        counts[point['status']] += 1
        same = previous and gap <= 90 and all(point[k] == previous[k] for k in (
            'status', 'reason', 'session_started_at', 'orders_enabled'))
        if same:
            timeline[-1]['last_observed_at'] = point['observed_at']
            timeline[-1]['observations'] += 1
        else:
            timeline.append({'status': point['status'], 'first_observed_at': point['observed_at'],
                'last_observed_at': point['observed_at'], 'observations': 1, 'error': point['error'],
                'reason': point['reason']})
        previous = point
    return {'observation_count': len(points), 'sample_counts': dict(counts),
            'unobserved_intervals': gaps, 'timeline': timeline,
            'interpretation': 'SAMPLED_STATUS_ONLY_GAPS_ARE_UNKNOWN_NOT_PROVEN_DOWNTIME'}
