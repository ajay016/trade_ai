"""Shared execution fence and durable schedule for central maintenance."""
from contextlib import contextmanager
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import F
from django.utils import timezone

from .maintenance import RENEWAL_AHEAD_HOURS, renewals
from .models import BackgroundJob, BillingAudit, BillingRun
from .job_groups import GROUPS, LABELS


def effective_backend(row, now):
    """A recent local poll leases only an unconfigured development job.

    Keep the stored scheduler untouched. An explicit owner choice takes
    precedence and the scheduled Windows pass resumes after a broker outage.
    """
    if (not settings.LOCAL_COMPOSE or row.backend != "legacy" or not row.polled_at
            or not now - timedelta(seconds=55) <= row.polled_at <= now):
        return row.backend
    if BillingAudit.objects.filter(action="background_job_control", after__operation="legacy",
                                   after__jobs__contains=[row.name]).exists():
        return "legacy"
    return "celery"


@contextmanager
def fence(name):
    # Session scope lets domain transactions commit independently. PostgreSQL
    # releases the fence when a worker dies, including during a cutover.
    key = [73418962, GROUPS[name][0]]
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s, %s)", key)
        acquired = cursor.fetchone()[0]
    try:
        yield acquired
    finally:
        if acquired:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_unlock(%s, %s)", key)


def perform(name, now, limit, ahead_hours):
    from . import jobs
    if name == "renewals":
        return renewals(at=now, limit=limit, ahead_hours=ahead_hours)
    if name == "statements":
        return jobs.statements(now, limit)
    if name == "changes":
        return jobs.changes(now, limit)
    if name == "billing_mail":
        from .notifications import deliver
        from accounts.customer_notices import deliver_batch
        result = deliver(limit=min(limit, 20))
        deliver_batch(limit=min(limit, 20))
        return result
    if name == "capacity":
        from operations.trial_release import sweep
        from operations.capacity import reconcile
        from operations.pending_setup import process_pending
        from trading.account_removal import process_deletions
        process_deletions(limit=min(limit, 10))
        sweep(now)
        reconcile(now)
        process_pending(limit=min(limit, 20), notifications=False)
    elif name == "capacity_mail":
        from operations.capacity_alerts import deliver
        from operations.pending_setup import process_pending
        process_pending(limit=min(limit, 20), setups=False)
        deliver(limit=min(limit, 20))
    elif name == "partners":
        from operations.models import WorkerHost
        from trading.partner_verification import retry_due_partner_check
        for host in WorkerHost.objects.filter(enabled=True, hostconnection__worker__active=True).iterator():
            retry_due_partner_check(host)
    return {}


def execute(name, backend, *, at=None, limit=100, ahead_hours=RENEWAL_AHEAD_HOURS):
    """All schedulers (including the Windows task) must enter this fence."""
    if backend == "celery":
        now = timezone.now()
        row, _ = BackgroundJob.objects.get_or_create(name=name)
        if not row.polled_at or row.polled_at < now - timedelta(seconds=20):
            BackgroundJob.objects.filter(pk=name).update(polled_at=now)
            row.polled_at = now
        # Most polls are idle. Recheck ownership and due time under the fence
        # before acting, including after a manual wake or backend change.
        if (row.due_at > now and row.requested_at is None) or effective_backend(row, now) != backend:
            return None
    with fence(name) as acquired:
        if not acquired:
            return None
        now = timezone.now()
        with transaction.atomic():
            row, _ = BackgroundJob.objects.select_for_update().get_or_create(name=name)
            if effective_backend(row, now) != backend:
                return None
            if backend == "celery" and row.due_at > now and row.requested_at is None:
                return None
            row.started_at = now
            row.requested_at = None
            # If the process dies the next poll can reclaim this pass.
            row.due_at = now
            row.save(update_fields=["started_at", "requested_at", "due_at"])
        try:
            result = perform(name, at or now, limit, ahead_hours)
        except Exception as exc:
            failed(row, type(exc).__name__)
            raise
        if result.get("errors"):
            failed(row, "Items require review", result)
        else:
            finished = timezone.now()
            BackgroundJob.objects.filter(pk=name).update(
                succeeded_at=finished, due_at=finished + timedelta(minutes=1),
                failures=0, issue="", summary=result,
            )
        if backend == "celery" and name == "statements":
            BillingRun.objects.create(started_at=now, finished_at=timezone.now(), summary=result)
        return result


def failed(row, issue, summary=None):
    delay = min(300, 5 * 2 ** min(row.failures, 6))
    BackgroundJob.objects.filter(pk=row.pk).update(
        due_at=timezone.now() + timedelta(seconds=delay), failures=F("failures") + 1,
        issue=issue, summary=summary or {},
    )


def request_work(name):
    """Coalesce events in PostgreSQL. A broker outage cannot lose the wakeup."""
    rows = BackgroundJob.objects.filter(pk=name)
    if settings.LOCAL_COMPOSE:
        row = rows.first()
        if not row or effective_backend(row, timezone.now()) != "celery":
            return False
        rows = rows.filter(backend=row.backend)
    else:
        rows = rows.filter(backend="celery")
    if rows.filter(requested_at__isnull=True).update(requested_at=timezone.now()):
        return True
    return rows.exists()


def capacity_changed():
    from operations.capacity import reconcile
    if not request_work("capacity"):
        transaction.on_commit(reconcile, robust=True)


def run_now(actor):
    from .jobs import tick
    from .services import root_required
    root_required(actor)
    with transaction.atomic():
        queued = [name for name in GROUPS if request_work(name)]
        BillingAudit.objects.create(actor=actor, action="background_run_now",
            reason="Owner requested a maintenance pass", after={"queued": queued})
    return {**tick(), "queued": queued}


@transaction.atomic
def control(actor, action, name):
    from .services import root_required
    root_required(actor)
    names = list(GROUPS) if name == "all" else [name]
    if action not in ("celery", "legacy", "retry") or any(item not in GROUPS for item in names):
        raise ValidationError("Choose a listed job and action.")
    for item in names:
        # Transaction locks share the namespace with the session fence. An
        # all-group switch either obtains every fence or rolls back completely.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_xact_lock(%s, %s)", [73418962, GROUPS[item][0]])
            if not cursor.fetchone()[0]:
                raise ValidationError("A job is running. Retry after it finishes.")
        row, _ = BackgroundJob.objects.select_for_update().get_or_create(name=item)
        if action == "retry" and effective_backend(row, timezone.now()) != "celery":
            raise ValidationError("Select a job managed by Celery.")
        if action != "retry":
            row.backend = action
        row.requested_at = timezone.now()
        row.due_at = row.requested_at
        row.save(update_fields=["backend", "requested_at", "due_at"])
    BillingAudit.objects.create(actor=actor, action="background_job_control",
        reason="Owner changed background processing", after={"jobs": names, "operation": action})
    return {"jobs": names, "operation": action}


def status():
    rows = BackgroundJob.objects.in_bulk()
    result = []
    for name in GROUPS:
        row = rows.get(name) or BackgroundJob(name=name, due_at=None)
        row.backend = effective_backend(row, timezone.now())
        row.queue = GROUPS[name][1]
        row.label = LABELS[name]
        result.append(row)
    return result
