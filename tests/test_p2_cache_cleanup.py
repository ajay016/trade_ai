import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from trading_app.p2.storage.cache_cleanup import clear, pending, MARKER
from trading_app.p2.storage.journal import Journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER, observation


class CacheCleanupTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.raw=Path(tmp.name)/'data/p2/raw/journal.jsonl'
        self.folder=self.raw.parent.parent/'reports/exit_comparison'
        self.folder.mkdir(parents=True)
        self.target=self.folder/'index.html';self.target.write_text('private derived content')

    def deny(self, path, *args, **kw):
        if path==self.target:
            error=PermissionError('untrusted text must not appear in logs');error.winerror=32
            raise error
        return self.unlink(path,*args,**kw)

    def test_cleanup_debt_survives_restart_and_logs_exact_file(self):
        self.unlink=Path.unlink
        with patch.object(Path,'unlink',lambda path,*a,**kw:self.deny(path,*a,**kw)),patch('trading_app.p2.storage.cache_cleanup.time.sleep'):
            self.assertFalse(clear(self.folder))
            self.assertEqual(pending(self.raw,retry=True),['exit_comparison'])
        self.assertTrue((self.folder/MARKER).exists())
        logs=list((self.raw.parent.parent/'logs').glob('errors-*.jsonl'))
        text=logs[0].read_text();self.assertNotIn('untrusted text',text)
        record=json.loads(text.splitlines()[0])
        self.assertEqual(record['affected_file'],'data/p2/reports/exit_comparison/index.html')
        self.assertEqual(record['windows_error_number'],32)
        self.assertEqual(pending(self.raw,retry=True),[])
        self.assertFalse(self.target.exists())

    def test_redaction_commits_even_when_derived_file_is_temporarily_locked(self):
        journal=Journal(self.raw,{CHAT:PROVIDER})
        journal.commit([observation()]);key=next(iter(journal.rows.values()))['key']
        self.target.write_text('private derived content')
        self.unlink=Path.unlink
        with patch.object(Path,'unlink',lambda path,*a,**kw:self.deny(path,*a,**kw)),patch('trading_app.p2.storage.cache_cleanup.time.sleep'):
            journal.redact([key])
            self.assertFalse(journal.rows)
            self.assertFalse(journal.failed)
            self.assertEqual(pending(self.raw),['exit_comparison'])
        restored=Journal(self.raw,{CHAT:PROVIDER})
        self.assertFalse(restored.rows)
        self.assertFalse(self.target.exists())

    def test_nonsharing_permission_failure_remains_visible(self):
        with patch.object(Path,'unlink',side_effect=PermissionError('denied')):
            with self.assertRaises(PermissionError):clear(self.folder)

    @skipUnless(os.name=='nt','Real Windows sharing test')
    def test_real_windows_open_handle_defers_then_removes_cache(self):
        import ctypes
        from ctypes import wintypes
        api=ctypes.WinDLL('kernel32',use_last_error=True)
        api.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,
                                 ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
        api.CreateFileW.restype=wintypes.HANDLE
        api.CloseHandle.argtypes=[wintypes.HANDLE];api.CloseHandle.restype=wintypes.BOOL
        handle=api.CreateFileW(str(self.target),0x80000000,0,None,3,0,None)
        self.assertNotEqual(handle,wintypes.HANDLE(-1).value)
        try:
            self.assertFalse(clear(self.folder))
            self.assertEqual(pending(self.raw),['exit_comparison'])
        finally:api.CloseHandle(handle)
        self.assertEqual(pending(self.raw,retry=True),[])
        self.assertFalse(self.target.exists())
