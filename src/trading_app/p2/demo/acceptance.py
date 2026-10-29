"""Read-only operational evidence summary. Never promotes or sends trades."""
from collections import Counter, defaultdict
from datetime import timedelta, timezone
from decimal import Decimal

from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.demo.signal_audit import signal_detail

LOCAL = timezone(timedelta(hours=6))
TERMINAL = {'CLOSED', 'CANCELED', 'EXPIRED', 'REJECTED'}


def signed(value):
    if value is None or isinstance(value, bool):
        raise ValueError('P2_ACCEPTANCE_AMOUNT_UNKNOWN')
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError('P2_ACCEPTANCE_AMOUNT_UNKNOWN')
    return result


def inline_validation_ready(controller, now):
    """Recognize the current first-signal path without claiming orders are enabled."""
    try:
        return (controller.get('controller_version') == 'signal-risk-5'
                and controller.get('mode') == 'WAITING_FOR_FRESH_SHADOW'
                and controller.get('orders_enabled') is False
                and controller.get('fresh_signal_shadow_verified') is False
                and controller.get('owner_approved') is True
                and controller.get('telegram_connected_once') is True
                and controller.get('stop_requested') is False
                and controller.get('group_reservations', {}).get('status') == 'RECONCILED'
                and controller.get('state') in {'CONNECTED_IDLE', 'RECORDING'}
                and controller.get('quote_quality') == 'OK'
                and not controller.get('last_error')
                and 0 <= (now-timestamp(controller['heartbeat_at'])).total_seconds() <= 30
                and 0 <= (now-timestamp(controller['last_reconciled_at'])).total_seconds() <= 30
                and 0 <= (now-timestamp(controller['last_telegram_roundtrip_at'])).total_seconds() <= 45)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def healthy_sample(controller, now):
    """Only an actually observed recent heartbeat counts; never infer overnight uptime."""
    try:
        return (controller.get('state') in {'CONNECTED_IDLE', 'RECORDING'}
                and controller.get('quote_quality') == 'OK'
                # Version 5 validates and executes the same eligible receipt.
                # Waiting for it is observation time, not an executed order.
                and (controller.get('orders_enabled') is True or inline_validation_ready(controller, now))
                and controller.get('mode') not in {'HALTED', 'WAITING_FOR_MT5', 'EXECUTION_PAUSED'}
                and controller.get('stop_requested') is not True
                and not controller.get('last_error')
                and 0 <= (now-timestamp(controller['heartbeat_at'])).total_seconds() <= 30
                and 0 <= (now-timestamp(controller['last_reconciled_at'])).total_seconds() <= 30)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def add_sample(samples, controller, now, phase_start):
    result = list(samples)
    if not healthy_sample(controller, now) or timestamp(controller['heartbeat_at']) < timestamp(phase_start):
        return result
    sample = {k: controller.get(k) for k in ('heartbeat_at', 'started_at', 'last_reconciled_at',
                                           'balance_usd', 'equity_usd', 'realized_net_usd')}
    minute = timestamp(sample['heartbeat_at']).replace(second=0, microsecond=0)
    if result and minute <= timestamp(result[-1]['heartbeat_at']).replace(second=0, microsecond=0):
        return result
    if len(result) >= 50000:
        raise ValueError('P2_ACCEPTANCE_SAMPLE_BOUND_REACHED')
    result.append(sample)
    return result


