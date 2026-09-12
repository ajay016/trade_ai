"""Build/check a capture-bound receipt shadow report; offline, no orders."""

import argparse
import json
from pathlib import Path
import re

from trading_app.p2.config import local_path, load_retention_days
from trading_app.p2.shadow.inputs import Quote, load_inputs, validate_quotes
from trading_app.p2.shadow.scenario import bound_assumptions
from trading_app.p2.shadow.capture_series import combine
from trading_app.p2.shadow.live_report import evaluate, render
from trading_app.p2.shadow.quote_capture import materialize
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.signals.parser import PROFILES
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json
from trading_app.p2.storage.live_report_cache import invalidate
from trading_app.services.p2_capture import selected_run
from trading_app.services.p2_signal_report import atomic_text, file_digest
from trading_app.services.p2_shadow_replay import market_path


def inputs(root,directory,capture,assumptions_file,provider):
    bound = bound_assumptions(capture, provider)
    if bound is not None:
        if assumptions_file is not None:
            raise ValueError('P2_SCENARIO_OVERRIDE_FORBIDDEN')
        quotes = []
        if capture['quotes_exported']:
            path = local_path(directory, 'quotes.jsonl')
            if path.stat().st_size > 32000000:
                raise ValueError('P2_REPLAY_INPUT_LIMIT')
            quotes = [Quote(**json.loads(line)) for line in path.read_text(encoding='utf-8').splitlines()]
            validate_quotes(quotes)
        return quotes, bound
    if assumptions_file is None:
        return [],None
    if not capture['quotes_exported']:
        raise ValueError('P2_LIVE_REPORT_CAPTURE_NOT_READY')
    return load_inputs(local_path(directory,'quotes.jsonl'),market_path(root,assumptions_file))


def bundle(root,directories,provider,assumptions_file):
    if len(directories)==1:
        cap=materialize(directories[0])
        quotes,policy=inputs(root,directories[0],cap,assumptions_file,provider)
        return cap,quotes,policy
    if assumptions_file is not None:
        raise ValueError('P2_SERIES_REQUIRES_CAPTURED_SETTINGS')
    captures=[];batches=[];quote_count=0
    for directory in directories:
        cap=materialize(directory);captures.append(cap)
        path=local_path(directory,'quotes.jsonl')
        if cap['quotes_exported']:
            if path.stat().st_size>32000000:
                raise ValueError('P2_REPLAY_INPUT_LIMIT')
            batches.append([Quote(**json.loads(line)) for line in path.read_text(encoding='utf-8').splitlines()])
        else:
            batches.append([])
        quote_count+=len(batches[-1])
        if quote_count>100000:
            raise ValueError('P2_SERIES_QUOTE_LIMIT')
    return combine(captures,batches,provider)


