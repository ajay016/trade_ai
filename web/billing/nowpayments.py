"""Hosted crypto invoices. Only independently verified receipts grant access."""
import hashlib
import hmac
import json
import re
from datetime import timezone as utc
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from .models import Invoice, Subscription, CryptoCheckout, CryptoPayment, CryptoEvent

BASES = {'production': 'https://api.nowpayments.io/v1', 'sandbox': 'https://api-sandbox.nowpayments.io/v1'}


def configuration():
    env = settings.NOWPAYMENTS_ENVIRONMENT
    origin = urlsplit(settings.PUBLIC_WEB_URL)
    if (not settings.NOWPAYMENTS_ENABLED or env not in BASES or not settings.NOWPAYMENTS_API_KEY or
            not settings.NOWPAYMENTS_IPN_SECRET or origin.scheme != 'https' or not origin.hostname or
            origin.hostname in ('localhost', '127.0.0.1', '::1') or origin.username or origin.password or
            origin.query or origin.fragment or origin.path not in ('', '/')):
        raise ValidationError('Crypto checkout is not configured yet. Please arrange payment with the administrator.')
    return env, settings.PUBLIC_WEB_URL.rstrip('/')


def api(method, path, payload=None, *, environment):
    if environment != settings.NOWPAYMENTS_ENVIRONMENT or environment not in BASES:
        raise ValidationError('This checkout belongs to a different payment environment. Administrator review is required.')
    try:
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):return None
        request=Request(BASES[environment]+path, method=method,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={'x-api-key': settings.NOWPAYMENTS_API_KEY, 'Content-Type':'application/json'})
        with build_opener(NoRedirect).open(request, timeout=20) as response:
            raw=response.read(65537)
        if len(raw)>65536:raise ValueError('Oversized response')
        result=json.loads(raw)
        if not isinstance(result, dict):raise ValueError('Invalid response')
        return result
    except (URLError, OSError, ValueError) as exc:
        raise ValidationError('The payment provider did not confirm the result. No payment access has been granted.') from exc


def permitted(actor, invoice):
    if not actor.is_active or (actor.pk != invoice.subscription.owner_id and not actor.is_superuser):
        raise PermissionDenied('This invoice is not yours.')


def identifier(value):
    value = str(value)
    if not re.fullmatch(r'[0-9]{1,80}', value):raise ValidationError('Invalid payment reference.')
    return value


def checkout(actor, invoice_id):
    from .commercial import payment_balance
    env, origin = configuration()
    sub_id = Invoice.objects.values_list('subscription_id', flat=True).get(pk=invoice_id)
    with transaction.atomic():
        Subscription.objects.select_for_update().get(pk=sub_id)
        invoice = Invoice.objects.select_for_update().select_related('subscription').get(pk=invoice_id)
        permitted(actor, invoice)
        if invoice.review_required:raise ValidationError('This bill is paused for administrator review. Please do not pay it yet.')
        if invoice.paid_at:raise ValidationError('This invoice is already paid.')
        existing = CryptoCheckout.objects.filter(invoice=invoice).first()
        if existing:return existing
        amount = payment_balance(invoice)
        if amount <= 0:raise ValidationError('This invoice has no remaining balance.')
        item = CryptoCheckout.objects.create(invoice=invoice, environment=env, amount=amount, currency=invoice.currency)
    # Persist before network I/O. An ambiguous response must not create a second
    # invoice on a retry, even after a process crash.
    payload = {'price_amount': str(item.amount), 'price_currency': item.currency.lower(),
        'order_id': str(item.pk), 'order_description': invoice.get_kind_display(),
        'ipn_callback_url': origin+'/payments/nowpayments/ipn/',
        'success_url': origin+f'/billing/invoices/{invoice.pk}/crypto/',
        'cancel_url': origin+f'/billing/invoices/{invoice.pk}/crypto/',
        'is_fixed_rate': True, 'is_fee_paid_by_user': False}
    try:
        data = api('POST', '/invoice', payload, environment=env)
        provider_id = identifier(data.get('id'))
        url = str(data.get('invoice_url', ''))
        target = urlsplit(url)
        hosts = ('nowpayments.io', 'sandbox.nowpayments.io')
        if target.scheme != 'https' or target.hostname not in hosts or target.username or target.password or len(url)>500:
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


def decode_signed(raw, signature):
    if not settings.NOWPAYMENTS_IPN_SECRET or not signature or len(raw)>65536:
        raise ValidationError('Invalid payment notification.')
    def pairs(values):
        result={}
        for key,value in values:
            if key in result:raise ValueError('Duplicate key')
            result[key]=value
        return result
    def constant(value):raise ValueError('Non-finite number')
    try:
        message=json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
        canonical=json.dumps(message, separators=(',', ':'), sort_keys=True)
        expected=hmac.new(settings.NOWPAYMENTS_IPN_SECRET.encode(), canonical.encode(), hashlib.sha512).hexdigest()
        if not isinstance(message, dict) or not hmac.compare_digest(expected, signature):raise ValueError('Invalid signature')
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        raise ValidationError('Invalid payment notification.') from exc
    return message


def decimal(value):
    try:
        result=Decimal(str(value))
        if not result.is_finite():raise ValueError('Non-finite')
        return result
    except (InvalidOperation, ValueError) as exc:raise ValidationError('Invalid payment amount.') from exc


def verify_payment(checkout_id, payment_id, *, event_digest=None):
    from .commercial import payment_balance
    from .services import settle_verified_invoice
    item=CryptoCheckout.objects.select_related('invoice').get(pk=checkout_id)
    payment_id=identifier(payment_id)
    data=api('GET', '/payment/'+payment_id, environment=item.environment)
    provider_invoice=identifier(data.get('invoice_id'))
    if (identifier(data.get('payment_id')) != payment_id or str(data.get('order_id')) != str(item.pk) or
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
        payment=CryptoPayment.objects.filter(payment_id=payment_id).first()
        if payment and payment.checkout_id!=item.pk:raise ValidationError('This receipt is already assigned elsewhere.')
        if not payment:payment=CryptoPayment(checkout=item,payment_id=payment_id)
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
        if event_digest:CryptoEvent.objects.get_or_create(digest=event_digest,defaults={'checkout':item,'payment':payment})
    return item
