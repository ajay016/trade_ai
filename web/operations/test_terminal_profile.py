import os
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

from .terminal_process import remove_private_files
from .terminal_profile import profile_path


def make_profile(appdata, terminal):
    profile = profile_path(appdata, terminal.parent)
    profile.mkdir(parents=True)
    (profile / 'origin.txt').write_text(str(terminal.parent), encoding='utf-16')
    (profile / 'portable.txt').touch()
    cache = profile / 'liveupdate' / 'temp'
    cache.mkdir(parents=True)
    (cache / 'mt5clwide64.6230').write_bytes(b'update')
    (profile / 'config').mkdir()
    (profile / 'config' / 'servers.dat').write_bytes(b'directory')
    return profile


class TerminalProfileTests(TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.appdata = self.base / 'Roaming'
        self.enterContext(patch.dict(os.environ, APPDATA=str(self.appdata)))
        self.account = uuid4()
        self.terminal = self.base / 'terminals' / self.account.hex / 'terminal64.exe'
        self.terminal.parent.mkdir(parents=True)
        self.terminal.touch()
        self.root = self.base / 'runtime'
        self.profile = make_profile(self.appdata, self.terminal)
        self.marker = self.profile / 'origin.txt'

    def clean(self):
        remove_private_files(self.root, self.account, self.terminal)

    def test_known_windows_profile_id(self):
        # Independent reference from an actual Windows MT5 profile.
        self.assertEqual(profile_path(self.appdata, PureWindowsPath(r'C:\Program Files\MetaTrader 5')).name,
                         'D0E8209F77C8CF37AD8BF550E51FF075')

    def test_cleanup_is_exact_and_idempotent_even_with_a_copied_origin(self):
        peer = make_profile(self.appdata, self.terminal.parents[1] / uuid4().hex / 'terminal64.exe')
        base = make_profile(self.appdata, self.base / 'MT5 Base' / 'terminal64.exe')
        for name in ('Common', 'Community', 'F' * 32):
            other = self.profile.parent / name
            other.mkdir()
            (other / 'origin.txt').write_bytes(self.marker.read_bytes())
        self.clean()
        self.clean()
        self.assertFalse(self.terminal.parent.exists() or self.profile.exists())
        for path in (peer, base):
            self.assertEqual((path / 'config' / 'servers.dat').read_bytes(), b'directory')
        for name in ('Common', 'Community', 'F' * 32):
            self.assertTrue((self.profile.parent / name / 'origin.txt').is_file())

    def test_runtime_only_and_invalid_account_preserve_profiles(self):
        remove_private_files(self.root, self.account)
        with self.assertRaises(ValueError):
            remove_private_files(self.root, uuid4(), self.terminal)
        self.assertTrue(self.terminal.is_file() and self.marker.is_file())

    def test_disposable_paid_check_cleans_its_profile_even_on_failure(self):
        from scripts.check_paid_host_connection import test_terminals
        with patch('operations.provisioning_files.close_terminal_window') as close:
            with self.assertRaisesRegex(RuntimeError, 'check interrupted'):
                with test_terminals(self.base) as root:
                    terminal = root / 'a' / uuid4().hex / 'terminal64.exe'
                    terminal.parent.mkdir(parents=True)
                    terminal.touch()
                    profile = make_profile(self.appdata, terminal)
                    raise RuntimeError('check interrupted')
        close.assert_called_once_with(terminal)
        self.assertFalse(root.exists() or profile.exists())
        self.assertTrue(self.marker.is_file())

    def test_missing_installation_and_legacy_uuid_layout(self):
        old = self.base / 'accounts' / str(uuid4()) / str(self.account) / 'terminal64.exe'
        profile = make_profile(self.appdata, old)
        remove_private_files(self.root, self.account, old)
        self.assertFalse(profile.exists())
        self.assertTrue(self.marker.exists())

    def test_missing_corrupt_oversized_or_foreign_origin_fails_closed(self):
        for data in (None, b'bad', b'x' * 4097, str(self.base).encode('utf-16'),
                     (str(self.terminal.parent) + r'\..\peer').encode('utf-16')):
            with self.subTest(data_size=len(data) if data else 0):
                self.marker.unlink(missing_ok=True)
                if data is not None:
                    self.marker.write_bytes(data)
                with self.assertRaises(ValueError):
                    self.clean()
                self.assertTrue((self.profile / 'config' / 'servers.dat').is_file())

    def test_hard_linked_origin_rejected(self):
        os.link(self.marker, self.base / 'copy')
        with self.assertRaises(ValueError):
            self.clean()
        self.assertTrue(self.marker.is_file())

    def test_unsafe_roaming_location_does_not_authorize_removal(self):
        for root in ('relative', str(self.base / 'invalid' / '..' / 'Roaming')):
            with self.subTest(root=root), patch.dict(os.environ, APPDATA=root):
                with self.assertRaises(ValueError):
                    self.clean()
                self.assertTrue(self.marker.is_file())

    def test_failed_download_removal_can_resume_after_installation_is_gone(self):
        unlink = Path.unlink
        def blocked(path, *args, **kwargs):
            if path.name == 'mt5clwide64.6230':
                raise PermissionError('locked download')
            return unlink(path, *args, **kwargs)
        with patch.object(Path, 'unlink', blocked), self.assertRaises(PermissionError):
            self.clean()
        self.assertFalse(self.terminal.parent.exists())
        self.assertTrue(self.marker.is_file())
        self.clean()
        self.assertFalse(self.profile.exists())

    def test_interrupted_final_directory_removal(self):
        from shutil import rmtree
        rmtree(self.profile)
        self.profile.mkdir()
        self.clean()
        self.assertFalse(self.profile.exists())

    def test_redirected_parent_profile_and_nested_directory_are_never_followed(self):
        def redirect(original, link):
            if os.name == 'nt':
                import _winapi
                _winapi.CreateJunction(str(original), str(link))
            else:
                link.symlink_to(original, target_is_directory=True)

        for path in (self.profile.parent, self.profile, self.profile / 'liveupdate'):
            with self.subTest(folder=path.name):
                other = self.base / 'protected'
                path.rename(other)
                try:
                    redirect(other, path)
                    with self.assertRaises(ValueError):
                        self.clean()
                    self.assertTrue((self.profile / 'liveupdate' / 'temp' / 'mt5clwide64.6230').is_file())
                finally:
                    if path.is_junction():
                        path.rmdir()
                    elif path.is_symlink():
                        path.unlink()
                    other.rename(path)

    @skipUnless(os.name == 'nt', 'Windows file sharing semantics')
    def test_windows_lock_keeps_origin_until_retry(self):
        with (self.profile / 'config' / 'servers.dat').open('rb'), self.assertRaises(PermissionError):
            self.clean()
        self.assertTrue(self.marker.is_file())
        self.clean()
        self.assertFalse(self.profile.exists())
