import re
from collections import defaultdict
from datetime import timedelta
from ipaddress import IPv4Address

from django.conf import settings
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.db.models import Count, Exists, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from billing.models import Invoice
from operations.capacity import eligible_hosts
from operations.host_setup import machine_counts, machines_with_counts
from operations.models import CapacityNotice, TerminalSlot, WindowsSeat, WorkerHost
from .tables import paginate
from .views import allowed


def _guide_server(address, hostname, fingerprint, pattern):
    # Never put free-form environment or request text into a copyable shell command.
    try:
        ip = str(IPv4Address(address))
    except ValueError:
        return None
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]{0,252}', hostname) or not re.fullmatch(pattern, fingerprint):
        return None
    return dict(ip=ip, hostname=hostname, fingerprint=fingerprint)


@never_cache
@require_GET
def server_access(request):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    return render(request, 'portal/server_access.html', {
        'title': 'Server access',
        'linux': _guide_server(settings.GUIDE_LINUX_IP, settings.GUIDE_LINUX_HOST,
                               settings.GUIDE_LINUX_HOST_KEY, r'SHA256:[a-zA-Z0-9+/]{43}'),
        'windows': _guide_server(settings.GUIDE_WINDOWS_IP, settings.GUIDE_WINDOWS_HOST,
                                 settings.GUIDE_WINDOWS_THUMBPRINT, r'[A-Fa-f0-9]{40}'),
    })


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


@never_cache
@require_GET
def setup_history(request, account_id):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    from operations.models import PendingAccountSetup
    job = get_object_or_404(PendingAccountSetup.objects.defer('protected_details').select_related('account__owner'),
                            pk=account_id)
    try:
        events, page, _ = paginate(request, job.placements.select_related('host'), {'time':'recorded_at'}, '-time')
    except ValueError:
        return HttpResponse('Invalid page.', status=400)
    return render(request, 'portal/setup_history.html', dict(title='Assignment history',
                  job=job, events=events, paging=page))


@never_cache
@require_http_methods(['GET','POST'])
def setup_requests(request):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    from operations.models import PendingAccountSetup, SetupPlacementEvent
    if request.method == 'POST':
        from operations.pending_setup import retry_setup
        from uuid import UUID
        try:
            account_id = UUID(request.POST.get('account', ''))
            retry_setup(request.user, account_id)
        except (ValueError, PendingAccountSetup.DoesNotExist):
            return HttpResponse('Unknown setup request.', status=404)
        except ValidationError as exc:
            messages.error(request, ' '.join(exc.messages))
        else:
            messages.success(request, 'Setup queued for the next available worker cycle.')
        return redirect(request.get_full_path())
    last_assignment = SetupPlacementEvent.objects.filter(request_id=OuterRef('pk')).order_by('-recorded_at','-pk')
    jobs = PendingAccountSetup.objects.defer('protected_details').select_related('account__owner').annotate(
        assigned_at=Subquery(last_assignment.values('recorded_at')[:1]),
        machine=Coalesce('account__terminalpreparation__slot__host__name', 'account__windowsseat__host__name'))
    search = request.GET.get('q', '').strip()
    state = request.GET.get('state', '')
    states = ('waiting', 'verifying', 'attention', 'connected', 'cancelled')
    if len(search) > 254 or (state and state not in states):
        return HttpResponse('Invalid search.', status=400)
    if search:
        jobs = jobs.filter(Q(account__owner__email__icontains=search) | Q(account__label__icontains=search))
    if state:
        jobs = jobs.filter(state=state)
    try:
        rows, paging, _ = paginate(request, jobs, {'submitted': 'submitted_at'}, 'submitted')
    except ValueError:
        return HttpResponse('Invalid page.', status=400)
    return render(request, 'portal/setup_requests.html', dict(title='Account setup requests', rows=rows,
                  paging=paging, search=search, state=state, states=states))


