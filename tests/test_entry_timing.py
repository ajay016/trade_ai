"""Synthetic chronology tests. Never connect to a terminal or open research data."""

import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from trading_app.decision_episodes import entry_timing as study
from trading_app.decision_episodes.chart_features import MINUTE, Bar
from trading_app.decision_episodes.tick_outcomes import QuoteWindow
from trading_app.services import entry_timing as cli
from trading_app.simulator.trade_groups import Rules

T = 12 * study.HOUR
F = study.FIVE


def market(side="LONG"):
    sign = study.DIRECTIONS[side]

    def bar(i, o, high, low, close):
        return dict(start=T+i*F, end=T+(i+1)*F, open=10000+sign*o, close=10000+sign*close,
                    high=10000+max(sign*high, sign*low), low=10000+min(sign*high, sign*low))

    bars = [bar(-4, 4, 5, 1, 5), bar(-3, 5, 10, 0, 4),
            bar(-2, 5, 12, 2, 11), bar(-1, 10, 22, 9, 20)]
    hour = dict(low=9900, high=10100)
    return dict(id=side, side=side, armed_ms=T-4*F, known_ms=T, session_end_ms=T+study.HOUR,
                h1=[hour, hour], block=bars[1], formation=bars, swings=[9970, 10030])


def window(p, changes, end=2*F, *, gap=None, alter=False):
    sign = study.DIRECTIONS[p["side"]]
    quotes = []
    for b in p["formation"]:
        quotes.extend([(b["start"]+k, b[name]) for k, name in
                       enumerate(("open", "high", "low"))])
        quotes.append((b["end"]-100, b["close"]))
    if alter:
        quotes[0] = (quotes[0][0], 10300)
    # The default series is a steady bid. Add one quote per four seconds
    # between changes so the gap rule is exercised, not bypassed.
    price = 20
    previous = 0
    for t, new in [*changes, (end, None)]:
        quotes.extend((T+x, 10000+sign*price) for x in range(previous+4000, t, 4000)
                      if gap is None or not gap[0] <= x < gap[1])
        if new is not None:
            quotes.append((T+t, 10000+sign*new))
        price, previous = new, t
    return QuoteWindow([t for t, _ in quotes], [b/100 for _, b in quotes],
                       [(b+2)/100 for _, b in quotes], coverage_end=T+end)


TOUCH = [(0, 40), (501, 10), (800, 5)]
BOTH = TOUCH + [(F-1, 27), (F, 40), (F+70, 41), (F+400, 42)]


