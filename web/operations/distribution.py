"""One owner decision for one waiting allowance. Never authorize future splits."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from billing.models import BillingAudit, Subscription
from billing.services import root_required
from .capacity import apply_plan, booking_plan, eligible_hosts, lock_pool
from .models import CapacityNotice


def record_distribution(actor, subscription, rows, now, *, request_id, kind):
    from .capacity_alerts import queue
    details = {'kind': kind, 'request': request_id, 'servers': rows}
    BillingAudit.objects.create(actor=actor, subscription=subscription, action='allocate_across_servers',
                                reason='Owner approved the displayed allocation', after=details)
    event = CapacityNotice.objects.create(owner_id=subscription.owner_id if subscription else actor.pk, stage='distribution',
        required=sum(row['slots'] for row in rows), resolved_at=now, allocation=details)
    queue(event, now)


def owner_addition(actor, request_id, *, free=None):
    """The owner has no package limit. Review only the next registration."""
    from collections import Counter
    from django.db.models import Q
    from .models import TerminalSlot, WindowsSeat
    from .placement import next_owner_placement
    root_required(actor)
    hosts = list(eligible_hosts().order_by('registration_order'))
    if free is None:
        free = booking_plan(hosts, timezone.now()).free
    reservations = dict(WindowsSeat.objects.filter(owner=actor, account_id__isnull=False)
                        .values_list('account_id', 'host_id'))
    installed = {}
    slots = TerminalSlot.objects.filter(
        Q(terminalpreparation__account__owner=actor) | Q(assignment__account__owner=actor),
        parked__isnull=True)
    for host, prep, assigned in slots.values_list('host_id','terminalpreparation__account_id','assignment__account_id'):
        installed[prep or assigned] = host
        reservations.pop(prep or assigned, None)
    fixed = Counter(installed.values())
    held = Counter(reservations.values())
    from .capacity import accepting_hosts
    accepting = set(accepting_hosts().values_list('pk', flat=True))
    room = {key:value for key,value in free.items() if key in accepting}
    decision = next_owner_placement(room, fixed, held)
    target = next((h for h in hosts if decision.layout.get(h.pk,0) > fixed[h.pk]+held[h.pk]), None)
    scope = ['owner', actor.pk, str(request_id), sorted(installed.items()), sorted(reservations.items())]
    return dict(state=decision.state, destination=target, servers=decision.snapshot(hosts),
                token=decision.token(scope) if decision.state == 'split' else '')


def approve_owner_addition(actor, free, request_id, approval, now):
    decision = owner_addition(actor, request_id, free=free)
    state = decision['state']
    if state == 'transfer':
        raise ValidationError('One server can hold your accounts together. Review a controlled transfer in Windows hosting before adding this account.')
    if state == 'split' or approval:
        if not decision['token'] or not approval or not constant_time_compare(decision['token'], approval):
            raise ValidationError('Review the server allocation first. Reopen Add account to see the current proposal.')
        record_distribution(actor, None, decision['servers'], now, request_id=str(request_id), kind='owner')
    if state == 'single':
        from .models import WindowsSeat
        # The enclosing registration holds the admission lock. Installed terminals
        # have consumed their seats, so only uninstalled reservations can move.
        WindowsSeat.objects.filter(owner=actor, account_id__isnull=False).exclude(
            host=decision['destination']).update(host=decision['destination'])
    return decision['destination'].pk if decision['destination'] else None


def review(actor, request_id):
    root_required(actor)
    approved = CapacityNotice.objects.select_related('owner').filter(
        pk=request_id, stage='distribution', resolved_at__isnull=False).first()
    if approved:
        return dict(state='approved', request=approved.pk, customer=approved.owner.email, token='',
                    package='Approved allocation', target=approved.required,
                    servers=approved.allocation['servers'], approved_at=approved.resolved_at)
    return _decision(request_id)[0]


@transaction.atomic
def distribute(actor, request_id, token):
    root_required(actor)
    if not isinstance(token, str) or not token:
        raise ValidationError('Review the proposed allocation before approving it.')
    lock_pool()
    result, plan, item, subscription, now = _decision(request_id, writing=True)
    if not result['token'] or not constant_time_compare(result['token'], token):
        raise ValidationError('The allocation changed. Review the current request again.')
    apply_plan(plan, now)
    record_distribution(actor, subscription, result['servers'], now, request_id=item.pk, kind='package')
    from billing.background import request_work
    request_work('capacity')
    return result


def _decision(request_id, *, writing=False):
    notices = CapacityNotice.objects.filter(pk=request_id, stage='payment', resolved_at=None)
    subscriptions = Subscription.objects.select_related('owner','package')
    hosts = eligible_hosts().order_by('registration_order')
    if writing:
        notices = notices.select_for_update()
        # Never wait behind a payment that already holds the subscription and
        # is about to request the pool lock. Retry with a fresh owner preview.
        subscriptions = subscriptions.select_for_update(of=('self',), skip_locked=True)
        hosts = hosts.select_for_update()
    item = notices.first()
    sub = subscriptions.filter(owner_id=item.owner_id).first() if item else None
    if not sub:
        raise ValidationError('The request is closed or billing is changing. Refresh the waiting list.')
    hosts = list(hosts)
    now = timezone.now()
    plan = booking_plan(hosts, now, review_owner=item.owner_id, allow_split=writing)
    proposed = plan.review
    if not proposed or proposed.target != item.required:
        raise ValidationError('The request or available capacity changed. Refresh the waiting list.')
    scope = ['package', item.pk, sub.pk, sub.package_id, sub.owner_id]
    token = proposed.token(scope) if proposed.state == 'split' else ''
    result = {'request': item.pk, 'customer': sub.owner.email, 'package': sub.package.name,
              'target': proposed.target, 'state': proposed.state, 'token': token,
              'servers': proposed.snapshot(hosts)}
    return result, plan, item, sub, now