def fleet_rows(rows, now, state):
    from django.db.models import Case, CharField, F, IntegerField, Value, When
    from django.db.models.functions import Greatest, Lower, Coalesce, NullIf
    online = (Q(enabled=True, heartbeat_at__range=(now - timedelta(seconds=90), now)) &
              (Q(name=settings.LOCAL_MT5_NODE, hostconnection__isnull=True) | Q(hostconnection__worker__active=True)))
    rows = rows.annotate(
        sort_label=Lower(Coalesce(NullIf('display_name', Value('')), 'name', output_field=CharField())),
        # Missing heartbeat and missing worker produce SQL NULL. These servers
        # must remain discoverable under the offline filter.
        online=Case(When(online, then=True), default=False), occupied=F('installed') - F('cleaning'),
        free=Case(When(accepts_bookings=True, then=Greatest(F('capacity') - F('reserved') - F('installed'), 0)),
                  default=0, output_field=IntegerField()))
    filters = {'': Q(), 'online': Q(online=True), 'offline': Q(online=False),
               'available': Q(free__gt=0), 'cleanup': Q(cleaning__gt=0), 'paused': Q(accepts_bookings=False)}
    if state not in filters:
        raise ValueError('Invalid server filter.')
    return rows.filter(filters[state])


FLEET_SORTS = dict(name='sort_label', order='registration_order', heartbeat='heartbeat_at',
                   limit='capacity', used='occupied', reserved='reserved', available='free', cleanup='cleaning', checks='concurrency')


def _guide_route(host, counts):
    """Choose a diagnostic step, never enroll, activate or change admission here."""
    if not host:
        return 'register-server', '5 · Check registration', 'No machine with this ID. Check the spelling before registering a new server.'
    connection = getattr(host, 'hostconnection', None)
    if not host.enabled:
        return 'reconnect', '7 · Review server access', 'Server disabled. Check its status before attempting a reconnect.'
    if not connection and host.name == settings.LOCAL_MT5_NODE:
        if host.online:
            return 'assign', '8 · Check assignments', 'Local installation. Skip remote pairing.'
        return 'reconnect', '7 · Check local services', 'Local installation. Skip remote pairing.'
    if not connection or not connection.worker_id:
        if connection and connection.enrolled_at:
            return 'reconnect', '7 · Review prior enrollment', 'Previously enrolled. Check the existing installation before pairing.'
        return 'pair', '6 · Pair the worker', 'Registered without a paired worker. Check for an existing installation first.'
    if not connection.worker.active:
        return 'reconnect', '7 · Review worker access', 'Worker access is inactive. Check its registration before reinstalling.'
    if not host.online:
        return 'reconnect', '7 · Reconnect', 'Already paired. There is no current heartbeat.'
    if host.draining:
        return 'assign', '8 · Check assignments', 'Paired and online. New assignments are paused.'
    if not counts['accepts_bookings']:
        return 'assign', '8 · Check readiness', 'Paired and online. This machine cannot accept new bookings yet.'
    if counts['cleaning']:
        return 'assign', '8 · Check cleanup', 'Paired and online. Slots awaiting cleanup cannot be reassigned.'
    return 'verify', '9 · Check the account', 'Paired and online. Skip installation. Confirm which account owns each slot.'


@never_cache
@require_GET
def connection_guide(request):
    from billing.customer_access import sandbox_controls_enabled
    from operations.remote_agent import trusted_origin
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    now = timezone.now()
    machine = request.GET.get('machine', '').strip().lower()[:50]
    context = dict(title='Connection guide', checked=now, machine=machine,
                   local=settings.LOCAL_COMPOSE_CONTAINER, sandbox=sandbox_controls_enabled(),
                   reference=settings.WORKER_REFERENCE_HOST, local_reset=settings.DEBUG and settings.LOCAL_COMPOSE_CONTAINER)
    if machine:
        host = fleet_rows(machines_with_counts(), now, '').select_related(
            'hostconnection__worker').filter(name=machine).first()
        counts = machine_counts(host) if host else {}
        step, label, reason = _guide_route(host, counts)
        context.update(host=host, counts=counts, step=step, label=label, reason=reason)
    # A connectivity test needs only the configured HTTPS host and port.
    try:
        gateway = trusted_origin(settings.REMOTE_WORKER_ORIGIN)
        if re.fullmatch(r'[a-zA-Z0-9.:\-]+', gateway.hostname):
            context.update(gateway_host=gateway.hostname, gateway_port=gateway.port or 443)
    except ValueError:
        pass
    return render(request, 'portal/hosting_guide.html', context)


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
    payments = {}
    for owner, stage, required, pk in CapacityNotice.objects.filter(
            owner_id__in=ids, resolved_at=None).values_list('owner_id','stage','required','pk'):
        requests[owner][stage] = required
        if stage == 'payment':
            payments[owner] = pk
    receipts = Invoice.objects.in_bulk([row.invoice_id for row in rows if row.invoice_id])
    pool = eligible_hosts().values('pk')
    seats = dict(WindowsSeat.objects.filter(owner_id__in=ids, host_id__in=pool).values('owner_id')
                 .annotate(total=Count('pk')).values_list('owner_id','total'))
    installed = (TerminalSlot.objects.filter(parked__isnull=True)
                 .annotate(customer=Coalesce('terminalpreparation__account__owner_id','assignment__account__owner_id'),
                           mt5_account=Coalesce('terminalpreparation__account_id','assignment__account_id'))
                 .filter(customer__in=ids).values('customer').annotate(total=Count('mt5_account',distinct=True)))
    occupied = {row['customer']:row['total'] for row in installed}
    for row in rows:
        stages = requests[row.pk]
        row.placement_notice = payments.get(row.pk)
        row.receipt = receipts.get(row.invoice_id)
        row.reserved = seats.get(row.pk,0)
        row.in_use = occupied.get(row.pk,0)
        row.needed = max(0, stages['payment'] - row.reserved - row.in_use) if 'payment' in stages else None
        row.request_label = ('Account addition' if 'account' in stages else 'Package capacity'
                             if 'payment' in stages else 'Checkout' if 'checkout' in stages else 'Signup')


