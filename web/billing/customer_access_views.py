from uuid import UUID
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.http import JsonResponse, HttpResponseBadRequest
from portal.tables import paginate_ordered
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from django.contrib import messages
from .customer_access import choose_free_account, end_test_period, set_membership, settle_test_checkout
from .models import CustomerAccessGrant, CryptoCheckout, Subscription
from .portal import access, response


def registered_customers():
    return get_user_model().objects.filter(is_active=True, is_superuser=False).exclude(email='')


@never_cache
@require_http_methods(['GET'])
def customer_options(request, kind):
    denied = access(request, True)
    if denied:
        return denied
    if kind not in dict(CustomerAccessGrant.KINDS):
        return JsonResponse({'error': 'Unknown access list.'}, status=404)
    try:
        page = int(request.GET.get('page', 1))
        if not 1 <= page <= 100000:
            raise ValueError
    except ValueError:
        return JsonResponse({'error': 'Invalid page.'}, status=400)
    enrolled = CustomerAccessGrant.objects.filter(kind=kind, ended_at=None).values('email')
    customers = registered_customers().annotate(email_key=Lower('email')).exclude(email_key__in=enrolled)
    for word in request.GET.get('q', '')[:254].split():
        customers = customers.filter(Q(first_name__icontains=word) | Q(last_name__icontains=word) | Q(email__icontains=word))
    offset = (page - 1) * 20
    rows = list(customers.order_by('email_key').values('public_id', 'first_name', 'last_name', 'email')[offset:offset + 21])
    results = []
    for row in rows[:20]:
        name = f"{row['first_name']} {row['last_name']}".strip()
        email = row['email']
        results.append({'id': str(row['public_id']), 'text': f'{name} · {email}' if name else email})
    return JsonResponse({'results': results, 'more': len(rows) > 20})


@never_cache
@require_http_methods(['GET','POST'])
def manage(request):
    denied = access(request, True)
    if denied:
        return denied
    notice = error = ''
    if request.method == 'POST':
        data = request.POST
        try:
            action = data.get('action')
            if action in ('add', 'invite', 'remove'):
                email = (data.get('email') or '').strip()
                if action == 'add':
                    try:
                        customer = registered_customers().get(public_id=UUID(data.get('customer_id', '')))
                    except (ValueError, get_user_model().DoesNotExist):
                        raise ValidationError('Select a registered customer from the search results.')
                    email = customer.email
                elif action == 'invite' and get_user_model().objects.filter(email__iexact=email).exists():
                    raise ValidationError('This email already has a profile. Select an active customer using the search above.')
                set_membership(request.user, data.get('kind'), email, add=action != 'remove')
                notice = f'{email} removed.' if action == 'remove' else f'{email} added.'
            elif action == 'simulate':
                settle_test_checkout(UUID(data['checkout']), actor=request.user)
                notice = 'Test invoice settled. No money collected.'
            elif action == 'expire':
                end_test_period(request.user, UUID(data['subscription']))
                notice = 'Test period ended. The customer can now renew or choose another package.'
            else:
                raise ValidationError('Choose an available action.')
        except ValidationError as exc:
            error = ' '.join(exc.messages)
        except (KeyError, ValueError, CryptoCheckout.DoesNotExist, Subscription.DoesNotExist):
            error = 'The requested test record could not be found.'
    active = CustomerAccessGrant.objects.filter(ended_at=None).order_by('email','pk')
    sections = []
    for kind, title in CustomerAccessGrant.KINDS:
        try:
            members, paging = paginate_ordered(request, active.filter(kind=kind), prefix=kind+'_')
        except ValueError:
            return HttpResponseBadRequest('Invalid membership page.')
        sections.append((kind,title,members,paging))
    sandbox = settings.NOWPAYMENTS_ENVIRONMENT == 'sandbox'
    testers = active.filter(kind='sandbox')
    pending = CryptoCheckout.objects.filter(tester_grant__in=testers, environment='sandbox',
        invoice__paid_at=None, invoice__review_required=False, provider_invoice_id__isnull=False,
        tester_grant__email__iexact=F('invoice__subscription__owner__email')).select_related('invoice__subscription__owner')
    unenrolled = CryptoCheckout.objects.filter(
        environment='sandbox', provider='nowpayments', invoice__paid_at=None, invoice__review_required=False,
        provider_invoice_id__isnull=False,
    ).filter(Q(tester_grant__isnull=True) | Q(tester_grant__ended_at__isnull=False)).select_related(
        'invoice__subscription__owner', 'invoice__billed_package').order_by('-created_at','pk')
    now = timezone.now()
    periods = Subscription.objects.select_related('owner','package').annotate(email_key=Lower('owner__email')).filter(
        email_key__in=testers.values('email'), owner__email_verified_at__isnull=False, payment_hold=False
    ).filter(Q(trial_end__gt=now) | Q(paid_through__gt=now,invoices__payment_reference__startswith='sandbox:')
    ).exclude(package_changes__state__in=('payment','waiting','scheduled')).distinct()
    controls = {}
    if sandbox:
        try:
            for name, records in [('pending', pending.order_by('created_at','pk')), ('periods', periods.order_by('owner__email','pk')), ('unenrolled', unenrolled)]:
                controls[name], controls[name+'_page'] = paginate_ordered(request,records,prefix=name+'_')
        except ValueError:
            return HttpResponseBadRequest('Invalid sandbox controls page.')
    return response(request, 'billing/customer_access.html', {'title':'Customer access', 'sections':sections,
        **controls, 'error':error, 'sandbox':sandbox, 'feedback_kind':request.POST.get('kind')}, notice,status=400 if error else 200)


@require_POST
def free_selection(request):
    denied = access(request)
    if denied:
        return denied
    try:
        choose_free_account(request.user, UUID(request.POST.get('account','')))
        messages.success(request,'Free account selected.')
    except (ValueError, ValidationError) as exc:
        messages.error(request,' '.join(exc.messages) if isinstance(exc, ValidationError) else 'Choose a trading account.')
    return redirect('/billing/')
