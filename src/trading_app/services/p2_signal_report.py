"""Build/check a local chronology report from an existing verified historical replay."""

import argparse
from dataclasses import replace
from collections import Counter
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
import re

from trading_app.p2.config import local_path
from trading_app.p2.shadow.historical_replay import Scenario, reconstruct
from trading_app.p2.shadow.history import load_window
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.shadow.path_report import VERSION, build_case
from trading_app.p2.shadow.path_report_render import chart, html_report
from trading_app.p2.shadow.replay_money import MoneySource, attach_money, summarize as money_summary
from trading_app.config import load_settings
from trading_app.p2.signals.lifecycle import build_lifecycle, verify_saved_lifecycle
from trading_app.p2.signals.parser import PROFILES
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow
from trading_app.p2.storage.report_cache import digest, invalidate
from trading_app.services.p2_history import choose, directory_for, run as inspect_history


def file_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_text(path,text):
    temporary=path.with_name(path.name+'.tmp')
    with temporary.open('w',encoding='utf-8',newline='\n') as stream:
        stream.write(text);stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,path)


def check_files(folder,journal,run_id):
    try:
        binding=json.loads(local_path(folder,'binding.json').read_text(encoding='utf-8'))
        replay=(journal.lifecycle or {}).get('historical_replay')
        if binding['source_fingerprint']!=journal.source_fingerprint() or binding['replay_digest']!=digest(replay) or binding['run_id']!=run_id:
            raise ValueError()
        files=binding['files']
        if not {'report.json','index.html'}<=files.keys() or not 3<=len(files)<=7:
            raise ValueError()
        for name,expected in files.items():
            if name not in {'report.json','index.html',*(f'case_{i:02d}.png' for i in range(1,6))}:
                raise ValueError()
            if file_digest(local_path(folder,name))!=expected:
                raise ValueError()
        report=json.loads(local_path(folder,'report.json').read_text(encoding='utf-8'))
        if report['source_fingerprint']!=journal.source_fingerprint() or report['run_id']!=run_id:
            raise ValueError()
        if report.get('money') and report['money']['summary']!=money_summary(report['cases']):
            raise ValueError()
        return report
    except (OSError,ValueError,KeyError,TypeError):
        invalidate(journal.path)
        raise ValueError('P2_SIGNAL_REPORT_INVALID_OR_MISSING') from None


