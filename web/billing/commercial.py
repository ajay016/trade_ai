"""Billing only: no terminal, order, worker-control or risk-setting mutations."""
from datetime import datetime, time, timedelta, timezone as utc
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Sum
from django.utils import timezone

from .models import BillingAudit, BillingPolicy, DailyProfit, Invoice, ManualPayment, PackageVersion, Subscription
from .services import root_required


def audit(actor, sub, action, **data):
    BillingAudit.objects.create(actor=actor, subscription=sub, action=action,
                               reason='Billing screen action', after=data)


@transaction.atomic
def reserve_signup(owner, selection):
    from .models import SignupSelection
    if not selection:
        return
    if not isinstance(selection,str):
        raise ValidationError('Choose an available trial or package.')
    try:
        mode, package_id = selection.split(':',1)
        if mode not in ('trial','paid'):raise ValueError
        package = PackageVersion.objects.select_for_update().get(pk=package_id,active=True)
    except (ValueError,PackageVersion.DoesNotExist):
        raise ValidationError('Choose an available trial or package.') from None
    policy,_=BillingPolicy.objects.get_or_create(pk=1)
    if mode=='trial' and not policy.trial_enabled:
        raise ValidationError('Trials are currently unavailable.')
    SignupSelection.objects.create(owner=owner,package=package,trial=mode=='trial')


def fulfill_signup(owner):
    from .models import SignupSelection
    selected=SignupSelection.objects.select_for_update().filter(owner=owner,fulfilled_at__isnull=True).first()
    if not selected or not selected.package.active:
        return
    policy,_=BillingPolicy.objects.get_or_create(pk=1)
    if selected.trial and not policy.trial_enabled:
        return
    choose_plan(owner,selected.package_id,trial=selected.trial)
    selected.fulfilled_at=timezone.now();selected.save(update_fields=['fulfilled_at'])


@transaction.atomic
def configure_policy(actor, **changes):
    root_required(actor)
    fields = ('trial_days','trial_enabled','automatic_grace_days','max_extension_days')
    if not changes or changes.keys() - set(fields):
        raise ValidationError('Choose a valid billing setting.')
    # Independent trial and grace forms merge only their fields under the same lock.
    policy, _ = BillingPolicy.objects.select_for_update().get_or_create(pk=1)
    before = {field:getattr(policy,field) for field in fields}
    trial_days, trial_enabled, automatic_grace_days, max_extension_days = (
        changes.get(field,before[field]) for field in fields)
    if type(trial_enabled) is not bool or any(type(v) is not int for v in (trial_days, automatic_grace_days, max_extension_days)):
        raise ValidationError('Use whole days and a valid trial setting.')
    if not 1 <= trial_days <= 366 or not 0 <= automatic_grace_days <= max_extension_days <= 366:
        raise ValidationError('Use 1–366 trial days and a grace period within the extension limit.')
    for key, value in changes.items():
        setattr(policy, key, value)
    policy.full_clean(); policy.save()
    BillingAudit.objects.create(actor=actor, action='billing_policy_updated', reason='Administrator updated billing policy',
                               before=before, after={k:getattr(policy,k) for k in before})
    return policy


@transaction.atomic
def publish_package(actor, **values):
    root_required(actor)
    # Serialize profit-package replacement; historical versions remain immutable.
    policy, _ = BillingPolicy.objects.get_or_create(pk=1)
    BillingPolicy.objects.select_for_update().get(pk=policy.pk)
    if values.get('billing_type') == 'profit_share':
        values['mode'] = 'bundle'
        PackageVersion.objects.filter(billing_type='profit_share', active=True).update(active=False)
    package = PackageVersion(**values)
    package.save()
    audit(actor, None, 'package_created', package=str(package.pk), billing_type=package.billing_type)
    return package


