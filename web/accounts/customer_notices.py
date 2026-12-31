"""Private service announcements. One owner decision, one durable row per recipient."""
from datetime import timedelta
from email.policy import default as default_policy
from functools import cache, cached_property
from hashlib import sha256
from smtplib import SMTPRecipientsRefused, SMTPResponseException
from time import monotonic
from uuid import UUID, uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives, mailers
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from billing.background import request_work
from team.services import require_owner
from .models import CustomerNotice, NoticeDelivery, User
from .notice_text import render_delta

State = NoticeDelivery.State


def audience():
    return User.objects.filter(is_active=True, is_superuser=False, is_staff=False,
                               email_verified_at__isnull=False, signup_pending=False).exclude(email="")


def address_tag(recipient, email):
    return sha256(f"{recipient}:{email}".encode()).hexdigest()


def content(subject, body, rich_body=None):
    if rich_body is not None:
        body = render_delta(rich_body)[0]
    if not subject.strip() or len(subject) > 140 or any(ord(c) < 32 for c in subject):
        raise ValidationError("Use a one-line subject of up to 140 characters.")
    if rich_body is None:
        body = body.replace("\r\n", "\n").strip()
    if not body or len(body) > 5000 or "\x00" in body:
        raise ValidationError("Enter a message of up to 5,000 characters.")
    return subject.strip(), body


@transaction.atomic
def queue(actor, reference, subject, body, expected_count, *, rich_body=None):
    require_owner(actor)
    subject, body = content(subject, body, rich_body)
    if not settings.BILLING_EMAIL_ENABLED:
        raise ValidationError("Customer email is disabled. Check billing email settings.")
    notice, created = CustomerNotice.objects.get_or_create(
        pk=UUID(str(reference)), defaults=dict(author=actor, subject=subject, body=body, rich_body=rich_body))
    if not created:
        if (notice.author_id, notice.subject, notice.body, notice.rich_body) != (actor.pk, subject, body, rich_body):
            raise ValidationError("This send reference was used for a different message.")
        return notice
    # One database cursor snapshots the list. No mailing list or content goes to the broker.
    batch, total = [], 0
    for recipient, email in audience().order_by("pk").values_list("public_id", "email").iterator(chunk_size=500):
        batch.append(NoticeDelivery(notice=notice, recipient=recipient, due_at=notice.created_at,
                                    address_tag=address_tag(recipient, email)))
        total += 1
        if len(batch) == 500:
            NoticeDelivery.objects.bulk_create(batch)
            batch.clear()
    if batch:
        NoticeDelivery.objects.bulk_create(batch)
    if not total or total != expected_count:
        raise ValidationError("The audience changed or is empty. Review the recipient count again.")
    request_work("billing_mail")
    return notice


@cache
def _logo_png():
    return (settings.BASE_DIR / "portal/static/portal/public/tradehum-email-logo.png").read_bytes()


class CustomerNoticeEmail(EmailMultiAlternatives):
    @cached_property
    def logo_id(self):
        return f"tradehum-logo-{uuid4().hex}@tradehum.com"

    def message(self, *, policy=default_policy):
        message = super().message(policy=policy)
        # Group the embedded logo with the HTML alternative only. Plain-text readers
        # still get the original message and no remote image request is needed.
        message.get_body(preferencelist=("html",)).add_related(
            _logo_png(), maintype="image", subtype="png", disposition="inline", cid=f"<{self.logo_id}>"
        )
        return message


def build_email(row, address):
    message = CustomerNoticeEmail(
        row.notice.subject, row.notice.body + "\n\nTradeHum\nService update for your TradeHum account.",
        settings.DEFAULT_FROM_EMAIL, [address],
        headers={"Message-ID": f"<notice-{row.notice_id}-{row.pk}@tradehum.com>"},
    )
    message.attach_alternative(render_to_string("accounts/customer_notice_email.html",
                                               {"notice": row.notice, "logo_id": message.logo_id}), "text/html")
    return message


def deliver_batch(limit=20):
    if not settings.BILLING_EMAIL_ENABLED or limit < 1:
        return
    now = timezone.now()
    deliveries = NoticeDelivery.objects
    # A process can die between SMTP acceptance and committing the result.
    # Never silently replay a message that might have reached a customer.
    deliveries.filter(state=State.SENDING, attempted_at__lt=now-timedelta(minutes=5)).update(state=State.UNCERTAIN)
    due = deliveries.filter(state=State.PENDING, due_at__lte=now).order_by("due_at", "pk")
    ids = list(due.values_list("pk", flat=True)[:min(20, limit)])
    if not ids:
        return
    with mailers.default as connection:
        deadline = monotonic() + 4
        for pk in ids:
            with transaction.atomic():
                row = deliveries.select_for_update(skip_locked=True, of=("self",)).select_related(
                    "notice").filter(pk=pk, state=State.PENDING, due_at__lte=now).first()
                if not row:
                    continue
                address = audience().filter(public_id=row.recipient).values_list("email", flat=True).first()
                if not address or address_tag(row.recipient, address) != row.address_tag:
                    deliveries.filter(pk=pk).update(state=State.SKIPPED)
                    continue
                row.attempts += 1
                deliveries.filter(pk=pk).update(state=State.SENDING, attempted_at=timezone.now(), attempts=row.attempts)
            try:
                accepted = connection.send_messages([build_email(row, address)]) == 1
            except (SMTPRecipientsRefused, SMTPResponseException) as exc:
                code = (exc.recipients.get(address, (0,))[0] if isinstance(exc, SMTPRecipientsRefused)
                        else exc.smtp_code)
                retry = 400 <= code < 500 and row.attempts < 3
                deliveries.filter(pk=pk).update(state=State.PENDING if retry else State.FAILED,
                                               due_at=timezone.now()+timedelta(minutes=row.attempts**2))
                if retry:
                    break
            except Exception:
                deliveries.filter(pk=pk).update(state=State.UNCERTAIN)
                break
            else:
                deliveries.filter(pk=pk).update(state=State.SENT if accepted else State.UNCERTAIN,
                                               accepted_at=timezone.now() if accepted else None)
            if monotonic() >= deadline:
                break
    if due.exists():
        request_work("billing_mail")
