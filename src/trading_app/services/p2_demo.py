"""Demo-core diagnostics: read-only MT5 preflight, never order submission."""
import argparse
from dataclasses import asdict, replace
import json
import multiprocessing
from pathlib import Path
import re

from trading_app.config import load_settings, HistoryOffsetMode
from trading_app.p2.config import local_path
from trading_app.p2.demo.engine import Settings
from trading_app.p2.shadow.quote_capture import LocalMT5Source
from trading_app.p2.storage.journal import atomic_json, WriterLock, utcnow
from trading_app.services.p2_exness_check import bounded_worker


def proposed(server,symbol):
    # Reviewable demo proposal only. No approval or execution flag is created.
    return Settings(server,symbol,'0.01','50','100','0.50','2.00','0.10','1.00','300','2')


def inspect(source):
    source.initialize()
    try:
        spec=source.specification(); quote=source.poll(); module=source.module
        account=module.account_info(); terminal=module.terminal_info()
        raw=module.symbol_info(source.settings.broker_symbol)
        blockers=[]
        if getattr(account,'margin_mode',None)!=2: blockers.append('HEDGING_REQUIRED')
        if quote['quality']!='OK': blockers.append(quote['quality'])
        if not getattr(account,'trade_allowed',False) or not getattr(account,'trade_expert',False) or not getattr(terminal,'trade_allowed',False) or getattr(terminal,'tradeapi_disabled',True):
            blockers.append('AUTOMATED_TRADING_DISABLED')
        if not spec['trade_enabled']: blockers.append('SYMBOL_TRADING_DISABLED')
        settings=proposed(source.settings.broker_server,source.settings.broker_symbol)
        checks=[]
        # FOK avoids planned partial fills. Unsupported filling is reported,
        # never silently changed into a different future execution policy.
        fok=bool(getattr(raw,'filling_mode',0)&1)
        if not fok: blockers.append('FOK_NOT_SUPPORTED')
        if not blockers:
            distance=max(10.0,float(spec['stops_distance'])+2*float(spec['tick_size']))
            digits=int(getattr(raw,'digits',2))
            for side in ('BUY','SELL'):
                direction=1 if side=='BUY' else -1
                price=float(quote['ask'] if side=='BUY' else quote['bid'])
                exit_price=float(quote['bid'] if side=='BUY' else quote['ask'])
                for allocation in (1,2):
                    source.check_identity()
                    request={'action':module.TRADE_ACTION_DEAL,'symbol':settings.broker_symbol,
                             'volume':float(settings.lots_per_allocation),
                             'type':module.ORDER_TYPE_BUY if side=='BUY' else module.ORDER_TYPE_SELL,
                             'price':price,'sl':round(exit_price-direction*distance,digits),
                             'tp':round(price+direction*distance*allocation,digits),
                             'type_filling':module.ORDER_FILLING_FOK,'type_time':module.ORDER_TIME_GTC}
                    result=module.order_check(request)
                    checks.append({'side':side,'allocation':allocation,'retcode':getattr(result,'retcode',None),
                                   'check_passed':getattr(result,'retcode',None)==0})
            if not all(c['check_passed'] for c in checks): blockers.append('HYPOTHETICAL_ORDER_CHECK_FAILED')
        return {'status':'P2_DEMO_PREFLIGHT_READY' if not blockers else 'P2_DEMO_PREFLIGHT_BLOCKED',
                'checked_at':utcnow().isoformat(),'blockers':blockers,'proposal':asdict(settings),
                'settings_digest':settings.digest,'proposal_approved':False,'checks':checks,
                'symbol_specification':spec,'quote_quality':quote['quality'],
                'orders_sent':0,'native_submission_implemented':False,
                'fresh_signal_shadow_verified':False,'interpretation':'HYPOTHETICAL_CHECKS_NOT_BROKER_FILL_GUARANTEES'}
    finally:
        source.close()


def _worker(settings,path):
    try:
        atomic_json(path,inspect(LocalMT5Source(settings,source_clock='utc')))
    except Exception as error:
        code=str(error).partition(':')[0]
        atomic_json(path,{'status':'P2_DEMO_PREFLIGHT_BLOCKED','error':code if re.fullmatch(r'P2_[A-Z0-9_]+',code) else 'P2_DEMO_PREFLIGHT_FAILED','orders_sent':0})


def run(root,terminal_path=None):
    if not (root/'pyproject.toml').is_file(): raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    prior=json.loads(local_path(root,'data/p2/reports/exness_check.json').read_text())
    if prior.get('broker')!='Exness' or prior.get('status')!='P2_EXNESS_CHECK_OK':
        raise ValueError('P2_EXNESS_CHECK_REQUIRED')
    settings=replace(load_settings(root/'.env'),broker_name='Exness',broker_server=prior['server'],
                     broker_symbol=prior['specification']['broker_symbol'],
                     mt5_history_offset_mode=HistoryOffsetMode.FIXED,mt5_history_time_offset_hours=0)
    if terminal_path: settings=replace(settings,mt5_terminal_path=Path(terminal_path))
    with WriterLock(local_path(root,'.secrets/p2/quotes.lock')):
        path=local_path(root,'data/p2/reports/demo_preflight.json')
        atomic_json(path,{'status':'P2_DEMO_PREFLIGHT_STARTING','orders_sent':0})
        worker=multiprocessing.get_context('spawn').Process(target=_worker,args=(settings,path))
        return bounded_worker(worker,path,timeout=30)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('proposal','preflight'))
    parser.add_argument('--terminal-path')
    args=parser.parse_args(argv)
    try:
        root=Path.cwd().resolve()
        if args.command=='proposal':
            prior=json.loads(local_path(root,'data/p2/reports/exness_check.json').read_text())
            if prior.get('status')!='P2_EXNESS_CHECK_OK' or prior.get('broker')!='Exness':
                raise ValueError('P2_EXNESS_CHECK_REQUIRED')
            settings=proposed(prior['server'],prior['specification']['broker_symbol'])
            result={'status':'P2_DEMO_PROPOSAL_ONLY','proposal':asdict(settings),'settings_digest':settings.digest,
                    'proposal_approved':False,'orders_enabled':False,'native_submission_implemented':False}
            with WriterLock(local_path(root,'.secrets/p2/demo.lock')):
                path=local_path(root,'data/p2/demo/settings.proposed.json')
                if path.exists() and json.loads(path.read_text())!=result:
                    raise ValueError('P2_DEMO_EXISTING_PROPOSAL_DIFFERS')
                atomic_json(path,result)
        else:
            result=run(root,args.terminal_path)
        print(json.dumps(result,indent=2))
        return 0 if result['status'] in {'P2_DEMO_PREFLIGHT_READY','P2_DEMO_PROPOSAL_ONLY'} else 2
    except Exception:
        print('P2_DEMO_PREFLIGHT_FAILED: see local setup; private details suppressed')
        return 2


if __name__=='__main__': raise SystemExit(main())
