"""Prospective matched-fill TP1 counterfactual; no order methods or model calls."""
from copy import deepcopy
from datetime import UTC, datetime
from decimal import Decimal
import math

from trading_app.p2.shadow.inputs import fingerprint, timestamp

START = '2026-09-27T18:00:00+00:00'  # Monday 28 September, 00:00 Asia/Dhaka.
PROVIDER = 'fxtradingvision_vip'
VERSION = 'matched-tp1-v1'
MAX_GAP_MS = 5000
MAX_WINDOW_MS = 30000


def ms(value):
    return int(timestamp(value).timestamp() * 1000)


def stamp(value):
    return datetime.fromtimestamp(value / 1000, UTC).isoformat()


def deal_chronology(entry, closing):
    """Optional scalar evidence; missing native timestamps never become local time."""
    def item(deal):
        at = getattr(deal, 'time_msc', None)
        if at is None:
            seconds = getattr(deal, 'time', None)
            at = seconds * 1000 if seconds is not None else None
        price, volume = float(deal.price), float(deal.volume)
        if at is None or not all(math.isfinite(float(v)) and float(v) > 0 for v in (at, price, volume)):
            return None
        return dict(at=stamp(at), price=str(deal.price), volume=str(deal.volume))
    try:
        return dict(fill=item(entry), close=item(closing[0]) if len(closing) == 1 else None)
    except (AttributeError, ValueError, TypeError, OverflowError):
        return dict(fill=None, close=None)


def read_ticks(source, start, end):
    """Read only a short recent broker interval; never fill downtime with history."""
    if not 0 <= end - start <= MAX_WINDOW_MS:
        raise ValueError('P2_EXIT_COMPARISON_WINDOW_INVALID')
    source.check_identity()
    module = source.module
    raw = module.copy_ticks_range(source.settings.broker_symbol,
        datetime.fromtimestamp(start / 1000, UTC), datetime.fromtimestamp(end / 1000, UTC), module.COPY_TICKS_ALL)
    source.check_identity()
    if raw is None or len(raw) > 10000:
        raise ValueError('P2_EXIT_COMPARISON_TICKS_UNAVAILABLE')
    return [(int(q['time_msc']), float(q['bid']), float(q['ask'])) for q in raw]


def advance(leg, ticks, through, *, after, close=None, slippage='0.1'):
    """First event wins; missing chronology is terminal UNKNOWN, never later TP."""
    out = deepcopy(leg)
    if out['outcome'] != 'OPEN':
        return out
    def unknown(reason):
        out.update(outcome='UNKNOWN', reason=reason, checked_at=stamp(through))
        return out
    if through < after or through - after > MAX_WINDOW_MS:
        return unknown('UNOBSERVED_INTERVAL')
    direction = 1 if leg['side'] == 'BUY' else -1
    close_at = ms(close['at']) if close else None
    end = min(through, close_at) if close_at is not None else through
    if end < after:
        return unknown('LATE_BROKER_CLOSE_EVIDENCE')
    # Validate the batch before consuming it; conflicting same-ms quotes have no
    # reliable intra-ms ordering, so cannot establish which threshold came first.
    last_time, previous = None, None
    for tick in ticks:
        t, bid, ask = tick
        if (not all(math.isfinite(float(v)) for v in tick) or bid <= 0 or ask < bid or
                t > through or (last_time is not None and t < last_time)):
            return unknown('INVALID_QUOTES')
        if t == last_time and tick != previous:
            return unknown('AMBIGUOUS_QUOTE_ORDER')
        last_time, previous = t, tick
    last = leg.get('last_quote_ms', after)
    def finish(outcome, t, price):
        pnl = (price - Decimal(leg['entry_price'])) * direction * Decimal(leg['unit'])
        out.update(outcome=outcome, exit_at=stamp(t), exit_price=str(price),
                   gross_usd=str(pnl), checked_at=stamp(through))
        return out
    for t, bid, ask in ticks:
        if t <= after or t > end:
            continue
        if t - last > MAX_GAP_MS:
            return unknown('QUOTE_GAP')
        last = t
        price = Decimal(str(bid if direction == 1 else ask))
        sl, tp = Decimal(leg['sl']), Decimal(leg['tp1'])
        if direction * (price - sl) <= 0:
            return finish('SIM_SL', t, price - direction * Decimal(slippage))
        if direction * (price - tp) >= 0:
            # A pre-set TP fills conservatively at its target, not at a favorable
            # sampled overshoot. Costs stay unknown; gross is not labeled net.
            return finish('SIM_TP1', t, tp - direction * Decimal(slippage))
    if end - last > MAX_GAP_MS:
        return unknown('QUOTE_GAP')
    if close_at is not None and close_at <= through:
        return finish('ACTUAL_CLOSE_BEFORE_SIM_TP1', close_at, Decimal(close['price']))
    out['last_quote_ms'] = last
    return out


