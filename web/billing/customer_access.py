"""Owner-managed privileges, separate from authentication and cash receipts."""
from datetime import timedelta
from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models.functions import Lower
from django.utils import timezone
from .models import BillingAudit, CustomerAccessGrant, CryptoCheckout, Invoice, ManualPayment, Subscription
from .services import root_required


REGISTRATION_ACCESS_STATES = ('trial', 'paid', 'grace', 'complimentary')


def registered_customers(kind=None):
    customers = get_user_model().objects.filter(
        is_active=True, is_superuser=False, is_staff=False, signup_pending=False).exclude(email='')
    if kind == CustomerAccessGrant.SANDBOX:
        return customers.filter(models.Q(team_membership__isnull=True) |
                                models.Q(team_membership__accepted_at__isnull=False,
                                         email_verified_at__isnull=False))
    return customers.filter(team_membership__isnull=True)


def grant_for(owner, kind):
    if not owner.is_active or owner.is_superuser or not owner.email_verified_at:
        return None
    grants = CustomerAccessGrant.objects.filter(email=owner.email.lower(), kind=kind, ended_at=None)
    if kind == CustomerAccessGrant.SANDBOX:
        grants = grants.filter(tester=owner)
    return grants.first()


@transaction.atomic
def set_membership(actor, kind, email, *, add, customer_id=None):
    root_required(actor)
    if kind not in dict(CustomerAccessGrant.KINDS):
        raise ValidationError('Choose an existing access list.')
    email = forms.EmailField(max_length=254).clean(email).lower()
    current = CustomerAccessGrant.objects.filter(kind=kind, email=email, ended_at=None)
    if add:
        tester = None
        if kind == CustomerAccessGrant.SANDBOX:
            registered = registered_customers(kind).select_for_update(of=("self",)).filter(email__iexact=email)
            if customer_id is not None:
                registered = registered.filter(pk=customer_id)
            tester = registered.first()
            if not tester:
                raise ValidationError('Select a registered customer to add as a sandbox tester.')
        current.get_or_create(tester=tester, defaults={'kind':kind, 'email':email, 'created_by':actor})
    else:
        current.update(ended_at=timezone.now(), ended_by=actor)


def tester_for_invoice(invoice, env):
    if env != 'sandbox':
        return None
    sub = invoice.subscription
    grant = grant_for(sub.owner, CustomerAccessGrant.SANDBOX)
    if not grant:
        return None
    # A pilot cannot convert an existing cash customer's invoices into test access.
    if sub.invoices.filter(paid_at__isnull=False).exclude(payment_reference__startswith='sandbox:').exists():
        return None
    return grant


def sandbox_controls_enabled():
    return settings.NOWPAYMENTS_ENABLED and settings.NOWPAYMENTS_ENVIRONMENT == 'sandbox'


def sandbox_checkouts():
    """Owner queue and simulation share the same current enrollment and cash exclusions."""
    grants = CustomerAccessGrant.objects.filter(
        kind=CustomerAccessGrant.SANDBOX, ended_at=None,
        tester_id=models.OuterRef('invoice__subscription__owner_id'),
        email=Lower(models.OuterRef('invoice__subscription__owner__email')))
    cash = Invoice.objects.filter(subscription_id=models.OuterRef('invoice__subscription_id'),
                                   paid_at__isnull=False).exclude(payment_reference__startswith='sandbox:')
    return (CryptoCheckout.objects.filter(
        provider='nowpayments', environment='sandbox', provider_invoice_id__isnull=False,
        invoice__paid_at=None, invoice__review_required=False, invoice__subscription__payment_hold=False,
        invoice__subscription__owner__is_active=True, invoice__subscription__owner__is_superuser=False,
        invoice__subscription__owner__email_verified_at__isnull=False,
        amount=models.F('invoice__amount'), currency=models.F('invoice__currency'),
    ).exclude(provider_invoice_id='').exclude(state__in=('paid', 'sandbox_verified', 'test_settled'))
        .filter(~models.Exists(cash))
        .exclude(invoice__payment_quotes__claims__isnull=False)
        .exclude(payments__credited=True)
        .filter(~models.Exists(ManualPayment.objects.filter(invoice_id=models.OuterRef('invoice_id'), voided_at=None)))
        .annotate(current_grant=models.Subquery(grants.values('pk')[:1])))


