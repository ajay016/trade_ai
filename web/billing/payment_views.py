import json
from io import BytesIO
import qrcode
from qrcode.image.svg import SvgPathImage
from django.core.exceptions import ValidationError, ObjectDoesNotExist
from django.db import IntegrityError
from django.db.models import OuterRef, Subquery
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from accounts.views import authenticated
from .models import PaymentRoute, PaymentQuote, PaymentClaim, Invoice
from .payments import NETWORKS, create_route, invoice_customer, quote_invoice, submit_claim, review_claim, matches_balance
from .commercial import payment_balance
from .presentation import invoice_rows


def body(request,fields):
    value=json.loads(request.body)
    if not isinstance(value,dict) or set(value)!=set(fields):raise ValueError
    return value


def route_data(route):
    return {'id':str(route.pk),'label':route.label,'method':route.method,'network':route.network,
            'network_label':NETWORKS.get(route.network,'Binance Pay — no blockchain network'),
            'destination':route.destination,'active':route.active,'has_qr':bool(route.qr_payload)}


def quote_data(quote, remaining=None):
    if remaining is None:
        remaining = payment_balance(quote.invoice)
    return {'id':str(quote.pk),'invoice_id':str(quote.invoice_id),'invoice_amount':str(quote.invoice.amount),
            'remaining':str(remaining), 'quoted_balance':str(quote.quoted_balance if quote.quoted_balance is not None else quote.invoice.amount),
            'invoice_currency':quote.invoice.currency,'amount_usdt':str(quote.amount_usdt),'expires_at':quote.expires_at.isoformat(),
            'created_at':quote.created_at.isoformat(),'route':route_data(quote.route),
            'invoice_paid':bool(quote.invoice.paid_at),
            'can_pay':bool(quote.active and quote.route.active and not quote.invoice.paid_at and not quote.invoice.review_required
                           and timezone.now()<quote.expires_at
                           and matches_balance(quote, remaining))}


def claim_data(claim):
    return {'id':str(claim.pk),'quote':quote_data(claim.quote, getattr(claim, 'remaining', None)),'reference':claim.reference,'status':claim.status,
            'submitted_at':claim.submitted_at.isoformat(),'reviewed_at':claim.reviewed_at.isoformat() if claim.reviewed_at else None,
            'reason':claim.reason,'username':claim.quote.invoice.subscription.owner.username,
            'received_at':claim.received_at.isoformat() if claim.received_at else None,
            'received_amount_usdt':str(claim.received_amount_usdt) if claim.received_amount_usdt is not None else None}


def invalid(exc):
    if isinstance(exc,ObjectDoesNotExist):return JsonResponse({'error':'not_found'},status=404)
    detail='; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Check the fields. This receipt may already be used; refresh the records before retrying.'
    return JsonResponse({'error':'invalid_payment_request','detail':detail},status=400)


@require_GET
@authenticated
def workspace(request):
    quotes=PaymentQuote.objects.select_related('route','invoice__subscription__owner')
    claims=PaymentClaim.objects.select_related('quote__route','quote__invoice__subscription__owner')
    quotes=quotes.annotate(remaining=Subquery(invoice_rows(Invoice.objects.filter(pk=OuterRef('invoice_id'))).values('remaining')[:1]))
    claims=claims.annotate(remaining=Subquery(invoice_rows(Invoice.objects.filter(pk=OuterRef('quote__invoice_id'))).values('remaining')[:1]))
    if not request.user.is_superuser:
        quotes=quotes.filter(invoice__subscription__owner=request.user)
        claims=claims.filter(quote__invoice__subscription__owner=request.user)
    from portal.tables import paginate
    from django.db.models import Q
    search=request.GET.get('payment_search','').strip()
    if len(search)>100:return JsonResponse({'error':'invalid_payment_search'},status=400)
    if search:
        quotes=quotes.filter(Q(route__label__icontains=search)|Q(invoice__subscription__owner__email__icontains=search))
        claims=claims.filter(Q(reference__icontains=search)|Q(quote__invoice__subscription__owner__email__icontains=search))
    try:
        quotes,quote_pages,_=paginate(request,quotes,{'time':'created_at','amount':'amount_usdt'},'-time',prefix='quotes_')
        claims,claim_pages,_=paginate(request,claims,{'time':'submitted_at','status':'status'},'-time',prefix='claims_')
    except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
    result={'quotes':[quote_data(q, q.remaining) for q in quotes],
            'claims':[claim_data(c) for c in claims], 'quote_pages':quote_pages,'claim_pages':claim_pages,
            'automatic_verification':False,'asset':'USDT','can_review':request.user.is_superuser}
    if request.user.is_superuser:
        invoices=invoice_rows(Invoice.objects.filter(paid_at__isnull=True, review_required=False)).select_related('subscription__owner').order_by('period_start','pk')[:25]
        route_query=PaymentRoute.objects.all()
        if search:route_query=route_query.filter(label__icontains=search)
        try:route_rows,route_pages,_=paginate(request,route_query,{'time':'created_at','name':'label'},'-time',prefix='routes_')
        except ValueError:return JsonResponse({'error':'invalid_table_query'},status=400)
        result.update(routes=[route_data(r) for r in route_rows],route_pages=route_pages,networks=NETWORKS,
            invoices=[{'id':str(i.pk),'username':i.subscription.owner.username,'amount':str(i.remaining),'currency':i.currency} for i in invoices])
    return JsonResponse(result)


