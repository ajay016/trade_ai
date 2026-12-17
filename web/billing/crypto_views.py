from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_http_methods
from .models import Invoice, CryptoCheckout, WebsiteOperator, DailyProfit
from .portal import access, response
from .payment_providers import get_provider
from . import crypto
from .nowpayments import PAYMENT_METHODS, PaymentMethodRequired, PaymentMethodsUnavailable, enabled_networks
from .presentation import can_open_hosted_checkout, invoice_state, payment_progress, with_payment_deadline


@never_cache
@require_http_methods(['GET'])
def nowpayments_settings(request):
    denied = access(request, root=True)
    if denied:
        return denied
    from .nowpayments_status import merchant_status
    context = {'title': 'NOWPayments settings'}
    if request.GET.get('check') == '1':
        context['report'] = merchant_status(request.user)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return render(request, 'billing/nowpayments_report.html', context)
    return render(request, 'billing/nowpayments_settings.html', context)


def _invoice_details(invoice):
    """Use the issued bill on both pages, including subsequent status refreshes."""
    daily = None
    if invoice.kind in ('profit', 'profit_adjustment'):
        days = DailyProfit.objects.filter(subscription_id=invoice.subscription_id).values('day', 'net', 'rate', 'currency')
        daily = days.filter(pk=invoice.correction_day_id).first() if invoice.kind == 'profit_adjustment' else days.filter(invoice=invoice).first()
    return {
        'invoice': invoice, 'daily': daily, 'deadline': invoice.deadline,
        'balance': invoice.remaining, 'credited_amount': invoice.amount - invoice.remaining,
    }


@never_cache
@require_http_methods(['GET'])
def payment_progress_view(request, invoice_id):
    """A browser refresh observes recorded state only. No provider calls or writes."""
    denied = access(request)
    if denied:
        return denied
    owned = Invoice.objects.filter(subscription__owner=request.user)
    invoice = get_object_or_404(with_payment_deadline(owned), pk=invoice_id)
    return JsonResponse({'status': payment_progress(invoice)})


@never_cache
@require_http_methods(['GET'])
def payment_result(request, invoice_id):
    cancelled = request.GET.get('cancelled') == '1'
    denied = access(request)
    if denied:
        # Store only the typed invoice ID. Ownership is checked again after login.
        request.session['payment_result_return'] = {'invoice':str(invoice_id), 'cancelled':cancelled}
        return denied
    from .presentation import invoice_rows, payment_outcome
    invoices = Invoice.objects.select_related('subscription__owner','billed_package','crypto_checkout')
    if not request.user.is_superuser:
        invoices = invoices.filter(subscription__owner=request.user)
    invoice = get_object_or_404(invoice_rows(invoices), pk=invoice_id)
    if request.session.get('hosted_checkout_invoice') == str(invoice_id):
        request.session.pop('hosted_checkout_invoice')
    outcome = payment_outcome(invoice, cancelled=cancelled)
    template = ('billing/payment_result_card.html' if request.headers.get('X-Requested-With') == 'XMLHttpRequest'
                else 'billing/payment_result.html')
    return render(request, template, {**_invoice_details(invoice), 'outcome': outcome, 'title': outcome['title']})


