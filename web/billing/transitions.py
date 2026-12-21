"""Package changes keep prior receipts, lifetime membership and final dues."""
from decimal import Decimal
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
    restore_prepaid(sub, now)
    existing=sub.package_changes.filter(state__in=('waiting','payment','scheduled')).first()
    if existing and existing.state == 'scheduled' and (
            sub.paid_through and now < sub.paid_through and sub.package.billing_type == target.billing_type == 'monthly'
            and target.currency == sub.package.currency and slots >= sub.slots
            and target.list_cost(slots) > sub.package.list_cost(sub.slots)):
        # Preserve the paid next package while the customer upgrades only the current period.
        existing.state = 'prepaid_switch'
        existing.save(update_fields=['state'])
        existing = None
    if existing:
        if existing.target_id!=target.pk or existing.slots!=slots:raise ValidationError('A different package change is already awaiting completion.')
        return prepare_change(existing.pk, at=now) if existing.state == 'waiting' else existing
    same_family = (target.catalogue_key or target.pk) == (sub.package.catalogue_key or sub.package_id)
    if same_family and not sub.cancelled_at and not (
            target.billing_type == 'monthly' and slots != sub.slots):
        if target.pk == sub.package_id or sub.active_catalogue_key(now):
            raise ValidationError('This package is already active. Open Subscription to renew it.')
    if sub.payment_hold:raise ValidationError('The administrator must resolve the billing hold first.')
    prepaid_switch = sub.package_changes.filter(state='prepaid_switch').first()
    if prepaid_switch and not (target.billing_type == 'monthly' and target.currency == sub.package.currency
                               and slots >= sub.slots and target.list_cost(slots) > sub.package.list_cost(sub.slots)):
        raise ValidationError('Your next package is already paid. Review the scheduled change in Subscription.')
    item=PackageChange.objects.create(subscription=sub,target=target,slots=slots,requested_at=now)
    if not sub.cancelled_at:sub.cancelled_at=now;sub.save(update_fields=['cancelled_at'])
    BillingAudit.objects.create(actor=actor,subscription=sub,action='package_change_requested',reason='Customer package change',
        after={'change':item.pk,'target':str(target.pk),'package':str(sub.package_id),'slots':slots})
    return prepare_change(item.pk,at=now)


def restore_prepaid(sub, now):
    """Caller holds the subscription lock. Restore the plan already bought for the next cycle."""
    item = sub.package_changes.select_related('invoice','target').filter(
        state='prepaid_return', invoice__period_start__lte=now).first()
    if item:
        from .downgrade import apply_retention, running_accounts
        running = running_accounts(sub) if item.slots < sub.slots else set()
        previous_slots = sub.slots
        sub.package, sub.slots = item.target, item.slots
        sub.save(update_fields=['package','slots'])
        item.state, item.completed_at = 'completed', now
        item.save(update_fields=['state','completed_at'])
        from .account_choices import allocate
        allocate(sub, now)
        if sub.slots < previous_slots:
            apply_retention(item, sub, now, running)


@transaction.atomic
def keep_current_and_renew(actor, subscription_id, change_id):
    from .commercial import request_renewal_invoice
    sub = Subscription.objects.select_for_update().get(pk=subscription_id)
    if not actor.is_active or (actor.pk != sub.owner_id and not actor.is_superuser):
        raise PermissionDenied('This subscription is not yours.')
    item = sub.package_changes.filter(pk=change_id).first()
    if not item or item.state not in ('waiting', 'payment') or sub.package_changes.filter(state='prepaid_switch').exists():
        raise ValidationError('This change has already been processed. Review your current billing status.')
    bill = item.invoice
    if bill:
        if bill.paid_at or bill.review_required or hasattr(bill,'crypto_checkout') or bill.manual_payments.exists() or bill.payment_quotes.exists():
            raise ValidationError('This change already has payment activity. Review its invoice before renewing.')
        bill.review_required, bill.review_reason = True, Invoice.REPLACED
        bill.save(update_fields=['review_required','review_reason'])
    item.state = 'cancelled'
    item.explanation = 'Customer kept the current package.'
    item.save(update_fields=['state','explanation'])
    sub.cancelled_at = None
    sub.save(update_fields=['cancelled_at'])
    BillingAudit.objects.create(actor=actor,subscription=sub,action='package_change_cancelled',
                               reason='Customer chose to renew the current package',before={'change':item.pk})
    return request_renewal_invoice(actor,sub.pk)


