"""Read-only demo evidence diagnostic. No settings, orders or process changes."""
import argparse
from datetime import datetime, UTC
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace as Bag

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'web'))
sys.path.insert(0,str(ROOT/'src'))


def child():
    import MetaTrader5 as mt5
    from demo_acceptance_probe import probe
    from trading_app.p2.demo.channel_sizing import observe, decision
    from trading_app.p2.demo.equity_sizing import allocation_lots
    from trading_app.p2.demo.native_broker import NativeBroker
    from trading_app.p2.demo.recovery_inspection import ReadOnlyModule
    value=json.load(sys.stdin);manifest=value['manifest']
    before=probe(mt5,manifest,value['identity'],inspect_exposure=True)
    if before.get('quote_status')!='FRESH_DEMO_QUOTE':
        return dict(status=before['status'],orders_sent=0)
    if not mt5.initialize(manifest['binding']['terminal_path'],timeout=5000):
        return dict(status='TERMINAL_UNAVAILABLE',orders_sent=0)
    try:
        account=mt5.account_info()
        if not account or account.trade_mode!=0:
            raise ValueError('DEMO_REQUIRED')
        broker=Bag(source=Bag(module=ReadOnlyModule(mt5),source_clock=manifest['source_clock']),
                   clock=lambda:datetime.now(UTC),settings=Bag(**manifest['settings']),
                   _exposure_version=NativeBroker._exposure_version)
        evidence=observe(broker)
        sizes={str(n):decision(n,str(account.equity),evidence) for n in (2,3)}
        base=allocation_lots(str(account.equity),value.get('lot_overrides',[]))
        # These are sizing previews, not order admission or broker fills.
        sizing=dict(balance_usd=str(account.balance),equity_usd=str(account.equity),
                    base_lots_per_allocation=str(base),
                    lots_if_enabled={n:str(base*choice[0]) for n,choice in sizes.items()})
    finally:
        mt5.shutdown()
    after=probe(mt5,manifest,value['identity'],inspect_exposure=True)
    return dict(status=evidence['status'],open_positions_observed=len(evidence.get('open_positions',[])),
                closed_positions_observed=len(evidence.get('closed_positions',[])),
                eligible_sl_losses=sum(p['sl_loss'] for p in evidence.get('closed_positions',[])),
                hypothetical_if_enabled=sizes,**sizing,orders_sent=0,
                exposure_unchanged=(before.get('position_details')==after.get('position_details')
                                    and before.get('pending_tickets')==after.get('pending_tickets')))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--account',help='Product account UUID; omitted means all approved demo accounts')
    parser.add_argument('--child',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.child:
        print(json.dumps(child()));return
    os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
    import django;django.setup()
    from django.conf import settings
    from operations.models import AccountConfiguration
    from operations.account_supervisor import private_env
    rows=AccountConfiguration.objects.select_related('account').filter(state='APPROVED',account__environment='demo')
    if args.account:rows=rows.filter(account_id=args.account)
    results=[]
    for row in rows:
        process=subprocess.run([str(ROOT/'venv/Scripts/python.exe'),str(Path(__file__).resolve()),'--child'],
            input=json.dumps(dict(manifest=row.manifest,identity=settings.ACCOUNT_FINGERPRINT_KEY,
                                  lot_overrides=row.account.lot_overrides)),
            capture_output=True,text=True,env=private_env(),timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
        result=json.loads(process.stdout) if process.returncode==0 else dict(status='READ_FAILED',orders_sent=0)
        results.append(dict(account=str(row.account_id),broker=row.account.broker,
                            option_enabled=row.account.channel_lot_increases,**result))
    print(json.dumps(results,indent=2))


if __name__=='__main__':main()
