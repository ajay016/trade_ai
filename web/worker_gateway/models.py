import uuid
from django.db import models


class Worker(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    label=models.CharField(max_length=80)
    active=models.BooleanField(default=True)
    accounts=models.ManyToManyField('trading.TradingAccount')
    streams=models.ManyToManyField('operations.SignalStream',blank=True)


class Credential(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    worker=models.ForeignKey(Worker,on_delete=models.PROTECT)
    encrypted_secret=models.TextField()
    scopes=models.JSONField(default=list)
    active=models.BooleanField(default=True)
    expires_at=models.DateTimeField()
    created_at=models.DateTimeField(auto_now_add=True)
    window_started=models.DateTimeField(null=True)
    requests=models.PositiveIntegerField(default=0)
    replaces=models.OneToOneField('self',null=True,blank=True,on_delete=models.SET_NULL,related_name='successor')
    handover_at=models.DateTimeField(null=True,blank=True)


class Nonce(models.Model):
    credential=models.ForeignKey(Credential,on_delete=models.PROTECT)
    value=models.CharField(max_length=64)
    expires_at=models.DateTimeField(db_index=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['credential','value'],name='worker_nonce_once')]


class RequestBudget(models.Model):
    """Separate authenticated control, receipt and send-grant traffic budgets."""
    credential=models.ForeignKey(Credential,on_delete=models.CASCADE)
    scope=models.CharField(max_length=32)
    window_started=models.DateTimeField()
    requests=models.PositiveIntegerField(default=0)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['credential','scope'],name='worker_request_budget_scope')]


class SecurityEvent(models.Model):
    credential=models.ForeignKey(Credential,null=True,on_delete=models.PROTECT)
    code=models.CharField(max_length=40)
    recorded_at=models.DateTimeField(auto_now_add=True)
    # No request bodies, signatures, shared secrets or broker identifiers here.
