from django.test import SimpleTestCase
from .account_messages import health_message


class RecoveryMessageTests(SimpleTestCase):
    def test_timeout_and_terminal_identity_messages_are_readable(self):
        for code in ('ACCOUNT_CONFIG_CHECK_TIMEOUT','ACCOUNT_TERMINAL_PROBE_TIMEOUT',
                     'ACCOUNT_TERMINAL_UPDATE_RECOVERY_UNCONFIRMED','TERMINAL_PATH_MISMATCH'):
            text=health_message('Needs attention',code,None,False)
            self.assertTrue(text)
            self.assertNotIn(code,text)
            self.assertNotEqual(text,'Review account status for the next recovery step.')


class AccountMessagesTests(SimpleTestCase):
    def test_failed_recovery_explains_stopped_state_action_and_conditional_resume(self):
        for fresh in (False, True):
            text=health_message('Needs attention','ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED','PRODUCT_GRANT_UNAVAILABLE',fresh)
            self.assertIn('Trading is stopped because automatic recovery failed',text)
            self.assertIn('Choose Resume trading',text)
            self.assertIn('only after the checks pass',text)
            self.assertNotIn('ACCOUNT_',text);self.assertNotIn('PRODUCT_',text)

    def test_unknown_failure_has_action_without_exposing_private_error(self):
        for state in ('Needs attention','Execution paused'):
            text=health_message(state,'PRIVATE_CODE','private credentials',True)
            self.assertIn('Choose Resume trading',text)
            self.assertNotIn('private',text);self.assertNotIn('PRIVATE_CODE',text)

    def test_active_recovery_does_not_request_repeated_manual_resume(self):
        for state in ('Recovering connection','Waiting for recovery','Waiting for gateway'):
            text=health_message(state,'ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED','PRODUCT_GRANT_UNAVAILABLE',True)
            self.assertNotIn('Choose Resume',text)
            self.assertTrue('Wait' in text or 'automatically' in text)

    def test_stale_runtime_error_does_not_hide_current_startup_problem(self):
        text=health_message('Needs attention','ACCOUNT_PORTABLE_START_NOT_CONFIRMED','PRODUCT_GRANT_UNAVAILABLE',False)
        self.assertIn('MT5 startup',text);self.assertNotIn('PRODUCT_',text)

    def test_fresh_failure_and_unknown_codes_are_human_readable(self):
        self.assertIn('trading service',health_message('Needs attention','OLD','PRODUCT_GRANT_UNAVAILABLE',True))
        self.assertNotIn('SECRET_INTERNAL_CODE',health_message('Needs attention','SECRET_INTERNAL_CODE',None,False))

    def test_listening_or_disabled_never_repeats_an_old_failure(self):
        for state in ('Listening for signals','Disabled'):
            self.assertEqual(health_message(state,'PRODUCT_GRANT_UNAVAILABLE',None,False),'')

    def test_waiting_explains_automatic_recheck(self):
        self.assertIn('automatically',health_message('Waiting for MT5','WAITING_FOR_BROKER_RECOVERY',None,False))
