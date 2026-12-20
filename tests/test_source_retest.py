"""P1 R1 regression fixtures. Synthetic closed candles/quotes only."""

from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from trading_app.decision_episodes import source_entries as cards, source_retest as study
from trading_app.decision_episodes.tick_outcomes import QuoteWindow
from trading_app.services import source_retest as cli
from trading_app.simulator.trade_groups import Group, Plan, Rules

T = 300*cards.MIN  # 10:30 India
F = cards.FIVE
LONG, SHORT = cards.BUY, cards.SELL


def candle(o=10000, h=10100, l=9900, c=10020, volume=100, at=T, width=F):
    return dict(start=at-width, end=at, open=o, high=h, low=l, close=c, volume=volume)


def history():
    return [candle(at=T+i*F) for i in range(-21, 0)]


def quotes(tail):
    ticks = [(-900, 10000), (-600, 9900), (-400, 10100), (-100, 10020), *tail]
    prices = [p/100 for _, p in ticks]
    return QuoteWindow([T+t for t, _ in ticks], prices, prices, coverage_end=T+F)


def ready(side=LONG, stop=9800):
    card = cards.idea("V24_wick", candle(), side, stop, pad=0)
    return dict(card, tags=[card["rule"]], decision_ms=T)


def run_one(side=LONG, tail=None):
    stop = 9800 if side == LONG else 10200
    if tail is None:
        s = cards.SIGN[side]
        tail = [(250, 10000), (500, 10000+s*500), (750, 10000+s*400), (900, 10000)]
    return next(study.replay([ready(side, stop)], [(0, quotes(tail))], Rules(slip=0)))


class SourceClocks(unittest.TestCase):
    def test_india_windows_are_not_utc_or_the_open(self):
        for rule, minute, expected in (("PIN",555,False), ("PIN",570,True), ("PIN",690,False),
                                       ("KING",840,False), ("HUNT_ATR",840,True),
                                       ("BOX",855,False), ("BOX",860,True), ("BOX",900,False)):
            self.assertEqual(cards.window(rule, (minute-330)*cards.MIN), expected)

    def test_two_neighbours_required(self):
        bars = [candle(l=x) for x in (100,95,90,91,92)]
        self.assertEqual(cards.pivots(bars[:-1], "low"), [])
        self.assertEqual(cards.pivots(bars, "low"), [90])
        self.assertEqual(cards.levels(bars, "low", {"low":90}, 5), {90:1})

    def test_pin_break_before_low_and_reverse_order(self):
        item = cards.idea("PIN", candle(), LONG, 9900, wait="high")
        self.assertEqual(cards.trigger(item, quotes([(1,10100),(5,10101),(8,9800)])), (T+5,"BREAK"))
        self.assertEqual(cards.trigger(item, quotes([(1,9899),(5,10101)])), (None,"INVALIDATED"))

    def test_unknown_order_and_stale_gap_are_not_breaks(self):
        item = cards.idea("PIN", candle(), LONG, 9900, wait="high")
        for path, why in (([(1,10000),(2,9800),(2,10200)],"AMBIGUOUS"),
                          ([(5200,10200)],"GAP"), ([(3,10000)],"INCOMPLETE")):
            self.assertEqual(cards.trigger(item, quotes(path)), (None, why))

    def test_inert_tie_cannot_create_an_entry(self):
        item = cards.idea("PIN", candle(), LONG, 9900, wait="high")
        self.assertEqual(cards.trigger(item, quotes([(1,10000),(2,10001),(2,10002),(4,10200)])),
                         (T+4, "BREAK"))

    def test_gap_return_not_its_own_creation_candle(self):
        item = cards.idea("V24_gap", candle(), SHORT, 10200, wait="return", near=10050)
        self.assertEqual(cards.trigger(item, quotes([(100,10020),(500,10050)])), (T+500,"RETURN"))
        self.assertEqual(cards.trigger(item, quotes([(100,10201)])), (None,"INVALIDATED"))

    def test_reject_mismatching_chart(self):
        item = cards.idea("V24_wick", candle(l=9899), LONG, 9899)
        self.assertEqual(cards.trigger(item, quotes([])), (None,"BID_MISMATCH"))

    def test_pin_and_atr_use_different_stop_and_clocks(self):
        bars = history()+[candle(10000,10030,9800,10020,160)]
        rows = {x["rule"]:x for x in cards.reversal_cards(bars,21,{9900:2},{})}
        self.assertEqual(rows["PIN"]["stop"],9799)
        self.assertEqual(rows["HUNT_ATR"]["stop"],9749)
        self.assertEqual(rows["HUNT_ATR"]["wait"],"green_high")
        self.assertEqual(rows["HUNT_equal"]["wait"],None)
        bars[-1]["volume"] = 149
        names = {x["rule"] for x in cards.reversal_cards(bars,21,{9900:2},{})}
        self.assertIn("V12_pin",names)
        self.assertTrue({"PIN","HUNT_ATR"}.isdisjoint(names))

    def test_broken_line_vs_rejection_wick(self):
        bars = history()+[candle(10020,10200,10000,10190,190),
                          candle(10190,10200,10130,10150,80,T+F),
                          candle(10110,10160,10060,10140,120,T+2*F)]
        rows = list(cards.traps(bars,21,{10100:2}))
        self.assertEqual([(x["rule"],x["stop"]) for x in rows],[("V13_line",10099),("TRAP",10059)])
        bars[-2]["close"] = 10099
        self.assertFalse(list(cards.traps(bars,21,{10100:2})))

    def test_baby_break_is_not_mother_close(self):
        bars = history()+[candle(9910,10100,9900,10090,110),
                          candle(10010,10050,9950,10020,80,T+F),
                          candle(10020,10120,10000,10070,190,T+2*F)]
        video, = cards.compression(bars,22,1)
        self.assertEqual((video["stop"],video["wait"]),(9899,"inside"))
        bars[-1]["close"] = 10115
        _, book = cards.compression(bars,22,1)
        self.assertEqual((book["rule"],book["known"],book["stop"]),("SNIPER",T+2*F,9949))
        self.assertFalse(any(x["rule"]=="SNIPER" for x in cards.compression(bars,22,-1)))

    def test_opening_gap_needs_later_engulf_and_uses_its_stop(self):
        a = candle()
        after = [candle(o,h,l,c,at=T+(i+1)*cards.MIN,width=cards.MIN)
                 for i,(o,h,l,c) in enumerate([(10000,10080,9990,10020),(10020,10200,10010,10190),
                                                (10190,10210,10160,10170),(10160,10210,10110,10200)])]
        self.assertFalse(list(cards.opening(a, after[:-1])))
        trigger, = cards.opening(a,after)
        self.assertEqual(trigger["stop"],10109)
        self.assertEqual(trigger["context"]["gap"],[10080,10160])
        after[-1]["close"] = 10188
        self.assertFalse(list(cards.opening(a,after)))

    def test_previous_quarter_sweep_requires_later_rejection(self):
        q = candle(width=3*F)
        fives = [candle(10050,10180,10000,10020,at=T+F), candle(10090,10140,9990,10000,at=T+2*F)]
        self.assertFalse(list(cards.stacked(fives[:1],{T:q},{})))
        row, = cards.stacked(fives,{T:q},{})
        self.assertEqual((row["rule"], row["known"], row["stop"]),("V05_retest",T+2*F,10141))

    def test_same_clock_and_daily_cap(self):
        logs = defaultdict(Counter)
        cases = [dict(ready(), rule="PIN", decision_ms=T+i*F) for i in (1,0,1,2)]
        self.assertEqual([x["decision_ms"] for x in study.unique(cases,logs)],[T,T+F])
        self.assertEqual(logs["PIN"],{"SIGNAL":2,"SAME_CLOCK":1,"DAILY_CAP":1})


