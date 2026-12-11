"""Commit the send claim before calling SMTP or Telegram."""
from datetime import timedelta
from smtplib import SMTPResponseException, SMTPRecipientsRefused
from socket import gaierror
from urllib.error import HTTPError, URLError

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import CapacityDelivery, PendingAccountSetup, TrialNotification


MODELS = {"capacity": CapacityDelivery, "trial": TrialNotification, "setup": PendingAccountSetup}
REVIEW_AFTER = timedelta(minutes=5)


def ambiguous(exc):
    reason = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(exc, HTTPError):
        return exc.code == 408 or exc.code >= 500
    if isinstance(exc, (ValueError, SMTPResponseException, SMTPRecipientsRefused)):
        return False
    return isinstance(exc, OSError) and not isinstance(reason, (ConnectionRefusedError, gaierror))


def process_outbox(rows, send, limit):
    """A worker killed after provider acceptance leaves a reviewable claim."""
    for _ in range(limit):
        now = timezone.now()
        with transaction.atomic():
            row = rows.select_for_update(skip_locked=True, of=("self",)).filter(
                sent_at=None, delivery_started_at=None, retry_at__lte=now
            ).order_by("retry_at", "pk").first()
            if row is None:
                return
            row.attempts += 1
            row.delivery_started_at = now
            row.save(update_fields=["attempts", "delivery_started_at"])
        claim = rows.model.objects.filter(pk=row.pk, delivery_started_at=now)
        try:
            outcome = send(row)
        except (OSError, ValueError) as exc:
            if ambiguous(exc):
                claim.update(issue="Delivery unconfirmed. Review before retrying.")
            else:
                delay = min(60, 2 ** min(row.attempts - 1, 6))
                claim.update(issue="Delivery deferred. Retry scheduled.", delivery_started_at=None,
                             retry_at=now + timedelta(minutes=delay))
        else:
            if outcome is False:
                claim.delete()
            else:
                claim.update(sent_at=timezone.now(), issue=outcome or "", delivery_started_at=None,
                             destination=row.destination)


def review_rows(kind):
    delivery = "completed_email_at" if kind == "setup" else "sent_at"
    return MODELS[kind].objects.filter(**{delivery: None},
        delivery_started_at__lt=timezone.now() - REVIEW_AFTER).order_by("delivery_started_at", "pk")


@transaction.atomic
def retry_delivery(actor, kind, identifier):
    from billing.background import request_work
    from billing.models import BillingAudit
    from billing.services import root_required
    root_required(actor)
    if kind not in MODELS or not review_rows(kind).filter(pk=identifier).update(
            delivery_started_at=None, retry_at=timezone.now()):
        raise ValidationError("Select an interrupted delivery awaiting review.")
    BillingAudit.objects.create(actor=actor, action="notification_retry", reason="Owner reviewed delivery",
                               after={"kind": kind, "record": str(identifier)})
    request_work("capacity_mail")