class TimingTests(unittest.TestCase):
    def test_mirrored_first_return_and_strict_closed_break(self):
        for side in study.DIRECTIONS:
            p = market(side)
            path = study.clocks(p, window(p, BOTH))
            self.assertEqual(path["A"]["decision_ms"], T+501)
            self.assertEqual(path["B"]["decision_ms"], T+F+70)
            self.assertEqual(path["break_level"], 10040 if side == "LONG" else 9960)

    def test_no_future_quote_changes_either_trigger(self):
        p = market()
        full = study.clocks(p, window(p, BOTH + [(F+401, -1)]))
        a = study.clocks(p, window(p, TOUCH[:2], 502))
        self.assertEqual(a["A"], full["A"])
        self.assertEqual(a["B"]["status"], "UNKNOWN")
        self.assertEqual(study.clocks(p, window(p, BOTH[:-1], F+71)), full)

    def test_pre_touch_high_and_sixth_bar(self):
        p = market()
        events = [(0, 90), (5*F, 31), (6*F-1, 5), (6*F, 32)]
        result = study.clocks(p, window(p, events, 7*F))
        self.assertEqual(result["B"]["decision_ms"], T+6*F)
        self.assertEqual(result["break_level"], 10031)

    def test_deadlines_and_missing_observation(self):
        p = market()
        self.assertEqual(study.clocks(p, window(p, [(6*F, 5)], 7*F))["A"]["reason"], "NO_RETURN")
        late = study.clocks(p, window(p, TOUCH+[(2*F, 41)], 3*F))
        self.assertEqual(late["B"]["reason"], "NO_BREAK")
        self.assertEqual(study.clocks(p, window(p, [], F))["B"]["status"], "UNKNOWN")
        p["session_end_ms"] = T+F
        self.assertEqual(study.clocks(p, window(p, BOTH))["B"]["reason"], "SESSION_END")

    def test_jump_and_adverse_first_do_not_cancel_prior_trade(self):
        p = market()
        self.assertEqual(study.clocks(p, window(p, [(0, -1)]))["A"]["reason"], "JUMP_THROUGH")
        for adverse in (F-50, F+10):
            row = study.compare(p, window(p, TOUCH+[(adverse, -600), (F+11, 42)]), Rules())
            self.assertLess(row["A"]["net_cents"], 0)
            self.assertEqual(row["B"]["net_cents"], 0)
            self.assertEqual(row["B"]["reason"], "INVALIDATED")

    def test_pending_ambiguity_is_not_a_skip(self):
        p = market()
        for q, reason in [(window(p, TOUCH, alter=True), "BID_MISMATCH"),
                          (window(p, [(0, 40), (0, 10)]), "INVALID_OR_UNORDERED"),
                          (window(p, BOTH, gap=(10000, 20000)), "QUOTE_GAP")]:
            row = study.compare(p, q, Rules())
            self.assertEqual(row["B"]["reason"], reason)
            self.assertIsNone(row["B"]["net_cents"])

    def test_bid_ask_latency_protection_and_no_cherry_picking(self):
        for side in study.DIRECTIONS:
            p = market(side)
            events = BOTH + [(F+600, 600), (F+850, 610), (F+1000, -2)]
            row = study.compare(p, window(p, events), Rules())
            for key, at in (("A", 800), ("B", F+400)):
                r = row[key]["result"]
                self.assertEqual(r["entry_ms"], T+at)
                self.assertEqual(r["legs"][0]["reason"], "TARGET")
                self.assertEqual(r["legs"][1]["protected_ms"], T+F+850)
                self.assertEqual(r["legs"][1]["reason"], "ENTRY_STOP")
            entry = row["A"]["result"]["legs"][0]["entry"]
            self.assertEqual(entry, 10008 if side == "LONG" else 9994)

    def test_pair_can_span_chunk_boundary(self):
        p = market()
        q = window(p, TOUCH+[(F+10, -600)], F+1000)
        i = q.t.searchsorted(T+F)
        first = QuoteWindow(q.t[:i], q.bid[:i], q.ask[:i], coverage_end=T+F)
        later = QuoteWindow(q.t[i:], q.bid[i:], q.ask[i:], coverage_end=q.coverage_end)
        result = study.compare(p, first, Rules(), [(T+F, later)])
        self.assertEqual(result["A"]["status"], "SETTLED")
        self.assertIsNone(result["B"]["net_cents"])  # pending observation cut short

    def test_join_contiguous_chunks_but_never_bridge_missing_time(self):
        p = dict(market(), tick_covered=True)
        q = window(p, BOTH+[(F+800, 1800)])
        i = q.t.searchsorted(T+F)
        pieces = [(None, None, T-4*F, T+F), (None, None, T+F, T+2*F)]

        def load(chunk):
            sl = slice(None, i) if chunk == pieces[0] else slice(i, None)
            return q.t[sl], q.bid[sl], q.ask[sl]

        with patch.object(study.groups, "read_tick_chunk", side_effect=load):
            row, _ = next(study.study([p], pieces, Rules()))
            self.assertEqual(row, study.compare(p, q, Rules()))
            missing = [pieces[0], (None, None, T+2*F, T+3*F)]
            row, _ = next(study.study([p], missing, Rules()))
            self.assertEqual(row["A"]["status"], "UNRESOLVED")
            self.assertEqual(row["B"]["reason"], "SOURCE_END")

    def test_unsampled_history_is_not_replayed(self):
        with patch.object(study.groups, "read_tick_chunk") as reader:
            self.assertFalse(list(study.study([dict(market(), tick_covered=False)], [], Rules())))
            reader.assert_not_called()

    def test_invalidated_h1_level_before_block_edge(self):
        p = market()
        p["h1"][1]["low"] = 10006
        row = study.clocks(p, window(p, TOUCH))
        self.assertEqual(row["A"]["decision_ms"], T+501)
        self.assertEqual(row["B"]["reason"], "INVALIDATED")

    def test_no_fill_is_not_a_known_zero(self):
        p = market()
        row = study.compare(p, window(p, BOTH), Rules(minimum=10))
        for k in ("A", "B"):
            self.assertEqual(row[k]["status"], "NO_FILL")
            self.assertIsNone(row[k]["net_cents"])
        self.assertEqual(cli.entry_timing_report.paired([row])["paired"]["count"], 0)

    def test_first_push_only_and_no_pre_hour_history(self):
        for side, sign in study.DIRECTIONS.items():
            bars = market(side)["formation"]
            push, _ = study.first_push(bars, T-4*F, sign)
            self.assertEqual(push[1], bars[1])
            self.assertEqual(study.first_push(bars[1:], T-4*F, sign)[1], "MISSING_M5")
            self.assertIsNone(study.first_push(bars[:-1], T-4*F, sign)[0])
            bars[1]["open"] = bars[1]["close"]
            self.assertEqual(study.first_push(bars, T-4*F, sign)[1], "NO_OPPOSITE")

    def test_double_sweep_and_boundary_close_do_not_arm(self):
        prior = dict(high=110, low=100)
        self.assertEqual(study.reclaim(prior, dict(high=111, low=99, close=105)), "DOUBLE")
        self.assertEqual(study.reclaim(prior, dict(high=110, low=99, close=110)), "NONE")
        self.assertEqual(study.reclaim(None, prior), "UNVERIFIED")

    def test_daily_then_hourly_then_push_without_future_bars(self):
        # Verified Thursday and Friday on either side of their local 01:00 starts.
        monday = datetime(2025, 3, 9, 22, tzinfo=UTC)
        rows, reference = [], {}
        for ago, low in ((4, 90), (3, 88)):
            start = monday - timedelta(days=ago) + timedelta(hours=1)
            reference[start-timedelta(hours=1)] = (1380, 100, 105, low, 100)
            for i in range(1380):
                t = start + i*MINUTE
                rows.append(Bar(t, t+MINUTE, 100, 105, low, 100, .1, 5))
        for i in range(120):
            t = monday+i*MINUTE
            rows.append(Bar(t, t+MINUTE, 100, 101, 99 if i < 60 else 98, 100, .1, 5))
        for j, b in enumerate(market()["formation"]):
            for k in range(5):
                t = monday+(120+5*j+k)*MINUTE
                rows.append(Bar(t, t+MINUTE, *(b[x]/100 for x in ("open", "high", "low", "close")),
                                .1, 5))
        result, audit = study.scan(rows, reference, [])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["known_ms"], study.ms(rows[-1].end))
        self.assertEqual(audit["daily_checks"]["verified"], 2)
        self.assertFalse(study.scan(rows[:-1], reference, [])[0])
        self.assertFalse(study.scan(rows[:1380]+rows[2760:], reference, [])[0])
        self.assertFalse(study.scan(rows[:-21]+rows[-20:], reference, [])[0])


