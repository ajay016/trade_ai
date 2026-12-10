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
def configure_policy(actor, **changes):
    root_required(actor)
    fields = ('trial_days','trial_enabled','automatic_grace_days','max_extension_days','trial_account_limit')
    if not changes or changes.keys() - set(fields + ('trial_description', 'enterprise_description')):
        raise ValidationError('Choose a valid billing setting.')
    # Independent trial and grace forms merge only their fields under the same lock.
    policy, _ = BillingPolicy.objects.select_for_update().get_or_create(pk=1)
    from .rich_text import clean_card
    for key in ('trial_description', 'enterprise_description'):
        if key in changes:
            changes[key] = clean_card(changes[key])
    before = {field:getattr(policy,field) for field in (*fields, *changes)}
    trial_days, trial_enabled, automatic_grace_days, max_extension_days, trial_account_limit = (
        changes.get(field,before[field]) for field in fields)
    if type(trial_account_limit) is not int or not 1 <= trial_account_limit <= 1000:
        raise ValidationError('Choose a trial account limit between 1 and 1000.')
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
    if values.get('currency', 'USD') != 'USD':
        raise ValidationError('Package prices must be in USD.')
    if PackageVersion.objects.filter(name__iexact=values['name'], historical_terms=False, removed_at__isnull=True).exists():
        raise ValidationError('Another package already uses that name.')
    if values.get('billing_type') == 'profit_share':
        values['mode'] = 'bundle'
        PackageVersion.objects.filter(billing_type='profit_share', active=True).update(active=False)
    package = PackageVersion(**values)
    package.save()
    audit(actor, None, 'package_created', package=str(package.pk), billing_type=package.billing_type)
    return package


def _has_billing_history(package):
    history = BillingAudit.objects.filter(subscription__isnull=False, after__package=str(package.pk))
    # Older owner-issued subscriptions did not record their first package ID.
    # After a switch, retain any version that could have been that original package.
    uncertain = Subscription.objects.filter(created_at__gte=package.created_at,
        package_changes__state='completed').exclude(pk__in=BillingAudit.objects.filter(
            subscription__isnull=False, action__in=('plan_selected','trial_granted','package_assigned'),
            after__has_key='package').values('subscription_id'))
    return history.exists() or uncertain.exists()


@transaction.atomic
def manage_package(actor, package_id, operation):
    root_required(actor)
    if operation not in ('activate', 'deactivate', 'delete'):
        raise ValidationError('Choose a package action.')
    # Use the same lock as publication so two admins cannot publish competing profit offers.
    BillingPolicy.objects.select_for_update().get_or_create(pk=1)
    try:
        package = PackageVersion.catalogue_record(package_id, lock=True)
    except PackageVersion.DoesNotExist:
        raise ValidationError('This package no longer exists. Refresh the list.') from None
    identity = {'package':str(package.pk), 'name':package.name, 'version':package.version}
    label = package.name
    if package.removed_at:
        if operation == 'delete':
            return f'{label} has already been removed from the catalogue.'
        raise ValidationError('This package has been removed from the catalogue.')
    if operation == 'delete':
        prior_terms = package.catalogue_key and PackageVersion.objects.filter(
            catalogue_key=package.catalogue_key, historical_terms=True).exists()
        if not prior_terms and not _has_billing_history(package):
            try:
                package.delete()
            except ProtectedError:
                pass  # A signup or billing record still refers to this version.
            else:
                audit(actor, None, 'package_deleted', **identity)
                return f'{label} deleted.'
        PackageVersion.objects.filter(pk=package.pk).update(active=False, removed_at=timezone.now())
        audit(actor, None, 'package_removed', **identity)
        return f'{label} removed from the catalogue. Customer and billing history is preserved.'
    active = operation == 'activate'
    if active and package.currency != 'USD':
        raise ValidationError('Edit this package and save its price in USD before activating it.')
    if active != package.active:
        if active and package.billing_type == 'profit_share' and PackageVersion.objects.filter(
                active=True, billing_type='profit_share').exclude(pk=package.pk).exists():
            raise ValidationError('Another profit-sharing package is active. Deactivate that offer first.')
        package.active = active
        package.save(update_fields=['active'])
        audit(actor, None, 'package_activated' if active else 'package_deactivated', **identity)
    return f'{label} is now available for signup.' if active else f'{label} is closed to new signups. Existing subscriptions keep their terms.'


