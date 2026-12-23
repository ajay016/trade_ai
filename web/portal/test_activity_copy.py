from types import SimpleNamespace
from django.template.loader import render_to_string
from django.test import SimpleTestCase
from portal.activity_copy import activity_label, activity_guidance


class ActivityCopyTests(SimpleTestCase):
    def test_stop_revision_history_distinguishes_repeat_and_changed_protection(self):
        self.assertIn('unchanged', activity_label('P2_STOP_EDIT_DUPLICATE'))
        self.assertIn('protection changed', activity_label('GROUP_81_TP2_AMEND_SL_P2_STOP_EDIT_TARGET_CHANGED'))
        self.assertIn('expired', activity_label('P2_STOP_EDIT_EXPIRED'))
        self.assertIn('pip limit', activity_label('PROVIDER_STOP_DISTANCE_EXCEEDED'))

    def test_position_receipt_identifies_group_leg_and_broker_result(self):
        self.assertEqual(activity_label('GROUP_22662_TP3_MOVE_SL_TO_ENTRY_CONFIRMED'),
                         'Signal 22662 · TP3 · Move stop to entry · Broker action confirmed')
        self.assertIn('instruction expired', activity_label('GROUP_22662_TP2_AMEND_SL_P2_MANAGEMENT_EXPIRED'))
    def test_compound_stop_and_entry_history(self):
        self.assertIn('stop-loss change confirmed', activity_label('TP1_SL_CONFIRMED'))
        self.assertIn('broker distance rules', activity_label('TP2_SL_P2_MANAGEMENT_STOP_DISTANCE'))
        self.assertIn('New entry blocked', activity_label('P2_PROVISIONAL_PRECEDING_SL_NOT_CONFIRMED'))

    def test_closed_trade_message_explains_no_update_needed(self):
        self.assertIn('already closed; no update was needed',activity_label('ALREADY_CLOSED'))

    def test_rejected_stop_check_explains_no_update_without_claiming_halt(self):
        self.assertIn('closed at market',activity_label('ENTRY_STOP_CROSSED_CLOSE_CONFIRMED'))
        self.assertIn('no update was sent',activity_label('P2_MANAGEMENT_CHECK_REJECTED'))
        for code in ('P2_MANAGEMENT_CHECK_REJECTED','P2_MANAGEMENT_STOP_DISTANCE','P2_MANAGEMENT_FROZEN'):
            self.assertNotIn('P2_',activity_label(code))
            self.assertIn('do not assume the stop moved',activity_guidance(code))

    def test_unfunded_entry_explains_reason_without_promising_replay(self):
        for code,word in (('P2_ACCOUNT_EQUITY_NOT_POSITIVE','equity'),
                          ('P2_ACCOUNT_FREE_MARGIN_NEGATIVE','margin')):
            self.assertIn(word,activity_label(code))
            self.assertNotIn('P2_',activity_label(code))
            self.assertIn('does not add funds or replay missed signals',activity_guidance(code))

    def test_unknown_values_are_not_echoed_or_misreported_as_success(self):
        for value in ('NEW_PRIVATE_CODE', '/private/secret', '<script>secret</script>', {'secret': 1}):
            label=activity_label(value)
            self.assertNotIn('secret',label)
            self.assertNotIn('confirmed',label)
        self.assertEqual(activity_label('done'),'Processing recorded')
        self.assertEqual(activity_label('FILLED'),'Fill recorded')

    def test_customer_incident_has_action_but_no_internal_diagnostics(self):
        item=dict(account='fixture',account_label='Example account',code='BROKER_UNCONFIRMED',
                  operation='modify',broker_retcode=10031,correlation_id='private-reference',retryable=True)
        for root in (False,True):
            html=render_to_string('portal/incident_history.html',{
                'observations':{'observations':[item]},'request':SimpleNamespace(user=SimpleNamespace(is_superuser=root))})
            self.assertIn('The broker result needs verification',html)
            self.assertIn('/accounts/fixture/',html)
            self.assertIn('Resume trading',html)
            self.assertEqual('BROKER_UNCONFIRMED' in html,root)
            self.assertEqual('private-reference' in html,root)
            self.assertEqual('10031' in html,root)

    def test_expired_update_does_not_claim_controller_halted(self):
        self.assertIn('does not mean the controller stopped',activity_guidance('MANAGEMENT_EXPIRED'))
