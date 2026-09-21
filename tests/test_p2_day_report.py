"""Automatic report isolation, privacy, recovery and incremental download tests."""
from dataclasses import asdict
from datetime import datetime, date, timedelta, UTC
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import threading
import numpy as np

from trading_app.services.p2_day_report import Reporter,handler
from trading_app.services.p2_day_audit import collect,build,outcome_counts
from trading_app.services.p2_demo import proposed
from trading_app.p2.storage.journal import WriterLock


class AutoReportTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.now=datetime(2026,9,21,17,59,tzinfo=UTC)
        self.settings=proposed('Exness-Test','XAUUSDm')
        path=self.root/'data/p2/demo/settings.proposed.json';path.parent.mkdir(parents=True)
        path.write_text(json.dumps({'proposal':asdict(self.settings)}))
        (self.root/'.env').write_text('P2_RETENTION_DAYS=10\n')
        self.binding='current'
        stub=patch('trading_app.services.p2_day_report.snapshot',side_effect=lambda p:({},self.binding))
        stub.start();self.addCleanup(stub.stop)
        self.report={'date':'2026-09-21','settings_digest':self.settings.digest,
                     'source_fingerprint':'current','generated_at':self.now.isoformat(),'coverage':{}}
        self.calls=[]
        def builder(*args):self.calls.append(args);return dict(self.report),'<!doctype html><h1>Chart</h1>'
        self.reporter=Reporter(self.root,builder=builder,clock=lambda:self.now)

    def test_refresh_downloads_and_preserves_actual_freshness_fields(self):
        self.reporter.refresh();status,cached=self.reporter.current()
        self.assertTrue(status['source_valid']);self.assertIsNotNone(cached)
        self.assertEqual(self.calls[0][1:3],(date(2026,9,21),True))

    def test_source_deletion_hides_and_discards_cached_report(self):
        self.reporter.refresh();self.binding='changed'
        self.assertIsNone(self.reporter.current()[1]);self.assertIsNone(self.reporter.cached)

    def test_changed_settings_hides_old_report(self):
        self.reporter.refresh();path=self.root/'data/p2/demo/settings.proposed.json'
        values=asdict(self.settings);values['max_entry_deviation']='3'
        path.write_text(json.dumps({'proposal':values}))
        self.assertIsNone(self.reporter.current()[1])

    def test_rolls_day_at_bangladesh_midnight(self):
        self.reporter.refresh();self.now+=timedelta(minutes=2)
        self.assertEqual(self.reporter.selected_day(),date(2026,9,22))
        self.assertIsNone(self.reporter.current()[1])
        self.reporter.refresh();self.assertEqual(self.calls[-1][1],date(2026,9,22))

    def test_retention_expiry_hides_fixed_date(self):
        self.reporter.day=date(2026,9,21);self.reporter.refresh()
        self.now+=timedelta(days=11)
        self.assertIsNone(self.reporter.current()[1])

    def test_failure_keeps_only_valid_old_data_and_recovers_without_secrets(self):
        original=self.reporter.builder;self.reporter.refresh()
        def fail(*args):raise RuntimeError('invented-secret-must-not-appear')
        self.reporter.builder=fail;self.reporter.refresh()
        status,cached=self.reporter.current()
        self.assertEqual(status['last_error'],'REPORT_REFRESH_FAILED');self.assertIsNotNone(cached)
        text=''.join(p.read_text() for p in (self.root/'data/p2/logs').glob('*.jsonl'))
        self.assertNotIn('invented-secret',text)
        self.reporter.builder=original;self.reporter.refresh()
        self.assertIsNone(self.reporter.current()[0]['last_error'])

    def test_saved_only_never_requests_broker_download(self):
        self.reporter.saved_only=True;self.reporter.refresh();self.assertFalse(self.calls[0][2])

    def test_demo_process_lock_does_not_block_report_build(self):
        with WriterLock(self.root/'.secrets/p2/process.lock'):
            with patch('trading_app.services.p2_day_audit._build',return_value=('report','html')):
                self.assertEqual(build(self.root,date(2026,9,21)),('report','html'))

    def test_http_is_read_only_local_no_cache_and_refreshes_page(self):
        self.reporter.refresh();server=ThreadingHTTPServer(('127.0.0.1',0),handler(self.reporter))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            c=HTTPConnection('127.0.0.1',server.server_port,timeout=3)
            c.request('GET','/');r=c.getresponse();body=r.read().decode()
            self.assertEqual(r.status,200);self.assertEqual(r.getheader('Refresh'),'30')
            self.assertEqual(r.getheader('Cache-Control'),'no-store');self.assertIn('Chart',body)
            c.request('GET','/.env');r=c.getresponse();r.read();self.assertEqual(r.status,404)
            c.request('GET','/',headers={'Host':'attacker.invalid'});r=c.getresponse();r.read();self.assertEqual(r.status,403)
            c.request('POST','/stop');r=c.getresponse();r.read();self.assertEqual(r.status,501)
            self.binding='deleted';c.request('GET','/report.json');r=c.getresponse();r.read();self.assertEqual(r.status,503)
            c.close()
        finally:server.shutdown();server.server_close();thread.join()

    def test_range_dependent_outcomes_are_not_counted_as_certain_wins(self):
        pending=[{'signal':1,'first_touches':{'SL':None,'TP2':'2026-09-21T12:00:00+00:00'}},
                 {'signal':1,'first_touches':{}}]
        self.assertEqual(outcome_counts([{'legs':[]}],pending),{'range_dependent':1})