@transaction.atomic
def revise_package(actor, package_id, terms):
    root_required(actor)
    BillingPolicy.objects.select_for_update().get_or_create(pk=1)
    try:
        original = PackageVersion.catalogue_record(package_id, lock=True)
    except PackageVersion.DoesNotExist:
        raise ValidationError('This package is no longer in the catalogue.') from None
    if original.removed_at:
        raise ValidationError('This package has been removed from the catalogue.')
    base_fields = ('name', 'mode', 'price', 'currency', 'bundle_size', 'share_percent', 'minimum_profit')
    if terms.keys() - set((*base_fields, 'description', *PackageVersion.DISCOUNT_FIELDS)):
        raise ValidationError('Unknown package field.')
    if terms.get('currency', original.currency) != 'USD':
        raise ValidationError('Package prices must be in USD.')
    name = terms.get('name', original.name)
    if name != original.name and PackageVersion.objects.filter(name__iexact=name, historical_terms=False, removed_at__isnull=True).exclude(pk=original.pk).exists():
        raise ValidationError('Another package already uses that name.')
    original_active = original.active
    from .rich_text import clean_card
    terms = {**terms, 'description': clean_card(terms.get('description', original.description))}
    editable = ('description', *PackageVersion.DISCOUNT_FIELDS)
    if all(getattr(original, key) == value for key, value in terms.items() if key not in editable):
        campaign = {key:value for key,value in terms.items() if key in PackageVersion.DISCOUNT_FIELDS and getattr(original,key) != value}
        if campaign:
            before = {key:str(getattr(original,key)) for key in campaign}
            for key,value in campaign.items():
                setattr(original,key,value)
            original.save(update_fields=list(campaign))
            audit(actor, None, 'package_discount_updated', package=str(original.pk), previous=before,
                  updated={key:str(value) for key,value in campaign.items()})
        if original.description != terms['description']:
            original.description = terms['description']
            original.save(update_fields=['description'])
            audit(actor, None, 'package_description_updated', package=str(original.pk))
        return original
    fields = (*base_fields, 'description', *PackageVersion.DISCOUNT_FIELDS)
    values = {field: terms.get(field, getattr(original, field)) for field in fields}
    if original.billing_type == 'profit_share':
        values['mode'] = 'bundle'
    # Agreements, selections and invoices keep the exact terms they reference.
    used = any(rel.related_model.objects.filter(**{rel.field.attname: original.pk}).exists()
               for rel in original._meta.related_objects)
    used = used or _has_billing_history(original)
    if used:
        key = original.catalogue_key or original.pk
        PackageVersion.objects.filter(pk=original.pk).update(active=False, historical_terms=True, catalogue_key=key)
        saved = PackageVersion(version=original.version, catalogue_key=key, billing_type=original.billing_type,
                               active=original_active, **values)
        saved.save()
    else:
        for field, value in values.items():
            setattr(original, field, value)
        original.full_clean()
        PackageVersion.objects.filter(pk=original.pk).update(**{f:getattr(original, f) for f in fields})
        saved = original
    audit(actor, None, 'package_updated', previous=str(original.pk), package=str(saved.pk))
    return saved


@transaction.atomic
def edit_paid_allowance(actor, subscription_id, seats, expected, reason):
    from trading.models import TradingAccount
    from .services import entitlement
    root_required(actor)
    sub = Subscription.objects.select_for_update().select_related('package').get(pk=subscription_id)
    if (sub.package.billing_type != 'monthly' or sub.package.mode == 'fixed' or
            entitlement(sub)['state'] != 'paid' or sub.cancelled_at):
        raise ValidationError('Choose a package change for this subscription.')
    if expected != sub.slots:
        raise ValidationError('The account allowance has changed. Reload before editing.')
    if sub.invoices.filter(paid_at__isnull=True).exists() or sub.package_changes.filter(state__in=['waiting','payment','scheduled']).exists():
        raise ValidationError('Resolve the pending invoice or package change before editing the allowance.')
    if not 1 <= seats <= 1000 or not reason.strip() or len(reason) > 300:
        raise ValidationError('Enter 1 to 1000 accounts and a reason of up to 300 characters.')
    if seats % sub.package.bundle_size or seats < TradingAccount.objects.filter(owner=sub.owner).count():
        raise ValidationError('Choose a whole bundle that covers every registered account.')
    sub.slots = seats
    sub.save(update_fields=['slots'])
    BillingAudit.objects.create(actor=actor, subscription=sub, action='account_allowance_updated',
                                reason=reason.strip(), before={'slots':expected}, after={'slots':seats})


