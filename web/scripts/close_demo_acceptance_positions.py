"""Bounded cleanup for explicitly identified isolated-test orders, never manual positions."""
import argparse
from datetime import datetime,timedelta,timezone
import hmac
import os
from types import SimpleNamespace
import json
from pathlib import Path
import re
import sys
import time
import MetaTrader5 as mt5

ROOT=Path(__file__).resolve().parents[2]


def close_test_positions(run, account_id=None, *, running=None):
    if not re.fullmatch(r'acceptance_demo_\d{8}_\d{6}_[a-f0-9]{6}',run):
        raise ValueError('Named acceptance run required')
    from trading_app.config import _read_dotenv
    from trading_app.p2.demo.account_adapter import identity_fingerprint
    key=os.environ.get('WEB_ACCOUNT_FINGERPRINT_KEY') or _read_dotenv(ROOT/'web/.env').get('WEB_ACCOUNT_FINGERPRINT_KEY','')
    if len(key)<32:raise ValueError('Product identity key unavailable')
    base=ROOT/'data/product_platform/acceptance'/run/'runtime'
    if account_id is not None:
        from uuid import UUID
        account_id=str(UUID(account_id))
        if not (base/'workspaces'/account_id/'native.json').is_file():
            raise ValueError('Account is not in this acceptance run')
    for ledger in (base/'workspaces').glob('*/native.json'):
        account=ledger.parent.name
        if account_id is not None and account!=account_id:continue
        binding=json.loads((ledger.parent/'binding.json').read_text())
        cfg=json.loads((base/'configs'/(account+'.json')).read_text())
        if cfg['binding']['account_id']!=account or cfg['binding']['identity_fingerprint']!=binding['identity_fingerprint']:
            raise ValueError('Test binding mismatch')
        if running is None:
            sys.path.insert(0,str(ROOT/'web'))
            from reporting.mt5_source import running_terminal
            running=running_terminal
        if not running(Path(binding['terminal_path']).resolve()):
            raise ValueError('Test terminal unavailable; use protected terminal recovery first')
        if not mt5.initialize(binding['terminal_path'],timeout=5000):raise ValueError('Test terminal unavailable')
        try:
            info=mt5.account_info()
            terminal=mt5.terminal_info()
            settings=SimpleNamespace(**cfg['settings'])
            if (not info or info.trade_mode!=mt5.ACCOUNT_TRADE_MODE_DEMO or info.server!=settings.expected_server
                    or not terminal or Path(terminal.path).resolve()!=Path(binding['terminal_path']).resolve().parent
                    or not hmac.compare_digest(identity_fingerprint(settings,info.login,key.encode()),binding['identity_fingerprint'])):
                raise ValueError('Test demo identity mismatch')
            for a in json.loads(ledger.read_text())['attempts'].values():
                order=a.get('order_ticket')
                if not order: continue
                t=datetime.fromisoformat(a['attempted_at'])
                deals=mt5.history_deals_get(t-timedelta(hours=4),datetime.now(timezone.utc)+timedelta(hours=4))
                if deals is None:raise ValueError('Broker history unavailable')
                exact=[d for d in deals if d.order==order and d.entry==0 and d.magic==26091801 and d.symbol==a['request']['symbol']]
                if len(exact)!=1:raise ValueError('Test entry deal ambiguous')
                deal=exact[0]
                positions=mt5.positions_get()
                if positions is None:raise ValueError('Broker exposure unavailable')
                p=next((p for p in positions if p.identifier==deal.position_id),None)
                if p is None:continue
                if p.magic!=26091801 or p.type!=deal.type or p.symbol!=deal.symbol or p.volume>deal.volume:
                    raise ValueError('Test position identity changed')
                q=mt5.symbol_info_tick(p.symbol);symbol=mt5.symbol_info(p.symbol)
                if not q or not symbol or not symbol.filling_mode&3:raise ValueError('Broker quote/filling unavailable')
                from trading_app.p2.demo.account_history import utc_fill_time
                qt=utc_fill_time(SimpleNamespace(source_clock=cfg['source_clock']),datetime.fromtimestamp(q.time_msc/1000,timezone.utc))
                if not 0<=(datetime.now(timezone.utc)-qt).total_seconds()<=float(cfg['settings']['max_quote_age_seconds']):
                    raise ValueError('Quote not fresh enough to close test position')
                request=dict(action=mt5.TRADE_ACTION_DEAL,position=p.ticket,symbol=p.symbol,volume=p.volume,
                    type=mt5.ORDER_TYPE_BUY if p.type==mt5.ORDER_TYPE_SELL else mt5.ORDER_TYPE_SELL,
                    price=q.ask if p.type==mt5.ORDER_TYPE_SELL else q.bid,
                    type_filling=mt5.ORDER_FILLING_FOK if symbol.filling_mode&1 else mt5.ORDER_FILLING_IOC,
                    deviation=int(float(cfg['settings']['slippage_buffer'])/symbol.point),magic=26091801,comment='demo acceptance cleanup')
                check=mt5.order_check(request)
                if not check or check.retcode!=0:raise ValueError('Test close rejected')
                marker=ledger.parent/('cleanup-'+str(p.ticket)+'.json')
                with marker.open('x') as f:json.dump({'ticket':p.ticket,'time':datetime.now(timezone.utc).isoformat()},f)
                result=mt5.order_send(request)
                print(info.server,'test-only close result',getattr(result,'retcode',None))
                time.sleep(.5)
            print(info.server,'positions',mt5.positions_total(),'pending',mt5.orders_total())
        finally:mt5.shutdown()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',required=True)
    parser.add_argument('--account',help='Restrict cleanup to one account UUID inside this acceptance run')
    args=parser.parse_args()
    close_test_positions(args.run,args.account)
