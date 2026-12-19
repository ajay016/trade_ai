"""Synthetic tests only. No broker, price archives or protected outcomes."""

import unittest
from math import nan
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from trading_app.decision_episodes import s01_comparison as s, shape_dataset
from trading_app.services import s01_comparison as cli


def archive(side="LONG"):
    data = shape_dataset._allocate(2)
    for values in data.values():
        values.fill(0)
    data["time_utc_s"][:] = [6900, 7200]
    data["ohlc"][:] = [[100, 104, 99, 103], [103, 105, 102, 104]]
    if side == "SHORT":
        data["ohlc"][:] = 200 - data["ohlc"][:, [0, 2, 1, 3]]
    j = s.SIDES.index(side)
    data["tags"][:, j, 0] = [s.STAGES.index("FORMING"), s.STAGES.index("CONFIRMED")]
    data["trace"][:, j, 0, 0] = 6900
    data["frame_end"][1, -1] = 7200
    data["common"][1, s.COMMON.index("H1.move3_fraction")] = 0.1 if not j else -0.1
    for key, value in dict(break_prior_visits=2, break_tick_ratio=1.5,
                           retest_tick_ratio=0.9, retest_depth_atr=0.25).items():
        data["event_fields"][:, j, s.EVENT_FIELDS.index(key)] = value
    return data


WINDOW = [(None, None, 6900000, 7200001)]


def fixture():
    events = dict(breakouts=[], setups=[])
    observations = []
    for start in (s.BOUNDARY - 1_000_000, s.BOUNDARY):
        for i in range(80):
            side = s.SIDES[i % 2]
            at = start + i * 1000
            key = f"{at}:{side}"
            row = dict(start=at, side=side, strong=False, visits=2)
            events["breakouts"].append(row)
            events["setups"].append(dict(**row, id=key, rejection=i < 40, quiet=True,
                                         trend="aligned" if i < 40 else "opposed"))
            win = i < 40 and i % 4 != 0
            observations.append(dict(id=key, end=at+100, net=3000 if win else -5000,
                                     first="TARGET" if win else "ORIGINAL_SL",
                                     status="SETTLED", reason=None))
    return dict(events=events, observations=observations)


class S01Features(unittest.TestCase):
    def test_all_four_combinations(self):
        for wick, trend, wanted in ((False, "missing", "A"), (True, "opposed", "AB"),
                                    (False, "aligned", "AC"), (True, "aligned", "ABCD")):
            row = dict(rejection=wick, trend=trend)
            self.assertEqual("".join(k for k in s.ARMS if s.accepts(row, k)), wanted)

    def test_both_sides_exact_thresholds_and_hourly_close(self):
        for side in s.SIDES:
            events = s.scan(archive(side), WINDOW)
            counts = s.frequency(events)["periods"]["early"]
            self.assertEqual(counts["trap"]["sides"], {side: 1})
            self.assertEqual(counts["arms"]["D"]["total"], 1)
            self.assertEqual(counts["strong_breakouts"]["total"], 1)

    def test_exclusive_window_and_pre_window_context(self):
        data = archive()
        earlier = s.scan(data, [(None, None, 0, 7200000)])
        self.assertEqual(len(earlier["breakouts"]), 1)
        self.assertFalse(earlier["setups"])
        later = s.scan(data, [(None, None, 7200000, 7200001)])
        self.assertFalse(later["breakouts"])
        self.assertEqual(len(later["setups"]), 1)

    def test_no_hour_or_stale_not_imputed(self):
        self.assertEqual(s.trend("LONG", 7200, 3600, 1), "missing")
        self.assertEqual(s.trend("LONG", 7200, 0, 1), "missing")
        self.assertEqual(s.trend("LONG", 7200, 7200, nan), "missing")
        self.assertEqual(s.trend("SHORT", 7200, 7200, 0), "flat")
        self.assertEqual(s.trend("SHORT", 7500, 7200, 1), "opposed")
        with self.assertRaisesRegex(ValueError, "future"):
            s.trend("LONG", 7100, 7200, 1)

    def test_late_impulse_and_small_wick_fail(self):
        self.assertFalse(s.rejection([103, 105, 102, 104], "LONG", 0.251))
        self.assertFalse(s.rejection([103, 105, 102.01, 104], "LONG", 0))
        self.assertFalse(s.rejection([103, 105.01, 102, 104], "LONG", 0))
        self.assertFalse(s.rejection([103, 105, 102, 103], "LONG", 0))

    def test_strict_activity_is_not_a_hidden_filter(self):
        for field, value in (("break_prior_visits", 1), ("break_tick_ratio", 1.49),
                             ("retest_tick_ratio", 1), ("break_prior_visits", 4)):
            data = archive()
            data["event_fields"][:, 0, s.EVENT_FIELDS.index(field)] = value
            counts = s.frequency(s.scan(data, WINDOW))["periods"]["early"]
            self.assertEqual(counts["trap"]["total"], 0)
            self.assertEqual(counts["arms"]["D"]["total"], 1)

    def test_missing_origin_rejected(self):
        data = archive()
        data["trace"][1, 0, 0, 0] = 6600
        with self.assertRaisesRegex(ValueError, "clock"):
            s.scan(data, WINDOW)

    def test_underpowered_gate_never_opens_paths(self):
        events = s.scan(archive(), WINDOW)
        with patch.object(cli.groups, "inspect", side_effect=AssertionError):
            self.assertEqual(cli.outcomes(Path.cwd(), events), [])
        self.assertEqual(s.compare(events, [])["decision"], "STOP_AT_COUNTS")
        with self.assertRaisesRegex(ValueError, "screen"):
            s.compare(events, [1])


