import contextlib
from datetime import timedelta
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_p2_capture import Module, settings
from trading_app.p2.shadow.history import (HistoricalSource, initial_level_path, load_window, pages_for,
                                          read_page, review_window, write_page, historical_context, compare_reference)
from trading_app.p2.shadow.quote_capture import capture
from trading_app.p2.shadow.synthetic import NOW, at, message, quote
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER, envelope
from trading_app.p2.storage.journal import Journal, WriterLock
from trading_app.services.p2_capture_selftest import FakeClock, FakeQuoteSource
from threading import Event
from trading_app.services.p2_history import choose, directory_for, main, run


class HistoryModule(Module):
    COPY_TICKS_ALL = 0

    def copy_ticks_range(self, symbol, start, end, flags):
        self.query = (start, end)
        self.clock.sleep(.1)
        return [{"time": int(start.timestamp()), "time_msc": int(start.timestamp()*1000),
                 "bid": 3000, "ask": 3001, "flags": 6}]


class FakeHistory:
    def __init__(self, *args, **kwargs): self.closed = False; self.calls = 0
    def initialize(self): pass
    def close(self): self.closed = True
    def specification(self): return {"observed_at": at(3600), "commission_per_lot_per_side": None}
    def read_page(self, start, end):
        self.calls += 1
        rows = []
        t = start
        while t < end:
            seconds = (t-NOW).total_seconds()
            bid = 3000 if seconds < 10 else 3010 if seconds < 20 else 3020
            rows.append({"event_at": t.isoformat(), "bid": str(bid), "ask": str(bid+1)})
            t += timedelta(seconds=1)
        return {"start": start.isoformat(), "end": end.isoformat(), "received_at": at(3600),
                "rows": rows, "provenance": "HISTORICAL_BACKFILL"}


class HistoryTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/"pyproject.toml").write_text("")
        self.path = self.root/"data/p2/raw/journal.jsonl"
        self.j = Journal(self.path, {CHAT: PROVIDER})
        self.j.commit([message()]); parse_journal(self.j, PROVIDER)
        self.parsed = next(iter(self.j.rows.values()))["signal_parse"]

    def test_adapter_explicit_offset_actual_batch_receipt(self):
        clock = FakeClock(); module = HistoryModule(clock)
        source = HistoricalSource(settings(), module=module, clock=clock.now, source_clock="icmarkets-server")
        source.initialize()
        page = source.read_page(NOW-timedelta(minutes=1), NOW)
        self.assertEqual(module.query[0], NOW+timedelta(hours=3, minutes=-1))
        self.assertEqual(page["received_at"], clock.now().isoformat())
        self.assertEqual(page["offset_seconds"], 10800)
        self.assertEqual(page["rows"][0]["event_at"], at(-60))
        self.assertNotIn("SECRET", json.dumps(page))

    def test_adapter_none_empty_limit_and_identity(self):
        clock = FakeClock(); module = HistoryModule(clock)
        source = HistoricalSource(settings(), module=module, clock=clock.now)
        module.copy_ticks_range = lambda *args: None
        with self.assertRaisesRegex(RuntimeError, "REQUEST_FAILED"): source.read_page(NOW-timedelta(seconds=1), NOW)
        module.copy_ticks_range = lambda *args: []
        self.assertEqual(source.read_page(NOW-timedelta(seconds=1), NOW)["rows"], [])
        module.copy_ticks_range = lambda *args: [None]*20001
        with self.assertRaisesRegex(RuntimeError, "PAGE_LIMIT"): source.read_page(NOW-timedelta(seconds=1), NOW)

    def test_paging_half_open_and_shared_receipts(self):
        start, end = NOW-timedelta(seconds=2), NOW+timedelta(seconds=62)
        for i,(left,right) in enumerate(pages_for(start,end)):
            write_page(self.root/f"w00-p{i:03d}.json", FakeHistory().read_page(left,right))
        quotes,coverage = load_window(self.root,0,start,end)
        self.assertEqual(len(quotes),64)
        self.assertEqual(len(set(q.received_at for q in quotes)),1)
        self.assertEqual(coverage["issues"],{})
        self.assertTrue(all(q.provenance=="HISTORICAL_BACKFILL" for q in quotes))

    def test_page_hash_corruption(self):
        path=self.root/"page.json"
        write_page(path,FakeHistory().read_page(NOW,NOW+timedelta(seconds=1)))
        path.write_text(path.read_text().replace('"3000"','"9999"'))
        with self.assertRaisesRegex(ValueError,"HASH_MISMATCH"): read_page(path)

    def test_duplicate_and_conflicting_ties_retained_flagged(self):
        page=FakeHistory().read_page(NOW,NOW+timedelta(seconds=1))
        page["rows"] += [page["rows"][0].copy(), page["rows"][0] | {"bid":"2999"}]
        write_page(self.root/"w00-p000.json",page)
        quotes,cov=load_window(self.root,0,NOW,NOW+timedelta(seconds=1))
        self.assertEqual(cov["duplicate_quotes"],1)
        self.assertEqual(len(quotes),2)
        self.assertIn("CONFLICTING_SAME_TIMESTAMP",cov["issues"])
        self.assertEqual(review_window(quotes,cov,NOW+timedelta(seconds=1),self.parsed,1)["context"]["status"],"INSUFFICIENT_PRE_SIGNAL_QUOTES")

    def test_empty_history_is_unknown(self):
        page=FakeHistory().read_page(NOW,NOW+timedelta(seconds=1)); page["rows"]=[]
        write_page(self.root/"w00-p000.json",page)
        quotes,cov=load_window(self.root,0,NOW,NOW+timedelta(seconds=1))
        self.assertEqual(cov["issues"],{"EMPTY_PAGE":1})
        result=review_window(quotes,cov,NOW,self.parsed,1)
        self.assertEqual(result["context"]["status"],"NO_MATCHING_PRE_SIGNAL_QUOTES")
        self.assertIsNone(result["initial_level_path"]["net_pnl"])

    def test_bid_ask_entry_and_target_order(self):
        result=initial_level_path([quote(0,3000,3001),quote(1,3010,3011),quote(2,3020,3021)],NOW,self.parsed)
        self.assertEqual(result["entry_observed_at"],at(0))
        self.assertEqual(result["targets"][1]["observed_at"],at(2))
        self.assertEqual(result["targets"][0]["order_vs_initial_sl"],"TARGET_OBSERVED_SL_NOT_OBSERVED")
        self.assertIsNone(result["net_pnl"])

    def test_sl_before_target_is_not_hidden(self):
        result=initial_level_path([quote(0,3000,3001),quote(1,2989,2990),quote(2,3020,3021)],NOW,self.parsed)
        self.assertEqual(result["targets"][0]["order_vs_initial_sl"],"INITIAL_SL_OBSERVED_BEFORE_TARGET")

    def test_sell_exits_use_ask(self):
        self.j.commit([message(2,body=envelope("SELL GOLD 3000-3002\nSL 3010\nTP1 2990\nTP2 2980"))])
        parse_journal(self.j,PROVIDER)
        parsed=next(r["signal_parse"] for r in self.j.rows.values() if r["observation"]["message_id"]==2)
        result=initial_level_path([quote(0,3001,3002),quote(1,2990,2991),quote(2,2989,2990)],NOW,parsed)
        self.assertEqual(result["targets"][0]["observed_at"],at(2))

    def test_target_before_entry_not_counted(self):
        result=initial_level_path([quote(0,3020,3021)],NOW,self.parsed)
        self.assertEqual(result["status"],"ENTRY_NOT_OBSERVED")
        self.assertIsNone(result["targets"][0]["observed_at"])

    def test_same_timestamp_aggregation_and_path_are_order_invariant(self):
        tied=[quote(-2,3000,3002),quote(-2,3002,3004),quote(-1,3004,3006)]
        a=historical_context(tied,NOW,3)
        b=historical_context([tied[1],tied[0],tied[2]],NOW,3)
        self.assertEqual(a,b)
        self.assertEqual(a["metrics"]["mid_change"],"3")
        group=[quote(0,3020,3021),quote(0,3000,3001)]
        path=initial_level_path(group,NOW,self.parsed)
        self.assertEqual(path,initial_level_path(group[::-1],NOW,self.parsed))
        self.assertEqual(path["targets"][0]["order_vs_initial_sl"],"ENTRY_AND_TARGET_SAME_TIMESTAMP_UNCERTAIN")

    def test_sl_target_tie_after_entry_is_uncertain(self):
        path=initial_level_path([quote(0,3000,3001),quote(1,2989,2990),quote(1,3020,3021)],NOW,self.parsed)
        self.assertEqual(path["targets"][0]["order_vs_initial_sl"],"SAME_TIMESTAMP_UNCERTAIN")

    def test_resume_after_partial_download_does_not_refetch_committed_page(self):
        source=FakeHistory()
        original=source.read_page
        def fail_later(start,end):
            if source.calls:
                raise RuntimeError("P2_HISTORY_REQUEST_FAILED")
            return original(start,end)
        source.read_page=fail_later
        with patch("trading_app.services.p2_history.load_retention_days",return_value=10), \
             patch("trading_app.services.p2_history.load_settings",return_value=settings()), \
             patch("trading_app.p2.storage.journal.utcnow",return_value=NOW):
            with self.assertRaisesRegex(RuntimeError,"REQUEST_FAILED"):
                run(self.root,PROVIDER,command="collect",signals=1,before_seconds=2,after_seconds=100,
                    source_factory=lambda *a,**k:source)
            self.assertTrue(source.closed)
            with self.assertRaisesRegex(ValueError,"INCOMPLETE_RESUME_REQUIRED"):
                run(self.root,PROVIDER,command="inspect",run_id="latest")
            report=run(self.root,PROVIDER,command="collect",run_id="latest",source_factory=FakeHistory)
            self.assertEqual(report["pages_reused"],1)
            self.assertEqual(report["pages_downloaded"],1)

    def test_adapter_checks_identity_after_return(self):
        clock=FakeClock(); module=HistoryModule(clock)
        source=HistoricalSource(settings(),module=module,clock=clock.now)
        source.initialize()
        def switch(*args):
            module.account.login="DIFFERENT"
            return []
        module.copy_ticks_range=switch
        with self.assertRaisesRegex(RuntimeError,"IDENTITY_CHANGED"):
            source.read_page(NOW-timedelta(seconds=1),NOW)

    def test_reference_distinguishes_time_midpoint_from_spread(self):
        page=FakeHistory().read_page(NOW,NOW+timedelta(seconds=1))
        result=compare_reference(page,[quote(0,"2999.95","3001.05").to_dict()])
        self.assertTrue(result["time_and_midpoint_reference_match"])
        self.assertFalse(result["bid_ask_equivalent_in_reference_window"])
        self.assertEqual(result["live_minus_history_deltas"],[{"bid":"-0.05","ask":"0.05","count":1}])

    def test_reference_command_persists_and_reuses_verifiable_page(self):
        clock=FakeClock(); live=FakeQuoteSource(clock); live.synthetic=False
        ref=capture(live,self.root/"data/p2/market",seconds=4,interval=1,stop=Event(),clock=clock.now,
                    monotonic=lambda:clock.seconds,sleep=clock.sleep)
        with patch("trading_app.services.p2_history.load_retention_days",return_value=10), \
             patch("trading_app.services.p2_history.load_settings",return_value=settings()), \
             patch("trading_app.p2.storage.journal.utcnow",return_value=NOW):
            run(self.root,PROVIDER,command="collect",signals=1,before_seconds=2,after_seconds=30,source_factory=FakeHistory)
            result=run(self.root,PROVIDER,command="reference",run_id="latest",reference_capture_run=ref["run_id"],source_factory=FakeHistory)
            self.assertTrue(result["reference_validation"]["bid_ask_equivalent_in_reference_window"])
            repeated=run(self.root,PROVIDER,command="inspect",run_id="latest",source_factory=lambda *a,**k:self.fail())
            self.assertFalse(repeated["snapshot_written"])
            self.assertEqual(result["reference_validation"],repeated["reference_validation"])

    def test_service_download_inspect_resume_and_source_invalidation(self):
        source=FakeHistory()
        with patch("trading_app.services.p2_history.load_retention_days",return_value=10), \
             patch("trading_app.services.p2_history.load_settings",return_value=settings()), \
             patch("trading_app.p2.storage.journal.utcnow",return_value=NOW):
            report=run(self.root,PROVIDER,command="collect",signals=1,before_seconds=2,after_seconds=30,
                       source_factory=lambda *a,**k:source)
            self.assertEqual(report["distinct_quotes"],32)
            self.assertTrue(source.closed)
            inspect=run(self.root,PROVIDER,command="inspect",run_id=report["run_id"])
            self.assertEqual(inspect["pages_downloaded"],0)
            self.assertFalse(inspect["snapshot_written"])
            resume=run(self.root,PROVIDER,command="collect",run_id=report["run_id"],source_factory=lambda *a,**k:self.fail())
            self.assertEqual(resume["pages_reused"],1)
            saved=Journal(self.path,{},maintenance=True)
            saved.redact([next(iter(saved.rows.values()))["key"]])
            self.assertIsNone(Journal(self.path,{},maintenance=True).lifecycle)
            with self.assertRaisesRegex(ValueError,"SOURCE_CHANGED"):
                run(self.root,PROVIDER,command="inspect",run_id=report["run_id"])

    def test_bounds_path_and_lock(self):
        with self.assertRaisesRegex(ValueError,"BOUNDS_INVALID"):
            run(self.root,PROVIDER,command="collect",signals=100)
        with self.assertRaisesRegex(ValueError,"RUN_ID_INVALID"): directory_for(self.root,"../../.env")
        with WriterLock(self.root/".secrets/p2/quotes.lock"):
            with self.assertRaisesRegex(RuntimeError,"P2_ALREADY_RUNNING"):
                run(self.root,PROVIDER,command="collect")

    def test_five_signal_batch_uses_per_window_budget(self):
        self.j.commit([message(i,seconds=-i) for i in range(2,6)])
        with patch('trading_app.services.p2_history.load_retention_days',return_value=10), \
             patch('trading_app.services.p2_history.load_settings',return_value=settings()), \
             patch('trading_app.p2.storage.journal.utcnow',return_value=NOW), \
             patch('trading_app.services.p2_history.MAX_RUN_ROWS',40):
            result=run(self.root,PROVIDER,command='collect',signals=5,before_seconds=2,after_seconds=30,
                       source_factory=FakeHistory)
            self.assertEqual(result['raw_rows'],160)
            self.assertTrue(result['saved_review_verified'])
            self.assertEqual(run(self.root,PROVIDER,command='inspect',run_id='latest')['pages_reused'],5)

    def test_batch_still_enforces_absolute_row_ceiling(self):
        self.j.commit([message(i,seconds=-i) for i in range(2,6)])
        with patch('trading_app.services.p2_history.load_retention_days',return_value=10), \
             patch('trading_app.services.p2_history.load_settings',return_value=settings()), \
             patch('trading_app.p2.storage.journal.utcnow',return_value=NOW), \
             patch('trading_app.services.p2_history.MAX_RUN_ROWS',40), \
             patch('trading_app.services.p2_history.MAX_EXTENDED_RUN_ROWS',100):
            with self.assertRaisesRegex(ValueError,'RUN_LIMIT'):
                run(self.root,PROVIDER,command='collect',signals=5,before_seconds=2,after_seconds=30,
                    source_factory=FakeHistory)

    def test_selection_uses_recency_not_claims(self):
        self.j.commit([message(2,seconds=20),message(3,seconds=10)])
        parse_journal(self.j,PROVIDER)
        selected,total=choose(self.j,build_lifecycle(self.j,PROVIDER),1)
        self.assertEqual(total,3)
        self.assertEqual(selected[0]["observation"]["message_id"],2)

    def test_private_error_suppressed(self):
        out=io.StringIO()
        with patch("trading_app.services.p2_history.run",side_effect=RuntimeError("SECRET")),contextlib.redirect_stdout(out):
            self.assertEqual(main(["collect","--provider",PROVIDER]),2)
        self.assertNotIn("SECRET",out.getvalue())