class SourceGroups(unittest.TestCase):
    def test_partial_then_both_runners_protected_both_sides(self):
        for side in (LONG, SHORT):
            row = run_one(side)
            study.check(row)
            for key in ("2_5","3_5"):
                result = row["chart"][key]
                self.assertEqual(result["protection_requested_ms"],T+500)
                self.assertEqual(study.net(result,60),3000)
                self.assertEqual(study.net(result,70),3500)
                for leg in result["legs"][1:]:
                    self.assertEqual((leg["protected_ms"], leg["reason"]), (T+750,"ENTRY_STOP"))
            self.assertIsNone(study.net(row["chart"]["3_6"],70))

    def test_reweight_equals_actual_seventy_percent_replay(self):
        for side in (LONG, SHORT):
            for n, weights in ((2,(7,3)), (3,(7,2,1))):
                for tp in (4,5,6):
                    targets = (tp*100,1000,1500)[:n]
                    for end in (-300,0,1000,1500):
                        totals = []
                        for lots in (study.SPLITS[str(n)], weights):
                            obj = Group(T, side, Plan(lots,targets), Rules(slip=1), reference_ms=T-1)
                            for t, dx in ((250,0),(500,700),(750,600),(1000,end),(1250,-700)):
                                if obj.end is None:
                                    px = 10000+cards.SIGN[side]*dx
                                    obj.observe(T+t,px,px+10)
                            totals.append(obj.result())
                        self.assertEqual(study.net(totals[0],70),totals[1]["group_net_cents"])

    def test_exclude_unfinished_runner_from_joint(self):
        row = run_one(tail=[(250,10000),(500,10500),(750,10600),(800,11000)])
        stats = study.comparison([row])
        self.assertEqual(stats["2"]["chart"]["settled"],1)
        self.assertEqual(stats["3"]["chart"]["unresolved"],1)
        self.assertEqual(stats["joint"],{"count":0,"2":None,"3":None})

    def test_changed_stop_does_not_move_entry_and_rejects_early_cross(self):
        row = run_one(tail=[(50,9700),(250,10000),(500,11000)])
        stats = study.comparison([row])
        self.assertEqual(stats["2"]["chart"]["no_fill"],1)
        self.assertEqual(stats["2"]["pairs"],0)
        self.assertEqual(stats["2"]["fixed"]["settled"],1)

    def test_separate_contiguous_windows(self):
        chunks = [(None,None,0,50),(None,None,50,100),(None,None,125,200)]
        self.assertEqual([len(k) for k in study.weeks(chunks)],[2,1])

    def test_invalid_allocations_rejected(self):
        with self.assertRaises(ValueError):
            list(study.replay([],[],Rules(commission_cents_per_lot_side=50)))

    def test_bad_stop_and_duplicate_rejected(self):
        row = run_one()
        with self.assertRaises(ValueError):
            study.summarize([row,row],{})
        row["card"]["stop"] += 1
        with self.assertRaises(ValueError):
            study.check(row)

    def test_exclusive_publication_and_reconciliation(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/"study"
            result = cli.publish(folder,[run_one()],{"audits":{}},cli.codes())
            self.assertEqual(cli.inspect(folder),result)
            with self.assertRaises(FileExistsError):
                cli.publish(folder,[],{},cli.codes())
            with (folder/"paths.jsonl").open("a") as f:
                f.write("x")
            with self.assertRaises(ValueError):
                cli.inspect(folder)
