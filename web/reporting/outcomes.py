"""Build reporting projections only after account-bound ledger verification.

No broker calls, account settings, trading authorization or execution writes.
Partial/missing history is useful evidence, but is never a completed result.
"""
import hashlib
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from .models import AllocationOutcome, DealAttribution, SignalOutcome
from .services import lock_report_target, serialize_report
from .execution_proof import verified_history
from .deal_clock import effective_deals, report_at

COSTS = ('profit', 'commission', 'swap', 'fee')
FINAL = {'CLOSED', 'NO_TRADE'}


def number(value):
    try:
        result = Decimal(str(value))
        if not result.is_finite() or abs(result) >= Decimal('1e12'):
            raise ValueError
        return result.quantize(Decimal('.00000001'))
    except (InvalidOperation, ValueError, TypeError):
        raise ValidationError('Invalid outcome amount') from None


def stamp(value):
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return result if result.tzinfo else None
    except (TypeError, ValueError, AttributeError):
        return None


def projection(attempt, capture, deals):
    req = attempt.get('request') or {}
    proof = attempt.get('evidence') or {}
    signal = req.get('signal_key')
    if (not isinstance(signal, str) or not 1 <= len(signal) <= 160 or any(ord(c) < 32 for c in signal)
        or type(req.get('allocation')) is not int or req['allocation'] not in (1, 2, 3)
        or req.get('side') not in ('BUY', 'SELL') or not isinstance(req.get('symbol'), str)
        or not 1 <= len(req['symbol']) <= 32):
        raise ValidationError('Invalid outcome request')
    requested = number(req.get('volume'))
    if requested <= 0 or requested >= Decimal('1e10'):
        raise ValidationError('Invalid outcome volume')
    at = stamp(capture['observed_at'])
    activity = stamp(attempt.get('attempted_at'))
    activity = activity if activity and activity <= at else at
    status = attempt.get('status')
    status = status if status in ('CLOSED','FILLED','PENDING','CANCELED','EXPIRED','REJECTED','UNKNOWN','UNCERTAIN') else 'UNKNOWN'
    position = proof.get('position_id')
    position = position if type(position) is int and 0 < position < 2**63 else None
    row = dict(signal_key=signal, allocation=req['allocation'], symbol=req['symbol'], side=req['side'],
        currency=capture['account']['currency'], requested_volume=requested, entry_volume=Decimal(0),
        exit_volume=Decimal(0), net=None, costs={}, deal_sources=[], opened_at=None, closed_at=None,
        activity_at=activity, observed_at=at, broker_status=status, position_id=position,
        state='INCOMPLETE', reason='BROKER_HISTORY_NOT_VERIFIED')
    if not verified_history(attempt):
        return row
    if status in ('CANCELED', 'EXPIRED', 'REJECTED'):
        # These terminal pending-order proofs are produced only after the native
        # adapter verifies unchanged resting volume and no order-linked deals.
        try:
            zero = number(proof.get('net_realized_usd')) == 0 and all(number(proof.get('broker_amounts_signed', {}).get(k)) == 0 for k in COSTS)
        except (ValidationError, AttributeError):zero = False
        if (type(attempt.get('order_ticket')) is int and attempt['order_ticket'] > 0
            and not proof.get('deal_tickets') and position is None and zero):
            row.update(state='NO_TRADE', reason='BROKER_CONFIRMED_'+status, net=Decimal(0), costs=dict.fromkeys(COSTS,'0'))
        return row
    ids = proof.get('deal_tickets')
    if not position or not isinstance(ids, list) or not ids or len(ids) > 100:
        row['reason'] = 'DEAL_HISTORY_MISSING'
        return row
    if any(type(i) is not int or i <= 0 for i in ids) or len(set(ids)) != len(ids):
        row['reason'] = 'DEAL_HISTORY_CONFLICT'
        return row
    selected = [deals.get('mt5:'+str(i)) for i in ids]
    if any(d is None for d in selected):
        row['reason'] = 'STORED_DEALS_MISSING'
        return row
    for deal in selected:
        link = getattr(deal, 'attribution', None)
        expected = req['side'] if deal.entry == 'in' else ('SELL' if req['side'] == 'BUY' else 'BUY')
        if (not link or link.signal_key != signal or link.allocation != req['allocation']
            or link.position_id != position or deal.kind != 'trade' or deal.entry not in ('in', 'out')
            or deal.symbol != req['symbol'] or deal.side != expected or deal.volume <= 0
            or deal.currency != row['currency'] or report_at(deal) > at):
            row['reason'] = 'DEAL_OWNERSHIP_OR_CHRONOLOGY_CONFLICT'
            return row
    entries = [d for d in selected if d.entry == 'in']
    exits = [d for d in selected if d.entry == 'out']
    row.update(entry_volume=sum((d.volume for d in entries), Decimal(0)),
        exit_volume=sum((d.volume for d in exits), Decimal(0)), deal_sources=sorted(d.source_id for d in selected),
        opened_at=min((report_at(d) for d in entries), default=None),
        activity_at=max(report_at(d) for d in selected))
    if row['entry_volume'] != requested or row['exit_volume'] > requested:
        row['reason'] = 'ENTRY_OR_EXIT_VOLUME_INCOMPLETE'
        return row
    if exits and min(report_at(d) for d in exits) < max(report_at(d) for d in entries):
        row['reason'] = 'DEAL_CHRONOLOGY_CONFLICT'
        return row
    costs = {k:sum((getattr(d,k) for d in selected), Decimal(0)) for k in COSTS}
    net = sum(costs.values(), Decimal(0))
    try:
        matched = all(number(proof.get('broker_amounts_signed', {}).get(k)) == number(costs[k]) for k in COSTS) and number(proof.get('net_realized_usd')) == number(net)
    except (ValidationError, AttributeError):matched = False
    if not matched:
        row['reason'] = 'BROKER_COST_TOTAL_MISMATCH'
        return row
    row['costs'] = {k:str(v) for k,v in costs.items()}
    present = [p for p in capture['positions'] if p['identifier'] == position]
    if status == 'CLOSED' and row['exit_volume'] == requested and not present:
        row.update(state='CLOSED', reason='ENTRY_EXIT_AND_COSTS_VERIFIED', net=net,
            closed_at=max(report_at(d) for d in exits))
    elif (status == 'FILLED' and len(present) == 1 and number(present[0]['volume']) > 0
          and number(present[0]['volume']) + row['exit_volume'] == requested and present[0]['symbol'] == req['symbol']
          and present[0]['type'] == (0 if req['side'] == 'BUY' else 1)):
        row.update(state='OPEN', reason='PARTIAL_EXIT_POSITION_OPEN' if row['exit_volume'] else 'POSITION_OPEN_AT_CAPTURE')
    else:
        row['reason'] = 'PARTIAL_EXIT_OR_POSITION_MISMATCH'
    return row


