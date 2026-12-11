"""Bounded billing email outbox. Ambiguous SMTP results require explicit review."""
from datetime import timedelta
from urllib.parse import urlsplit
from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models import Exists,OuterRef
from django.utils import timezone
from .models import Invoice,BillingNotice,BillingAudit
from .services import root_required


def deliver(limit=20):
    if not settings.BILLING_EMAIL_ENABLED:return {'emails_sent':0,'email_review':0,'email_enabled':False}
    origin=urlsplit(settings.PUBLIC_WEB_URL)
    if origin.scheme not in ('http','https') or not origin.netloc or origin.username or origin.password or origin.query or origin.fragment or origin.path not in ('','/'):
        return {'emails_sent':0,'email_review':1,'email_enabled':True}
    now=timezone.now()
    BillingNotice.objects.filter(state='sending',attempted_at__lt=now-timedelta(minutes=5)).update(
        state='uncertain',detail='Email delivery was interrupted. Review before explicitly sending again.')
    for kind in ('due','paid'):
        matching=BillingNotice.objects.filter(invoice_id=OuterRef('pk'),kind=kind)
        invoices=Invoice.objects.filter(review_required=False,amount__gt=0,paid_at__isnull=kind=='due').annotate(notified=Exists(matching)).filter(notified=False).order_by('period_start')[:limit]
        for invoice in invoices:BillingNotice.objects.get_or_create(invoice=invoice,kind=kind)
    sent=review=0
    for notice_id in list(BillingNotice.objects.filter(state='pending').order_by('pk').values_list('pk',flat=True)[:limit]):
        with transaction.atomic():
            item=BillingNotice.objects.select_for_update(skip_locked=True).filter(pk=notice_id,state='pending').first()
            if item is None:continue
            invoice=Invoice.objects.select_related('subscription__owner').get(pk=item.invoice_id)
            if invoice.review_required or (item.kind=='due' and invoice.paid_at):
                item.state='skipped';item.detail='The invoice no longer requires this notification.';item.save();continue
            if not invoice.subscription.owner.email_verified_at or not invoice.subscription.owner.is_active:
                item.state='skipped';item.detail='The customer email is not verified or the customer is inactive.';item.save();continue
            item.state='sending';item.attempted_at=now;item.save()
        title='Payment confirmed' if item.kind=='paid' else 'Payment invoice available'
        body=f"{invoice.get_kind_display()}: {invoice.currency} {invoice.amount:.2f}.\n"
        if item.kind=='due' and invoice.due_at:body+=f"Payment deadline: {invoice.due_at.isoformat()} (UTC).\n"
        body+='View your private billing page: '+settings.PUBLIC_WEB_URL.rstrip('/')+'/billing/\n'
        body+='Existing positions remain managed. Billing notifications never change your lot or risk settings.'
        try:
            message=EmailMessage('TradeHum — '+title,body,settings.DEFAULT_FROM_EMAIL,[invoice.subscription.owner.email],
                headers={'Message-ID':f'<billing-{item.pk}-{item.kind}@{origin.hostname}>'})
            if message.send(fail_silently=False)!=1:raise RuntimeError('Delivery not confirmed')
            BillingNotice.objects.filter(pk=item.pk).update(state='sent',sent_at=timezone.now(),detail='Email delivery accepted by the mail server.')
            sent+=1
        except Exception:
            BillingNotice.objects.filter(pk=item.pk).update(state='uncertain',detail='Email delivery was not confirmed. Check the sender before explicitly sending again.')
            review+=1
    return {'emails_sent':sent,'email_review':review,'email_enabled':True}


@transaction.atomic
def resend(actor,notice_id):
    root_required(actor)
    item=BillingNotice.objects.select_for_update().get(pk=notice_id)
    if item.state=='sending':
        from django.core.exceptions import ValidationError
        raise ValidationError('An email attempt is still in progress. Wait before requesting another.')
    item.state='pending';item.detail='Administrator requested another delivery attempt.';item.save()
    from .background import request_work
    request_work('billing_mail')
    BillingAudit.objects.create(actor=actor,subscription=item.invoice.subscription,action='billing_email_retry',
        reason='Owner explicitly requested redelivery',after={'notice':item.pk})
