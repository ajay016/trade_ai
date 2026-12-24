"""Database outbox for sign-up, resend and password-reset links.

No email addresses, tokens or account identifiers go through RabbitMQ. A fresh
worker heartbeat lets standalone installations keep using direct delivery.
"""
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import AuthenticationAudit, IdentityDelivery, IdentityMailer

LEASE = timedelta(seconds=30)
MAX_AGE = timedelta(minutes=5)


def _config():
    from .identity import mail_ready
    options = settings.MAILERS["default"].get("OPTIONS", {})
    values = (mail_ready(), settings.DEFAULT_FROM_EMAIL, options.get("host"), options.get("port"),
              options.get("use_tls"), options.get("username"), settings.PASSWORD_RESET_TIMEOUT)
    return salted_hmac("tradehum.identity.mailer", repr(values), algorithm="sha256").hexdigest()


def _signature(user, purpose):
    values = (user.public_id, user.email, user.password, user.email_verified_at,
              user.signup_pending, user.is_active, user.last_login, purpose)
    return salted_hmac("tradehum.identity.request", repr(values), algorithm="sha256").hexdigest()


def queue_if_ready(user, purpose):
    """Enqueue alongside registration if a matching mailer is active."""
    now = timezone.now()
    if not IdentityMailer.objects.filter(pk=1, checked_at__range=(now-LEASE, now), signature=_config()).exists():
        return False
    IdentityDelivery.objects.create(user=user, purpose=purpose, signature=_signature(user, purpose))
    return True


@transaction.atomic
def _deliver_one():
    from .identity import send_identity
    # Hold only the delivery row during SMTP. A crashed consumer leaves work
    # recoverable and other consumers can process unrelated requests.
    item = (IdentityDelivery.objects.select_for_update(skip_locked=True, of=("self",))
            .select_related("user").order_by("created_at", "pk").first())
    if item is None:
        return False
    user, purpose = item.user, item.purpose
    if (purpose in ("verify", "reset") and (user.is_active or user.signup_pending)
            and (purpose != "verify" or not user.email_verified_at)
            and constant_time_compare(item.signature, _signature(user, purpose))):
        if item.created_at < timezone.now() - MAX_AGE:
            AuthenticationAudit.objects.create(user=user, action="identity_delivery_failed", reason=purpose)
        else:
            send_identity(user, purpose)
    item.delete()
    return True


def poll():
    try:
        signature = _config()
    except ImproperlyConfigured:
        IdentityMailer.objects.filter(pk=1).delete()
        return
    now = timezone.now()
    if not IdentityMailer.objects.filter(pk=1, checked_at__range=(now-timedelta(seconds=10), now),
                                         signature=signature).exists():
        IdentityMailer.objects.update_or_create(pk=1, defaults={"checked_at": now, "signature": signature})
    for _ in range(5):
        if not _deliver_one():
            break