def simulation_candidates():
    # Manual simulation depends on current membership, independent of the checkout snapshot.
    return sandbox_checkouts().filter(current_grant__isnull=False)


def trading_access(owner, sub, at=None):
    """Paid/trial/grace entitlements take precedence over the one-account fallback."""
    from .services import entitlement
    from trading.partner_verification import original_payment_due
    now = at or timezone.now()
    access = entitlement(sub, now) if sub else {'state':'missing', 'slots':0, 'access_until':None}
    if access['state'] in ('paid','trial','grace') or access.get('reason') or (sub and sub.payment_hold):
        return access
    grant = grant_for(owner, CustomerAccessGrant.FREE)
    if not grant or original_payment_due(owner.pk, now):
        return access
    # An old free grant may still exist after a paid plan expires. Never
    # authorize two complimentary logins on the same active team membership.
    from team.allowance import active_members
    if active_members().filter(user_id=owner.pk, user__tradingaccount__team_included=True).exists():
        return access
    # A complimentary seat must not mask expiry while this customer is testing paid access.
    if settings.NOWPAYMENTS_ENVIRONMENT == 'sandbox' and grant_for(owner, CustomerAccessGrant.SANDBOX):
        return access
    if sub and sub.invoices.filter(paid_at=None, review_required=False, amount__gt=0).filter(
            models.Q(kind__in=('profit','profit_adjustment'), due_at__lte=now) |
            models.Q(kind='monthly', period_start=sub.paid_through, access_end__lte=now)).exists():
        return access
    return {'state':'complimentary', 'slots':1, 'access_until':None, 'selected_account':grant.selected_account_id}


@transaction.atomic
def choose_free_account(owner, account_id):
    from trading.models import TradingAccount
    from operations.models import AccountRuntimeControl
    sub = Subscription.objects.select_for_update().filter(owner=owner).first()
    grant = CustomerAccessGrant.objects.select_for_update().filter(email=owner.email.lower(), kind='free', ended_at=None).first()
    if not grant or trading_access(owner, sub)['state'] != 'complimentary':
        raise ValidationError('A current one-account allowance is required.')
    account = TradingAccount.objects.filter(pk=account_id, owner=owner, environment='live', team_included=False).first()
    if not account:
        raise ValidationError('Choose one of your real trading accounts.')
    if grant.selected_account_id and grant.selected_account_id != account.pk and AccountRuntimeControl.objects.filter(
            account_id=grant.selected_account_id, desired='running').exists():
        raise ValidationError('Disable automation on the selected account before switching.')
    grant.selected_account = account
    grant.save(update_fields=['selected_account'])


@transaction.atomic
def end_test_period(actor, sub_id):
    root_required(actor)
    sub = Subscription.objects.select_for_update().select_related('owner').get(pk=sub_id)
    grant = grant_for(sub.owner, CustomerAccessGrant.SANDBOX)
    now = timezone.now()
    if (settings.NOWPAYMENTS_ENVIRONMENT != 'sandbox' or not grant or sub.payment_hold
            or sub.invoices.filter(paid_at__isnull=False).exclude(payment_reference__startswith='sandbox:').exists()
            or sub.package_changes.filter(state__in=('payment','waiting','scheduled')).exists()):
        raise ValidationError('Only an enrolled test period without a real payment or pending package change can end here.')
    if sub.paid_through and sub.paid_through > now and sub.invoices.filter(payment_reference__startswith='sandbox:').exists():
        future = sub.invoices.filter(paid_at=None, review_required=False, period_start__gte=now)
        if future.filter(models.Q(crypto_checkout__isnull=False) | models.Q(payment_quotes__isnull=False) |
                         models.Q(manual_payments__isnull=False)).exists():
            raise ValidationError('Finish the pending checkout before ending this period.')
        from .models import BillingPolicy
        future.filter(kind='monthly',period_start=sub.paid_through).update(review_required=True,review_reason=Invoice.REPLACED)
        policy, _ = BillingPolicy.objects.get_or_create(pk=1)
        # Pass the grace boundary too. The next normal billing tick must still observe expiry.
        sub.paid_through = now - timedelta(days=policy.max_extension_days, seconds=1)
        sub.save(update_fields=['paid_through'])
    elif sub.trial_end and sub.trial_end > now and sub.trial_start and sub.trial_start >= grant.created_at:
        sub.trial_end = now
        sub.save(update_fields=['trial_end'])
    else:
        raise ValidationError('There is no active test monthly period or trial to end.')
    BillingAudit.objects.create(actor=actor, subscription=sub, action='sandbox_period_ended', reason='Owner ended the test period')


