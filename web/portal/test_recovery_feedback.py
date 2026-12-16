from types import SimpleNamespace
from unittest.mock import patch
from django.test import TestCase, override_settings, Client
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from trading.models import TradingAccount
from .recovery_feedback import recovery_feedback

@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class RecoveryFeedbackTests(TestCase):
    def test_activation_error_explains_failed_stage_without_leaking_internals(self):
        from django.core.exceptions import ValidationError
        from unittest.mock import patch
        self.client.force_login(self.account.owner)
        for code,text in [('ACCOUNT_TERMINAL_UNAVAILABLE','prepare MT5 for automated trading'),
                          ('ACCOUNT_REMOTE_CHECK_FAILED','verify the trading state in MT5'),
                          ('ACCOUNT_CLOSE_RECOVERY_EVIDENCE_REQUIRED','history of close requests')]:
            with patch('operations.automation.set_automation',side_effect=ValidationError(code)):
                response=self.client.post(f'/accounts/{self.account.pk}/automation/',{'action':'activate'},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
                self.assertEqual(response.status_code,409)
                self.assertIn(text,response.json()['error'])
                self.assertNotIn(code,response.json()['error'])

    def setUp(self):
        self.owner=get_user_model().objects.create_superuser('owner','owner@example.test','fixture-pass')
        self.customer=get_user_model().objects.create_user('customer','customer@example.test','fixture-pass')
        self.account=TradingAccount.objects.create(owner=self.owner,label='Demo fixture',broker='Fixture',server='Fixture-Demo',masked_login='***')
        self.url=f'/controllers/accounts/{self.account.pk}/configuration/'
        self.client.force_login(self.owner)
    def send(self):
        return self.client.post(self.url,{'action':'reconcile','configuration':'fixture'},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
    @patch('operations.account_configuration.reconcile')
    def test_success_reports_no_orders_no_automatic_start(self,check):
        check.return_value=SimpleNamespace(code='ACCOUNT_RECONCILED_START_SEPARATELY',recovery_result={})
        response=self.send();self.assertEqual(response.status_code,200)
        self.assertTrue(response.json()['ok']);self.assertIn('did not start trading',response.json()['hint'])
        from operations.models import AccountRuntimeControl
        self.assertFalse(AccountRuntimeControl.objects.exists())
    @patch('operations.account_configuration.reconcile')
    def test_returned_failure_is_not_success(self,check):
        check.return_value=SimpleNamespace(code='ACCOUNT_RECONCILIATION_BLOCKED',recovery_result={'failure_code':'PRODUCT_GRANT_UNAVAILABLE'})
        response=self.send();self.assertEqual(response.status_code,409)
        self.assertFalse(response.json()['ok']);self.assertEqual(response.json()['message'],'The trading service could not be reached.')
    @patch('operations.account_configuration.reconcile')
    def test_exception_is_visible_and_unknown_details_not_leaked(self,check):
        check.side_effect=ValidationError('private path and secret-like exception')
        response=self.send();self.assertEqual(response.status_code,400)
        self.assertNotIn('private path',response.content.decode());self.assertFalse(response.json()['ok'])
    @patch('operations.account_configuration.reconcile')
    def test_customer_cannot_run_owner_recovery(self,check):
        self.client.force_login(self.customer);self.assertEqual(self.send().status_code,403);check.assert_not_called()
    @patch('operations.account_configuration.reconcile')
    def test_csrf_is_not_bypassed(self,check):
        client=Client(enforce_csrf_checks=True);client.force_login(self.owner)
        self.assertEqual(client.post(self.url,{'action':'reconcile'},HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code,403);check.assert_not_called()
    @patch('operations.account_configuration.reconcile')
    def test_no_javascript_fallback_anchors_readable_failure(self,check):
        check.return_value=SimpleNamespace(code='ACCOUNT_PORTABLE_START_NOT_CONFIRMED',recovery_result={})
        response=self.client.post(self.url,{'action':'reconcile','configuration':'fixture'},follow=True)
        self.assertContains(response,'MT5 startup could not be confirmed.')
        self.assertTrue(response.redirect_chain[0][0].endswith('#recovery-result'))
    def test_unknown_code_has_safe_message(self):
        result=recovery_feedback('NEW_UNKNOWN_CODE')
        self.assertEqual(result['message'],'Recovery check did not pass.');self.assertFalse(result['ok'])
        self.assertIn('Contact support', result['hint'])
        self.assertNotIn('owner diagnostic', result['hint'])
        self.assertIn('numeric value', recovery_feedback('P2_REPLAY_NUMBER_INVALID')['message'])

    @patch('operations.automation.set_automation')
    def test_activation_readiness_failure_is_readable_in_both_modes(self,activate):
        from operations.models import AccountRuntimeControl
        activate.side_effect=ValidationError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
        for environment in ('demo','live'):
            self.account.environment=environment;self.account.save()
            response=self.client.post(f'/accounts/{self.account.pk}/automation/',{'action':'activate'},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
            self.assertEqual(response.status_code,409)
            self.assertIn('Activation did not complete.',response.json()['error'])
            self.assertIn('trading-readiness check',response.json()['error'])
            self.assertNotIn('P2_DEMO_',response.json()['error'])
        self.assertFalse(AccountRuntimeControl.objects.exists())
