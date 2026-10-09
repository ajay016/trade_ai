"""Local automatically refreshed analysis page, isolated from demo execution."""
import argparse
from datetime import date, datetime, timedelta, time, UTC
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading

from trading_app.p2.config import load_retention_days, local_path
from trading_app.p2.demo.engine import Settings
from trading_app.p2.storage.diagnostics import record_error
from trading_app.p2.storage.journal import WriterLock
from trading_app.services.p2_day_audit import LOCAL, build, snapshot


class Reporter:
    def __init__(self,root,*,day=None,terminal=r'C:\Program Files\MetaTrader 5\terminal64.exe',
                 saved_only=False,interval=300,builder=build,clock=lambda:datetime.now(UTC)):
        self.root=Path(root);self.day=day;self.terminal=terminal;self.saved_only=saved_only
        self.interval=interval;self.builder=builder;self.clock=clock
        self.lock=threading.Lock();self.cached=None;self.error=None;self.attempted_at=None

    def selected_day(self):
        return self.day or self.clock().astimezone(LOCAL).date()

    def refresh(self):
        day=self.selected_day()
        try:
            report,markup=self.builder(self.root,day,not self.saved_only,self.terminal)
            with self.lock:
                self.cached=(report,markup);self.error=None
        except Exception as error:
            # Never print exception text: native errors can contain account or
            # source details. Content-free diagnostics retain file/line context.
            waiting=isinstance(error,ValueError) and str(error)=='P2_DAY_SIGNAL_COUNT'
            code='WAITING_FOR_TODAYS_SIGNALS' if waiting else 'REPORT_REFRESH_FAILED'
            with self.lock:self.error=code
            if not waiting:record_error(local_path(self.root,'data/p2/logs'),'daily_report_refresh',error)
        finally:
            with self.lock:self.attempted_at=self.clock().isoformat()

    def current(self):
        with self.lock:
            cached=self.cached;error=self.error;attempted=self.attempted_at
        status={'day':self.selected_day().isoformat(),'refresh_every_seconds':self.interval,
                'last_attempt_at':attempted,'last_error':error,'read_only':True,
                'source_valid':False,'saved_ticks_only':self.saved_only}
        if cached:
            report,markup=cached
            try:
                cutoff=self.clock()-timedelta(days=load_retention_days(self.root))
                settings=Settings(**json.loads(local_path(self.root,'data/p2/demo/settings.proposed.json').read_text())['proposal'])
                from trading_app.p2.storage.cache_cleanup import pending
                valid=(not pending(local_path(self.root,'data/p2/raw/journal.jsonl')) and
                       report['date']==status['day'] and
                       datetime.combine(date.fromisoformat(report['date']),time(),LOCAL)>=cutoff and
                       report['settings_digest']==settings.digest and
                       snapshot(local_path(self.root,'data/p2/raw/journal.jsonl'))[1]==report['source_fingerprint'])
            except (OSError,ValueError,KeyError,TypeError):valid=False
            if valid:
                status.update(source_valid=True,generated_at=report['generated_at'],coverage=report['coverage'])
                return status,cached
            # A deletion, changed source/settings or expired retention must not
            # leave old derived content accessible between automatic rebuilds.
            with self.lock:
                if self.cached is cached:self.cached=None
        return status,None


def handler(reporter):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass

        def do_GET(self):
            port=self.server.server_port
            # Loopback only, exact Host, no CORS/file routes or action endpoints.
            if self.headers.get('Host') not in {f'127.0.0.1:{port}',f'localhost:{port}'}:
                self.send_error(403);return
            if self.path not in {'/','/status.json','/report.json'}:
                self.send_error(404);return
            status,cached=reporter.current()
            code=200;kind='application/json'
            if self.path=='/status.json':body=json.dumps(status)
            elif self.path=='/report.json':
                code=200 if cached else 503
                body=json.dumps(cached[0] if cached else status)
            else:
                kind='text/html'
                banner=('<aside style="padding:16px;background:#e7f2ff;border:1px solid #adc9e8">'
                        '<strong>Automatic daily analysis — read-only</strong><br>'
                        f"Page checks every 30 seconds; analysis rebuilds every {reporter.interval} seconds. "
                        'This page cannot start, stop or place trades.<br>'
                        'It reads messages saved by your separate recorder/demo controller; keep that process running for new signals.<br>'
                        'Last attempt: '+html.escape(status['last_attempt_at'] or 'Starting')+'. '+
                        ('Saved-tick mode; market coverage does not advance. ' if reporter.saved_only else '')+
                        ('Latest refresh failed or is waiting: '+html.escape(status['last_error'])+'. ' if status['last_error'] else '')+
                        'Always check the market-data cutoff below.</aside>')
                body=(cached[1].replace('<h1>',banner+'<h1>',1) if cached else
                      '<!doctype html><meta charset="utf-8"><title>P2 automatic report</title>'+banner+
                      '<h1>Waiting for a current report</h1><p>No valid report is available yet. '
                      'Keep the recorder/demo controller and MT5 connected for new data. '
                      'The next analysis refresh will retry automatically. '
                      'Source changes or deletion hide the previous report.</p>')
            raw=body.encode('utf-8');self.send_response(code)
            self.send_header('Content-Type',kind+'; charset=utf-8')
            self.send_header('Content-Length',str(len(raw)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'none'; img-src data:; style-src 'unsafe-inline'; frame-ancestors 'none'")
            if self.path=='/':self.send_header('Refresh','30')
            self.end_headers();self.wfile.write(raw)
    return Handler


def serve(reporter,port):
    # A separate singleton lock prevents duplicate report workers. The execution
    # controller's process lock is never acquired or altered by this service.
    with WriterLock(local_path(reporter.root,'.secrets/p2/day_report.lock')):
        server=ThreadingHTTPServer(('127.0.0.1',port),handler(reporter))
        stop=threading.Event()
        def work():
            while not stop.is_set():
                reporter.refresh()
                if stop.wait(reporter.interval):break
        worker=threading.Thread(target=work,daemon=True);worker.start()
        print(f'P2_AUTO_REPORT: http://127.0.0.1:{server.server_port} — read-only; Ctrl+C stops reporting only.',flush=True)
        try:server.serve_forever(poll_interval=.5)
        except KeyboardInterrupt:pass
        finally:stop.set();server.server_close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date',type=date.fromisoformat,help='Optional fixed Bangladesh date; default follows today')
    parser.add_argument('--interval',type=int,default=300)
    parser.add_argument('--port',type=int,default=8766)
    parser.add_argument('--saved-only',action='store_true',help='Verify page using saved ticks without MT5')
    parser.add_argument('--terminal-path',default=r'C:\Program Files\MetaTrader 5\terminal64.exe')
    args=parser.parse_args()
    if not 30<=args.interval<=3600:parser.error('--interval must be 30..3600 seconds')
    if not 1024<=args.port<=65535:parser.error('--port must be 1024..65535')
    serve(Reporter(Path.cwd(),day=args.date,terminal=args.terminal_path,
                   saved_only=args.saved_only,interval=args.interval),args.port)
