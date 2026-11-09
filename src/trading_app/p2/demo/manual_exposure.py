"""Observe manual exposure for funding checks; never adopt it for execution."""
from decimal import Decimal
from trading_app.p2.shadow.inputs import number

POLICY = 'OBSERVE_MANUAL_TRADES_V1'


def enabled(broker):
    binding=getattr(broker,'product_binding',None)
    if binding is not None:
        # Product workers use account-bound identity and policy, not the legacy
        # owner's approval file. Preserve manual coexistence without adopting
        # manual tickets: observe() still reserves their risk/margin and rejects
        # unknown stops, foreign EAs and bot-looking or ledger-owned positions.
        broker.verify_policy()
        broker._verify_identity()
        if broker.read()['scope']!='product_demo:'+binding.account_id:
            raise ValueError('P2_MANUAL_POLICY_BINDING_CHANGED')
        return True
    from trading_app.p2.demo.controller import unseal
    path = broker.path.with_suffix('.manual.json')
    if not path.exists():return False
    value = unseal(path,broker.secret)
    if (value.get('policy')!=POLICY or value.get('account_key')!=broker.account_key()
            or value.get('settings_digest')!=broker.settings.digest
            or value.get('scope')!='owner_demo'):
        raise ValueError('P2_MANUAL_POLICY_BINDING_CHANGED')
    return True


def observe(broker, positions, orders, owned_positions, owned_orders):
    """Separate manual tickets; never infer manual ownership from failed evidence."""
    from trading_app.p2.demo.native_broker import signed
    if positions is None or orders is None:raise ValueError('P2_GROUP_EXPOSURE_UNKNOWN')
    active=enabled(broker);native=broker.read();m=broker.source.module
    protected_positions={a.get('position_id') for a in native['attempts'].values()}-{None,0}
    protected_orders={a.get('order_ticket') for a in native['attempts'].values()}-{None,0}
    result=dict(position_ids=[],order_tickets=[],risk='0',margin='0',pending_margin='0',
                risk_known=True,unowned=False,policy=POLICY if active else None)
    risk=margin=pending_margin=Decimal(0)
    for pending,rows,owned in ((False,positions,owned_positions),(True,orders,owned_orders)):
        for p in rows:
            identity=p.ticket if pending else p.identifier
            if identity in owned:continue
            # Magic zero denotes manual MT5 trades. A bot-looking comment or a
            # known native identity can never be reclassified to hide a fault.
            if (not active or getattr(p,'magic',None)!=0
                    or str(getattr(p,'comment','')).startswith('p2')
                    or identity in (protected_orders if pending else protected_positions)):
                result['unowned']=True;continue
            result['order_tickets' if pending else 'position_ids'].append(identity)
            side=p.type if not pending else {2:0,3:1,4:0,5:1}.get(p.type)
            if side not in (0,1) or p.sl<=0:
                result['risk_known']=False;continue
            volume=p.volume_current if pending else p.volume
            loss=m.order_calc_profit(side,p.symbol,volume,p.price_open,p.sl)
            required=m.order_calc_margin(side,p.symbol,volume,p.price_open)
            if loss is None or required is None:
                result['risk_known']=False;continue
            risk+=max(Decimal(0),-signed(loss))+number(broker.settings.cost_buffer_usd)/2
            amount=number(required);margin+=amount
            # Reserve manual pending margin conservatively. Open-position margin
            # is already deducted from broker free margin; never deduct it twice.
            if pending:pending_margin+=amount
    result.update(risk=str(risk),margin=str(margin),pending_margin=str(pending_margin))
    return result


def require_known(snapshot):
    if snapshot.get('manual_exposure',{}).get('risk_known') is False:
        raise ValueError('P2_MANUAL_RISK_UNKNOWN')


def manual_risk(snapshot):
    return number(snapshot.get('manual_exposure',{}).get('risk','0'))