class ExitComparison:
    """Uses only actual two-leg fills; does not create an independent portfolio."""
    def __init__(self, journal, settings, fetch, started_at):
        self.journal, self.settings, self.fetch = journal, settings, fetch
        self.started_at = started_at
        self.cursors = {}
        self.last_quotes = {}
        self.status = 'SCHEDULED' if started_at < timestamp(START) else 'WAITING_FOR_NEW_FILLS'
        self.last_error = None

    def step(self, native, facts, now):
        if now < timestamp(START):
            return
        through = ms(now.isoformat())
        for revision, row in list(self.journal.rows.items()):
            obs = row['observation']
            if (row['provider_id'] != PROVIDER or obs['capture_mode'] != 'LIVE_CAPTURE' or
                    obs['kind'] != 'NEW' or ms(obs['observed_at']) < ms(START)):
                continue
            key = fingerprint(row['key'])
            attempts = [a for a in native.get('attempts', {}).values() if a['request']['signal_key'] == key]
            state = deepcopy(row.get('demo_exit_comparison'))
            if state is None:
                if not attempts:
                    continue
                # A lone/uncertain allocation is not a successful two-leg pair.
                if len(attempts) != 2 or {a['request']['allocation'] for a in attempts} != {1, 2}:
                    continue
                if any(a.get('status') not in ('FILLED', 'CLOSED') or not a.get('evidence', {}).get('fill') for a in attempts):
                    continue
                attempts.sort(key=lambda a: a['request']['allocation'])
                state = dict(version=VERSION, enrolled_at=now.isoformat(), settings_digest=self.settings.digest,
                             orders_sent=0, execution_eligible=False, legs=[])
                tp1 = attempts[0]['request']['tp']
                for a in attempts:
                    r, fill = a['request'], a['evidence']['fill']
                    leg = dict(client_key=r['client_key'], allocation=r['allocation'], side=r['side'],
                        entry_at=fill['at'], entry_price=fill['price'], volume=fill['volume'],
                        sl=r['sl'], tp1=tp1, unit=str(Decimal(fill['volume']) * Decimal(str(facts['contract_size']))),
                        outcome='OPEN', gross_usd=None, exit_at=None)
                    if ms(fill['at']) < ms(self.started_at.isoformat()):
                        leg.update(outcome='UNKNOWN', reason='FILL_BEFORE_MONITOR_START')
                    elif (1 if r['side']=='BUY' else -1) * (Decimal(tp1)-Decimal(fill['price'])) <= 0:
                        leg.update(outcome='UNKNOWN', reason='TP1_NOT_AHEAD_OF_FILL')
                    state['legs'].append(leg)
                    self.cursors[r['client_key']] = ms(fill['at'])
                # Persist enrollment before reading prices; a crash cannot turn
                # an unobserved interval into a newly observed trade after restart.
                self.journal.save_exit_comparison(revision, state)
            current = {a['request']['client_key']: a for a in attempts}
            for i, leg in enumerate(state['legs']):
                if leg['outcome'] != 'OPEN':
                    continue
                client = leg['client_key']
                if client not in self.cursors:
                    state['legs'][i] = leg | dict(outcome='UNKNOWN', reason='MONITOR_RESTART_GAP')
                    continue
                start = self.cursors[client]
                if through - start > MAX_WINDOW_MS:
                    state['legs'][i] = leg | dict(outcome='UNKNOWN', reason='UNOBSERVED_INTERVAL')
                    continue
                attempt = current.get(client, {})
                evidence = attempt.get('evidence', {})
                close = evidence.get('close') if attempt.get('status') == 'CLOSED' and evidence.get('history_verified') else None
                if attempt.get('status') == 'CLOSED' and close is None:
                    state['legs'][i] = leg | dict(outcome='UNKNOWN', reason='CLOSE_CHRONOLOGY_UNAVAILABLE')
                    continue
                ticks = self.fetch(start, through)
                result = advance(leg | {'last_quote_ms': self.last_quotes.get(client, start)}, ticks, through, after=start, close=close,
                    slippage=self.settings.slippage_buffer)
                self.last_quotes[client] = result.pop('last_quote_ms', start)
                state['legs'][i] = result
                # Exact boundary tick is reread on the next batch; no pre-fill
                # quote is allowed to settle an allocation.
                self.cursors[client] = through
            self.journal.save_exit_comparison(revision, state)
        self.status = 'MONITORING'
        self.last_error = None

    def mark_error(self):
        self.status = 'DEGRADED'
        self.last_error = 'P2_EXIT_COMPARISON_UNAVAILABLE'
        # A later successful query must not bridge an unobserved failed interval.
        self.cursors.clear()
