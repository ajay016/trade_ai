from collections import defaultdict
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.db.models import Count, Exists, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from billing.models import Invoice
from operations.capacity import eligible_hosts
from operations.host_setup import machine_counts, machines_with_counts
from operations.models import CapacityNotice, TerminalSlot, WindowsSeat, WorkerHost
from .tables import paginate
from .views import allowed


@never_cache
@require_GET
def windows_installer(request):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    from operations.worker_release import pairing_installer
    try:
        payload = pairing_installer()
    except ValidationError:
        return HttpResponse('The Windows installer has not been published for this workspace.', status=503)
    response = HttpResponse(payload, content_type='application/zip')
    response['Content-Disposition'] = 'attachment; filename="TradeHum-Windows-Setup.zip"'
    return response


def waiting_customers():
    notices = CapacityNotice.objects.filter(owner_id=OuterRef('pk'), resolved_at=None)
    settlements = Invoice.objects.filter(
        subscription__owner_id=OuterRef('pk'), kind__in=('monthly','joining','package_change'),
        paid_at__isnull=False, amount__gt=0, review_required=False,
    ).order_by('-paid_at','-pk')
    return (get_user_model().objects.filter(is_superuser=False).filter(Exists(notices))
            .select_related('subscription__package').annotate(
                waiting_since=Subquery(notices.order_by('created_at','pk').values('created_at')[:1]),
                paid_shortage=Exists(notices.filter(stage='payment')) & Exists(settlements),
                invoice_id=Subquery(settlements.values('pk')[:1])))


def add_queue_details(rows):
    ids = [user.pk for user in rows]
    requests = defaultdict(dict)
    for owner, stage, required in CapacityNotice.objects.filter(
            owner_id__in=ids, resolved_at=None).values_list('owner_id','stage','required'):
        requests[owner][stage] = required
    receipts = Invoice.objects.in_bulk([row.invoice_id for row in rows if row.invoice_id])
    pool = eligible_hosts().values('pk')
    seats = dict(WindowsSeat.objects.filter(owner_id__in=ids, host_id__in=pool).values('owner_id')
                 .annotate(total=Count('pk')).values_list('owner_id','total'))
    installed = (TerminalSlot.objects.filter(parked__isnull=True,host_id__in=pool)
                 .annotate(customer=Coalesce('terminalpreparation__account__owner_id','assignment__account__owner_id'),
                           mt5_account=Coalesce('terminalpreparation__account_id','assignment__account_id'))
                 .filter(customer__in=ids).values('customer').annotate(total=Count('mt5_account',distinct=True)))
    occupied = {row['customer']:row['total'] for row in installed}
    for row in rows:
        stages = requests[row.pk]
        row.receipt = receipts.get(row.invoice_id)
        row.reserved = seats.get(row.pk,0)
        row.in_use = occupied.get(row.pk,0)
        row.needed = max(0, stages['payment'] - row.reserved - row.in_use) if 'payment' in stages else None
        row.request_label = ('Account addition' if 'account' in stages else 'Package capacity'
                             if 'payment' in stages else 'Checkout' if 'checkout' in stages else 'Signup')


@never_cache
@require_GET
def overview(request):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    now = timezone.now()
    threshold = now - timedelta(seconds=90)
    connected = (Q(enabled=True, heartbeat_at__range=(threshold,now)) &
                 (Q(name=settings.LOCAL_MT5_NODE) | Q(hostconnection__worker__active=True)))
    fleet = WorkerHost.objects.filter(mode='mt5_readonly')
    totals = fleet.aggregate(registered=Count('pk'), online=Count('pk',filter=connected))
    hosts = machines_with_counts().filter(mode='mt5_readonly').annotate(online=connected)
    waiting = waiting_customers()
    counts = waiting.aggregate(waiting=Count('pk'),paid=Count('pk',filter=Q(paid_shortage=True)))
    search = request.GET.get('email','').strip()
    scope = request.GET.get('queue','all')
    if len(search)>254 or scope not in ('all','paid'):
        return HttpResponse('Invalid queue filter.',status=400)
    if scope=='paid':
        waiting=waiting.filter(paid_shortage=True)
    if search:
        waiting=waiting.filter(email__icontains=search)
    try:
        customers, customer_page, _ = paginate(request,waiting,{'since':'waiting_since'},'since',prefix='queue_')
        servers, server_page, _ = paginate(request,hosts,{'name':'name'},'name',prefix='server_')
    except ValueError:
        return HttpResponse('Invalid page.',status=400)
    add_queue_details(customers)
    for host in servers:
        host.counts = machine_counts(host)
        if host.online:
            host.connection_status = 'Online'
        elif not host.enabled:
            host.connection_status = 'Disabled'
        elif host.name != settings.LOCAL_MT5_NODE and not getattr(getattr(host, 'hostconnection', None), 'worker_id', None):
            host.connection_status = 'Awaiting worker enrollment'
        elif host.heartbeat_at:
            host.connection_status = 'Offline'
        else:
            host.connection_status = 'No heartbeat yet'
    return render(request,'portal/hosting_overview.html',dict(title='Servers & waiting customers',
        customer_page=customer_page,server_page=server_page,customers=customers,servers=servers,
        totals=totals,counts=counts,checked=now,email=search,scope=scope,
        database_name=settings.DATABASES['default']['NAME']))
