"""Bounded, restartable billing work. No broker or worker-control imports."""
from datetime import timedelta, timezone as utc
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from .models import Subscription, DailyProfit, BillingProgress, BillingRun
from .commercial import calculate_day
from .maintenance import RENEWAL_AHEAD_HOURS


def statements(now, limit):
    result = dict(days_checked=0, pending_days=0, errors=0, failures=[])
    today=now.astimezone(utc.utc).date()
    # Oldest processed customers first; one customer's incomplete history must
    # not monopolise all later ticks or silently create bills with guessed data.
    subs=Subscription.objects.filter(profit_started_at__isnull=False,package__billing_type='profit_share').order_by(
        F('billing_progress__checked_at').asc(nulls_first=True),'pk')
    for sub_id in list(subs.values_list('pk',flat=True)[:limit]):
        try:
            with transaction.atomic():
                sub=Subscription.objects.select_for_update(skip_locked=True).filter(pk=sub_id).first()
                if sub is None:continue
                progress,_=BillingProgress.objects.get_or_create(subscription=sub,defaults={'next_day':sub.profit_started_at.astimezone(utc.utc).date()})
                budget=min(10,limit-result['days_checked'])
                while budget>0 and progress.next_day<today:
                    row=calculate_day(sub.pk,progress.next_day,at=now)
                    result['days_checked']+=1;result['pending_days']+=int(row.status=='pending')
                    progress.next_day+=timedelta(days=1);budget-=1
                # Retry incomplete pages after the new days. They have their own
                # timestamps so persistent gaps rotate instead of starving peers.
                pending=DailyProfit.objects.filter(subscription=sub,status='pending',day__gte=sub.profit_started_at.astimezone(utc.utc).date()).order_by(F('calculated_at').asc(nulls_first=True),'day')
                for old in list(pending[:budget]):
                    row=calculate_day(sub.pk,old.day,at=now)
                    DailyProfit.objects.filter(pk=row.pk).update(calculated_at=now)
                    result['days_checked']+=1;result['pending_days']+=int(row.status=='pending')
                    budget-=1
                # A bounded rotating recheck catches late broker corrections.
                for old in list(DailyProfit.objects.filter(subscription=sub,status='ready',day__gte=sub.profit_started_at.astimezone(utc.utc).date()).order_by('calculated_at','day')[:min(budget,1)]):
                    calculate_day(sub.pk,old.day,at=now,recheck=True)
                    DailyProfit.objects.filter(pk=old.pk).update(calculated_at=now)
                    result['days_checked']+=1
                progress.checked_at=now;progress.save()
        except Exception as exc:
            # Continue other customers; retain a bounded failure count without
            # logging credentials or exporting private broker evidence.
            result['errors']+=1
            result['failures'].append({'subscription':str(sub_id),'step':'daily_statement','error_type':type(exc).__name__})
        if result['days_checked']>=limit:break
    return result


def changes(now, limit):
    result = dict(errors=0, failures=[])
    from .models import PackageChange
    from .transitions import prepare_change
    due = PackageChange.objects.filter(state__in=('scheduled','prepaid_return','prepaid_switch'), invoice__period_start__lte=now,
        subscription__payment_hold=False, invoice__review_required=False).order_by('invoice__period_start','pk')
    from django.db.models import Q
    waiting = PackageChange.objects.filter(Q(state='waiting') | Q(state='payment', invoice__upgrade_terms__isnull=False,
        invoice__period_end__lte=now, invoice__crypto_checkout__isnull=True, invoice__manual_payments__isnull=True,
        invoice__payment_quotes__isnull=True)).order_by('pk')
    for change_id in list(due.values_list('pk',flat=True)[:limit]) + list(waiting.values_list('pk',flat=True)[:limit]):
        try:prepare_change(change_id,at=now)
        except Exception as exc:
            result['errors']+=1
            result['failures'].append({'change':change_id,'step':'package_change','error_type':type(exc).__name__})
    return result


def tick(*, at=None, limit=100, ahead_hours=RENEWAL_AHEAD_HOURS):
    """Compatibility entry point for Windows, CLI and the legacy service."""
    from .background import execute
    started_at = timezone.now()
    now = at or started_at
    if (timezone.is_naive(now) or type(limit) is not int or not 1 <= limit <= 1000
            or type(ahead_hours) is not int or not 0 <= ahead_hours <= RENEWAL_AHEAD_HOURS):
        raise ValueError("Invalid billing limit, lookahead or timestamp.")
    result = dict(status="BILLING_MAINTENANCE_COMPLETE", days_checked=0, pending_days=0,
                  errors=0, failures=[], payments_sent=0, orders_sent=0)
    ran = False
    for name in ("renewals", "statements", "changes", "billing_mail", "capacity", "capacity_mail"):
        summary = execute(name, "legacy", at=now, limit=limit, ahead_hours=ahead_hours)
        if summary is None:
            continue
        ran = True
        result["errors"] += summary.get("errors", 0)
        result["failures"].extend(summary.get("failures", []))
        result.update({key: value for key, value in summary.items() if key not in ("errors", "failures")})
    if result["errors"]:
        result["status"] = "BILLING_REVIEW_REQUIRED"
    if ran:
        BillingRun.objects.create(started_at=started_at, finished_at=timezone.now(), summary=result)
    else:
        result["status"] = "NO_LEGACY_JOBS_CLAIMED"
    return result
