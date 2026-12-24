from datetime import datetime, timedelta, timezone as utc
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings
from tests.trial_fixtures import active_trial, trial_host
from .commercial import choose_plan, configure_policy, publish_package, record_payment, payment_balance, cancel_subscription, calculate_day, set_customer_rate
from .models import PackageVersion, BillingPolicy, Subscription, Invoice, ManualPayment, DailyProfit
from .services import issue_invoice, settle_verified_invoice, entitlement, grant_trial
from .maintenance import renewals

def at(day,hour=0):return datetime(2026,11,day,hour,tzinfo=utc.utc)


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CommercialTests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.root=U.objects.create_superuser('owner','owner@example.test','fixture-pass')
        self.user=U.objects.create_user('customer','customer@example.test','fixture-pass')
        self.other=U.objects.create_user('other','other@example.test','fixture-pass')
        self.monthly=PackageVersion.objects.create(name='Monthly',mode='bundle',bundle_size=4,price=100)
        self.profit=publish_package(self.root,name='Profit',version=1,mode='bundle',bundle_size=4,price=50,currency='USD',billing_type='profit_share',share_percent=20,minimum_profit=10)

    def test_owner_edits_catalogue_and_preserves_customer_terms(self):
        sub = choose_plan(self.user, self.monthly.pk)
        original_invoice = sub.invoices.get()
        for plan in (self.monthly, self.profit):
            url = f'/packages/{plan.pk}/edit/'
            self.client.force_login(self.user)
            self.assertEqual(self.client.get(url).status_code, 403)
            data = dict(name=plan.name+' Plus', price='75.00', currency='USD', bundle_size=2, mode='fixed',
                        share_percent='25', minimum_profit='12')
            self.assertEqual(self.client.post(url, data).status_code, 403)
            self.client.force_login(self.root)
            self.assertContains(self.client.get(url), plan.name)
            self.assertRedirects(self.client.post(url, data), '/packages/', fetch_redirect_response=False)
            revised = PackageVersion.catalogue_record(plan.pk)
            self.assertEqual((revised.version, revised.name, revised.active, revised.bundle_size, revised.price),
                             (1, data['name'], True, 2, 75))
            self.assertEqual(revised.pk == plan.pk, plan.billing_type == 'profit_share')
            self.assertRedirects(self.client.post(url, data), '/packages/', fetch_redirect_response=False)
            self.assertEqual(self.client.post(url, dict(data, currency='USDT')).status_code, 400)
            self.assertContains(self.client.get(url), '<option value="USD" selected>USD</option>', html=True)
        self.assertEqual(len(self.client.get('/api/v1/packages/').json()['packages']), 2)
        sub.refresh_from_db()
        original_invoice.refresh_from_db()
        self.assertEqual((sub.package_id, sub.package.price, original_invoice.amount), (self.monthly.pk, 100, 100))

    def test_package_api_create_accepts_only_usd(self):
        self.client.force_login(self.root)
        data = dict(name='Team', price='10', mode='fixed', bundle_size=2)
        for currency in ('USDT', 'EUR', ''):
            result = self.client.post('/api/v1/packages/', dict(data, currency=currency), content_type='application/json')
            self.assertEqual(result.status_code, 400)
        result = self.client.post('/api/v1/packages/', dict(data, currency='USD'), content_type='application/json')
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json()['package']['currency'], 'USD')

    def test_owner_allowance_screen_updates_future_quote_and_records_history(self):
        from django.utils import timezone
        now = timezone.now()
        sub = choose_plan(self.user, self.monthly.pk)
        invoice = sub.invoices.get()
        settle_verified_invoice(invoice.pk, 'synthetic-seat-test', invoice.amount, invoice.currency, now)
        url = f'/users/{self.user.public_id}/billing/'
        data = dict(action='allowance', slots='8', previous_slots='4', reason='Two bundles requested')
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.client.force_login(self.user)
        self.assertEqual(self.client.post('/billing/', data).status_code, 403)
        self.client.force_login(self.root)
        self.assertContains(self.client.get(url), 'Edit account allowance')
        self.assertEqual(self.client.post(url, dict(data,slots='5')).status_code, 400)
        self.assertContains(self.client.post(url, data), 'Account allowance updated')
        self.assertEqual(self.client.post(url, data).status_code, 400)
        sub.refresh_from_db()
        invoice.refresh_from_db()
        self.assertEqual((sub.slots, sub.package.cost(sub.slots), invoice.amount), (8, 200, 100))

    def test_fixed_tiers_validate_selection_invoice_and_entitlement(self):
        for size, price in [(1,110),(2,150),(4,200),(6,250),(8,300),(10,320)]:
            offer = PackageVersion.objects.create(name=f'Up to {size}', mode='fixed', bundle_size=size, price=price)
            for count in (1, size):
                self.assertEqual(offer.cost(count), price)
            with self.assertRaisesMessage(ValueError, 'Choose a larger package'):
                choose_plan(self.user, offer.pk, slots=size+1)
        self.assertFalse(Subscription.objects.filter(owner=self.user).exists())
        offer = PackageVersion.objects.get(mode='fixed', bundle_size=6)
        sub = choose_plan(self.user, offer.pk, slots=5, at=at(1))
        invoice = sub.invoices.get()
        self.assertEqual((sub.slots, invoice.amount), (6, 250))
        settle_verified_invoice(invoice.pk, 'fixed-proof', invoice.amount, 'USD', at(1))
        sub.refresh_from_db()
        self.assertEqual(entitlement(sub, at(2))['slots'], 6)
        self.assertEqual(self.monthly.cost(5), 200)

    def test_active_and_expired_trial_can_buy_published_profit_offer(self):
        from django.utils import timezone
        now = timezone.now()
        for user, days in ((self.user, 1), (self.other, -1)):
            sub = Subscription.objects.create(owner=user, package=self.monthly, trial_start=now-timedelta(days=7),
                                              trial_end=now+timedelta(days=days))
            self.client.force_login(user)
            response = self.client.post('/billing/offers/', {'package':self.profit.pk, 'accounts':1})
            self.assertRedirects(response, f'/billing/invoices/{sub.package_changes.get().invoice_id}/crypto/')
            self.assertEqual(sub.package_changes.get().invoice.amount, self.profit.price)
            self.assertIsNone(sub.package_changes.get().invoice.paid_at)

    def test_sales_enquiry_is_private_and_idempotent(self):
        from .models import SalesEnquiry
        self.client.force_login(self.user)
        for _ in range(2):
            self.client.post('/billing/sales/', {'accounts':20, 'message':'Private offer request'})
        self.assertEqual(SalesEnquiry.objects.filter(customer=self.user).count(), 1)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get('/billing/sales/'), 'Private offer request')
        self.client.post('/billing/sales/', {'enquiry':SalesEnquiry.objects.get().pk})
        self.assertIsNone(SalesEnquiry.objects.get().reviewed_at)

    def test_full_monthly_plan_prompts_upgrade_before_credentials(self):
        from trading.models import TradingAccount
        from django.utils import timezone
        four = PackageVersion.objects.create(name='Four', mode='fixed', bundle_size=4, price=200)
        six = PackageVersion.objects.create(name='Six', mode='fixed', bundle_size=6, price=250)
        Subscription.objects.create(owner=self.user, package=four, slots=4, paid_through=timezone.now()+timedelta(days=5))
        for number in range(4):
            TradingAccount.objects.create(owner=self.user, label=f'Test {number}', broker='Exness', environment='live')
        self.client.force_login(self.user)
        response = self.client.get('/accounts/new/', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertContains(response, 'USD 250.00')
        self.assertNotContains(response, 'name="password"')
        self.assertEqual(response.context['upgrade'], six)
        self.assertContains(response, '/billing/offers/?accounts=5')
        response = self.client.get('/billing/offers/?accounts=5')
        self.assertContains(response, 'Upgrade to Six')
        self.assertNotContains(response, 'Choose Four')
        self.assertFalse(Invoice.objects.filter(subscription__owner=self.user).exists())

    def joined(self):
        sub=choose_plan(self.user,self.profit.pk,slots=4,at=at(10))
        inv=sub.invoices.get()
        settle_verified_invoice(inv.pk,'joining-proof',inv.amount,'USD',at(10))
        sub.refresh_from_db()
        return sub

    def test_trial_one_slot_and_individual_duration(self):
        configure_policy(self.root,trial_days=9,trial_enabled=True,automatic_grace_days=1,max_extension_days=15)
        # Keep the simulated server heartbeat current at the post-lock capacity check.
        with patch('operations.capacity.timezone.now', return_value=at(10)):
            sub=active_trial(self.user,self.monthly,at=at(10))
        self.assertEqual(sub.slots,1);self.assertEqual(sub.trial_end,at(19))
        with self.assertRaises(ValidationError):grant_trial(self.root,self.other,self.monthly,2)
        self.assertEqual(entitlement(sub,at(11))['slots'],1)

    def test_paid_customer_cannot_obtain_trial(self):
        self.user.ever_paid_at=at(1);self.user.save()
        with self.assertRaises(ValidationError):choose_plan(self.user,self.monthly.pk,trial=True)

    def test_package_replacement_preserves_terms_and_rejects_invalid(self):
        new=publish_package(self.root,name='New Profit',mode='bundle',bundle_size=5,price=70,currency='USD',billing_type='profit_share')
        self.profit.refresh_from_db();self.assertFalse(self.profit.active)
        self.assertEqual(self.profit.price,50)
        with self.assertRaises(ValidationError):publish_package(self.root,name='Bad',mode='bundle',bundle_size=4,price=-1,billing_type='profit_share')
        new.refresh_from_db();self.assertTrue(new.active)

    def test_package_management_preserves_membership_and_excludes_inactive_offers(self):
        from .commercial import manage_package
        # Keep the simulated server heartbeat current at the post-lock capacity check.
        with patch('operations.capacity.timezone.now', return_value=at(10)):
            sub=active_trial(self.user,self.monthly,at=at(10))
        before=entitlement(sub,at(11))
        manage_package(self.root,self.monthly.pk,'deactivate')
        with self.assertRaises(ValidationError):
            choose_plan(self.other,self.monthly.pk,trial=True)
        sub.refresh_from_db()
        self.assertEqual(entitlement(sub,at(11)),before)
        from .payments import invoice_customer
        self.assertEqual(invoice_customer(self.root,self.user.public_id,self.monthly.pk,1).subscription_id,sub.pk)
        manage_package(self.root,self.monthly.pk,'activate')
        paid = choose_plan(self.other,self.monthly.pk)
        bill = paid.invoices.get()
        manage_package(self.root,self.monthly.pk,'delete')
        sub.refresh_from_db()
        bill.refresh_from_db()
        self.assertEqual(entitlement(sub,at(11)),before)
        self.assertEqual(bill.billed_package_id,self.monthly.pk)
        with self.assertRaisesMessage(ValidationError,'removed'):
            manage_package(self.root,self.monthly.pk,'activate')
        for action in ('activate','deactivate','delete'):
            with self.assertRaises(PermissionDenied):
                manage_package(self.user,self.monthly.pk,action)
            self.client.force_login(self.user)
            self.assertEqual(self.client.post(f'/packages/{self.monthly.pk}/{action}/').status_code,403)

    def test_package_management_profit_conflict_and_unused_delete(self):
        from .commercial import manage_package
        offer=publish_package(self.root,name='Profit v2',version=2,mode='bundle',bundle_size=4,
                              price=18,currency='USD',billing_type='profit_share')
        with self.assertRaisesMessage(ValidationError,'Another profit-sharing package'):
            manage_package(self.root,self.profit.pk,'activate')
        manage_package(self.root,offer.pk,'deactivate')
        manage_package(self.root,self.profit.pk,'activate')
        manage_package(self.root,offer.pk,'delete')
        self.assertFalse(PackageVersion.objects.filter(pk=offer.pk).exists())
        self.assertTrue(PackageVersion.objects.get(pk=self.profit.pk).active)

    def test_removing_a_reserved_package_preserves_history_and_get_only_confirms(self):
        from .models import SignupSelection
        # Historical selections still protect the original catalogue version.
        SignupSelection.objects.create(owner=self.user, package=self.monthly, trial=False)
        self.client.force_login(self.root)
        path=f'/packages/{self.monthly.pk}/delete/'
        self.assertContains(self.client.get(path),'Cancel')
        self.assertTrue(PackageVersion.objects.get(pk=self.monthly.pk).active)
        for _ in range(2):
            self.assertEqual(self.client.post(path,HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code,200)
        self.monthly.refresh_from_db()
        self.assertFalse(self.monthly.active)
        self.assertIsNotNone(self.monthly.removed_at)
        self.assertTrue(SignupSelection.objects.filter(package=self.monthly).exists())
        def ids(query=''):
            return [row['id'] for row in self.client.get('/api/v1/packages/'+query).json()['packages']]
        self.assertNotIn(str(self.monthly.pk),ids())
        self.assertIn(str(self.monthly.pk),ids('?plan_state=removed'))
        self.client.force_login(self.user)
        self.assertNotIn(str(self.monthly.pk),ids('?plan_state=removed'))

    def test_joining_is_once_and_not_monthly_renewed(self):
        sub=self.joined();self.assertIsNone(sub.paid_through)
        self.assertEqual(entitlement(sub,at(20))['state'],'paid')
        self.assertEqual(issue_invoice(sub.pk).kind,'joining')
        self.assertEqual(renewals(at=at(20))['issued'],0)
        self.assertEqual(sub.invoices.count(),1)

    def test_customer_cannot_record_payment(self):
        sub=choose_plan(self.user,self.monthly.pk,at=at(10))
        with self.assertRaises(PermissionDenied):record_payment(self.user,sub.invoices.get().pk,amount=Decimal(100),currency='USD',paid_at=at(10),method='cash',reference='x',at=at(11))

    def test_partial_payment_duplicate_and_full_payment(self):
        sub=choose_plan(self.user,self.monthly.pk,at=at(10));inv=sub.invoices.get()
        args=dict(amount=Decimal(40),currency='USD',paid_at=at(10),method='bank',reference='first',at=at(11))
        a=record_payment(self.root,inv.pk,**args)
        self.assertEqual(a.pk,record_payment(self.root,inv.pk,**args).pk)
        inv.refresh_from_db();self.assertIsNone(inv.paid_at);self.assertEqual(payment_balance(inv),60)
        record_payment(self.root,inv.pk,amount=Decimal(60),currency='USD',paid_at=at(11),method='cash',reference='second',at=at(12))
        sub.refresh_from_db();self.assertEqual(sub.paid_through,datetime(2026,12,11,tzinfo=utc.utc))
        self.assertEqual(ManualPayment.objects.count(),2)

    def test_reference_conflict_and_future_payment(self):
        sub=self.joined()
        inv=Invoice.objects.create(subscription=sub,kind='profit',period_start=at(11),period_end=at(12),access_end=at(12),maximum_access_end=at(12),amount=10,currency='USD',due_at=at(12,6))
        with self.assertRaises(ValidationError):record_payment(self.root,inv.pk,amount=Decimal(10),currency='USD',paid_at=at(13),method='bank',reference='future',at=at(12))
        self.assertFalse(ManualPayment.objects.exists())

    def test_daily_deadline_and_payment_restore(self):
        sub=self.joined()
        inv=Invoice.objects.create(subscription=sub,kind='profit',period_start=at(11),period_end=at(12),access_end=at(12),maximum_access_end=at(12),amount=5,currency='USD',due_at=at(12,6))
        self.assertEqual(entitlement(sub,at(12,5))['state'],'paid')
        self.assertEqual(entitlement(sub,at(12,6))['state'],'expired')
        record_payment(self.root,inv.pk,amount=Decimal(5),currency='USD',paid_at=at(12,7),method='crypto',reference='profit-paid',at=at(12,8))
        self.assertEqual(entitlement(sub,at(12,8))['state'],'paid')
        self.assertEqual(sub.profit_started_at,at(10))

    def test_cancellation_keeps_monthly_paid_access(self):
        sub=choose_plan(self.user,self.monthly.pk,at=at(10));inv=sub.invoices.get()
        settle_verified_invoice(inv.pk,'month',inv.amount,'USD',at(10))
        sub=cancel_subscription(self.user,sub.pk)
        self.assertEqual(entitlement(sub,at(20))['state'],'paid')
        self.assertEqual(renewals(at=datetime(2026,12,10,tzinfo=utc.utc))['issued'],0)
        with self.assertRaises(PermissionDenied):cancel_subscription(self.other,sub.pk)

    def test_profit_cancel_stops_new_access(self):
        sub=cancel_subscription(self.user,self.joined().pk)
        self.assertEqual(entitlement(sub,at(20))['state'],'expired')

    def outcome(self,sub,net,position=1,closed=at(11,12),state='CLOSED',currency='USD'):
        from trading.models import TradingAccount
        from reporting.models import AllocationOutcome, CollectionProgress
        account,_=TradingAccount.objects.get_or_create(owner=sub.owner,label='Synthetic',defaults={'broker':'Fixture','masked_login':'***1'})
        TradingAccount.objects.filter(pk=account.pk).update(created_at=at(10))
        CollectionProgress.objects.update_or_create(account=account,defaults={'covered_from':at(10),'covered_until':at(13),'status':'READY'})
        return AllocationOutcome.objects.create(account=account,attempt_key=str(position),signal_key='synthetic',allocation=1,
            symbol='XAUUSD',side='BUY',currency=currency,state=state,reason='ENTRY_EXIT_AND_COSTS_VERIFIED',broker_status='CLOSED',
            position_id=position,requested_volume='.02',entry_volume='.02',exit_volume='.02',net=net,
            opened_at=at(10,1),closed_at=closed,activity_at=closed,observed_at=at(12),ledger_digest='a'*64,deal_sources=['entry-'+str(position),'exit-'+str(position)])

    def test_daily_net_and_rerun_no_duplicate(self):
        sub=self.joined();self.outcome(sub,40);self.outcome(sub,-15,2)
        day=calculate_day(sub.pk,at(11).date(),at=at(12,1))
        self.assertEqual(day.net,25);self.assertEqual(day.invoice.amount,5)
        self.assertEqual(calculate_day(sub.pk,at(11).date(),at=at(12,2)).invoice_id,day.invoice_id)
        self.assertEqual(sub.invoices.filter(kind='profit').count(),1)

    def test_threshold_exact_and_no_carry(self):
        sub=self.joined();item=self.outcome(sub,10)
        day=calculate_day(sub.pk,at(11).date(),at=at(12,1));self.assertIsNone(day.invoice)
        self.outcome(sub,Decimal('10.01'),2,closed=at(12,1))
        day2=calculate_day(sub.pk,at(12).date(),at=at(13,1));self.assertEqual(day2.invoice.amount,Decimal('2.00'))

    def test_open_excluded_and_currency_missing_evidence_pending(self):
        sub=self.joined();self.outcome(sub,100,state='OPEN')
        day=calculate_day(sub.pk,at(11).date(),at=at(12,1));self.assertEqual(day.net,0)
        self.outcome(sub,30,2,closed=at(12,1),currency='EUR')
        day2=calculate_day(sub.pk,at(12).date(),at=at(13,1));self.assertEqual(day2.status,'pending');self.assertIsNone(day2.invoice)

    def test_missing_coverage_never_invoices(self):
        from reporting.models import CollectionProgress
        sub=self.joined();self.outcome(sub,50);CollectionProgress.objects.all().delete()
        day=calculate_day(sub.pk,at(11).date(),at=at(12,1))
        self.assertEqual(day.status,'pending');self.assertIsNone(day.invoice)

    def test_paid_profit_capacity_and_prospective_rate(self):
        sub=choose_plan(self.user,self.profit.pk,slots=1,at=at(10))
        self.assertEqual(sub.slots,4)
        inv=sub.invoices.get();settle_verified_invoice(inv.pk,'fee',inv.amount,'USD',at(10))
        sub.refresh_from_db();self.outcome(sub,50)
        with patch('billing.commercial.timezone.now',return_value=at(11,12)):
            set_customer_rate(self.root,sub.pk,Decimal(30))
        first=calculate_day(sub.pk,at(11).date(),at=at(12,1))
        self.assertEqual(first.rate,20)
        self.outcome(sub,50,2,closed=at(12,1))
        second=calculate_day(sub.pk,at(12).date(),at=at(13,1))
        self.assertEqual(second.rate,30);self.assertEqual(second.invoice.amount,15)

    def test_late_evidence_gets_six_hours_from_issue_not_immediate_suspension(self):
        sub=self.joined();self.outcome(sub,50)
        day=calculate_day(sub.pk,at(11).date(),at=at(12,8))
        self.assertEqual(day.invoice.due_at,at(12,14))
        self.assertEqual(entitlement(sub,at(12,8))['state'],'paid')
        self.assertEqual(entitlement(sub,at(12,14))['state'],'expired')

    def test_partial_manual_receipt_cannot_be_double_counted_by_provider(self):
        sub=choose_plan(self.user,self.monthly.pk,at=at(10));inv=sub.invoices.get()
        record_payment(self.root,inv.pk,amount=Decimal(40),currency='USD',paid_at=at(10),method='bank',reference='part',at=at(11))
        with self.assertRaises(ValidationError):settle_verified_invoice(inv.pk,'provider',100,'USD',at(11))
        inv.refresh_from_db();self.assertIsNone(inv.paid_at)

    def test_partial_receipt_correction_preserves_history_and_balance(self):
        from .commercial import void_partial_payment
        sub=choose_plan(self.user,self.monthly.pk,at=at(10));inv=sub.invoices.get()
        args=dict(amount=Decimal(40),currency='USD',paid_at=at(10),method='bank',reference='wrong-part',at=at(11))
        receipt=record_payment(self.root,inv.pk,**args)
        with self.assertRaises(PermissionDenied):void_partial_payment(self.user,receipt.pk,'Not received')
        void_partial_payment(self.root,receipt.pk,'Amount recorded by mistake')
        self.assertEqual(payment_balance(inv),100);self.assertEqual(ManualPayment.objects.count(),1)
        void_partial_payment(self.root,receipt.pk,'Amount recorded by mistake')
        self.assertEqual(payment_balance(inv),100)
        with self.assertRaises(ValidationError):record_payment(self.root,inv.pk,**args)
        paid=record_payment(self.root,inv.pk,amount=Decimal(100),currency='USD',paid_at=at(11),method='bank',reference='actual-payment',at=at(12))
        with self.assertRaises(ValidationError):void_partial_payment(self.root,paid.pk,'Cannot erase granted service')

    def test_partial_correction_screen_rejects_invalid_id_and_paid_invoice(self):
        sub=choose_plan(self.user,self.monthly.pk,at=at(10));inv=sub.invoices.get()
        self.client.force_login(self.root)
        path='/billing/invoices/'+str(inv.pk)+'/payment/'
        self.assertEqual(self.client.post(path,{'action':'void','payment_id':'bad','reason':'test'}).status_code,400)
        paid=record_payment(self.root,inv.pk,amount=Decimal(100),currency='USD',paid_at=at(11),method='bank',reference='paid',at=at(12))
        response=self.client.post(path,{'action':'void','payment_id':paid.pk,'reason':'test'})
        self.assertContains(response,'already granted paid access',status_code=400)

    def test_unpaid_quote_leaves_one_explicit_trial_available(self):
        sub = choose_plan(self.user, self.monthly.pk, slots=4)
        invoice = sub.invoices.get()
        self.client.force_login(self.user)
        self.assertContains(self.client.get('/billing/offers/'), 'Request free trial')
        self.assertEqual(self.client.post('/billing/offers/', {'package':'trial', 'accounts':1}).status_code, 302)
        from .trials import decide
        trial_host(self.root)
        self.assertIsNone(Subscription.objects.get(pk=sub.pk).trial_start)
        decide(self.root,self.user.trial_request.pk,'approve')
        sub.refresh_from_db()
        self.assertEqual(entitlement(sub)['slots'], 1)
        self.assertEqual(sub.slots, 4)
        self.assertEqual(sub.invoices.get().pk, invoice.pk)
        self.assertContains(self.client.get('/billing/offers/'), '<button disabled>Trial active</button>', html=True)
        with self.assertRaises(ValidationError):
            choose_plan(self.user, self.monthly.pk, trial=True)

    def test_trial_can_prepare_paid_bundle_invoice_without_early_access(self):
        from .commercial import request_paid_access
        from django.utils import timezone
        sub=active_trial(self.user,self.monthly)
        inv=request_paid_access(self.user,sub.pk,3)
        sub.refresh_from_db();self.assertEqual(sub.slots,4)
        self.assertEqual(entitlement(sub)['slots'],1);self.assertEqual(inv.amount,100)
        self.assertEqual(request_paid_access(self.user,sub.pk,3).pk,inv.pk)
        settle_verified_invoice(inv.pk,'paid-bundle',100,'USD',timezone.now())
        sub.refresh_from_db();self.assertEqual(entitlement(sub)['slots'],4)

    def test_daily_details_are_private_and_hide_internal_evidence(self):
        sub=self.joined();self.outcome(sub,50)
        day=calculate_day(sub.pk,at(11).date(),at=at(12,1))
        self.client.force_login(self.user)
        page=self.client.get('/billing/days/'+str(day.pk)+'/')
        self.assertContains(page,'Positions included');self.assertContains(page,'Synthetic')
        self.assertNotContains(page,'a'*64)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get('/billing/days/'+str(day.pk)+'/').status_code,404)

    def test_customer_cannot_view_others_or_settings(self):
        self.joined();self.client.force_login(self.other)
        self.assertEqual(self.client.get('/users/'+str(self.user.public_id)+'/billing/').status_code,403)
        self.assertEqual(self.client.get('/packages/settings/').status_code,403)
        self.assertNotContains(self.client.get('/billing/'),'Profit</strong>')

    def test_root_configuration_and_payment_pages(self):
        sub=self.joined();self.client.force_login(self.root)
        self.assertRedirects(self.client.get('/packages/settings/'),'/packages/free-trial/')
        self.assertRedirects(self.client.get('/packages/settings/?type=profit_share'),'/packages/profit-sharing/')
        self.assertContains(self.client.get('/users/'+str(self.user.public_id)+'/billing/'),'customer@example.test')
        self.assertContains(self.client.get('/billing/invoices/'+str(sub.invoices.get().pk)+'/payment/'),'This invoice is paid')

    def test_separate_policy_writes_and_owner_access(self):
        self.client.force_login(self.root)
        trial='/packages/free-trial/'
        monthly='/packages/monthly/'
        self.assertEqual(self.client.post(monthly,{'automatic_grace_days':3,'max_extension_days':9}).status_code,200)
        self.assertEqual(self.client.post(trial,{'trial_days':12,'trial_account_limit':2,'automatic_grace_days':0}).status_code,200)
        policy=BillingPolicy.objects.get(pk=1)
        self.assertEqual((policy.trial_enabled,policy.trial_days,policy.automatic_grace_days),(False,12,3))
        self.assertEqual(policy.trial_account_limit, 2)
        self.assertEqual(self.client.post(trial,{'trial_days':12,'trial_account_limit':0}).status_code,400)
        self.assertEqual(self.client.post(trial,{'trial_days':12,'trial_account_limit':1001}).status_code,400)
        self.assertEqual(self.client.post(monthly,{'automatic_grace_days':10,'max_extension_days':2}).status_code,400)
        self.assertEqual(self.client.post(trial,{'trial_days':0}).status_code,400)
        policy.refresh_from_db()
        self.assertEqual((policy.trial_days,policy.max_extension_days),(12,9))
        self.client.force_login(self.user)
        for url in (trial,monthly,'/packages/profit-sharing/'):
            self.assertEqual(self.client.get(url).status_code,403)
            self.assertEqual(self.client.post(url,{}).status_code,403)

    def test_scoped_policy_commands_and_catalogue_links(self):
        import io
        from django.core.management import call_command
        for args in [('monthly-grace','--grace-days','3','--max-extension-days','12'),
                     ('trial-settings','--trial-enabled','no','--trial-days','8','--account-limit','3')]:
            call_command('product_billing','--owner',self.root.username,*args,stdout=io.StringIO())
        policy=BillingPolicy.objects.get(pk=1)
        self.assertEqual((policy.trial_days,policy.trial_enabled,policy.automatic_grace_days,policy.max_extension_days),(8,False,3,12))
        self.assertEqual(policy.trial_account_limit, 3)
        self.client.force_login(self.root)
        for kind,package in [('monthly',self.monthly),('profit_share',self.profit)]:
            rows=self.client.get('/api/v1/packages/',{'plan_type':kind}).json()['packages']
            self.assertEqual([row['id'] for row in rows],[str(package.pk)])

    def test_profit_editor_owns_package_type_and_shows_published_terms(self):
        self.client.force_login(self.root)
        result=self.client.post('/packages/profit-sharing/',{
            'name':'Shared returns','version':1,'price':'18.00','currency':'USD','bundle_size':4,
            'share_percent':'15','minimum_profit':'10','billing_type':'monthly','mode':'per_account'})
        self.assertContains(result,'Package saved')
        package=PackageVersion.objects.get(name='Shared returns')
        self.assertEqual((package.billing_type,package.mode,package.bundle_size),('profit_share','bundle',4))
        self.assertEqual(PackageVersion.objects.filter(active=True,billing_type='profit_share').count(),1)

    def test_trial_screen_explains_empty_catalogue(self):
        PackageVersion.objects.update(active=False)
        self.client.force_login(self.root)
        self.assertContains(self.client.get('/packages/free-trial/'),'Awaiting package')
