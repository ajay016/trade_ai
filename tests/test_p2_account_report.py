from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.services.p2_account_report import build, render, saved


class AccountReportTests(TestCase):
    def test_missing_results_are_unknown_not_zero_profit(self):
        page = render({}, {}, datetime.now(UTC))
        self.assertIn('Not measured', page)
        self.assertIn('Not configured or collected', page)
        self.assertIn('not a live monitor', page)
        self.assertNotIn('$0', page)

    def test_untrusted_display_escaped_and_private_fields_excluded(self):
        page = render({'api_hash': 'PRIVATE_KEY'},
                      {'state': '<script>alert(1)</script>', 'login': 'PRIVATE_LOGIN',
                       'raw_message': 'PRIVATE_BODY', 'orders_sent': 0}, datetime.now(UTC))
        self.assertNotIn('<script>', page)
        self.assertIn('&lt;script&gt;', page)
        for secret in ('PRIVATE_KEY', 'PRIVATE_LOGIN', 'PRIVATE_BODY'):
            self.assertNotIn(secret, page)

    def test_build_is_repeatable_local_and_does_not_mutate_inputs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp); (root/'pyproject.toml').touch()
            source = root/'data/p2/reports/demo_shadow.json'
            source.parent.mkdir(parents=True)
            payload = '{"state":"STOPPED","orders_sent":0}'
            source.write_text(payload)
            path = build(root)
            self.assertEqual(path, build(root))
            self.assertEqual(source.read_text(), payload)
            self.assertIn('STOPPED', path.read_text(encoding='utf-8'))
            self.assertFalse(path.with_suffix('.tmp').exists())

    def test_invalid_saved_report_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp); path = root/'data/p2/reports/bad.json'
            path.parent.mkdir(parents=True); path.write_text('[]')
            with self.assertRaises(ValueError): saved(root, 'reports/bad.json')

    def test_native_account_fields_are_labeled_and_escaped(self):
        page = render({}, {}, datetime.now(UTC), {'status': 'P2_DEMO_ACCOUNT_INSPECTED',
                      'balance_usd': '100', 'tracked_commission_usd': '-0.20',
                      'error': '<script>private</script>', 'account_number': 'DO_NOT_SHOW'})
        self.assertIn('Owner-selected starting balance', page)
        self.assertIn('Tracked broker commission (signed USD)', page)
        self.assertIn('-0.20', page)
        self.assertNotIn('<script>', page)
        self.assertNotIn('DO_NOT_SHOW', page)

    def test_controller_approval_and_costs_are_visible_not_live_claim(self):
        page = render({}, {}, datetime.now(UTC), controller={
            'state': 'STOPPED', 'last_reconciled_at': '2026-09-18T00:00:00+00:00',
            'tracked_commission_usd': '-0.2', 'mode': '<unsafe>', 'account_key': 'PRIVATE'}, approved=True)
        self.assertIn('Demo limits — approved', page)
        self.assertIn('-0.2', page)
        self.assertIn('&lt;unsafe&gt;', page)
        self.assertNotIn('PRIVATE', page)
        self.assertIn('does not prove the process is currently running', page)

    def test_controller_rejections_and_version_visible_and_escaped(self):
        page=render({}, {}, datetime.now(UTC), controller={
            'controller_version':'message-delivery-2',
            'reasons':{'UNRECOGNIZED_SIGNAL_FOOTER':4},
            'last_message_decision':{'outcome':'<unsafe>', 'parse_reason':'UNRECOGNIZED_SIGNAL_FOOTER'}})
        self.assertIn('message-delivery-2',page)
        self.assertIn('UNRECOGNIZED_SIGNAL_FOOTER',page)
        self.assertIn('&lt;unsafe&gt;',page)
        self.assertNotIn('<unsafe>',page)
