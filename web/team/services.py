"""All owner edits, including the CLI, pass through the same versioned service."""
import hashlib
import secrets
import smtplib
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ImproperlyConfigured, PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.debug import sensitive_variables

from accounts.identity import mail_ready
from accounts.models import User
from .models import Event, Membership
from .policy import FEATURES, validate_grants


def primary(user):
    # Existing installations have a single owner. Additional Django roots do
    # not inherit team administration, even if the first root is suspended.
    return bool(user.is_active and user.is_superuser and
                User.objects.filter(is_superuser=True).order_by("pk").values_list(
                    "pk", flat=True).first() == user.pk and
                not Membership.objects.filter(user_id=user.pk).exists())


def require_owner(user):
    if not primary(user):
        raise PermissionDenied


def event(member, actor, action, **kw):
    return Event.objects.create(member=member, actor=actor, action=action, **kw)


@sensitive_variables()
def _delivery(member, raw):
    url = mail_ready() + reverse("team:accept", args=[member.pk])
    body = (f"You have been invited to join TradeHum as a team administrator.\n\n"
            f"Open {url}\n\nYour single-use invitation code is {raw}\n\n"
            "Set your own password, then sign in with your authenticator app. "
            "This code expires in 24 hours. If you were not expecting this, ignore this email.")
    if send_mail("Join your TradeHum team", body, settings.DEFAULT_FROM_EMAIL,
                 [member.user.email]) != 1:
        raise OSError


@sensitive_variables('raw')
def deliver(member, raw):
    # Do not expose a usable invitation to another session or include it in logs.
    try:
        _delivery(member, raw)
    except (OSError, smtplib.SMTPException, ImproperlyConfigured):
        Membership.objects.filter(pk=member.pk, digest=member.digest).update(digest="")
        event(member, member.owner, "Invitation delivery failed")
        return False
    return True


def _issue(member):
    raw = secrets.token_urlsafe(24)
    member.digest = hashlib.sha256(raw.encode()).hexdigest()
    member.expires = timezone.now() + timedelta(hours=24)
    return raw


@sensitive_variables('raw')
def invite(actor, email, name):
    require_owner(actor)
    name, email = name.strip(), email.strip().lower()
    validate_email(email)
    if not name or len(name) > 100 or len(email) > 254:
        raise ValidationError("Enter a name and a valid email address.")
    try:
        with transaction.atomic():
            user = User.objects.create_user("team-" + uuid.uuid4().hex, email, None,
                                            first_name=name, is_active=False)
            member = Membership(user=user, owner=actor)
            raw = _issue(member)
            member.save()
            event(member, actor, "Administrator invited")
    except IntegrityError as exc:
        raise ValidationError("That email is already registered. Use Add existing customer or check the team directory.") from exc
    return member, deliver(member, raw)


def candidates():
    return User.objects.filter(is_active=True, is_superuser=False, is_staff=False,
                               signup_pending=False, email_verified_at__isnull=False,
                               team_membership__isnull=True).exclude(email="")


@transaction.atomic
def promote(actor, public_id):
    """Attach an empty membership to a verified customer. Never reset their identity."""
    require_owner(actor)
    try:
        user = candidates().select_for_update(of=("self",)).get(public_id=public_id)
        member = Membership.objects.create(owner=actor, user=user, accepted_at=timezone.now())
    except (User.DoesNotExist, ValidationError, IntegrityError) as exc:
        raise ValidationError("Select an active, verified customer who is not already on the team.") from exc
    event(member, actor, "Customer added to team")
    return member


@sensitive_variables('password', 'code', 'repeat')
@transaction.atomic
def accept(pk, code, password, repeat):
    m = Membership.objects.select_for_update().select_related("user", "owner").get(pk=pk)
    user = m.user
    if (m.accepted_at or m.suspended_at or not m.digest or not m.expires
            or timezone.now() >= m.expires or user.is_active or user.is_staff
            or user.is_superuser or not primary(m.owner)
            or not constant_time_compare(m.digest, hashlib.sha256(code.strip().encode()).hexdigest())):
        raise ValidationError("Invitation invalid or expired. Ask the owner for a fresh invitation.")
    if not password or password != repeat or len(password) > 4096:
        raise ValidationError("Enter the same password twice.")
    validate_password(password, user)
    m.accepted_at = user.email_verified_at = timezone.now()
    m.digest = ""
    m.expires = None
    m.revision += 1
    user.is_active = True
    user.set_password(password)
    user.save(update_fields=["password", "email_verified_at", "is_active"])
    m.save()
    event(m, user, "Invitation accepted")


@sensitive_variables('raw')
def change(actor, pk, revision, action, grants=None):
    require_owner(actor)
    raw = None
    with transaction.atomic():
        m = Membership.objects.select_for_update().select_related("user").get(pk=pk, owner=actor)
        if m.user.is_staff or m.user.is_superuser:
            raise ValidationError("Resolve the conflicting staff or owner role before changing access.")
        if str(m.revision) != str(revision):
            raise ValidationError("Access changed in another window. Reload and review before saving.")
        changes = {}
        if action == "permissions":
            new = validate_grants(grants)
            for key, feature in FEATURES.items():
                before, after = m.level(key), new.get(key, "none")
                if before != after:
                    changes[feature.label] = [before, after]
            if not changes:
                return m, True
            m.grants = new
            label = "Permissions changed"
        elif action == "suspend" and not m.suspended_at:
            m.suspended_at = timezone.now()
            m.generation = uuid.uuid4()
            m.digest = ""
            label = "Access suspended"
        elif action == "resume" and m.suspended_at:
            m.suspended_at = None
            label = "Access restored"
            if not m.accepted_at:
                raw = _issue(m)
        elif action == "resend" and not m.accepted_at and not m.suspended_at:
            raw = _issue(m)
            label = "Invitation renewed"
        else:
            raise ValidationError("That action is unavailable for this administrator.")
        # Suspending a role must never disable a personal login or its paid accounts.
        if action == "resume":
            m.generation = uuid.uuid4()
        m.revision += 1
        m.save()
        event(m, actor, label, changes=changes)
    return m, deliver(m, raw) if raw else True
