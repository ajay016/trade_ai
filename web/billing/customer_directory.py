"""Read-only filters for the owner's customer list. Never grant access from list results."""
from datetime import date, datetime, time, timezone

from django.db.models import Case, CharField, Exists, F, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce, Concat, Lower, NullIf, Trim

from accounts.models import Country
from marketing.models import Campaign
from portal.tables import paginate
from .models import Invoice, PackageChange, Subscription
from .services import with_entitlement_facts
from .trials import requests as trial_requests


SORTS = {
    '-joined': 'Newest first', 'joined': 'Oldest first',
    'name': 'Name (A–Z)', '-name': 'Name (Z–A)',
    'email': 'Email (A–Z)', '-email': 'Email (Z–A)',
    '-accounts': 'Most MT5 accounts', 'accounts': 'Fewest MT5 accounts',
}
FILTERS = {
    'subscription': {'paid': 'Active paid', 'trial': 'Active trial', 'grace': 'Grace period',
                     'awaiting': 'Awaiting first payment', 'expired': 'Expired', 'none': 'No subscription'},
    'trial': {'pending': 'Pending approval', 'active': 'Active trial', 'expired': 'Expired trial',
              'declined': 'Declined', 'subscribed': 'Subscribed after trial', 'none': 'No trial'},
    'verification': {'verified': 'Verified emails', 'unverified': 'Unverified emails'},
    'accounts': {'yes': 'Has MT5 accounts', 'no': 'No MT5 accounts'},
    'source': dict(Campaign.SOURCES),
}


def subscriptions_at(now):
    """Project the billing term before pagination, including paid switches and grace intervals."""
    switches = PackageChange.objects.filter(
        subscription_id=OuterRef('pk'), state__in=('scheduled', 'prepaid_switch'),
        invoice__review_required=False, invoice__period_start__lte=now,
        invoice__service_end__gt=now, invoice__paid_at__isnull=False)
    grace = Invoice.objects.filter(
        subscription_id=OuterRef('pk'), kind='monthly', paid_at=None, review_required=False,
        period_start=OuterRef('paid_through'), access_intervals__start__lte=now, access_intervals__end__gt=now)
    first_bill = Invoice.objects.filter(subscription_id=OuterRef('pk'), paid_at=None).exclude(
        review_required=True, review_reason__in=Invoice.WITHDRAWN_REASONS).filter(
        Q(subscription__cancelled_at=None, kind__in=('monthly', 'joining')) |
        Q(subscription__cancelled_at__isnull=False, kind='package_change',
          package_change__state='payment', package_change__subscription_id=OuterRef('pk'))
    ).order_by('period_start', 'pk')
    # The entitlement gate treats an unactivated purchase as expired. Keep it
    # distinct here, matching the package shown by subscription_display().
    awaiting = Q(paid_through=None, profit_started_at=None, trial_start=None) & Exists(first_bill)
    profit = Q(package__billing_type='profit_share', profit_started_at__isnull=False)
    return with_entitlement_facts(Subscription.objects.all(), now).alias(
        term=Case(
            When(has_overdue_profit=True, then=Value('expired')),
            When(awaiting, then=Value('awaiting')),
            When(payment_hold=True, then=Value('expired')),
            When(profit, profit_started_at__lte=now, cancelled_at=None, then=Value('paid')),
            When(profit, then=Value('expired')),
            When(paid_through__gt=now, then=Value('paid')),
            When(Exists(switches), cancelled_at__isnull=False, paid_through__isnull=False, then=Value('paid')),
            When(Exists(grace), cancelled_at=None, paid_through__isnull=False, then=Value('grace')),
            When(Q(paid_through=None) | Q(cancelled_at__isnull=False),
                 trial_start__lte=now, trial_end__gt=now, then=Value('trial')),
            default=Value('expired'), output_field=CharField()),
        plan_name=Case(When(awaiting, then=Subquery(first_bill.values('billed_package__name')[:1])),
                       default=Value(None), output_field=CharField()))


def directory(request, users, now):
    params = request.GET
    filters = {key: params.get(key, '') for key in FILTERS}
    search = params.get('search', '').strip()
    package = params.get('package', '')
    if (len(search) > 100 or len(package) > 80 or params.get('sort', '-joined') not in SORTS
            or any(value and value not in FILTERS[key] for key, value in filters.items())):
        raise ValueError('Invalid customer filter.')
    start, end = (date.fromisoformat(params[k]) if params.get(k) else None for k in ('joined_from', 'joined_to'))
    if start and end and start > end:
        raise ValueError('Registration dates are reversed.')
    if start:
        users = users.filter(date_joined__gte=datetime.combine(start, time.min, tzinfo=timezone.utc))
    if end:
        users = users.filter(date_joined__lte=datetime.combine(end, time.max, tzinfo=timezone.utc))
    country = params.get('country', '')
    country_name = None
    if country:
        if len(country) != 2:
            raise ValueError('Invalid country.')
        country_name = Country.objects.filter(pk=country).values_list('name', flat=True).first()
        if not country_name:
            raise ValueError('Invalid country.')
        users = users.filter(country_id=country)

    # Sorting and searching use the same full name (or username) rendered in the row.
    full_name = Trim(Concat('first_name', Value(' '), 'last_name'))
    users = users.alias(directory_name=Lower(Coalesce(NullIf(full_name, Value('')), 'username')),
                        directory_email=Lower('email'))
    if search:
        users = users.filter(Q(email__icontains=search) | Q(username__icontains=search)
                             | Q(directory_name__icontains=search))
    if filters['verification']:
        users = users.filter(email_verified_at__isnull=filters['verification'] == 'unverified')
    if filters['accounts']:
        users = users.filter(account_count=0) if filters['accounts'] == 'no' else users.filter(account_count__gt=0)

    # Pre-tracking customers have no signup row. Do not lose them to an inner join.
    users = users.annotate(directory_country=F('country__name'),
        directory_source=Coalesce('signup__placement__campaign__source', Value('direct')),
        directory_trial=Coalesce(
            Subquery(trial_requests(now).filter(owner_id=OuterRef('pk')).values('status')[:1]),
            Case(When(subscription__trial_start__isnull=False, ever_paid_at__isnull=False, then=Value('subscribed')),
                 When(subscription__trial_start__lte=now, subscription__trial_end__gt=now,
                      subscription__cancelled_at=None, then=Value('active')),
                 When(subscription__trial_end__isnull=False, then=Value('expired')),
                 default=Value('none'), output_field=CharField())))
    if filters['source']:
        users = users.filter(directory_source=filters['source'])
    if filters['trial']:
        users = users.filter(directory_trial=filters['trial'])
    state = filters['subscription']
    if state == 'none':
        users = users.filter(subscription__isnull=True)
    if package or state not in ('', 'none'):
        subs = subscriptions_at(now).filter(owner_id=OuterRef('pk'))
        if state and state != 'none':
            subs = subs.filter(term=state)
        if package:
            subs = subs.alias(display_plan=Coalesce('plan_name', 'package__name')).filter(display_plan=package)
        users = users.filter(Exists(subs))
    rows, paging, headers = paginate(request, users, {
        'joined': 'date_joined', 'name': 'directory_name', 'email': 'directory_email', 'accounts': 'account_count',
    }, '-joined')
    extra = sum(bool(params.get(k)) for k in ('country', 'verification', 'accounts', 'source', 'joined_from', 'joined_to'))
    controls = {'sort': SORTS, **FILTERS, 'extra': extra, 'country_name': country_name,
                'filtered': bool(search or package or extra or any(filters.values()))}
    return rows, paging, headers, controls
