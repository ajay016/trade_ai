from datetime import timedelta
from zoneinfo import ZoneInfo
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from .dates import next_month, resumed_expiry
from .models import BillingPolicy, Subscription, Invoice, BillingAudit, AccessInterval, ExtensionRequest


def owner_plan_exempt(account_owner):
    """Only an active root's own brokerage accounts have unmetered billing access."""
    return account_owner.is_active and account_owner.is_superuser


def root_required(actor):
    if not actor.is_active or not actor.is_superuser:
        raise PermissionDenied("Root permission required")


@transaction.atomic
def grant_trial(actor, owner, package, slots=1, days=None, at=None):
    root_required(actor)
    now = at or timezone.now()
    owner = get_user_model().objects.select_for_update().get(pk=owner.pk)
    package = type(package).objects.select_for_update().get(pk=package.pk)
    policy, _ = BillingPolicy.objects.get_or_create(pk=1)
    duration = policy.trial_days if days is None else days
    if owner.ever_paid_at or not policy.trial_enabled or type(duration) is not int or duration <= 0 or not package.active:
        raise ValidationError("Trial is not eligible")
    package.cost(slots)
    if slots > policy.trial_account_limit:
        raise ValidationError(f'The trial account limit is {policy.trial_account_limit}.')
    if Subscription.objects.filter(owner=owner).exists():
        raise ValidationError("Subscription already exists; extend its trial instead")
    sub = Subscription.objects.create(owner=owner, package=package, slots=slots,
                                      trial_start=now, trial_end=now+timedelta(days=duration))
    BillingAudit.objects.create(actor=actor,subscription=sub,action="trial_granted",reason="Root granted trial",
                                after={"trial_end":sub.trial_end.isoformat(),"days":duration,"package":str(package.pk)})
    return sub


@transaction.atomic
def extend_trial(actor, subscription_id, days, reason):
    root_required(actor)
    sub = Subscription.objects.select_for_update().select_related("owner").get(pk=subscription_id)
    if sub.owner.ever_paid_at or not sub.trial_start or not sub.trial_end or type(days) is not int or days <= 0 or not reason.strip():
        raise ValidationError("Only an unpaid trial can be extended with positive days and a reason")
    before = sub.trial_end
    sub.trial_end += timedelta(days=days)
    sub.save(update_fields=["trial_end"])
    BillingAudit.objects.create(actor=actor,subscription=sub,action="trial_extended",reason=reason,
                               before={"trial_end":before.isoformat()},after={"trial_end":sub.trial_end.isoformat()})
    return sub


@transaction.atomic
def issue_invoice(subscription_id, at=None):
    """Internal billing command. Creating an invoice never confirms a payment."""
    sub = Subscription.objects.select_for_update().select_related("package").get(pk=subscription_id)
    if sub.cancelled_at:
        raise ValidationError('This subscription has been cancelled; no renewal will be issued.')
    if sub.package.billing_type == 'profit_share':
        previous = sub.invoices.filter(kind='joining').first()
        if previous:
            return previous
        now = at or timezone.now()
        invoice = Invoice.objects.create(subscription=sub, issued_at=now, kind='joining', period_start=now,
            period_end=now+timedelta(seconds=1), access_end=now, maximum_access_end=now,
            amount=sub.package.cost(sub.slots, now), discount_terms=sub.package.discount(sub.slots, now), currency=sub.package.currency, billed_package=sub.package, billed_slots=sub.slots)
        return settle_free_offer(invoice, now)
    pending = sub.invoices.filter(kind='monthly',paid_at__isnull=True,review_required=False).first()
    if pending:
        return pending
    now = at or timezone.now()
    start = sub.paid_through or now
    prepaid = sub.package_changes.filter(state='prepaid_return').select_related('target').first()
    package = prepaid.target if prepaid else sub.package
    slots = prepaid.slots if prepaid else sub.slots
    anchor = sub.anchor_day if sub.paid_through else start.astimezone(ZoneInfo(sub.billing_timezone)).day
    end = next_month(start, anchor, sub.billing_timezone,sub.anchor_time)
    policy, _ = BillingPolicy.objects.get_or_create(pk=1)
    # First-payment invoices grant no access. Renewal grace snapshots its policy.
    grace = policy.automatic_grace_days if sub.paid_through else 0
    maximum = policy.max_extension_days if sub.paid_through else 0
    # A prepaid cycle must also start within the promotion window.
    price_at = max(start, now)
    invoice = Invoice.objects.create(subscription=sub, issued_at=now, period_start=start, period_end=end,
        access_end=start+timedelta(days=grace), maximum_access_end=start+timedelta(days=maximum),
        amount=package.cost(slots, price_at), discount_terms=package.discount(slots, price_at), currency=package.currency, billed_package=package, billed_slots=slots)
    # A delayed job cannot retroactively grant access during a suspension gap.
    # Settlement deducts only intervals that were actually made available.
    if grace and max(start, now) < invoice.access_end:
        AccessInterval.objects.create(invoice=invoice,start=max(start,now),end=invoice.access_end)
    return settle_free_offer(invoice, now)