@require_POST
@authenticated
def routes(request):
    if not request.user.is_superuser:return JsonResponse({'error':'root_required'},status=403)
    try:
        value=body(request,['label','method','network','destination','qr_payload','receiving_verified'])
        route=create_route(request.user,value)
    except (ValueError,TypeError,ValidationError,IntegrityError) as exc:return invalid(exc)
    return JsonResponse({'route':route_data(route)},status=201)


@require_POST
@authenticated
def retire_route(request,route_id):
    if not request.user.is_superuser:return JsonResponse({'error':'root_required'},status=403)
    from django.db import transaction
    from .models import BillingAudit
    try:
        value=body(request,['reason'])
        from .payments import text
        reason=text(value['reason'],300)
        with transaction.atomic():
            route=PaymentRoute.objects.select_for_update().get(pk=route_id)
            if route.active:
                route.active=False;route.save(update_fields=['active'])
                BillingAudit.objects.create(actor=request.user,action='receiving_route_retired',reason=reason,after={'route_id':str(route.pk)})
    except (ValueError,TypeError,ValidationError,ObjectDoesNotExist) as exc:return invalid(exc)
    return JsonResponse({'route':route_data(route)})


@require_POST
@authenticated
def invoices(request):
    if not request.user.is_superuser:return JsonResponse({'error':'root_required'},status=403)
    try:
        value=body(request,['owner','package','slots'])
        invoice=invoice_customer(request.user,value['owner'],value['package'],value['slots'])
    except (ValueError,TypeError,ValidationError,ObjectDoesNotExist,IntegrityError) as exc:return invalid(exc)
    return JsonResponse({'invoice_id':str(invoice.pk)},status=201)


@require_POST
@authenticated
def quotes(request):
    if not request.user.is_superuser:return JsonResponse({'error':'root_required'},status=403)
    try:
        value=body(request,['invoice','route','amount_usdt','expires_at'])
        expiry=parse_datetime(value['expires_at'])
        if expiry is None:raise ValueError
        quote=quote_invoice(request.user,value['invoice'],value['route'],value['amount_usdt'],expiry)
    except (ValueError,TypeError,ValidationError,ObjectDoesNotExist,IntegrityError) as exc:return invalid(exc)
    return JsonResponse({'quote':quote_data(quote)},status=201)


@require_POST
@authenticated
def claims(request):
    try:
        value=body(request,['quote','reference'])
        claim=submit_claim(request.user,value['quote'],value['reference'])
    except (ValueError,TypeError,ValidationError,ObjectDoesNotExist,IntegrityError) as exc:return invalid(exc)
    return JsonResponse({'claim':claim_data(claim),'access_changed':False},status=201)


@require_POST
@authenticated
def reviews(request,claim_id):
    if not request.user.is_superuser:return JsonResponse({'error':'root_required'},status=403)
    try:
        value=body(request,['approve','reason','verified_reference','received_amount_usdt','received_at','credited_confirmed'])
        receipt_time=parse_datetime(value['received_at']) if value['received_at'] else None
        claim=review_claim(request.user,claim_id,approve=value['approve'],reason=value['reason'],
             verified_reference=value['verified_reference'],received_amount=value['received_amount_usdt'],
             received_at=receipt_time,credited_confirmed=value['credited_confirmed'])
    except (ValueError,TypeError,ValidationError,ObjectDoesNotExist,IntegrityError) as exc:return invalid(exc)
    return JsonResponse({'claim':claim_data(claim)})


@require_GET
@authenticated
def qr(request,quote_id):
    rows=PaymentQuote.objects.select_related('route','invoice__subscription')
    if not request.user.is_superuser:rows=rows.filter(invoice__subscription__owner=request.user)
    try:quote=rows.get(pk=quote_id)
    except ObjectDoesNotExist:return JsonResponse({'error':'not_found'},status=404)
    if not quote_data(quote)['can_pay'] or not quote.route.qr_payload:return JsonResponse({'error':'qr_unavailable'},status=409)
    # Locally generated geometry only; never embed uploaded SVG, HTML or scripts.
    output=BytesIO()
    qrcode.make(quote.route.qr_payload,image_factory=SvgPathImage,border=4).save(output)
    response=HttpResponse(output.getvalue(),content_type='image/svg+xml')
    response['Content-Security-Policy']="default-src 'none'; sandbox"
    response['X-Content-Type-Options']='nosniff'
    return response