def run(root,provider,command='build',run_id='latest',assumptions_file=None,run_ids=None):
    if command not in {'build','check'} or (command=='check' and assumptions_file is not None):
        raise ValueError('P2_LIVE_REPORT_ARGUMENTS_INVALID')
    if not (root/'pyproject.toml').is_file():
        raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    requested=run_ids if run_ids is not None else [run_id]
    if not 1<=len(requested)<=24:
        raise ValueError('P2_SERIES_CAPTURE_LIMIT')
    directories=[selected_run(root,identifier) for identifier in requested]
    identifiers=[directory.name for directory in directories]
    if len(set(identifiers))!=len(identifiers):
        raise ValueError('P2_SERIES_DUPLICATE_RUN')
    path=local_path(root,'data/p2/raw/journal.jsonl')
    folder=local_path(root,'data/p2/reports/live_shadow')
    if not path.is_file():
        raise ValueError('P2_NO_RECORDED_DATA')
    with WriterLock(local_path(root,'.secrets/p2/quotes.lock')),WriterLock(local_path(root,'.secrets/p2/process.lock')):
        journal=Journal(path,{},maintenance=True)
        journal.expire(load_retention_days(root));parse_journal(journal,provider)
        lifecycle=build_lifecycle(journal,provider)
        directory=directories[0]
        if command=='check':
            try:
                binding=json.loads(local_path(folder,'binding.json').read_text())
                if (binding['source_fingerprint']!=journal.source_fingerprint() or binding['provider']!=provider or
                        binding.get('run_ids',[binding['run_id']])!=identifiers):
                    raise ValueError()
                for name in ('report.json','index.html'):
                    if file_digest(local_path(folder,name))!=binding['files'][name]:
                        raise ValueError()
                assumptions_file=binding['assumptions_file']
                if assumptions_file and file_digest(market_path(root,assumptions_file))!=binding['assumptions_digest']:
                    raise ValueError()
                capture,quotes,assumptions=bundle(root,directories,provider,assumptions_file)
                if capture['capture_digest']!=binding['capture_digest']:
                    raise ValueError()
                rebuilt=evaluate(journal,lifecycle,capture,quotes,assumptions)
                report=json.loads(local_path(folder,'report.json').read_text())
                if report!=rebuilt or local_path(folder,'index.html').read_text(encoding='utf-8')!=render(report):
                    raise ValueError()
            except (OSError,ValueError,RuntimeError,KeyError,TypeError):
                invalidate(path)
                raise ValueError('P2_LIVE_REPORT_INVALID_REBUILD_REQUIRED') from None
        else:
            capture,quotes,assumptions=bundle(root,directories,provider,assumptions_file)
            report=evaluate(journal,lifecycle,capture,quotes,assumptions)
            if assumptions_file:
                assumptions_file=market_path(root,assumptions_file).relative_to(root).as_posix()
            binding={'source_fingerprint':journal.source_fingerprint(),'provider':provider,'run_id':directory.name,
                     'run_ids':identifiers,
                     'capture_digest':capture['capture_digest'],'assumptions_file':assumptions_file,
                     'assumptions_digest':file_digest(market_path(root,assumptions_file)) if assumptions_file else None}
            invalidate(path)
            try:
                atomic_json(local_path(folder,'report.json'),report)
                atomic_text(local_path(folder,'index.html'),render(report))
                binding['files']={name:file_digest(local_path(folder,name)) for name in ('report.json','index.html')}
                atomic_json(local_path(folder,'binding.json'),binding)
                if json.loads(local_path(folder,'report.json').read_text())!=report:
                    raise ValueError('P2_LIVE_REPORT_WRITE_FAILED')
            except BaseException:
                invalidate(path);raise
        return {'status':'P2_LIVE_REPORT_OK' if command=='build' else 'P2_LIVE_REPORT_VERIFIED',
                'run_id':directory.name,'run_ids':identifiers,'readiness':report['readiness'],'capture_issues':capture['issues'],
                'capture_boundaries':capture.get('capture_boundaries',[]),
                'selection_counts':report['selection_counts'],'summary':report['summary'],
                'lots_tp1':report['lots_tp1'],'lots_tp2':report['lots_tp2'],
                'lots_total_per_signal':report['lots_total_per_signal'],
                'saved_report_verified':True,'scenario_precommitted':report['scenario_precommitted'],'orders_enabled':False,
                'report':'data/p2/reports/live_shadow/index.html'}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('build','check'))
    p.add_argument('--provider',required=True,choices=sorted(PROFILES))
    p.add_argument('--run-id',dest='run_ids',action='append',help='Repeat in chronological order to follow a series; default latest')
    p.add_argument('--assumptions',dest='assumptions_file',help='Explicit scenario JSON under data/p2/market; omit for coverage report')
    args=p.parse_args(argv)
    try:
        print(json.dumps(run(Path.cwd().resolve(),**vars(args)),indent=2));return 0
    except Exception as error:
        code=str(error).partition(':')[0]
        if not re.fullmatch(r'P2_[A-Z0-9_]{1,70}',code):code='P2_LIVE_REPORT_LOCAL_FAILURE'
        print(code+': see docs/p2_live_report.md; private details suppressed');return 2


if __name__=='__main__':
    raise SystemExit(main())