class Pairing(unittest.TestCase):
    def setUp(self):
        self.setups = s.scan(archive(), WINDOW)["setups"]
        key = dict(side="LONG", decision_ms=7200000)
        self.path = dict(profile="two", candidate=dict(**key, shape_row=1, families=["S01", "S04"]),
                         result=dict(**key, status="UNRESOLVED", reason="QUOTE_GAP",
                                     legs=[dict(reason="TARGET"), dict(reason=None)],
                                     group_net_cents=None, evidence_end_ms=7300000))

    def test_same_side_multiple_families_one_path_only(self):
        paths = [dict(self.path, profile="three"), self.path]
        obs, = s.attach(self.setups, paths)
        self.assertIsNone(obs["net"])
        self.assertEqual(obs["first"], "TARGET")

    def test_exact_join_or_fail(self):
        for changes in (dict(shape_row=0), dict(side="SHORT"), dict(decision_ms=7200001)):
            other = dict(self.path, candidate=dict(self.path["candidate"], **changes))
            with self.assertRaisesRegex(ValueError, "unmatched"):
                s.attach(self.setups, [other])
        with self.assertRaisesRegex(ValueError, "missing"):
            s.attach(self.setups, [])
        with self.assertRaisesRegex(ValueError, "unmatched"):
            s.attach(self.setups, [self.path, self.path])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            s.attach(self.setups * 2, [self.path])

    def test_no_false_zero(self):
        self.path["result"]["group_net_cents"] = 0
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            s.attach(self.setups, [self.path])


class Comparisons(unittest.TestCase):
    def test_controlled_positive_and_negative_paths(self):
        result = cli.report(fixture())
        self.assertEqual(result["verdict"]["A"]["status"], "STOP_NON_IMPROVEMENT")
        self.assertEqual(result["verdict"]["D"]["status"], "REPLICATION_ONLY")
        d = result["samples"]["all"]["periods"]["early"]["D"]
        self.assertEqual((d["avoided"], d["missed"]), (40, 0))
        self.assertEqual((d["cents_per_opportunity"], d["cents_per_taken"]), (500, 1000))
        self.assertEqual(d["delta_cents"], 200000)

    def test_repeated_subset_required(self):
        evidence = fixture()
        for item in evidence["events"]["setups"]:
            item["visits"] = 1
        result = cli.report(evidence)
        self.assertEqual(result["decision"], "NO_ADVANCEMENT")
        self.assertIsNone(result["samples"]["repeated"]["total"]["D"]["net_cents"])

    def test_unknown_not_a_zero_skip_and_no_fill_not_a_loss(self):
        evidence = fixture()
        rows = evidence["observations"]
        rows[0].update(status="NO_FILL", reason="NO_TIMELY_FILL", net=None, first=None)
        rows[1].update(status="UNRESOLVED", reason="QUOTE_GAP", net=None)
        rows[50].update(status="UNRESOLVED", reason="QUOTE_GAP", net=None, first=None)
        rows[51]["net"] = 100
        d = cli.report(evidence)["samples"]["all"]["periods"]["early"]["D"]
        self.assertEqual((d["fills"], d["settled"], d["common"]), (39, 38, 77))
        self.assertEqual((d["tp1"], d["skipped_unresolved"], d["missed"]), (30, 1, 1))
        self.assertEqual(d["skipped_mean_cents_to_tie"], 38*5000 - 100)

    def test_transitive_overlap_before_filtering_and_split_purge(self):
        evidence = fixture()
        rows = evidence["observations"]
        rows[0]["end"] += 1000
        rows[1]["end"] += 1000
        rows[79]["end"] = s.BOUNDARY
        result = cli.report(evidence)
        self.assertEqual(result["overlap"]["crossing_groups_removed"], 1)
        self.assertEqual(result["overlap"]["representatives"], 156)
        self.assertEqual(result["samples"]["all"]["total"]["D"]["settled"], 77)
        evidence["observations"].reverse()
        self.assertEqual(cli.report(evidence), result)

    def test_too_few_different_decisions(self):
        evidence = fixture()
        for row in evidence["events"]["setups"]:
            row["rejection"] = True
        b = cli.report(evidence)["verdict"]["B"]
        self.assertIn("TOO_FEW_DIFFERENCES", b["checks"]["all_later"]["support"])

    def test_bad_evidence_id_rejected(self):
        evidence = fixture()
        evidence["observations"][0]["id"] = "unrecognized"
        with self.assertRaisesRegex(ValueError, "do not match"):
            cli.report(evidence)

    def test_write_once_and_detect_changed_evidence(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "study"
            actual = cli.publish(folder, fixture(), cli.codes())
            self.assertEqual(actual, cli.inspect(folder))
            with self.assertRaises(FileExistsError):
                cli.publish(folder, fixture(), cli.codes())
            (folder/"evidence.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "changed S01"):
                cli.inspect(folder)
