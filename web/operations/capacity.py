"""Windows capacity accounting. All admission decisions run inside a database transaction."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone
from billing.models import Subscription
from billing.services import entitlement
from trading.models import TradingAccount
from .models import BrokerTerminalTemplate, CapacityNotice, TerminalSlot, WindowsSeat, WorkerHost

FULL = 'Please wait while we prepare access for your MT5 account. Thank you for your patience.'
PAID_ACCOUNT_WAIT = 'We’ll email you as soon as you can add your MT5 account. There’s nothing you need to do in the meantime.'
STAGES = {'signup': 'Signup', 'checkout': 'Package checkout', 'payment': 'Paid package', 'account': 'Add trading account'}


def eligible_hosts():
    approved = BrokerTerminalTemplate.objects.filter(broker__in=['exness', '*'], actor__is_active=True,
                                                       actor__is_superuser=True)
    return WorkerHost.objects.filter(enabled=True, mode='mt5_readonly', pk__in=approved.values('host_id'))


def accepting_hosts(at=None):
    """Retain reservations during outages, but only admit accounts to connected agents."""
    from django.db.models import Q
    now = at or timezone.now()
    return eligible_hosts().filter(Q(hostconnection__isnull=True) |
        Q(hostconnection__worker__active=True, heartbeat_at__range=(now-timedelta(seconds=90), now)))


def occupied(host):
    return host.used_slots() + host.bookings.count()


def fits(host, account):
    from worker_gateway.models import HostConnection
    if HostConnection.objects.filter(host=host).exists():
        now = timezone.now()
        if not HostConnection.objects.filter(host=host, worker__active=True, host__enabled=True,
                host__heartbeat_at__range=(now-timedelta(seconds=90), now)).exists():
            return False
    booking = WindowsSeat.objects.filter(account=account).first()
    if booking:
        return booking.host_id == host.pk
    return occupied(host) < host.capacity


def consume(host, account):
    if not fits(host, account):
        from .provisioning import FULL_HOST
        raise ValidationError(FULL_HOST)
    WindowsSeat.objects.filter(host=host, account=account).delete()


def notice(owner_id, stage, required, now):
    from .capacity_alerts import queue
    item, created = CapacityNotice.objects.get_or_create(owner_id=owner_id, stage=stage, resolved_at=None,
                                                         defaults={'required': required})
    if item.required != required:
        item.required = required
        item.save(update_fields=['required'])
    if created:
        queue(item, now)


def lock_pool():
    # A stable lock exists even before the first Windows machine has been configured.
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [85976033140])


@transaction.atomic
def reconcile(at=None):
    """Retain existing promises first, then fill outstanding paid allowances in signup order."""
    now = at or timezone.now()
    lock_pool()
    hosts = list(eligible_hosts().order_by('pk').select_for_update())
    if not hosts and getattr(settings, 'CAPACITY_HOSTLESS_FIXTURE', False):
        return None
    plan = booking_plan(hosts, now)
    if plan.removed:
        WindowsSeat.objects.filter(pk__in=plan.removed).delete()
    for seat in plan.additions:
        seat.save(force_insert=True)
    for owner, target in plan.targets.items():
        if plan.coverage[owner] < target:
            notice(owner, 'payment', target, now)
    for item in CapacityNotice.objects.filter(resolved_at=None).select_related('owner'):
        if item.stage == 'payment':
            resolved = plan.coverage[item.owner_id] >= plan.targets.get(item.owner_id, 0)
        elif item.stage == 'checkout':
            # Legacy checkout blockers no longer apply. Paid shortages have their own notices.
            resolved = True
        elif item.stage == 'account' and item.owner_id in plan.targets:
            # Notify a paying customer only once a place is reserved specifically for them.
            resolved = any(b.account_id is None and b.host_id in plan.accepting for b in plan.bookings[item.owner_id])
            if resolved and item.owner.email:
                from .capacity_alerts import queue_account_ready
                queue_account_ready(item, now)
        else:
            resolved = any(plan.free.values()) or any(b.account_id is None and b.host_id in plan.accepting for b in plan.bookings[item.owner_id])
        if resolved:
            CapacityNotice.objects.filter(pk=item.pk).update(resolved_at=now)
    return plan.free, plan.coverage


@dataclass
class BookingPlan:
    free: dict
    coverage: Counter
    bookings: dict
    targets: dict
    removed: list
    additions: list
    accepting: set


def booking_plan(hosts, now):
    """Calculate allocation in registration order without writing seats or sending alerts."""
    removed, additions = [], []
    limits = {h.pk: h.capacity for h in hosts}
    accepting = set(accepting_hosts(now).filter(pk__in=limits).values_list('pk', flat=True))
    physical = Counter()
    active = defaultdict(set)
    pinned = {}
    rows = TerminalSlot.objects.filter(host_id__in=limits).values_list(
        'host_id', 'parked__pk', 'terminalpreparation__account_id', 'assignment__account_id',
        'terminalpreparation__account__owner_id', 'assignment__account__owner_id')
    for host_id, parked, prep, assigned, prep_owner, assigned_owner in rows:
        account_id, owner_id = prep or assigned, prep_owner or assigned_owner
        if account_id:
            pinned[account_id] = host_id
        if parked is None:
            physical[host_id] += 1
            if account_id:
                active[owner_id].add(account_id)
    targets = {}
    limits_by_owner = {}
    from billing.customer_access import trading_access
    subs = Subscription.objects.filter(owner__is_active=True, owner__is_superuser=False).select_related(
        'package', 'owner').order_by('created_at', 'pk')
    for sub in subs:
        access = entitlement(sub, now)
        if access['state'] in ('paid', 'grace'):
            targets[sub.owner_id] = access['slots']
        if access['state'] in ('paid', 'grace', 'trial'):
            limits_by_owner[sub.owner_id] = access['slots']

    bookings = defaultdict(list)
    used = physical.copy()
    seats = WindowsSeat.objects.select_related('owner').order_by('account_id', 'pk')
    for seat in seats:
        owner = seat.owner_id
        # Only unbound seats belong to the package. An admitted draft also occupies a seat.
        if seat.account_id and owner not in limits_by_owner and not seat.owner.is_superuser:
            from billing.customer_access import REGISTRATION_ACCESS_STATES
            sub = Subscription.objects.filter(owner_id=owner).select_related('package').first()
            access = trading_access(seat.owner, sub, now)
            limits_by_owner[owner] = access['slots'] if access['state'] in REGISTRATION_ACCESS_STATES else 0
        allowance = limits_by_owner.get(owner, 0) if seat.account_id else targets.get(owner, 0)
        keep = seat.owner.is_active and (seat.owner.is_superuser and seat.account_id or
            len(active[owner]) + len(bookings[owner]) < allowance)
        if seat.host_id not in limits or seat.account_id in active[owner] or not keep:
            removed.append(seat.pk)
            continue
        bookings[owner].append(seat)
        used[seat.host_id] += 1

    for owner, target in targets.items():
        assigned = active[owner] | {b.account_id for b in bookings[owner] if b.account_id}
        remaining = target - len(active[owner]) - len(bookings[owner])
        if remaining <= 0:
            continue
        # A parked installation must reclaim its own machine.
        accounts = list(TradingAccount.objects.filter(owner_id=owner).exclude(pk__in=assigned)
                        .order_by('created_at').values_list('pk', flat=True)[:remaining])
        for index in range(remaining):
            account = accounts[index] if index < len(accounts) else None
            candidates = [pinned[account]] if account in pinned else limits
            host = next((key for key in candidates if key in accepting and used[key] < limits[key]), None)
            if host is None:
                if account in pinned:
                    continue
                break
            seat = WindowsSeat(host_id=host, owner_id=owner, account_id=account)
            additions.append(seat)
            bookings[owner].append(seat)
            used[host] += 1

    free = {host: max(0, limits[host] - used[host]) if host in accepting else 0 for host in limits}
    coverage = Counter({owner: len(accounts) for owner, accounts in active.items()})
    coverage.update({owner: len(items) for owner, items in bookings.items()})
    return BookingPlan(free, coverage, bookings, targets, removed, additions, accepting)


@transaction.atomic
def check_signup(owner):
    state = reconcile()
    if state is not None and not any(state[0].values()):
        notice(owner.pk, 'signup', 1, timezone.now())


def seat_for_registration(owner, at=None, *, paid_subscription=None):
    state = reconcile(at)
    if state is None:
        return None
    seat = WindowsSeat.objects.filter(owner=owner, account=None, host__in=accepting_hosts(at)).order_by('pk').first()
    if seat:
        return seat
    host = next((key for key, free in state[0].items() if free > 0), None)
    if host:
        held = WindowsSeat.objects.filter(owner=owner, account=None).order_by('pk').first()
        if held:
            held.host_id = host
            held.save(update_fields=['host'])
            return held
        return WindowsSeat.objects.create(owner=owner, host_id=host)
    message = FULL
    if paid_subscription and paid_subscription.invoices.filter(
        kind__in=('monthly', 'joining', 'package_change'), paid_at__isnull=False, amount__gt=0
    ).exists():
        message = PAID_ACCOUNT_WAIT
    raise ValidationError(message, code='windows_capacity_full')