@never_cache
@require_http_methods(['GET','POST'])
def placement_review(request, notice_id):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    from operations.distribution import review, distribute
    try:
        if request.method == 'POST':
            result = distribute(request.user, notice_id, request.POST.get('approval'))
            summary = ', '.join(f"{s['label']} ({s['slots']})" for s in result['servers'][:5])
            if len(result['servers']) > 5:
                summary += f" and {len(result['servers'])-5} more servers"
            messages.success(request, f"Reserved {result['target']} slots for {result['customer']} across {summary}.")
            return redirect('hosting-overview')
        result = review(request.user, notice_id)
    except ValidationError as exc:
        return render(request, 'portal/placement_review.html', dict(
            title='Review allocation', error=' '.join(exc.messages)),status=409)
    from .tables import paginate_ordered
    try:
        servers, paging = paginate_ordered(request, result['servers'])
    except ValueError:
        return HttpResponse('Invalid page.',status=400)
    return render(request, 'portal/placement_review.html', dict(
        title='Review allocation', placement=result, servers=servers, paging=paging))


@never_cache
@require_http_methods(['GET','POST'])
def server_detail(request, machine_id):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    from django.contrib import messages
    from operations.models import BrokerTerminalTemplate, TrialTerminalRelease, ServerHealthCheck
    from operations.host_setup import set_host_drain, inventory_slots, slot_inventory_rows
    host = get_object_or_404(machines_with_counts(), pk=machine_id)
    from operations.worker_release import current_release, update_kit
    if request.method == 'GET' and request.GET.get('download') == 'update':
        try:
            kit = update_kit(request.user, host)
        except ValidationError as exc:
            return HttpResponse(' '.join(exc.messages), status=409)
        response = HttpResponse(kit,content_type='application/zip')
        response['Content-Disposition'] = 'attachment; filename="TradeHum-Worker-Update.zip"'
        return response
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update-command':
            from operations.worker_release import setup_command
            try:
                command = setup_command(request.user, host)
            except ValidationError as exc:
                return JsonResponse({'error': ' '.join(exc.messages)}, status=409)
            return JsonResponse({'command': command, 'message':
                f'Run this command on {host.label} in administrator PowerShell within 10 minutes. Keep assignments paused until you confirm the running release.'})
        if action == 'check-worker':
            from operations.server_health import request_check
            try:
                check = request_check(request.user, host.pk)
            except ValidationError as exc:
                return HttpResponse(' '.join(exc.messages), status=400)
            if request.headers.get('Accept') == 'application/json':
                return JsonResponse({'check': str(check.challenge)})
            return redirect('hosting-server', machine_id=host.pk)
        if action not in ('drain','resume-admission'):
            return HttpResponse('Unknown admission change.', status=400)
        set_host_drain(request.user, host.name, action == 'drain')
        messages.success(request, 'New assignments paused.' if action == 'drain' else 'New assignments resumed.')
        return redirect('hosting-server', machine_id=host.pk)
    now = timezone.now()
    heartbeat_age = int((now-host.heartbeat_at).total_seconds()) if host.heartbeat_at else None
    connection = getattr(host, 'hostconnection', None)
    enrolled = (bool(connection.worker_id and connection.worker.active) if connection else host.name == settings.LOCAL_MT5_NODE)
    counts = machine_counts(host)
    issue = ('Disabled' if not host.enabled else 'New assignments paused' if host.draining else
             'Worker enrollment required' if not enrolled else 'Waiting for a current heartbeat'
             if heartbeat_age is None or not 0 <= heartbeat_age <= 90 else
             'Approved terminal template required' if not host.accepts_bookings else
             'No free slots · awaiting cleanup' if counts['cleaning'] and not counts['available'] else
             'Ready for assignments')
    report = ServerHealthCheck.objects.filter(host=host).first()
    from operations.server_health import WINDOW
    report_pending = report and not report.reported_at and report.requested_at > now-WINDOW
    templates = list(BrokerTerminalTemplate.objects.filter(host=host).order_by('broker').values('broker','sha256'))
    template_check = 'No template digest reported'
    matched = False
    if report and report.reported_at and report.facts.get('template_sha256'):
        matched = any(item['sha256'] == report.facts['template_sha256'] for item in templates)
        template_check = 'Matches approved template' if matched else 'Differs from approved templates'
    health = dict(report=report, report_pending=report_pending, template_check=template_check, matched=matched)
    from operations.models import WorkerReleaseReport
    try:
        published, _ = current_release()
    except ValidationError:
        published = ''
    release = WorkerReleaseReport.objects.filter(host=host).first() if connection and connection.worker_id else None
    if 'release' in request.GET:
        if not connection or not enrolled:
            return HttpResponse('Worker no longer enrolled.', status=409)
        return render(request, 'portal/worker_release.html', dict(release=release, published=published))
    if 'check' in request.GET:
        if not (enrolled and connection and report and request.GET['check'] == str(report.challenge)):
            return HttpResponse('The connection check changed. Start a new check.', status=409)
        return render(request, 'portal/worker_check.html', dict(**health, published=published, release=release,
            refreshed_host=host))
    search = request.GET.get('q','').strip()
    if len(search)>254:
        return HttpResponse('Invalid search.',status=400)
    slots = inventory_slots().filter(host=host).select_related(
        'terminalpreparation__account__accountworker', 'terminalpreparation__account__brokerenrollment',
        'assignment__account__accountworker', 'assignment__account__brokerenrollment').defer(
        'terminalpreparation__account__brokerenrollment__protected_secret',
        'assignment__account__brokerenrollment__protected_secret')
    if search:
        slots = slots.filter(Q(terminalcleanup__label__icontains=search) |
                             Q(terminalpreparation__account__label__icontains=search) |
                             Q(assignment__account__label__icontains=search) |
                             Q(terminalpreparation__account__owner__email__icontains=search) |
                             Q(assignment__account__owner__email__icontains=search))
    try:
        slots, page, _ = paginate(request,slots,{'slot':'name'},'slot')
    except ValueError:
        return HttpResponse('Invalid page.',status=400)
    rows = slot_inventory_rows(slots)
    for row in rows:
        if row['account'] and report and report.reported_at and report.facts.get('open_accounts') is not None:
            observed = str(row['account'].pk) in report.facts['open_accounts']
            row['windows'] = ('Open' if observed else 'Closed') + ' at ' + report.reported_at.strftime('%H:%M:%S UTC')
        worker = getattr(row['account'], 'accountworker', None)
        if worker:
            row['last_observed'] = worker.last_success_at
            row['worker_code'] = worker.code
            enrollment = getattr(row['account'], 'brokerenrollment', None)
            if enrollment and not enrollment.verified_at:
                from operations.mt5_directory import DIRECTORY_ERRORS
                row['worker_code'] = DIRECTORY_ERRORS.get(enrollment.code, enrollment.code)
    cleanup = TrialTerminalRelease.objects.filter(confirmed_at=None, account__terminalpreparation__slot__host=host,
        account__terminalpreparation__slot__parked__isnull=True)
    release_jobs = {j.pk:j for j in cleanup.filter(pk__in=[row['account'].pk for row in rows if row['account']])}
    for row in rows:
        job = release_jobs.get(row['account'].pk) if row['account'] else None
        if job and row['imported']:
            row['cleanup'] = 'Imported terminal · waiting for its Windows process to exit. Capacity is still occupied.'
        elif job:
            row['cleanup'] = ('Awaiting shutdown confirmation' if job.claimed_at else
                'Trial ended · awaiting cleanup' if job.reason == 'trial' else 'Downgrade · awaiting a verified flat account')
    return render(request, 'portal/hosting_server.html', dict(title=host.label, host=host, counts=counts,
        published=published, release=release, status=issue, age=heartbeat_age, search=search, rows=rows, paging=page,
        **health, remote=bool(connection and enrolled),
        brokers=[item['broker'] for item in templates],
        cleanup=cleanup.filter(reason='trial').count(), downgrade_cleanup=cleanup.filter(reason='downgrade').count()))


