"""P1 R1c clocks, returns, exclusions and matched reporting. Synthetic bids only."""
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import sweep_retest as s
from trading_app.services import sweep_retest as cli
from tests.test_source_retest import candle, quotes, run_one, T, F, LONG, SHORT

H = s.tf.HOUR


def hourly(highs):
    return [candle(h=x, at=T+(i+1)*H, width=H) for i, x in enumerate(highs)]


def short_context():
    return dict(hour=T, pivot=T-3*H, confirmed=T-H, line=10100, extreme=10200)


def confirmation():
    return {T: candle(h=10070, at=T, width=3*F),
            T+3*F: candle(h=10110, at=T+3*F, width=3*F)}


def lower():
    return [candle(o=10060, c=10020, h=10110, at=T+i*F) for i in range(1, 13)]


class SweepClocks(unittest.TestCase):
    def test_earlier_high_confirmed_before_sweep_not_previous_bar(self):
        bars = hourly([10100, 10200, 10400, 10200, 10100, 10450])
        self.assertEqual(s.level(bars[:4], SHORT), None)
        side, ctx = next(s.sweeps(bars))
        self.assertEqual((side, ctx["line"], ctx["pivot"], ctx["confirmed"]),
                         (SHORT, 10400, bars[2]["end"], bars[-1]["start"]))
        self.assertEqual(s.level(bars[:-1], SHORT, True)[0], 10100)
        self.assertEqual(list(s.sweeps(bars[:4]+bars[5:])), [])

    def test_no_spent_tied_or_old_pivot(self):
        for highs in ([10100, 10100, 10500, 10500, 10100],
                      [10100, 10100, 10500, 10200, 10100, 10500],
                      [10100, 10100, 10500]+[10100]*30):
            self.assertIsNone(s.level(hourly(highs), SHORT))
        self.assertEqual(s.level(hourly([10100, 10100, 10500, 10100, 10100, 10300,
                                         10200, 10100]), SHORT)[0], 10300)

    def test_long_mirror_and_double_reclaim(self):
        bars = hourly([10100, 10100, 10200, 10100, 10100, 10100])
        bars[2]["low"] = 9800
        bars[-1]["low"] = 9700
        self.assertEqual(next(s.sweeps(bars))[0], LONG)
        bars[-1]["high"] = 10300
        self.assertFalse(list(s.sweeps(bars)))

    def test_legacy_first_once_per_hour(self):
        old, hr = hourly([10100, 10200])
        bars = [dict(x, high=10150, start=x["start"]+2*H, end=x["end"]+2*H) for x in lower()]
        cards = list(s.controls(bars, {}, {old["end"]: old, hr["end"]: hr}))
        self.assertEqual(sum(c["rule"] == "V21_high" for c in cards), 12)
        self.assertEqual([c["known"] for c in cards if c["rule"] == "V21_first"], [hr["end"]+F])

    def test_no_bridging_or_looking_outside_window(self):
        bars = lower()
        mapping = {x["start"]: x for x in bars}
        self.assertEqual(list(s.following(mapping, T, F, T+2*F)), bars[:2])
        del mapping[T+F]
        self.assertEqual(list(s.following(mapping, T, F, T+H)), bars[:1])

    def test_first_rejection_only_after_quarter_and_stop_at_rejection(self):
        bars = lower()
        bars[4]["high"] = 10300  # later invalidation cannot erase a completed trigger
        cards = list(s.combinations(bars, confirmation(), SHORT, short_context()))
        self.assertEqual([(c["known"], c["stop"]) for c in cards], [(T+4*F, 10111)])
        bars[1]["high"] = 10300
        self.assertFalse(list(s.combinations(bars, confirmation(), SHORT, short_context())))

    def test_push_and_return_share_post_confirmation_block(self):
        bars = lower()
        bars[4] = candle(o=10000, c=10050, h=10080, at=T+5*F)
        bars[6] = candle(o=10000, c=9800, l=9790, at=T+7*F)
        cards = {x["rule"]: x for x in s.combinations(bars, confirmation(), SHORT, short_context())}
        push, back = cards["combo_push"], cards["combo_return"]
        self.assertEqual((push["known"], push["stop"]), (T+7*F, 10081))
        self.assertEqual((back["known"], back["stop"]), (push["known"], push["stop"]))
        self.assertEqual((back["context"]["near"], back["context"]["wait_ms"]), (9900, 5*F))
        self.assertFalse(list(s.returns("combo_return", push, bars[4], push["known"])))

    def test_actual_bid_required_and_jump_is_not_a_fill(self):
        block = candle(l=10040, h=10080, o=10050, c=10060)
        card = s.e.idea("V01_stack", candle(), SHORT, 10080)
        back = next(s.returns("V01_return", card, block, T+H))
        self.assertEqual(s.e.trigger(back, quotes([(20, 10030), (80, 10040)])), (T+80, "RETURN"))
        self.assertEqual(s.e.trigger(back, quotes([(20, 10090)])), (None, "INVALIDATED"))
        self.assertEqual(back["context"]["wait_ms"], 6*F)
        close = 21*H
        self.assertFalse(list(s.returns("V01_return", dict(card, known=close), block, close+H)))


def example(name="V21_high", at=T):
    row = run_one(SHORT)
    row["card"].update(rule=name, tags=[name], context=dict(hour=at))
    return row


class Reports(unittest.TestCase):
    def test_same_parent_not_same_price_or_nearest_hour(self):
        a, b = example("previous_level"), example("V21_swing")
        b["card"]["known"] += F
        m = s.match([a], [b, example("V21_swing", T+H)])
        self.assertEqual((m["completed"], m["right_only"], m["sufficient"]), (1, 1, False))
        with self.assertRaises(ValueError):
            s.match([a, a], [b])

    def test_v01_pairs_on_push_time_not_revisit_and_requires_both_settled(self):
        a, b = example("V01_stack"), example("V01_return")
        b["card"]["decision_ms"] += 50
        b["chart"]["3_5"]["status"] = "UNRESOLVED"
        m = s.match([a], [b])
        self.assertEqual((m["common"], m["completed"], m["left"]["2"]["cents"]), (1, 0, None))

    def test_evidence_floor_is_per_period_not_pooled(self):
        rows = [example("V21_first", T+i*H) for i in range(40)]
        self.assertFalse(s.match(rows[:29], rows[:29])["sufficient"])
        poor = deepcopy(rows)
        for r in poor[:8]:
            r["chart"] = None
        self.assertTrue(s.match(rows, poor)["sufficient"])
        poor[8]["chart"] = None
        self.assertFalse(s.match(rows, poor)["sufficient"])

    def test_control_changed_or_artifact_tampered(self):
        a = example()
        b = deepcopy(a)
        b["chart"]["2_5"]["group_net_cents"] += 1
        with self.assertRaises(ValueError):
            cli.verify_controls([a], [b])
        source = (dict(design={}, sources={}, flags={}), [a])
        meta = dict(pending={"V21_high": 1}, audits={"V21_high": {"SIGNAL": 1}})
        with TemporaryDirectory() as work:
            path = Path(work)/cli.OUTPUT.name
            result = cli.publish(path, source, [a], meta, cli.codes())
            self.assertEqual(cli.inspect(path, source), result)
            with self.assertRaises(FileExistsError):
                cli.publish(path, source, [a], meta, cli.codes())
            with (path/"paths.jsonl").open("ab") as out:
                out.write(b" ")
            with self.assertRaises(ValueError):
                cli.inspect(path, source)
