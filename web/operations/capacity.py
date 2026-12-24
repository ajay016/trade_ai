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
STAGES = {'signup': 'Signup', 'checkout': 'Package checkout', 'payment': 'Paid package',
          'account': 'Add trading account', 'distribution': 'Approved multi-server allocation'}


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
    if CapacityNotice.objects.filter(owner_id=account.owner_id, stage='payment', resolved_at=None).exists():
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
def reconcile(at=None, *, adding_team_owner=None):
    """Keep existing promises, then allocate actual requests before unused allowances."""
    lock_pool()
    hosts = list(eligible_hosts().order_by('registration_order').select_for_update())
    # A sync can commit while we wait for a host lock. Read time after all locks.
    now = at or timezone.now()
    if not hosts and getattr(settings, 'CAPACITY_HOSTLESS_FIXTURE', False):
        return None
    return apply_plan(booking_plan(hosts, now, adding_team_owner=adding_team_owner), now)


def apply_plan(plan, now):
    """Caller holds the pool and host locks for the whole decision."""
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
    notices = list(CapacityNotice.objects.filter(resolved_at=None))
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
    from .capacity_alerts import queue_access_emails, queue_many
    created = CapacityNotice.objects.bulk_create(new, batch_size=500)
    queue_many(created, now)
    queue_access_emails(created, 'wait_email', now)
    CapacityNotice.objects.bulk_update(revised, ['required'], batch_size=500)
    account_notices = {item.owner_id for item in notices if item.stage == 'account'}
    from billing.models import Invoice
    formerly_paid = set(Invoice.objects.filter(subscription__owner_id__in=account_notices-plan.targets.keys(),
        kind__in=('monthly','joining','package_change'), paid_at__isnull=False)
        .values_list('subscription__owner_id',flat=True).distinct())
    waiting = defaultdict(set)
    team_waiting = set()
    for owner, host, included in PendingAccountSetup.objects.filter(account__owner_id__in={item.owner_id for item in notices},
            state='waiting').values_list('account__owner_id', 'account__windowsseat__host_id', 'account__team_included'):
        waiting[owner].add(host)
        if included:
            team_waiting.add(owner)
    resolved_ids, ready = [], {}
    for item in notices:
        owner = item.owner_id
        covered = owner in plan.targets and plan.coverage[owner] >= plan.targets[owner]
        available = any(b.account_id is None and b.host_id in plan.accepting for b in plan.bookings[owner])
        if item.stage == 'payment':
            resolved = owner not in plan.targets or covered
        elif item.stage == 'signup' and owner in plan.targets:
            # A full pool can mean that this customer received the last place.
            resolved = covered or any(plan.free.values())
        elif item.stage == 'checkout':
            # Legacy checkout blockers no longer apply. Paid shortages have their own notices.
            resolved = True
        elif item.stage == 'account' and owner in waiting and (owner in plan.targets or owner in team_waiting):
            if waiting[owner].issubset(plan.accepting):
                resolved_ids.append(item.pk)
            continue
        elif item.stage == 'account' and owner in formerly_paid:
            # The paid request ended. A later subscription starts its own capacity wait.
            resolved = True
        elif item.stage == 'account' and owner in plan.targets:
            # Notify a paying customer only once a place is reserved specifically for them.
            resolved = covered and available
        else:
            resolved = any(plan.free.values()) or available
        if resolved:
            resolved_ids.append(item.pk)
            # A paid customer may never have opened the account form. Coalesce
            # overlapping waits and leave submitted accounts to setup completion.
            if (item.stage in ('payment', 'account', 'signup') and covered and available
                    and owner not in waiting
                    and (owner not in ready or item.pk > ready[owner].pk)):
                ready[owner] = item
    CapacityNotice.objects.filter(pk__in=resolved_ids).update(resolved_at=now)
    queue_access_emails(list(ready.values()), 'ready_email', now)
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
    installed: dict
    review: object = None