def summarize(rows, engine, native, controller, samples, *, phase_start, settings_digest,
              now, retention_days, halt_marker=False,receipt_window=False):
    start = timestamp(phase_start)
    if start > now:
        raise ValueError('P2_ACCEPTANCE_START_IN_FUTURE')
    cutoff = now-timedelta(days=retention_days)
    issues = set(); needs = []; outcomes = Counter(); groups = defaultdict(list)
    for row in rows.values():
        obs = row['observation']
        # Prospective admission follows actual receipt, including a fresh signal
        # published just before the window began. Never backdate its receipt.
        stamp=obs.get('observed_at') if receipt_window else obs.get('published_at')
        if stamp and max(start, cutoff) <= timestamp(stamp) <= now:
            groups[row['key']].append(row)
    counts = Counter(); timeline = []
    for key, versions in groups.items():
        # Prefer original live receipt, not a later edited/backfilled snapshot.
        row = min(versions, key=lambda r: (not (r['observation']['capture_mode']=='LIVE_CAPTURE'
                  and r['observation']['kind']=='NEW'), r['observation']['observed_at']))
        obs = row['observation']
        parsed = parse_observation(observation_from_row(row), row['provider_id'], row['revision'])
        if parsed.status != 'PARSED' or parsed.action != 'NEW_SIGNAL':
            continue
        counts['initial_signals_in_retained_window'] += 1
        timeline.append(signal_detail(row, parsed, engine, native, now))
        if obs['capture_mode'] != 'LIVE_CAPTURE' or obs['kind'] != 'NEW':
            counts['history_only_initials'] += 1
            continue
        counts['live_initials'] += 1
        decision = row.get('demo_decision')
        if not decision:
            age = (now-timestamp(obs['observed_at'])).total_seconds()
            counts['decisions_in_flight' if age <= 30 else 'missing_decisions'] += 1
            continue
        counts['recorded_decisions'] += 1
        outcomes[decision['outcome']] += 1
        if decision.get('settings_digest') != settings_digest:
            issues.add('DECISION_SETTINGS_MISMATCH')
        if decision['outcome'] in {'OPEN_PAIR', 'PENDING_PAIR'} and fingerprint(key) not in engine.get('signals', {}):
            issues.add('EXECUTION_DECISION_WITHOUT_ENGINE_RECORD')

    attempts = native.get('attempts', {}); records = engine.get('signals', {})
    if engine.get('halted') or halt_marker:
        issues.add('EXECUTION_HALTED')
    for state in (engine, native):
        if state and state.get('settings_digest') != settings_digest:
            issues.add('LEDGER_SETTINGS_MISMATCH')
    # Validate one-to-one mapping over the entire account, including legacy risk.
    mapped = set(); tickets = set(); phase_attempts = {}; legacy_attempts = {}
    for key, attempt in attempts.items():
        if attempt['request'].get('client_key') != key:
            issues.add('CLIENT_KEY_MISMATCH')
        ticket = attempt.get('order_ticket')
        if ticket and ticket in tickets:
            issues.add('DUPLICATE_BROKER_ORDER')
        if ticket:
            tickets.add(ticket)
        target = phase_attempts if timestamp(attempt['attempted_at']) >= start else legacy_attempts
        target[key] = attempt
        evidence = attempt.get('evidence', {})
        status = attempt.get('status')
        if status not in TERMINAL | {'FILLED', 'PENDING'} or evidence.get('status') != status:
            issues.add('UNRESOLVED_NATIVE_ATTEMPT')
        if evidence.get('client_key') != key:
            issues.add('EVIDENCE_CLIENT_MISMATCH')
        if status in TERMINAL and evidence.get('history_verified') is not True:
            issues.add('TERMINAL_HISTORY_NOT_VERIFIED')
        if status == 'PENDING' and evidence.get('pending_verified') is not True:
            issues.add('PENDING_NOT_VERIFIED')

    pair_counts = Counter(dict.fromkeys(('attempted_signal_pairs','complete_closed_pairs',
        'market_closed_pairs','pending_closed_pairs','active_pairs','retired_not_complete_pairs',
        'partial_or_unresolved_pairs'),0))
    for signal_key, record in records.items():
        legs = record.get('legs', [])
        members = []
        for leg in legs:
            key = leg['request']['client_key']; attempt = attempts.get(key)
            if key in mapped or not attempt or attempt['request'] != leg['request']:
                issues.add('ENGINE_NATIVE_MAPPING_MISMATCH')
            mapped.add(key)
            if attempt:
                members.append(attempt)
        if any(l['request']['client_key'] in phase_attempts for l in legs):
            pair_counts['attempted_signal_pairs'] += 1
            statuses = [a.get('status') for a in members]
            allocations = [l['request'].get('allocation') for l in legs]
            complete = (len(legs)==2 and sorted(allocations)==[1, 2] and len(members)==2
                        and all(a['request'].get('signal_key')==signal_key and a['request']['client_key'] in phase_attempts for a in members))
            if (complete and statuses == ['CLOSED', 'CLOSED'] and record.get('state')=='SETTLED'
                    and all(a.get('evidence',{}).get('history_verified') is True for a in members)):
                pair_counts['complete_closed_pairs'] += 1
                kind = 'pending' if all(a['request'].get('entry_kind')=='LIMIT' for a in members) else 'market'
                pair_counts[kind+'_closed_pairs'] += 1
            elif any(s in {'FILLED', 'PENDING'} for s in statuses):
                pair_counts['active_pairs'] += 1
            elif complete and all(s in TERMINAL for s in statuses):
                pair_counts['retired_not_complete_pairs'] += 1
            else:
                pair_counts['partial_or_unresolved_pairs'] += 1
            if record.get('state')=='REQUIRES_REVIEW':
                issues.add('PAIR_REQUIRES_REVIEW')
    if mapped != set(attempts):
        issues.add('UNMAPPED_NATIVE_ATTEMPT')

    def money(group):
        total = Decimal(0)
        for attempt in group.values():
            ev = attempt.get('evidence', {})
            try:
                costs = ev['broker_amounts_signed']
                net = signed(ev['net_realized_usd'])
                if sum((signed(costs[k]) for k in ('profit','commission','swap','fee')), Decimal(0)) != net:
                    issues.add('BROKER_COST_TOTAL_MISMATCH')
                    return None
                total += net
            except (KeyError, ValueError, ArithmeticError):
                needs.append('BROKER_COSTS_UNKNOWN')
                return None
        return str(total)
    phase_net, legacy_net = money(phase_attempts), money(legacy_attempts)
    legacy_active=sum(a.get('status') in {'FILLED','PENDING'} for a in legacy_attempts.values())
    if legacy_active:needs.append('LEGACY_OPEN_OR_PENDING_EXPOSURE_REMAINS')
    days = Counter(); seconds = 0.; previous = None; equities = []
    for sample in samples:
        stamp = timestamp(sample['heartbeat_at'])
        if not start <= stamp <= now:
            continue
        days[stamp.astimezone(LOCAL).date().isoformat()] += 1
        if previous and sample['started_at'] == previous['started_at']:
            gap = (stamp-timestamp(previous['heartbeat_at'])).total_seconds()
            if 0 < gap <= 90:
                seconds += gap
        previous = sample
        if sample.get('equity_usd') is not None:
            equities.append(signed(sample['equity_usd']))
    peak = None; drawdown = Decimal(0)
    for equity in equities:
        peak = equity if peak is None else max(peak, equity)
        drawdown = max(drawdown, peak-equity)
    if len(days) < 10: needs.append('FEWER_THAN_10_OBSERVED_MARKET_DATES')
    if pair_counts['complete_closed_pairs'] < 10: needs.append('FEWER_THAN_10_COMPLETE_CLOSED_PAIRS')
    if not pair_counts['market_closed_pairs']: needs.append('NO_COMPLETE_MARKET_PAIR')
    if not pair_counts['pending_closed_pairs']: needs.append('NO_COMPLETE_PENDING_PAIR')
    if counts['missing_decisions']: needs.append('RETAINED_LIVE_SIGNALS_WITHOUT_DECISIONS')
    if counts['decisions_in_flight']: needs.append('DECISION_STILL_IN_FLIGHT')
    if pair_counts['active_pairs']: needs.append('OPEN_OR_PENDING_EXPOSURE_REMAINS')
    if pair_counts['partial_or_unresolved_pairs']: needs.append('PARTIAL_OR_UNRESOLVED_PAIR')
    if not healthy_sample(controller, now): needs.append('CONTROLLER_NOT_CURRENTLY_VERIFIED_HEALTHY')
    if start < cutoff: needs.append('EARLY_SOURCE_DECISIONS_OUTSIDE_RETENTION_WINDOW')
    status = 'FAIL' if issues else 'INSUFFICIENT_OBSERVATIONS' if needs else 'READY_FOR_ACCEPTANCE_REVIEW'
    return {'status': status, 'generated_at': now.isoformat(), 'phase_started_at': phase_start,
            'settings_digest': settings_digest, 'orders_sent': 0, 'trading_approved': False,
            'observed_market_dates': len(days), 'target_market_dates': 10, 'target_closed_pairs': 10,
            'day_samples': dict(sorted(days.items())), 'sampled_connected_minutes': round(seconds/60, 2),
            'sampled_equity_drawdown_usd': str(drawdown) if equities else None,
            'counts': dict(counts), 'pairs': dict(pair_counts), 'outcomes': dict(outcomes),
            'signal_timeline': sorted(timeline,key=lambda r:(r['published_at'],r['provider'])),
            'phase_realized_net_usd': phase_net, 'legacy_realized_net_usd': legacy_net,
            'phase_native_attempts': len(phase_attempts), 'legacy_native_attempts': len(legacy_attempts),
            'legacy_active_attempts':legacy_active,
            'issues': sorted(issues), 'missing_evidence': sorted(set(needs)),
            'review_due': len(days) >= 10, 'controller_state': controller.get('state'),
            'controller_healthy_now': healthy_sample(controller, now),
            'controller_orders_enabled': controller.get('orders_enabled') is True,
            'controller_inline_validation_ready': inline_validation_ready(controller, now),
            'limits': ['Samples do not establish whole-day uptime or maximum intraday drawdown.',
                       'Inline-validation waiting samples do not prove a signal passed validation or an order was placed.',
                       'Historical receipts are not evidence of live observation or missed eligible orders.',
                       'Final acceptance needs review of gaps, pending cancellation/expiry and restart/stop evidence.',
                       'Operational readiness is not a profitability claim or trading approval.']}
