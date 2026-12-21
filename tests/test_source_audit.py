"""R2 synthetic source clocks, exact anchors and grouped replay invariants."""
import unittest
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import source_audit as a, source_books as pdf
from trading_app.services import source_audit as cli
from tests.test_source_retest import Bar, F, LONG, SHORT, T, candle, history, quotes, run_one


class VideoTests(unittest.TestCase):
    def test_registry(self):
        self.assertEqual(len(a.RULES), len(set(a.RULES)))
        self.assertEqual(len(a.V27), 8)
        self.assertTrue(set(cli.OLD) <= set(a.RULES))
        self.assertNotIn("V27_V29_break", a.RULES)

    def test_range_requires_separate_retest_accepts_green_rejection(self):
        q = candle(width=a.Q)
        raid = candle(h=10125, at=T+F)
        self.assertFalse(list(a.range_sweep(q,[raid])))
        b = candle(10050,10120,10040,10060,at=T+2*F)
        x, = a.range_sweep(q,[raid,b])
        self.assertFalse(x["context"]["red"])
        self.assertEqual((x["stop"], x["known"], x["side"]), (10121,T+2*F,SHORT))
        self.assertFalse(list(a.range_sweep(q,[raid,dict(b,close=10105)])))

    def test_red_retest_and_gap(self):
        bars = [candle(h=10123,at=T+F), candle(10100,10101,9950,9970,at=T+2*F)]
        x, = a.range_sweep(candle(), bars)
        self.assertFalse(x["context"]["rejection"])
        self.assertEqual(x["stop"], 10102)
        self.assertFalse(list(a.range_sweep(candle(),[bars[0],dict(bars[1],start=T+2*F)])))

    def test_open_waits_for_engulf_not_first_touch(self):
        after = [candle(*v,at=T+(i+1)*a.e.MIN,width=a.e.MIN) for i,v in enumerate(
            [(10030,10050,10000,10040),(10040,10150,10020,10135),
             (10135,10160,10120,10150),(10150,10160,10070,10090),
             (10090,10170,10065,10160)])]
        self.assertFalse(list(pdf.opening(candle(), after[:-1])))
        x, = pdf.opening(candle(), after)
        self.assertEqual((x["stop"], x["known"]), (10064,after[-1]["end"]))
        after[3]["close"] = 10040
        self.assertFalse(list(pdf.opening(candle(), after)))

    def test_zone_reclaim_stop_at_extreme_vs_retest_below_zone(self):
        bars = history()+[candle(10010,10030,9950,10020)]
        close, brk = a.zone_entries(bars,21,LONG,"touch",10000,10015)
        self.assertEqual((close["stop"],brk["stop"],brk["wait"]), (9950,9950,"break"))
        self.assertFalse(list(a.zone_entries(bars,21,LONG,"break",10000,10015)))
        bars.append(candle(at=T+F))
        x, = a.zone_entries(bars,21,LONG,"break",10000,10015)
        self.assertEqual(x["stop"],9999)

    def test_v10_rejection_wait_and_invalidated_zone(self):
        bars = [candle(),candle(10010,10060,9990,10020),candle(10020,10110,9960,10090)]
        def scan():
            return list(a.reject(bars,0,LONG,"V10_block",9950,10030,*bars))
        x, = scan()
        self.assertEqual(x["stop"],9949)
        bars[1]["low"] = 9940
        self.assertFalse(scan())

    def test_v08_m5_sweep_before_shift_and_gap(self):
        bars = [candle(h=10080,l=9990,at=T+F*i) for i in range(32)]
        bars[24]["low"] = 9900
        bars[28]["high"] = 10100
        bars.extend([candle(10000,10030,9890,10020,at=T+32*F),
                     candle(10020,10200,10010,10180,at=T+33*F),
                     candle(10180,10250,10150,10220,at=T+34*F)])
        x, = a.m5_levels(bars,32)
        self.assertEqual((x["rule"],x["stop"],x["wait"]),("V08_gap",10029,"return"))
        bars[32]["low"] = 9901
        self.assertFalse(list(a.m5_levels(bars,32)))

    def test_d1_wick_requires_preexisting_m15_zone(self):
        previous = [candle(*v,at=T+i*a.Q,width=a.Q) for i,v in enumerate(
            [(10130,10170,10120,10160),(10160,10170,10040,10050),(10050,10080,10010,10030)])]
        today = [candle(10080,10100,10030,10045)]
        x, = a.wick_zones(previous,today,candle(h=10200))
        self.assertEqual((x["rule"],x["stop"]),("V06_gap",10121))
        self.assertFalse(list(a.wick_zones(previous,today,candle(h=10110))))

    def test_pennant_requires_daily_break(self):
        days = [candle(9900,10300,9850,10290),
                candle(h=10200,l=9900), candle(h=10180,l=9910), candle(h=10160,l=9920),
                candle(h=10200,c=10170)]
        x, = a.pennant(days)
        self.assertEqual(x["stop"],9899)
        days[-1]["close"] = 10100
        self.assertFalse(list(a.pennant(days)))

    def test_second_raid_can_recover_later_but_must_take_original_peak(self):
        bars = [candle(h=10080, l=9950, at=T+i*a.Q,width=a.Q) for i in range(10)]
        bars[5]["high"] = 10200
        bars[8]["low"] = 9900
        bars.extend([candle(10020,10080,9890,9900,at=T+10*a.Q,width=a.Q),
                     candle(9900,10190,9880,10180,at=T+11*a.Q,width=a.Q)])
        self.assertFalse(list(a.second(bars,8,{9940:2})))
        bars.append(candle(10180,10300,10175,10280,at=T+12*a.Q,width=a.Q))
        x, = a.second(bars,8,{9940:2})
        self.assertEqual((x["context"]["near"], x["stop"]), (10200,9879))

    def test_small_buckets_missing_minute(self):
        t = datetime(2026,4,6,tzinfo=UTC)
        minutes = [Bar(t+timedelta(minutes=i),t+timedelta(minutes=i+1),
                       100,101,99,100,0,1) for i in [0,1,3,4,5,6,7]]
        self.assertEqual(len(list(a.local_bars(minutes,4))),1)
        self.assertEqual(len(list(a.local_bars(minutes,2))),3)

    def test_v29_cross_after_retest_uses_wick_not_body(self):
        width = a.tf.H4
        seq = [candle(at=T+i*width,width=width) for i in range(-8,2)]
        seq[-3].update(open=10050,close=10000,low=9890)
        seq[-2].update(open=10000,high=10300,low=9990,close=10295)
        seq[-1].update(open=10295,high=10400,low=10200,close=10380)
        b = candle(10100,10190,9950,10080,at=T+width+a.H,width=a.H)
        x, = a.block_triggers(seq,8,[b],[b["start"]])
        self.assertEqual((x["rule"],x["stop"],x["wait"],x["known"]),
                         ("V29_gap_then_block",9889,"break",b["end"]))
        b["low"] = 9880
        self.assertFalse(list(a.block_triggers(seq,8,[b],[b["start"]])))

    def test_v16_close_is_not_a_retroactive_high_break(self):
        w = a.tf.H4
        bars = [candle(at=T+i*w,width=w) for i in range(-6,2)]
        bars[2].update(low=9830,close=10090)
        bars[5].update(open=10000,close=9900,low=9850)
        bars[6].update(open=9890,close=10040,low=9820,high=10200)
        bars[7].update(open=10040,close=10170,low=10025,high=10180)
        x,y = [x for x in a.h4_triggers(bars,6) if x["rule"].startswith("V16")]
        self.assertEqual((x["known"],x["wait"],x["stop"]), (T,"break",9820))
        self.assertEqual((y["known"],y["wait"],y["stop"]), (T+w,None,9820))