def booking_plan(hosts, now, *, review_owner=None, allow_split=False, adding_team_owner=None):
    """Calculate allocation in registration order without writing seats or sending alerts."""
    removed, additions = [], []
    limits = {h.pk: h.capacity for h in sorted(hosts, key=lambda h: h.registration_order)}
    # Invoice / trial timestamps can predate the latest heartbeat. Liveness
    # always uses the current clock, including for a delayed scheduled pass.
    accepting = set(accepting_hosts().filter(pk__in=limits).values_list('pk', flat=True))
    physical = Counter()
    active = defaultdict(set)
    pinned = {}
    # Only a submitted team account takes space. A promotion alone must not
    # reserve anything or displace a customer's paid group.
    from team.allowance import active_members
    from django.db.models import Exists, OuterRef
    included = TradingAccount.objects.filter(team_included=True).annotate(
        current=Exists(active_members().filter(user_id=OuterRef("owner_id"))))
    team_owners, active_included, inactive = set(), set(), set()
    for pk, owner, current in included.values_list("pk", "owner_id", "current"):
        if current:
            team_owners.add(owner)
            active_included.add(pk)
        else:
            inactive.add(pk)
    if adding_team_owner is not None:
        team_owners.add(adding_team_owner)
    # A paused or disabled host still owns its installations.
    rows = TerminalSlot.objects.values_list(
        'host_id', 'parked__pk', 'terminalpreparation__account_id', 'assignment__account_id',
        'terminalpreparation__account__owner_id', 'assignment__account__owner_id')
    for host_id, parked, prep, assigned, prep_owner, assigned_owner in rows:
        account_id, owner_id = prep or assigned, prep_owner or assigned_owner
        if account_id:
            pinned[account_id] = host_id
        if parked is None:
            physical[host_id] += 1
            if account_id and account_id not in inactive:
                active[owner_id].add(account_id)
    targets = {}
    from .models import TrialRequest
    trials = list(TrialRequest.objects.filter(state='approved').values_list('owner_id', 'host_id','host_layout'))
    trial_hosts = {owner:host for owner,host,_ in trials}
    trial_layouts = {owner:layout for owner,_,layout in trials}
    limits_by_owner = {}
    from billing.customer_access import trading_access
    subs = Subscription.objects.filter(owner__is_active=True, owner__is_superuser=False).select_related(
        'package', 'owner').order_by('created_at', 'pk')
    for sub in with_entitlement_facts(subs, now):
        access = entitlement(sub, now)
        if access['state'] in ('paid', 'grace'):
            targets[sub.owner_id] = access['slots'] + int(sub.owner_id in team_owners)
        if access['state'] in ('paid', 'grace', 'trial'):
            limits_by_owner[sub.owner_id] = access['slots'] + int(sub.owner_id in team_owners)
    for owner in team_owners:
        limits_by_owner.setdefault(owner, 1)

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
        if owner in team_owners and owner not in targets and not trial_seats and seat.account_id not in active_included:
            allowance = 0
        keep = seat.owner.is_active and (seat.owner.is_superuser and seat.account_id or
            len(active[owner]) + len(bookings[owner]) < allowance)
        if seat.host_id not in limits or seat.account_id in active[owner] or seat.account_id in inactive or not keep:
            removed.append(seat.pk)
            continue
        bookings[owner].append(seat)
        used[seat.host_id] += 1

    # A pending submission gives its whole customer group priority over unused
    # entitlements. Never grant only the next account of an unplaced package.
    from .models import PendingAccountSetup
    from .placement import choose
    waiting = defaultdict(list)
    # A future downgrade selection cannot take effect before the retained
    # hosting decision. Match pending_setup.package_covers_setup.
    queued = PendingAccountSetup.objects.filter(state='waiting', expires_at__gt=now,
        account__accountdeletion__isnull=True).exclude(
        Q(account__packageaccountchoice__hosting_retained=False) |
        Q(account__packageaccountchoice__hosting_retained__isnull=True,
          account__packageaccountchoice__selected=False)).order_by('submitted_at', 'pk')
    # A submitted team login without a package joins the same placement queue.
    # It must never generate a fictitious paid-package notice.
    standalone = set()
    for account, owner in queued.values_list('account_id', 'account__owner_id'):
        if account in active_included and owner not in targets and owner not in trial_hosts:
            standalone.add(owner)
            targets[owner] = 1
        if owner in standalone and account not in active_included:
            continue
        if owner in targets and account not in active[owner] and account not in inactive:
            waiting[owner].append(account)

    candidates = defaultdict(list)
    needs = [owner for owner, target in targets.items() if owner in waiting or
             len(active[owner]) + len(bookings[owner]) < target]
    drafts = (TradingAccount.objects.filter(owner_id__in=needs, accountdeletion__isnull=True)
              .exclude(pendingaccountsetup__state__in=('attention','cancelled'))
              .exclude(Q(packageaccountchoice__hosting_retained=False) |
                       Q(packageaccountchoice__hosting_retained__isnull=True,packageaccountchoice__selected=False))
              .order_by('owner_id','created_at','pk'))
    for owner, account in drafts.values_list('owner_id','pk').iterator():
        if owner in standalone and account not in active_included:
            continue
        if account not in active[owner] and account not in inactive:
            candidates[owner].append(account)

    def replace(owner, desired):
        # Diff by account and host so an unchanged reconciliation preserves seat IDs
        # and never records a second placement for a customer submission.
        previous = defaultdict(list)
        for seat in bookings[owner]:
            previous[seat.host_id,seat.account_id].append(seat)
        keep = []
        for key in desired:
            if previous[key]:
                keep.append(previous[key].pop())
            else:
                host, account = key
                new = WindowsSeat(owner_id=owner, host_id=host, account_id=account)
                additions.append(new)
                keep.append(new)
                used[host] += 1
        for seats in previous.values():
            for seat in seats:
                removed.append(seat.pk)
                used[seat.host_id] -= 1
        bookings[owner] = keep

    review = None
    def allocate(owner, *, reviewing=False):
        nonlocal review
        existing = bookings[owner]
        occupied_accounts = active[owner]
        needed = targets[owner] - len(occupied_accounts)
        bound = [s.account_id for s in existing if s.account_id]
        accounts = list(dict.fromkeys(bound + waiting.get(owner, []) + candidates[owner]))[:needed]
        fixed = Counter(pinned[a] for a in occupied_accounts)
        parked = {a: pinned[a] for a in accounts if a in pinned}
        parked_counts = Counter(parked.values())
        promises = Counter(s.host_id for s in existing)
        # Parked accounts pin a destination but need a real place again.
        free = {key: limit-used[key]-parked_counts[key] for key,limit in limits.items() if key in accepting}
        if any(free.get(key, 0) + promises[key] < 0 for key in parked_counts):
            return
        decision = choose(targets[owner], free, fixed+parked_counts, promises, review=reviewing)
        if reviewing:
            review = decision
            if decision.state != 'split' or not allow_split:
                return
        elif decision.state != 'single':
            # Existing promises survive a shortage. Bind the customer's waiting
            # requests only to previously promised capacity, never to spare fragments.
            if owner == review_owner and allow_split:
                return
            desired = [(s.host_id,s.account_id) for s in existing]
            for account in waiting.get(owner, []):
                if account in bound:
                    continue
                for i,(host, key) in enumerate(desired):
                    if key is None and host in accepting and parked.get(account,host)==host:
                        desired[i] = (host,account)
                        break
            if desired != [(s.host_id,s.account_id) for s in existing]:
                replace(owner, desired)
            return

        unpinned = [a for a in accounts if a not in parked]
        desired = [(host,account) for account,host in parked.items()]
        for host, count in decision.layout.items():
            for _ in range(count - fixed[host] - parked_counts[host]):
                desired.append((host, unpinned.pop(0) if unpinned else None))
        replace(owner,desired)

    for owner in dict.fromkeys([*waiting, *needs]):
        if len(active[owner]) >= targets[owner]:
            continue
        if len(bookings[owner]) + len(active[owner]) == targets[owner]:
            # A fulfilled group may already span approved hosts. Avoid rearranging
            # it just because another heartbeat arrived.
            ready = {s.account_id for s in bookings[owner] if s.host_id in accepting}
            if all(a in ready for a in waiting.get(owner, [])):
                continue
        allocate(owner)
    if review_owner in targets and len(bookings[review_owner]) + len(active[review_owner]) < targets[review_owner]:
        allocate(review_owner, reviewing=True)

    # Recreate an approved trial's allowance only on the reviewed server(s).
    for owner, host in trial_hosts.items():
        if owner in targets or not limits_by_owner.get(owner):
            continue
        layout = trial_layouts[owner] or {str(host): limits_by_owner[owner]}
        current = Counter(pinned[a] for a in active[owner])
        current.update(s.host_id for s in bookings[owner])
        missing = limits_by_owner[owner] - sum(current.values())
        for key in limits:
            if key not in accepting or missing <= 0:
                continue
            count = min(layout.get(str(key),0)-current[key], limits[key]-used[key], missing)
            for _ in range(count):
                seat = WindowsSeat(host_id=key, owner_id=owner)
                additions.append(seat)
                bookings[owner].append(seat)
                used[key] += 1
                missing -= 1

    free = {host: max(0, limits[host] - used[host]) if host in accepting else 0 for host in limits}
    coverage = Counter({owner: len(accounts) for owner, accounts in active.items()})
    coverage.update({owner: len(items) for owner, items in bookings.items()})
    installed = {owner: Counter(pinned[a] for a in accounts) for owner, accounts in active.items() if accounts}
    for owner in standalone:
        del targets[owner]
    return BookingPlan(free, coverage, bookings, targets, removed, additions, accepting, installed, review)


