from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from django.test import SimpleTestCase, override_settings
from django.core.exceptions import PermissionDenied, ValidationError
from . import host_reload


@override_settings(LOCAL_MT5_NODE='local-pc')
class HostReloadTests(SimpleTestCase):
    def setUp(self):
        self.host=SimpleNamespace(pk=uuid4(),name='local-pc',enabled=True)
        self.owner=SimpleNamespace(pk=1,is_active=True,is_superuser=True)

    def test_customer_denied_before_any_process(self):
        self.owner.is_superuser=False
        with patch.object(host_reload.subprocess,'run') as run:
            with self.assertRaises(PermissionDenied):host_reload.reload_services(self.host,self.owner,confirmed=True)
        run.assert_not_called()

    def test_confirmation_required(self):
        with patch.object(host_reload.subprocess,'run') as run:
            with self.assertRaises(ValidationError):host_reload.reload_services(self.host,self.owner)
        run.assert_not_called()

    def test_wrong_machine_and_disabled_host_never_reload(self):
        for name,enabled in [('other-machine',True),('local-pc',False)]:
            self.host.name=name;self.host.enabled=enabled
            with patch.object(host_reload.subprocess,'run') as run:
                with self.assertRaises(ValidationError):host_reload.reload_services(self.host,self.owner,confirmed=True)
            run.assert_not_called()

    def test_success_is_start_request_not_claim_of_trading(self):
        with patch.object(host_reload.os,'name','nt'),patch.object(host_reload.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='RELOAD_START_REQUESTED\n')) as run:
            message=host_reload.reload_services(self.host,self.owner,confirmed=True)
        self.assertIn('Only Listening for signals confirms readiness',message)
        args=run.call_args.args[0]
        self.assertEqual(args[-4:],['-Node',str(self.host.pk),'-OwnerId','1'])
        self.assertNotIn('shell',run.call_args.kwargs)

    def test_failure_hides_raw_output(self):
        with patch.object(host_reload.os,'name','nt'),patch.object(host_reload.subprocess,'run',return_value=SimpleNamespace(returncode=1,stdout='',stderr='private path and credentials')):
            with self.assertRaises(ValidationError) as caught:host_reload.reload_services(self.host,self.owner,confirmed=True)
        self.assertNotIn('credentials',str(caught.exception))
        self.assertIn('not been confirmed',str(caught.exception))

    def test_timeout_is_uncertain_not_success(self):
        with patch.object(host_reload.os,'name','nt'),patch.object(host_reload.subprocess,'run',side_effect=host_reload.subprocess.TimeoutExpired('fixture',35)):
            with self.assertRaises(ValidationError) as caught:host_reload.reload_services(self.host,self.owner,confirmed=True)
        self.assertIn('could not be confirmed',str(caught.exception))

    def test_repeated_click_has_clear_wait_message(self):
        with patch.object(host_reload.os,'name','nt'),patch.object(host_reload.subprocess,'run',return_value=SimpleNamespace(returncode=1,stdout='',stderr='RELOAD_RECENTLY_REQUESTED')):
            with self.assertRaises(ValidationError) as caught:host_reload.reload_services(self.host,self.owner,confirmed=True)
        self.assertIn('one minute',str(caught.exception))