class ReportTests(unittest.TestCase):
    def test_chart_cuts_each_price_line_at_trigger_not_settlement(self):
        p = market()
        q = window(p, BOTH + [(F+800, 1800)])
        row = study.compare(p, q, Rules())
        with TemporaryDirectory() as temp:
            fig = cli.entry_timing_report.chart(Path(temp)/"plot.png", row, q)
            for axis, key in zip(fig.axes, ("A", "B"), strict=True):
                self.assertGreater(row[key]["end_ms"], row[key]["decision_ms"])
                shown = round(axis.lines[0].get_xdata()[-1] * 86400000)
                self.assertEqual(shown, row[key]["decision_ms"])

    def test_no_returns_gaps_misses_and_losses(self):
        p = market()
        rows = [study.compare(p, q, Rules()) for q in (
            window(p, [], 7*F),
            window(p, TOUCH+[(1000, -600)]),
            window(p, TOUCH+[(1000, 1100), (1500, -10)]),
            window(p, TOUCH, 1000),
        )]
        out = cli.entry_timing_report.paired(rows)
        self.assertEqual(out["avoided_losses"], 1)
        self.assertEqual(out["missed_winners"], 1)
        self.assertEqual(out["paired"]["count"], 3)
        self.assertEqual(out["touched_known"], 2)
        self.assertEqual(out["unknown_pairs"], 1)
        self.assertEqual(out["paired"]["net_cents"]["B"], 0)
        self.assertEqual(out["paired"]["mean_B_minus_A_cents"],
                         -out["paired"]["net_cents"]["A"]/3)

    def test_publish_inspect_and_refuse_overwrite_or_changed_chart(self):
        parent = dict(market(), tick_covered=True)
        q = window(parent, BOTH + [(F+800, 1800)])
        row = study.compare(parent, q, Rules())
        stage = dict(LONG=dict(parents=1, aligned_PUSH=1), SHORT={})
        with TemporaryDirectory() as temp:
            target = Path(temp)/"new"
            args = (target, [parent], dict(archive=stage, tick_dates=stage),
                    [(row, q)], {}, cli.codes())
            report = cli.publish(*args)
            self.assertEqual(report, cli.inspect(target))
            with self.assertRaises(FileExistsError):
                cli.publish(*args)
            (target/"both_triggered.png").write_bytes(b"bad")
            with self.assertRaises(ValueError):
                cli.inspect(target)

    def test_incomplete_pair_is_not_silently_dropped(self):
        with self.assertRaisesRegex(ValueError, "coverage"):
            cli.reconcile([dict(market(), tick_covered=True)], [], {})
