"""Read broker evidence from the exact isolated demo terminal. No order methods."""
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import sys
from uuid import UUID
import MetaTrader5 as mt5
from reporting.mt5_source import running_terminal

data=json.load(sys.stdin)
target=Path(r'C:\ProgramData\TradeHum\terminals')/UUID(data['account']).hex/'terminal64.exe'
if not running_terminal(target) or not mt5.initialize(str(target),portable=True,timeout=4000):
    raise SystemExit('Demo IPC unavailable')
try:
    t=mt5.terminal_info()
    a=mt5.account_info()
    if not a or not t or not t.connected or a.trade_mode!=mt5.ACCOUNT_TRADE_MODE_DEMO or a.login!=int(data['login']) or a.server!=data['server'] or Path(t.path)!=target.parent:
        raise SystemExit('Demo broker identity unconfirmed')
    positions=mt5.positions_get()
    orders=mt5.orders_get()
    now=datetime.now(timezone.utc)
    deals=mt5.history_deals_get(now-timedelta(hours=8),now+timedelta(hours=8))
    if positions is None or orders is None or deals is None:
        raise SystemExit('Broker state unavailable')
    fills=[{'order':d.order,'volume':d.volume,'price':d.price} for d in deals
           if d.order in data['tickets'] and d.entry==0 and d.magic==26091801]
    print(json.dumps({'positions':len(positions),'pending':len(orders),'fills':fills}))
finally:
    mt5.shutdown()
