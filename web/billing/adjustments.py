"""Explicit owner corrections preserve original receipts and never transfer money."""
from decimal import Decimal
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from .models import Subscription, Invoice, PaymentAdjustment, BillingAudit, ProfitReview, DailyProfit
from .services import root_required


@transaction.atomic
def record_refund(actor, invoice_id, *, amount, reference, reason, refunded_at, revoke_access=False):
    root_required(actor)
    sub_id=Invoice.objects.values_list('subscription_id',flat=True).get(pk=invoice_id)
    sub=Subscription.objects.select_for_update().get(pk=sub_id)
    invoice=Invoice.objects.select_for_update().get(pk=invoice_id)
    if invoice.test_settlement:
        raise ValidationError('A test settlement has no funds to refund.')
    if (not invoice.paid_at or not amount.is_finite() or amount<=0 or amount!=amount.quantize(Decimal('.01')) or
            not reference.strip() or len(reference)>120 or not reason.strip() or len(reason)>300 or
            timezone.is_naive(refunded_at) or refunded_at<invoice.paid_at or refunded_at>timezone.now()):
        raise ValidationError('Verify the external refund, amount, reference, reason and actual refund time.')
    prior=PaymentAdjustment.objects.filter(reference=reference).first()
    if prior:
        if (prior.invoice_id,prior.amount,prior.reason,prior.refunded_at,prior.revoke_access)!=(invoice.pk,amount,reason,refunded_at,revoke_access):
            raise ValidationError('That refund reference already has different details.')
        return prior
    total=invoice.adjustments.aggregate(total=Sum('amount'))['total'] or Decimal(0)
    if total+amount>invoice.amount:raise ValidationError('Refunds cannot exceed the verified invoice payment.')
    item=PaymentAdjustment.objects.create(invoice=invoice,actor=actor,amount=amount,reference=reference,
        reason=reason,refunded_at=refunded_at,revoke_access=revoke_access)
    if revoke_access:
        sub.payment_hold=True;sub.save(update_fields=['payment_hold'])
    BillingAudit.objects.create(actor=actor,subscription=sub,action='refund_recorded',reason=reason,
        after={'invoice':str(invoice.pk),'refund':item.pk,'amount':str(amount),'payment_hold':sub.payment_hold})
    return item


@transaction.atomic
def release_hold(actor, subscription_id, reason):
    root_required(actor)
    if not reason.strip() or len(reason)>300:raise ValidationError('Enter a reason for releasing the billing hold.')
    sub=Subscription.objects.select_for_update().get(pk=subscription_id)
    sub.payment_hold=False;sub.save(update_fields=['payment_hold'])
    BillingAudit.objects.create(actor=actor,subscription=sub,action='billing_hold_released',reason=reason)


@transaction.atomic
def accept_review(actor, review_id, reason):
    root_required(actor)
    if not reason.strip() or len(reason)>300:raise ValidationError('Explain this billing correction.')
    preview=ProfitReview.objects.select_related('day').get(pk=review_id)
    sub=Subscription.objects.select_for_update().get(pk=preview.day.subscription_id)
    review=ProfitReview.objects.select_for_update(of=('self',)).select_related('day__invoice').get(pk=review_id)
    if review.resolved_at:return review
    if review.proposed_amount is None:raise ValidationError('Broker evidence is still incomplete. Recheck after it is reconciled.')
    day=review.day;invoice=day.invoice
    old_amount=day.assessed_amount if day.assessed_amount is not None else (invoice.amount if invoice else Decimal(0))
    if invoice and invoice.paid_at:
        # Settled documents stay immutable. A higher bill is separately payable;
        # a lower bill requires evidence of the actual refund before resolution.
        if day.correction_invoices.filter(paid_at__isnull=True).exists():
            raise ValidationError('Settle the earlier correction invoice before accepting another correction.')
        if review.proposed_amount<old_amount:
            ids=[invoice.pk]+list(day.correction_invoices.values_list('pk',flat=True))
            paid=Invoice.objects.filter(pk__in=ids,paid_at__isnull=False).exclude(
                payment_reference__startswith='sandbox:').aggregate(total=Sum('amount'))['total'] or Decimal(0)
            refunds=PaymentAdjustment.objects.filter(invoice_id__in=ids).aggregate(total=Sum('amount'))['total'] or Decimal(0)
            if paid-refunds>review.proposed_amount:
                raise ValidationError('Record the verified refund for the difference before accepting this correction.')
        elif review.proposed_amount>old_amount:
            now=timezone.now()
            Invoice.objects.create(subscription=sub,correction_day=day,kind='profit_adjustment',period_start=now,period_end=now+timedelta(seconds=1),
                access_end=now,maximum_access_end=now,amount=review.proposed_amount-old_amount,currency=day.currency,due_at=now+timedelta(hours=6))
    elif invoice:
        if invoice.manual_payments.filter(voided_at__isnull=True).exists() or hasattr(invoice,'crypto_checkout'):
            raise ValidationError('This invoice already has receipts or a crypto checkout. Reconcile those payments before changing its amount.')
        invoice.amount=review.proposed_amount
        invoice.review_required=review.proposed_amount==0
        invoice.review_reason='Corrected statement: no payment is due.' if invoice.review_required else ''
        invoice.due_at=timezone.now()+timedelta(hours=6)
        invoice.save(update_fields=['amount','review_required','review_reason','due_at'])
    elif review.proposed_amount>0:
        from datetime import datetime,time,timezone as utc
        start=datetime.combine(day.day,time.min,tzinfo=utc.utc);end=start+timedelta(days=1)
        invoice=Invoice.objects.create(subscription=sub,kind='profit',period_start=start,period_end=end,
            access_end=end,maximum_access_end=end,amount=review.proposed_amount,currency=day.currency,due_at=timezone.now()+timedelta(hours=6))
        day.invoice=invoice
    day.net=review.proposed_net;day.evidence=review.evidence;day.assessed_amount=review.proposed_amount
    day.explanation='Statement corrected after administrator review; original receipts retained.'
    day.save()
    review.resolved_at=timezone.now();review.resolved_by=actor;review.resolution=reason;review.save()
    BillingAudit.objects.create(actor=actor,subscription=sub,action='profit_statement_corrected',reason=reason,
        before={'net':str(preview.day.net),'charge':str(old_amount)},after={'net':str(day.net),'charge':str(review.proposed_amount),'review':review.pk})
    return review
