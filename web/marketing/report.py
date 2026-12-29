"""Signup cohorts. A later payment belongs to the day and source of registration."""
from decimal import Decimal

from django.db.models import Count, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce, Greatest

from billing.models import Invoice, PaymentAdjustment
from .models import Campaign, Placement, Signup, Spend, Visit


def signups(period):
    # No backfill for accounts created before tracking. A tester or team membership
    # must not turn internal activity into a conversion.
    return Signup.objects.filter(
        day__range=period, user__is_staff=False, user__is_superuser=False,
        user__team_membership__isnull=True, user__sandbox_memberships__isnull=True,
    )


def journey(period, *, campaign=None, source="", search="", link=None):
    """Count milestones for the entire filtered cohort, independent of pagination."""
    users = signups(period)
    if campaign:
        users = users.filter(placement__campaign=campaign)
        if link:
            users = users.filter(placement=link)
    else:
        if source:
            users = users.filter(placement__campaign__source=source)
        if search:
            users = users.filter(placement__campaign__name__icontains=search)

    # Compare milestones for the same people. Subtracting unrelated totals
    # would misclassify direct purchases, retries and pre-rollout signups.
    paid = Q(user_id__in=receipts(period).values("subscription__owner_id"))
    no_request = Q(user__trial_request__isnull=True)
    seen = Q(trial_visible_at__isnull=False)
    clicked = Q(trial_clicked_at__isnull=False)
    offered = Q(trial_offered_at__isnull=False)
    verified = Q(user__email_verified_at__isnull=False)
    tracked = Q(journey_started_at__isnull=False)
    counts = users.aggregate(
        registered=Count("pk"), verified=Count("user__email_verified_at"),
        legacy=Count("pk", filter=~tracked),
        packages=Count("packages_at"), offered=Count("trial_offered_at"),
        visible=Count("trial_visible_at"), clicked=Count("trial_clicked_at"),
        errors=Count("trial_error_at"), requested=Count("user__trial_request"),
        approved=Count("pk", filter=Q(user__trial_request__state="approved")),
        accounts=Count("account_added_at"), paid=Count("pk", filter=paid),
    )
    # Filter once, rather than evaluating the net-receipts subquery in
    # every bucket. A dropped page observation must not double-count a click.
    waiting = users.filter(no_request).exclude(paid)
    counts.update(waiting.aggregate(
        no_packages=Count("pk", filter=tracked & verified & Q(packages_at=None) & ~seen & ~clicked),
        unseen=Count("pk", filter=offered & ~seen & ~clicked),
        no_click=Count("pk", filter=seen & ~clicked),
        incomplete=Count("trial_clicked_at"),
        unresolved=Count("trial_error_at"),
    ))
    return counts


def receipts(period):
    # The settlement adapter writes one verified reference per invoice. Provider
    # events and checkout attempts are deliberately never joined to the funnel.
    refunds = (PaymentAdjustment.objects.filter(invoice_id=OuterRef("pk"))
               .values("invoice_id").annotate(total=Sum("amount")).values("total"))
    real = (Q(payment_reference__startswith="crypto:") | Q(payment_reference__startswith="manual:")
            | Q(payment_reference__startswith="manual-usdt:"))
    return (Invoice.objects.filter(real, subscription__owner_id__in=signups(period).values("user"),
                                   kind__in=["monthly", "joining", "package_change"],
                                   paid_at__isnull=False, amount__gt=0, currency="USD")
            .order_by().annotate(net=Greatest(F("amount") - Coalesce(Subquery(refunds), Decimal(0)), Decimal(0)))
            .filter(net__gt=0))


def metric(query, key, calc, default=0):
    rows = (query.filter(**{key: OuterRef("pk")}).order_by().values(key)
            .annotate(result=calc).values("result"))
    return Coalesce(Subquery(rows), default)


def comparison(period, campaign=None, source="", search=""):
    """One result per campaign or content tag, without multiplying rows across joins."""
    group = "placement" if campaign else "placement__campaign"
    visits = Visit.objects.filter(day__range=period)
    users = signups(period)
    payments = receipts(period)
    owner = "subscription__owner"
    if campaign:
        rows = Placement.objects.filter(campaign=campaign)
    else:
        rows = Campaign.objects.all()
        if source:
            rows = rows.filter(source=source)
        if search:
            rows = rows.filter(name__icontains=search)
        spending = Spend.objects.filter(current=True, day__range=period)
        rows = rows.annotate(
            spend=metric(spending, "campaign", Sum("amount"), Decimal(0)),
            entries=metric(spending, "campaign", Count("pk")),
            unit=Subquery(spending.filter(campaign=OuterRef("pk")).values("currency")[:1]),
        )
    rows = rows.annotate(
        visits=metric(visits, group, Sum("count")),
        registrations=metric(users, group, Count("pk")),
        verified=metric(users, group, Count("user__email_verified_at")),
        requests=metric(users, group, Count("user__trial_request")),
        trials=metric(users, group, Count("user__trial_request", filter=Q(user__trial_request__state="approved"))),
        payers=metric(payments, owner + "__signup__" + group, Count(owner, distinct=True)),
        revenue=metric(payments, owner + "__signup__" + group, Sum("net"), Decimal(0)),
    )
    used = Q(visits__gt=0) | Q(registrations__gt=0)
    return rows.filter(used if campaign else used | Q(entries__gt=0))


def receipt_breakdown(period, campaign):
    invoices = receipts(period).filter(subscription__owner__signup__placement__campaign=campaign)
    first = invoices.order_by("subscription_id", "paid_at", "pk").distinct("subscription_id").values("pk")
    initial = Q(pk__in=first)
    parts = {
        "First purchases": initial,
        "Renewals": ~initial & Q(kind="monthly"),
        "Other purchases": ~initial & ~Q(kind="monthly"),
    }
    totals = invoices.aggregate(**{
        f"{index}_{field}": calc
        for index, condition in enumerate(parts.values())
        for field, calc in (("count", Count("pk", filter=condition)),
                            ("amount", Sum("net", filter=condition, default=Decimal(0))))
    })
    return [(name, totals[f"{i}_count"], totals[f"{i}_amount"]) for i, name in enumerate(parts)]


def totals(rows):
    values = rows.aggregate(**{f"sum_{key}": Sum(key, default=0) for key in (
        "visits", "registrations", "verified", "requests", "trials", "payers", "revenue")})
    return {name.removeprefix("sum_"): value for name, value in values.items()}


def price_per(amount, count):
    return amount / count if count else None


def costs(row):
    row.per_signup = row.per_payer = None
    if row.entries:
        row.per_signup = price_per(row.spend, row.verified)
        row.per_payer = price_per(row.spend, row.payers)
    return row
