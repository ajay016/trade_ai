"""Durable gross exposure reservations. No order submission or demo activation.

Callers must provide a fresh, complete broker snapshot and verified per-client
evidence. This isolated ledger is not authority to bypass the native order gates.
"""
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path

from trading_app.p2.storage.journal import WriterLock, atomic_json

VERSION = 'p2-group-reservations-1'
TERMINAL = {'CLOSED', 'REJECTED', 'CANCELLED'}
STATES = TERMINAL | {'RESERVED', 'UNKNOWN', 'PENDING', 'OPEN'}


def money(value):
    result = Decimal(str(value))
    if not result.is_finite() or result < 0:
        raise ValueError('P2_GROUP_INVALID_AMOUNT')
    return result


def stamp(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError('P2_GROUP_TIMEZONE_REQUIRED')
    return result


class GroupReservations:
    def __init__(self, path, *, account_key, settings_digest, risk_limit, margin_limit,
                 max_groups=1, max_age_seconds=5, independent_groups=False, multiple_linked_children=False, environment='demo'):
        self.path = Path(path)
        if environment not in ('demo','live'):raise ValueError('P2_GROUP_ACCOUNT_MODE_INVALID')
        self.environment = environment
        if (max_groups is not None and (type(max_groups) is not int or max_groups < 1)
                or max_groups is None and not independent_groups or not 0 < max_age_seconds <= 60):
            raise ValueError('P2_GROUP_INVALID_LIMITS')
        if (not account_key or not settings_digest or (risk_limit is not None and not money(risk_limit))
                or (margin_limit is not None and not money(margin_limit))):
            raise ValueError('P2_GROUP_INVALID_BINDING')
        self.binding = dict(account_key=account_key, settings_digest=settings_digest,
            risk_limit=None if risk_limit is None else str(money(risk_limit)),
            margin_limit=None if margin_limit is None else str(money(margin_limit)),
            max_groups=max_groups, max_age_seconds=max_age_seconds)
        if independent_groups:
            self.binding['independent_groups'] = True
        if environment != 'demo':self.binding['environment'] = environment
        if multiple_linked_children:
            self.binding['multiple_linked_children'] = True

    def read(self):
        if not self.path.exists():
            return dict(version=VERSION, binding=self.binding, groups={}, sequence=-1,
                        snapshot=None, episode=0, extra_used=False)
        state = json.loads(self.path.read_text(encoding='utf-8'))
        if state['version'] != VERSION or state['binding'] != self.binding:
            raise ValueError('P2_GROUP_BINDING_CHANGED')
        return state

    def _snapshot(self, state, snapshot, now):
        if (snapshot['account_key'] != self.binding['account_key'] or snapshot['demo'] is not (self.environment == 'demo')
                or snapshot['complete'] is not True or snapshot['unowned_exposure'] is not False):
            raise ValueError('P2_GROUP_ACCOUNT_OR_EXPOSURE_UNVERIFIED')
        age = (now - stamp(snapshot['at'])).total_seconds()
        if not 0 <= age <= self.binding['max_age_seconds']:
            raise ValueError('P2_GROUP_STALE_SNAPSHOT')
        if type(snapshot['sequence']) is not int or snapshot['sequence'] < state['sequence']:
            raise ValueError('P2_GROUP_OLD_SNAPSHOT')
        if snapshot['sequence'] == state['sequence'] and snapshot != state['snapshot']:
            raise ValueError('P2_GROUP_SNAPSHOT_CHANGED')
        if state['snapshot'] and stamp(snapshot['at']) < stamp(state['snapshot']['at']):
            raise ValueError('P2_GROUP_OLD_SNAPSHOT')
        from .native_broker import signed
        for field in ('equity', 'free_margin'):
            signed(snapshot[field])
        state.update(sequence=snapshot['sequence'], snapshot=deepcopy(snapshot))

    @staticmethod
    def exposure(state):
        legs = [leg for group in state['groups'].values() for leg in group['legs'].values()
                if leg['state'] not in TERMINAL]
        manual=(state.get('snapshot') or {}).get('manual_exposure',{})
        return dict(risk=sum((money(l['risk']) for l in legs), money(manual.get('risk','0'))),
            margin=sum((money(l['margin']) for l in legs), money(manual.get('margin','0'))),
            # Broker free margin already accounts for OPEN/PENDING legs. Reserve
            # uncertain/not-yet-submitted legs again, conservatively, until known.
            unbooked_margin=sum((money(l['margin']) for l in legs
                                if l['state'] in ('RESERVED', 'UNKNOWN')), money(manual.get('pending_margin','0'))),
            unknown=any(l['state'] == 'UNKNOWN' for l in legs))

    def reserve(self, group_id, *, role, parent, side, legs, snapshot, now, persist=True, replacing_pending=None):
        """Reserve the complete group before any submission."""
        if role not in ('ORIGINAL', 'HEDGE', 'ADDON') or side not in ('BUY', 'SELL'):
            raise ValueError('P2_GROUP_INVALID_ROLE')
        if not isinstance(group_id, str) or not group_id or len(legs) not in (2, 3):
            raise ValueError('P2_GROUP_INVALID_PAIR')
        contracts = {}
        for leg in legs:
            key = leg['client_key']
            if not isinstance(key, str) or not key or key in contracts or leg['allocation'] not in (1, 2, 3):
                raise ValueError('P2_GROUP_INVALID_ALLOCATION')
            risk, margin = money(leg['risk']), money(leg['margin'])
            if not risk or not leg['request_digest']:
                raise ValueError('P2_GROUP_INVALID_ALLOCATION')
            contracts[key] = dict(allocation=leg['allocation'], request_digest=leg['request_digest'],
                                  risk=str(risk), margin=str(margin))
        from .group_sizing import valid_group
        if not valid_group(l['allocation'] for l in contracts.values()):
            raise ValueError('P2_GROUP_INVALID_PAIR')
        contract = dict(role=role, parent=parent, side=side, legs=contracts)
        with WriterLock(self.path.with_suffix('.lock')):
            state = self.read()
            old = state['groups'].get(group_id)
            if old:
                if old['contract'] != contract:
                    raise ValueError('P2_GROUP_ID_REUSED')
                # A retry returns the old reservation, NEVER a new submission permit.
                return dict(status='EXISTING', group=deepcopy(old), execution_eligible=False)
            self._snapshot(state, snapshot, now)
            from .account_funds import require_entry_funds
            require_entry_funds(snapshot)
            from trading_app.p2.demo.manual_exposure import require_known
            require_known(snapshot)
            if any(k in g['legs'] for k in contracts for g in state['groups'].values()):
                raise ValueError('P2_GROUP_CLIENT_REUSED')
            active = {k:g for k,g in state['groups'].items()
                      if any(l['state'] not in TERMINAL for l in g['legs'].values())}
            if replacing_pending is not None:
                old_pending = active.get(replacing_pending)
                if (persist or not old_pending or old_pending['contract']['side'] != side
                        or any(l['state'] != 'PENDING' for l in old_pending['legs'].values())):
                    raise ValueError('P2_PENDING_REPLACEMENT_RESERVATION_INVALID')
                # Preview only, on this private read: model the post-cancel risk
                # and slot count without releasing the persisted reservation.
                # Free margin is NOT increased. Actual admission runs again only
                # after exact terminal cancellation evidence for both orders.
                active.pop(replacing_pending)
                state['groups'].pop(replacing_pending)
            current = self.exposure(state)
            if current['unknown']:
                raise ValueError('P2_GROUP_UNRESOLVED_FILL')
            if self.binding['max_groups'] is not None and len(active) >= self.binding['max_groups']:
                raise ValueError('P2_GROUP_COUNT_LIMIT')
            if role == 'ORIGINAL':
                if (active and not self.binding.get('independent_groups')) or parent is not None:
                    raise ValueError('P2_GROUP_ORIGINAL_REQUIRES_FLAT')
                state['episode'] += 1
                state['extra_used'] = False
            else:
                original = active.get(parent)
                independent=self.binding.get('independent_groups',False)
                extra_used=(any(g['contract']['parent']==parent for g in state['groups'].values())
                            if independent else state['extra_used'])
                if (not original or original['contract']['role'] != 'ORIGINAL'
                        or (extra_used and self.binding['max_groups'] is not None and not self.binding.get('multiple_linked_children')) or any(l['state'] in ('RESERVED','UNKNOWN','PENDING')
                                                   for l in original['legs'].values())):
                    raise ValueError('P2_GROUP_EXTRA_NOT_ELIGIBLE')
                pnl = Decimal(str(snapshot['floating_by_group'].get(parent, 'NaN')))
                same = original['contract']['side'] == side
                # The explicit linked-entry policy follows a complete provider
                # contract, not a floating-profit prediction. Legacy scenario
                # reservations retain their original P/L requirements.
                if ((role=='HEDGE' and same) or (role=='ADDON' and not same) or
                        not independent and (not pnl.is_finite() or role=='HEDGE' and pnl>=0 or role=='ADDON' and pnl<=0)):
                    raise ValueError('P2_GROUP_DIRECTION_OR_PNL')
                state['extra_used'] = True
            risk = sum((money(l['risk']) for l in contracts.values()), Decimal(0))
            margin = sum((money(l['margin']) for l in contracts.values()), Decimal(0))
            if self.binding['risk_limit'] is not None and current['risk'] + risk > min(money(self.binding['risk_limit']), money(snapshot['equity'])):
                raise ValueError('P2_GROUP_GROSS_RISK_LIMIT')
            if (self.binding['margin_limit'] is not None and current['margin'] + margin > money(self.binding['margin_limit'])
                    or current['unbooked_margin'] + margin > money(snapshot['free_margin'])):
                raise ValueError('P2_GROUP_MARGIN_LIMIT')
            if self.binding.get('independent_groups') and (
                    current['unbooked_margin']+margin+current['risk']+risk>money(snapshot['free_margin'])):
                raise ValueError('P2_GROUP_MARGIN_LIMIT')
            group = dict(contract=contract, episode=state['episode'], created_at=now.isoformat(),
                         legs={k:dict(v, state='RESERVED', seen_open=False, evidence=None) for k,v in contracts.items()})
            state['groups'][group_id] = group
            if persist:
                atomic_json(self.path, state)
            return dict(status='RESERVED', group=deepcopy(group), execution_eligible=False)

    def reconcile(self, evidence, *, snapshot, now):
        """Complete evidence map; missing/ambiguous clients keep their reservations.

        Terminal history requires verification. A disappeared position or a close
        request is not closure proof. SL tightening never recycles risk mid-episode.
        """
        with WriterLock(self.path.with_suffix('.lock')):
            state = self.read()
            self._snapshot(state, snapshot, now)
            keys = {k for g in state['groups'].values() for k in g['legs']}
            if set(evidence) - keys:
                raise ValueError('P2_GROUP_UNOWNED_EVIDENCE')
            for group in state['groups'].values():
                for key, leg in group['legs'].items():
                    e = evidence.get(key)
                    if e is None:
                        if leg['state'] not in TERMINAL:leg['state'] = 'UNKNOWN'
                        continue
                    if e['request_digest'] != leg['request_digest']:
                        raise ValueError('P2_GROUP_EVIDENCE_CHANGED')
                    status = e['state']
                    if status not in STATES:
                        raise ValueError('P2_GROUP_INVALID_EVIDENCE')
                    if status != 'UNKNOWN' and e.get('verified') is not True:
                        status = 'UNKNOWN'
                    if leg['state'] in TERMINAL:
                        if status != leg['state']:
                            raise ValueError('P2_GROUP_TERMINAL_CONFLICT')
                        continue
                    if leg['seen_open'] and status in ('REJECTED','CANCELLED','PENDING','RESERVED'):
                        raise ValueError('P2_GROUP_LIFECYCLE_CONFLICT')
                    if status in ('OPEN', 'PENDING', 'RESERVED'):
                        # Evidence can increase reservation after an adverse fill,
                        # but cannot claim free budget merely from an SL amendment.
                        leg['risk'] = str(max(money(leg['risk']), money(e['risk'])))
                        leg['margin'] = str(max(money(leg['margin']), money(e['margin'])))
                    if status == 'OPEN':leg['seen_open'] = True
                    leg.update(state=status, evidence=deepcopy(e))
            atomic_json(self.path, state)
            totals = self.exposure(state)
            breach = (self.binding['risk_limit'] is not None and
                      totals['risk'] > min(money(self.binding['risk_limit']), max(Decimal(0), Decimal(snapshot['equity'])))) or (
                          self.binding['margin_limit'] is not None and totals['margin'] > money(self.binding['margin_limit']))
            return dict(status='BLOCKED' if totals['unknown'] or breach else 'RECONCILED',
                        risk=str(totals['risk']), margin=str(totals['margin']), execution_eligible=False)
