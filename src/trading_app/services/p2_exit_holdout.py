"""Isolated bounded read-only holdout collection; no trading or retraining."""
import argparse
import json
import multiprocessing
from pathlib import Path

from trading_app.p2 import exit_holdout as holdout, prospective_market as market
from trading_app.services.p2_exit_extension import ReadOnlyMT5, demo_health
from trading_app.p2.storage.journal import WriterLock


def worker(root,terminal,batches):
    from trading_app.services.p2_market_bar_extension import BarSource
    class Source(BarSource):
        def initialize(self):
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
        print(safe_code(error),flush=True);raise SystemExit(2) from None


def download(root,terminal,batches):
    if not 1<=batches<=336:raise ValueError('P2_EXIT_HOLDOUT_BATCH_BUDGET')
    r=holdout.inspect(root)
    from datetime import datetime,timedelta
    cursor=datetime.fromisoformat(r['collection']['next_from'])
    end=datetime.fromisoformat(r['window_end'])
    # No native child/terminal connection is needed before a complete page exists.
    if cursor>=end or min(cursor+timedelta(minutes=5),end)>market.clock()-timedelta(seconds=5):return r
    with WriterLock(holdout.workspace(root)/'download.lock'):
        p=multiprocessing.get_context('spawn').Process(target=worker,args=(str(root),terminal,batches));p.start()
        try:
            p.join(1800)
            if p.is_alive():raise ValueError('P2_EXIT_HOLDOUT_WORKER_TIMEOUT')
            if p.exitcode:raise ValueError('P2_EXIT_HOLDOUT_WORKER_FAILED')
        finally:
            # Only our bounded read-only child is terminated, never the controller.
            if p.is_alive():
                p.terminate();p.join(5)
                if p.is_alive():p.kill();p.join(5)
    return holdout.inspect(root)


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
            holdout.publish(root,r)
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
