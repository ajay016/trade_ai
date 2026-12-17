"""Provider-independent checkout persistence, receipt validation and settlement.

Adapters only authenticate/translate provider messages. Amount, ownership,
receipt deduplication and billing access are always enforced here.
"""
import hashlib
from datetime import timezone as utc
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from .models import Invoice, Subscription, CryptoCheckout, CryptoPayment, CryptoEvent
from .payment_providers import get_provider

def permitted(actor, invoice):
    if not actor.is_active or (actor.pk != invoice.subscription.owner_id and not actor.is_superuser):
        raise PermissionDenied('This invoice is not yours.')


def decimal(value):
    try:
        result=Decimal(str(value))
        if not result.is_finite():raise ValueError('Non-finite')
        return result
    except (InvalidOperation, ValueError) as exc:raise ValidationError('Invalid payment amount.') from exc


def check_payable(actor, invoice):
    permitted(actor, invoice)
    if invoice.review_required:
        raise ValidationError('This bill is paused for administrator review. Please do not pay it yet.')
    if invoice.paid_at:
        raise ValidationError('This invoice is already paid.')
    from .proration import check_upgrade_time
    check_upgrade_time(invoice, timezone.now())


STALE_CHECKOUT = 'The invoice balance has changed. The earlier payment link is closed in TradeHum. Contact billing with this invoice reference before sending funds.'


def quote_matches(item, invoice, remaining):
    return remaining > 0 and item.amount == remaining and item.currency == invoice.currency


def reusable_checkout(item, invoice):
    from .commercial import payment_balance
    if not quote_matches(item, invoice, payment_balance(invoice)):
        raise ValidationError(STALE_CHECKOUT)
    return item


def checkout(actor, invoice_id, *, network=''):
    from .commercial import payment_balance
    invoice = Invoice.objects.select_related('subscription').get(pk=invoice_id)
    check_payable(actor, invoice)
    existing = CryptoCheckout.objects.filter(invoice=invoice).first()
    if existing:
        return reusable_checkout(existing, invoice)
    adapter = get_provider(settings.CRYPTO_PROVIDER)
    env, origin = adapter.configuration()
    quoted_currency = invoice.currency
    pay_currency, minimum = adapter.prepare_payment(network, quoted_currency, env)
    # The read-only provider lookup runs outside locks. Recheck the bill and competing clicks.
    with transaction.atomic():
        Subscription.objects.select_for_update().get(pk=invoice.subscription_id)
        invoice = Invoice.objects.select_for_update().select_related('subscription').get(pk=invoice_id)
        check_payable(actor, invoice)
        existing = CryptoCheckout.objects.filter(invoice=invoice).first()
        if existing:return reusable_checkout(existing, invoice)
        amount = payment_balance(invoice)
        if amount <= 0:raise ValidationError('This invoice has no remaining balance.')
        if invoice.currency != quoted_currency:
            raise ValidationError('The invoice currency changed. Please reopen checkout.')
        if amount < minimum:
            raise ValidationError(f'This network requires at least {invoice.currency} {minimum:f}. Choose another available network or arrange a manual payment.')
        from .customer_access import tester_for_invoice
        item = CryptoCheckout.objects.create(invoice=invoice, provider=adapter.code, environment=env,
            tester_grant=tester_for_invoice(invoice, env) if adapter.code == 'nowpayments' else None,
            amount=amount, currency=invoice.currency, pay_currency=pay_currency)
    # Persist before network I/O. An ambiguous response must not create a second
    # invoice on a retry, even after a process crash.
    try:
        provider_id, url = adapter.create_invoice(item, invoice, origin)
        target = urlsplit(url)
        if target.scheme != 'https' or target.hostname not in adapter.checkout_hosts or target.username or target.password or len(url)>500:
            raise ValidationError('The provider returned an invalid checkout link. Administrator review is required.')
        with transaction.atomic():
            locked = CryptoCheckout.objects.select_for_update().get(pk=item.pk)
            if locked.provider_invoice_id and locked.provider_invoice_id != provider_id:
                raise ValidationError('The returned invoice differs from its payment notification.')
            locked.provider_invoice_id = provider_id; locked.url = url
            if locked.state in ('creating', 'uncertain'):
                locked.state = 'ready'; locked.explanation = 'Checkout is ready. Access begins after the payment is verified.'
            locked.save()
    except (ValidationError, ValueError):
        CryptoCheckout.objects.filter(pk=item.pk, state='creating').update(state='uncertain',
            explanation='Checkout creation was not confirmed. Do not send a second payment. An administrator can check the provider payment reference.')
        item.refresh_from_db()
        locked = item
    invoice.refresh_from_db()
    check_payable(actor, invoice)
    return reusable_checkout(locked, invoice)


