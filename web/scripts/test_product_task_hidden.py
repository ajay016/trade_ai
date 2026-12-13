import subprocess
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import product_task_hidden as launcher


class HiddenTaskTests(unittest.TestCase):
    def test_time_sensitive_windows_tasks_use_normal_scheduling(self):
        root = Path(__file__).resolve().parents[2]
        for name in ('web/scripts/product_host_recovery.ps1', 'web/scripts/product_fleet_task.ps1',
                     'web/scripts/product_reporting_task.ps1', 'deploy/phase2/install.ps1'):
            with self.subTest(script=name):
                source = (root / name).read_text(encoding='utf-8')
                self.assertIn('New-ScheduledTaskSettingsSet -Priority 4 ', source)
                if name.endswith('product_host_recovery.ps1'):
                    self.assertIn('$existing.Settings.Priority -eq 4', source)

    def test_fleet_reporting_uses_bound_host_not_arbitrary_terminal(self):
        with patch.object(Path,'read_text',return_value='{"mode":"fleet","owner":"owner","host":"local-pc"}'):
            args=launcher.command('reporting','ignored')
        self.assertEqual(args[2:],['product_fleet_reports','tick','--host','local-pc','--owner','owner'])
        self.assertNotIn('--terminal-path',args)
        with patch.object(Path,'read_text',return_value='{"mode":"fleet","owner":"owner","host":"bad host"}'):
            with self.assertRaises(ValueError):launcher.command('reporting','ignored')

    def test_recovery_check_is_scoped_to_one_host_and_owner(self):
        host='12345678-1234-5678-9234-567812345678'
        self.assertEqual(launcher.command('recovery',host,8)[2:],
            ['product_managed_host','--host',host,'--owner-id','8','--check'])
        with self.assertRaises(ValueError):launcher.command('recovery',host,0)

    def test_read_only_commands(self):
        args = launcher.command('fleet', 'local-pc')
        self.assertEqual(args[2:], ['product_fleet', 'tick', '--host', 'local-pc'])
        with patch.object(Path, 'read_text', return_value='{"account":"fixture","owner":"owner","terminal":"terminal.exe"}'):
            args = launcher.command('reporting', 'local-pc')
        self.assertEqual(args[2], 'product_reporting_tick')
        self.assertIn('fixture', args)

    def test_scheduled_task_owns_long_lived_host(self):
        host='12345678-1234-5678-9234-567812345678'
        self.assertEqual(launcher.command('host',host,8)[2:],
            ['product_managed_host','--host',host,'--owner-id','8','--scheduled'])

    def test_no_console_and_exit_status_preserved(self):
        with TemporaryDirectory() as folder, patch.object(launcher, '__file__', str(Path(folder)/'web/scripts/product_task_hidden.py')), patch.object(launcher.subprocess, 'run') as run:
            run.return_value.returncode = 7
            self.assertEqual(launcher.main(['fleet', '--host', 'local-pc']), 7)
        options = run.call_args.kwargs
        self.assertEqual(options['creationflags'], getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        self.assertEqual(options['stdin'], subprocess.DEVNULL)
        self.assertNotIn('shell', options)

    def test_only_known_tasks(self):
        with patch.object(launcher.subprocess, 'run') as run:
            with self.assertRaises(SystemExit):
                launcher.main(['trading'])
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
