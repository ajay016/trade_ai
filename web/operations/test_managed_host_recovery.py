from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase, override_settings
from django.core.exceptions import ValidationError
from . import managed_host


@override_settings(WORKER_GATEWAY_ENABLED=True,NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True)
class ManagedHostRecoveryTests(SimpleTestCase):
    def test_windows_host_is_owned_by_scheduler_not_web_child(self):
        host=SimpleNamespace(pk='host');actor=object()
        with patch.object(managed_host.os,'name','nt'),patch.object(managed_host.gateway_tls,'status'), \
             patch.object(managed_host,'observed',return_value={}), \
             patch.object(managed_host,'schedule_recovery') as schedule, \
             patch.object(managed_host.subprocess,'Popen') as popen:
            managed_host.ensure_host(host,actor)
        schedule.assert_called_once_with(host,actor,'Start');popen.assert_not_called()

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
