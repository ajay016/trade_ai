"""Checks for the isolated tool. No broker, website or running service needed."""
import io
import hashlib
import os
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
        self.assertEqual(self.run_check.samples[-1][3:], (20.0, 9216, 50000, 0, 0, 20.0))

    def test_process_deltas_share_host_denominator(self):
        self.assertEqual(check.cpu_shares((40, 100, 12, 18), (60, 300, 22, 138)),
                         (90.0, 5.0, 60.0, 25.0))
        self.assertIsNone(check.cpu_shares((0, 1, 2, 3), (0, 1, 2, 3)))

    def test_low_free_space_or_memory_stops_ramp(self):
        for free, space in ((2300, 50000), (8200, 8000)):
            self.run_check.next_sample = 0
            self.cpu.return_value = (100, self.run_check.previous[1]+100)
            self.ram.return_value = 12288, free
            self.disk.return_value.free = space * check.MIB
            with self.assertRaisesRegex(check.BudgetStop, 'RAM or disk'):
                self.run_check.sample('test')

    def test_sustained_pressure(self):
        for i in range(1, 8):
            self.run_check.next_sample = 0
            self.cpu.return_value = (100 + 4*i, 200 + 100*i)
            self.run_check.sample('test')
        self.run_check.next_sample = 0
        self.cpu.return_value = 132, 1000
        with self.assertRaisesRegex(check.BudgetStop, 'Sustained CPU'):
            self.run_check.sample('test')

    def exercise_cutoff(self, error=None):
        base = self.area / 'base'
        base.mkdir()
        exe = base / 'terminal64.exe'
        exe.write_bytes(b'fixture')
        (base / 'terminal.sha256').write_text(hashlib.sha256(exe.read_bytes()).hexdigest())
        self.enterContext(patch.dict(os.environ, COMPUTERNAME='fixture'))
        self.enterContext(patch.object(check, 'HERE', self.area))
        self.enterContext(patch.object(check, 'TEMPLATE', exe))
        self.enterContext(patch.object(self.run_check, 'wait'))
        self.enterContext(patch.object(self.run_check, 'stage', side_effect=check.BudgetStop('CPU limit')))
        self.enterContext(patch.object(self.run_check, 'close', side_effect=error))
        self.disk.return_value.total = 100000 * check.MIB
        self.run_check.run()

    def test_cutoff_records_reason_after_cleanup(self):
        with self.assertRaisesRegex(check.BudgetStop, 'CPU limit'):
            self.exercise_cutoff()
        self.run_check.close.assert_called_once_with()
        self.assertFalse(self.run_check.root.exists())
        report = (self.area / 'summary.txt').read_text()
        self.assertIn('CPU limit', report)
        self.assertIn('profiles and folders removed', report)

    def test_cleanup_error_must_not_report_success(self):
        with self.assertRaisesRegex(OSError, 'locked'):
            self.exercise_cutoff(OSError('locked'))
        self.assertNotIn('profiles and folders removed', (self.area / 'summary.txt').read_text())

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
        self.enterContext(patch.object(check, 'process_time', return_value=0))
        for _ in range(3):
            p = Mock()
            p.poll.return_value = None
            p.stdout = io.StringIO('ready\n1.5\n')
            self.run_check.workers.append(p)
        self.assertEqual(self.run_check.receive('test'), ['ready'] * 3)
        self.assertEqual(self.run_check.receive('test'), ['1.5'] * 3)
