"""Price a monthly upgrade from the settled invoice covering the quote instant."""
from datetime import timedelta, datetime
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from django.core.exceptions import ValidationError
from django.db.models import Sum

CENT = Decimal('0.01')


def money(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def days(interval):
    # Amounts use integer microseconds. Days here are only a display label.
    return format(Decimal(interval // timedelta(microseconds=1)) / Decimal(86400000000), '.6f').rstrip('0').rstrip('.') or '0'


def upgrade_terms(sub, target, slots, now):
    paid = sub.invoices.filter(kind__in=('monthly', 'package_change'), currency=target.currency,
        paid_at__lte=now, period_start__lte=now, service_end__gt=now, review_required=False,
        billed_package=sub.package).order_by('-period_start', '-paid_at').first()
    if not paid:
        # Old invoices with no billed package cannot establish the price of this plan.
        raise ValidationError('Billing must verify the payment for your current cycle before calculating unused credit.')
    previous = paid.upgrade_terms
    if previous:
        start = datetime.fromisoformat(previous['cycle_start'])
        basis = Decimal(previous['new_rate'])
    else:
        start = paid.period_start
        if paid.service_end != paid.period_end and paid.paid_at > start:
            resumed = paid.kind == 'monthly' and sub.invoices.exclude(pk=paid.pk).filter(
                paid_at__isnull=False, service_end=paid.period_start).exists()
            # A late renewal may already have consumed paid time during grace.
            start = paid.service_end - (paid.period_end - start) if resumed else paid.paid_at
        basis = paid.amount
    refunds = paid.adjustments.aggregate(total=Sum('amount'))['total'] or Decimal(0)
    if refunds and previous:
        raise ValidationError('Billing must reconcile the refunded upgrade before quoting another change.')
    basis -= refunds
    end = paid.service_end
    remaining = end - now
    cycle = end - start
    unit = timedelta(microseconds=1)
    ratio = Fraction(remaining // unit, cycle // unit)
    fraction = Decimal(ratio.numerator) / Decimal(ratio.denominator)
    credit = money(basis * fraction)
    rate = target.cost(slots, now)
    charge = money(rate * fraction)
    # Promotional upgrades can cost less than the remaining prepaid value. The
    # applied credit is capped at the new charge; no negative invoice or payout.
    if credit > charge and target.discount(slots, now):
        applied_credit = charge
    elif credit > charge:
        raise ValidationError('The credit exceeds the new charge. Billing must reconcile this change before issuing an invoice.')
    else:
        applied_credit = credit
    return dict(discount=target.discount(slots, now), source=str(paid.pk), source_amount=str(paid.amount), old_name=sub.package.name, old_slots=sub.slots,
        new_name=target.name, new_slots=slots, old_rate=str(basis), new_rate=str(rate),
        cycle_start=start.isoformat(), cycle_end=end.isoformat(), quoted_at=now.isoformat(),
        total_days=days(cycle), used_days=days(now-start), left_days=days(remaining),
        numerator=str(ratio.numerator), denominator=str(ratio.denominator),
        used_value=str(basis-credit), credit=str(applied_credit), unused_credit=str(credit), charge=str(charge), source_refunds=str(refunds),
        total=str(charge-applied_credit), prepaid_end=sub.paid_through.isoformat())


def check_upgrade_time(invoice, when):
    if invoice.upgrade_terms and not invoice.issued_at <= when < invoice.period_end:
        raise ValidationError('This upgrade quote is outside its billing period. Check any payment with billing before paying again.')
