"""Owner-managed privileges, separate from authentication and cash receipts."""
from datetime import timedelta
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone
from .models import BillingAudit, CustomerAccessGrant, CryptoCheckout, Invoice, Subscription
from .services import root_required


REGISTRATION_ACCESS_STATES = ('trial', 'paid', 'grace', 'complimentary')


def grant_for(owner, kind):
    if not owner.is_active or owner.is_superuser or not owner.email_verified_at:
        return None
    return CustomerAccessGrant.objects.filter(email=owner.email.lower(), kind=kind, ended_at=None).first()


@transaction.atomic
def set_membership(actor, kind, email, *, add):
    root_required(actor)
    if kind not in dict(CustomerAccessGrant.KINDS):
        raise ValidationError('Choose an existing access list.')
    email = forms.EmailField(max_length=254).clean(email).lower()
    current = CustomerAccessGrant.objects.filter(kind=kind, email=email, ended_at=None)
    if add:
        current.get_or_create(defaults={'kind':kind, 'email':email, 'created_by':actor})
    else:
        current.update(ended_at=timezone.now(), ended_by=actor)


def tester_for_invoice(invoice, env):
    if env != 'sandbox':
        return None
    sub = invoice.subscription
    grant = grant_for(sub.owner, CustomerAccessGrant.SANDBOX)
    if not grant or max(sub.created_at, invoice.issued_at or invoice.period_start) < grant.created_at:
        return None
    # A pilot cannot convert an existing cash customer's invoices into test access.
    if sub.invoices.filter(paid_at__isnull=False).exclude(payment_reference__startswith='sandbox:').exists():
        return None
    return grant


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
    account = TradingAccount.objects.filter(pk=account_id, owner=owner, environment='live').first()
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
    sub = Subscription.objects.select_for_update().get(pk=sub_id)
    item = CryptoCheckout.objects.select_for_update().get(pk=checkout_id)
    invoice = Invoice.objects.select_for_update().get(pk=item.invoice_id)
    if (settings.NOWPAYMENTS_ENVIRONMENT != 'sandbox' or item.provider != 'nowpayments'
            or item.environment != 'sandbox' or not item.tester_grant_id or not item.provider_invoice_id):
        raise ValidationError('This action requires a sandbox checkout created for an enrolled tester.')
    grant = CustomerAccessGrant.objects.select_for_update().get(pk=item.tester_grant_id)
    if grant.ended_at or tester_for_invoice(invoice, item.environment) != grant:
        raise ValidationError('This customer is no longer eligible for this test checkout.')
    ref = 'sandbox:' + str(item.pk)
    if invoice.payment_reference == ref:
        return item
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
    item.save(update_fields=['state','explanation'])
    BillingAudit.objects.create(subscription=sub, actor=actor or sub.owner, action='sandbox_settlement',
        reason='Owner simulated payment' if actor else 'Verified sandbox receipt',
        after={'invoice':str(invoice.pk), 'checkout':str(item.pk), 'cash_received':'0'})
    return item
