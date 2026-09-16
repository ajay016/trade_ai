"""Freeze, collect and compare an Exness historical signal cohort; no orders."""
import argparse
from dataclasses import replace
from datetime import timedelta
import json
import multiprocessing
from pathlib import Path
import re
import uuid

from trading_app.config import load_settings, HistoryOffsetMode
from trading_app.p2.config import local_path, load_retention_days
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.shadow.quote_capture import LocalMT5Source
from trading_app.p2.shadow.stop_study import frozen_plan, collect_window, load_quotes, compare, summarize, VERSION
from trading_app.p2.shadow.stop_study_report import render
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow
from trading_app.services.p2_exness_check import bounded_worker


def directory_for(root, run_id):
    base = local_path(root, 'data/p2/market/stop_study')
    if run_id == 'latest':
        run_id = json.loads((base/'latest.json').read_text())['run_id']
    if not re.fullmatch(r'\d{8}T\d{6}Z-[a-f0-9]{8}', run_id):
        raise ValueError('P2_STUDY_RUN_ID_INVALID')
    return local_path(root, 'data/p2/market/stop_study/'+run_id)


def _worker(settings, directory, start, end):
    path = directory/'coverage.json'
    source = LocalMT5Source(settings, source_clock='utc')
    try:
        source.initialize()
        source.specification()
        result = collect_window(source, directory, timestamp(start), timestamp(end))
        atomic_json(path, result | {'status': 'P2_STUDY_WINDOW_SAVED'})
    except Exception as error:
        code = str(error).partition(':')[0]
        atomic_json(path, {'status': 'P2_STUDY_WINDOW_BLOCKED',
                          'error': code if re.fullmatch(r'P2_[A-Z0-9_]+', code) else 'P2_STUDY_WINDOW_FAILED'})
    finally:
        source.close()


