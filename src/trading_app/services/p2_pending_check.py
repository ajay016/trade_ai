"""Bounded read-only LIMIT capability probe; no execution ledger or order_send."""
import argparse
from dataclasses import replace
from datetime import timedelta
import json
import multiprocessing
from pathlib import Path

from trading_app.config import load_settings, HistoryOffsetMode
from trading_app.p2.demo.native_checks import NativeChecks
from trading_app.p2.demo.pending import check_limit_pair
from trading_app.p2.shadow.inputs import number
from trading_app.p2.shadow.quote_capture import LocalMT5Source
from trading_app.p2.storage.journal import atomic_json, utcnow
from trading_app.services.p2_demo_run import draft
from trading_app.services.p2_demo_shadow import safe_code
from trading_app.services.p2_exness_check import bounded_worker


def inspect(source,settings):
    try:
        source.initialize()
        broker=NativeChecks(source); facts=broker.snapshot()
        if not all(facts[k] for k in ('demo','hedging','connected','trade_allowed')):
            raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
        tick=number(facts['tick_size']); step=max(number('5'),number(facts['stops_distance'])*2)
        # Invented probe levels demonstrate request feasibility, not a trade idea.
        entry=((number(facts['ask'])+step)/tick).to_integral_value(rounding='ROUND_CEILING')*tick
        requests=[{'client_key':'capability-probe-'+str(i),'signal_key':'capability-probe',
            'allocation':i,'side':'SELL','symbol':settings.broker_symbol,
            'entry_kind':'LIMIT','price':str(entry),'volume':settings.lots_per_allocation,
            'sl':str(entry+step),'tp':str(entry-step*i),
            'expires_at':(utcnow()+timedelta(hours=1)).isoformat()} for i in (1,2)]
        result=check_limit_pair(broker,requests,facts,settings)
        source.check_identity()
        return {'status':'P2_PENDING_CHECK_PASSED' if not result['blockers'] else 'P2_PENDING_CHECK_BLOCKED',
            'checked_at':utcnow().isoformat(),'orders_sent':0,'read_only':True,
            'interpretation':'INVENTED_REQUEST_CHECK_ONLY_NOT_A_FILL_OR_PROFIT_RESULT',**result}
    finally:
        source.close()


def worker(settings,proposed,path):
    try:
        result=inspect(LocalMT5Source(settings,source_clock='utc'),proposed)
    except Exception as error:
        result={'status':'P2_PENDING_CHECK_BLOCKED','error':safe_code(error),'orders_sent':0}
    atomic_json(path,result)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--terminal-path')
    args=parser.parse_args(argv); root=Path.cwd(); proposed=draft(root)
    settings=replace(load_settings(root/'.env'),broker_name='Exness',broker_server=proposed.expected_server,
        broker_symbol=proposed.broker_symbol,mt5_history_offset_mode=HistoryOffsetMode.FIXED,
        mt5_history_time_offset_hours=0)
    if args.terminal_path: settings=replace(settings,mt5_terminal_path=Path(args.terminal_path))
    path=root/'data/p2/reports/pending_check.json'
    atomic_json(path,{'status':'P2_PENDING_CHECK_STARTING','orders_sent':0})
    process=multiprocessing.get_context('spawn').Process(target=worker,args=(settings,proposed,path))
    result=bounded_worker(process,path,timeout=35)
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='P2_PENDING_CHECK_PASSED' else 2


if __name__=='__main__':
    raise SystemExit(main())