@transaction.atomic
def manage_package(actor, package_id, operation):
    root_required(actor)
    if operation not in ('activate', 'deactivate', 'delete'):
        raise ValidationError('Choose a package action.')
    # Use the same lock as publication so two admins cannot publish competing profit offers.
    BillingPolicy.objects.select_for_update().get_or_create(pk=1)
    try:
        package = PackageVersion.objects.select_for_update().get(pk=package_id)
    except PackageVersion.DoesNotExist:
        raise ValidationError('This package no longer exists. Refresh the list.') from None
    identity = {'package':str(package.pk), 'name':package.name, 'version':package.version}
    label = f'{package.name} (v{package.version})'
    if operation == 'delete':
        history = BillingAudit.objects.filter(subscription__isnull=False, after__package=str(package.pk))
        if history.exists():
            raise ValidationError('This package has customer history. Deactivate it to close new signups.')
        # Older owner-issued subscriptions did not record their first package ID.
        # After a switch, retain any version that could have been that original package.
        uncertain = Subscription.objects.filter(created_at__gte=package.created_at,
            package_changes__state='completed').exclude(pk__in=BillingAudit.objects.filter(
                subscription__isnull=False, action__in=('plan_selected','trial_granted','package_assigned'),
                after__has_key='package').values('subscription_id'))
        if uncertain.exists():
            raise ValidationError('Older subscription records cannot rule out prior use. Deactivate this package to keep its history.')
        try:
            package.delete()
        except ProtectedError:
            raise ValidationError('This package has a signup, subscription or billing record. Deactivate it to close new signups.') from None
        audit(actor, None, 'package_deleted', **identity)
        return f'{label} deleted.'
    active = operation == 'activate'
    if active != package.active:
        if active and package.billing_type == 'profit_share' and PackageVersion.objects.filter(
                active=True, billing_type='profit_share').exclude(pk=package.pk).exists():
            raise ValidationError('Another profit-sharing package is active. Deactivate that offer first.')
        package.active = active
        package.save(update_fields=['active'])
        audit(actor, None, 'package_activated' if active else 'package_deactivated', **identity)
    return f'{label} is now available for signup.' if active else f'{label} is closed to new signups. Existing subscriptions keep their terms.'


