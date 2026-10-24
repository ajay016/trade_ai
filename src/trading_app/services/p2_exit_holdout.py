"""Isolated bounded read-only holdout collection; no trading or retraining."""
import argparse
import json
import multiprocessing
from datetime import datetime, timedelta
from pathlib import Path

from trading_app.p2 import exit_holdout as holdout, prospective_market as market
from trading_app.services.p2_exit_extension import ReadOnlyMT5, demo_health
from trading_app.p2.storage.journal import WriterLock, atomic_json


def save_attempt(root, state, *, error=None):
    # Operational diagnostics are separate from the sealed research manifest.
    # A failed launch must never advance its cursor or consume evaluation.
    atomic_json(holdout.workspace(root)/'collection_attempt.json', dict(
        state=state, checked_at=market.clock().isoformat(), error=error,
        orders_sent=0, controller_changed=False))


def operational_status(root, result, *, now=None):
    from trading_app.services.p2_exit_holdout_auto import config
    auto=config(root)
    now=now or market.clock()
    cursor=datetime.fromisoformat(result['collection']['next_from'])
    end=datetime.fromisoformat(result['window_end'])
    available=min(now-timedelta(seconds=5),end)
    due=max(0,int((available-cursor).total_seconds()//300))
    reason=None
    if result.get('evaluation_started', 'comparisons' in result):state='EVALUATION_ALREADY_STARTED'
    elif result['collection']['state']=='BUDGET_REACHED':state='BUDGET_REACHED'
    elif cursor>=end:state='COLLECTION_FINISHED'
    elif due==0:state='WAITING_FOR_CLOSED_PAGE'
    else:
        try:demo_health(root)
        except Exception as error:
            from trading_app.services.p2_demo_shadow import safe_code
            reason=safe_code(error);state='BLOCKED_BY_DEMO_HEALTH'
        else:state='READY_TO_COLLECT'
    attempt=holdout.workspace(root)/'collection_attempt.json'
    return dict(result,operations=dict(checked_at=now.isoformat(),state=state,
        blocker=reason,closed_pages_due=due,
        evaluation_window_finished=now>=end,
        native_connection_verified=False, scheduler_installed=bool(auto.get('automation_id') or auto.get('windows_task')),
        scheduler_kind=auto.get('scheduler','CODEX' if auto.get('automation_id') else None),
        automatic_collection_enabled=auto['enabled'],
        last_attempt=json.loads(attempt.read_bytes()) if attempt.exists() else None,
        next_action=('Inspect demo status; restore MT5 connectivity and reconcile the saved halt. '
                     'Collection never clears halts or starts trading.' if reason else
                     'Run collect with MT5 connected; status does not verify the broker connection.'
                     if state=='READY_TO_COLLECT' else
                     'Wait for a complete page.' if state=='WAITING_FOR_CLOSED_PAGE' else
                     'Keep the frozen window and budget; evaluate only after the window ends.')))


def publish_status(root, result=None):
    result=operational_status(root,result if result is not None else holdout.inspect(root))
    holdout.publish(root,result)
    if result['operations']['scheduler_installed']:
        # Presentation-only overlay: do not edit the hash-bound evaluator simply
        # to describe an optional scheduler installed after model registration.
        from trading_app.p2.storage.journal import replace_with_retry
        page=holdout.local_path(Path(root),holdout.REPORT)/'index.html'
        enabled=result['operations']['automatic_collection_enabled']
        windows=result['operations']['scheduler_kind']=='WINDOWS_TASK_SCHEDULER'
        text=page.read_text(encoding='utf-8').replace(
            'No scheduler is installed; collect must\nbe run explicitly.',
            ('A Windows Task Scheduler collection task is configured. Local collection is ' if windows else
             'A Codex collection schedule is configured. Local collection is ')+
            ('enabled' if enabled else 'disabled')+
            ('. Keep Windows signed in, the PC awake and MT5 connected. Codex is not required.' if windows else
             '. Keep the PC awake and Codex running.'))
        temp=page.with_suffix('.auto.tmp');temp.write_text(text,encoding='utf-8')
        replace_with_retry(temp,page)
    return result


def worker(root,terminal,batches,require_running=False):
    from trading_app.services.p2_market_bar_extension import BarSource
    class Source(BarSource):
        def initialize(self):
            if require_running:
                from trading_app.services.p2_exit_holdout_auto import terminal_running
                if not terminal_running(terminal):raise ValueError('P2_HOLDOUT_AUTO_MT5_NOT_RUNNING')
            self.source.module=ReadOnlyMT5(self.source.module);super().initialize()
        def market_identity(self):
            self.source.check_identity();s=self.source.settings
            return dict(broker=s.broker_name,symbol=s.broker_symbol,server_sha256=market.digest(s.broker_server.encode()))
    root=Path(root)
    try:
        for _ in range(batches):
            demo_health(root)
            r=holdout.collect(root,Source(root,terminal))
            print(json.dumps(r),flush=True)
            state=r['collection']['state']
            if state in ('WINDOW_QUERIED','BUDGET_REACHED','WAITING_FOR_CLOSED_PAGE'):return
            if state=='RETRYABLE_FAILURE':raise ValueError(r['collection']['last_error'])
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        save_attempt(root,'FAILED',error=safe_code(error))
        print(safe_code(error),flush=True);raise SystemExit(2) from None


def download(root,terminal,batches,*,require_running=False):
    if not 1<=batches<=336:raise ValueError('P2_EXIT_HOLDOUT_BATCH_BUDGET')
    r=holdout.inspect(root)
    cursor=datetime.fromisoformat(r['collection']['next_from'])
    end=datetime.fromisoformat(r['window_end'])
    # No native child/terminal connection is needed before a complete page exists.
    if (r['collection']['state']=='BUDGET_REACHED' or cursor>=end or
            min(cursor+timedelta(minutes=5),end)>market.clock()-timedelta(seconds=5)):
        return publish_status(root,r)
    with WriterLock(holdout.workspace(root)/'download.lock'):
        p=None
        try:
            # Check before spawning; the worker repeats the check between batches
            # because controller health can change while collection is running.
            if r['evaluation_started']:raise ValueError('P2_EXIT_HOLDOUT_EVALUATION_ALREADY_STARTED')
            demo_health(root)
            save_attempt(root,'STARTED')
            p=multiprocessing.get_context('spawn').Process(target=worker,args=(str(root),terminal,batches,require_running));p.start()
            p.join(1800)
            if p.is_alive():raise ValueError('P2_EXIT_HOLDOUT_WORKER_TIMEOUT')
            if p.exitcode:
                saved=json.loads((holdout.workspace(root)/'collection_attempt.json').read_bytes())
                raise ValueError(saved.get('error') or 'P2_EXIT_HOLDOUT_WORKER_FAILED')
            save_attempt(root,'FINISHED')
        except BaseException as error:
            from trading_app.services.p2_demo_shadow import safe_code
            code='P2_EXIT_HOLDOUT_INTERRUPTED' if isinstance(error,KeyboardInterrupt) else safe_code(error)
            save_attempt(root,'INTERRUPTED' if isinstance(error,KeyboardInterrupt) else 'FAILED',error=code)
            raise
        finally:
            # Only our bounded read-only child is terminated, never the controller.
            if p is not None and p.pid is not None and p.is_alive():
                p.terminate();p.join(5)
                if p.is_alive():p.kill();p.join(5)
            result=publish_status(root)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('register','status','collect','evaluate'))
    parser.add_argument('--terminal-path',default=r'C:\Program Files\MetaTrader 5\terminal64.exe')
    parser.add_argument('--batches',type=int,choices=range(1,337),default=1)
    args=parser.parse_args(argv);root=Path.cwd()
    try:
        if args.command=='register':r=holdout.register(root)
        elif args.command=='status':
            r=holdout.inspect(root)
            if r['evaluation_started']:r=holdout.evaluate(root)
            r=publish_status(root,r)
        elif args.command=='collect':r=download(root,args.terminal_path,args.batches)
        else:r=holdout.evaluate(root)
        print(json.dumps(r,indent=2));print('Report: data/p2/reports/exit_holdout/index.html');return 0
    except KeyboardInterrupt:
        print('P2_EXIT_HOLDOUT_INTERRUPTED: committed pages preserved; trading untouched');return 2
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        from trading_app.services.p2_demo_shadow import safe_code
        record_error(root/'data/p2/logs','exit_holdout',error);print(safe_code(error));return 2


if __name__=='__main__':raise SystemExit(main())
