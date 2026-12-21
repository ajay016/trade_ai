from collections import Counter, defaultdict

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.core.exceptions import ValidationError
from operations import notifications
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from django.contrib.auth import get_user_model
from django.db.models import CharField, Count, Q
from django.db.models.functions import Coalesce, Lower
from billing.customer_access import REGISTRATION_ACCESS_STATES, trading_access
from billing.models import CustomerAccessGrant
from billing.services import owner_plan_exempt
from trading.partner_verification import original_payment_due
from operations.capacity import STAGES, accepting_hosts, booking_plan, eligible_hosts
from operations.capacity_alerts import CapacitySettingsForm
from operations.models import CapacityNotice, TerminalSlot, WindowsSeat
from .views import allowed
from .tables import paginate_ordered
from operations.host_setup import local_terminal_paths


def customer_capacity(hosts, owner_ids):
    now = timezone.now()
    plan = booking_plan(hosts, now)
    shared = sum(plan.free.values())
    room = {key:count for key,count in plan.free.items() if key in plan.accepting}
    free_members = CustomerAccessGrant.objects.filter(kind=CustomerAccessGrant.FREE, ended_at=None)
    users = (get_user_model().objects.exclude(team_membership__isnull=False, team_membership__accepted_at=None)
             .select_related('subscription__package', 'trial_request')
             .annotate(registered=Count('tradingaccount', distinct=True), email_key=Lower('email'))
             .filter(Q(subscription__isnull=False) | Q(registered__gt=0) | Q(pk__in=owner_ids)
                     | Q(email_key__in=free_members.values('email'))).order_by('email','pk'))
    rows = []
    for user in users:
        sub = getattr(user, 'subscription', None)
        owner = owner_plan_exempt(user)
        access = trading_access(user, sub, now) if not owner else {}
        active = user.is_active and access.get('state') in REGISTRATION_ACCESS_STATES
        limit = None if owner else access['slots'] if active else 0
        reserved = sum(seat.account_id is None and seat.host_id in plan.accepting for seat in plan.bookings.get(user.pk, ()))
        remaining = max(0,limit-user.registered) if limit is not None else None
        # Fragmented free space cannot be used by a waiting package.
        grouped = user.pk in plan.targets or access.get('state') == 'trial' and hasattr(user, 'trial_request')
        placement = ''
        if owner:
            from operations.placement import next_owner_placement
            held = Counter(s.host_id for s in plan.bookings.get(user.pk, ()))
            decision = next_owner_placement(room, plan.installed.get(user.pk, Counter()), held)
            placement = decision.state
            can_add = 0
            if placement == 'single':
                destination = next(iter(decision.layout))
                can_add = room[destination] + held[destination] - sum(held.values())
        else:
            can_add = min(remaining, reserved if grouped else shared + reserved)
        blocked = active and original_payment_due(user.pk, now)
        waiting = max(0,remaining-can_add) if remaining is not None and not blocked else None
        package = {'trial':'Free trial','complimentary':'Complimentary access'}.get(access.get('state'))
        rows.append(dict(user=user, package='Workspace owner' if owner else package or (sub.package.name if sub else 'No package'),
                         limit=limit, registered=user.registered, can_add=0 if blocked else can_add,
                         waiting=waiting, blocked=blocked, inactive=not active and not owner,
                         placement=placement, shared=0 if blocked else max(0,can_add-reserved)))
    return rows


def capacity_overview():
    hosts = list(eligible_hosts().order_by('registration_order'))
    eligible = {host.pk for host in hosts}
    limits = {host.name: host.capacity for host in hosts}
    used = {name: 0 for name in limits}
    held = used.copy()
    customers = {}
    seats = WindowsSeat.objects.order_by('owner__email','pk')
    excluded = seats.exclude(host_id__in=eligible).select_related('owner','host','account')
    released_by_owner = defaultdict(list)

    def allocation(owner_id, machine):
        key = (owner_id, machine)
        if key not in customers:
            customers[key] = dict(machine=machine, used=0, used_labels=[], available=0, linked=[])
        return customers[key]

    # Global counters need the whole fleet, but no credentials, control records or full account objects.
    slots = TerminalSlot.objects.filter(host_id__in=eligible).annotate(
        customer_id=Coalesce('terminalpreparation__account__owner_id','assignment__account__owner_id'),
        account_label=Coalesce('terminalpreparation__account__label','assignment__account__label','terminalcleanup__label','name',output_field=CharField()))
    paths = local_terminal_paths() if settings.LOCAL_MT5_NODE in limits else None
    windows_unknown = windows_open = 0
    for host, owner_id, parked, label, path in slots.order_by('host__name','name','pk').values_list(
            'host__name','customer_id','parked__pk','account_label','terminal_path').iterator():
        if host != settings.LOCAL_MT5_NODE or paths is None:
            windows_unknown += 1
        elif path.casefold() in paths:
            windows_open += 1
        if parked is None:
            used[host] += 1
            row = allocation(owner_id, host)
            row['used_labels'].append(label)
            row['used'] += 1
        elif owner_id:
            released_by_owner[owner_id].append(label)
    for owner_id, host, label in seats.filter(host_id__in=eligible).values_list('owner_id','host__name','account__label').iterator():
        held[host] += 1
        row = allocation(owner_id, host)
        if label is not None:
            row['linked'].append(label)
        else:
            row['available'] += 1
    installed, reserved = sum(used.values()), sum(held.values())
    assigned_users = {owner_id for owner_id, _ in customers if owner_id}
    customer_rows = customer_capacity(hosts, assigned_users)
    shortages = {}
    owners = {}
    for row in customer_rows:
        owner_id = row['user'].pk
        owners[owner_id] = row['user']
        row['released_accounts'] = released_by_owner.get(owner_id, [])
        if row['waiting']:
            shortages[owner_id] = row
            if owner_id not in assigned_users:
                allocation(owner_id, '')
    for (owner_id,_), row in customers.items():
        row['owner'] = owners.get(owner_id)
    rows = sorted(customers.values(), key=lambda r: (r['owner'] is None,
                  r['owner'].email if r['owner'] else '', r['machine']))
    for row in rows:
        row['held'] = row['available'] + len(row['linked'])
        # A plan shortage belongs to the user, even when their slots span machines.
        row['shortage'] = shortages.pop(row['owner'].pk, None) if row['owner'] else None
    accepting = set(accepting_hosts().values_list('name', flat=True))
    unused = {name:max(0, limit-used[name]-held[name]) for name,limit in limits.items()}
    free = sum(count for name,count in unused.items() if name in accepting)
    return dict(limit=sum(limits.values()), committed=installed+reserved, installed=installed,
                reserved=reserved, free=free, unavailable=sum(unused.values())-free,
                windows_open=windows_open, windows_unknown=windows_unknown,
                customer_rows=customer_rows, extra_slots_needed=sum(row['waiting'] or 0 for row in customer_rows),
                allocations=rows, excluded=excluded)


