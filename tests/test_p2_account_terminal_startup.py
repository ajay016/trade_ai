"""First-run permission restart and cold activation retain protected login setup."""
from contextlib import contextmanager, nullcontext
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'web'))
from operations import trading_terminal_probe as probe
from operations.enrollment_probe import deferred_startup_update


class TerminalStartupTests(TestCase):
    def test_verified_update_still_requires_account_and_exposure_inspection(self):
        for mode in ('demo','live'):
            with self.subTest(mode=mode), TemporaryDirectory() as folder:
                path=Path(folder)/'terminal64.exe'
                job=dict(terminal_path=str(path),existing_observer=False,sha256='pin',
                         workspace=folder,environment=mode,recovery=True,update_reference='template')
                broker=Mock()
                with patch.object(probe,'verify_managed_release') as verify, \
                     patch.object(probe,'terminal_session_lock',return_value=nullcontext()), \
                     patch.object(probe,'inspect',side_effect=ValueError('ACCOUNT_TERMINAL_IDENTITY_MISMATCH')):
                    with self.assertRaisesRegex(ValueError,'ACCOUNT_TERMINAL_IDENTITY_MISMATCH'):
                        probe.prepare_terminal(job,broker,lambda p:True)
                verify.assert_called_once_with(path,'pin','template')
                broker.order_send.assert_not_called()

    def test_cold_recovery_runs_real_handoff_wait_and_keeps_config_until_inspection(self):
        # Exercise prepare_terminal AND wait_config: mocking both startup waits
        # concealed the PID-only precheck that killed actual update recovery.
        for mode in ('demo', 'live'):
            for successor in (True, False):
                with self.subTest(mode=mode, successor=successor), TemporaryDirectory() as folder:
                    root=Path(folder);path=root/'terminal64.exe';(root/'logs').mkdir()
                    log=root/'logs'/'20261117.log';cfg=root/('signaldesk-'+'b'*32+'.ini')
                    clock=[0.0];native=Mock();close=Mock()
                    job=dict(terminal_path=str(path),existing_observer=False,sha256='fixture',workspace=folder,
                        protected_secret='',account='a',host='h',version='v',server='Fixture',environment=mode,recovery=True)
                    @contextmanager
                    def secured(*args):
                        cfg.write_text('synthetic encrypted-config substitute')
                        try:yield cfg
                        finally:cfg.unlink()
                    def write():
                        rows=[f'Startup successfully initialized from start config "{cfg}"',
                              f'LiveUpdate start /update /path:"{root}" /config:"{cfg.name}"']
                        if successor and clock[0]>=24:rows.append(f'Terminal launched with {cfg}')
                        log.write_text('\n'.join(rows),encoding='utf-16')
                    def sleep(seconds):
                        self.assertTrue(cfg.exists())
                        clock[0]+=seconds;write()
                    def inspect(*args,**kwargs):
                        self.assertTrue(cfg.exists());self.assertGreaterEqual(clock[0],24)
                        self.assertEqual(kwargs['startup_credentials']['login'],'123')
                        return Bag(trade_allowed=True,tradeapi_disabled=False),True
                    process=Mock();process.poll.return_value=0
                    start=Mock(return_value=process);write()
                    with patch.object(probe,'verify_launch_file') as verify, \
                         patch.object(probe,'terminal_session_lock',return_value=nullcontext()), \
                         patch.object(probe,'unseal',return_value={'login':'123','password':'synthetic'}), \
                         patch('operations.terminal_start_file.login_config',side_effect=secured), \
                         patch.object(probe,'deferred_startup_update',return_value=nullcontext()), \
                         patch.object(probe,'inspect',side_effect=inspect) as inspection, \
                         patch('operations.enrollment_probe.time.monotonic',side_effect=lambda:clock[0]), \
                         patch('operations.enrollment_probe.time.sleep',side_effect=sleep):
                        if successor:
                            self.assertEqual(probe.prepare_terminal(job,native,lambda p:False,close=close,start=start),
                                             'ACCOUNT_TERMINAL_TRADING_READY')
                            inspection.assert_called_once();self.assertEqual(verify.call_count,2)
                        else:
                            with self.assertRaisesRegex(ValueError,'PORTABLE_START_NOT_CONFIRMED'):
                                probe.prepare_terminal(job,native,lambda p:False,close=close,start=start)
                            inspection.assert_not_called();self.assertLess(clock[0],46)
                    self.assertFalse(cfg.exists());start.assert_called_once();close.assert_not_called()
                    native.order_send.assert_not_called()

    def test_midnight_journal_recovery_uses_bound_cold_start_once_without_orders(self):
        from datetime import datetime
        from operations.terminal_update_recovery import recover_expired_update_launch
        for mode in ('demo','live'):
            with self.subTest(mode=mode), TemporaryDirectory() as folder:
                path=Path(folder)/'terminal64.exe';logs=path.parent/'logs';logs.mkdir()
                cfg=path.parent/('signaldesk-'+'a'*32+'.ini')
                (logs/'20261111.log').write_text(
                    f'X\t0\t23:59:50.000\tLiveUpdate\tstart /update /path:"{path.parent}" /config:"{cfg.name}"',encoding='utf-16')
                (logs/'20261112.log').write_text(
                    f'X\t2\t00:00:10.000\tTerminal\tcannot load config "{cfg}" at start',encoding='utf-16')
                job=dict(terminal_path=str(path),existing_observer=False,sha256='fixture',workspace=folder,
                    protected_secret='',account='a',host='h',version='v',server='Fixture',environment=mode,recovery=True)
                start=Mock();mt5=Mock();close=Mock();recycle=Mock()
                def recover(terminal,workspace):
                    return recover_expired_update_launch(terminal,workspace,
                        now=datetime(2026,11,12,0,1),recycle=recycle)
                @contextmanager
                def secured(*args):yield path.parent/'encrypted.ini'
                with patch.object(probe,'verify_launch_file'),patch.object(probe,'terminal_session_lock',return_value=nullcontext()), \
                     patch.object(probe,'unseal',return_value={'login':'123','password':'synthetic'}), \
                     patch('operations.terminal_start_file.login_config',side_effect=secured), \
                     patch.object(probe,'deferred_startup_update',return_value=nullcontext()), \
                     patch.object(probe,'await_start'),patch.object(probe,'wait_config'), \
                     patch('operations.terminal_update_recovery.recover_expired_update_launch',side_effect=recover), \
                     patch.object(probe,'inspect',side_effect=[ValueError('ACCOUNT_TERMINAL_IPC_UNAVAILABLE'),
                         (Bag(trade_allowed=True,tradeapi_disabled=False),True),ValueError('ACCOUNT_TERMINAL_IPC_UNAVAILABLE')]):
                    self.assertEqual(probe.prepare_terminal(job,mt5,lambda p:True,close=close,start=start),
                        'ACCOUNT_TERMINAL_TRADING_READY')
                    with self.assertRaisesRegex(ValueError,'ACCOUNT_TERMINAL_IPC_UNAVAILABLE'):
                        probe.prepare_terminal(job,mt5,lambda p:True,close=close,start=start)
                recycle.assert_called_once_with(path);start.assert_called_once();close.assert_not_called()
                mt5.order_send.assert_not_called()
                self.assertEqual(list((path.parent/'MQL5/Profiles/Charts'/start.call_args.args[3]).iterdir()),[])

    def test_update_recycle_never_handles_identity_errors_observers_or_normal_activation(self):
        cases=[(False,False,'ACCOUNT_TERMINAL_IPC_UNAVAILABLE'),
               (True,True,'ACCOUNT_TERMINAL_IPC_UNAVAILABLE'),
               (True,False,'ACCOUNT_TERMINAL_IDENTITY_MISMATCH')]
        for recovery,observer,code in cases:
            with self.subTest(recovery=recovery,observer=observer,code=code), TemporaryDirectory() as folder:
                path=Path(folder)/'terminal64.exe'
                job=dict(terminal_path=str(path),existing_observer=observer,sha256='fixture',workspace=folder,recovery=recovery)
                with patch.object(probe,'verify_launch_file'),patch.object(probe,'terminal_session_lock',return_value=nullcontext()), \
                     patch.object(probe,'inspect',side_effect=ValueError(code)), \
                     patch('operations.terminal_update_recovery.recover_expired_update_launch') as recycle:
                    with self.assertRaisesRegex(ValueError,code):probe.prepare_terminal(job,Mock(),lambda p:True)
                    recycle.assert_not_called()

    def test_failed_update_recovery_cold_launch_preserves_exposure_and_checks_identity(self):
        for mode in ('demo','live'):
            with self.subTest(mode=mode), TemporaryDirectory() as folder:
                path=Path(folder)/'terminal64.exe'
                job=dict(terminal_path=str(path),existing_observer=False,sha256='fixture',workspace=folder,
                    protected_secret='',account='a',host='h',version='v',server='Fixture',environment=mode,recovery=True)
                start=Mock();mt5=Mock();close=Mock()
                @contextmanager
                def secured(*args):yield Path(folder)/'encrypted.ini'
                with patch.object(probe,'verify_launch_file'),patch.object(probe,'terminal_session_lock',return_value=nullcontext()), \
                     patch.object(probe,'unseal',return_value={'login':'123','password':'synthetic'}), \
                     patch('operations.terminal_start_file.login_config',side_effect=secured), \
                     patch.object(probe,'deferred_startup_update',return_value=nullcontext()), \
                     patch.object(probe,'await_start'),patch.object(probe,'wait_config'), \
                     patch('operations.terminal_update_recovery.recover_expired_update_launch',return_value=True) as recycle, \
                     patch.object(probe,'inspect',side_effect=[ValueError('ACCOUNT_TERMINAL_IPC_UNAVAILABLE'),
                         (Bag(trade_allowed=True,tradeapi_disabled=False),True)]) as inspect:
                    self.assertEqual(probe.prepare_terminal(job,mt5,lambda p:True,close=close,start=start),'ACCOUNT_TERMINAL_TRADING_READY')
                recycle.assert_called_once_with(path,folder);start.assert_called_once();close.assert_not_called()
                self.assertEqual(inspect.call_args.kwargs['startup_credentials'],{'login':'123','password':'synthetic'})
                mt5.order_send.assert_not_called()

    def test_held_os_lock_is_retryable_without_any_terminal_call(self):
        from trading_app.p2.demo.account_session import terminal_session_lock
        with TemporaryDirectory() as folder:
            path=Path(folder)/'terminal64.exe'
            job=dict(terminal_path=str(path),existing_observer=False,sha256='fixture',workspace=folder)
            native=Mock();running=Mock();start=Mock()
            with terminal_session_lock(folder,path), patch.object(probe,'verify_launch_file'):
                with self.assertRaises(RuntimeError) as caught:
                    probe.prepare_terminal(job,native,running,start=start)
                self.assertEqual(probe.failure_code(caught.exception),'ACCOUNT_TERMINAL_SESSION_BUSY')
                native.assert_not_called();running.assert_not_called();start.assert_not_called()
            with terminal_session_lock(folder,path):pass
        self.assertEqual(probe.failure_code(RuntimeError('unrelated failure')),'ACCOUNT_TRADING_TERMINAL_UNAVAILABLE')

    def test_startup_errors_are_specific_without_exposing_exception_details(self):
        import subprocess
        self.assertEqual(probe.failure_code(subprocess.TimeoutExpired(['private-path'],15)),'ACCOUNT_TERMINAL_PROBE_TIMEOUT')
        self.assertEqual(probe.failure_code(ValueError('PORTABLE_START_EXITED')),'ACCOUNT_PORTABLE_START_EXITED')
        self.assertEqual(probe.failure_code(OSError('private path or credential')),'ACCOUNT_TRADING_TERMINAL_UNAVAILABLE')

    def exercise(self, *, cold=False, exposure=False, failure=False, environment='demo'):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'terminal64.exe'
            job=dict(terminal_path=str(path),existing_observer=False,sha256='fixture',workspace=folder,
                     protected_secret='',account='a',host='h',version='v',server='Fixture',environment=environment)
            initial=Bag(data_path=folder,trade_allowed=False,tradeapi_disabled=False)
            ready=Bag(data_path=folder,trade_allowed=True,tradeapi_disabled=False)
            events=[]
            @contextmanager
            def secured(*args):
                file=Path(folder)/'protected-test.ini'
                file.write_text(args[3])
                events.append(('config',args[3]))
                try:yield file
                finally:file.unlink();events.append(('removed',))
            @contextmanager
            def watched(process):
                events.append(('watch_on',))
                try:yield
                finally:events.append(('watch_off',))
            count=0
            def inspect(*args,**kwargs):
                nonlocal count
                count+=1
                if cold or count>1:
                    self.assertTrue((Path(folder)/'protected-test.ini').exists())
                    self.assertEqual(events[-1],('watch_on',))
                    self.assertEqual(kwargs['startup_credentials'],{'login':'123','password':'synthetic'})
                else:
                    self.assertNotIn('startup_credentials',kwargs)
                if failure and count>1:raise ValueError('ACCOUNT_TERMINAL_IPC_UNAVAILABLE')
                return (initial,exposure) if count==1 else (ready,False)
            process=Mock();process.poll.return_value=None
            start=Mock(return_value=process);close=Mock()
            running=Mock(side_effect=[False,False] if cold else [True,False])
            with patch.object(probe,'verify_launch_file') as verify, \
                 patch.object(probe,'terminal_session_lock',return_value=nullcontext()), \
                 patch.object(probe,'unseal',return_value={'login':'123','password':'synthetic'}), \
                 patch('operations.terminal_start_file.login_config',side_effect=secured), \
                 patch.object(probe,'deferred_startup_update',side_effect=watched), \
                 patch.object(probe,'inspect',side_effect=inspect), \
                 patch.object(probe,'await_start'),patch.object(probe,'wait_config'), \
                 patch.object(probe,'enable_stopped_terminal') as enable:
                if exposure or failure:
                    with self.assertRaisesRegex(ValueError,'HAS_OPEN_EXPOSURE' if exposure else 'IPC_UNAVAILABLE'):
                        probe.prepare_terminal(job,Mock(),running,close=close,start=start)
                else:
                    self.assertEqual(probe.prepare_terminal(job,Mock(),running,close=close,start=start),
                                     'ACCOUNT_TERMINAL_TRADING_READY')
                self.assertTrue(verify.called)
                for call in verify.call_args_list:self.assertEqual(call.args,(path,'fixture'))
                self.assertFalse((Path(folder)/'protected-test.ini').exists())
                if exposure:
                    close.assert_not_called();enable.assert_not_called()
                else:
                    self.assertEqual(start.call_count,2 if cold else 1)
                    self.assertEqual(sum(x==('watch_on',) for x in events),start.call_count)
                    self.assertEqual(sum(x==('watch_off',) for x in events),start.call_count)
                if cold:self.assertIn('Enabled=0',events[0][1])

    def test_permission_restart_keeps_config_and_update_guard_until_inspection(self):
        for mode in ('demo','live'):
            with self.subTest(mode=mode):self.exercise(environment=mode)

    def test_approved_cold_recovery_with_positions_restores_empty_profile_without_restarting(self):
        for mode in ('demo','live'):
            with self.subTest(mode=mode), TemporaryDirectory() as folder:
                path=Path(folder)/'terminal64.exe'
                job=dict(terminal_path=str(path),existing_observer=False,sha256='fixture',workspace=folder,
                    protected_secret='',account='a',host='h',version='v',server='Fixture',environment=mode,recovery=True)
                close=Mock();start=Mock();mt5=Mock()
                @contextmanager
                def secured(path,credentials,server,protection):
                    self.assertIn('Enabled=1',protection);self.assertIn('AllowDllImport=0',protection)
                    yield Path(folder)/'encrypted.ini'
                with patch.object(probe,'verify_launch_file'),patch.object(probe,'terminal_session_lock',return_value=nullcontext()), \
                     patch.object(probe,'unseal',return_value={'login':'123','password':'synthetic'}), \
                     patch('operations.terminal_start_file.login_config',side_effect=secured), \
                     patch.object(probe,'deferred_startup_update',return_value=nullcontext()), \
                     patch.object(probe,'await_start'),patch.object(probe,'wait_config'), \
                     patch.object(probe,'inspect',return_value=(Bag(trade_allowed=True,tradeapi_disabled=False),True)):
                    self.assertEqual(probe.prepare_terminal(job,mt5,lambda p:False,close=close,start=start),'ACCOUNT_TERMINAL_TRADING_READY')
                close.assert_not_called();start.assert_called_once();mt5.order_send.assert_not_called()
                profile=start.call_args.args[3]
                self.assertEqual(list((Path(folder)/'MQL5/Profiles/Charts'/profile).iterdir()),[])

    def test_cold_start_authenticates_in_observation_mode_before_enabling(self):
        self.exercise(cold=True)

    def test_open_exposure_never_restarts_or_changes_permissions(self):
        self.exercise(exposure=True)

    def test_failed_permission_check_cleans_config_and_stops_watcher(self):
        self.exercise(failure=True)

    def test_update_watcher_stops_when_startup_scope_fails(self):
        seen=Event();process=Mock();process.poll.return_value=None
        with patch('operations.enrollment_probe.defer_startup_update',side_effect=lambda p:seen.set()) as defer:
            with self.assertRaisesRegex(RuntimeError,'fixture'):
                with deferred_startup_update(process):
                    self.assertTrue(seen.wait(2))
                    raise RuntimeError('fixture')
            count=defer.call_count
            self.assertGreater(count,0)
            self.assertFalse(any(t.name for t in __import__('threading').enumerate() if t.name.endswith('(watch)')))

    def test_config_parser_marker_does_not_announce_ipc_readiness(self):
        from operations.enrollment_probe import wait_config
        with TemporaryDirectory() as folder:
            root=Path(folder);(root/'logs').mkdir()
            log=root/'logs'/'20261108.log';cfg=root/'unique.ini'
            log.write_text('Startup successfully initialized from start config unique.ini\n',encoding='utf-16')
            process=Mock();process.poll.return_value=None
            def finish_launch(_):
                log.write_text('Terminal launched with unique.ini\n',encoding='utf-16')
            with patch('operations.enrollment_probe.time.sleep',side_effect=finish_launch) as sleep:
                wait_config(root/'terminal64.exe',process,cfg)
            self.assertEqual(sleep.call_args_list[0].args,(.2,))

    def test_update_handover_keeps_config_until_replacement_launch(self):
        from operations.enrollment_probe import wait_config
        with TemporaryDirectory() as folder:
            root=Path(folder);(root/'logs').mkdir()
            log=root/'logs'/'20261108.log';cfg=root/'unique.ini'
            log.write_text(f'LiveUpdate start /update /path:"{root}" /config:unique.ini\n',encoding='utf-16')
            process=Mock();process.poll.return_value=0
            def replacement(_):log.write_text('Terminal launched with unique.ini\n',encoding='utf-16')
            with patch('operations.enrollment_probe.time.sleep',side_effect=replacement):
                wait_config(root/'terminal64.exe',process,cfg)

    def test_unexplained_startup_exit_is_not_retried(self):
        from operations.enrollment_probe import wait_config
        with TemporaryDirectory() as folder:
            process=Mock();process.poll.return_value=1
            with self.assertRaisesRegex(ValueError,'PORTABLE_START_EXITED'):
                wait_config(Path(folder)/'terminal64.exe',process,Path(folder)/'unique.ini')

    def test_editor_log_cannot_hide_the_terminal_launch(self):
        from operations.enrollment_probe import wait_config
        with TemporaryDirectory() as folder:
            root=Path(folder);(root/'logs').mkdir()
            (root/'logs'/'metaeditor.log').write_text('Compiler completed',encoding='utf-16')
            (root/'logs'/'20261108.log').write_text('Terminal launched with unique.ini',encoding='utf-16')
            process=Mock();process.poll.return_value=None
            with patch('operations.enrollment_probe.time.sleep') as sleep:
                wait_config(root/'terminal64.exe',process,root/'unique.ini')
            sleep.assert_called_once_with(1)