@never_cache
@require_http_methods(['GET','POST'])
def payment(request, invoice_id):
    # Older hosted invoices retain the checkout URL supplied at creation.
    if request.method == 'GET' and (
            request.headers.get('Sec-Fetch-Site') == 'cross-site'
            or (request.headers.get('X-Billing-Refresh') != '1' and
                request.session.get('hosted_checkout_invoice') == str(invoice_id))):
        return redirect('invoice-result', invoice_id)
    denied=access(request)
    if denied:
        if request.method == 'GET':
            request.session['payment_result_return'] = {'invoice':str(invoice_id), 'cancelled':False}
        return denied
    invoices=Invoice.objects.select_related('subscription__owner', 'billed_package')
    if not request.user.is_superuser:invoices=invoices.filter(subscription__owner=request.user)
    invoice=get_object_or_404(invoices,pk=invoice_id)
    error='';notice=''
    methods_error = ''
    missing_selection = False
    if request.method=='POST':
        try:
            action = request.POST.get('action')
            if action == 'pay':
                # A direct click can arrive after settlement or while the gateway is offline.
                if invoice.review_required or invoice.paid_at:
                    return redirect('invoice-checkout', invoice.pk)
                provider = CryptoCheckout.objects.filter(invoice=invoice).values_list('provider', flat=True).first()
                try:
                    environment, _ = get_provider(provider or settings.CRYPTO_PROVIDER).configuration()
                except ValidationError:
                    return redirect('invoice-checkout', invoice.pk)
                from .customer_access import tester_for_invoice
                tester = tester_for_invoice(invoice, environment)
                if provider and tester and not CryptoCheckout.objects.filter(invoice=invoice,tester_grant=tester).exists():
                    tester = None
                if environment == 'sandbox' and not tester:
                    return redirect('invoice-checkout', invoice.pk)
            if action in ('create', 'pay'):
                # Only the explicit selector submits a method. A direct pay click
                # asks the adapter to decide whether the customer must choose.
                network = request.POST.get('network', '') if action == 'create' else ''
                if (action == 'create' and settings.CRYPTO_PROVIDER == 'nowpayments' and not network
                        and not CryptoCheckout.objects.filter(invoice=invoice).exists()):
                    raise PaymentMethodRequired('Choose a payment currency and network to continue.')
                item=crypto.checkout(request.user, invoice.pk, network=network)
                if (action == 'pay' or request.POST.get('open_provider')) and item.url and item.state in ('ready', 'pending') and (item.pay_currency or item.provider != 'nowpayments'):
                    if not can_open_hosted_checkout(with_payment_deadline(invoices).get(pk=invoice.pk)):
                        return redirect('invoice-checkout', invoice.pk)
                    environment, _ = get_provider(item.provider).configuration()
                    if environment != item.environment:
                        return redirect('invoice-checkout', invoice.pk)
                    request.session['hosted_checkout_invoice'] = str(invoice.pk)
                    return redirect(item.url)
                notice=item.explanation or 'Checkout is being prepared. Check again shortly.'
            elif request.POST.get('action')=='check':
                item=get_object_or_404(CryptoCheckout,invoice=invoice)
                # Customers may refresh only references received from a signed
                # callback; owner recovery may supply a provider-dashboard ID.
                refs=list(item.payments.values_list('payment_id',flat=True))
                supplied=request.POST.get('payment_id','').strip()
                if supplied and request.user.is_superuser:refs=[supplied]
                if not refs:raise ValidationError('No payment notification has arrived yet. Wait for confirmation, or ask the administrator to check the payment reference.')
                for ref in refs[:20]:item=crypto.verify_payment(item.pk,ref)
                notice=item.explanation
            else:raise ValidationError('Choose a payment action.')
        except PaymentMethodRequired as exc:
            if action == 'pay':
                return redirect('invoice-checkout', invoice.pk)
            missing_selection = True
            error = exc.messages[0]
        except PaymentMethodsUnavailable as exc:
            methods_error = exc.messages[0]
        except ValidationError as exc:error='; '.join(exc.messages)
        except IntegrityError:error='A payment update is already being processed. Refresh its status before trying again.'
    invoice = with_payment_deadline(invoices).get(pk=invoice.pk)
    item=CryptoCheckout.objects.filter(invoice=invoice).first()
    available = False
    environment = None
    if not invoice.paid_at and not invoice.review_required:
        try:
            environment, _ = get_provider(item.provider if item else settings.CRYPTO_PROVIDER).configuration()
            available = not item or item.environment == environment
        except ValidationError:
            pass
    from .commercial import payment_balance
    invoice.remaining = payment_balance(invoice)
    stale_quote = item and not crypto.quote_matches(item, invoice, invoice.remaining)
    state, label = invoice_state(invoice)
    expired_upgrade = bool(invoice.upgrade_terms and not invoice.paid_at and
                           not invoice.review_required and timezone.now() >= invoice.period_end)
    if expired_upgrade:
        state, label = 'review', 'Upgrade quote expired'
    networks = {}
    if available and not item and not expired_upgrade and settings.CRYPTO_PROVIDER == 'nowpayments':
        if not methods_error:
            try:
                networks = enabled_networks(invoice.currency, environment=environment)
                if missing_selection and 'btc' not in networks:
                    error = 'Choose an available USDT network to continue.'
            except PaymentMethodsUnavailable as exc:
                methods_error = exc.messages[0]
        available = bool(networks)
    from .customer_access import tester_for_invoice
    tester = tester_for_invoice(invoice, environment)
    if item and item.tester_grant_id != getattr(tester, 'pk', None):
        tester = None
    return response(request,'billing/crypto.html',{**_invoice_details(invoice), 'title':'Payment checkout',
        'sandbox_tester':bool(tester),
        'sandbox_receipt':(item.payments.filter(provider_status='finished').order_by('-verified_at', '-pk')
                           .values_list('evidence', flat=True).first() if item and item.environment == 'sandbox' and item.state == 'review' else None),
        'networks':networks, 'methods_error':methods_error,
        'selected_network':PAYMENT_METHODS.get(item.pay_currency) if item else '',
        'legacy_checkout':bool(item and item.provider == 'nowpayments' and not item.pay_currency),
        'expired_upgrade':expired_upgrade,
        'stale_quote_message':('The upgrade period ended. Contact billing with this invoice reference if you sent funds.'
                               if expired_upgrade else crypto.STALE_CHECKOUT if stale_quote else ''),
        'offer_manual_payment':bool(error and available and not item),
        'checkout':item, 'watch_status': payment_progress(invoice),
        'contact_email':WebsiteOperator.objects.filter(pk=1).values_list('email', flat=True).first(),
        'gateway_available':available, 'can_open_provider':can_open_hosted_checkout(invoice),
        'sandbox_checkout':available and environment == 'sandbox',
        'state_key':state, 'state_label':label, 'error':error},notice,
        400 if error or (methods_error and request.method == 'POST') else 200)


@csrf_exempt
@require_POST
def ipn(request):
    try:
        if int(request.META.get('CONTENT_LENGTH') or 0)>65536:return JsonResponse({'accepted':False},status=413)
        crypto.notification('nowpayments',request.body,request.headers)
    except (ValidationError, ValueError, TypeError, CryptoCheckout.DoesNotExist):
        # A non-2xx response lets the provider retry transient verification failures.
        return JsonResponse({'accepted':False},status=400)
    except IntegrityError:
        return JsonResponse({'accepted':False},status=409)
    return JsonResponse({'accepted':True})