class BookTests(unittest.TestCase):
    def test_quarter_wilder_atr(self):
        bars = history()
        self.assertEqual(set(dict(pdf.atr_pads(bars)).values()),{50})
        bars[-1]["high"] += 56
        self.assertEqual(dict(pdf.atr_pads(bars))[bars[-1]["end"]],51)

    def test_pin_and_atr_have_different_anchor_padding(self):
        b = candle(10060,10100,9900,10090,150)
        rows = history()+[b,candle(10090,10130,10070,10120,at=T+F)]
        cards = {x["rule"]:x for x in pdf.reversals(rows,21,{10000:2},{},35,False)}
        self.assertEqual(cards["PIN"]["stop"],9899)
        self.assertEqual(cards["HUNT_ATR"]["stop"],9865)
        self.assertEqual(cards["HUNT_close"]["known"],T+F)
        b["volume"] = 149
        self.assertNotIn("PIN",[x["rule"] for x in pdf.reversals(rows,21,{10000:2},{},35,False)])

    def test_king_double_body_and_green_low(self):
        bars = history()+[candle(9980,10150,9900,10060,160)]
        bars[-2].update(open=10020,close=9980)
        x, = pdf.reversals(bars,21,{9950:1},{},30,False)
        self.assertEqual((x["rule"],x["stop"],x["wait"]),("KING",9899,"high"))
        bars[-1]["close"] -= 1
        self.assertFalse(list(pdf.reversals(bars,21,{9950:1},{},30,False)))

    def test_sniper_late_break_needs_mother_close_and_baby_stop(self):
        bars = history()+[candle(9910,10100,9900,10095,120),candle(10010,10060,9950,10030,80,at=T+F)]
        bars.extend(candle(h=10110,l=9950,at=T+i*F) for i in range(2,5))
        self.assertFalse(list(pdf.sniper(bars,22,1)))
        bars.append(candle(10020,10200,10000,10190,200,at=T+5*F))
        x, = pdf.sniper(bars,22,1)
        self.assertEqual((x["stop"],x["known"]), (9949,T+5*F))
        bars[-2]["close"] = 10105
        self.assertFalse(list(pdf.sniper(bars,22,1)))

    def test_retest_waits_but_close_below_cancels(self):
        bars = history()+[candle(10010,10200,9990,10190,180),
                          candle(10190,10195,10040,10110,80,at=T+F),
                          candle(10110,10180,10010,10160,110,at=T+2*F)]
        levels = {10100:2}
        stops = {x["rule"]:x["stop"] for x in pdf.retest(bars,21,levels)}
        self.assertEqual(stops,{"TRAP":10009,"TRAP_line":10099,"V13_line":10099})
        bars[22]["close"] = 10090
        self.assertFalse(list(pdf.retest(bars,21,levels)))

    def test_box_waits_for_1420_and_cancels_early_break(self):
        def at(m):
            return (m-330+5)*a.e.MIN
        bars = [candle(at=at(m)) for m in range(750,860,5)]
        bars.extend([candle(10030,10200,10020,10190,220,at=at(860)),
                     candle(10110,10190,10095,10160,100,at=at(865))])
        x, = pdf.timed({},bars)
        self.assertEqual((x["rule"],x["stop"]), ("BOX",10099))
        bars[-3]["close"] = 10101
        self.assertFalse(list(pdf.timed({}, bars)))