@transaction.atomic
def choose_plan(actor, package_id, *, trial=False, slots=1, at=None):
    """Verified customers choose their own plan; this never confirms payment."""
    from .services import issue_invoice
    now = at or timezone.now()
    if timezone.is_naive(now):
        raise ValidationError('Use a timezone-aware date.')
    owner = get_user_model().objects.select_for_update().get(pk=actor.pk)
    if not owner.is_active or owner.is_superuser:
        raise ValidationError('An active customer is required. Administrator accounts already include access.')
    try:package = PackageVersion.objects.select_for_update().get(pk=package_id, active=True)
    except PackageVersion.DoesNotExist:raise ValidationError('This package is no longer available. Choose a current offer.') from None
    package.cost(slots)
    if not trial and (package.billing_type=='profit_share' or package.mode=='fixed'):slots=package.bundle_size
    elif not trial and package.mode=='bundle':slots=((slots+package.bundle_size-1)//package.bundle_size)*package.bundle_size
    if Subscription.objects.filter(owner=owner).exists():
        raise ValidationError('You already have a subscription. Use your billing page to manage it.')
    policy, _ = BillingPolicy.objects.get_or_create(pk=1)
    if trial and (owner.ever_paid_at or not policy.trial_enabled or policy.trial_days < 1):
        raise ValidationError('A new trial is not available for this customer.')
    sub = Subscription.objects.create(owner=owner, package=package, slots=1 if trial else slots,
        trial_start=now if trial else None, trial_end=now+timedelta(days=policy.trial_days) if trial else None)
    audit(actor, sub, 'plan_selected', package=str(package.pk), trial=trial, slots=sub.slots)
    if not trial:
        issue_invoice(sub.pk, at=now)
    return sub


@transaction.atomic
def set_customer_rate(actor, subscription_id, rate):
    root_required(actor)
    sub = Subscription.objects.select_for_update().get(pk=subscription_id)
    if sub.package.billing_type != 'profit_share':
        raise ValidationError('This customer is not on profit sharing.')
    # Avoid silently rewriting an unfinished day's commercial terms.
    if sub.profit_started_at:
        from .models import ShareRateChange
        effective=timezone.now().astimezone(utc.utc).date()+timedelta(days=1)
        if rate is not None and (not rate.is_finite() or not Decimal(0)<=rate<=Decimal(100)):
            raise ValidationError('Use a percentage from 0 to 100, or leave blank for the package rate.')
        ShareRateChange.objects.update_or_create(subscription=sub,effective_day=effective,defaults={'rate':rate,'actor':actor})
        audit(actor,sub,'share_rate_scheduled',rate=str(rate) if rate is not None else None,effective_day=str(effective))
        return
    if rate is not None and (not rate.is_finite() or not Decimal(0) <= rate <= Decimal(100)):
        raise ValidationError('Use a percentage from 0 to 100, or leave blank for the package rate.')
    sub.share_percent_override = rate
    sub.full_clean(); sub.save(update_fields=['share_percent_override'])
    audit(actor, sub, 'share_rate_updated', rate=str(rate) if rate is not None else None)


def payment_balance(invoice):
    if invoice.paid_at:
        return Decimal(0)
    paid = invoice.manual_payments.filter(voided_at__isnull=True).aggregate(total=Sum('amount'))['total'] or Decimal(0)
    from .models import CryptoPayment
    paid += CryptoPayment.objects.filter(checkout__invoice=invoice, credited=True).aggregate(total=Sum('amount'))['total'] or Decimal(0)
    return invoice.amount-paid


@transaction.atomic
def request_renewal_invoice(actor, subscription_id, *, at=None):
    """Manual fallback for a delayed billing job; shares its invoice/grace rules."""
    from .services import issue_invoice
    sub=Subscription.objects.select_for_update().select_related('package').get(pk=subscription_id)
    if not actor.is_active or (actor.pk!=sub.owner_id and not actor.is_superuser):
        raise PermissionDenied('You cannot update this subscription.')
    now=at or timezone.now()
    if (sub.package.billing_type!='monthly' or not sub.paid_through or sub.paid_through>now+timedelta(hours=24)
            or sub.cancelled_at or sub.payment_hold or sub.invoices.filter(paid_at__isnull=True,review_required=True).exists()):
        raise ValidationError('A renewal bill is not available yet, or this subscription needs administrator review.')
    invoice=issue_invoice(sub.pk,at=now)
    audit(actor,sub,'renewal_bill_requested',invoice=str(invoice.pk))
    return invoice


@transaction.atomic
def request_paid_access(actor, subscription_id, slots=1):
    from .services import issue_invoice
    sub=Subscription.objects.select_for_update().select_related('package').get(pk=subscription_id)
    if not actor.is_active or (actor.pk!=sub.owner_id and not actor.is_superuser):
        raise PermissionDenied('You cannot update this subscription.')
    if sub.paid_through or sub.profit_started_at:
        raise ValidationError('This subscription already has paid access. Renewals retain its agreed account allowance.')
    sub.package.cost(slots)
    if sub.package.billing_type=='profit_share' or sub.package.mode=='fixed':slots=sub.package.bundle_size
    elif sub.package.mode=='bundle':slots=((slots+sub.package.bundle_size-1)//sub.package.bundle_size)*sub.package.bundle_size
    pending=sub.invoices.filter(paid_at__isnull=True).first()
    if pending:
        if sub.slots!=slots:raise ValidationError('An invoice already exists for a different account allowance. It cannot be overwritten.')
        return pending
    sub.slots=slots;sub.save(update_fields=['slots'])
    invoice=issue_invoice(sub.pk)
    audit(actor,sub,'paid_access_requested',invoice=str(invoice.pk),slots=slots)
    return invoice


@transaction.atomic
def record_payment(actor, invoice_id, *, amount, currency, paid_at, method, reference, note='', at=None):
    from .services import settle_verified_invoice
    root_required(actor)
    now = at or timezone.now()
    sub_id = Invoice.objects.values_list('subscription_id', flat=True).get(pk=invoice_id)
    sub = Subscription.objects.select_for_update().get(pk=sub_id)
    invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
    reference = reference.strip()
    if (not reference or len(reference)>120 or not amount.is_finite() or amount<=0 or
            amount != amount.quantize(Decimal('.01')) or currency != invoice.currency or
            timezone.is_naive(paid_at) or paid_at>now or paid_at<invoice.period_start or
            method not in dict(ManualPayment._meta.get_field('method').choices) or len(note)>300):
        raise ValidationError('Check payment amount, currency, reference and actual payment time. It cannot precede this invoice or be in the future.')
    previous = ManualPayment.objects.filter(reference=reference).first()
    if previous:
        if previous.voided_at:
            raise ValidationError('That receipt was voided. A new verified payment needs its own reference.')
        if (previous.invoice_id,previous.amount,previous.currency,previous.paid_at,previous.method,previous.note) != (invoice.pk,amount,currency,paid_at,method,note):
            raise ValidationError('That payment reference is already used with different details.')
        return previous
    if invoice.paid_at or invoice.review_required or amount>payment_balance(invoice):
        raise ValidationError('This invoice is paid or the amount exceeds its remaining balance.')
    payment = ManualPayment.objects.create(invoice=invoice,actor=actor,reference=reference,amount=amount,
        currency=currency,paid_at=paid_at,method=method,note=note)
    if payment_balance(invoice)==0:
        latest = invoice.manual_payments.filter(voided_at__isnull=True).order_by('-paid_at').first().paid_at
        settle_verified_invoice(invoice.pk, 'manual:'+str(invoice.pk), invoice.amount, currency, latest)
    audit(actor, sub, 'manual_payment_recorded', payment=payment.pk, invoice=str(invoice.pk), amount=str(amount), method=method)
    return payment


@transaction.atomic
def void_partial_payment(actor, payment_id, reason):
    root_required(actor)
    if not isinstance(reason,str) or not 1<=len(reason.strip())<=300:
        raise ValidationError('Explain why this receipt is being voided.')
    payment=ManualPayment.objects.select_related('invoice').get(pk=payment_id)
    sub=Subscription.objects.select_for_update().get(pk=payment.invoice.subscription_id)
    invoice=Invoice.objects.select_for_update().get(pk=payment.invoice_id)
    payment=ManualPayment.objects.select_for_update().get(pk=payment_id)
    if invoice.paid_at:
        raise ValidationError('This invoice already granted paid access. It needs an audited refund/access adjustment, not a partial-receipt correction.')
    if payment.voided_at:return payment
    payment.voided_at=timezone.now();payment.voided_by=actor;payment.void_reason=reason.strip()
    payment.save(update_fields=['voided_at','voided_by','void_reason'])
    BillingAudit.objects.create(actor=actor,subscription=sub,action='partial_receipt_voided',reason=reason.strip(),
        before={'receipt':payment.pk,'amount':str(payment.amount)},after={'remaining':str(payment_balance(invoice))})
    return payment


@transaction.atomic
def cancel_subscription(actor, subscription_id):
    sub = Subscription.objects.select_for_update().select_related('owner').get(pk=subscription_id)
    if not actor.is_active or (actor.pk!=sub.owner_id and not actor.is_superuser):
        raise PermissionDenied('You cannot cancel this subscription.')
    if not sub.cancelled_at:
        sub.cancelled_at = timezone.now()
        sub.save(update_fields=['cancelled_at'])
        audit(actor,sub,'subscription_cancelled')
    return sub


@transaction.atomic
def calculate_day(subscription_id, day, *, at=None, recheck=False):
    """Reconciled reporting outcomes only; unresolved evidence cannot become debt."""
    from reporting.models import AllocationOutcome, CollectionProgress, Deal
    from trading.models import TradingAccount
    now = at or timezone.now()
    start = datetime.combine(day,time.min,tzinfo=utc.utc)
    end = start+timedelta(days=1)
    sub = Subscription.objects.select_for_update().select_related('package').get(pk=subscription_id)
    if (timezone.is_naive(now) or end>now or sub.package.billing_type!='profit_share' or
            not sub.profit_started_at or end<=sub.profit_started_at):
        raise ValidationError('Choose a finished UTC day after paid profit-sharing enrollment.')
    rate = sub.share_percent_override if sub.share_percent_override is not None else sub.package.share_percent
    from .models import ShareRateChange
    change=ShareRateChange.objects.filter(subscription=sub,effective_day__lte=day,
        effective_day__gte=sub.profit_started_at.astimezone(utc.utc).date()).order_by('-effective_day').first()
    if change:rate=change.rate if change.rate is not None else sub.package.share_percent
    row,_ = DailyProfit.objects.get_or_create(subscription=sub,day=day,defaults={
        'rate':rate,'threshold':sub.package.minimum_profit,'currency':sub.package.currency})
    previously_ready=row.status=='ready'
    if previously_ready and not recheck:
        return row
    accounts = list(TradingAccount.objects.filter(owner_id=sub.owner_id,created_at__lt=end))
    failures=[]; evidence=[]; total=Decimal(0)
    if previously_ready and {item['account'] for item in row.evidence}-{str(account.pk) for account in accounts}:
        failures.append('Previously billed account history is no longer available; review the retained statement evidence.')
    for account in accounts:
        progress = CollectionProgress.objects.filter(account=account).first()
        if (not progress or not progress.covered_from or not progress.covered_until or
                progress.covered_from>max(start,sub.profit_started_at,account.created_at) or progress.covered_until<end):
            failures.append('Waiting for complete broker history for '+account.label)
            continue
        # Unknown trade attribution is not safely equivalent to manual trading.
        if Deal.objects.filter(account=account,occurred_at__gte=start,occurred_at__lt=end,
                               volume__gt=0,origin='unknown').exists():
            failures.append('Trade ownership still needs reconciliation for '+account.label)
        outcomes = AllocationOutcome.objects.filter(account=account,opened_at__gte=sub.profit_started_at)
        if AllocationOutcome.objects.filter(account=account,state='INCOMPLETE',activity_at__gte=sub.profit_started_at,activity_at__lt=end).exists():
            failures.append('Unresolved trade evidence for '+account.label)
        positions=set()
        for item in outcomes.filter(state='CLOSED',closed_at__gte=start,closed_at__lt=end).order_by('pk'):
            if (item.net is None or item.currency!=row.currency or not item.position_id or
                    not item.deal_sources or not item.ledger_digest or item.reason!='ENTRY_EXIT_AND_COSTS_VERIFIED' or
                    item.position_id in positions):
                failures.append('Position costs, currency or identity need reconciliation for '+account.label)
                continue
            positions.add(item.position_id)
            total+=item.net
            evidence.append({'account':str(account.pk),'position':str(item.position_id),'outcome':item.pk,
                'net':str(item.net),'closed_at':item.closed_at.isoformat(),'sources':item.deal_sources,'ledger':item.ledger_digest})
    if failures:
        if previously_ready:
            from .models import ProfitReview
            ProfitReview.objects.update_or_create(day=row,defaults={'proposed_net':None,'proposed_amount':None,
                'evidence':[],'reason':'; '.join(failures)[:300],'resolved_at':None,'resolved_by':None,'resolution':''})
            if row.invoice_id:
                Invoice.objects.filter(pk=row.invoice_id,paid_at__isnull=True).update(review_required=True,
                    review_reason='Broker evidence changed. This bill is paused for review.')
            return row
        row.explanation='; '.join(failures)[:300]; row.save(update_fields=['explanation'])
        return row
    # Do not round before the strict threshold comparison.
    amount=(total*row.rate/Decimal(100)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP) if total>row.threshold else Decimal(0)
    if previously_ready:
        from .models import ProfitReview
        if row.net!=total or row.evidence!=evidence or ProfitReview.objects.filter(day=row,resolved_at__isnull=True).exists():
            from .models import ProfitReview
            ProfitReview.objects.update_or_create(day=row,defaults={'proposed_net':total,'proposed_amount':amount,
                'evidence':evidence,'reason':'Verified broker evidence differs from the saved daily statement.',
                'resolved_at':None,'resolved_by':None,'resolution':''})
            if row.invoice_id:
                Invoice.objects.filter(pk=row.invoice_id,paid_at__isnull=True).update(review_required=True,
                    review_reason='Broker evidence changed. This bill is paused for review.')
        return row
    row.net=total; row.evidence=evidence; row.status='ready'; row.calculated_at=now;row.assessed_amount=amount
    row.explanation='Verified closed positions; open positions excluded. No earlier-day loss carry.'
    if amount>0:
        # System-delayed evidence must never create an already-overdue bill.
        # Normal midnight processing retains 06:00; after that deadline allow
        # six hours from issuance and expose the actual due time on the invoice.
        due=end+timedelta(hours=6)
        if now>=due:due=now+timedelta(hours=6)
        row.invoice=Invoice.objects.create(subscription=sub,kind='profit',period_start=start,period_end=end,
            access_end=end,maximum_access_end=end,amount=amount,currency=row.currency,due_at=due)
    row.save()
    return row
