"""P1 offline recognition tests. All votes here are synthetic and temporary."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import blind_shapes as b
from trading_app.decision_episodes.chart_dataset import _write_json
from trading_app.decision_episodes.shape_agreement import agreement, evaluate, validate
from trading_app.services import strategy_blind as cli


def history(n=130):
    # Each artificial run has 90 M5 bars and a gap before the next one.
    i = np.arange(n * 90)
    seg, pos = divmod(i, 90)
    t = (seg * 100 + pos + 300) * 300
    price = 100 + pos * (1 + seg * .01)
    data = dict(time_utc_s=t, roles=np.zeros((len(i), 2), int),
                tags=np.full((len(i), 2, 4), b.STAGES.index("ABSENT")),
                ohlc=np.column_stack([price, price + 2, price - 2, price + 1]),
                event_fields=np.zeros((len(i), 2, len(b.EVENT_FIELDS))),
                common=np.ones((len(i), 90)), directional=np.ones((len(i), 2, 11)))
    data["roles"][:n*45, 0] = 1
    data["roles"][n*45:, 1] = 3
    for family in range(4):
        for side in range(2):
            data["tags"][pos == 61 + 2*family + side, side, family] = b.STAGES.index("CONFIRMED")
    data["event_fields"][:, :, b.EVENT_FIELDS.index("break_prior_visits")] = 1
    data["event_fields"][seg % 2 == 0, :, b.EVENT_FIELDS.index("break_prior_visits")] = 2
    data["tags"][pos == 71, 1, 1:3] = b.STAGES.index("CONFIRMED")
    data["tags"][pos == 72, 0, 0] = b.STAGES.index("FAILED")
    data["tags"][pos == 73, 1, 2] = b.STAGES.index("FORMING")
    return data


def response(packet, answers):
    return dict(study=b.STUDY, binding=packet["binding"], slot=packet["slot"],
                reviewer="rater-" + packet["slot"], votes=answers, independent=True)


def paired(study, packets):
    answers = {slot: {} for slot in b.REVIEWERS}
    for i, case in enumerate(study["rows"]):
        for slot in b.REVIEWERS:
            answers[slot][case[slot]] = {
                "S01": ("LONG", "SHORT", "ABSENT", "ABSENT")[i % 4],
                "S02": "ABSENT",
                "S03": "UNCLEAR" if i % 2 else "SHORT",
                "S04": "LONG" if slot == "A" else "SHORT",
            }
    return {k: response(packets[k], a) for k, a in answers.items()}


class SelectionTests(unittest.TestCase):
    def test_run_and_example_exclusion_and_guard_bands(self):
        data = history()
        data["roles"][91:145] = 0
        _, first, last, masks = b.eligible(data, [11])
        self.assertFalse(masks["FIT"][:180].any())
        for role, mask in masks.items():
            for i in np.flatnonzero(mask):
                code = 1 if role == "FIT" else 3
                self.assertTrue((data["roles"][first[i]:i+1] == code).any(axis=1).all())
                self.assertLessEqual(last[i], i)
                self.assertEqual(data["time_utc_s"][last[i]] % 900, 0)

    def test_reused_or_reordered_timestamps_rejected(self):
        data = history()
        data["roles"][111, 1] = 3
        with self.assertRaisesRegex(ValueError, "overlapping"):
            b.eligible(data, [])
        data["time_utc_s"][1] = data["time_utc_s"][0]
        with self.assertRaisesRegex(ValueError, "timeline"):
            b.eligible(data, [])

    def test_no_reuse_random_split_or_illustration(self):
        data = history()
        with patch.object(b, "QUOTAS", {"FIT": 4, "VALIDATION": 2}):
            rows, _ = b.sample(data, [14, 8000])
            self.assertEqual(rows, b.sample(data, [14, 8000])[0])
        self.assertEqual(len(rows), 72)
        self.assertEqual(len({r["run"] for r in rows}), len(rows))
        self.assertFalse({1, 89} & {r["run"] for r in rows})
        self.assertLess(max(r["row"] for r in rows if r["role"] == "FIT"),
                        min(r["first"] for r in rows if r["role"] == "VALIDATION"))
        self.assertTrue({"PARTIAL", "BROKEN", "UNFILTERED", "ORDINARY", "OVERLAP"}
                        <= {r["stratum"] for r in rows})

    def test_sparse_data_cannot_silently_shrink_batch(self):
        with self.assertRaisesRegex(ValueError, "insufficient"):
            b.sample(history(8), [])

    def test_last_closed_m15_and_no_future_spike(self):
        data = history()
        _, first, last, _ = b.eligible(data, [])
        i = 62
        case = dict(row=i, first=first[i], last=last[i])
        original = b.chart(data, case)
        self.assertEqual(original["lag_minutes"], 10)
        self.assertEqual(len(original["m5"]), 48)
        self.assertEqual(len(original["m15"]), 20)
        self.assertEqual(original["m15"][-1], [-5, -1, -7, -2])
        self.assertEqual(original["m5"][-1][-1], 0)
        data["ohlc"][i+1:] += 1000
        self.assertEqual(b.chart(data, case), original)
        data["ohlc"][i] += 1000
        self.assertNotEqual(b.chart(data, case), original)
        with self.assertRaisesRegex(ValueError, "endpoints"):
            b.chart(data, dict(case, last=i+1))

    def test_blind_payloads_include_no_answers_or_dates(self):
        with patch.object(b, "QUOTAS", {"FIT": 4, "VALIDATION": 2}):
            study, packs = b.packets(history(), [])
        self.assertNotIn("rows", packs["A"])
        for slot, packet in packs.items():
            html = cli.page(packet).decode()
            self.assertNotIn("__BLIND_PACKET__", html)
            self.assertNotIn("stratum", html)
            self.assertNotIn("VALIDATION", html)
            self.assertNotIn("time_utc", html)
            self.assertIn("connect-src 'none'", html)
            charts = {r["id"]: r for r in packet["items"]}
            self.assertEqual(set(charts), {c[slot] for c in study["rows"]})
            for item in charts.values():
                self.assertEqual(set(item), {"id", "m15", "m5", "lag_minutes"})
        orders = []
        for slot in b.REVIEWERS:
            index = {c[slot]: c["row"] for c in study["rows"]}
            orders.append([index[i["id"]] for i in packs[slot]["items"]])
        self.assertCountEqual(*orders)
        self.assertNotEqual(*orders)

    def test_wrong_parent_stops_before_loading_arrays(self):
        with TemporaryDirectory() as tmp:
            target = b.shape_dataset.dataset_path(Path(tmp), b.PARENT)
            target.mkdir(parents=True)
            _write_json(target / "manifest.json", {"manifest_sha256": "other"})
            with patch.object(b.shape_dataset, "inspect") as load:
                with self.assertRaisesRegex(ValueError, "Phase 1"):
                    b.source(Path(tmp))
                load.assert_not_called()


class ReliabilityTests(unittest.TestCase):
    def test_agreement_excludes_unclear_but_keeps_disagreements(self):
        stats = agreement([("LONG", "LONG"), ("LONG", "ABSENT"), ("ABSENT", "ABSENT"),
                           ("SHORT", "SHORT"), ("UNCLEAR", "SHORT")], "FIT")
        self.assertEqual(stats["both_clear"], 4)
        self.assertAlmostEqual(stats["coverage"], .8)
        self.assertEqual(stats["conflicts"], 1)
        self.assertAlmostEqual(stats["positive_agreement"]["LONG"], 2/3)
        self.assertAlmostEqual(stats["kappa"], 7/11)
        self.assertIn("too_few_LONG", stats["failures"])

    def test_always_absent_cannot_pass_even_with_perfect_raw_agreement(self):
        stats = agreement([("ABSENT", "ABSENT")] * 144, "FIT")
        self.assertEqual(stats["raw_agreement"], 1)
        self.assertIsNone(stats["kappa"])
        self.assertIn("low_or_undefined_kappa", stats["failures"])
        self.assertIsNone(agreement([("UNCLEAR", "SHORT")], "FIT")["raw_agreement"])

    def test_directional_conflict_and_unknown_never_become_negative(self):
        study, packs = b.packets(history(400), [])
        reviews = paired(study, packs)
        for i, value in enumerate(["SHORT", "UNCLEAR"]):
            reviews["B"]["votes"][study["rows"][i]["B"]]["S01"] = value
        report, labels = evaluate(study, packs, reviews)
        self.assertEqual(report["eligible"], ["S01"])
        self.assertEqual(len(labels), 214)
        self.assertTrue(all(label["family"] == "S01" for label in labels))
        self.assertFalse({item["row"] for item in labels}
                         & {case["row"] for case in study["rows"][:2]})
        for case in study["rows"]:
            if case["role"] == "VALIDATION":
                reviews["A"]["votes"][case["A"]]["S01"] = "UNCLEAR"
        report, labels = evaluate(study, packs, reviews)
        self.assertFalse(labels)
        self.assertEqual(report["status"], "STOP_UNRELIABLE_OR_SPARSE")

    def test_bad_alias_binding_and_votes_fail_closed(self):
        study, packs = b.packets(history(400), [])
        reviews = paired(study, packs)
        a = reviews["A"]
        for change in (dict(slot="B"), dict(binding="wrong"), dict(independent=1),
                       dict(votes={}), dict(reviewer=""), dict(extra="other")):
            with self.assertRaises(ValueError):
                validate(packs["A"], dict(a, **change))
        reviews["B"]["reviewer"] = a["reviewer"].upper()
        with self.assertRaisesRegex(ValueError, "distinct"):
            evaluate(study, packs, reviews)
        a["votes"][study["rows"][0]["A"]]["S01"] = "WIN"
        with self.assertRaisesRegex(ValueError, "judgments"):
            validate(packs["A"], a)


class ArchiveTests(unittest.TestCase):
    def test_export_return_assessment_and_tamper(self):
        with TemporaryDirectory() as tmp, patch.object(b, "source", return_value=(history(400), [])):
            root = Path(tmp)
            folder = cli.build(root)
            with self.assertRaises(FileExistsError):
                cli.build(root)
            self.assertEqual(cli.review(root)["status"], "WAITING_FOR_INDEPENDENT_REVIEWS")
            study, packs, _ = cli.material(root)
            answers = paired(study, packs)
            _write_json(folder / "returns/review-B.json", answers["B"])
            with self.assertRaisesRegex(ValueError, "two complete"):
                cli.review(root, score=True)
            self.assertFalse((folder / "assessment").exists())
            _write_json(folder / "returns/review-A.json", answers["A"])
            self.assertEqual(cli.review(root)["status"], "READY_TO_SCORE")
            self.assertFalse((folder / "assessment").exists())
            result = cli.review(root, score=True)
            self.assertEqual(result["agreement"]["eligible"], ["S01"])
            self.assertEqual(result, cli.review(root))
            with self.assertRaises(FileExistsError):
                cli.review(root, score=True)
            path = folder / "assessment/labels.json"
            self.assertEqual(len(json.loads(path.read_text())["labels"]), 216)
            _write_json(path, {"labels": []})
            with self.assertRaisesRegex(ValueError, "assessment"):
                cli.review(root)
            (folder / "review-A.html").write_text("tampered", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "packet"):
                cli.review(root)

    def test_duplicate_keys_in_json_rejected(self):
        with TemporaryDirectory() as tmp, patch.object(b, "source", return_value=(history(400), [])):
            folder = cli.build(Path(tmp))
            (folder / "returns/review-A.json").write_text('{"a":1,"a":2}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                cli.review(Path(tmp))
