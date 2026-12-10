"""Manual receipt evidence. Customer claims are never payment confirmations."""
import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentRoute(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    label=models.CharField(max_length=80)
    method=models.CharField(max_length=16,choices=[("wallet","USDT wallet"),("binance_pay","Binance Pay")])
    network=models.CharField(max_length=20,blank=True)
    destination=models.CharField(max_length=256)
    qr_payload=models.CharField(max_length=2048,blank=True)
    active=models.BooleanField(default=True)
    created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)

    def save(self,*args,**kwargs):
        if not self._state.adding:
            old=type(self).objects.get(pk=self.pk)
            if any(getattr(old,k)!=getattr(self,k) for k in ("label","method","network","destination","qr_payload","created_by_id")):
                raise ValidationError("Receiving instructions are immutable; publish a new route.")
        super().save(*args,**kwargs)


class PaymentQuote(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    invoice=models.ForeignKey("billing.Invoice",on_delete=models.PROTECT,related_name="payment_quotes")
    route=models.ForeignKey(PaymentRoute,on_delete=models.PROTECT)
    amount_usdt=models.DecimalField(max_digits=18,decimal_places=8)
    # Historical quotes were issued for the full face value.
    quoted_balance=models.DecimalField(max_digits=12,decimal_places=2,null=True,editable=False)
    expires_at=models.DateTimeField()
    active=models.BooleanField(default=True)
    created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints=[models.UniqueConstraint(fields=["invoice","route"],condition=Q(active=True),name="one_active_invoice_route_quote"),
                     models.CheckConstraint(condition=Q(amount_usdt__gt=0),name="payment_quote_positive")]

    def save(self,*args,**kwargs):
        if not self._state.adding:
            old=type(self).objects.get(pk=self.pk)
            if any(getattr(old,k)!=getattr(self,k) for k in ("invoice_id","route_id","amount_usdt","quoted_balance","expires_at","created_by_id")):
                raise ValidationError("Quote terms are immutable; publish a replacement.")
        super().save(*args,**kwargs)


class PaymentClaim(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    quote=models.ForeignKey(PaymentQuote,on_delete=models.PROTECT,related_name="claims")
    reference=models.CharField(max_length=160)
    status=models.CharField(max_length=12,default="pending",choices=[("pending","Pending"),("approved","Approved"),("rejected","Rejected")])
    submitted_at=models.DateTimeField(auto_now_add=True)
    reviewed_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True)
    reviewed_at=models.DateTimeField(null=True)
    reason=models.CharField(max_length=300,blank=True)
    verified_reference=models.CharField(max_length=160,blank=True)
    # A unique credited receipt may settle only one invoice, even across routes.
    receipt_key=models.CharField(max_length=64,unique=True,null=True,blank=True)
    received_at=models.DateTimeField(null=True)
    received_amount_usdt=models.DecimalField(max_digits=18,decimal_places=8,null=True)
    decision_digest=models.CharField(max_length=64,blank=True)

    class Meta:
        constraints=[models.UniqueConstraint(fields=["quote"],condition=Q(status="pending"),name="one_pending_claim_per_quote"),
                     models.CheckConstraint(condition=~Q(status="approved") | (Q(receipt_key__isnull=False)&Q(received_at__isnull=False)&Q(reviewed_by__isnull=False)&Q(received_amount_usdt__gt=0)),name="approved_claim_requires_receipt")]
