import uuid
from django.conf import settings
from django.db import models


class PlatformControl(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    entries_blocked = models.BooleanField(default=True)
    stop_epoch = models.PositiveBigIntegerField(default=0)


class CommandBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_id = models.UUIDField()
    action = models.CharField(max_length=16, choices=[("close_all", "Close all"), ("reconcile", "Reconcile")])
    scope = models.CharField(max_length=36)
    reason = models.CharField(max_length=300)
    simulated = models.BooleanField(default=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["actor", "request_id"], name="ops_owner_request_once")]


class AccountLease(models.Model):
    account = models.OneToOneField("trading.TradingAccount", primary_key=True, on_delete=models.PROTECT)
    worker = models.UUIDField()
    epoch = models.PositiveBigIntegerField(default=1)
    expires_at = models.DateTimeField()


class ExecutionCommand(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(CommandBatch, on_delete=models.PROTECT, related_name="commands")
    account = models.ForeignKey("trading.TradingAccount", on_delete=models.PROTECT)
    state = models.CharField(max_length=16, default="queued", choices=[(v, v) for v in (
        "queued", "dispatching", "acknowledged", "failed", "uncertain")])
    lease_epoch = models.PositiveBigIntegerField(null=True)
    result_code = models.CharField(max_length=40, blank=True)
    result_snapshot = models.JSONField(default=dict, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["batch", "account"], name="ops_batch_account_once")]


class CommandTransition(models.Model):
    command = models.ForeignKey(ExecutionCommand, on_delete=models.PROTECT, related_name="transitions")
    state = models.CharField(max_length=16)
    code = models.CharField(max_length=40)
    recorded_at = models.DateTimeField(auto_now_add=True)
