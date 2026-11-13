"""Durable checkout attempts and verified receipt evidence, separate from access."""
import uuid
from django.db import models


class CryptoCheckout(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.OneToOneField('billing.Invoice', on_delete=models.PROTECT, related_name='crypto_checkout')
    environment = models.CharField(max_length=12)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=4)
    provider_invoice_id = models.CharField(max_length=80, unique=True, null=True)
    url = models.URLField(max_length=500, blank=True)
    state = models.CharField(max_length=20, default='creating')
    explanation = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    checked_at = models.DateTimeField(null=True)


class CryptoPayment(models.Model):
    checkout = models.ForeignKey(CryptoCheckout, on_delete=models.PROTECT, related_name='payments')
    payment_id = models.CharField(max_length=80, unique=True)
    provider_status = models.CharField(max_length=30)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    credited = models.BooleanField(default=False)
    verified_at = models.DateTimeField()
    # Store only the fields needed to audit a receipt, never a merchant secret.
    evidence = models.JSONField(default=dict)


class CryptoEvent(models.Model):
    digest = models.CharField(max_length=64, unique=True)
    checkout = models.ForeignKey(CryptoCheckout, on_delete=models.PROTECT)
    payment = models.ForeignKey(CryptoPayment, on_delete=models.PROTECT)
    received_at = models.DateTimeField(auto_now_add=True)
