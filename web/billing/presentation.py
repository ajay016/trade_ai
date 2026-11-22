"""Read-only billing projections shared by cards, navigation and invoices."""
from decimal import Decimal
from datetime import timedelta
from django.db.models import DecimalField, F, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce, Greatest
from django.utils import timezone
from .models import Invoice, ManualPayment, Subscription, CryptoPayment
from .services import entitlement, owner_plan_exempt


def invoice_rows(query):
    # Separate aggregates prevent multiple manual/provider receipts multiplying
    # one another through a joined query. Unverified receipts grant no credit.
    paid = ManualPayment.objects.filter(invoice_id=OuterRef('pk'),voided_at__isnull=True).values('invoice_id').annotate(total=Sum('amount')).values('total')
    crypto = CryptoPayment.objects.filter(checkout__invoice_id=OuterRef('pk'),credited=True).values('checkout__invoice_id').annotate(total=Sum('amount')).values('total')
    money=DecimalField(max_digits=20,decimal_places=2)
    return query.annotate(remaining=Greatest(F('amount')-Coalesce(Subquery(paid,output_field=money),Value(Decimal(0)))-Coalesce(Subquery(crypto,output_field=money),Value(Decimal(0))),
                                            Value(Decimal(0)),output_field=money),
                          deadline=Coalesce('due_at','access_end'))


def invoice_state(invoice, *, at=None):
    now=at or timezone.now()
    if invoice.review_required:return 'review','Under review'
    if invoice.paid_at:return 'paid','Paid'
    deadline=invoice.due_at or invoice.access_end
    if deadline<=now:return 'overdue','Overdue'
    remaining=getattr(invoice,'remaining',invoice.amount)
    if remaining<invoice.amount:return 'partial','Partially paid'
    return 'due','Awaiting payment'


def billing_summary(owner, *, viewer=None, at=None):
    """No GET creates invoices, confirms a payment or changes account intent."""
    now=at or timezone.now()
    admin=bool(viewer and viewer.is_superuser)
    url=f'/users/{owner.public_id}/billing/' if admin and viewer.pk!=owner.pk else '/billing/'
    result=dict(visible=False,blocked=False,title='',message='',tone='neutral',url=url,pay_url=url,
                action='View billing',outstanding=[],invoice_count=0,account_count=0,deadline=None,subscription=None,can_prepare_renewal=False)
    if owner_plan_exempt(owner):return result
    sub=Subscription.objects.select_related('package').filter(owner=owner).first()
    result['subscription']=sub
    if not sub:
        result.update(visible=True,title='Choose your subscription',message='Start a trial or choose a paid package to activate trading.',
                      action='Choose a package',pay_url='/subscribe/' if not admin else url)
        return result
    result['show_offers'] = bool(sub.trial_start and not sub.paid_through and not sub.profit_started_at)
    access=entitlement(sub,now)
    blocked=access['state'] not in ('paid','trial','grace')
    pending=invoice_rows(Invoice.objects.filter(subscription=sub,paid_at__isnull=True,review_required=False))
    first=pending.order_by('deadline','period_start','pk').first()
    result.update(blocked=blocked,invoice_count=pending.count(),
                  outstanding=list(pending.values('currency').annotate(amount=Sum('remaining')).order_by('currency')),
                  deadline=first.deadline if first else access['access_until'])
    monthly_window = bool(sub.package.billing_type == 'monthly' and sub.paid_through
                          and sub.paid_through <= now + timedelta(hours=24))
    result['can_prepare_renewal'] = (monthly_window and not sub.cancelled_at and not sub.payment_hold
                                     and not sub.invoices.filter(paid_at__isnull=True).exists())
    result['show_monthly_choices'] = monthly_window and not admin
    from trading.models import TradingAccount
    result['account_count']=TradingAccount.objects.filter(owner=owner).count()
    if first:result.update(pay_url=f'/billing/invoices/{first.pk}/',action='Review bill' if admin else 'Pay now')
    if sub.payment_hold:
        title='Payment needs review';message='New trading is paused across your accounts while the payment record is reviewed.'
    elif blocked and sub.cancelled_at:
        title='Subscription cancelled';message='New trading is inactive. Settle any remaining bills and choose a package to return.'
    elif blocked and sub.package.billing_type=='profit_share' and sub.profit_started_at and first:
        title='Daily profit payment overdue';message='New trading is paused across all your accounts until every overdue daily bill is paid.'
    elif blocked and sub.paid_through:
        title='Monthly subscription expired';message='New trading is paused across all your accounts. Pay the renewal bill to restore subscription access.'
    elif blocked and sub.trial_end and not sub.profit_started_at:
        title='Trial expired';message='Your trial has ended. Continue with a paid package or ask the administrator for an extension.'
    elif blocked:
        title='Payment required';message='Confirm the package payment before activating trading on your accounts.'
    elif access['state']=='grace':
        title='Renewal due · Grace period';message='Your accounts still have access during the granted extension. Pay before its deadline to avoid suspension.'
    elif first:
        title='Daily profit bill ready' if first.kind in ('profit','profit_adjustment') else 'Your payment bill is ready'
        message='Review the amount and deadline below. Your current trading access has not been paused for this bill.'
    elif monthly_window and sub.cancelled_at:
        title='Monthly renewal cancelled'
        message='Access continues through the paid end date. Choose a package to subscribe again.'
        result['deadline'] = sub.paid_through
    elif monthly_window:
        title='Monthly subscription ending soon'
        message='Renew your current package or choose another one before your paid period ends.'
        result['deadline'] = sub.paid_through
    else:
        title='Subscription active';message='No outstanding payment is blocking new trading.'
    result.update(visible=blocked or first is not None or monthly_window or access['state']=='grace',title=title,message=message,
                  tone='danger' if blocked else 'warning' if first or monthly_window else 'success')
    if sub.payment_hold:result.update(action='Review billing',pay_url=url)
    return result