def verified_unsent_targets(signal, ledger, engine, expected):
    """Missing is not unsent: require an explicit settled, account-bound record."""
    if not engine:
        return []
    record=engine['signals'].get(signal,{})
    unsent=record.get('unsent_allocations')
    if (record.get('state')!='SETTLED' or record.get('completion') not in ('PARTIAL_PAIR_CLOSED','PARTIAL_PENDING_RETIRED')
        or not isinstance(unsent,list) or not unsent or any(type(n) is not int or n not in expected for n in unsent)
        or len(set(unsent))!=len(unsent)):
        return []
    attempts=[a for a in ledger['attempts'].values() if a['request'].get('signal_key')==signal]
    legs=record.get('legs',[])
    # Every actual attempt must match the engine's durable requests. Never hide
    # an uncertain or conflicting native submission behind an unsent label.
    if (not legs or len(legs)!=len(attempts)
        or any(sum(a['request']==leg.get('request') for a in attempts)!=1 for leg in legs)):
        return []
    submitted={a['request']['allocation'] for a in attempts}
    if submitted & set(unsent) or submitted | set(unsent)!=set(expected):
        return []
    return unsent


def _write_outcomes(model, account, key, changes):
    # The caller holds the same account lock as lease renewal. A new capture
    # normally just advances the observation time on every historical row.
    # Refresh those rows together, and upsert new or revised evidence in batches.
    if not changes:
        return
    refresh = defaultdict(list)
    revised = []
    for identity, old, values in changes:
        if old and all(name in ('observed_at', 'ledger_digest') or getattr(old, name) == value
                       for name, value in values.items()):
            refresh[values['observed_at'], values.get('ledger_digest')].append(old.pk)
        else:
            revised.append(model(account=account, **{key: identity}, **values))
    for (at, digest), ids in refresh.items():
        fields = {'observed_at': at}
        if digest is not None:
            fields['ledger_digest'] = digest
        for start in range(0, len(ids), 1000):
            model.objects.filter(account=account, pk__in=ids[start:start+1000]).update(**fields)
    if revised:
        model.objects.bulk_create(revised, batch_size=250, update_conflicts=True,
                                  unique_fields=['account', key], update_fields=list(changes[0][2]))