def trial_available(owner, sub, policy):
    if owner.ever_paid_at or not policy.trial_enabled or policy.trial_days < 1:
        return False
    if sub is None:
        return True
    if any((sub.trial_start, sub.trial_end, sub.paid_through, sub.profit_started_at,
            sub.cancelled_at, sub.payment_hold)):
        return False
    return (sub.invoices.filter(kind__in=('monthly', 'joining'), paid_at__isnull=True,
                                review_required=False).exists()
            and not sub.invoices.filter(paid_at__isnull=False).exists())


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
    existing = Subscription.objects.select_for_update().filter(owner=owner).first()
    policy, _ = BillingPolicy.objects.get_or_create(pk=1)
    if trial and not trial_available(owner, existing, policy):
        raise ValidationError('A new trial is not available for this customer.')
    if existing:
        if not trial:
            raise ValidationError('You already have a subscription. Use your billing page to manage it.')
        existing.trial_start = now
        existing.trial_end = now + timedelta(days=policy.trial_days)
        existing.save(update_fields=['trial_start', 'trial_end'])
        audit(actor, existing, 'trial_granted', package=str(existing.package_id), days=policy.trial_days)
        return existing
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
    if invoice.paid_at or invoice.withdrawn:
        return Decimal(0)
    paid = invoice.manual_payments.filter(voided_at__isnull=True).aggregate(total=Sum('amount'))['total'] or Decimal(0)
    from .models import CryptoPayment
    paid += CryptoPayment.objects.filter(checkout__invoice=invoice, credited=True).aggregate(total=Sum('amount'))['total'] or Decimal(0)
    return invoice.amount-paid


@transaction.atomic
def request_renewal_invoice(actor, subscription_id, *, at=None, expected_start=None):
    """Manual fallback for a delayed billing job; shares its invoice/grace rules."""
    from .services import issue_invoice
    sub=Subscription.objects.select_for_update().select_related('package').get(pk=subscription_id)
    if not actor.is_active or (actor.pk!=sub.owner_id and not actor.is_superuser):
        raise PermissionDenied('You cannot update this subscription.')
    now=at or timezone.now()
    if expected_start and sub.paid_through and expected_start != sub.paid_through.isoformat():
        from django.utils.dateparse import parse_datetime
        try:
            old_start = parse_datetime(expected_start)
        except (TypeError, ValueError):
            old_start = None
        if old_start and timezone.is_aware(old_start):
            previous = sub.invoices.filter(kind='monthly',period_start=old_start,paid_at__isnull=False).first()
            if previous:
                return previous
        raise ValidationError('Your paid period changed. Open Subscription to review the next renewal.')
    if (sub.package.billing_type!='monthly' or not sub.paid_through
            or sub.cancelled_at or sub.payment_hold or sub.invoices.filter(paid_at__isnull=True,review_required=True)
                .exclude(review_reason__in=Invoice.WITHDRAWN_REASONS).exists()):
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
    if sub.cancelled_at or sub.payment_hold:
        raise ValidationError('Review this subscription in billing before requesting payment.')
    pending=sub.invoices.filter(kind__in=('monthly', 'joining'), paid_at__isnull=True).exclude(
        review_required=True, review_reason__in=Invoice.WITHDRAWN_REASONS).first()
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
            timezone.is_naive(paid_at) or paid_at>now or paid_at<(invoice.issued_at or invoice.period_start) or
            method not in dict(ManualPayment._meta.get_field('method').choices) or len(note)>300):
        raise ValidationError('Check payment amount, currency, reference and actual payment time. It cannot precede this invoice or be in the future.')
    previous = ManualPayment.objects.filter(reference=reference).first()
    if previous:
        if previous.voided_at:
            raise ValidationError('That receipt was voided. A new verified payment needs its own reference.')
        if (previous.invoice_id,previous.amount,previous.currency,previous.paid_at,previous.method,previous.note) != (invoice.pk,amount,currency,paid_at,method,note):
            raise ValidationError('That payment reference is already used with different details.')
        return previous
    from .proration import check_upgrade_time
    check_upgrade_time(invoice, paid_at)
    if invoice.upgrade_terms and now >= invoice.period_end:
        raise ValidationError('The upgrade cycle has ended. Reconcile this receipt before applying it.')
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
    from .services import withdraw_unused_renewal
    withdraw_unused_renewal(sub, Invoice.CANCELLED_RENEWAL)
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
