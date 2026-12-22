"""Revalue a frozen provisional-detail batch against ALL reserved exposure."""
import json
from decimal import Decimal

from trading_app.p2.demo.equity_sizing import exceeds_cap
from trading_app.p2.demo.group_reservations import TERMINAL
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.shadow.inputs import number


def check(broker, request, operation, key, deadline):
    path = broker.path.with_suffix('.provisional.json')
    if not path.exists():
        raise ValueError('P2_PROVISIONAL_AMENDMENT_INTENT_REQUIRED')
    saved = json.loads(path.read_text(encoding='utf-8'))
    if (saved.get('account_key') != broker.account_key()
            or saved.get('settings_digest') != broker.settings.digest):
        raise ValueError('P2_PROVISIONAL_BINDING_CHANGED')
    matches = [d for d in saved['details'].values()
               if any(i == dict(key=key, client_key=request['client_key'], operation=operation)
                      for i in d['operations'])]
    if len(matches) != 1 or matches[0]['deadline'] != deadline:
        raise ValueError('P2_PROVISIONAL_AMENDMENT_INTENT_REQUIRED')
    batch = matches[0]
    engine = json.loads(broker.engine_path.read_text(encoding='utf-8'))
    record = engine['signals'].get(batch['target_key'], {})
    requests = {leg['request']['client_key']: leg['request'] for leg in record.get('legs', [])}
    if not record.get('provisional_entry') or requests.get(request['client_key']) != request:
        raise ValueError('P2_PROVISIONAL_AMENDMENT_INTENT_REQUIRED')
    adapter = NativeGroups(broker)
    store, evidence, snapshot = adapter.capture()
    if store.reconcile(evidence, snapshot=snapshot, now=broker.clock())['status'] != 'RECONCILED':
        raise ValueError('P2_GROUP_RECONCILIATION_REQUIRED')
    state = store.read()
    totals = store.exposure(state)
    proposed = {}
    seen = set()
    for item in batch['operations']:
        client = item['client_key']
        if client not in requests or client in seen:
            raise ValueError('P2_PROVISIONAL_AMENDMENT_INTENT_REQUIRED')
        seen.add(client)
        proof = evidence.get(client, {})
        if proof.get('state') == 'CLOSED' and proof.get('verified') is True:
            # A TP may have settled a sibling after the detail batch was frozen.
            # Both the reservation ledger and this exact broker position must agree.
            closed = broker.evidence(requests[client])
            expected = item['operation'].get('expected_position', {}).get('position_id')
            if (not expected or closed.get('status') != 'CLOSED' or closed.get('history_verified') is not True
                    or closed.get('client_key') != client or closed.get('position_id') != expected):
                raise ValueError('P2_PROVISIONAL_POSITION_UNRESOLVED')
            if client == request['client_key']:
                from .management_execution import ManagementPositionClosed
                raise ManagementPositionClosed('P2_MANAGEMENT_TARGET_CLOSED_BEFORE_SEND')
            continue
        if proof.get('state') != 'OPEN' or proof.get('verified') is not True:
            raise ValueError('P2_PROVISIONAL_POSITION_UNRESOLVED')
        r = requests[client]
        fill = broker.evidence(r)
        if fill.get('status') != 'FILLED':
            raise ValueError('P2_PROVISIONAL_POSITION_UNRESOLVED')
        proposed[client] = number(adapter.amounts(r, dict(fill, sl=item['operation']['sl']))['risk'])
    from trading_app.p2.demo.manual_exposure import manual_risk,require_known
    require_known(snapshot)
    risk = manual_risk(snapshot)
    for group in state['groups'].values():
        for client, leg in group['legs'].items():
            if leg['state'] in TERMINAL:
                continue
            # Do not spend a future tightening before it is confirmed. Reserve
            # the whole batch's increases, including the not-yet-amended leg.
            risk += max(number(leg['risk']), proposed.get(client, Decimal(0)))
    if totals['unknown'] or exceeds_cap(broker.settings, risk):
        raise ValueError('P2_MANAGEMENT_AGGREGATE_RISK_LIMIT')
    if risk + totals['unbooked_margin'] > number(snapshot['free_margin']):
        raise ValueError('P2_MANAGEMENT_AGGREGATE_MARGIN_LIMIT')
    return str(risk)
