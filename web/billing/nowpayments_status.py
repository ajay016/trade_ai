"""Read-only NOWPayments diagnostics shared by the owner page and operator command."""
from decimal import Decimal, InvalidOperation, ROUND_CEILING

from django.conf import settings
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from . import nowpayments
from .models import CryptoEvent, CryptoPayment
from .services import root_required


def merchant_status(actor):
    root_required(actor)
    env = settings.NOWPAYMENTS_ENVIRONMENT
    report = {
        'environment': env if env in nowpayments.BASES else 'unknown',
        'api_verified': False, 'secret_configured': bool(settings.NOWPAYMENTS_IPN_SECRET),
        'methods': [], 'checked_at': timezone.now(), 'error': '',
    }
    if settings.CRYPTO_PROVIDER != 'nowpayments' or not settings.NOWPAYMENTS_ENABLED:
        report['error'] = 'NOWPayments is disabled for new checkouts.'
        return report
    try:
        env, origin = nowpayments.configuration()
    except (ValidationError, ValueError):
        report['error'] = 'Check the server environment, API key, IPN secret and public HTTPS address.'
        return report

    report['callback_url'] = origin + reverse('nowpayments-ipn')
    # Past callbacks can predate a key rotation. A manually verified receipt is
    # evidence of a credit, never proof that the webhook was delivered.
    scope = {'provider': 'nowpayments', 'environment': env}
    report['last_notification'] = (CryptoEvent.objects.filter(**scope).order_by('-received_at')
                                   .values_list('received_at', flat=True).first())
    report['last_credit'] = (CryptoPayment.objects.filter(**scope, credited=True).order_by('-verified_at')
                             .values_list('verified_at', flat=True).first())
    try:
        selected = nowpayments.merchant_currencies(env)
    except nowpayments.PaymentMethodsUnavailable:
        report['error'] = 'Could not load merchant coins. Check the API key and connection, then try again.'
        return report
    report['api_verified'] = True
    methods = nowpayments.supported_methods(selected, 'USD')
    report['excluded_count'] = len(selected) - len(methods)
    if not methods:
        report['error'] = 'Choose a supported currency in NOWPayments under Settings → Coins.'
    for code, label in methods.items():
        try:
            minimum = nowpayments.minimum_payment(code, 'USD', env, timeout=4)
            # A displayed price must never round below the provider's threshold.
            usd = minimum.quantize(Decimal('0.01'), rounding=ROUND_CEILING)
        except (ValidationError, InvalidOperation):
            usd = None
        report['methods'].append({'code': code, 'label': label, 'minimum_usd': usd})
    return report
