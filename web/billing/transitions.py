"""Package changes keep prior receipts, lifetime membership and final dues."""
from datetime import timedelta, datetime, time, timezone as utc
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from .models import Subscription, PackageVersion, PackageChange, LifetimeMembership, Invoice, BillingAudit


@transaction.atomic
def request_change(actor, subscription_id, package_id, slots=1, *, at=None):
    now=at or timezone.now()
    sub=Subscription.objects.select_for_update().select_related('package').get(pk=subscription_id)
    if not actor.is_active or (actor.pk!=sub.owner_id and not actor.is_superuser):raise PermissionDenied('This subscription is not yours.')
    target=PackageVersion.objects.select_for_update().get(pk=package_id,active=True)
    target.cost(slots)
    membership=LifetimeMembership.objects.filter(owner_id=sub.owner_id).first()
    if target.billing_type=='profit_share':
        # Lifetime customers return on their original purchased terms; changing
        # catalogue prices cannot charge them a second joining fee.
        if membership:target=membership.package
        slots=target.bundle_size
    elif target.mode=='fixed':slots=target.bundle_size
    elif target.mode=='bundle':slots=((slots+target.bundle_size-1)//target.bundle_size)*target.bundle_size
    existing=sub.package_changes.filter(state__in=('waiting','payment')).first()
    if existing:
        if existing.target_id!=target.pk or existing.slots!=slots:raise ValidationError('A different package change is already awaiting completion.')
        return existing
    if target.pk==sub.package_id and not sub.cancelled_at:raise ValidationError('This package is already active. Cancelled membership can be resumed here.')
    if sub.payment_hold:raise ValidationError('The administrator must resolve the billing hold first.')
    item=PackageChange.objects.create(subscription=sub,target=target,slots=slots,requested_at=now)
    if not sub.cancelled_at:sub.cancelled_at=now;sub.save(update_fields=['cancelled_at'])
    BillingAudit.objects.create(actor=actor,subscription=sub,action='package_change_requested',reason='Customer package change',
        after={'change':item.pk,'target':str(target.pk),'package':str(sub.package_id),'slots':slots})
    return prepare_change(item.pk,at=now)


def blocked(item, text):
    item.explanation=text;item.save(update_fields=['explanation']);return item


def final_profit_blocker(sub, now):
    if sub.package.billing_type!='profit_share' or not sub.profit_started_at:
        return None
    from reporting.models import AllocationOutcome, CollectionProgress
    from trading.models import TradingAccount
    end=datetime.combine(sub.cancelled_at.astimezone(utc.utc).date()+timedelta(days=1),time.min,tzinfo=utc.utc)
    if now<end:return 'New entries are stopped. The final UTC profit day must finish before switching; open positions remain managed.'
    accounts=TradingAccount.objects.filter(owner_id=sub.owner_id)
    for account in accounts:
        progress=CollectionProgress.objects.filter(account=account).first()
        if not progress or not progress.covered_until or progress.covered_until<end:
            return 'Waiting for final broker history before clearing profit-sharing dues.'
    from django.db.models import Q
    outcomes=AllocationOutcome.objects.filter(account__owner_id=sub.owner_id).filter(
        Q(opened_at__gte=sub.profit_started_at) | Q(activity_at__gte=sub.profit_started_at))
    if outcomes.exclude(state__in=('CLOSED','NO_TRADE')).exists():return 'Close remaining system positions or pending orders and reconcile their results before switching.'
    last=outcomes.filter(state='CLOSED',closed_at__isnull=False).order_by('-closed_at').first()
    if last and last.closed_at:
        end=max(end,datetime.combine(last.closed_at.astimezone(utc.utc).date()+timedelta(days=1),time.min,tzinfo=utc.utc))
    if now<end:return 'The last position closed today. Its final daily statement will be available after midnight UTC.'
    day=sub.profit_started_at.astimezone(utc.utc).date()
    # Preparation is bounded; the scheduler fills older days in batches.
    expected=(end.date()-day).days
    ready=sub.profit_days.filter(day__gte=day,day__lt=end.date(),status='ready').count()
    if ready!=expected:return 'Waiting for all final daily profit statements to be calculated and reconciled.'
    if sub.profit_days.filter(correction_review__resolved_at__isnull=True,correction_review__isnull=False).exists():
        return 'A corrected profit statement needs administrator review before switching.'
    return None


@transaction.atomic
def prepare_change(change_id, *, at=None):
    now=at or timezone.now()
    sub_id=PackageChange.objects.values_list('subscription_id',flat=True).get(pk=change_id)
    sub=Subscription.objects.select_for_update().select_related('package').get(pk=sub_id)
    item=PackageChange.objects.select_for_update().select_related('target').get(pk=change_id)
    if item.state!='waiting':return item
    if sub.payment_hold:return blocked(item,'The administrator must resolve your billing hold first.')
    for old in sub.invoices.filter(kind__in=('monthly','joining'),paid_at__isnull=True,review_required=False):
        if old.manual_payments.filter(voided_at__isnull=True).exists() or hasattr(old,'crypto_checkout'):
            return blocked(item,'An earlier invoice has a receipt or an open checkout. Ask the administrator to reconcile it before changing packages.')
    if sub.package.billing_type=='monthly' and sub.paid_through and now<sub.paid_through:
        return blocked(item,'Your existing monthly access continues until '+sub.paid_through.isoformat()+'. The new package can begin afterward.')
    reason=final_profit_blocker(sub,now)
    if reason:return blocked(item,reason)
    if sub.invoices.filter(kind__in=('profit','profit_adjustment'),paid_at__isnull=True,amount__gt=0).exists():
        return blocked(item,'Pay the outstanding profit-sharing invoices before changing packages.')
    from trading.models import TradingAccount
    if TradingAccount.objects.filter(owner_id=sub.owner_id).count()>item.slots:
        return blocked(item,'Your saved accounts exceed the new package allowance. Remove unused accounts before switching.')
    lifetime=LifetimeMembership.objects.filter(owner_id=sub.owner_id).exists()
    sub.invoices.filter(kind__in=('monthly','joining'),paid_at__isnull=True).update(
        review_required=True,review_reason='Superseded by the requested package change. Do not pay this invoice.')
    if item.target.billing_type=='profit_share' and lifetime:
        apply_change(item,sub,now)
    else:
        item.invoice=Invoice.objects.create(subscription=sub,kind='package_change',amount=item.target.cost(item.slots),
            currency=item.target.currency,period_start=now,period_end=now+timedelta(seconds=1),access_end=now,maximum_access_end=now)
        item.state='payment';item.explanation='Your package change is ready. Pay its invoice to begin the new package.';item.save()
    return item


def apply_change(item, sub, paid_at, invoice=None):
    """Called under the subscription lock, after final dues and receipt checks."""
    from .dates import next_month
    from zoneinfo import ZoneInfo
    sub.package=item.target;sub.slots=item.slots;sub.cancelled_at=None;sub.trial_end=None
    sub.paid_through=None;sub.profit_started_at=None;sub.share_percent_override=None
    if item.target.billing_type=='monthly':
        local=paid_at.astimezone(ZoneInfo(sub.billing_timezone))
        sub.anchor_day=local.day;sub.anchor_time=local.time()
        sub.paid_through=next_month(paid_at,local.day,sub.billing_timezone)
        if invoice:invoice.service_end=sub.paid_through
    else:
        sub.profit_started_at=paid_at
        if invoice:LifetimeMembership.objects.get_or_create(owner_id=sub.owner_id,defaults={'package':item.target,'paid_at':paid_at,'invoice':invoice})
    sub.save()
    # Earlier subscriptions' scheduled overrides cannot leak into a new period.
    from .models import BillingProgress
    BillingProgress.objects.filter(subscription=sub).update(next_day=paid_at.astimezone(utc.utc).date())
    item.state='completed';item.completed_at=paid_at;item.explanation='Package changed. Account controls still respect your activation choices.';item.save()


def settle_change(invoice,sub,paid_at):
    item=PackageChange.objects.select_for_update().select_related('target').get(invoice=invoice,state='payment')
    if sub.payment_hold or sub.invoices.filter(kind__in=('profit','profit_adjustment'),paid_at__isnull=True,amount__gt=0).exists():
        raise ValidationError('Resolve final profit dues or the billing hold before settling this package change.')
    # A pending order can fill after the change invoice was prepared.
    reason=final_profit_blocker(sub,paid_at)
    if reason:raise ValidationError(reason)
    from trading.models import TradingAccount
    if TradingAccount.objects.filter(owner_id=sub.owner_id).count()>item.slots:
        raise ValidationError('Saved accounts exceed the new package allowance; resolve account capacity before settling this invoice.')
    apply_change(item,sub,paid_at,invoice)
