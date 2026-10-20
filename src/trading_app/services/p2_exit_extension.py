"""Fixed October14-20 development collection and offline capacity report."""
import argparse
import json
import multiprocessing
from pathlib import Path
import time

from trading_app.p2 import exit_extension as extension
from trading_app.p2 import prospective_market as market
from trading_app.p2.storage.journal import WriterLock


class ReadOnlyMT5:
    """An explicit allowlist prevents account switches and trade submission."""
    def __init__(self,module): self.module=module
    def __getattr__(self,name):
        if name not in {'initialize','shutdown','account_info','terminal_info',
                        'copy_ticks_range','copy_rates_range','COPY_TICKS_ALL','TIMEFRAME_M1'}:
            raise ValueError('P2_EXIT_EXTENSION_MT5_OPERATION_FORBIDDEN')
        return getattr(self.module,name)


def demo_health(root):
    """Pause this collector, never the controller, if a running demo is unhealthy."""
    from trading_app.services.p2_demo_run import paths,read_status
    state=read_status(paths(root)['report'])
    if state.get('state') in ('STOPPED','NOT_STARTED'): return
    if state.get('state') not in ('CONNECTED_IDLE','RECORDING') or state.get('last_error'):
        raise ValueError('P2_EXIT_EXTENSION_DEMO_NOT_HEALTHY')
    if state.get('heartbeat_age_seconds',999)>30:
        raise ValueError('P2_EXIT_EXTENSION_DEMO_HEARTBEAT_STALE')


def worker(root,terminal,batches):
    from trading_app.services.p2_market_bar_extension import BarSource
    class Source(BarSource):
        def initialize(self):
            self.source.module=ReadOnlyMT5(self.source.module)
            super().initialize()
        def market_identity(self):
            self.source.check_identity();s=self.source.settings
            return dict(broker=s.broker_name,symbol=s.broker_symbol,
                        server_sha256=market.digest(s.broker_server.encode()))
    root=Path(root)
    try:
        for _ in range(batches):
            demo_health(root)
            r=extension.collect(root,Source(root,terminal))
            print(json.dumps(market.compact(r)),flush=True)
            if r['state'] in ('WINDOW_QUERIED','BUDGET_REACHED'): return
            if r['state']=='RETRYABLE_FAILURE': raise ValueError(r['last_error'])
            time.sleep(.25)
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        print(safe_code(error),flush=True)
        raise SystemExit(2) from None


def download(root,terminal,batches):
    extension.inspect(root)
    with WriterLock(extension.workspace(root)/'.secrets/download.lock'):
        process=multiprocessing.get_context('spawn').Process(target=worker,args=(str(root),terminal,batches))
        process.start()
        try:
            process.join(extension.protocol(root)['max_wall_seconds'])
            if process.is_alive(): raise ValueError('P2_EXIT_EXTENSION_WORKER_TIMEOUT')
            if process.exitcode: raise ValueError('P2_EXIT_EXTENSION_WORKER_FAILED')
        finally:
            # Only our read-only child is stopped. Pages checkpoint independently.
            if process.is_alive():
                process.terminate();process.join(5)
                if process.is_alive():process.kill();process.join(5)
    return market.compact(extension.inspect(root))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('register','status','collect','build'))
    parser.add_argument('--terminal-path',default=r'C:\Program Files\MetaTrader 5\terminal64.exe')
    parser.add_argument('--batches',type=int,choices=range(1,145),default=1)
    args=parser.parse_args(argv);root=Path.cwd()
    try:
        if args.command=='register':r=market.compact(extension.register(root))
        elif args.command=='status':r=market.compact(extension.inspect(root))
        elif args.command=='collect':r=download(root,args.terminal_path,args.batches)
        else:
            full=extension.build(root)
            r={k:full[k] for k in ('status','pages','ticks','selected_episodes','decision_rows',
                                  'resolved_labels','censored_labels','stages','next_step','orders_sent','training_fits')}
            r['report']=extension.OUTPUT+'/index.html'
        print(json.dumps(r,indent=2));return 0
    except KeyboardInterrupt:
        print('P2_EXIT_EXTENSION_INTERRUPTED: saved pages preserved; trading untouched');return 2
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        print(safe_code(error));return 2


if __name__=='__main__':raise SystemExit(main())
