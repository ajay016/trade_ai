"""Cashflow recovery never submits orders or resets original loss anchors."""
from datetime import datetime, timezone
from decimal import Decimal as D
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

from trading_app.p2.demo.account_movements import reconcile


class MovementTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.now = datetime(2026, 9, 28, tzinfo=timezone.utc)
        self.deals = []
        source = Bag(module=Bag(history_deals_get=lambda *args: self.deals), check_identity=lambda: None)
        self.broker = Bag(path=Path(temp.name)/'native.json', source=source, clock=lambda: self.now,
                          account_key=lambda: 'bound-account', permit=None, review_account_movements=True)
        self.state = dict(started_at='2026-09-18T00:00:00+00:00', starting_balance='100', attempts={})

    def deal(self, ticket, kind, amount, **extra):
        return Bag(ticket=ticket, type=kind, profit=amount, commission=0, swap=0, fee=0,
                   time_msc=int(self.now.timestamp()*1000)-1000, **extra)

    def check(self, balance='390.46', closed='-41.16', known=()):
        return reconcile(self.broker, self.state, balance, D(closed), set(known))

    def add_actual_case(self):
        self.deals = [self.deal(1, 2, '341.16'), self.deal(2, 0, '0'), self.deal(3, 1, '-9.54')]

    def test_real_shape_reconciles_idempotently_without_anchor_reset(self):
        self.add_actual_case()
        self.assertEqual(self.check(), (D('341.16'), D('-9.54'), D('9.54')))
        before=self.broker.path.with_suffix('.movements.json').read_bytes()
        self.broker.review_account_movements=False
        self.assertEqual(self.check(), (D('341.16'), D('-9.54'), D('9.54')))
        self.assertEqual(before,self.broker.path.with_suffix('.movements.json').read_bytes())
        self.assertEqual(self.state['starting_balance'],'100')

    def test_new_events_need_explicit_disarmed_resume(self):
        self.add_actual_case();self.broker.review_account_movements=False
        with self.assertRaisesRegex(ValueError,'REQUIRE_RESUME'):self.check()
        self.broker.review_account_movements=True;self.broker.permit=object()
        with self.assertRaisesRegex(ValueError,'REQUIRE_RESUME'):self.check()

    def test_unexplained_difference_still_blocks(self):
        self.add_actual_case()
        with self.assertRaisesRegex(ValueError,'UNRECONCILED_BALANCE'):self.check('400')

    def test_missing_or_duplicate_history_blocks(self):
        self.deals=None
        with self.assertRaisesRegex(ValueError,'HISTORY_UNAVAILABLE'):self.check()
        d=self.deal(1,2,'341.16');self.deals=[d,d]
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):self.check()

    def test_pre_anchor_deposit_not_counted_twice(self):
        self.add_actual_case();old=self.deal(4,2,100);old.time_msc=0;self.deals.append(old)
        self.assertEqual(self.check()[0],D('341.16'))

    def test_controller_deals_never_reclassified_as_external(self):
        for extra in ({'magic':26091801},{'position_id':500},{'order':600}):
            self.state['attempts']={'x':dict(position_id=500,order_ticket=600)}
            self.deals=[self.deal(1,1,'290.46',**extra)]
            with self.assertRaisesRegex(ValueError,'UNMAPPED_CONTROLLER'):self.check()

    def test_known_tickets_excluded_and_required_in_history(self):
        self.add_actual_case();self.deals.append(self.deal(4,1,'-41.16',magic=26091801))
        self.assertEqual(self.check(known=[4])[1],D('-9.54'))
        with self.assertRaisesRegex(ValueError,'HISTORY_INCOMPLETE'):self.check(known=[4,5])

    def test_changed_or_truncated_previously_admitted_events_block(self):
        self.add_actual_case();self.check();self.deals.pop()
        with self.assertRaisesRegex(ValueError,'HISTORY_CHANGED'):self.check('400')

    def test_withdrawals_are_cash_and_profits_do_not_erase_losses(self):
        self.deals=[self.deal(1,2,-10),self.deal(2,1,-5),self.deal(3,0,20)]
        self.assertEqual(self.check('105','0'),(D('-10'),D('15'),D('5')))

    def test_unsupported_nonzero_movements_and_wrong_binding_block(self):
        self.deals=[self.deal(1,5,'290.46')]
        with self.assertRaisesRegex(ValueError,'UNSUPPORTED'):self.check()
        self.add_actual_case();self.check();self.broker.account_key=lambda:'other'
        with self.assertRaisesRegex(ValueError,'BINDING_CHANGED'):self.check()

    def test_halted_cli_reports_saved_cause_without_automatic_recovery(self):
        from trading_app.services import p2_demo_run as cli
        report = self.broker.path.with_name('report.json')
        report.write_text(json.dumps({'last_error':'P2_DEMO_UNRECONCILED_BALANCE_CHANGE'}))
        output = StringIO()
        with patch.object(cli,'run',side_effect=ValueError('P2_DEMO_HALTED')) as run, \
                patch.object(cli,'paths',return_value={'report':report}), \
                patch.object(cli,'record_error'), redirect_stdout(output):
            self.assertEqual(cli.main(['run']),2)
        self.assertIn('saved cause=P2_DEMO_UNRECONCILED_BALANCE_CHANGE',output.getvalue())
        self.assertIn('p2_demo_run resume',output.getvalue())
        self.assertEqual(run.call_count,1)
