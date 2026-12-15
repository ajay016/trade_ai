"""Checks for the isolated tool. No broker, website or running service needed."""
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import Mock, patch

from deploy.windows import capacity_check as check


class CapacityCheckTests(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.area = Path(area.name)
        self.cpu = self.enterContext(patch.object(check, 'cpu_time', return_value=(100, 200)))
        self.ram = self.enterContext(patch.object(check, 'machine', return_value=(12288, 9216)))
        self.disk = self.enterContext(patch.object(check.shutil, 'disk_usage'))
        self.disk.return_value.free = 50000 * check.MIB
        self.run_check = check.Check(self.area, lambda _: None, threading.Event())
        self.run_check.root = self.area
        self.run_check.start = check.time.perf_counter()

    def test_nearest_rank_and_worst(self):
        self.assertEqual(check.p95(list(range(20, 0, -1))), 19)
        self.assertEqual(check.p95([1, 1, 1, 999]), 999)

    def test_cpu_is_delta_with_idle_excluded(self):
        self.cpu.return_value = 180, 300
        self.run_check.sample('baseline')
        self.assertEqual(self.run_check.samples[-1][3:], (20.0, 9216, 50000))

    def test_low_free_space_or_memory_stops_ramp(self):
        for free, space in ((2300, 50000), (8200, 8000)):
            self.run_check.next_sample = 0
            self.ram.return_value = 12288, free
            self.disk.return_value.free = space * check.MIB
            with self.assertRaisesRegex(RuntimeError, 'RAM or disk'):
                self.run_check.sample('test')

    def test_sustained_pressure(self):
        for i in range(1, 8):
            self.run_check.next_sample = 0
            self.cpu.return_value = (100 + 4*i, 200 + 100*i)
            self.run_check.sample('test')
        self.run_check.next_sample = 0
        self.cpu.return_value = 132, 1000
        with self.assertRaisesRegex(RuntimeError, 'sustained CPU'):
            self.run_check.sample('test')

    def test_stop_and_exit_between_samples(self):
        self.run_check.sample('test')
        self.run_check.stop.set()
        with self.assertRaisesRegex(RuntimeError, 'operator'):
            self.run_check.sample('test')
        self.run_check.stop.clear()
        proc = Mock()
        proc.poll.return_value = 1
        self.run_check.terms.append(proc)
        with self.assertRaisesRegex(RuntimeError, 'stopped unexpectedly'):
            self.run_check.sample('test')

    def test_worker_refuses_real_bridge(self):
        with patch('importlib.util.find_spec', return_value=object()):
            with self.assertRaisesRegex(RuntimeError, 'isolated'):
                check.workload()

    def test_messages_round_trip(self):
        for _ in range(3):
            p = Mock()
            p.poll.return_value = None
            p.stdout = io.StringIO('ready\n1.5\n')
            self.run_check.workers.append(p)
        self.assertEqual(self.run_check.receive('test'), ['ready'] * 3)
        self.assertEqual(self.run_check.receive('test'), ['1.5'] * 3)
