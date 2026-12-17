"""NOWPayments API and signature adapter; billing decisions live in crypto.py."""
import hashlib
import hmac
import json
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError
from django.conf import settings
from django.core.exceptions import ValidationError
from django.urls import reverse

BASES = {'production': 'https://api.nowpayments.io/v1', 'sandbox': 'https://api-sandbox.nowpayments.io/v1'}
USDT_NETWORKS = {
    'usdtbsc': 'BNB Smart Chain (BEP20)',
    'usdttrc20': 'Tron (TRC20)',
    'usdterc20': 'Ethereum (ERC20)',
}


PAYMENT_METHODS = {**{code: 'USDT on ' + label for code, label in USDT_NETWORKS.items()},
                   'btc': 'Bitcoin (BTC) · Native network'}


class PaymentMethodsUnavailable(ValidationError):
    """No current merchant selection can safely be offered for a new invoice."""


class PaymentMethodRequired(ValidationError):
    """The direct payment button needs to open the method selector first."""


def merchant_currencies(environment):
    # Use the merchant's Settings → Coins selection, never the global coin catalogue.
    try:
        data = api('GET', '/merchant/coins', environment=environment, timeout=5)
        codes = data.get('selectedCurrencies')
        if not isinstance(codes, list) or not all(isinstance(code, str) for code in codes):
            raise ValueError('Invalid merchant currency list')
        return {code.strip().lower() for code in codes}
    except (ValidationError, ValueError) as exc:
        raise PaymentMethodsUnavailable('We couldn’t load payment methods. Please try again.') from exc


def enabled_networks(currency, *, environment):
    selected = merchant_currencies(environment)
    methods = supported_methods(selected, currency)
    if not methods:
        raise PaymentMethodsUnavailable('No supported payment method is enabled for this invoice.')
    return methods


def supported_methods(selected, currency):
    # The owner view and checkout must apply the same filter to a merchant snapshot.
    return {code: label for code, label in PAYMENT_METHODS.items()
            if code in selected and (code != 'btc' or currency == 'USD')}


def minimum_payment(network, currency, environment, *, timeout=20):
    # Never compare a minimum denominated in BTC against a USDT invoice.
    if network == 'btc' and currency != 'USD':
        raise ValidationError('Bitcoin is available only for USD invoices.')
    # Request the minimum for the merchant outcome wallet and the same fee policy as checkout.
    params = {'currency_from': network, 'is_fixed_rate': 'true', 'is_fee_paid_by_user': 'false'}
    field = 'min_amount'
    if currency != 'USDT':
        params['fiat_equivalent'] = currency.lower()
        field = 'fiat_equivalent'
    try:
        result = api('GET', '/min-amount?' + urlencode(params), environment=environment, timeout=timeout)
        minimum = Decimal(str(result[field]))
        if not minimum.is_finite() or minimum <= 0 or result.get('currency_from', network) != network:
            raise ValueError('Invalid minimum')
        return minimum
    except (ValidationError, KeyError, ValueError, TypeError, InvalidOperation) as exc:
        raise ValidationError('The minimum for this payment method is currently unavailable. Try again or arrange a manual payment.') from exc


def configuration():
    env = settings.NOWPAYMENTS_ENVIRONMENT
    public_url = settings.NOWPAYMENTS_PUBLIC_URL or settings.PUBLIC_WEB_URL
    origin = urlsplit(public_url)
    if (not settings.NOWPAYMENTS_ENABLED or env not in BASES or not settings.NOWPAYMENTS_API_KEY or
            not settings.NOWPAYMENTS_IPN_SECRET or origin.scheme != 'https' or not origin.hostname or
            origin.hostname in ('localhost', '127.0.0.1', '::1') or origin.username or origin.password or
            origin.query or origin.fragment or origin.path not in ('', '/')):
        raise ValidationError('Crypto checkout is not configured yet. Please arrange payment with the administrator.')
    return env, public_url.rstrip('/')


def api(method, path, payload=None, *, environment, timeout=20):
    if environment != settings.NOWPAYMENTS_ENVIRONMENT or environment not in BASES:
        raise ValidationError('This checkout belongs to a different payment environment. Administrator review is required.')
    try:
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):return None
        request=Request(BASES[environment]+path, method=method,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={'x-api-key': settings.NOWPAYMENTS_API_KEY, 'Content-Type':'application/json',
                     'Accept':'application/json', 'User-Agent':'TradeHum-Billing/1.0'})
        with build_opener(NoRedirect).open(request, timeout=timeout) as response:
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

    def prepare_payment(self, requested, currency, environment):
        networks = enabled_networks(currency, environment=environment)
        network = requested or (next(iter(networks)) if len(networks) == 1 else '')
        if network not in networks:
            error = ValidationError if requested else PaymentMethodRequired
            if 'btc' in networks:
                raise error('Choose an available payment currency and network to continue.')
            raise error('Choose an available USDT network to continue.')
        return network, minimum_payment(network, currency, environment)

    def create_invoice(self,item,invoice,origin):
        result_url = origin + reverse('invoice-result', args=[invoice.pk])
        payload={'price_amount':str(item.amount),'price_currency':item.currency.lower(),'pay_currency':item.pay_currency,
            'order_id':str(item.pk),'order_description':invoice.get_kind_display(),
            'ipn_callback_url':origin+reverse('nowpayments-ipn'),
            'success_url':result_url,
            'cancel_url':result_url+'?cancelled=1',
            'is_fixed_rate':True,'is_fee_paid_by_user':False}
        data=api('POST','/invoice',payload,environment=item.environment)
        return identifier(data.get('id')),str(data.get('invoice_url',''))

    def fetch_receipt(self,item,payment_id,*,timeout=None):
        options = {'timeout': timeout} if timeout is not None else {}
        data=api('GET','/payment/'+identifier(payment_id),environment=item.environment,**options)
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
