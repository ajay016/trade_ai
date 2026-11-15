"""NOWPayments API and signature adapter; billing decisions live in crypto.py."""
import hashlib
import hmac
import json
import re
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError
from django.conf import settings
from django.core.exceptions import ValidationError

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


def identifier(value):
    value = str(value)
    if not re.fullmatch(r'[0-9]{1,80}', value):raise ValidationError('Invalid payment reference.')
    return value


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



class NowPaymentsAdapter:
    code='nowpayments'
    label='NOWPayments'
    checkout_hosts=('nowpayments.io','sandbox.nowpayments.io')
    configuration=staticmethod(configuration)
    identifier=staticmethod(identifier)

    def create_invoice(self,item,invoice,origin):
        payload={'price_amount':str(item.amount),'price_currency':item.currency.lower(),
            'order_id':str(item.pk),'order_description':invoice.get_kind_display(),
            'ipn_callback_url':origin+'/payments/nowpayments/ipn/',
            'success_url':origin+f'/billing/invoices/{invoice.pk}/crypto/',
            'cancel_url':origin+f'/billing/invoices/{invoice.pk}/crypto/',
            'is_fixed_rate':True,'is_fee_paid_by_user':False}
        data=api('POST','/invoice',payload,environment=item.environment)
        return identifier(data.get('id')),str(data.get('invoice_url',''))

    def fetch_receipt(self,item,payment_id):
        data=api('GET','/payment/'+identifier(payment_id),environment=item.environment)
        # Translate into the common receipt contract; do not expose arbitrary
        # provider fields or merchant secrets to billing persistence.
        fields=('payment_id','invoice_id','order_id','payment_status','price_amount',
            'price_currency','pay_amount','pay_currency','actually_paid','outcome_amount',
            'outcome_currency','updated_at')
        return {key:data.get(key) for key in fields}

    def notification_reference(self,raw,headers):
        data=decode_signed(raw,headers.get('x-nowpayments-sig',''))
        return data.get('order_id'),identifier(data.get('payment_id'))


# Compatibility for existing operator imports. Application views/CLI use crypto.
def checkout(actor,invoice_id):
    from .crypto import checkout as create
    return create(actor,invoice_id)


def verify_payment(checkout_id,payment_id,*,event_digest=None):
    from .crypto import verify_payment as verify
    return verify(checkout_id,payment_id,event_digest=event_digest)