@never_cache
@require_http_methods(['GET','POST'])
def transfer_account(request, account_id):
    from django.db.models import F
    from operations.host_transfer import available_hosts, cancel, start
    from operations.models import TerminalPreparation, TerminalTransfer
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    prep=get_object_or_404(TerminalPreparation.objects.select_related('account','slot__host','template'),pk=account_id)
    history=TerminalTransfer.objects.filter(account_id=account_id).select_related('source','destination')
    if request.method=='POST':
        try:
            if request.POST.get('action')=='cancel':
                move=get_object_or_404(history,pk=request.POST.get('move'))
                cancel(request.user,move.pk)
                messages.success(request,'Rollback requested. The worker will confirm cleanup.')
            elif request.POST.get('action')=='transfer':
                if request.POST.get('confirm')!='yes':
                    raise ValidationError('Confirm that trading management may pause during the transfer.')
                start(request.user,account_id,request.POST.get('destination',''))
                messages.success(request,'Transfer requested. Refresh to check progress.')
            else:
                return HttpResponse('Unknown transfer action.',status=400)
        except ValidationError as exc:
            messages.error(request,' '.join(exc.messages))
        return redirect('hosting-transfer',account_id=account_id)
    hosts=machines_with_counts().filter(pk__in=available_hosts(timezone.now()).filter(draining=False),
        brokerterminaltemplate__broker=prep.template.broker,brokerterminaltemplate__sha256=prep.template.sha256,
        brokerterminaltemplate__size=prep.template.size,brokerterminaltemplate__actor__is_active=True,
        brokerterminaltemplate__actor__is_superuser=True).exclude(pk=prep.slot.host_id)
    search=request.GET.get('q','')[:80]
    hosts=hosts.filter(Q(name__icontains=search)|Q(display_name__icontains=search)).annotate(
        free=F('capacity')-F('installed')-F('reserved')).filter(free__gt=0)
    try:
        choices, pages, _ = paginate(request,hosts,{'name':'name'},'name',prefix='server_')
        moves, log_pages, _ = paginate(request,history,{'created':'created_at'},'-created',prefix='move_')
    except ValueError:
        return HttpResponse('Invalid page.',status=400)
    return render(request,'portal/hosting_transfer.html',dict(title='Move terminal',prep=prep,
        choices=choices,pages=pages,moves=moves,log_pages=log_pages,search=search,
        pending=history.filter(finished_at=None).first()))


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
                 (Q(name=settings.LOCAL_MT5_NODE,hostconnection__isnull=True) | Q(hostconnection__worker__active=True)))
    fleet = WorkerHost.objects.filter(mode='mt5_readonly')
    totals = fleet.aggregate(registered=Count('pk'), online=Count('pk',filter=connected))
    hosts = machines_with_counts().filter(mode='mt5_readonly').select_related('workerreleasereport')
    server_search = request.GET.get('server','').strip()
    if len(server_search)>80:
        return HttpResponse('Invalid server search.', status=400)
    if server_search:
        hosts = hosts.filter(Q(name__icontains=server_search) | Q(display_name__icontains=server_search))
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
        hosts = fleet_rows(hosts, now, request.GET.get('state',''))
        customers, customer_page, queue_headers = paginate(request,waiting,{'since':'waiting_since','email':'email','package':'subscription__package__name'},'since',prefix='queue_')
        servers, server_page, server_headers = paginate(request,hosts,FLEET_SORTS,'order',prefix='server_')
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
        queue_headers=queue_headers,server_headers=server_headers,customer_page=customer_page,server_page=server_page,customers=customers,servers=servers,
        totals=totals,counts=counts,checked=now,email=search,scope=scope,server_search=server_search,
        database_name=settings.DATABASES['default']['NAME']))