def run(root,provider,*,command='build',run_id='latest',scenario_index=1,renderer=chart,
        lots=None,risk_budget_usd=None,terminal_path=None,expected_server=None,money_source=None):
    if command not in {'build','check'} or type(scenario_index) is not int or not 1<=scenario_index<=24:
        raise ValueError('P2_SIGNAL_REPORT_ARGUMENTS_INVALID')
    if (risk_budget_usd is not None and lots is None) or (command=='check' and lots is not None):
        raise ValueError('P2_SIGNAL_REPORT_ARGUMENTS_INVALID')
    # Reuse the established source/retention/page/reference validation. It is
    # entirely offline and never manufactures a new scenario for the report.
    inspected=inspect_history(root,provider,command='inspect',run_id=run_id)
    path=local_path(root,'data/p2/raw/journal.jsonl')
    folder=local_path(root,'data/p2/reports/signal_paths')
    with WriterLock(local_path(root,'.secrets/p2/quotes.lock')),WriterLock(local_path(root,'.secrets/p2/process.lock')):
        journal=Journal(path,{},maintenance=True);verify_saved_lifecycle(journal)
        saved=(journal.lifecycle or {}).get('historical_replay')
        if not saved or saved['run_id']!=inspected['run_id'] or saved['source_fingerprint']!=journal.source_fingerprint():
            raise ValueError('P2_SIGNAL_REPORT_REPLAY_REQUIRED')
        if command=='check':
            report=check_files(folder,journal,saved['run_id'])
        else:
            if scenario_index>len(saved['scenarios']):
                raise ValueError('P2_SIGNAL_REPORT_SCENARIO_NOT_SAVED')
            scenario=saved['scenarios'][scenario_index-1];policy=Scenario(**scenario['scenario'])
            directory=directory_for(root,saved['run_id'])
            wrapper=json.loads((directory/'manifest.json').read_text(encoding='utf-8'));manifest=wrapper['manifest']
            if fingerprint(manifest)!=wrapper['digest'] or wrapper['digest']!=saved['manifest_digest']:
                raise ValueError('P2_HISTORY_HASH_MISMATCH')
            lifecycle=build_lifecycle(journal,provider)
            selected,_=choose(journal,lifecycle,manifest['signals'],manifest.get('skip_signals',0),manifest.get('publication_date_utc'))
            if {row['key'] for row in selected}!=set(scenario['records']):
                raise ValueError('P2_SIGNAL_REPORT_SELECTION_MISMATCH')
            cases=[]
            for index,row in enumerate(selected):
                published=timestamp(row['observation']['published_at']);end=published+timedelta(seconds=manifest['after_seconds'])
                quotes,coverage=load_window(directory,index,published-timedelta(seconds=manifest['before_seconds']),end)
                original=scenario['records'][row['key']]
                if any(k in coverage['issues'] for k in ('REGRESSING_TIME','INVALID_QUOTE')):
                    rebuilt={'status':'UNCERTAIN','reason':'SOURCE_QUOTE_QUALITY','legs':[],'audit':[],
                             'equal_weight_gross_price_units':None,'equal_weight_net_price_units':None}
                else:
                    rebuilt=reconstruct(row,lifecycle['events'],journal,quotes,policy)
                if original!={'coverage':coverage,**rebuilt}:
                    raise ValueError('P2_SIGNAL_REPORT_REPLAY_MISMATCH')
                cases.append(build_case(index+1,row,original,quotes,lifecycle,end))
            report={'version':VERSION,'run_id':saved['run_id'],'scenario_index':scenario_index,
                    'publication_date_utc':manifest.get('publication_date_utc'),
                    'scenario':scenario['scenario'],'source_fingerprint':journal.source_fingerprint(),
                    'replay_digest':digest(saved),'generated_at':utcnow().isoformat(),
                    'cost_basis':'DECLARED_SCENARIO_NOT_ACCOUNT_MEASUREMENT',
                    'cases':[{k:v for k,v in case.items() if k!='points'} for case in cases],
                    'orders_enabled':False,'ml_training_performed':False,'execution_eligible':False,
                    'interpretation':'CONDITIONAL_HISTORICAL_PATHS_NOT_ACTUAL_EXECUTION'}
            if lots is not None:
                if money_source is None:
                    settings=load_settings(root/'.env')
                    if terminal_path:
                        settings=replace(settings,mt5_terminal_path=Path(terminal_path))
                    if expected_server:
                        settings=replace(settings,broker_server=expected_server)
                    money_source=MoneySource(settings)
                # Publish money in the same source-bound managed report, never in
                # a detached file that could survive source deletion or expiry.
                report['money']=attach_money(report['cases'],money_source,lots,risk_budget_usd)
            invalidate(path);folder.mkdir(parents=True,exist_ok=True)
            os.environ['MPLCONFIGDIR']=str(local_path(root,'data/p2/reports/plot_cache'))
            try:
                for case in cases:
                    renderer(case,local_path(folder,f"case_{case['case']:02d}.png"))
                atomic_json(local_path(folder,'report.json'),report)
                atomic_text(local_path(folder,'index.html'),html_report(report))
                names=['report.json','index.html',*(f"case_{case['case']:02d}.png" for case in cases)]
                # Publish the binding last. A crash without a complete binding is
                # scrubbed on the next journal open, never accepted as a report.
                binding={'version':VERSION,'run_id':saved['run_id'],'source_fingerprint':journal.source_fingerprint(),
                         'replay_digest':digest(saved),'files':{name:file_digest(local_path(folder,name)) for name in names}}
                atomic_json(local_path(folder,'binding.json'),binding)
                if check_files(folder,journal,saved['run_id'])!=report:
                    raise ValueError('P2_SIGNAL_REPORT_SAVED_MISMATCH')
            except BaseException:
                invalidate(path)
                raise
        return {'status':'P2_SIGNAL_REPORT_OK' if command=='build' else 'P2_SIGNAL_REPORT_VALID',
                'run_id':report['run_id'],'scenario_index':report['scenario_index'],'scenario':report['scenario'],
                'signals':len(report['cases']),'outcomes':dict(Counter(case['outcome'] for case in report['cases'])),
                'later_uncredited_target_touches':sum(len(case['later_target_touches']) for case in report['cases']),
                'net_pnl_usd':None,'saved_report_verified':True,'orders_enabled':False,'ml_training_performed':False,
                'money':report.get('money',{}).get('summary'),
                'report':'data/p2/reports/signal_paths/index.html'}


def main(argv=None):
    parser=argparse.ArgumentParser(description='Local P2 source-bound signal chronology reports; no orders')
    parser.add_argument('command',choices=('build','check'))
    parser.add_argument('--provider',required=True,choices=sorted(PROFILES))
    parser.add_argument('--run-id',default='latest')
    parser.add_argument('--scenario-index',type=int,default=1,help='One-based index in the saved historical replay; no new assumptions')
    parser.add_argument('--lots',help='Explicit lots per allocation; adds read-only MT5 money calculations')
    parser.add_argument('--risk-budget-usd')
    parser.add_argument('--terminal-path')
    parser.add_argument('--expected-server')
    args=parser.parse_args(argv)
    try:
        print('P2_SIGNAL_REPORT_STARTING: source verification; optional read-only money calculation; no orders.',flush=True)
        print(json.dumps(run(Path.cwd().resolve(),**vars(args)),indent=2));return 0
    except Exception as error:
        code=str(error).partition(':')[0]
        if not re.fullmatch(r'P2_[A-Z0-9_]{1,70}',code):
            code='P2_SIGNAL_REPORT_LOCAL_FAILURE'
        print(f'{code}: see docs/p2_signal_report.md; private details suppressed');return 2


if __name__=='__main__':
    raise SystemExit(main())