class IncrementalDownloadTests(TestCase):
    def test_second_collection_replaces_overlap_without_duplicate_ticks(self):
        start=datetime(2026,9,21,tzinfo=UTC);elapsed=[70];calls=[]
        class Clock(datetime):
            @classmethod
            def now(cls,tz=None):return start+timedelta(seconds=elapsed[0])
        def copy(symbol,a,b,flags):
            calls.append((a,b))
            return np.array([(int((start+timedelta(seconds=s)).timestamp()*1000),3000,3000.2)
                             for s in range(elapsed[0]) if a<=start+timedelta(seconds=s)<=b],
                            dtype=[('time_msc','i8'),('bid','f8'),('ask','f8')])
        module=SimpleNamespace(copy_ticks_range=copy,COPY_TICKS_ALL=0,ORDER_TYPE_BUY=0,ORDER_TYPE_SELL=1,
                               order_calc_margin=lambda *a:2)
        source=SimpleNamespace(module=module,initialize=lambda:None,check_identity=lambda:None,
                               close=lambda:None,specification=lambda:{'contract_size':'100'})
        signals=[{'source_revision':'synthetic','published_at':(start+timedelta(minutes=1)).isoformat(),
                  'parsed':{'side':'BUY','entry_low':'3000'}}]
        with TemporaryDirectory() as tmp:
            root=Path(tmp);directory=root/'market';settings=proposed('Exness-Test','XAUUSDm')
            with patch('trading_app.services.p2_day_audit.datetime',Clock), \
                 patch('trading_app.config.load_settings',return_value=None), \
                 patch('trading_app.services.p2_day_audit.replace',return_value=None), \
                 patch('trading_app.p2.shadow.quote_capture.LocalMT5Source',return_value=source):
                collect(root,start.date(),signals,settings,directory,'synthetic')
                elapsed[0]=80
                collect(root,start.date(),signals,settings,directory,'synthetic')
            self.assertEqual(calls[-1][0],start+timedelta(seconds=68))
            with np.load(directory/'ticks.npz') as data:
                self.assertEqual(len(data['ticks']),80)
                self.assertEqual(len(np.unique(data['ticks']['time_msc'])),80)
            metadata=json.loads((directory/'metadata.json').read_text())
            self.assertEqual(metadata['tick_count'],80)
            self.assertEqual(len(metadata['pages']),2)
