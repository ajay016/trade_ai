"""File-lock faults must not corrupt a ledger or kill a session on a brief lock."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from trading_app.p2.storage.journal import atomic_json


@skipUnless(os.name == 'nt', 'Windows sharing behavior')
class AtomicReplaceTests(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name)/'status.json'
        atomic_json(self.path, {'old': True})

    def test_transient_permission_error_retries_same_durable_file(self):
        replace = os.replace; calls = []
        def replace_after_reader_leaves(source, target):
            calls.append((source, target))
            if len(calls) <= 2:
                self.assertEqual(json.loads(target.read_text()), {'old': True})
                self.assertEqual(json.loads(source.read_text()), {'new': True})
                raise PermissionError(13, 'synthetic sharing denial')
            return replace(source, target)
        with patch('trading_app.p2.storage.journal.os.replace', side_effect=replace_after_reader_leaves), \
             patch('trading_app.p2.storage.journal.time.sleep') as sleep:
            atomic_json(self.path, {'new': True})
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(json.loads(self.path.read_text()), {'new': True})
        self.assertFalse(self.path.with_suffix('.json.tmp').exists())

    def test_permanent_denial_is_bounded_and_preserves_old_committed_file(self):
        with patch('trading_app.p2.storage.journal.os.replace', side_effect=PermissionError(13, 'denied')) as replace, \
             patch('trading_app.p2.storage.journal.time.sleep') as sleep:
            with self.assertRaises(PermissionError): atomic_json(self.path, {'new': True})
        self.assertEqual(replace.call_count, 8)
        self.assertLess(sum(c.args[0] for c in sleep.call_args_list), 1)
        self.assertEqual(json.loads(self.path.read_text()), {'old': True})

    def test_other_disk_error_is_not_retried(self):
        with patch('trading_app.p2.storage.journal.os.replace', side_effect=OSError(28, 'disk full')) as replace, \
             patch('trading_app.p2.storage.journal.time.sleep') as sleep:
            with self.assertRaises(OSError): atomic_json(self.path, {'new': True})
        self.assertEqual(replace.call_count, 1)
        sleep.assert_not_called()
        self.assertEqual(json.loads(self.path.read_text()), {'old': True})

    def test_real_windows_reader_without_delete_sharing_releases_during_retry(self):
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                      ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.CloseHandle.restype = wintypes.BOOL
        # Share read/write but NOT delete: mirrors a reader that blocks replacement.
        handle = kernel.CreateFileW(str(self.path), 0x80000000, 3, None, 3, 0x80, None)
        self.assertNotEqual(handle, ctypes.c_void_p(-1).value)
        released = False
        def release(_):
            nonlocal released
            self.assertEqual(json.loads(self.path.read_text()), {'old': True})
            self.assertTrue(kernel.CloseHandle(handle))
            released = True
        try:
            with patch('trading_app.p2.storage.journal.time.sleep', side_effect=release) as sleep:
                atomic_json(self.path, {'new': True})
            sleep.assert_called_once()
            self.assertEqual(json.loads(self.path.read_text()), {'new': True})
        finally:
            if not released: kernel.CloseHandle(handle)
