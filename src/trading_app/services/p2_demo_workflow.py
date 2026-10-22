"""Prepare or explicitly adopt the concurrent demo policy. Never starts trading."""
import argparse
from dataclasses import replace
import json
import multiprocessing
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.config import HistoryOffsetMode,load_settings
from trading_app.p2.demo.workflow_activation import prepare,adopt
from trading_app.p2.shadow.quote_capture import LocalMT5Source
from trading_app.p2.storage.journal import WriterLock,atomic_json
from trading_app.services.p2_demo_run import draft
from trading_app.services.p2_demo_shadow import safe_code
from trading_app.services.p2_exness_check import bounded_worker


def worker(root,settings,proposal,path,scratch,count,digest,lots=None,stop_policy=None):
    try:
        source=LocalMT5Source(settings,source_clock='utc')
        if lots:
            from trading_app.p2.demo.settings_migration import migrate
            result=migrate(source,proposal,root,scratch,lots,count,stop_policy=stop_policy)
        else:
            result=(adopt(source,proposal,root,scratch,count,digest) if digest else
                    prepare(source,proposal,root,scratch,count))
        atomic_json(path,result)
    except Exception as error:
        atomic_json(path,dict(status='P2_WORKFLOW_BLOCKED',error=safe_code(error),orders_sent=0,orders_enabled=False))


def run(root,count,terminal_path=None,digest=None,lots=None,stop_policy=None):
    # Locks cover rollback, settings loading, read-only reconciliation and all
    # publication. Never race a running controller or another migration worker.
    with WriterLock(root/'.secrets/p2/demo.lock'),WriterLock(root/'.secrets/p2/quotes.lock'):
        if lots:
            from trading_app.p2.demo.settings_migration import rollback
            from trading_app.services.p2_demo_run import paths
            rollback(root,paths(root)['key'].read_bytes())
        return run_locked(root,count,terminal_path,digest,lots,stop_policy)


def run_locked(root,count,terminal_path=None,digest=None,lots=None,stop_policy=None):
    proposal=draft(root)
    settings=replace(load_settings(root/'.env'),broker_name='Exness',broker_server=proposal.expected_server,
                     broker_symbol=proposal.broker_symbol,mt5_history_offset_mode=HistoryOffsetMode.FIXED,
                     mt5_history_time_offset_hours=0)
    if terminal_path:settings=replace(settings,mt5_terminal_path=Path(terminal_path))
    path=root/'data/p2/reports/workflow_activation.json'
    atomic_json(path,dict(status='P2_WORKFLOW_CHECKING',orders_sent=0,orders_enabled=False))
    with TemporaryDirectory(prefix='workflow-prepare-',dir=path.parent) as scratch:
        process=multiprocessing.get_context('spawn').Process(target=worker,
            args=(root,settings,proposal,path,Path(scratch),count,digest,lots,stop_policy))
        return bounded_worker(process,path,timeout=45)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','adopt','configure-approved','status'])
    parser.add_argument('--max-groups',type=int)
    parser.add_argument('--proposal-digest')
    parser.add_argument('--terminal-path')
    parser.add_argument('--lots-per-allocation',choices=['0.02','EQUITY_TIERS_V1'])
    parser.add_argument('--stop-policy',choices=['EQUITY90_SL32_V1'])
    args=parser.parse_args(argv);root=Path.cwd()
    if args.stop_policy and (args.command!='configure-approved' or args.lots_per_allocation!='EQUITY_TIERS_V1'):
        parser.error('--stop-policy requires configure-approved and EQUITY_TIERS_V1')
    if args.command!='status' and (args.max_groups is None or not 2<=args.max_groups<=10):
        parser.error('--max-groups must be an explicit value from 2 to 10')
    if args.command=='adopt' and not args.proposal_digest:parser.error('adopt requires --proposal-digest')
    if args.command!='adopt' and args.proposal_digest:parser.error('--proposal-digest belongs to adopt')
    if (args.command=='configure-approved') != bool(args.lots_per_allocation):
        parser.error('configure-approved requires --lots-per-allocation 0.02 or EQUITY_TIERS_V1')
    try:
        result=(json.loads((root/'data/p2/reports/workflow_activation.json').read_text()) if args.command=='status' else
                run(root,args.max_groups,args.terminal_path,args.proposal_digest,args.lots_per_allocation,args.stop_policy))
        # Account binding stays private in the saved report, not console/chat.
        public={k:v for k,v in result.items() if k not in ('proposal','inspection')}
        if result.get('proposal'):
            public.update(max_groups=result['proposal']['max_groups'],gross_risk_limit_usd=result['proposal']['gross_risk_limit_usd'])
        if result.get('inspection'):
            public['inspection']={k:v for k,v in result['inspection'].items() if k not in ('source_fingerprints',)}
        print(json.dumps(public,indent=2))
        return 0 if result['status'] in ('P2_WORKFLOW_PROPOSAL_READY','P2_WORKFLOW_ADOPTED','P2_WORKFLOW_ALREADY_ADOPTED','P2_SETTINGS_APPLIED','P2_SETTINGS_ALREADY_APPLIED') else 2
    except Exception as error:
        print(safe_code(error));return 2


if __name__=='__main__':raise SystemExit(main())
