import hashlib
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_http_methods
from .models import Invoice, CryptoCheckout
from .portal import access, response
from . import nowpayments


@never_cache
@require_http_methods(['GET','POST'])
def payment(request, invoice_id):
    denied=access(request)
    if denied:return denied
    invoices=Invoice.objects.select_related('subscription__owner')
    if not request.user.is_superuser:invoices=invoices.filter(subscription__owner=request.user)
    invoice=get_object_or_404(invoices,pk=invoice_id)
    error='';notice=''
    if request.method=='POST':
        try:
            if request.POST.get('action')=='create':
                item=nowpayments.checkout(request.user, invoice.pk)
                notice=item.explanation or 'Checkout is being prepared. Check again shortly.'
            elif request.POST.get('action')=='check':
                item=get_object_or_404(CryptoCheckout,invoice=invoice)
                # Customers may refresh only references received from a signed
                # callback; owner recovery may supply a provider-dashboard ID.
                refs=list(item.payments.values_list('payment_id',flat=True))
                supplied=request.POST.get('payment_id','').strip()
                if supplied and request.user.is_superuser:refs=[supplied]
                if not refs:raise ValidationError('No payment notification has arrived yet. Wait for confirmation, or ask the administrator to check the payment reference.')
                for ref in refs[:20]:item=nowpayments.verify_payment(item.pk,ref)
                notice=item.explanation
            else:raise ValidationError('Choose a payment action.')
        except ValidationError as exc:error='; '.join(exc.messages)
        except IntegrityError:error='A payment update is already being processed. Refresh its status before trying again.'
    invoice.refresh_from_db()
    item=CryptoCheckout.objects.filter(invoice=invoice).first()
    from .commercial import payment_balance
    return response(request,'billing/crypto.html',{'title':'Pay with crypto','invoice':invoice,
        'checkout':item,'balance':payment_balance(invoice),'error':error},notice,400 if error else 200)


@csrf_exempt
@require_POST
def ipn(request):
    try:
        if int(request.META.get('CONTENT_LENGTH') or 0)>65536:return JsonResponse({'accepted':False},status=413)
        data=nowpayments.decode_signed(request.body,request.headers.get('x-nowpayments-sig',''))
        item=CryptoCheckout.objects.get(pk=data.get('order_id'))
        nowpayments.verify_payment(item.pk,data.get('payment_id'),event_digest=hashlib.sha256(request.body).hexdigest())
    except (ValidationError, ValueError, TypeError, CryptoCheckout.DoesNotExist):
        # A non-2xx response lets the provider retry transient verification failures.
        return JsonResponse({'accepted':False},status=400)
    except IntegrityError:
        return JsonResponse({'accepted':False},status=409)
    return JsonResponse({'accepted':True})
