from decimal import Decimal
from datetime import timedelta
from io import StringIO
from unittest.mock import patch
from django.test import TestCase,override_settings
from django.core.exceptions import ValidationError,PermissionDenied
from django.core.management import call_command
from django.utils import timezone
from . import test_commercial as fixtures
from .test_commercial import at
from .models import Invoice,DailyProfit,ProfitReview,LifetimeMembership,PaymentAdjustment,PackageVersion,BillingRun
from .commercial import calculate_day,choose_plan
from .services import settle_verified_invoice,entitlement
from .jobs import tick
from .transitions import request_change,prepare_change
from .adjustments import accept_review,record_refund,release_hold


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CompletionTests(TestCase):
    setUp=fixtures.CommercialTests.setUp
    joined=fixtures.CommercialTests.joined
    outcome=fixtures.CommercialTests.outcome

    def test_daily_job_catches_up_once_after_downtime(self):
        sub=self.joined();self.outcome(sub,50)
        result=tick(at=at(13),limit=20)
        self.assertEqual(result['errors'],0);self.assertEqual(sub.profit_days.count(),3)
        self.assertEqual(sub.invoices.filter(kind='profit').count(),1)
        tick(at=at(13),limit=20);self.assertEqual(sub.invoices.filter(kind='profit').count(),1)
        self.assertEqual(BillingRun.objects.count(),2)

    def test_incomplete_history_remains_pending_then_recovers(self):
        from reporting.models import CollectionProgress
        sub=self.joined();self.outcome(sub,50);CollectionProgress.objects.update(covered_until=at(11))
        tick(at=at(13));self.assertTrue(sub.profit_days.filter(status='pending').exists())
        self.assertFalse(sub.invoices.filter(kind='profit').exists())
        CollectionProgress.objects.update(covered_until=at(13));tick(at=at(13))
        self.assertFalse(sub.profit_days.filter(status='pending').exists())
        self.assertEqual(sub.invoices.filter(kind='profit').count(),1)

    def test_changed_unpaid_statement_is_held_and_corrected(self):
        sub=self.joined();outcome=self.outcome(sub,50)
        day=calculate_day(sub.pk,at(11).date(),at=at(12,1))
        outcome.net=25;outcome.save()
        calculate_day(sub.pk,day.day,at=at(12,2),recheck=True)
        day.invoice.refresh_from_db();self.assertTrue(day.invoice.review_required)
        self.assertEqual(day.invoice.amount,10)
        self.assertEqual(entitlement(sub,at(13))['state'],'paid')
        accept_review(self.root,day.correction_review.pk,'Reconciled broker correction')
        day.refresh_from_db();day.invoice.refresh_from_db()
        self.assertEqual(day.invoice.amount,5);self.assertFalse(day.invoice.review_required)

    def test_paid_statement_increase_issues_separate_bill_once(self):
        sub=self.joined();outcome=self.outcome(sub,50)
        day=calculate_day(sub.pk,at(11).date(),at=at(12,1))
        settle_verified_invoice(day.invoice_id,'daily-proof',Decimal(10),'USD',at(12,2))
        outcome.net=75;outcome.save();calculate_day(sub.pk,day.day,at=at(13),recheck=True)
        review=day.correction_review
        accept_review(self.root,review.pk,'Corrected costs');accept_review(self.root,review.pk,'Corrected costs')
        self.assertEqual(day.correction_invoices.count(),1)
        self.assertEqual(day.correction_invoices.get().amount,5)
        day.invoice.refresh_from_db();self.assertEqual(day.invoice.amount,10)

    def test_paid_reduction_requires_refund_evidence(self):
        sub=self.joined();outcome=self.outcome(sub,50)
        day=calculate_day(sub.pk,at(11).date(),at=at(12,1))
        settle_verified_invoice(day.invoice_id,'daily-proof',Decimal(10),'USD',at(12,2))
        outcome.net=25;outcome.save();calculate_day(sub.pk,day.day,at=at(13),recheck=True)
        with self.assertRaises(ValidationError):accept_review(self.root,day.correction_review.pk,'Corrected costs')
        record_refund(self.root,day.invoice_id,amount=Decimal(5),reference='refund-proof',reason='Corrected costs',refunded_at=timezone.now())
        accept_review(self.root,day.correction_review.pk,'Verified refund difference')
        self.assertEqual(PaymentAdjustment.objects.count(),1)

    def test_lost_evidence_does_not_mutate_settled_statement(self):
        from reporting.models import CollectionProgress
        sub=self.joined();self.outcome(sub,50);day=calculate_day(sub.pk,at(11).date(),at=at(12,1))
        CollectionProgress.objects.update(covered_until=at(11))
        calculate_day(sub.pk,day.day,at=at(13),recheck=True)
        with self.assertRaises(ValidationError):accept_review(self.root,day.correction_review.pk,'Missing history')
        CollectionProgress.objects.update(covered_until=at(13));calculate_day(sub.pk,day.day,at=at(13),recheck=True)
        accept_review(self.root,day.correction_review.pk,'History recovered')
        day.invoice.refresh_from_db();self.assertFalse(day.invoice.review_required)

    def test_refund_idempotency_limit_hold_and_release(self):
        sub=self.joined();invoice=sub.invoices.get(kind='joining');now=timezone.now()
        args=dict(amount=Decimal(10),reference='refund',reason='Verified external refund',refunded_at=now,revoke_access=True)
        a=record_refund(self.root,invoice.pk,**args);self.assertEqual(record_refund(self.root,invoice.pk,**args).pk,a.pk)
        sub.refresh_from_db();self.assertEqual(entitlement(sub)['state'],'expired')
        with self.assertRaises(ValidationError):record_refund(self.root,invoice.pk,**{**args,'reference':'too-much','amount':Decimal(100)})
        release_hold(self.root,sub.pk,'Resolved');sub.refresh_from_db();self.assertEqual(entitlement(sub)['state'],'paid')
        with self.assertRaises(PermissionDenied):release_hold(self.user,sub.pk,'Try')

    def test_profit_switch_waits_for_final_day_and_dues_then_starts_month_on_payment(self):
        sub=self.joined();self.outcome(sub,50)
        change=request_change(self.user,sub.pk,self.monthly.pk,4,at=at(11,13))
        self.assertEqual(change.state,'waiting');self.assertIn('UTC',change.explanation)
        tick(at=at(12,1));change.refresh_from_db();self.assertEqual(change.state,'waiting')
        invoice=sub.invoices.get(kind='profit');settle_verified_invoice(invoice.pk,'final-due',invoice.amount,'USD',at(12,2))
        change=prepare_change(change.pk,at=at(12,3));self.assertEqual(change.state,'payment')
        settle_verified_invoice(change.invoice_id,'new-month',Decimal(100),'USD',at(13,8))
        sub.refresh_from_db();self.assertEqual(sub.package_id,self.monthly.pk)
        self.assertEqual(sub.paid_through.day,13);self.assertEqual(sub.paid_through.hour,8)
        self.assertEqual(LifetimeMembership.objects.filter(owner=self.user).count(),1)

    def test_profit_switch_waits_for_open_positions(self):
        sub=self.joined();self.outcome(sub,50,state='OPEN')
        change=request_change(self.user,sub.pk,self.monthly.pk,4,at=at(11))
        change=prepare_change(change.pk,at=at(12));self.assertIn('remaining system positions',change.explanation)

    def test_monthly_paid_period_preserved_and_lifetime_rejoin_free(self):
        sub=self.joined()
        for day in (10,11):calculate_day(sub.pk,at(day).date(),at=at(12))
        change=request_change(self.user,sub.pk,self.monthly.pk,4,at=at(11))
        change=prepare_change(change.pk,at=at(12))
        settle_verified_invoice(change.invoice_id,'month',Decimal(100),'USD',at(12))
        sub.refresh_from_db();expiry=sub.paid_through
        rejoin=request_change(self.user,sub.pk,self.profit.pk,at=at(13))
        self.assertEqual(rejoin.state,'waiting');self.assertIsNone(rejoin.invoice_id)
        rejoin=prepare_change(rejoin.pk,at=expiry);self.assertEqual(rejoin.state,'completed')
        sub.refresh_from_db();self.assertEqual(sub.package_id,self.profit.pk)
        self.assertEqual(sub.invoices.filter(kind='joining').count(),1)

    def test_unpaid_superseded_invoice_cannot_later_grant_access(self):
        sub=choose_plan(self.user,self.monthly.pk,at=at(10));old=sub.invoices.get()
        request_change(self.user,sub.pk,self.profit.pk,at=at(11))
        with self.assertRaises(ValidationError):settle_verified_invoice(old.pk,'late',old.amount,'USD',at(12))

    def test_customer_cannot_run_jobs_refund_or_change_someone_else(self):
        sub=self.joined();self.client.force_login(self.other)
        self.assertEqual(self.client.get('/billing/processing/').status_code,403)
        self.assertEqual(self.client.get(f'/billing/subscriptions/{sub.pk}/change/').status_code,404)
        self.assertEqual(self.client.get(f'/billing/invoices/{sub.invoices.get().pk}/refund/').status_code,403)

    def test_worker_runs_bounded_iteration_and_no_sleep_after_final(self):
        with patch('billing.management.commands.billing_worker.tick',return_value={'orders_sent':0}) as run,patch('billing.management.commands.billing_worker.time.sleep') as sleep:
            call_command('billing_worker',iterations=1,stdout=StringIO())
            run.assert_called_once();sleep.assert_not_called()

    def test_explicit_paid_activation_is_scoped_and_never_part_of_settlement(self):
        from trading.models import TradingAccount
        from .activation import activate_selected
        sub=self.joined();invoice=sub.invoices.get()
        own=TradingAccount.objects.create(owner=self.user,label='Customer account',broker='Fixture',masked_login='***1')
        other=TradingAccount.objects.create(owner=self.other,label='Other customer',broker='Fixture',masked_login='***2')
        with patch('operations.automation.set_automation') as activate:
            with self.assertRaises(ValidationError):activate_selected(self.root,invoice.pk,[own.pk,other.pk])
            activate.assert_not_called()
            results=activate_selected(self.root,invoice.pk,[own.pk])
            activate.assert_called_once_with(self.root,own.pk,True)
            self.assertIn('Activation requested',results[0][1])

    def test_profit_corrections_remain_payable_after_switch_to_monthly(self):
        sub=self.joined();sub.package=self.monthly;sub.save(update_fields=['package'])
        invoice=Invoice.objects.create(subscription=sub,kind='profit_adjustment',amount=5,currency='USD',
            period_start=at(11),period_end=at(12),access_end=at(12),maximum_access_end=at(12))
        settle_verified_invoice(invoice.pk,'later-correction',Decimal(5),'USD',at(13))
        invoice.refresh_from_db();self.assertIsNotNone(invoice.paid_at)

    def test_pending_without_fill_time_blocks_change_and_later_settlement(self):
        sub=self.joined();outcome=self.outcome(sub,0,state='INCOMPLETE')
        outcome.opened_at=None;outcome.closed_at=None;outcome.save()
        change=request_change(self.user,sub.pk,self.monthly.pk,4,at=at(11))
        change=prepare_change(change.pk,at=at(12))
        self.assertEqual(change.state,'waiting');self.assertIn('pending orders',change.explanation)
        outcome.state='NO_TRADE';outcome.save()
        for day in (10,11):calculate_day(sub.pk,at(day).date(),at=at(12))
        change=prepare_change(change.pk,at=at(12));self.assertEqual(change.state,'payment')
        outcome.state='OPEN';outcome.opened_at=at(12);outcome.save()
        with self.assertRaises(ValidationError):
            settle_verified_invoice(change.invoice_id,'late-pending-fill',Decimal(100),'USD',at(13))
        change.invoice.refresh_from_db();self.assertIsNone(change.invoice.paid_at)
