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


def checkout(actor, invoice_id):
    from .commercial import payment_balance
    sub_id = Invoice.objects.values_list('subscription_id', flat=True).get(pk=invoice_id)
    with transaction.atomic():
        Subscription.objects.select_for_update().get(pk=sub_id)
        invoice = Invoice.objects.select_for_update().select_related('subscription').get(pk=invoice_id)
        permitted(actor, invoice)
        if invoice.review_required:raise ValidationError('This bill is paused for administrator review. Please do not pay it yet.')
        if invoice.paid_at:raise ValidationError('This invoice is already paid.')
        existing = CryptoCheckout.objects.filter(invoice=invoice).first()
        if existing:return existing
        adapter=get_provider(settings.CRYPTO_PROVIDER)
        env, origin = adapter.configuration()
        amount = payment_balance(invoice)
        if amount <= 0:raise ValidationError('This invoice has no remaining balance.')
        item = CryptoCheckout.objects.create(invoice=invoice, provider=adapter.code, environment=env, amount=amount, currency=invoice.currency)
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
        return locked
    except (ValidationError, ValueError):
        CryptoCheckout.objects.filter(pk=item.pk, state='creating').update(state='uncertain',
            explanation='Checkout creation was not confirmed. Do not send a second payment. An administrator can check the provider payment reference.')
        item.refresh_from_db();return item


def verify_payment(checkout_id, payment_id, *, event_digest=None):
    from .commercial import payment_balance
    from .services import settle_verified_invoice
    item=CryptoCheckout.objects.select_related('invoice').get(pk=checkout_id)
    adapter=get_provider(item.provider)
    payment_id=adapter.identifier(payment_id)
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
        if paid_at>now or paid_at<item.invoice.period_start:
            raise ValidationError('The provider completion time is outside this invoice period. Review the receipt.')
    with transaction.atomic():
        Subscription.objects.select_for_update().get(pk=item.invoice.subscription_id)
        invoice=Invoice.objects.select_for_update().get(pk=item.invoice_id)
        item=CryptoCheckout.objects.select_for_update().get(pk=item.pk)
        if item.provider_invoice_id and item.provider_invoice_id != provider_invoice:
            raise ValidationError('Conflicting provider invoice.')
        payment=CryptoPayment.objects.filter(provider=item.provider,environment=item.environment,payment_id=payment_id).first()
        if payment and payment.checkout_id!=item.pk:raise ValidationError('This receipt is already assigned elsewhere.')
        if not payment:payment=CryptoPayment(checkout=item,provider=item.provider,environment=item.environment,payment_id=payment_id)
        if not payment.credited:
            payment.provider_status=status;payment.verified_at=now
            payment.evidence={key:data.get(key) for key in ('invoice_id','order_id','price_amount','price_currency','pay_amount','pay_currency','actually_paid','outcome_amount','outcome_currency')}
            payment.evidence['payment_time']=paid_at.isoformat()
            payment.evidence['payment_time_basis']='provider_updated_at' if data.get('updated_at') else 'first_verified_receipt'
            if status=='finished':
                expected=decimal(data.get('pay_amount')); received=decimal(data.get('actually_paid'))
                if expected<=0 or received<expected or not data.get('pay_currency'):
                    item.state='review';item.explanation='The completed receipt does not prove full payment. Administrator review is required.'
                elif invoice.paid_at or invoice.review_required or payment_balance(invoice)!=item.amount:
                    item.state='review';item.explanation='The invoice balance changed while checkout was open. The receipt needs administrator review; access was not extended twice.'
                elif item.environment!='production':
                    item.state='sandbox_verified';item.explanation='Sandbox payment verified. Test money does not grant paid access.'
                else:
                    payment.amount=item.amount;payment.credited=True;payment.save()
                    settle_verified_invoice(invoice.pk, 'crypto:'+str(item.pk), invoice.amount, invoice.currency, paid_at)
                    item.state='paid';item.explanation='Payment verified. Billing access is updated; deliberately disabled accounts remain disabled.'
            elif item.state not in ('paid','sandbox_verified','review'):
                item.state='pending' if status not in ('failed','expired','refunded') else 'review'
                item.explanation='Payment is not complete yet. No new paid access has been granted.'
                if status in ('failed','expired') and decimal(data.get('actually_paid',0))==0:
                    item.state='ready';item.explanation='The payment attempt ended without funds received. Reopen the existing checkout to check available payment options; do not reuse an expired deposit address.'
            payment.save()
        # Never downgrade a settled receipt on a delayed notification. A refund
        # is retained for review instead of silently changing trading access.
        elif status=='refunded':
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