def settle_free_offer(invoice, now):
    if invoice.amount == 0 and invoice.discount_terms:
        return settle_verified_invoice(invoice.pk, 'promotion:'+str(invoice.pk), invoice.amount, invoice.currency, now)
    return invoice


@transaction.atomic
def extend_paid_access(actor, invoice_id, total_days, reason, at=None):
    root_required(actor)
    # Same lock order as settlement: subscription then invoice, preventing races.
    sub_id = Invoice.objects.values_list("subscription_id",flat=True).get(pk=invoice_id)
    sub = Subscription.objects.select_for_update().get(pk=sub_id)
    invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
    now = at or timezone.now()
    if invoice.paid_at or not sub.paid_through or type(total_days) is not int or total_days < 1 or not reason.strip():
        raise ValidationError("An unpaid renewal and a reason are required")
    new_end = invoice.period_start + timedelta(days=total_days)
    if not max(invoice.access_end,now) < new_end <= invoice.maximum_access_end:
        raise ValidationError("Extension must increase access within this invoice's policy ceiling")
    before = invoice.access_end
    invoice.access_end = new_end
    invoice.save(update_fields=["access_end"])
    AccessInterval.objects.create(invoice=invoice,start=max(before,now),end=new_end)
    BillingAudit.objects.create(actor=actor,subscription=sub,action="paid_access_extended",reason=reason,
        before={"access_end":before.isoformat()},after={"access_end":new_end.isoformat()})
    return invoice


@transaction.atomic
def settle_verified_invoice(invoice_id, reference, amount, currency, paid_at):
    invoice = _settle_verified_invoice(invoice_id, reference, amount, currency, paid_at)
    from operations.capacity import reconcile
    # Reconciliation touches other customers. Release payer and invoice locks
    # before booking the fleet. Admission and the billing worker also reconcile
    # the same durable entitlement if this process stops after payment commits.
    transaction.on_commit(reconcile, robust=True)
    return invoice


