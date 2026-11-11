from types import SimpleNamespace
from django.template.loader import render_to_string
from django.test import SimpleTestCase
from portal.activity_copy import activity_label, activity_guidance


class ActivityCopyTests(SimpleTestCase):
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
