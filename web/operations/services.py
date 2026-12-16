"""Durable orchestration contracts. This module has no broker/network imports."""
from datetime import timedelta
from uuid import UUID
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import CommandBatch, ExecutionCommand, AccountLease, CommandTransition


def _root(actor):
    if not actor.is_active or not actor.is_superuser:
        raise PermissionDenied("Root authorization required")


@transaction.atomic
def request_simulation(actor, request_id, action, reason, account=None):
    _root(actor)
    if action not in ("close_all", "reconcile") or not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 300:
        raise ValidationError("An allowed action and bounded reason are required")
    request_id = UUID(str(request_id))
    if action == "reconcile" and account is None:
        raise ValidationError("Reconciliation must identify one account")
    if action == "close_all" and account is not None:
        raise ValidationError("Close all is a global operation")
    scope = str(account.pk) if account else "all"
    # Serialize a runner's idempotency keys without touching live trading state.
    actor._meta.model.objects.select_for_update().get(pk=actor.pk)
    old = CommandBatch.objects.filter(actor=actor, request_id=request_id).first()
    if old:
        if not old.simulated or (old.action, old.scope, old.reason) != (action, scope, reason.strip()):
            raise ValidationError("Request identifier reused with a changed command")
        return old, False
    batch = CommandBatch.objects.create(actor=actor, request_id=request_id, action=action, scope=scope, reason=reason.strip())
    accounts = TradingAccount.objects.filter(pk=account.pk) if account else TradingAccount.objects.all()
    for target in accounts.order_by("pk"):
        command = ExecutionCommand.objects.create(batch=batch, account=target)
        CommandTransition.objects.create(command=command, state="queued", code="SIMULATION_QUEUED")
    return batch, True


@transaction.atomic
def acquire_lease(account, worker, *, at=None, seconds=30, purpose='runtime', close_command=None):
    now = at or timezone.now()
    if timezone.is_naive(now) or not 1 <= seconds <= 120:
        raise ValidationError("Lease needs an aware clock and bounded lifetime")
    worker = UUID(str(worker))
    TradingAccount.objects.select_for_update().get(pk=account.pk)
    from .deletion_check import require_not_deleting
    require_not_deleting(account.pk)
    lease = AccountLease.objects.filter(account=account).first()
    if lease and lease.expires_at > now:
        if lease.worker != worker or lease.purpose!=purpose or lease.close_command_id!=close_command:
            raise ValidationError("Account is already leased by another worker")
        lease.expires_at = now + timedelta(seconds=seconds)
        lease.save(update_fields=["expires_at"])
        return lease
    epoch = lease.epoch + 1 if lease else 1
    lease, _ = AccountLease.objects.update_or_create(account=account, defaults={"worker": worker, "epoch": epoch, "expires_at": now + timedelta(seconds=seconds), 'purpose':purpose, 'close_command_id':close_command, 'remote_status':None})
    # A process can die after a submission but before persisting its result. Its
    # successor must reconcile, never automatically replay the unknown submission.
    for command in ExecutionCommand.objects.select_for_update().filter(account=account, state="dispatching"):
        transition(command, "uncertain", "LEASE_EXPIRED_AFTER_DISPATCH")
    return lease


def transition(command, state, code):
    command.state, command.result_code = state, code
    command.save(update_fields=["state", "result_code", "updated_at"])
    CommandTransition.objects.create(command=command, state=state, code=code)


def checked_lease(account_id, worker, epoch, now, *, purpose='runtime', close_command=None):
    lease = AccountLease.objects.select_for_update().filter(account_id=account_id).first()
    if (not lease or str(lease.worker) != str(worker) or lease.epoch != epoch
        or lease.purpose!=purpose or lease.close_command_id!=close_command):
        raise ValidationError("Worker lease is stale or belongs to another account")
    if lease.expires_at <= now:
        # Only the exact current holder can distinguish expiry from a foreign lease.
        raise ValidationError("Worker lease is stale or belongs to another account", code="RUNTIME_LEASE_EXPIRED")
    return lease