def _settle_verified_invoice(invoice_id, reference, amount, currency, paid_at):
    """Internal adapter boundary only; deliberately no public settlement endpoint.

    Payment adapters must verify receipt before invoking this function.
    Per-entry product access checks consume these entitlements separately from
    broker/risk checks. Settlement queues eligible account activations for the assigned host.
    """
    sub_id = Invoice.objects.values_list("subscription_id",flat=True).get(pk=invoice_id)
    sub = Subscription.objects.select_for_update().select_related("owner").get(pk=sub_id)
    invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
    if invoice.review_required:
        raise ValidationError('This invoice is paused for billing review. No payment access can be granted yet.')
    if amount != invoice.amount or currency != invoice.currency or not reference or len(reference)>160 or paid_at.tzinfo is None:
        raise ValidationError("Payment evidence does not match invoice")
    if invoice.paid_at:
        if reference != invoice.payment_reference:
            raise ValidationError("Invoice already allocated to a different payment")
        return invoice
    crypto_reference = reference.startswith('crypto:')
    if crypto_reference:
        from .models import CryptoCheckout, CryptoPayment
        from .commercial import payment_balance
        verified = CryptoCheckout.objects.filter(invoice=invoice, pk=reference[7:], environment='production').first()
        if not verified or not CryptoPayment.objects.filter(checkout=verified,credited=True).exists() or payment_balance(invoice)!=0:
            raise ValidationError('Verified crypto receipts do not cover this invoice.')
    claim_reference = reference.startswith('manual-usdt:')
    if claim_reference:
        from .models import PaymentClaim
        from .payments import matches_balance
        from .commercial import payment_balance
        claim = PaymentClaim.objects.select_related('quote__invoice').filter(
            quote__invoice=invoice, receipt_key=reference.removeprefix('manual-usdt:'), status='approved').first()
        if (not claim or claim.received_at != paid_at or claim.received_amount_usdt < claim.quote.amount_usdt
                or not matches_balance(claim.quote, payment_balance(invoice))):
            raise ValidationError('The approved USDT receipt must match this invoice and its remaining balance.')
    if invoice.manual_payments.filter(voided_at__isnull=True).exists() and reference != 'manual:'+str(invoice.pk) and not (crypto_reference or claim_reference):
        raise ValidationError('This invoice has partial manual payments. Record only its remaining balance through the payment screen.')
    from .account_choices import allocate
    now = timezone.now()
    restore = entitlement(sub, now)['state'] not in ('paid', 'grace')
    if invoice.kind=='package_change':
        from .transitions import settle_change
        settle_change(invoice,sub,paid_at)
        invoice.paid_at=paid_at;invoice.payment_reference=reference;invoice.save()
        get_user_model().objects.filter(pk=sub.owner_id,ever_paid_at__isnull=True).update(ever_paid_at=paid_at)
        return invoice
    if invoice.kind in ('joining','profit','profit_adjustment'):
        if invoice.kind=='joining' and sub.package.billing_type != 'profit_share':
            raise ValidationError('This invoice does not match the current package.')
        if invoice.kind == 'joining':
            from .models import LifetimeMembership
            LifetimeMembership.objects.get_or_create(owner_id=sub.owner_id,defaults={'package':sub.package,'paid_at':paid_at,'invoice':invoice})
            sub.profit_started_at = paid_at
            sub.trial_end = None
            sub.slots=sub.package.bundle_size
            sub.save(update_fields=['profit_started_at','trial_end','slots'])
        invoice.paid_at, invoice.payment_reference = paid_at, reference
        invoice.save(update_fields=['paid_at','payment_reference'])
        get_user_model().objects.filter(pk=sub.owner_id,ever_paid_at__isnull=True).update(ever_paid_at=paid_at)
        if restore:
            allocate(sub, now)
        return invoice
    if sub.paid_through:
        expiry = resumed_expiry(invoice.period_start,invoice.period_end,invoice.access_end,paid_at)
        if paid_at >= invoice.access_end:
            # Union actual access intervals, clipped to the invoiced calendar period.
            # Adjacent or overlapping grants cannot consume the same second twice.
            consumed = timedelta(0)
            cursor = invoice.period_start
            for interval in invoice.access_intervals.order_by("start","end"):
                start=max(cursor,interval.start,invoice.period_start)
                end=min(interval.end,invoice.period_end,paid_at)
                if end > start:
                    consumed += end-start
                    cursor=end
            expiry=paid_at+max(timedelta(0),invoice.period_end-invoice.period_start-consumed)
    else:
        # First payment activates a fresh calendar month, regardless of trial remainder.
        expiry = next_month(paid_at,paid_at.astimezone(ZoneInfo(sub.billing_timezone)).day,sub.billing_timezone)
    was_late = sub.paid_through and paid_at >= invoice.access_end
    if not sub.paid_through:
        sub.anchor_day = paid_at.astimezone(ZoneInfo(sub.billing_timezone)).day
        sub.anchor_time = paid_at.astimezone(ZoneInfo(sub.billing_timezone)).time()
    elif was_late:
        sub.anchor_day = expiry.astimezone(ZoneInfo(sub.billing_timezone)).day
        sub.anchor_time = expiry.astimezone(ZoneInfo(sub.billing_timezone)).time()
    sub.paid_through = expiry
    sub.trial_end = None
    if not sub.package_changes.filter(state='prepaid_return').exists() and sub.package.mode=='fixed':
        sub.slots=sub.package.bundle_size
    elif sub.package.mode=='bundle':
        sub.slots=((sub.slots+sub.package.bundle_size-1)//sub.package.bundle_size)*sub.package.bundle_size
    sub.save(update_fields=["paid_through","trial_end","anchor_day","anchor_time","slots"])
    invoice.paid_at, invoice.service_end, invoice.payment_reference = paid_at, expiry, reference
    invoice.save(update_fields=["paid_at","service_end","payment_reference"])
    get_user_model().objects.filter(pk=sub.owner_id,ever_paid_at__isnull=True).update(ever_paid_at=paid_at)
    if restore:
        allocate(sub, now)
    return invoice


def withdraw_unused_renewal(sub, reason):
    """Called with the subscription locked. Keep the issued amount and any payment evidence."""
    if not sub.cancelled_at or not sub.paid_through or sub.cancelled_at >= sub.paid_through:
        return
    sub.invoices.filter(kind='monthly', period_start=sub.paid_through, paid_at__isnull=True,
                        review_required=False, crypto_checkout__isnull=True,
                        payment_quotes__isnull=True, manual_payments__isnull=True).update(
                            review_required=True, review_reason=reason)


OVERDUE_PROFIT_MESSAGE = "A daily profit-sharing payment is overdue. Open Billing to pay the outstanding invoice and restore trading access."


def overdue_profit_invoices(now):
    return Invoice.objects.filter(kind__in=('profit', 'profit_adjustment'), paid_at__isnull=True,
                                  due_at__lte=now, review_required=False, amount__gt=0)


def prepaid_returns(now):
    from .models import PackageChange
    return PackageChange.objects.filter(state='prepaid_return', invoice__period_start__lte=now).order_by('pk')


def with_entitlement_facts(subscriptions, now):
    from django.db.models import Exists, OuterRef, Subquery, Value
    return subscriptions.annotate(entitlement_as_of=Value(now),
        has_overdue_profit=Exists(overdue_profit_invoices(now).filter(subscription_id=OuterRef('pk'))),
        prepaid_slots_at=Subquery(prepaid_returns(now).filter(subscription_id=OuterRef('pk')).values('slots')[:1]))


def entitlement(sub, at=None):
    now = at or timezone.now()
    if sub.payment_hold:
        return {'state':'expired','access_until':None,'slots':sub.slots}
    # A late correction to an earlier profit-sharing day follows the subscription
    # even if its current package has already changed.
    loaded = getattr(sub, 'entitlement_as_of', None) == now
    overdue = sub.has_overdue_profit if loaded else overdue_profit_invoices(now).filter(subscription=sub).exists()
    if overdue:
        return {'state':'expired','reason':'overdue_profit','access_until':None,'slots':sub.slots}
    if sub.package.billing_type == 'profit_share' and sub.profit_started_at:
        eligible = not sub.cancelled_at and sub.profit_started_at <= now
        return {'state':'paid' if eligible else 'expired','access_until':None,'slots':sub.slots}
    if sub.paid_through and now < sub.paid_through:
        prepaid_slots = (sub.prepaid_slots_at if loaded else prepaid_returns(now).filter(subscription=sub)
                         .values_list('slots', flat=True).first())
        return {"state":"paid", "access_until":sub.paid_through.isoformat(), "slots":prepaid_slots or sub.slots}
    # A settled future cycle is valid at its boundary, even between scheduler ticks.
    if sub.cancelled_at and sub.paid_through:
        scheduled = sub.package_changes.filter(state__in=('scheduled','prepaid_switch'), invoice__review_required=False, invoice__period_start__lte=now,
            invoice__service_end__gt=now, invoice__paid_at__isnull=False).values('slots', 'invoice__service_end').first()
        if scheduled:
            return {'state':'paid', 'access_until':scheduled['invoice__service_end'].isoformat(), 'slots':scheduled['slots']}
    if sub.paid_through and not sub.cancelled_at:
        invoice = sub.invoices.filter(kind='monthly',paid_at__isnull=True,period_start=sub.paid_through,review_required=False).first()
        if invoice and invoice.access_intervals.filter(start__lte=now,end__gt=now).exists():
            return {"state":"grace", "access_until":invoice.access_end.isoformat(), "slots":sub.slots}
    elif sub.trial_start and sub.trial_end and sub.trial_start <= now < sub.trial_end:
        limit = BillingPolicy.objects.values_list('trial_account_limit', flat=True).filter(pk=1).first()
        return {"state":"trial", "access_until":sub.trial_end.isoformat(), "slots":limit or BillingPolicy().trial_account_limit}
    return {"state":"expired", "access_until":None, "slots":sub.slots}


def subscription_revision(sub):
    """Optimistic version, including expired trials whose visible deadline is null."""
    last_audit=BillingAudit.objects.filter(subscription=sub).order_by("-pk").values_list("pk",flat=True).first()
    return f"{sub.paid_through}|{sub.trial_end}|{last_audit}"


@transaction.atomic
def decide_extension(actor, request_id, approve, reason, at=None):
    root_required(actor)
    item=ExtensionRequest.objects.select_for_update().get(pk=request_id)
    if item.status != "pending":
        return item
    sub=Subscription.objects.select_for_update().get(pk=item.subscription_id)
    if approve:
        if sub.paid_through:
            invoice=issue_invoice(sub.id,at=at)
            extend_paid_access(actor,invoice.id,item.days,reason,at=at)
        else:
            extend_trial(actor,sub.id,item.days,reason)
    item.status="approved" if approve else "declined"
    item.save(update_fields=["status"])
    BillingAudit.objects.create(actor=actor,subscription=sub,action="extension_decided",reason=reason,
                               after={"request_id":str(item.id),"status":item.status})
    return item
