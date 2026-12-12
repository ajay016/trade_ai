"""Windows capacity accounting. All admission decisions run inside a database transaction."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone
from billing.models import Subscription
from billing.services import entitlement, with_entitlement_facts
from trading.models import TradingAccount
from .models import BrokerTerminalTemplate, CapacityNotice, TerminalSlot, WindowsSeat, WorkerHost

FULL = 'Please wait while we prepare access for your MT5 account. Thank you for your patience.'
PAID_ACCOUNT_WAIT = 'We’ll email you as soon as you can add your MT5 account. There’s nothing you need to do in the meantime.'
STAGES = {'signup': 'Signup', 'checkout': 'Package checkout', 'payment': 'Paid package', 'account': 'Add trading account'}


def eligible_hosts():
    approved = BrokerTerminalTemplate.objects.filter(broker__in=['exness', '*'], actor__is_active=True,
                                                       actor__is_superuser=True)
    return WorkerHost.objects.filter(enabled=True, mode='mt5_readonly', pk__in=approved.values('host_id'))


def ready_hosts(hosts, at=None):
    from django.db.models import Q
    now = at or timezone.now()
    return hosts.filter(draining=False, heartbeat_at__range=(now-timedelta(seconds=90), now)).filter(
        Q(name=settings.LOCAL_MT5_NODE, hostconnection__isnull=True) | Q(hostconnection__worker__active=True))


def accepting_hosts(at=None):
    """Retain reservations during outages, but only admit accounts to connected agents."""
    return ready_hosts(eligible_hosts(), at)


def occupied(host):
    return host.used_slots() + host.bookings.count()


def fits(host, account):
    from .deletion_check import pending
    if host.used_slots() >= host.capacity or pending().filter(pk=account.pk).exists():
        return False
    if not ready_hosts(WorkerHost.objects.filter(pk=host.pk, enabled=True)).exists():
        return False
    booking = WindowsSeat.objects.filter(account=account).first()
    if booking:
        return booking.host_id == host.pk
    from .models import PendingAccountSetup
    if PendingAccountSetup.objects.filter(account=account, state__in=('waiting','cancelled','attention')).exists():
        return False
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
    """Keep existing promises, then allocate actual requests before unused allowances."""
    now = at or timezone.now()
    lock_pool()
    hosts = list(eligible_hosts().order_by('pk').select_for_update())
    if not hosts and getattr(settings, 'CAPACITY_HOSTLESS_FIXTURE', False):
        return None
    plan = booking_plan(hosts, now)
    if plan.removed:
        WindowsSeat.objects.filter(pk__in=plan.removed).delete()
    WindowsSeat.objects.bulk_create(plan.additions, batch_size=500)
    from .models import PendingAccountSetup, SetupPlacementEvent
    bound = {seat.account_id:seat.host_id for seat in plan.additions if seat.account_id}
    queued = PendingAccountSetup.objects.filter(pk__in=bound, state='waiting').values_list('pk', flat=True)
    SetupPlacementEvent.objects.bulk_create([SetupPlacementEvent(request_id=pk, host_id=bound[pk],
        reason='reserved_for_submission') for pk in queued], batch_size=500)
    # Reconciliation holds the pool lock. Batch shortages and their outbox rows
    # so a thousand waiting subscriptions do not add a thousand database round trips.
    notices = list(CapacityNotice.objects.filter(resolved_at=None).select_related('owner'))
    current = {item.owner_id: item for item in notices if item.stage == 'payment'}
    new, revised = [], []
    for owner, target in plan.targets.items():
        if plan.coverage[owner] >= target:
            continue
        item = current.get(owner)
        if item is None:
            new.append(CapacityNotice(owner_id=owner, stage='payment', required=target))
        elif item.required != target:
            item.required = target
            revised.append(item)
    from .capacity_alerts import queue_many
    queue_many(CapacityNotice.objects.bulk_create(new, batch_size=500), now)
    CapacityNotice.objects.bulk_update(revised, ['required'], batch_size=500)
    account_notices = [item.owner_id for item in notices if item.stage == 'account']
    from billing.models import Invoice
    formerly_paid = set(Invoice.objects.filter(subscription__owner_id__in=set(account_notices)-plan.targets.keys(),
        kind__in=('monthly','joining','package_change'), paid_at__isnull=False)
        .values_list('subscription__owner_id',flat=True).distinct())
    waiting = defaultdict(set)
    for owner, host in PendingAccountSetup.objects.filter(account__owner_id__in=account_notices,
            state='waiting').values_list('account__owner_id', 'account__windowsseat__host_id'):
        waiting[owner].add(host)
    resolved_ids = []
    for item in notices:
        if item.stage == 'payment':
            resolved = plan.coverage[item.owner_id] >= plan.targets.get(item.owner_id, 0)
        elif item.stage == 'checkout':
            # Legacy checkout blockers no longer apply. Paid shortages have their own notices.
            resolved = True
        elif item.stage == 'account' and item.owner_id in formerly_paid:
            # The paid request ended. A later subscription starts its own capacity wait.
            resolved = True
        elif item.stage == 'account' and item.owner_id in plan.targets:
            # Notify a paying customer only once a place is reserved specifically for them.
            if item.owner_id in waiting:
                if waiting[item.owner_id].issubset(plan.accepting):
                    resolved_ids.append(item.pk)
                continue
            resolved = any(b.account_id is None and b.host_id in plan.accepting for b in plan.bookings[item.owner_id])
            if resolved and item.owner.email:
                from .capacity_alerts import queue_account_ready
                queue_account_ready(item, now)
        else:
            resolved = any(plan.free.values()) or any(b.account_id is None and b.host_id in plan.accepting for b in plan.bookings[item.owner_id])
        if resolved:
            resolved_ids.append(item.pk)
    CapacityNotice.objects.filter(pk__in=resolved_ids).update(resolved_at=now)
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
    from .models import TrialRequest
    trial_hosts = dict(TrialRequest.objects.filter(state='approved').values_list('owner_id', 'host_id'))
    limits_by_owner = {}
    from billing.customer_access import trading_access
    subs = Subscription.objects.filter(owner__is_active=True, owner__is_superuser=False).select_related(
        'package', 'owner').order_by('created_at', 'pk')
    for sub in with_entitlement_facts(subs, now):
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
        trial_seats = limits_by_owner.get(owner, 0) if owner in trial_hosts else 0
        allowance = limits_by_owner.get(owner, 0) if seat.account_id else targets.get(owner, trial_seats)
        keep = seat.owner.is_active and (seat.owner.is_superuser and seat.account_id or
            len(active[owner]) + len(bookings[owner]) < allowance)
        if seat.host_id not in limits or seat.account_id in active[owner] or not keep:
            removed.append(seat.pk)
            continue
        bookings[owner].append(seat)
        used[seat.host_id] += 1

    # Honor committed promises first. Offer uncommitted space to actual paid requests
    # before creating additional unbound plan reservations.
    from .models import PendingAccountSetup
    queued = PendingAccountSetup.objects.filter(state='waiting', expires_at__gt=now).exclude(
        Q(account__packageaccountchoice__hosting_retained=False) |
        Q(account__packageaccountchoice__hosting_retained__isnull=True, account__packageaccountchoice__selected=False)).order_by('submitted_at', 'pk')
    def replace_promise(seat):
        bookings[seat.owner_id].remove(seat)
        if seat.pk is None:
            additions.remove(seat)
        else:
            removed.append(seat.pk)

    for account, owner in queued.values_list('account_id', 'account__owner_id'):
        if owner not in targets or account in active[owner] or account in pinned:
            continue
        bound = next((b for b in bookings[owner] if b.account_id == account), None)
        if bound and bound.host_id in accepting:
            continue
        # Bind the customer's existing promise first. An unbound promise on an
        # offline machine can move without touching any installed terminal.
        unbound = [b for b in bookings[owner] if b.account_id is None]
        prior = next((b for b in unbound if b.host_id in accepting), None)
        if bound and prior:
            replace_promise(bound)
            replace_promise(prior)
            swapped = [WindowsSeat(owner_id=owner, host_id=prior.host_id, account_id=account),
                       WindowsSeat(owner_id=owner, host_id=bound.host_id)]
            additions.extend(swapped)
            bookings[owner].extend(swapped)
            continue
        host = prior.host_id if prior else next((k for k in limits if k in accepting and used[k] < limits[k]), None)
        if host is not None and (bound or unbound):
            prior = bound or prior or unbound[0]
            replace_promise(prior)
            used[prior.host_id] -= 1
        if len(active[owner]) + len(bookings[owner]) >= targets[owner]:
            continue
        if host is None:
            continue
        booking = WindowsSeat(host_id=host, owner_id=owner, account_id=account)
        additions.append(booking)
        bookings[owner].append(booking)
        used[host] += 1

    open_owners = [owner for owner, target in targets.items() if target > len(active[owner]) + len(bookings[owner])]
    candidates_by_owner = defaultdict(list)
    candidates = (TradingAccount.objects.filter(owner_id__in=open_owners)
                  .exclude(pendingaccountsetup__state__in=('attention','cancelled'))
                  .exclude(packageaccountchoice__selected=False).order_by('owner_id', 'created_at', 'pk'))
    for owner_id, account_id in candidates.values_list('owner_id', 'pk').iterator():
        candidates_by_owner[owner_id].append(account_id)
    for owner in open_owners:
        target = targets[owner]
        assigned = active[owner] | {b.account_id for b in bookings[owner] if b.account_id}
        remaining = target - len(active[owner]) - len(bookings[owner])
        if remaining <= 0:
            continue
        # A parked installation must reclaim its own machine.
        accounts = [pk for pk in candidates_by_owner[owner] if pk not in assigned][:remaining]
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

    # A trial account can be removed and added again during its approved period.
    for owner, host in trial_hosts.items():
        if owner in targets or host not in accepting:
            continue
        missing = limits_by_owner.get(owner, 0) - len(active[owner]) - len(bookings[owner])
        for _ in range(min(missing, limits[host] - used[host])):
            seat = WindowsSeat(host_id=host, owner_id=owner)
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
    from .models import TrialRequest
    if not owner.ever_paid_at and TrialRequest.objects.filter(owner=owner, state='approved').exists():
        raise ValidationError(FULL, code='windows_capacity_full')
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