@transaction.atomic
def begin_dispatch(command_id, worker, epoch, *, at=None):
    command = ExecutionCommand.objects.select_related("batch").get(pk=command_id)
    TradingAccount.objects.select_for_update().get(pk=command.account_id)
    checked_lease(command.account_id, worker, epoch, at or timezone.now())
    command = ExecutionCommand.objects.select_for_update().select_related("batch").get(pk=command_id)
    if command.state != "queued":
        return None
    # No adapter can use this path to execute a real account in this release.
    if not command.batch.simulated:
        raise ValidationError("Real execution bridge has not been implemented")
    if command.batch.action != "reconcile" and ExecutionCommand.objects.filter(account_id=command.account_id, state__in=["dispatching", "uncertain"]).exclude(pk=command.pk).exists():
        raise ValidationError("Account has an unresolved submission; reconcile it first")
    command.lease_epoch = epoch
    command.save(update_fields=["lease_epoch"])
    transition(command, "dispatching", "SIMULATION_DISPATCH_INTENT")
    return command


@transaction.atomic
def acknowledge(command_id, worker, epoch, state, code, *, at=None, snapshot=None):
    if (state, code) not in {
        ("acknowledged", "SIMULATION_FLAT_CONFIRMED"), ("acknowledged", "SIMULATION_SNAPSHOT_RECORDED"),
        ("failed", "SIMULATION_REJECTED_NO_SEND"), ("uncertain", "SIMULATION_ACK_UNKNOWN"),
        ("uncertain", "SIMULATION_NOT_FLAT"), ("uncertain", "SIMULATION_WORKER_EXCEPTION")}:
        raise ValidationError("Unknown acknowledgement contract")
    snapshot = snapshot or {}
    if state == "acknowledged":
        if set(snapshot) != {"positions", "pending"} or any(type(v) is not int or v < 0 for v in snapshot.values()):
            raise ValidationError("Acknowledgement needs a typed position/order count snapshot")
        if code == "SIMULATION_FLAT_CONFIRMED" and any(snapshot.values()):
            raise ValidationError("Flat acknowledgement cannot contain open exposure")
    command = ExecutionCommand.objects.get(pk=command_id)
    TradingAccount.objects.select_for_update().get(pk=command.account_id)
    checked_lease(command.account_id, worker, epoch, at or timezone.now())
    command = ExecutionCommand.objects.select_for_update().get(pk=command_id)
    if command.state == state and command.result_code == code and command.result_snapshot == snapshot:
        return command
    if command.state != "dispatching" or command.lease_epoch != epoch:
        raise ValidationError("No matching dispatch can accept this acknowledgement")
    command.result_snapshot = snapshot
    command.save(update_fields=["result_snapshot"])
    transition(command, state, code)
    return command


@transaction.atomic
def resolve_simulated_flat(command_id, worker, epoch, snapshot):
    """Resolve an uncertain fake close from fresh evidence, without resending it."""
    if snapshot != {"positions":0, "pending":0} or any(type(v) is not int for v in snapshot.values()):
        raise ValidationError("Fresh flat snapshot required; unresolved exposure remains blocked")
    command = ExecutionCommand.objects.select_related("batch").get(pk=command_id)
    TradingAccount.objects.select_for_update().get(pk=command.account_id)
    checked_lease(command.account_id, worker, epoch, timezone.now())
    command = ExecutionCommand.objects.select_for_update().select_related("batch").get(pk=command_id)
    if not command.batch.simulated or command.batch.action != "close_all" or command.state != "uncertain":
        raise ValidationError("Only uncertain simulated closes can use this evidence path")
    command.result_snapshot = snapshot
    command.save(update_fields=["result_snapshot"])
    transition(command, "acknowledged", "SIMULATION_RECONCILED_FLAT")
    return command
