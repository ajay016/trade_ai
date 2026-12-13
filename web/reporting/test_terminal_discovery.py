"""Discovery must never launch or log into a terminal, even with a missing or ambiguous match."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

from . import mt5_source


class TerminalDiscoveryTests(TestCase):
    def check(self, paths, complete=True):
        with patch.object(mt5_source, 'os', wraps=os) as windows, \
                patch.object(mt5_source, 'terminal_paths', return_value=(paths, complete)), \
                patch('subprocess.run', side_effect=AssertionError('Unexpected external process')):
            windows.name = 'nt'
            return mt5_source.running_terminal(Path('assigned/terminal64.exe'))

    def test_only_the_assigned_executable_counts(self):
        self.assertTrue(self.check(['other/terminal64.exe', 'assigned/terminal64.exe']))
        self.assertFalse(self.check(['assigned-copy/terminal64.exe', 'assigned/terminal.exe']))
        self.assertFalse(self.check([]))

    def test_partial_list_can_only_prove_presence(self):
        self.assertTrue(self.check(['assigned/terminal64.exe'], complete=False))
        with self.assertRaisesRegex(mt5_source.CaptureError, 'TERMINAL_CHECK_FAILED'):
            self.check(['other/terminal64.exe'], complete=False)

    @skipUnless(os.name == 'nt', 'Windows image lookup')
    def test_native_lookup_without_shell_or_mt5_session(self):
        with TemporaryDirectory() as folder, patch('subprocess.run', side_effect=AssertionError):
            paths, complete = mt5_source.terminal_paths()
            self.assertTrue(all(Path(image).name.lower() == 'terminal64.exe' for image in paths))
            if complete:
                self.assertFalse(mt5_source.running_terminal(Path(folder) / 'terminal64.exe'))

    def test_remote_inventory_excludes_unassigned_and_incomplete_images(self):
        from operations import remote_agent
        account = uuid4()
        with TemporaryDirectory() as folder, patch('subprocess.run', side_effect=AssertionError):
            root = Path(folder).resolve()
            assigned = root / 'terminals' / account.hex / 'terminal64.exe'
            template = root / 'broker' / 'terminal64.exe'
            with patch.object(remote_agent, 'TERMINALS', root / 'terminals'), \
                    patch.object(mt5_source, 'terminal_paths') as lookup:
                lookup.return_value = ([str(assigned), str(assigned), str(template)], True)
                self.assertEqual(remote_agent.health_snapshot(template)['open_accounts'], [str(account)])
                lookup.return_value = ([str(assigned)], False)
                self.assertIsNone(remote_agent.health_snapshot(template)['open_accounts'])
                lookup.side_effect = mt5_source.CaptureError('TERMINAL_CHECK_FAILED')
                self.assertIsNone(remote_agent.health_snapshot(template)['open_accounts'])