@transaction.atomic
def check_signup(owner):
    state = reconcile()
    if state is not None and not any(state[0].values()):
        notice(owner.pk, 'signup', 1, timezone.now())


def seat_for_registration(owner, at=None, *, paid_subscription=None, request_id=None, approval=None,
                          grouped=False, team_slot=False):
    state = reconcile(at, adding_team_owner=owner.pk if team_slot else None)
    if state is None:
        return None
    seat = WindowsSeat.objects.filter(owner=owner, account=None, host__in=accepting_hosts()).order_by(
        'host__registration_order', 'pk').first()
    if seat:
        return seat
    from .models import TrialRequest
    if not team_slot and not owner.ever_paid_at and TrialRequest.objects.filter(owner=owner, state='approved').exists():
        raise ValidationError(FULL, code='windows_capacity_full')
    # A paid or approved trial registration can only consume its group decision.
    # Falling back to the first free slot here used to split waiting packages.
    packaged = grouped or paid_subscription is not None or CapacityNotice.objects.filter(
        owner=owner, stage='payment', resolved_at=None).exists()
    host = None
    if owner.is_superuser:
        from .distribution import approve_owner_addition
        host = approve_owner_addition(owner, state[0], request_id, approval, at or timezone.now())
    elif not packaged:
        host = next((key for key, count in state[0].items() if count > 0), None)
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
