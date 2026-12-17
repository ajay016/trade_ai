"""Managed startup and hidden window regressions. No broker or accounts are used."""
from datetime import datetime, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

from . import mt5_components as support, terminal_desktop, terminal_update_recovery as recovery
from .provisioning_files import close_terminal_window
from .test_terminal_profile import make_profile


class ManagedStartTests(TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.appdata = self.base / 'roaming'
        self.enterContext(patch.dict(os.environ, APPDATA=str(self.appdata)))
        self.path = self.base / 'terminals' / uuid4().hex / 'terminal64.exe'
        self.path.parent.mkdir(parents=True)
        self.path.touch()
        self.profile = make_profile(self.appdata, self.path)
        self.updater = self.profile / 'liveupdate' / 'terminal64.exe'
        self.updater.touch()
        self.saved = self.profile / 'liveupdate.interrupted'
        self.now = datetime(2026,12,17,5,10)
        self.log = self.path.parent / 'logs' / '20261217.log'
        self.log.parent.mkdir()
        self.cfg = self.path.parent / ('signaldesk-' + uuid4().hex + '.ini')
        self.failed = f'XX\t2\t05:05:37.851\tLiveUpdate\tfailed to create copy {self.path} -> {self.updater} [32]'
        self.launch = (f'XY\t0\t05:05:38.032\tLiveUpdate\tstart "{self.updater}" /update '
                       f'/path:"{self.path.parent}" /portable /config:"{self.cfg.name}"')
        self.write(self.failed, self.launch)
        self.enterContext(patch.object(terminal_desktop, 'name_for', return_value='managed'))
        self.scan = self.enterContext(patch('reporting.mt5_source.terminal_paths', return_value=([str(self.updater)],True)))
        self.stop = self.enterContext(patch.object(recovery, '_stop_stale_updaters'))

    def write(self, *rows):
        self.log.write_text('\n'.join(rows), encoding='utf-16')

    def first_handoff(self):
        return [
            f'EO\t0\t05:04:37.724\tStartup\tsuccessfully initialized from start config "{self.cfg}"',
            self.launch.replace('05:05:38.032', '05:04:37.996'),
            'IR\t0\t05:04:38.727\tTerminal\texit with code 0',
            'RS\t0\t05:04:38.751\tTerminal\tstopped with 0',
            'NK\t0\t05:04:38.862\tTerminal\tshutdown with 0',
        ]

    def test_first_stalled_handoff_requires_process_start_time_and_keeps_cache(self):
        self.write(*self.first_handoff())
        self.scan.side_effect = [([str(self.updater)], True), ([], True)]
        recovery.guard_managed_start(self.path, now=self.now)
        self.stop.assert_called_once_with(self.path, self.updater, started=datetime(2026,12,17,5,4,37,996000))
        self.assertTrue((self.saved / 'terminal64.exe').is_file())

    def support_files(self):
        folder = self.base / 'bundle'
        folder.mkdir()
        self.enterContext(patch.object(support, 'BUNDLE', folder))
        files = {}
        for name in support.PRODUCTS:
            data = name.encode()
            (folder / name).write_bytes(data)
            files[name] = sha256(data).hexdigest()
        (folder / support.MANIFEST).write_text(json.dumps(
            dict(terminal='a'*64, build=6201, files=files)), encoding='ascii')

    def test_repeated_stall_only_after_matching_editor_and_tester_download(self):
        self.support_files()
        self.saved.mkdir()
        rows = [f"AA\t0\t05:03:44.214\tLiveUpdate\t'{self.updater.parent / name}.6201' saved"
                for name in ('mt5clwide64', 'mt5clwtst64')]
        for bad in ([], rows[:1], [rows[0], rows[1].replace('6201', '6500')],
                    [*rows, rows[0].replace('mt5clwide64', 'mt5clw64')],
                    [rows[0].replace('liveupdate', 'other'), rows[1]]):
            self.write(*bad, *self.first_handoff())
            self.blocked()
        self.stop.assert_not_called()
        self.write(*rows, *self.first_handoff())
        self.scan.side_effect = [([str(self.updater)], True), ([], True)]
        recovery.guard_managed_start(self.path, now=self.now)
        self.stop.assert_called_once()
        self.assertTrue(self.saved.exists())
        self.assertTrue((self.profile / 'liveupdate.reviewed' / 'terminal64.exe').exists())
        for name in support.PRODUCTS:
            self.assertEqual((self.path.parent / name).read_bytes(), name.encode())

    def complete_download(self):
        self.support_files()
        support.plan_for(self.path).install(self.path)
        self.saved.mkdir()
        (self.profile / 'liveupdate.reviewed').mkdir()
        rows = ['MH\t0\t04:50:40.784\tLiveUpdate\tdownloaded successfully']
        for i, program in enumerate(('mt5clw64', 'mt5clwide64')):
            payload = self.updater.parent / f'{program}.6410'
            payload.write_bytes(b'download')
            rows.append(f"JS\t0\t04:50:40.79{i}\tLiveUpdate\t'{payload}' saved")
        return rows

    def test_full_download_stalled_after_previous_companion_repairs(self):
        self.write(*self.complete_download(), *self.first_handoff())
        self.scan.side_effect = [([str(self.updater)], True), ([], True)]
        recovery.guard_managed_start(self.path, now=self.now)
        self.stop.assert_called_once_with(self.path, self.updater, started=datetime(2026,12,17,5,4,37,996000))
        self.assertTrue((self.profile/'liveupdate.stalled.6410'/'mt5clw64.6410').is_file())
        for name in ('liveupdate.interrupted','liveupdate.reviewed'):
            self.assertTrue((self.profile/name).is_dir())
        self.assertTrue(self.path.exists())

    def test_no_repeat_or_partial_full_download_recovery(self):
        rows = self.complete_download()
        for bad in (rows[:2], rows[1:], [*rows[:2], rows[-1].replace('6410', '6400')],
                    [*rows[:2],rows[-1].replace('liveupdate','peer')],
                    [*rows, 'FR\t0\t05:02:12.000\tTerminal\tlaunched with other.ini']):
            self.write(*bad, *self.first_handoff())
            self.blocked()
        self.write(*rows, *self.first_handoff())
        (self.profile/'liveupdate.stalled.6410').mkdir()
        self.blocked()
        self.stop.assert_not_called()

    def test_permission_restart_defers_complete_download_only_before_launch(self):
        self.write(*self.complete_download())
        self.scan.return_value = ([], True)
        recovery.guard_managed_start(self.path, now=self.now)
        self.assertTrue(self.updater.exists())
        self.scan.side_effect = [([], True), ([str(self.updater)], True)]
        with self.assertRaisesRegex(ValueError, 'PORTABLE_START_NOT_CONFIRMED'):
            recovery.guard_managed_start(self.path, now=self.now, permission_restart=True)
        self.assertTrue(self.updater.exists())
        self.scan.side_effect = None
        recovery.guard_managed_start(self.path, now=self.now, permission_restart=True)
        self.assertFalse(self.updater.parent.exists())
        self.assertEqual((self.profile/'liveupdate.deferred.6410'/'mt5clw64.6410').read_bytes(),b'download')
        self.stop.assert_not_called()

    def test_permission_restart_never_moves_another_installations_cache(self):
        self.write(*self.complete_download())
        self.scan.return_value = ([], True)
        (self.profile/'origin.txt').write_text('another installation',encoding='utf-16')
        with self.assertRaisesRegex(ValueError, 'PORTABLE_START_NOT_CONFIRMED'):
            recovery.guard_managed_start(self.path, now=self.now, permission_restart=True)
        self.assertTrue(self.updater.exists())
        self.stop.assert_not_called()

    def test_repair_stopped_only_and_leave_other_accounts_alone(self):
        self.support_files()
        self.scan.return_value = ([str(self.path)], True)
        self.blocked()
        self.assertFalse(any((self.path.parent / name).exists() for name in support.PRODUCTS))
        self.scan.return_value = ([str(self.base / 'other' / 'terminal64.exe')], True)
        recovery.guard_managed_start(self.path, now=self.now)
        self.assertFalse(support.plan_for(self.path).missing)
        self.stop.assert_not_called()

    def test_newer_signed_component_survives_and_untrusted_one_blocks(self):
        self.support_files()
        target = self.path.parent / 'MetaEditor64.exe'
        target.write_bytes(b'later')
        with patch.object(support, '_build', side_effect=ValueError('untrusted')):
            with self.assertRaisesRegex(ValueError, 'untrusted'):
                support.plan_for(self.path)
        with patch.object(support, '_build', return_value=6100):
            with self.assertRaisesRegex(ValueError, 'TERMINAL_BUILD_CHANGED'):
                support.plan_for(self.path)
        with patch.object(support, '_build', return_value=6300):
            support.plan_for(self.path).install(self.path)
        self.assertEqual(target.read_bytes(), b'later')
        self.assertTrue((self.path.parent / 'metatester64.exe').exists())

    def test_no_replacement_if_file_appears_and_no_partial_copy_on_digest_change(self):
        self.support_files()
        plan = support.plan_for(self.path)
        name = plan.missing[0][0]
        target = self.path.parent / name
        target.write_bytes(b'created elsewhere')
        with self.assertRaises(FileExistsError):
            plan.install(self.path)
        self.assertEqual(target.read_bytes(), b'created elsewhere')
        target.unlink()
        (support.BUNDLE / name).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'INVALID_TERMINAL_FILE'):
            plan.install(self.path)
        self.assertFalse(target.exists())
        self.assertEqual(list(self.path.parent.glob('tmp*')), [])

    def test_no_single_handoff_repair_without_matching_complete_clean_shutdown(self):
        rows = self.first_handoff()
        for bad in (rows[1:], rows[:-1], rows + ['later activity'], rows[:2] + rows[:1] + rows[2:],
                    [rows[0].replace(self.cfg.name,'other.ini'), *rows[1:]],
                    [rows[0], rows[1].replace('LiveUpdate','Network'), *rows[2:]],
                    [*rows[:2], rows[2].replace('code 0','code 1'), *rows[3:]],
                    [*rows[:-1], rows[-1].replace('05:04','05:06')],
                    [*rows[:-1], rows[-1].replace('05:04:38','05:04:37')]):
            with self.subTest(bad=bad):
                self.write(*bad)
                self.blocked()
        self.write(*rows)
        self.now -= timedelta(minutes=1)
        self.blocked()
        self.now += timedelta(minutes=1)
        self.cfg.touch()
        self.blocked()
        self.stop.assert_not_called()

    def blocked(self):
        with self.assertRaisesRegex(ValueError, 'PORTABLE_START_NOT_CONFIRMED'):
            recovery.guard_managed_start(self.path, now=self.now)
        self.assertTrue(self.updater.exists())

    def test_failed_copy_exact_image_only_and_cache_preserved(self):
        other = str(self.base/'peer'/'terminal64.exe')
        self.scan.side_effect = [([str(self.updater)]*48+[other],True), ([other],True)]
        recovery.guard_managed_start(self.path, now=self.now)
        self.stop.assert_called_once_with(self.path, self.updater)
        self.assertTrue((self.saved / 'terminal64.exe').exists())
        self.assertTrue((self.profile/'config'/'servers.dat').exists())
        self.assertTrue(self.path.exists())

    def test_peer_or_no_updater_allows_normal_launch(self):
        self.scan.return_value = ([str(self.base/'peer'/'terminal64.exe')], True)
        recovery.guard_managed_start(self.path, now=self.now)
        self.stop.assert_not_called()

    def test_no_parallel_launch_and_no_recycle_without_evidence(self):
        for rows in [(self.launch,), (self.failed.replace('[32]','[5]'),self.launch),
                     (self.failed,self.launch.replace(str(self.path.parent), 'other')),
                     (self.failed,self.launch,'Network authorized on test'),
                     (self.failed,self.launch,'Terminal launched with other.ini'),
                     (self.failed,self.launch.replace(self.cfg.name,'other.ini')),
                     (self.failed,self.launch.replace('05:05:38','05:09:00'))]:
            self.write(*rows)
            self.blocked()
        self.write(self.failed,self.launch)
        self.cfg.touch()
        self.blocked()
        self.cfg.unlink()
        self.now -= timedelta(minutes=3)
        self.blocked()
        self.now += timedelta(minutes=3)
        (self.profile/'origin.txt').write_text('another installation',encoding='utf-16')
        self.blocked()
        self.stop.assert_not_called()

    def test_unknown_or_active_process_and_previous_backup_block_repair(self):
        for scan in [([], False), ([str(self.path),str(self.updater)], True)]:
            self.scan.return_value = scan
            self.blocked()
        self.scan.return_value = ([str(self.updater)], True)
        self.saved.mkdir()
        self.blocked()
        self.stop.assert_not_called()

    def test_recheck_after_cleanup_and_failed_cleanup_preserve_cache(self):
        self.blocked()
        self.stop.assert_called_once()
        self.stop.side_effect = subprocess.TimeoutExpired('fixture', 1)
        self.blocked()

    def test_both_managed_launches_fenced_before_creating_process(self):
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[2]/'src'), *sys.path]):
            from . import enrollment_probe, trading_terminal_probe
        with patch.object(terminal_desktop, '_launch') as launch:
            with self.assertRaisesRegex(ValueError, 'PORTABLE_START_NOT_CONFIRMED'):
                enrollment_probe.start_terminal(self.path, {'config':self.cfg.name})
            with self.assertRaisesRegex(ValueError, 'PORTABLE_START_NOT_CONFIRMED'):
                trading_terminal_probe.start_terminal(self.path, True, self.cfg)
            launch.assert_not_called()