def project_verified_ledger(account, capture, ledger, digest, *, links=None, engine=None):
    """Use staged provenance from attribution or rebuild from committed links."""
    if links is None:
        serialize_report(account)
        links = {}
    at = stamp(capture['observed_at'])
    previous = {o.attempt_key:o for o in AllocationOutcome.objects.filter(account=account).order_by('pk')}
    # One bounded account query supplies cross-page history. A missing opening
    # deal is not invented from a later closing deal or an account balance.
    sources = set()
    for attempt in ledger['attempts'].values():
        ids = (attempt.get('evidence') or {}).get('deal_tickets') or []
        if not isinstance(ids, list) or len(ids) > 100:
            raise ValidationError('Invalid outcome history bound')
        sources.update('mt5:'+str(i) for i in ids if type(i) is int and i > 0)
    if len(sources) > 100000:
        raise ValidationError('Outcome history exceeds bound')
    deals = {}
    sources = sorted(sources)
    for offset in range(0, len(sources), 2000):
        deals.update((d.source_id,d) for d in effective_deals().filter(account=account,source_id__in=sources[offset:offset+2000]).select_related('attribution'))
    for source, link in links.items():
        if source in deals:
            deals[source].attribution = link
    allocations = []
    projected = previous.copy()
    for key,attempt in ledger['attempts'].items():
        hashed = hashlib.sha256(key.encode()).hexdigest()
        old = previous.get(hashed)
        if old and old.observed_at > at:
            continue
        values = projection(attempt, capture, deals)
        values['ledger_digest'] = digest
        if old and (old.signal_key != values['signal_key'] or old.allocation != values['allocation']
                    or old.requested_volume != values['requested_volume'] or old.symbol != values['symbol']
                    or old.side != values['side']):
            raise ValidationError('Execution attempt identity changed')
        if old and all(getattr(old,k) == v for k,v in values.items()):
            continue
        allocations.append((hashed, old, values))
        projected[hashed] = AllocationOutcome(**values)
    groups = defaultdict(list)
    # A legacy import and a product import cover different signal sets. Do not
    # downgrade another ledger's verified summary while rebuilding this ledger.
    layouts = {}
    for attempt in ledger['attempts'].values():
        request = attempt['request']
        group = request['signal_key']
        ids = request.get('group_layout', {}).get('allocations', [1, 2])
        if ids not in ([1, 2], [1, 3], [1, 2, 3]) or layouts.setdefault(group, ids) != ids:
            raise ValidationError('Conflicting trade group layout')
    # Existing rows keep PK order. New rows follow in ledger insertion order.
    for row in projected.values():
        if row.signal_key in layouts:
            groups[row.signal_key].append(row)
    old_signals = {s.signal_key:s for s in SignalOutcome.objects.filter(account=account)}
    summaries = []
    for signal,rows in groups.items():
        expected = layouts[signal]
        recorded = (engine or {}).get('signals', {}).get(signal, {}).get('allocations', expected)
        if recorded != expected:
            raise ValidationError('Trade group layout differs between the engine and broker journal')
        targets = {str(n):[r.state for r in rows if r.allocation == n] for n in expected}
        unsent=verified_unsent_targets(signal,ledger,engine,expected)
        partial=bool(unsent) and all(r.state in FINAL for r in rows)
        if partial:
            for n in unsent:targets[str(n)]=['NOT_SENT']
        complete = not partial and all(targets.values()) and all(r.state in FINAL for r in rows)
        state = 'COMPLETED' if complete and any(r.state == 'CLOSED' for r in rows) else 'NO_TRADE' if complete else 'INCOMPLETE'
        if partial:state='PARTIAL'
        if not partial and not complete and all(targets.values()) and all(r.state in FINAL | {'OPEN'} for r in rows):
            state = 'OPEN'
        totals = defaultdict(Decimal)
        if complete or partial:
            for row in rows:
                totals[row.currency] += row.net.quantize(Decimal('.00000001'))
        values = dict(state=state,
            reason='PARTIAL_PAIR_CLOSED_OTHER_TARGET_NOT_SENT' if partial else ('ALL_TARGETS_RESOLVED' if len(expected)==3 else 'BOTH_TARGETS_RESOLVED') if complete else 'POSITIONS_OPEN_AT_CAPTURE' if state=='OPEN' else 'TARGET_MISSING_OR_UNRESOLVED', allocations=targets,
            totals={k:str(v) for k,v in totals.items()}, activity_at=max(r.activity_at for r in rows),
            observed_at=max(r.observed_at for r in rows))
        old = old_signals.get(signal)
        if not old or any(getattr(old,k) != v for k,v in values.items()):
            summaries.append((signal, old, values))
    # Only take the row needed by the runtime after validating the entire projection.
    lock_report_target(account)
    if links:
        DealAttribution.objects.bulk_create(list(links.values()), batch_size=250)
    _write_outcomes(AllocationOutcome, account, 'attempt_key', allocations)
    _write_outcomes(SignalOutcome, account, 'signal_key', summaries)
    return {'updated_allocations':len(allocations), 'known_signals':len(groups)}
