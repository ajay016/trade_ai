"""Read-only, exact demo history check for an isolated acceptance run."""
from decimal import Decimal


def audit(deals, attempts):
    if not attempts or any(a['status'] != 'CLOSED' for a in attempts):
        raise ValueError('Closed acceptance attempts required')
    expected = {a['order_ticket']: a for a in attempts}
    if len(expected) != len(attempts): raise ValueError('Duplicate journal order')
    opening = [d for d in deals if d.entry == 0 and d.magic == 26091801]
    if len(opening) != len(expected) or {d.order for d in opening} != set(expected):
        raise ValueError('Broker entry count differs from exact expected orders')
    positions = {d.position_id for d in opening}
    if len(positions) != len(expected): raise ValueError('Opening positions are not unique')
    relevant = [d for d in deals if d.position_id in positions]
    tickets = {d.ticket for d in relevant}
    recorded = {ticket for a in attempts for ticket in a['evidence']['deal_tickets']}
    if len(tickets) != len(relevant) or tickets != recorded:
        raise ValueError('Broker deal history differs from reconciled evidence')
    net = sum((Decimal(str(getattr(d,k))) for d in relevant for k in ('profit','commission','swap','fee')),Decimal(0))
    return dict(expected_entries=len(expected),actual_entries=len(opening),duplicate_entries=0,
                broker_deals=len(relevant),net_usd=str(net))


def audit_pending(orders, deals, attempts):
    if not attempts or any(a['status'] not in ('CANCELED','EXPIRED')
            or not a.get('evidence',{}).get('history_verified') for a in attempts):
        raise ValueError('Verified terminal pending attempts required')
    expected={a['order_ticket'] for a in attempts}
    observed=[o for o in orders if o.magic==26091801]
    if len(expected)!=len(attempts) or len(observed)!=len(expected) or {o.ticket for o in observed}!=expected:
        raise ValueError('Broker pending-order count differs from expected tickets')
    if any(d.order in expected or d.magic==26091801 for d in deals):
        raise ValueError('Pending test unexpectedly filled')
    return dict(expected_pending_orders=len(expected),actual_pending_orders=len(observed),
                duplicate_orders=0,fills=0,net_usd='0')


def main():
    import json,sys
    from pathlib import Path
    from datetime import datetime,timedelta,timezone
    from types import SimpleNamespace
    import MetaTrader5 as mt5
    from demo_acceptance_probe import probe
    from trading_app.p2.demo.account_history import history_window
    from trading_app.p2.shadow.inputs import timestamp
    data=json.load(sys.stdin)
    manifest=data['manifest']; attempts=data['attempts']
    proof=probe(mt5,manifest,data['identity'])
    if proof.get('positions')!=0 or proof.get('pending')!=0:
        raise ValueError('Verified flat demo required')
    if not mt5.initialize(manifest['binding']['terminal_path'],timeout=5000):
        raise ValueError('Terminal unavailable')
    try:
        # Recheck identity after reconnect, before any private history read.
        from trading_app.p2.demo.account_adapter import identity_fingerprint
        import hmac
        account=mt5.account_info()
        policy=SimpleNamespace(**manifest['settings'])
        if (not account or account.trade_mode!=mt5.ACCOUNT_TRADE_MODE_DEMO
                or account.server!=policy.expected_server
                or not hmac.compare_digest(identity_fingerprint(policy,account.login,data['identity'].encode()),manifest['binding']['identity_fingerprint'])):
            raise ValueError('Demo identity changed')
        start=min(timestamp(a['attempted_at']) for a in attempts)-timedelta(seconds=1)
        pending=all(a['request'].get('entry_kind')=='LIMIT' and a['status'] in ('CANCELED','EXPIRED') for a in attempts)
        # Partial/manual exits have several closing deals and no single close
        # object. Read through the audit instant while the source worker is
        # stopped/flat; this also catches extra entries after the last known exit.
        end=datetime.now(timezone.utc)+timedelta(seconds=1)
        source=SimpleNamespace(module=mt5,source_clock=manifest['source_clock'])
        deals=history_window(source,'history_deals_get',start,end)
        if deals is None or len(deals)>10000: raise ValueError('History unavailable')
        if pending:
            orders=history_window(source,'history_orders_get',start,end)
            if orders is None or len(orders)>10000:raise ValueError('Order history unavailable')
            result=audit_pending(orders,deals,attempts)
        else:result=audit(deals,attempts)
        Path(data['output']).write_text(json.dumps(result,indent=2),encoding='utf8')
        print(json.dumps(result))
    finally:mt5.shutdown()


if __name__=='__main__':main()
