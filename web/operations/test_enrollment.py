import base64
from datetime import timedelta
import hashlib
import hmac
from io import StringIO
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import Mock, patch
import uuid
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from .test_provisioning import PreparationFixtures
from .provisioning import prepare
from .enrollment import enroll, status, claim, finish, connect_once, run_connection
from .enrollment_probe import connect, CONFIG
from .models import BrokerEnrollment, AccountWorker
from .windows_secrets import seal, unseal, SecretUnavailable

KEY='test-enrollment-fingerprint-key-never-production'
READY={'status':'DEMO_LOGIN_VERIFIED','orders_sent':0,'snapshot':{'positions':0,'pending':0}}


@skipUnless(os.name=='nt','Windows DPAPI check')
class WindowsSecretTests(SimpleTestCase):
    def test_real_dpapi_roundtrip_and_context_tamper(self):
        payload={'login':'123','password':'synthetic-test-secret'}
        a,h,v=uuid.uuid4(),uuid.uuid4(),uuid.uuid4()
        encrypted=seal(payload,a,h,v)
        self.assertNotIn(b'synthetic-test-secret',encrypted)
        self.assertEqual(unseal(encrypted,a,h,v),payload)
        with self.assertRaises(SecretUnavailable): unseal(encrypted,uuid.uuid4(),h,v)
        with self.assertRaises(SecretUnavailable): unseal(encrypted[:-5]+b'00000',a,h,v)


class LaunchGuardTests(SimpleTestCase):
    def test_managed_update_requires_same_signer_and_a_newer_terminal(self):
        from . import provisioning_files as files
        original = ('same-signer', (5,0,0,6306))
        for successor, accepted in [
            (('same-signer',(5,0,0,6380)), True),
            (original, False),
            (('same-signer',(5,0,0,6200)), False),
            (('other-signer',(5,0,0,6380)), False),
        ]:
            with self.subTest(successor=successor), patch.object(files,'launch_digest',side_effect=['new','pin','pin']), \
                    patch.object(files,'_terminal_release',side_effect=[original,successor]), \
                    patch.object(files,'verify_launch_file',side_effect=[ValueError('TERMINAL_BUILD_CHANGED'),None]) as check:
                if accepted:
                    files.verify_managed_release('target','pin','reference')
                    self.assertEqual(check.call_args.args,('target','new'))
                else:
                    with self.assertRaisesMessage(ValueError,'TERMINAL_BUILD_CHANGED'):
                        files.verify_managed_release('target','pin','reference')
                    self.assertEqual(check.call_count,1)

    def test_missing_reference_or_changed_baseline_cannot_authorize_an_update(self):
        from . import provisioning_files as files
        for ref in (None, 'reference'):
            with self.subTest(ref=ref), patch.object(files,'verify_launch_file',side_effect=ValueError('TERMINAL_BUILD_CHANGED')), \
                    patch.object(files,'launch_digest',return_value='different'), patch.object(files,'_terminal_release') as inspect:
                with self.assertRaisesMessage(ValueError,'TERMINAL_BUILD_CHANGED'):
                    files.verify_managed_release('target','pin',ref)
                inspect.assert_not_called()

    def test_foreign_product_or_invalid_signature_rejected(self):
        from . import provisioning_files as files
        info = dict(status='Valid',signer='MetaQuotes Ltd.',product='MetaTrader 5 Client Terminal',
                    original='terminal64.exe',certificate='signer',version=[5,0,0,6380])
        for field,value in [('original','metaeditor64.exe'),('product','MetaEditor'),('signer','Unknown'),
                            ('status','HashMismatch'),('certificate',''),('version',[5,0])]:
            result = SimpleNamespace(returncode=0,stdout=json.dumps({**info,field:value}).encode())
            with self.subTest(field=field), patch.object(files.subprocess,'run',return_value=result):
                with self.assertRaisesMessage(ValueError,'UNTRUSTED_TERMINAL_SIGNATURE'):
                    files._terminal_release('target','pin')

    def test_update_permission_is_account_scoped(self):
        from .terminal_activation import accepts_vendor_update
        account,other = uuid.uuid4(),uuid.uuid4()
        for allowed,targets in [(set(),(False,False)),({str(account)},(True,False)),({'*'},(True,True))]:
            with override_settings(MT5_AUTO_UPDATE_ACCOUNTS=allowed):
                self.assertEqual((accepts_vendor_update(account),accepts_vendor_update(other)),targets)

    def test_hash_and_valid_publisher_required_before_launch(self):
        import tempfile
        from .provisioning_files import verify_launch_file
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'terminal64.exe';path.write_bytes(b'MZ'+b'fixture'*100)
            expected=hashlib.sha256(path.read_bytes()).hexdigest()
            signature=SimpleNamespace(returncode=0,stdout=b'{"status":"Valid","subject":"CN=MetaQuotes Ltd., O=MetaQuotes Ltd."}')
            with patch('operations.provisioning_files.subprocess.run',return_value=signature) as run:
                verify_launch_file(path,expected)
                self.assertEqual(run.call_args.kwargs['env']['SIGNALDESK_EXECUTABLE'],str(path))
                signature.stdout=b'{"status":"NotSigned","subject":""}'
                with self.assertRaisesMessage(ValueError,'UNTRUSTED_TERMINAL_SIGNATURE'): verify_launch_file(path,expected)
            path.write_bytes(b'MZchanged')
            with self.assertRaisesMessage(ValueError,'TERMINAL_BUILD_CHANGED'): verify_launch_file(path,expected)

    @skipUnless(os.name=='nt','Windows hidden startup')
    def test_hidden_start_has_no_credentials_and_disables_eas(self):
        import tempfile
        from .enrollment_probe import start_terminal
        with tempfile.TemporaryDirectory() as folder, patch('operations.enrollment_probe.subprocess.Popen') as start:
            path=Path(folder)/'terminal64.exe'
            start_terminal(path,{})
            args,kw=start.call_args
            self.assertEqual(args[0],[str(path),'/portable','/config:observer-start.ini'])
            self.assertEqual(kw['startupinfo'].wShowWindow,0)
            self.assertIn('Enabled=0',(path.parent/'observer-start.ini').read_text(encoding='utf-16'))