def run(root, command, *, run_id='latest', start=None, end=None, provider='fxtradingvision',
        limit=500, terminal_path=None, max_signals=500):
    if not (root/'pyproject.toml').is_file():
        raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    if type(max_signals) is not int or not 1 <= max_signals <= 500:
        raise ValueError('P2_STUDY_BOUNDS')
    with WriterLock(local_path(root,'.secrets/p2/process.lock')), WriterLock(local_path(root,'.secrets/p2/quotes.lock')):
        journal = Journal(local_path(root,'data/p2/raw/journal.jsonl'), {}, maintenance=True)
        journal.expire(load_retention_days(root))
        if command == 'freeze':
            if not start or not end or timestamp(end) > utcnow():
                raise ValueError('P2_STUDY_DATES_REQUIRED')
            parse_journal(journal, provider)
            plan = frozen_plan(journal, provider, start, end, limit)
            report = json.loads(local_path(root,'data/p2/reports/exness_check.json').read_text())
            if report.get('status') != 'P2_EXNESS_CHECK_OK' or report.get('broker') != 'Exness':
                raise ValueError('P2_STUDY_EXNESS_CHECK_REQUIRED')
            plan.update(server=report['server'], broker_symbol=report['specification']['broker_symbol'],
                        created_at=utcnow().isoformat())
            directory = directory_for(root, utcnow().strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8])
            directory.mkdir(parents=True, exist_ok=False)
            atomic_json(directory/'plan.json', {'plan': plan, 'digest': fingerprint(plan)})
            atomic_json(directory.parent/'latest.json', {'run_id':directory.name})
            return {'status':'P2_STUDY_FROZEN', 'run_id':directory.name, 'selected':len(plan['revisions']),
                    'available':plan['available_initial_signals'], 'start':start, 'end':end, 'orders_enabled':False}
        directory = directory_for(root, run_id)
        wrapper = json.loads((directory/'plan.json').read_text())
        plan = wrapper['plan']
        if wrapper['digest'] != fingerprint(plan) or plan['version'] != VERSION:
            raise ValueError('P2_STUDY_PLAN_CHANGED')
        if plan['source_fingerprint'] != journal.source_fingerprint():
            raise ValueError('P2_STUDY_SOURCE_CHANGED')
        rows = [journal.rows[revision] for revision in plan['revisions']]
        settings = None
        if command == 'collect':
            settings = replace(load_settings(root/'.env'), broker_name='Exness', broker_server=plan['server'],
                               broker_symbol=plan['broker_symbol'], mt5_history_offset_mode=HistoryOffsetMode.FIXED,
                               mt5_history_time_offset_hours=0)
            if terminal_path:
                settings = replace(settings, mt5_terminal_path=Path(terminal_path))
        records, attempted = [], 0
        for index, row in enumerate(rows):
            window = directory/f'w{index:03d}'
            path = window/'coverage.json'
            cutoff = timestamp(row['observation']['published_at'])
            left, right = cutoff-timedelta(seconds=plan['before_seconds']), cutoff+timedelta(seconds=plan['after_seconds'])
            coverage = json.loads(path.read_text()) if path.exists() else {}
            if command == 'collect' and coverage.get('status') != 'P2_STUDY_WINDOW_SAVED' and attempted < max_signals:
                attempted += 1
                atomic_json(path, {'status':'P2_STUDY_WINDOW_STARTING', 'orders_enabled':False})
                worker = multiprocessing.get_context('spawn').Process(target=_worker,
                    args=(settings, window, left.isoformat(), right.isoformat()))
                coverage = bounded_worker(worker, path, timeout=60)
                print(json.dumps({'window':index+1,'of':len(rows),**coverage}), flush=True)
                # A failed native connection/request must not launch hundreds of
                # retries. Completed windows remain reusable by explicit resume.
                if coverage.get('status') != 'P2_STUDY_WINDOW_SAVED':
                    break
            if coverage.get('status') != 'P2_STUDY_WINDOW_SAVED':
                continue
            quotes, quality = load_quotes(window,left,right,coverage)
            records.append(compare(row,journal,quotes,quality,plan))
            if command == 'report' and len(records) % 10 == 0:
                print(json.dumps({'evaluated':len(records),'of':len(rows),'phase':'OFFLINE_REPORT'}),flush=True)
        summary = summarize(records,len(rows)) | {'run_id':directory.name,'version':VERSION,
                   'created_at':utcnow().isoformat(),'source_fingerprint':journal.source_fingerprint(),
                   'start':plan['start'],'end_exclusive':plan['end'],
                   'assumptions':{k:plan[k] for k in ('after_seconds','entry_policy','max_entry_deviation_price_units',
                       'latency_seconds','slippage_price_units','round_trip_cost_price_units','provider_updates')}}
        # Detailed derived signal prices/exits live in the scrubbed journal, not
        # an orphan export that survives source deletion or retention expiry.
        lifecycle = build_lifecycle(journal,plan['provider'])
        lifecycle['stop_study'] = {'plan_digest':wrapper['digest'],'summary':summary,'records':records}
        journal.save_lifecycle(lifecycle)
        journal.compact()
        atomic_json(local_path(root,'data/p2/reports/stop_study_summary.json'),summary)
        render(root,summary,records)
        return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('freeze','collect','report'))
    parser.add_argument('--run-id',default='latest')
    parser.add_argument('--start'); parser.add_argument('--end')
    parser.add_argument('--provider',default='fxtradingvision')
    parser.add_argument('--limit',type=int,default=500)
    parser.add_argument('--max-signals',type=int,default=500)
    parser.add_argument('--terminal-path')
    args = parser.parse_args(argv)
    try:
        result = run(Path.cwd().resolve(),**vars(args))
        print(json.dumps(result,indent=2))
        return 0 if result.get('pending',0)==0 else 2
    except KeyboardInterrupt:
        print('P2_STUDY_INTERRUPTED: saved batches retained; resume same run')
        return 130
    except Exception as error:
        code=str(error).partition(':')[0]
        print(code if re.fullmatch(r'P2_[A-Z0-9_]+',code) else 'P2_STUDY_FAILED: private details suppressed')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