def blocked(item, text):
    item.explanation=text;item.save(update_fields=['explanation']);return item


def final_profit_blocker(sub, now):
    if sub.package.billing_type!='profit_share' or not sub.profit_started_at:
        return None
    from reporting.models import AllocationOutcome, CollectionProgress
    from trading.models import TradingAccount
    end=datetime.combine(sub.cancelled_at.astimezone(utc.utc).date()+timedelta(days=1),time.min,tzinfo=utc.utc)
    if now<end:return 'New entries are stopped. The final UTC profit day must finish before switching; open positions remain managed.'
    accounts=TradingAccount.objects.filter(owner_id=sub.owner_id,team_included=False)
    for account in accounts:
        progress=CollectionProgress.objects.filter(account=account).first()
        if not progress or not progress.covered_until or progress.covered_until<end:
            return 'Waiting for final broker history before clearing profit-sharing dues.'
    from django.db.models import Q
    outcomes=AllocationOutcome.objects.filter(account__owner_id=sub.owner_id,account__team_included=False).filter(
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
    if item.state == 'prepaid_return':
        restore_prepaid(sub, now)
        item.refresh_from_db()
        return item
    if item.state in ('scheduled', 'prepaid_switch'):
        invoice = item.invoice
        if now >= invoice.period_start and not sub.payment_hold and invoice.paid_at and not invoice.review_required:
            apply_change(item, sub, invoice.period_start, invoice, allocation_time=now)
        return item
    if item.state == 'payment' and item.invoice.upgrade_terms and now >= item.invoice.period_end:
        old = item.invoice
        if (hasattr(old, 'crypto_checkout') or old.manual_payments.exists() or old.payment_quotes.exists()):
            return blocked(item, 'The upgrade period ended. Billing must reconcile the existing payment record before issuing a new invoice.')
        old.review_required, old.review_reason = True, Invoice.REPLACED
        old.save(update_fields=['review_required','review_reason'])
        if (sub.paid_through and sub.paid_through > old.period_end) or sub.package_changes.filter(state='prepaid_switch').exists():
            item.state = 'cancelled'
            item.explanation = 'The upgrade quote ended. Your prepaid coverage continues.'
            item.save(update_fields=['state','explanation'])
            if not sub.package_changes.filter(state__in=('scheduled','prepaid_switch')).exists():
                sub.cancelled_at = None
                sub.save(update_fields=['cancelled_at'])
            return item
        item.state, item.invoice = 'waiting', None
        item.save(update_fields=['state','invoice'])
    if item.state!='waiting':return item
    if sub.payment_hold:return blocked(item,'The administrator must resolve your billing hold first.')
    from .services import withdraw_unused_renewal
    withdraw_unused_renewal(sub, Invoice.REPLACED)
    for old in sub.invoices.filter(kind__in=('monthly','joining'),paid_at__isnull=True,review_required=False):
        if (old.manual_payments.filter(voided_at__isnull=True).exists() or hasattr(old,'crypto_checkout')
                or old.payment_quotes.filter(active=True, expires_at__gt=now).exists()
                or old.payment_quotes.filter(claims__status='pending').exists()):
            return blocked(item,'An earlier invoice has a receipt or an open checkout. Ask the administrator to reconcile it before changing packages.')
    terms = None
    future_start = None
    if sub.package.billing_type=='monthly' and sub.paid_through and now<sub.paid_through:
        if item.target.billing_type == 'monthly' and item.target.currency == sub.package.currency:
            current_price = sub.package.price if sub.package.mode == 'fixed' else sub.package.list_cost(sub.slots)
            next_price = item.target.list_cost(item.slots)
            if next_price < current_price or (next_price == current_price and item.slots <= sub.slots):
                future_start = sub.paid_through
            elif next_price >= current_price and item.slots >= sub.slots and (
                    next_price > current_price or item.slots > sub.slots):
                from .proration import upgrade_terms
                try:
                    terms = upgrade_terms(sub, item.target, item.slots, now)
                except ValidationError as exc:
                    return blocked(item, exc.messages[0])
        if future_start is None and terms is None:
            return blocked(item, f'Your existing monthly access continues until {sub.paid_through:%d %b %Y at %H:%M UTC}. The new package can begin afterward.')
    reason=final_profit_blocker(sub,now)
    if reason:return blocked(item,reason)
    if sub.invoices.filter(kind__in=('profit','profit_adjustment'),paid_at__isnull=True,amount__gt=0).exists():
        return blocked(item,'Pay the outstanding profit-sharing invoices before changing packages.')
    lifetime=LifetimeMembership.objects.filter(owner_id=sub.owner_id).exists()
    sub.invoices.filter(kind__in=('monthly','joining'),paid_at__isnull=True,review_required=False).update(
        review_required=True,review_reason=Invoice.REPLACED)
    if item.target.billing_type=='profit_share' and lifetime:
        apply_change(item,sub,now)
    else:
        from .dates import next_month
        start = future_start or now
        end = next_month(start, sub.anchor_day, sub.billing_timezone, sub.anchor_time) if future_start else now+timedelta(seconds=1)
        if terms:
            end = datetime.fromisoformat(terms['cycle_end'])
        item.invoice=Invoice.objects.create(subscription=sub,kind='package_change',
            amount=Decimal(terms['total']) if terms else item.target.cost(item.slots, start), upgrade_terms=terms,
            discount_terms=item.target.discount(item.slots, start),
            billed_package=item.target,billed_slots=item.slots,
            currency=item.target.currency,issued_at=now,period_start=start,period_end=end,access_end=start,maximum_access_end=start)
        item.state='payment'
        item.explanation=(f'Pay now to start {item.target.name} on {start:%d %b %Y at %H:%M UTC}. Your current package continues until then.'
                          if future_start else 'Your package change is ready. Pay its invoice to begin the new package.')
        if terms:
            item.invoice.due_at = end
            item.invoice.save(update_fields=['due_at'])
            item.explanation = f'Upgrade to {item.target.name} for this billing period. Review the charge and unused credit below.'
        item.save()
        if item.invoice.amount == 0:
            from .services import settle_verified_invoice
            settle_verified_invoice(item.invoice_id, ('zero-upgrade:' if terms else 'promotion:')+str(item.invoice_id), Decimal(0), item.target.currency, now)
            item.refresh_from_db()
    return item


def apply_change(item, sub, paid_at, invoice=None, *, allocation_time=None):
    """Called under the subscription lock, after final dues and receipt checks."""
    from .dates import next_month
    from zoneinfo import ZoneInfo
    from .downgrade import apply_retention, running_accounts
    running = running_accounts(sub) if item.slots < sub.slots else set()
    previous_slots = sub.slots
    sub.package=item.target;sub.slots=item.slots;sub.cancelled_at=None;sub.trial_end=None
    sub.paid_through=None;sub.profit_started_at=None;sub.share_percent_override=None
    if item.target.billing_type=='monthly':
        local=paid_at.astimezone(ZoneInfo(sub.billing_timezone))
        if invoice and invoice.issued_at and invoice.issued_at < invoice.period_start == paid_at:
            sub.paid_through = invoice.period_end
        else:
            sub.anchor_day=local.day;sub.anchor_time=local.time()
            sub.paid_through=next_month(paid_at,local.day,sub.billing_timezone)
        if invoice:invoice.service_end=sub.paid_through
    else:
        sub.profit_started_at=paid_at
        if invoice:LifetimeMembership.objects.get_or_create(owner_id=sub.owner_id,defaults={'package':item.target,'paid_at':paid_at,'invoice':invoice})
    sub.save()
    from .account_choices import allocate
    allocate(sub, allocation_time or timezone.now())
    if sub.slots < previous_slots:
        apply_retention(item, sub, paid_at, running)
    # Earlier subscriptions' scheduled overrides cannot leak into a new period.
    from .models import BillingProgress
    BillingProgress.objects.filter(subscription=sub).update(next_day=paid_at.astimezone(utc.utc).date())
    item.state='completed';item.completed_at=paid_at;item.explanation='Package changed. Open Accounts to see trading access under your new allowance.';item.save()


def settle_change(invoice,sub,paid_at):
    item=PackageChange.objects.select_for_update().select_related('target').get(invoice=invoice,state='payment')
    if sub.payment_hold or sub.invoices.filter(kind__in=('profit','profit_adjustment'),paid_at__isnull=True,amount__gt=0).exists():
        raise ValidationError('Resolve final profit dues or the billing hold before settling this package change.')
    # A pending order can fill after the change invoice was prepared.
    reason=final_profit_blocker(sub,paid_at)
    if reason:raise ValidationError(reason)
    if invoice.upgrade_terms:
        from .proration import check_upgrade_time
        from .account_choices import allocate
        check_upgrade_time(invoice, paid_at)
        terms = invoice.upgrade_terms
        from django.db.models import Sum
        source = sub.invoices.get(pk=terms['source'])
        if source.billed_package_id != sub.package_id or sub.slots != terms['old_slots']:
            raise ValidationError('Your current package or account allowance changed after this quote. Billing must review the invoice.')
        refunds = source.adjustments.aggregate(total=Sum('amount'))['total'] or Decimal(0)
        if source.review_required or refunds != Decimal(terms.get('source_refunds','0')):
            raise ValidationError('The original payment changed after this quote. Billing must reconcile the receipt.')
        if sub.paid_through != datetime.fromisoformat(terms['prepaid_end']):
            raise ValidationError('Paid coverage changed after this quote. Reconcile this invoice before applying it.')
        if sub.paid_through > invoice.period_end:
            future = sub.invoices.filter(kind='monthly', paid_at__isnull=False,
                period_start=invoice.period_end, review_required=False).first()
            if not future or not future.billed_package_id or not future.billed_slots:
                raise ValidationError('Verify the prepaid next cycle before applying this upgrade.')
            PackageChange.objects.get_or_create(invoice=future, defaults=dict(subscription=sub,
                target=future.billed_package, slots=future.billed_slots, requested_at=paid_at, state='prepaid_return',
                explanation='Your prepaid package resumes at the next billing boundary.'))
        if not sub.package_changes.filter(state='prepaid_switch').exists():
            sub.cancelled_at = None
        sub.package, sub.slots = item.target, item.slots
        sub.save(update_fields=['package','slots','cancelled_at'])
        invoice.service_end = invoice.period_end
        item.state, item.completed_at = 'completed', paid_at
        item.explanation = 'Upgrade paid. Your account allowance has been updated.'
        item.save(update_fields=['state','completed_at','explanation'])
        allocate(sub, paid_at)
        return
    if invoice.issued_at and invoice.issued_at < invoice.period_start and paid_at < invoice.period_start:
        invoice.service_end = invoice.period_end
        item.state = 'scheduled'
        item.explanation = f'Payment received. {item.target.name} starts on {invoice.period_start:%d %b %Y at %H:%M UTC}. Your current allowance continues until then.'
        item.save(update_fields=['state','explanation'])
        return
    apply_change(item,sub,paid_at,invoice)