class ReplayTests(unittest.TestCase):
    def test_explicit_seventy_matches_weighting_after_tp2_and_reversal(self):
        engine = cli.study.engine
        for sign, side in ((1,LONG),(-1,SHORT)):
            for n, lots in ((2,(7,3)),(3,(7,2,1))):
                for k in (4,5,6):
                    profile = cli.study.PLANS[f"{n}_{k}"]
                    values = []
                    for plan,pct in ((profile,70),(engine.Plan(lots, profile.targets),60)):
                        group = engine.Group(T,side,plan,reference_ms=T-10,initial_stop=10000-sign*240)
                        for ms,delta in [(250,0),(500,650),(800,700),(900,1050),(1100,-30)]:
                            bid = 10000+sign*delta
                            group.observe(T+ms,bid,bid+5)
                        values.append(cli.study.net(group.result(),pct))
                    self.assertEqual(*values)

    def test_scope_rejects_unknown_name(self):
        meta = dict(controls=0,ticks=1,rules={},counts={"extra":{}},pending={})
        with self.assertRaisesRegex(ValueError,"inventory"):
            cli.report(({"meta":meta},[]),[],meta)

    def test_identical_stop_must_reproduce(self):
        row = run_one()
        result = cli.comparison([row],[row])
        self.assertEqual(result["paired"],1)
        self.assertEqual(result["same_entries"]["old"],result["same_entries"]["new"])
        with self.assertRaises(ValueError):
            cli.comparison([row],[dict(row,chart=None)])

    def test_two_and_three_protection_and_weights(self):
        for side in (LONG,SHORT):
            row = run_one(side)
            for key in ("2_5","3_5"):
                path = row["chart"][key]
                self.assertTrue(all(x["protected_ms"] == T+750 for x in path["legs"][1:]))
                self.assertEqual(cli.study.net(path,60),3000)
                self.assertEqual(cli.study.net(path,70),3500)

    def test_unknown_not_settled(self):
        row = run_one(tail=[(250,10000),(500,10500)])
        self.assertEqual(cli.comparison([row],[row])["paired"],0)
        self.assertIsNone(cli.study.net(row["chart"]["2_5"],60))

    def test_trigger_and_double_count(self):
        c = a.e.idea("V24_break",candle(),LONG,9900,wait="break",pad=0)
        counts = defaultdict(Counter)
        x, = cli.resolve([c,c],quotes([(5,10130)]),counts)
        self.assertEqual(x["decision_ms"],T+5)
        self.assertEqual(counts["V24_break"]["SAME_CLOCK"],1)

    def test_write_once(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp)/cli.OUTPUT).mkdir(parents=True)
            with self.assertRaises(FileExistsError):
                cli.run(Path(tmp),None)
