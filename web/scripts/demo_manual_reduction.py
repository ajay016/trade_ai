"""Explicit demo-only external partial-close acceptance; never retries a send.

Models a manual MT5 reduction of one ledger-owned position. It cannot open a
trade, change protection, switch accounts, or choose a different position.
"""
import argparse
from datetime import datetime, timezone
from decimal import Decimal as D
import hmac
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from uuid import UUID

ROOT=Path(__file__).resolve().parents[2]


def reduction_volume(current, amount, minimum, step):
    current,amount,minimum,step=map(lambda x:D(str(x)),(current,amount,minimum,step))
    if (not all(x.is_finite() and x>0 for x in (current,amount,minimum,step))
            or amount<minimum or amount%step or current-amount<minimum or (current-amount)%step):
        raise ValueError('A valid positive broker-sized remainder is required')
    return current-amount


def child(data):
    import MetaTrader5 as m
    from reporting.mt5_source import running_terminal
    from trading_app.p2.demo.account_adapter import identity_fingerprint
    from trading_app.p2.demo.account_history import utc_fill_time
    from trading_app.p2.demo.fill_mode import market_fill
    from trading_app.p2.storage.journal import atomic_json,WriterLock
    manifest=data['manifest'];binding=manifest['binding'];policy=SimpleNamespace(**manifest['settings'])
    target=Path(binding['terminal_path']).resolve();out=Path(data['output'])
    def identity():
        a=m.account_info();t=m.terminal_info()
        if (not a or not t or a.trade_mode!=m.ACCOUNT_TRADE_MODE_DEMO or not t.connected
                or not t.trade_allowed or not a.trade_allowed or not a.trade_expert
                or a.server!=policy.expected_server or Path(t.path).resolve()!=target.parent
                or not hmac.compare_digest(identity_fingerprint(policy,a.login,data['identity'].encode()),binding['identity_fingerprint'])):
            raise RuntimeError('Demo terminal identity or permission changed')
    if not running_terminal(target) or not m.initialize(str(target),timeout=8000):
        raise RuntimeError('Already-running demo terminal required')
    try:
        with WriterLock(out.with_suffix('.lock')):
            if out.exists():raise RuntimeError('Existing attempt: inspect evidence; never resend this request')
            identity();positions=m.positions_get();orders=m.orders_get()
            if positions is None or orders is None:raise RuntimeError('Broker exposure unavailable')
            selected=[p for p in positions if p.identifier==data['position'] and p.ticket==data['ticket']]
            if len(selected)!=1:raise RuntimeError('Exact selected position is no longer open')
            p=selected[0];request=data['request'];history=m.history_deals_get(position=p.identifier)
            if history is None:raise RuntimeError('Position history unavailable')
            opening=[d for d in history if d.entry==0]
            closing=[d for d in history if d.entry==1]
            if (len(opening)!=1 or len(opening)+len(closing)!=len(history)
                    or len({d.ticket for d in history})!=len(history)
                    or opening[0].order!=data['order'] or opening[0].magic!=26091801
                    or D(str(opening[0].volume))!=D(request['volume'])
                    or p.symbol!=request['symbol'] or p.type!=(0 if request['side']=='BUY' else 1)
                    or any(d.position_id!=p.identifier or d.symbol!=p.symbol for d in history)
                    or any(d.type!=1-p.type or D(str(d.volume))<=0 for d in closing)
                    or sum((D(str(d.volume)) for d in closing),D(0))+D(str(p.volume))!=D(request['volume'])):
                raise RuntimeError('Original opening and current remainder are not proven')
            spec=m.symbol_info(p.symbol);quote=m.symbol_info_tick(p.symbol)
            remaining=reduction_volume(p.volume,data['amount'],spec.volume_min,spec.volume_step)
            stamp=utc_fill_time(SimpleNamespace(source_clock=manifest['source_clock']),datetime.fromtimestamp(quote.time_msc/1000,timezone.utc))
            if not 0<=(datetime.now(timezone.utc)-stamp).total_seconds()<=float(policy.max_quote_age_seconds):
                raise RuntimeError('Fresh broker quote required')
            native=dict(action=m.TRADE_ACTION_DEAL,position=p.ticket,symbol=p.symbol,
                volume=float(data['amount']),type=1-p.type,price=quote.bid if p.type==0 else quote.ask,
                deviation=int(D(policy.slippage_buffer)/D(str(spec.point))),
                type_filling=market_fill(spec,product=True),type_time=m.ORDER_TIME_GTC,
                magic=0,comment='manual-partial-test')
            check=m.order_check(native)
            if not check or check.retcode!=0:raise RuntimeError('Broker rejected partial-close preflight')
            identity();current=m.positions_get()
            if current is None or [tuple(x) for x in current]!=[tuple(x) for x in positions]:
                # Ignore floating P/L/quotes, compare only execution identity/contract below.
                keys=('identifier','ticket','symbol','type','volume','price_open','sl','tp')
                if current is None or [[getattr(x,k) for k in keys] for x in current]!=[[getattr(x,k) for k in keys] for x in positions]:
                    raise RuntimeError('Position changed during preflight')
            record=dict(status='ATTEMPTED',account_id=binding['account_id'],position=p.identifier,
                original_volume=str(p.volume),closed_volume=data['amount'],remaining_volume=str(remaining),
                sl=p.sl,tp=p.tp,at=datetime.now(timezone.utc).isoformat(),orders_sent=1)
            atomic_json(out,record)  # Durable before the only native send; no replay.
            try:
                result=m.order_send(native)
                record['retcode']=getattr(result,'retcode',None)
            except Exception:
                record['status']='UNCERTAIN';atomic_json(out,record);raise
            for _ in range(20):
                identity();live=m.positions_get();deals=m.history_deals_get(position=p.identifier)
                left=[x for x in (live or ()) if x.identifier==p.identifier]
                new=[d for d in (deals or ()) if d.ticket not in {x.ticket for x in history}]
                if (len(left)==1 and D(str(left[0].volume))==remaining and left[0].sl==p.sl and left[0].tp==p.tp
                        and len(new)==1 and new[0].entry==1 and new[0].type==1-p.type
                        and D(str(new[0].volume))==D(data['amount'])):
                    record.update(status='CONFIRMED_REDUCTION',deal=new[0].ticket,
                        realized_net=sum(getattr(new[0],k) for k in ('profit','commission','swap','fee')))
                    break
                time.sleep(.25)
            if record['status']=='ATTEMPTED':record['status']='UNCONFIRMED_NO_RETRY'
            atomic_json(out,record);print(json.dumps(record))
            return 0 if record['status']=='CONFIRMED_REDUCTION' else 2
    finally:m.shutdown()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--child',action='store_true');parser.add_argument('--run-demo',action='store_true')
    parser.add_argument('--account');parser.add_argument('--position',type=int)
    parser.add_argument('--reduce-lots');parser.add_argument('--request-id')
    args=parser.parse_args()
    if args.child:return child(json.load(sys.stdin))
    if not args.run_demo:parser.error('Explicit --run-demo required')
    account=str(UUID(args.account));request_id=str(UUID(args.request_id))
    sys.path.insert(0,str(ROOT/'web'));os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
    import django;django.setup()
    from django.conf import settings
    from operations.models import AccountConfiguration
    from operations.account_supervisor import private_env
    cfg=AccountConfiguration.objects.get(account_id=account,state='APPROVED',account__environment='demo')
    ledger=Path(settings.ACCOUNT_RUNTIME_ROOT)/'workspaces'/account/'native.json'
    attempts=json.loads(ledger.read_text(encoding='utf8'))['attempts']
    owned=[a for a in attempts.values() if a.get('position_id')==args.position and a['status']=='FILLED']
    if len(owned)!=1:raise RuntimeError('Exactly one ledger-owned open allocation required')
    out=ROOT/'data/product_platform/acceptance'/('manual_reduction_'+request_id+'.json')
    data=dict(manifest=cfg.manifest,identity=settings.ACCOUNT_FINGERPRINT_KEY,position=args.position,ticket=args.position,
        request=owned[0]['request'],order=owned[0]['order_ticket'],amount=args.reduce_lots,output=str(out))
    env=private_env();env['PYTHONPATH']=str(ROOT/'src')+os.pathsep+str(ROOT/'web')
    result=subprocess.run([str(ROOT/'venv/Scripts/python.exe'),__file__,'--child'],input=json.dumps(data),
        text=True,env=env,cwd=ROOT,timeout=40,creationflags=subprocess.CREATE_NO_WINDOW)
    return result.returncode


if __name__=='__main__':sys.exit(main())