@never_cache
@require_http_methods(['GET', 'POST'])
def dashboard(request):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    if request.method == 'POST':
        # Backward compatibility for the old settings form, which always sent email.
        data = request.POST.copy()
        data['email_enabled'] = 'on'
        try:
            config = notifications.current(request.user)
            notifications.save(request.user, data, notifications.revision(config), confirmed=data.get('confirm') == 'yes')
        except ValidationError as exc:
            messages.error(request, ' '.join(exc.messages))
            return redirect('notification-settings')
        messages.success(request, 'Capacity notification settings saved.')
        return redirect('capacity-alerts')
    incidents = CapacityNotice.objects.select_related('owner').prefetch_related('deliveries')
    # PostgreSQL orders nulls last; open requests should always come first.
    from django.db.models import F
    order = [F('resolved_at').asc(nulls_first=True), '-created_at']
    selected = request.GET.get('request', '')
    if selected.isascii() and selected.isdecimal() and len(selected) <= 18:
        incidents = incidents.annotate(selected_request=Q(pk=int(selected)))
        order.insert(0, '-selected_request')
    overview = capacity_overview()
    try:
        incidents, incident_page = paginate_ordered(request, incidents.order_by(*order,'pk'), prefix='request_')
        for key in ('allocations','customer_rows','excluded'):
            overview[key], overview[key+'_page'] = paginate_ordered(request,overview[key],prefix=key+'_')
        for row in overview['allocations']:
            key = f"{row['owner'].pk if row['owner'] else 'unassigned'}_{row['machine']}_"
            for field in ('used_labels','linked'):
                visible, row[field+'_page'] = paginate_ordered(request,row[field],prefix=field+'_'+key)
                row[field] = visible.object_list
        for row in overview['customer_rows']:
            visible, row['released_page'] = paginate_ordered(request,row['released_accounts'],prefix=f"released_{row['user'].pk}_")
            row['released_accounts'] = visible.object_list
    except ValueError:
        return HttpResponse('Invalid table query',status=400)
    for item in incidents:
        item.stage_label = STAGES[item.stage]
    return render(request, 'portal/capacity.html', dict(title='Windows capacity', **overview,
        incidents=incidents, incident_page=incident_page, token_ready=bool(settings.CAPACITY_TELEGRAM_BOT_TOKEN)))


@never_cache
@require_http_methods(['GET', 'POST'])
def notification_settings(request):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponseForbidden('Owner access required.')
    config = notifications.current(request.user)
    token_ready = bool(settings.CAPACITY_TELEGRAM_BOT_TOKEN)
    if request.method == 'POST':
        action = request.POST.get('action', 'save')
        expected = request.POST.get('revision')
        try:
            if action == 'save':
                config = notifications.save(request.user, request.POST, expected,
                                            confirmed=request.POST.get('confirm') == 'yes')
                message = 'Notification settings saved.'
            else:
                message = notifications.test_channel(request.user, action, expected)
        except ValidationError as exc:
            return JsonResponse({'error':' '.join(exc.messages), 'fields':getattr(exc,'message_dict',{}),
                                 'confirm':getattr(exc,'code',None)=='confirm'}, status=400)
        return JsonResponse({'message':message, 'revision':notifications.revision(config)})
    return render(request, 'portal/notification_settings.html', {
        'title':'Notification settings', 'revision':notifications.revision(config),
        'token_ready':token_ready, 'form':CapacitySettingsForm(instance=config, initial={
            'telegram_enabled':bool(config.telegram_enabled and config.telegram_chat)}),
        'owners':get_user_model().objects.filter(is_active=True, is_superuser=True).exclude(email='').values_list('email',flat=True),
    })