@transaction.atomic
def settle_test_checkout(checkout_id, *, actor=None, paid_at=None):
    from .commercial import payment_balance
    from .services import settle_verified_invoice
    if actor is not None:
        root_required(actor)
    sub_id = CryptoCheckout.objects.values_list('invoice__subscription_id', flat=True).get(pk=checkout_id)
    sub = Subscription.objects.select_for_update().select_related('owner').get(pk=sub_id)
    item = CryptoCheckout.objects.select_for_update().get(pk=checkout_id)
    invoice = Invoice.objects.select_for_update().get(pk=item.invoice_id)
    if (not sandbox_controls_enabled() or item.provider != 'nowpayments'
            or item.environment != 'sandbox' or not item.provider_invoice_id):
        raise ValidationError('This action requires an enabled NOWPayments sandbox checkout.')
    ref = 'sandbox:' + str(item.pk)
    if invoice.payment_reference == ref:
        return item
    if actor is None:
        # A callback still needs the same tester identity that opened checkout.
        grant = tester_for_invoice(invoice, item.environment)
        grant_id = grant.pk if grant and grant.pk == item.tester_grant_id else None
    else:
        grant_id = simulation_candidates().filter(pk=item.pk).values_list('current_grant', flat=True).first()
    # Recheck under lock in case the owner removed enrollment after the page was opened.
    grant = CustomerAccessGrant.objects.select_for_update().filter(
        pk=grant_id, tester=sub.owner, email=sub.owner.email.lower(), kind=CustomerAccessGrant.SANDBOX, ended_at=None).first()
    if not grant:
        raise ValidationError('This checkout is ineligible. Check tester enrollment and invoice status in Customer access.')
    original_grant = item.tester_grant_id
    if (invoice.paid_at or invoice.review_required or sub.payment_hold or invoice.amount != item.amount
            or invoice.currency != item.currency or payment_balance(invoice) != item.amount
            or invoice.manual_payments.filter(voided_at__isnull=True).exists()
            or invoice.payment_quotes.filter(claims__isnull=False).exists()):
        raise ValidationError('The invoice has changed or has other payment evidence. Review it before testing.')
    now = paid_at or timezone.now()
    if actor is None:
        from .crypto import decimal
        full_receipt = False
        for evidence in item.payments.filter(provider_status='finished').values_list('evidence', flat=True):
            quoted = decimal(evidence.get('pay_amount'))
            if (quoted > 0 and decimal(evidence.get('actually_paid')) >= quoted and item.pay_currency
                    and str(evidence.get('pay_currency','')).lower() == item.pay_currency):
                full_receipt = True
                break
        if not full_receipt:
            raise ValidationError('A completed, fully funded sandbox receipt is required.')
    settle_verified_invoice(invoice.pk, ref, invoice.amount, invoice.currency, now)
    item.state = 'test_settled'
    item.explanation = 'Sandbox payment applied to this test subscription. No money was collected.'
    item.tester_grant = grant
    item.save(update_fields=['state','explanation','tester_grant'])
    BillingAudit.objects.create(subscription=sub, actor=actor or sub.owner, action='sandbox_settlement',
        reason='Owner simulated payment' if actor else 'Verified sandbox receipt',
        after={'invoice':str(invoice.pk), 'checkout':str(item.pk), 'cash_received':'0',
               'tester_grant':grant.pk, 'checkout_grant':original_grant, 'late_enrollment':original_grant != grant.pk})
    return item