@skipUnless(os.name == 'nt', 'Windows process and window APIs')
class WindowsProcessTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(terminal_desktop, 'ROOT', self.root))

    def child(self, image, code):
        image.parent.mkdir(exist_ok=True, parents=True)
        base = Path(sys._base_executable)
        if not image.exists():
            shutil.copyfile(base, image)
        proc = subprocess.Popen([str(image), '-S', '-c', code], stdout=subprocess.PIPE, text=True,
                                env={**os.environ,'PYTHONHOME':str(base.parent),
                                     'PATH':str(base.parent)+os.pathsep+os.environ['PATH']},
                                creationflags=subprocess.CREATE_NO_WINDOW)
        self.addCleanup(proc.stdout.close)
        self.addCleanup(proc.wait, 5)
        self.addCleanup(proc.terminate)
        self.assertEqual(proc.stdout.readline().strip(), 'ready')
        return proc

    def test_recent_process_and_other_path_protected_during_batch_recovery(self):
        main = self.root / uuid4().hex / 'terminal64.exe'
        updater = self.root / 'liveupdate' / 'terminal64.exe'
        code = "import time; print('ready',flush=True); time.sleep(30)"
        peer = self.child(self.root/'other'/'terminal64.exe',code)
        stale = [self.child(updater,code) for _ in range(2)]
        with self.assertRaises(subprocess.CalledProcessError) as error:
            recovery._stop_stale_updaters(main, updater)
        self.assertEqual(error.exception.returncode, 3)
        self.assertTrue(all(p.poll() is None for p in stale))
        with patch.object(recovery, '_STOP_STALE_UPDATERS',
                          recovery._STOP_STALE_UPDATERS.replace('AddMinutes(-3)','AddMinutes(0)')):
            recovery._stop_stale_updaters(main, updater)
        self.assertTrue(all(p.poll() is not None for p in stale))
        self.assertIsNone(peer.poll())

    def test_single_recovery_checks_process_start_and_excludes_duplicates_and_other_images(self):
        main = self.root / uuid4().hex / 'terminal64.exe'
        updater = self.root / 'liveupdate' / 'terminal64.exe'
        code = "import time; print('ready',flush=True); time.sleep(45)"
        peer = self.child(self.root/'other'/'terminal64.exe',code)
        started = datetime.now()
        first = self.child(updater,code)
        with patch.object(recovery, '_STOP_STALE_UPDATERS',
                          recovery._STOP_STALE_UPDATERS.replace('AddMinutes(-3)','AddMinutes(0)')):
            with self.assertRaises(subprocess.CalledProcessError) as error:
                recovery._stop_stale_updaters(main, updater, started=started-timedelta(minutes=8))
            self.assertEqual(error.exception.returncode, 6)
            second = self.child(updater,code)
            with self.assertRaises(subprocess.CalledProcessError) as error:
                recovery._stop_stale_updaters(main, updater, started=started)
            self.assertEqual(error.exception.returncode, 6)
            self.assertIsNone(first.poll())
            self.assertIsNone(second.poll())
            second.terminate()
            second.wait(5)
            recovery._stop_stale_updaters(main, updater, started=started)
        self.assertIsNotNone(first.poll())
        self.assertIsNone(peer.poll())

    def test_hidden_legacy_window_gets_graceful_close(self):
        # A real, deliberately hidden test window on the default desktop.
        code = """
import ctypes as c
from ctypes import wintypes as w
u=c.windll.user32
u.DefWindowProcW.restype=c.c_ssize_t
u.DefWindowProcW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
callback=c.WINFUNCTYPE(c.c_ssize_t,w.HWND,w.UINT,w.WPARAM,w.LPARAM)
@callback
def proc(hwnd,msg,wp,lp):
    if msg==16:
        u.PostQuitMessage(0)
        return 0
    return u.DefWindowProcW(hwnd,msg,wp,lp)
class Window(c.Structure):
    _fields_=[('style',w.UINT),('proc',callback),('extra',w.INT),('win',w.INT),
        ('module',w.HANDLE),('icon',w.HANDLE),('cursor',w.HANDLE),('bg',w.HANDLE),
        ('menu',w.LPCWSTR),('name',w.LPCWSTR)]
name='MetaQuotes::MetaTrader::5.00'
wc=Window(proc=proc,name=name)
assert u.RegisterClassW(c.byref(wc))
assert u.CreateWindowExW(0,name,'fixture',0,0,0,1,1,0,0,0,None)
print('ready',flush=True)
msg=w.MSG()
while u.GetMessageW(c.byref(msg),0,0,0)>0:
    u.DispatchMessageW(c.byref(msg))
"""
        terminal = self.root / uuid4().hex / 'terminal64.exe'
        other = self.child(self.root / uuid4().hex / 'terminal64.exe', code)
        owned = self.child(terminal, code)
        self.assertIsNone(terminal_desktop.join(terminal))
        close_terminal_window(terminal)
        self.assertEqual(owned.wait(2), 0)
        self.assertIsNone(other.poll())