@override_settings(ACCOUNT_FINGERPRINT_KEY=KEY)
class EnrollmentTests(PreparationFixtures,TestCase):
    def setUp(self):
        super().setUp()
        for index,a in enumerate((self.a,self.b),start=123):
            value=json.dumps(['fixture','demo',str(index)])
            a.identity_fingerprint=hmac.new(KEY.encode(),value.encode(),hashlib.sha256).hexdigest();a.save()
            prepare(self.root,a.pk,self.template.pk)
        # Test the service contract without making non-Windows test hosts store
        # plaintext. The separate test above exercises real OS encryption.
        from cryptography.fernet import Fernet
        self.cipher=Fernet(Fernet.generate_key())
        self.protector=patch('operations.enrollment.seal',side_effect=lambda payload,*_:self.cipher.encrypt(json.dumps(payload).encode()))
        self.protector.start();self.addCleanup(self.protector.stop)

    def save(self,a=None,login='123'):
        return enroll(self.user,(a or self.a).pk,login,'fixture-private-password')

    def test_own_enrollment_encrypted_and_private_status(self):
        self.save()
        row=BrokerEnrollment.objects.get(pk=self.a.pk)
        self.assertNotIn(b'fixture-private-password',bytes(row.protected_secret))
        self.assertNotIn('protected_secret',str(status(self.user,self.a.pk)))
        events = status(self.user,self.a.pk)['events']
        self.assertEqual([event['code'] for event in events], ['CREDENTIALS_ENROLLED'])
        for event in events:
            self.assertEqual(set(event), {'code', 'recorded_at'})
            self.assertTrue(timezone.is_aware(event['recorded_at']))
        self.assertFalse(status(self.user,self.a.pk)['trading_enabled'])

    def test_saved_indicator_uses_the_secret_record_not_the_check_result(self):
        self.assertFalse(status(self.user,self.a.pk)['credentials_saved'])
        self.save()
        row=BrokerEnrollment.objects.filter(pk=self.a.pk)
        row.update(code='MT5_CONNECTION_FAILED')
        self.assertTrue(status(self.user,self.a.pk)['credentials_saved'])
        row.update(protected_secret=b'')
        self.assertFalse(status(self.user,self.a.pk)['credentials_saved'])

    def test_wrong_identity_and_other_customer_and_live_rejected(self):
        other=get_user_model().objects.create_user('other','other@example.test')
        with self.assertRaises(PermissionDenied): enroll(other,self.a.pk,'123','secret')
        with self.assertRaises(ValidationError): self.save(login='124')
        self.assertFalse(BrokerEnrollment.objects.exists())

    def test_shared_base_cannot_bind_same_server_login_under_another_broker_label(self):
        unrelated_label='Different registered name'
        canonical=json.dumps([unrelated_label.casefold(),'demo','123'])
        self.b.broker=unrelated_label
        self.b.identity_fingerprint=hmac.new(KEY.encode(),canonical.encode(),hashlib.sha256).hexdigest()
        self.b.save()
        self.save()
        with patch('operations.enrollment.unseal',return_value={'login':'123','password':'fixture'}):
            result=connect_once(self.root,self.a.pk,runner=Mock(return_value=READY))
        self.assertEqual(result['status'],'IDENTITY_ALREADY_VERIFIED')
        self.assertFalse(self.a.terminalpreparation.slot.enabled)

    def test_verified_owner_wins_over_an_unverified_duplicate(self):
        fingerprint=self.a.identity_fingerprint
        self.a.pending_fingerprint=fingerprint
        self.a.identity_fingerprint=None
        self.a.save()
        self.b.pending_fingerprint=fingerprint
        self.b.identity_fingerprint=None
        self.b.save()
        from .models import TerminalSlot
        TerminalSlot.objects.filter(pk=self.b.terminalpreparation.slot_id).update(fingerprint=fingerprint)
        self.save();self.save(self.b)
        self.assertEqual(connect_once(self.root,self.b.pk,runner=Mock(return_value=READY))['status'],'DEMO_LOGIN_VERIFIED')
        self.assertEqual(connect_once(self.root,self.a.pk,runner=Mock(return_value=READY))['status'],'IDENTITY_ALREADY_VERIFIED')
        self.a.refresh_from_db();self.b.refresh_from_db()
        self.assertIsNone(self.a.identity_fingerprint)
        self.assertEqual(self.b.identity_fingerprint,fingerprint)
        self.assertFalse(self.a.terminalpreparation.slot.enabled)

    def test_real_login_proof_enables_only_observation_not_trading(self):
        self.a.environment='live'
        self.a.save()
        self.save()
        result=connect_once(self.root,self.a.pk,runner=Mock(return_value={**READY,'status':'LIVE_LOGIN_VERIFIED'}))
        self.assertEqual(result['status'],'LIVE_LOGIN_VERIFIED')
        self.assertTrue(self.a.terminalpreparation.slot.enabled)
        from operations.models import AccountRuntimeControl,AccountExecutionApproval
        self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a,desired='running').exists())
        self.assertFalse(AccountExecutionApproval.objects.filter(account=self.a,enabled=True).exists())

    def test_success_enables_only_correct_observer_slot(self):
        self.save()
        result=connect_once(self.root,self.a.pk,runner=Mock(return_value=READY))
        self.assertTrue(result['accepted'])
        a=AccountWorker.objects.get(pk=self.a.pk);b=AccountWorker.objects.get(pk=self.b.pk)
        self.assertTrue(a.slot.enabled);self.assertEqual(a.code,'READ_ONLY_READY')
        self.assertIsNone(b.slot_id)
        self.assertFalse(self.b.terminalpreparation.slot.enabled)
        self.assertEqual(connect_once(self.root,self.a.pk,runner=Mock())['status'],'NOT_DUE_OR_BLOCKED')

    def test_old_permission_failure_can_retry_and_check_real_partner_identity(self):
        self.a.environment='live'
        self.a.partner_status='pending'
        self.a.save()
        self.save()
        BrokerEnrollment.objects.filter(account=self.a).update(code='BROKER_TRADING_PERMISSION_REQUIRED')
        result={**READY,'status':'LIVE_LOGIN_VERIFIED','capabilities':{'broker_trading_allowed':False}}
        with patch('trading.exness_report.lookup',return_value=uuid.uuid4()):
            checked=connect_once(self.root,self.a.pk,runner=Mock(return_value=result))
        self.assertEqual(checked['partner_status'],'verified')
        self.assertFalse(status(self.user,self.a.pk)['trading_enabled'])

    @override_settings(LOCAL_COMPOSE=True, LOCAL_COMPOSE_CONTAINER=True)
    def test_linux_delegates_only_verified_local_activation_to_windows(self):
        from .automation import set_automation
        from billing.models import PackageAccountChoice
        from billing.account_choices import release, process_due
        from .models import AccountRuntimeControl
        self.save()
        with self.assertRaises(ValidationError):
            set_automation(self.user, self.a.pk, True)
        self.assertFalse(PackageAccountChoice.objects.exists())
        with self.settings(LOCAL_COMPOSE_CONTAINER=False):
            connect_once(self.root, self.a.pk, runner=Mock(return_value=READY))
        with patch('operations.automation.subscription_access', return_value={'eligible': True, 'code':'OK'}), \
             patch('operations.automation.require_execution_services'), \
             patch('operations.automation.preset_for', return_value=SimpleNamespace(template=self.template)):
            set_automation(self.user, self.a.pk, True)
        self.assertTrue(PackageAccountChoice.objects.filter(account=self.a, selected=True, retry_at__isnull=False).exists())
        self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a, desired='running').exists())
        release(self.a.pk)
        with self.settings(LOCAL_COMPOSE_CONTAINER=False):
            self.assertEqual(process_due(self.h), 0)

    @override_settings(LOCAL_COMPOSE=True)
    def test_compose_recheck_waits_for_windows_and_deduplicates_clicks(self):
        from .pending_setup import verify_native_setups
        self.save()
        connect_once(self.root, self.a.pk, runner=Mock(return_value=READY))
        with self.settings(LOCAL_COMPOSE_CONTAINER=True):
            self.assertEqual(connect_once(self.root, self.a.pk)['status'], 'NOT_DUE_OR_BLOCKED')
            BrokerEnrollment.objects.filter(pk=self.a.pk).update(next_attempt_at=None)
            with patch('operations.enrollment.run_connection') as probe:
                for _ in range(2):
                    self.assertEqual(connect_once(self.root, self.a.pk)['status'], 'REMOTE_VERIFICATION_PENDING')
                verify_native_setups()
                probe.assert_not_called()
            row = BrokerEnrollment.objects.get(pk=self.a.pk)
            self.assertEqual(row.events.filter(code='REMOTE_VERIFICATION_PENDING').count(), 1)
        with patch('operations.pending_setup.package_covers_setup', return_value=True), \
             patch('operations.pending_setup.connection_template', return_value=self.template), \
             patch('operations.enrollment.run_connection', return_value=READY) as probe:
            verify_native_setups()
            verify_native_setups()
            probe.assert_called_once()
            self.assertEqual(status(self.user, self.a.pk)['code'], 'DEMO_LOGIN_VERIFIED')

    @override_settings(LOCAL_COMPOSE=True)
    def test_native_pending_verification_is_limited_to_assigned_machine(self):
        from .models import PendingAccountSetup
        from .pending_setup import verify_native_setups
        self.save()
        PendingAccountSetup.objects.create(account=self.a, state='verifying', protected_details=b'',
            retry_at=timezone.now(), expires_at=timezone.now()+timedelta(hours=1))
        with patch('operations.pending_setup.package_covers_setup', return_value=True), \
             patch('operations.pending_setup.connection_template', return_value=self.template), \
             patch('operations.enrollment.run_connection', return_value=READY) as probe:
            with self.settings(LOCAL_MT5_NODE='other-host'):
                verify_native_setups()
            probe.assert_not_called()
            verify_native_setups()
            verify_native_setups()
            probe.assert_called_once()

    def test_activation_rechecks_broker_restriction_before_starting_services(self):
        from .automation import set_automation
        self.save()
        restricted={**READY,'capabilities':{'broker_trading_allowed':False,'trade_allowed':False,'trade_expert':True}}
        connect_once(self.root,self.a.pk,runner=Mock(return_value=restricted))
        with patch('operations.automation.subscription_access',return_value={'eligible':True,'code':'OK'}), \
             patch('operations.enrollment.run_connection',return_value=restricted) as probe, \
             patch('operations.automation.require_execution_services',side_effect=ValidationError('next readiness check')) as services:
            with self.assertRaisesMessage(ValidationError,'ACCOUNT_MT5_TRADE_DISABLED'):
                set_automation(self.user,self.a.pk,True)
            services.assert_not_called()
            probe.return_value={**READY,'capabilities':{'broker_trading_allowed':True}}
            with self.assertRaisesMessage(ValidationError,'next readiness check'):
                set_automation(self.user,self.a.pk,True)
            self.assertEqual(probe.call_count,2)
            services.assert_called_once()

    @override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
    def test_delayed_permission_probe_is_neither_activation_nor_rejection(self):
        from .models import AccountRuntimeControl
        from billing.models import PackageVersion, Subscription
        package = PackageVersion.objects.create(name='Probe fixture',mode='per_account',price='25',currency='USDT')
        Subscription.objects.create(owner=self.user, package=package, slots=1,
            trial_start=timezone.now()-timedelta(hours=1), trial_end=timezone.now()+timedelta(hours=1))
        self.save()
        restricted={**READY,'capabilities':{'broker_trading_allowed':False,'trade_allowed':False,'trade_expert':True}}
        connect_once(self.root,self.a.pk,runner=Mock(return_value=restricted))
        self.client.force_login(self.user)
        with patch('operations.automation.subscription_access',return_value={'eligible':True,'code':'OK'}), \
             patch('operations.enrollment.connect_once',return_value={'status':'REMOTE_VERIFICATION_PENDING',
                    'reason':'MT5 login verification is queued. Trading remains off.'}), \
             patch('operations.automation.require_execution_services') as services:
            response = self.client.post(f'/accounts/{self.a.pk}/automation/', {'action':'activate'},
                                        HTTP_X_REQUESTED_WITH='XMLHttpRequest')
            self.assertEqual(response.status_code, 202, response.get('Location') or response.content[:200])
            self.assertTrue(response.json()['verification_pending'])
            self.assertFalse(response.json()['activated'])
            self.assertNotIn('error', response.json())
            self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a).exists())
            services.assert_not_called()

    def test_recent_success_feedback_does_not_reverify_or_activate_demo_or_real(self):
        from .models import AccountRuntimeControl, AccountExecutionApproval
        self.client.force_login(self.root)
        for environment,code in (('demo','DEMO_LOGIN_VERIFIED'),('live','LIVE_LOGIN_VERIFIED')):
            with self.subTest(environment=environment):
                self.a.environment=environment;self.a.save()
                self.save()
                connect_once(self.root,self.a.pk,runner=Mock(return_value={**READY,'status':code}))
                row=BrokerEnrollment.objects.get(pk=self.a.pk)
                previous=(row.verified_at,row.next_attempt_at,row.failures)
                url=f'/accounts/{self.a.pk}/connection/'
                with patch('operations.enrollment.run_connection') as probe:
                    for headers in ({},{'HTTP_X_REQUESTED_WITH':'XMLHttpRequest'}):
                        response=self.client.post(url,{'action':'connect'},follow=True,**headers)
                        self.assertContains(response,'Already verified successfully')
                        self.assertNotContains(response,'Verification did not start')
                    probe.assert_not_called()
                row.refresh_from_db()
                self.assertEqual((row.verified_at,row.next_attempt_at,row.failures),previous)
                self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a).exists())
                self.assertFalse(AccountExecutionApproval.objects.filter(account=self.a,enabled=True).exists())

    def test_failed_credentials_block_only_account_and_rotation_recovers(self):
        self.save();self.save(self.b,'124')
        connect_once(self.root,self.a.pk,runner=Mock(return_value={'status':'BROKER_LOGIN_REJECTED','orders_sent':0}))
        self.assertEqual(connect_once(self.root,self.a.pk)['status'],'NOT_DUE_OR_BLOCKED')
        self.assertIsNone(AccountWorker.objects.get(pk=self.a.pk).slot_id)
        self.assertEqual(connect_once(self.root,self.b.pk,runner=Mock(return_value=READY))['status'],'DEMO_LOGIN_VERIFIED')
        self.save()
        self.assertEqual(connect_once(self.root,self.a.pk,runner=Mock(return_value=READY))['status'],'DEMO_LOGIN_VERIFIED')

    def test_timeout_backoff_and_expired_fencing(self):
        self.save()
        job=claim(self.root,self.a.pk)
        self.assertIsNone(claim(self.root,self.a.pk))
        with self.assertRaises(ValidationError): self.save()
        old=timezone.now()-timedelta(seconds=1)
        BrokerEnrollment.objects.filter(pk=self.a.pk).update(lease_until=old)
        AccountWorker.objects.filter(pk=self.a.pk).update(lease_until=old)
        newer=claim(self.root,self.a.pk)
        self.assertFalse(finish(job,READY))
        self.assertTrue(finish(newer,{'status':'ENROLLMENT_TIMEOUT','orders_sent':0}))
        row=BrokerEnrollment.objects.get(pk=self.a.pk)
        self.assertGreater(row.next_attempt_at,timezone.now())
        self.assertIsNone(claim(self.root,self.a.pk))

    def test_changed_identity_and_invalid_results_never_activate(self):
        for malformed in ({'status':'DEMO_LOGIN_VERIFIED','orders_sent':True},
                          {'status':'DEMO_LOGIN_VERIFIED','orders_sent':0,'snapshot':{'positions':-1,'pending':0}}):
            self.save()
            connect_once(self.root,self.a.pk,runner=Mock(return_value=malformed))
            self.assertEqual(BrokerEnrollment.objects.get(pk=self.a.pk).code,'INVALID_RESULT')
            self.assertIsNone(AccountWorker.objects.get(pk=self.a.pk).slot_id)
        self.save();job=claim(self.root,self.a.pk)
        self.a.server='Different';self.a.save()
        finish(job,READY)
        self.assertEqual(BrokerEnrollment.objects.get(pk=self.a.pk).code,'INVALID_RESULT')

    def test_stop_during_check_is_preserved(self):
        self.save();job=claim(self.root,self.a.pk)
        AccountWorker.objects.filter(pk=self.a.pk).update(enabled=False)
        self.assertTrue(finish(job,READY))
        self.assertFalse(AccountWorker.objects.get(pk=self.a.pk).enabled)

    def test_web_https_csrf_and_customer_can_verify_only_own_connection(self):
        from django.test import Client
        from billing.commercial import choose_plan
        from billing.models import PackageVersion
        plan = PackageVersion.objects.create(name='Fixture monthly', mode='fixed', price=1)
        from tests.trial_fixtures import active_trial
        active_trial(self.user, plan)
        self.client.force_login(self.user)
        url=f'/accounts/{self.a.pk}/connection/'
        body={'action':'enroll','login':'123','password':'fixture-private-password'}
        response=self.client.post(url,body,HTTP_HOST='localhost',REMOTE_ADDR='192.168.1.2',follow=True)
        self.assertContains(response,'Use HTTPS')
        self.assertFalse(BrokerEnrollment.objects.exists())
        response=self.client.post(url,body,secure=True,follow=True)
        self.assertContains(response,'Credentials saved. Verify your MT5 login')
        self.assertNotContains(response,'CREDENTIALS_ENROLLED')
        self.assertNotContains(response,'fixture-private-password')
        self.assertNotContains(response,'value="123"')
        with patch('operations.enrollment.run_connection',return_value=READY) as probe:
            self.assertContains(self.client.post(url,{'action':'connect'},follow=True),'Demo login verified')
            probe.assert_called_once()
        other=get_user_model().objects.create_user('outside-user','outside@example.test')
        self.client.force_login(other)
        self.assertEqual(self.client.post(url,{'action':'connect'}).status_code,403)
        self.client.force_login(self.user)
        strict=Client(enforce_csrf_checks=True);strict.force_login(self.user)
        self.assertEqual(strict.post(url,body,secure=True).status_code,403)

    def test_cli_prompts_and_never_outputs_credentials(self):
        output=StringIO()
        with patch('operations.management.commands.product_enrollment.getpass.getpass',side_effect=['123','fixture-private-password']):
            call_command('product_enrollment','enroll',user=self.user.username,account=str(self.a.pk),stdout=output)
        self.assertIn('CREDENTIALS_ENROLLED',output.getvalue())
        self.assertNotIn('fixture-private-password',output.getvalue())

    def test_worker_transport_has_no_plain_secret_or_db_environment(self):
        self.save();job=claim(self.root,self.a.pk)
        with patch('operations.enrollment.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout=json.dumps(READY))) as run:
            self.assertEqual(run_connection(job),READY)
        args,kwargs=run.call_args
        self.assertNotIn('fixture-private-password',str(args)+str(kwargs))
        self.assertNotIn('WEB_DB_PASSWORD',kwargs['env'])
        self.assertIn('protected_secret',json.loads(kwargs['input']))

    def test_onboarding_loop_skips_busy_and_healthy_accounts(self):
        from .onboarding import tick
        self.save();self.save(self.b,'124')
        job=claim(self.root,self.a.pk)
        run=Mock(return_value=READY)
        result=tick(self.root,self.h.pk,runner=run)
        self.assertEqual(result['connections'][0]['account'],str(self.b.pk))
        self.assertEqual(run.call_count,1)
        finish(job,READY)
        BrokerEnrollment.objects.update(next_attempt_at=None)
        run.reset_mock()
        self.assertFalse(tick(self.root,self.h.pk,runner=run)['connections'])
        run.assert_not_called()

    def test_onboarding_reconnects_stale_reader_without_touching_peer(self):
        from .onboarding import tick
        self.save();self.save(self.b,'124')
        for a in (self.a,self.b): connect_once(self.root,a.pk,runner=Mock(return_value=READY))
        BrokerEnrollment.objects.update(next_attempt_at=None)
        AccountWorker.objects.filter(pk=self.a.pk).update(code='WAITING_FOR_MT5',last_success_at=timezone.now()-timedelta(minutes=5))
        run=Mock(return_value=READY)
        result=tick(self.root,self.h.pk,runner=run)
        self.assertEqual(result['connections'][0]['account'],str(self.a.pk))
        self.assertEqual(run.call_count,1)


class DirectoryStartupTests(SimpleTestCase):
    def discover(self, mode):
        """Simulate the Win32 message order, including nested modal loops."""
        from . import mt5_directory
        user=Mock()
        process=Mock(pid=1)
        process.poll.return_value=None
        now=[0.]
        dialogs=[]
        cancelled=[]
        def top(visit, unused):
            visit(1,0)
            visit(90,0)  # another terminal's search wizard
            if mode!='manual' and now[0]>=.6 and not dialogs and not cancelled:
                dialogs.extend([10,20] if mode=='nested' else [10])
            for w in dialogs:
                visit(w,0)
        def post(w,msg,param,control):
            if msg==0x111 and param==2:
                self.assertIn(w,dialogs)
                self.assertEqual(control,w+3)
                cancelled.append(w)
                if set(dialogs)==set(cancelled):
                    dialogs.clear()
            elif msg==0x111:
                self.assertEqual((mode,w,param),('manual',1,42))
                self.assertGreaterEqual(now[0],2)
                dialogs.append(10)
            else:
                self.assertEqual((w,msg),(dialogs[-1]+1,0xf5))
            return True
        user.EnumWindows.side_effect=top
        user.EnumChildWindows.side_effect=lambda w,fn,_:[fn(w+i,0) for i in (1,2,3)]
        user.GetWindowThreadProcessId.side_effect=lambda w,p:setattr(p._obj,'value',2 if w>=90 else 1)
        user.GetWindowTextW.side_effect=lambda w,b,_:setattr(b,'value', 'localized' if mode=='localized' else
            {0:'Open an Account',1:'Find your company',3:'Cancel'}.get(w%10,''))
        user.GetParent.side_effect=lambda w:w-1
        # Only a live wizard has this control group. The main terminal and
        # unrelated windows must not masquerade as a second wizard.
        user.GetDlgItem.side_effect=lambda w,n:w+{10814:2,10815:1,2:3}[n] if w in dialogs else None
        user.IsWindowEnabled.side_effect=lambda w:not (mode=='nested' and w==10)
        user.GetMenuItemCount.return_value=1
        user.GetMenuStringW.side_effect=lambda m,i,b,n,f:setattr(b,'value','Open an &Account')
        user.GetMenuItemID.return_value=42
        user.PostMessageW.side_effect=post
        clock=Mock()
        clock.monotonic.side_effect=lambda:now[0]
        clock.sleep.side_effect=lambda duration:now.__setitem__(0,now[0]+duration)
        with patch.object(mt5_directory.ctypes,'WinDLL',return_value=user,create=True), \
             patch.object(mt5_directory.ctypes,'WINFUNCTYPE',return_value=lambda fn:fn,create=True), \
             patch.object(mt5_directory,'time',clock):
            mt5_directory.discover(process,Path('fixture/terminal64.exe'),'Exness-MT5Real24')
        user.SendMessageTimeoutW.assert_called_once()
        self.assertEqual(cancelled,[10,20] if mode=='nested' else [10])

    def test_waits_for_automatic_wizard(self):
        self.discover('auto')

    def test_localized_wizard_uses_paired_controls_on_the_assigned_process(self):
        self.discover('localized')

    def test_uses_menu_once_on_existing_profile(self):
        self.discover('manual')

    def test_dismisses_both_nested_wizards_without_touching_other_terminals(self):
        self.discover('nested')


class ConnectionProbeTests(SimpleTestCase):
    def setUp(self):
        self.path=Path('C:/managed/terminal64.exe').resolve()
        self.account=SimpleNamespace(login=123,server='Demo',trade_mode=0,trade_allowed=True,trade_expert=True,currency='USD',margin_mode=2)
        fingerprint=hmac.new(KEY.encode(),json.dumps(['fixture','demo','123']).encode(),hashlib.sha256).hexdigest()
        self.job={'terminal_path':str(self.path),'broker':'Fixture','server':'Demo','key':KEY,'fingerprint':fingerprint}
        self.mt5=SimpleNamespace(ACCOUNT_TRADE_MODE_DEMO=0,initialize=Mock(return_value=True),shutdown=Mock(),
            RES_E_AUTH_FAILED=-6,last_error=Mock(return_value=(-6,'fixture')),
            account_info=Mock(side_effect=[None,self.account,self.account]),login=Mock(return_value=True),
            terminal_info=Mock(return_value=SimpleNamespace(connected=True,data_path=str(self.path.parent))),
            positions_get=Mock(return_value=[]),orders_get=Mock(return_value=[]),symbols_get=Mock(return_value=[]))
        self.start=Mock();self.running=Mock(return_value=False)

    def check(self):
        return connect(self.mt5,self.job,{'login':'123','password':'fixture'},self.start,self.running)

    def test_fresh_terminal_distinguishes_login_rejection_from_ipc_failure(self):
        self.mt5.initialize.return_value=False
        self.assertEqual(self.check()['status'],'BROKER_LOGIN_REJECTED')
        self.mt5.last_error.return_value=(-10003,'fixture')
        self.assertEqual(self.check()['status'],'MT5_CONNECTION_FAILED')
        self.mt5.login.assert_not_called()

    def test_real_login_forwards_exact_password_to_mt5(self):
        self.job['environment'] = 'live'
        self.mt5.ACCOUNT_TRADE_MODE_REAL = 2
        self.account.trade_mode = 2
        self.mt5.login.return_value = False
        password = ' Fixture+&=Password! '
        result = connect(self.mt5, self.job, {'login':'123','password':password}, self.start, self.running)
        self.assertEqual(self.mt5.initialize.call_args.kwargs['password'], password)
        self.mt5.login.assert_called_once_with(123, password=password, server=self.job['server'], timeout=10000)
        self.assertEqual(result, {'status':'BROKER_LOGIN_REJECTED', 'orders_sent':0})

    def test_rejected_saved_session_does_not_blame_unsubmitted_password(self):
        self.running.return_value = True
        self.mt5.initialize.return_value = False
        self.assertEqual(self.check()['status'], 'MT5_SESSION_LOGIN_REQUIRED')
        self.assertNotIn('password', self.mt5.initialize.call_args.kwargs)
        self.mt5.login.assert_not_called()

    def test_unbound_portable_retries_rejected_session_with_replacement_once(self):
        self.running.return_value = True
        self.job['initial_login'] = True
        self.mt5.initialize.side_effect = [False, True]
        self.assertEqual(self.check()['status'], 'DEMO_LOGIN_VERIFIED')
        self.assertEqual(self.mt5.initialize.call_args.kwargs['login'], 123)
        self.mt5.initialize.side_effect = [False, False]
        self.assertEqual(self.check()['status'], 'BROKER_LOGIN_REJECTED')
        self.job['existing_observer'] = True
        self.mt5.initialize.side_effect = [False]
        self.assertEqual(self.check()['status'], 'MT5_SESSION_LOGIN_REQUIRED')
        self.assertNotIn('password', self.mt5.initialize.call_args.kwargs)

    def fresh_start(self):
        from contextlib import nullcontext
        from . import enrollment_probe as probe
        with patch.object(probe,'start_terminal',return_value=Mock()) as starter, \
                patch('operations.terminal_start_file.login_config',return_value=nullcontext(Path('fixture.ini'))), \
                patch.object(probe,'deferred_startup_update',return_value=nullcontext()), \
                patch.object(probe,'wait_config'):
            return probe.connect(self.mt5,self.job,{'login':'123','password':'fixture'},starter,self.running)

    def test_stopped_verified_profile_can_restore_only_the_bound_login(self):
        self.job.update(restore_verified_login=True, account='fixture')
        with patch.object(Path,'exists',return_value=True), patch('operations.remote_agent.assigned_path') as assigned:
            self.assertEqual(self.fresh_start()['status'],'DEMO_LOGIN_VERIFIED')
            assigned.assert_called_once_with('fixture',self.path)
            self.assertEqual(self.mt5.initialize.call_args.kwargs['login'],123)
            self.mt5.initialize.reset_mock()
            self.job['fingerprint']='different'
            with self.assertRaisesRegex(ValueError,'PORTABLE_LOGIN_TARGET_MISMATCH'):
                self.fresh_start()
            self.mt5.initialize.assert_not_called()
            self.job['existing_observer']=True
            self.assertEqual(self.fresh_start()['status'],'MT5_CONNECTION_FAILED')
            self.mt5.initialize.assert_not_called()

    def test_no_wizard_dependency_for_known_server_or_rejected_password(self):
        self.job['discover_server']=True
        with patch('operations.mt5_directory.discover') as wizard:
            self.assertEqual(self.fresh_start()['status'],'DEMO_LOGIN_VERIFIED')
            self.mt5.initialize.return_value=False
            self.assertEqual(self.fresh_start()['status'],'BROKER_LOGIN_REJECTED')
            wizard.assert_not_called()

    def test_fallback_directory_failure_is_diagnostic_and_cannot_verify(self):
        self.job['discover_server']=True
        self.mt5.initialize.return_value=False
        self.mt5.last_error.return_value=(-10005,'timeout')
        self.running.side_effect=[False,True]
        with patch('operations.mt5_directory.attached_process'), patch(
                'operations.mt5_directory.discover',side_effect=ValueError('DIRECTORY_WIZARD_TIMEOUT')):
            with self.assertRaisesRegex(ValueError,'DIRECTORY_WIZARD_TIMEOUT'):
                self.fresh_start()
        self.mt5.login.assert_not_called()

    def test_first_ipc_timeout_retries_same_running_terminal_without_blind_login(self):
        self.running.side_effect=[False,True]
        self.mt5.initialize.side_effect=[False,True]
        self.mt5.last_error.return_value=(-10005,'timeout')
        self.assertEqual(self.fresh_start()['status'],'DEMO_LOGIN_VERIFIED')
        self.assertEqual(self.mt5.initialize.call_count,2)
        self.assertEqual(self.mt5.initialize.call_args.kwargs,dict(timeout=10000,portable=True))
        self.assertEqual(self.mt5.shutdown.call_count,2)

    def test_fresh_retry_is_bounded_and_does_not_retry_bad_credentials_or_dead_process(self):
        self.mt5.initialize.return_value=False
        self.mt5.last_error.return_value=(-6,'rejected')
        self.assertEqual(self.fresh_start()['status'],'BROKER_LOGIN_REJECTED')
        self.assertEqual(self.mt5.initialize.call_count,1)
        self.mt5.initialize.reset_mock();self.mt5.last_error.return_value=(-10005,'timeout')
        self.running.side_effect=[False,True]
        self.assertEqual(self.fresh_start()['status'],'MT5_CONNECTION_FAILED')
        self.assertEqual(self.mt5.initialize.call_count,2)
        self.mt5.initialize.reset_mock();self.running.side_effect=[False,False]
        self.assertEqual(self.fresh_start()['status'],'MT5_CONNECTION_FAILED')
        self.assertEqual(self.mt5.initialize.call_count,1)

    def test_retry_never_switches_wrong_account(self):
        self.running.side_effect=[False,True]
        self.mt5.initialize.side_effect=[False,True]
        self.mt5.last_error.return_value=(-10005,'timeout')
        self.mt5.account_info.side_effect=[SimpleNamespace(login=999,server='Demo',trade_mode=0)]
        self.assertEqual(self.fresh_start()['status'],'IDENTITY_MISMATCH')
        self.mt5.login.assert_not_called()

    def test_first_login_uses_only_named_portable_terminal(self):
        result=self.check()
        self.assertEqual(result.pop('capabilities')['currency'],'USD')
        self.assertEqual(result,READY)
        self.start.assert_called_once()
        self.mt5.initialize.assert_called_once_with(str(self.path),timeout=20000,portable=True,login=123,password='fixture',server='Demo')
        self.mt5.shutdown.assert_called_once()
        self.assertNotIn('Password=',CONFIG);self.assertIn('KeepPrivate=0',CONFIG)

    def test_real_identity_is_read_only_and_mode_must_match(self):
        self.job['environment']='live'
        self.mt5.ACCOUNT_TRADE_MODE_REAL=2
        self.assertEqual(self.check()['status'],'NOT_REAL')
        self.account.trade_mode=2
        self.mt5.account_info.side_effect=[None,self.account,self.account]
        self.assertEqual(self.check()['status'],'LIVE_LOGIN_VERIFIED')

    def test_restricted_logins_verify_identity_and_record_broker_restriction(self):
        for mode, code in [('demo','DEMO_LOGIN_VERIFIED'),('live','LIVE_LOGIN_VERIFIED')]:
            self.job['environment'] = mode
            self.mt5.ACCOUNT_TRADE_MODE_REAL = 2
            self.account.trade_mode = 2 if mode=='live' else 0
            from .mt5_permissions import permission_error
            for allowed, expert, reason in [(False,True,'ACCOUNT_MT5_TRADE_DISABLED'),(True,False,'ACCOUNT_MT5_EXPERT_DISABLED'),
                                          (False,False,'ACCOUNT_MT5_BOTH_DISABLED'),(True,True,None)]:
                with self.subTest(mode=mode,allowed=allowed,expert=expert):
                    self.account.trade_allowed, self.account.trade_expert = allowed, expert
                    self.mt5.account_info.side_effect = [None,self.account,self.account]
                    result = self.check()
                    self.assertEqual((result['status'],result['orders_sent']),(code,0))
                    self.assertEqual(result['capabilities']['broker_trading_allowed'],allowed and expert)
                    self.assertEqual(permission_error(result['capabilities']),reason)

    def test_wrong_existing_account_does_not_switch_login(self):
        self.mt5.account_info.side_effect=[SimpleNamespace(login=999,server='Demo',trade_mode=0,trade_allowed=True,trade_expert=True,currency='USD',margin_mode=2)]
        self.assertEqual(self.check()['status'],'IDENTITY_MISMATCH')
        self.mt5.login.assert_not_called()

    def test_wrong_data_folder_rejected_before_credentials(self):
        self.mt5.terminal_info.return_value.data_path=str(self.path.parent/'other')
        self.assertEqual(self.check()['status'],'PORTABLE_PATH_MISMATCH')
        self.mt5.login.assert_not_called()

    def test_live_and_changed_account_and_rejected_login(self):
        self.mt5.account_info.side_effect=[None,SimpleNamespace(login=123,server='Demo',trade_mode=2)]
        self.assertEqual(self.check()['status'],'NOT_DEMO')
        self.mt5.account_info.side_effect=[None,self.account,SimpleNamespace(login=999,server='Demo',trade_mode=0,trade_allowed=True,trade_expert=True,currency='USD',margin_mode=2)]
        self.assertEqual(self.check()['status'],'ACCOUNT_CHANGED')
        self.mt5.account_info.side_effect=[None]
        self.mt5.login.return_value=False
        self.assertEqual(self.check()['status'],'BROKER_LOGIN_REJECTED')
        self.mt5.account_info.side_effect=[None]
        self.mt5.last_error.return_value=(-10005,'fixture timeout')
        self.assertEqual(self.check()['status'],'BROKER_LOGIN_FAILED')
