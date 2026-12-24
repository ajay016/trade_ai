"""Owner verification controls. Email acceptance never activates a customer."""
from datetime import timedelta
from django.core.exceptions import PermissionDenied, ValidationError, ImproperlyConfigured
from django.db import transaction
from django.db.models import OuterRef, Subquery, Q
from django.utils import timezone
from .models import User, AuthenticationAudit, IdentityDelivery
from .identity import send_identity


def with_verification(query):
    events = AuthenticationAudit.objects.filter(user_id=OuterRef('pk'))
    sent = events.filter(action='identity_email_sent', reason='verify')
    failed = events.filter(action='identity_delivery_failed').filter(Q(reason='verify') | Q(reason=''))
    return query.annotate(
        verification_queued_at=Subquery(IdentityDelivery.objects.filter(
            user_id=OuterRef('pk'), purpose='verify').order_by('-created_at').values('created_at')[:1]),
        verification_sent_at=Subquery(sent.order_by('-recorded_at', '-pk').values('recorded_at')[:1]),
        verification_failed_at=Subquery(failed.order_by('-recorded_at', '-pk').values('recorded_at')[:1]))


def delivery_failed(user):
    sent, failed = user.verification_sent_at, user.verification_failed_at
    return bool(not user.verification_queued_at and failed and (not sent or failed > sent))


def summary(user):
    sent, failed = user.verification_sent_at, user.verification_failed_at
    eligible = not user.is_superuser and not user.email_verified_at and (user.is_active or user.signup_pending) and user.has_usable_password()
    state = 'Verified' if user.email_verified_at else (
        'Sending verification email' if user.verification_queued_at else
        'Sending failed' if delivery_failed(user) else
        'Sent · awaiting verification' if sent else 'Not sent · no recorded send')
    return dict(state=state, sent_at=sent, failed_at=failed, verified_at=user.email_verified_at,
                eligible=eligible, button='Resend verification email' if sent else 'Send verification email')


@transaction.atomic
def send_for_customer(actor, customer_id):
    if not actor.is_active or not actor.is_superuser:
        raise PermissionDenied('Administrator access required.')
    user = User.objects.select_for_update(of=("self",)).get(public_id=customer_id, team_membership__isnull=True)
    if user.is_superuser or user.email_verified_at or not (user.is_active or user.signup_pending) or not user.has_usable_password():
        raise ValidationError('This customer is already verified or is not eligible for a verification email.')
    # Lock the customer across reservation/send so double clicks and concurrent
    # admins cannot send duplicates. No retries after an uncertain SMTP result.
    cutoff = timezone.now() - timedelta(minutes=1)
    recent = AuthenticationAudit.objects.filter(user=user, recorded_at__gte=cutoff).filter(
        Q(action='verification_requested') | Q(action='identity_email_sent', reason='verify'))
    if recent.exists() or IdentityDelivery.objects.filter(user=user, purpose='verify', created_at__gte=cutoff).exists():
        raise ValidationError('A verification email was requested recently. Wait one minute before resending.')
    AuthenticationAudit.objects.create(user=user, action='verification_requested', reason=f'owner:{actor.public_id}')
    try:
        sent = send_identity(user, 'verify')
    except ImproperlyConfigured:
        AuthenticationAudit.objects.create(user=user, action='identity_delivery_failed', reason='verify')
        sent = False
    return dict(sent=sent, detail=(
        'Verification email accepted by the email server. The customer can open the link to finish verification. Inbox delivery is not yet confirmed.'
        if sent else 'Verification email could not be sent. Check the sender email configuration, then try again. The customer remains unverified.'))