def verify_payment(checkout_id, payment_id, *, event_digest=None, background=False):
    from .commercial import payment_balance
    from .services import settle_verified_invoice
    item=CryptoCheckout.objects.select_related('invoice').get(pk=checkout_id)
    adapter=get_provider(item.provider)
    payment_id=adapter.identifier(payment_id)
    started = timezone.now() if background else None
    if background and item.provider == 'nowpayments':
        data = adapter.fetch_receipt(item, payment_id, timeout=3)
    else:
        data=adapter.fetch_receipt(item,payment_id)
    provider_invoice=adapter.identifier(data.get('invoice_id'))
    if (adapter.identifier(data.get('payment_id')) != payment_id or str(data.get('order_id')) != str(item.pk) or
            (item.provider_invoice_id and provider_invoice != item.provider_invoice_id) or
            decimal(data.get('price_amount')) != item.amount or str(data.get('price_currency', '')).upper()!=item.currency):
        raise ValidationError('The provider receipt does not match this invoice. No access was granted.')
    status=str(data.get('payment_status', ''))
    if status not in ('waiting','confirming','confirmed','sending','partially_paid','finished','failed','expired','refunded'):
        raise ValidationError('The provider returned an unknown payment status.')
    now=timezone.now()
    paid_at=now
    if status=='finished' and data.get('updated_at'):
        try:paid_at=parse_datetime(str(data['updated_at']))
        except ValueError:paid_at=None
        if paid_at is None:raise ValidationError('The provider receipt has an invalid completion time.')
        if timezone.is_naive(paid_at):paid_at=paid_at.replace(tzinfo=utc.utc)
        if paid_at>now or paid_at<(item.invoice.issued_at or item.invoice.period_start):
            raise ValidationError('The provider completion time is outside this invoice period. Review the receipt.')
    with transaction.atomic():
        Subscription.objects.select_for_update().get(pk=item.invoice.subscription_id)
        invoice=Invoice.objects.select_for_update().get(pk=item.invoice_id)
        item=CryptoCheckout.objects.select_for_update().get(pk=item.pk)
        if item.provider_invoice_id and item.provider_invoice_id != provider_invoice:
            raise ValidationError('Conflicting provider invoice.')
        payment=CryptoPayment.objects.filter(provider=item.provider,environment=item.environment,payment_id=payment_id).first()
        if payment and payment.checkout_id!=item.pk:raise ValidationError('This receipt is already assigned elsewhere.')
        # A webhook or a manual check may have overtaken the background GET.
        if background and (not payment or payment.credited or payment.verified_at >= started or
                           item.state not in ('pending', 'ready') or invoice.paid_at or
                           invoice.review_required or invoice.withdrawn):
            return item
        if not payment:payment=CryptoPayment(checkout=item,provider=item.provider,environment=item.environment,payment_id=payment_id)
        if not payment.credited:
            payment.provider_status=status;payment.verified_at=now
            payment.evidence={key:data.get(key) for key in ('invoice_id','order_id','price_amount','price_currency','pay_amount','pay_currency','actually_paid','outcome_amount','outcome_currency')}
            payment.evidence['payment_time']=paid_at.isoformat()
            payment.evidence['payment_time_basis']='provider_updated_at' if data.get('updated_at') else 'first_verified_receipt'
            if item.state == 'test_settled':
                pass  # Retain later provider evidence without settling a simulated invoice twice.
            elif status=='finished':
                expected=decimal(data.get('pay_amount')); received=decimal(data.get('actually_paid'))
                if item.pay_currency and item.pay_currency != str(data.get('pay_currency', '')).lower():
                    item.state='review';item.explanation='The payment network differs from the invoice. Billing will review your receipt.'
                elif not item.pay_currency and item.provider == 'nowpayments':
                    item.state='review';item.explanation='This older checkout has no recorded payment network. Billing will review your receipt.'
                elif expected<=0 or received<expected or not data.get('pay_currency'):
                    item.state='review';item.explanation='The completed receipt does not prove full payment. Administrator review is required.'
                elif invoice.upgrade_terms and (paid_at >= invoice.period_end or now >= invoice.period_end):
                    item.state = 'review'
                    item.explanation = 'Payment arrived after the upgrade period. Billing will reconcile this receipt.'
                elif invoice.paid_at or invoice.review_required or payment_balance(invoice)!=item.amount:
                    item.state='review';item.explanation='The invoice balance changed while checkout was open. The receipt needs administrator review; access was not extended twice.'
                elif item.environment!='production':
                    item.state='sandbox_verified';item.explanation='Sandbox payment verified. Test money does not grant paid access.'
                    if item.tester_grant_id:
                        from .customer_access import tester_for_invoice, settle_test_checkout
                        if tester_for_invoice(invoice, item.environment) == item.tester_grant:
                            payment.save()
                            item = settle_test_checkout(item.pk, paid_at=paid_at)
                else:
                    try:
                        with transaction.atomic():
                            payment.amount=item.amount;payment.credited=True;payment.save()
                            settle_verified_invoice(invoice.pk, 'crypto:'+str(item.pk), invoice.amount, invoice.currency, paid_at)
                    except ValidationError as exc:
                        if not invoice.upgrade_terms:
                            raise
                        payment.amount = item.amount
                        payment.credited = False
                        item.state = 'review'
                        item.explanation = 'Payment received. ' + ' '.join(exc.messages)
                    else:
                        item.state='paid';item.explanation='Payment verified. Open Accounts to see which accounts your package covers.'
            elif item.state not in ('paid','sandbox_verified','review'):
                item.state='pending' if status not in ('failed','expired','refunded') else 'review'
                item.explanation='Payment is not complete yet. No new paid access has been granted.'
                if status in ('failed','expired') and decimal(data.get('actually_paid',0))==0:
                    item.state='ready';item.explanation='The payment attempt ended without funds received. Reopen the existing checkout to check available payment options; do not reuse an expired deposit address.'
            payment.save()
            if (item.state in ('ready', 'pending') and status in ('failed', 'expired', 'waiting')
                    and item.payments.filter(provider_status__in=CryptoPayment.IN_FLIGHT).exists()):
                item.state = 'pending'
                item.explanation = 'A transfer is still being verified. Check its status before sending any more funds.'
        # Never downgrade a settled receipt on a delayed notification. A refund
        # is retained for review instead of silently changing trading access.
        elif status=='refunded':
            payment.provider_status = status
            payment.save(update_fields=['provider_status'])
            item.state='review';item.explanation='A refunded receipt needs an administrator billing adjustment.'
        item.provider_invoice_id=provider_invoice;item.checked_at=now;item.save()
        if event_digest:CryptoEvent.objects.get_or_create(provider=item.provider,environment=item.environment,digest=event_digest,defaults={'checkout':item,'payment':payment})
    return item


def notification(provider, raw, headers):
    adapter=get_provider(provider)
    order_id,payment_id=adapter.notification_reference(raw,headers)
    item=CryptoCheckout.objects.get(pk=order_id)
    # A valid signature from one provider must never operate another's checkout.
    if item.provider!=adapter.code:
        raise ValidationError('The notification belongs to another payment provider.')
    return verify_payment(item.pk,payment_id,event_digest=hashlib.sha256(raw).hexdigest())
