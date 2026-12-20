"""Local fixtures only. No market service, broker or network."""
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

import numpy as np

from trading_app.decision_episodes import public_gold as g

CSV = b"timestamp,open,high,low,close\n1451606400000,10,12,9,11\n"
MONTH = "2016-01"


class Quality(unittest.TestCase):
    def test_utc_minute(self):
        t, px = g.parse(CSV, MONTH)
        self.assertEqual(t.tolist(), [1451606400000//60_000])
        self.assertEqual(px.tolist(), [[10, 12, 9, 11]])

    def test_malformed_rows(self):
        for raw in (CSV.replace(b"open", b"last"), CSV.replace(b"12", b"nan"),
                    CSV.replace(b",9,", b",13,"), CSV.replace(b"0000,", b"0001,"),
                    CSV + CSV.splitlines(True)[1], CSV.replace(b"14516", b"14515")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                g.parse(raw, MONTH)

    def test_joint_flat_not_one_sided_or_price_change(self):
        t = np.arange(5)
        b = np.array([[10.]*4]*5)
        a = np.array([[11.]*4]*5)
        a[2, 1] = 12
        b[3] = 10.5
        b[4] = 12
        dates, _, stats, _ = g.clean(t, b, a)
        self.assertEqual(dates.tolist(), [2, 3])
        self.assertEqual((stats["stale"], stats["crossed"]), (2, 1))

    def test_previous_month_and_time_gap(self):
        px = np.array([[10.]*4]*2)
        t, _, stats, _ = g.clean(np.array([42, 44]), px, px, (41, 9., 9.))
        self.assertEqual(t.tolist(), [42])
        self.assertEqual(stats["absent_inside"], 1)

    def test_only_registered_keys(self):
        for m, s in (("2026-01", "ask"), ("2016-01", "../..")):
            with self.assertRaises(ValueError):
                g.key(m, s)

    def test_rate_limit_stops(self):
        with patch.object(g, "urlopen", side_effect=HTTPError("url",429,"limit",{},None)) as get:
            with self.assertRaises(HTTPError):
                g.download("url", 10)
            get.assert_called_once()


class Archive(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root/g.RAW
        self.start(patch.object(g, "MONTHS", (MONTH,)))
        digest = hashlib.sha1(b"blob %d\0" % len(CSV)+CSV, usedforsecurity=False).hexdigest()
        hashes = {g.key(MONTH, side): digest for side in g.SIDES}
        self.tree = json.dumps(dict(truncated=False, tree=[dict(path=k, sha=v)
                                                         for k, v in hashes.items()])).encode()
        pin = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
        self.start(patch.object(g, "TREE_HASH", pin))
        self.start(patch.object(g.time, "sleep"))
        self.get = self.start(patch.object(g, "download", side_effect=[self.tree, CSV, CSV]))
        self.start(patch.object(g.shutil, "disk_usage", return_value=type("Usage", (), {"free": 3e9})))

    def start(self, obj):
        self.addCleanup(obj.stop)
        return obj.start()

    def fetch(self):
        return g.fetch(self.root, lambda _: None)

    def test_offline_validation_and_resume(self):
        self.assertEqual(self.fetch()["saved"], 1)
        self.assertEqual(self.fetch()["reused"], 1)
        self.assertEqual(self.get.call_count, 3)
        self.assertEqual(list(g.months(self.root))[0][-1]["kept"], 1)

    def test_bad_second_side_no_partial_month(self):
        self.get.side_effect = [self.tree, CSV, b"incorrect"]
        with self.assertRaisesRegex(ValueError, "differs"):
            self.fetch()
        self.assertFalse((self.archive/MONTH).exists())

    def test_no_overwrite_on_tampering(self):
        self.fetch()
        (self.archive/MONTH/"ask.csv.gz").write_bytes(g.gzip.compress(b"modified"))
        with self.assertRaisesRegex(ValueError, "differs"):
            self.fetch()
        self.assertEqual(self.get.call_count, 3)

    def test_wrong_catalog(self):
        self.get.side_effect = [self.tree.replace(b'"sha": "', b'"sha": "wrong')]
        with self.assertRaisesRegex(ValueError, "snapshot"):
            self.fetch()

    def test_disk_reserve(self):
        with patch.object(g.shutil, "disk_usage", return_value=type("Usage", (), {"free": 0})):
            with self.assertRaisesRegex(OSError, "2 GB"):
                self.fetch()
        self.assertFalse((self.archive/MONTH).exists())

    def test_mismatched_times(self):
        self.fetch()
        with patch.object(g, "read_month", return_value=({}, {
                "bid": CSV, "ask": CSV.replace(b"1451606400000", b"1451606460000")})):
            with self.assertRaisesRegex(ValueError, "timestamp mismatch"):
                list(g.months(self.root))
