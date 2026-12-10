"""Durable checkout attempts and verified receipt evidence, separate from access."""
import uuid
from django.db import models


class CryptoCheckout(models.Model):
    provider = models.CharField(max_length=32, default="nowpayments", editable=False)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.OneToOneField('billing.Invoice', on_delete=models.PROTECT, related_name='crypto_checkout')
    environment = models.CharField(max_length=12)
    tester_grant = models.ForeignKey('billing.CustomerAccessGrant', null=True, editable=False, on_delete=models.PROTECT)
    pay_currency = models.CharField(max_length=24, blank=True, default='')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=4)
    provider_invoice_id = models.CharField(max_length=80, null=True)
    url = models.URLField(max_length=500, blank=True)
    state = models.CharField(max_length=20, default='creating')
    explanation = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    checked_at = models.DateTimeField(null=True)


    class Meta:
        constraints = [models.UniqueConstraint(fields=['provider','environment','provider_invoice_id'],name='crypto_provider_invoice_once')]


class CryptoPayment(models.Model):
    IN_FLIGHT = ('confirming', 'confirmed', 'sending', 'partially_paid')

    provider = models.CharField(max_length=32, default="nowpayments", editable=False)
    environment = models.CharField(max_length=12, editable=False)
    checkout = models.ForeignKey(CryptoCheckout, on_delete=models.PROTECT, related_name='payments')
    payment_id = models.CharField(max_length=80)
    provider_status = models.CharField(max_length=30)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    credited = models.BooleanField(default=False)
    verified_at = models.DateTimeField()
    # Store only the fields needed to audit a receipt, never a merchant secret.
    evidence = models.JSONField(default=dict)


    class Meta:
        constraints = [models.UniqueConstraint(fields=['provider','environment','payment_id'],name='crypto_provider_payment_once')]


class CryptoEvent(models.Model):
    provider = models.CharField(max_length=32, default="nowpayments", editable=False)
    environment = models.CharField(max_length=12, editable=False)
    digest = models.CharField(max_length=64)
    checkout = models.ForeignKey(CryptoCheckout, on_delete=models.PROTECT)
    payment = models.ForeignKey(CryptoPayment, on_delete=models.PROTECT)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['provider','environment','digest'],name='crypto_provider_event_once')]
