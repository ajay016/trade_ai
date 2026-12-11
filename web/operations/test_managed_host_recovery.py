from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from django.test import SimpleTestCase, override_settings
from django.core.exceptions import ValidationError
from . import managed_host


@override_settings(WORKER_GATEWAY_ENABLED=True,NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True)
class ManagedHostRecoveryTests(SimpleTestCase):
    def setUp(self):
        super().setUp()
        # These fixtures represent the local scheduler, without an enrolled remote host.
        connection = self.enterContext(patch('worker_gateway.models.HostConnection.objects.filter'))
        connection.return_value.exists.return_value = False

    @override_settings(SIGNAL_FALLBACK_MODE='execute')
    def test_interpreter_start_failure_leaves_supervised_workers_running(self):
        class EndCycle(Exception):
            pass
        host = SimpleNamespace(pk='host', name='local-pc')
        supervisor = MagicMock()
        gateway = MagicMock()
        gateway.poll.return_value = None
        with TemporaryDirectory() as folder, ExitStack() as stack:
            def mocked(name, **kwargs):
                return stack.enter_context(patch.object(managed_host, name, **kwargs))
            mocked('runtime_root', return_value=Path(folder))
            mocked('publisher', side_effect=OSError())
            mocked('tick')
            mocked('AccountRuntimeControl')
            status = mocked('save_status')
            stack.enter_context(patch.object(managed_host.subprocess, 'Popen', side_effect=[gateway,OSError()]))
            stack.enter_context(patch.object(managed_host.time, 'sleep', side_effect=EndCycle))
            with self.assertRaises(EndCycle):
                managed_host._serve_locked(host, object(), supervisor)
        supervisor.step.assert_called_once()
        serving = next(c for c in status.call_args_list if c.args[1]=='SERVING')
        self.assertFalse(serving.kwargs['fallback_alive'])
        self.assertEqual(serving.kwargs['fallback_mode'], 'execute')

    def test_windows_host_is_owned_by_scheduler_not_web_child(self):
        host=SimpleNamespace(pk='host');actor=object()
        with patch.object(managed_host.os,'name','nt'),patch.object(managed_host.gateway_tls,'status') as tls, \
             patch.object(managed_host,'observed',return_value={}), \
             patch.object(managed_host,'schedule_recovery') as schedule, \
             patch.object(managed_host.subprocess,'Popen') as popen:
            managed_host.ensure_host(host,actor)
        schedule.assert_called_once_with(host,actor,'Start');popen.assert_not_called()
        tls.assert_called_once_with(allow_expired=True)

    def test_scheduler_failure_never_falls_back_to_web_owned_process(self):
        with patch.object(managed_host.os,'name','nt'),patch.object(managed_host.gateway_tls,'status'), \
             patch.object(managed_host,'observed',return_value={}), \
             patch.object(managed_host,'schedule_recovery',side_effect=ValidationError('fixture')), \
             patch.object(managed_host.subprocess,'Popen') as popen:
            with self.assertRaises(ValidationError):managed_host.ensure_host(SimpleNamespace(pk='host'),object())
        popen.assert_not_called()

    def test_existing_fresh_host_is_not_restarted(self):
        with patch.object(managed_host.gateway_tls,'status'), \
             patch.object(managed_host,'observed',return_value={'state':'SERVING'}), \
             patch.object(managed_host,'schedule_recovery') as schedule:
            managed_host.ensure_host(SimpleNamespace(pk='host'),object())
        schedule.assert_not_called()
