"""Independent observer. Trading delivery, account leases and broker clients never call this module."""
from datetime import timedelta
import hashlib
import json
import re
import time

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from trading_app.p2.signals.fallback import (
    agreed_intent, gold_weekend_closed, model_text, observation, reviewed_action, reviewed_entry_exit, route,
)
from trading_app.p2.signals.workflow import understand
from .fallback_api import propose, FallbackFailure
from .models import LiveSignalReceipt, SignalFallbackReview, SignalFallbackService


WINDOW = timedelta(seconds=10)
IMMEDIATE_COOLDOWN = {"invalid_key", "permission_denied", "missing_key", "quota_or_rate_limit", "insufficient_quota"}
OUTAGES = IMMEDIATE_COOLDOWN | {"timeout", "unavailable", "service_error", "internal_error"}


def reply_context(receipt, event):
    if not event.reply_to_message_id or event.reply_to_chat_id not in (None, receipt.chat_id):
        return None
    parent = LiveSignalReceipt.objects.filter(
        stream_id=receipt.stream_id, provider=receipt.provider, chat_id=receipt.chat_id,
        sequence__lt=receipt.sequence, payload__message_id=event.reply_to_message_id).order_by("-sequence").first()
    if not parent or parent.payload["kind"] not in {"new", "edit"}:
        return None
    intent = understand(observation(parent.payload, parent.chat_id), parent.provider)
    entries = [op for op in intent.operations if op.action == "ENTRY"]
    return {"trade_entry_side": entries[0].side} if len(entries) == 1 else None


def revision_key(receipt):
    # Transport redelivery can carry a different event key or capture timestamp.
    payload = receipt.payload
    fields = [receipt.stream_id, receipt.provider, receipt.chat_id] + [
        payload[k] for k in ("message_id", "kind", "published_at", "edited_at", "reply_to", "reply_to_chat_id", "text")]
    return hashlib.sha256(json.dumps(fields).encode()).hexdigest()


MESSAGE_CONTENT = ("message_id", "published_at", "reply_to", "reply_to_chat_id", "capture_mode", "text")


def unchanged_edit(receipt):
    p = receipt.payload
    if p["kind"] != "edit":
        return False
    previous = LiveSignalReceipt.objects.filter(stream_id=receipt.stream_id, provider=receipt.provider,
        chat_id=receipt.chat_id, payload__message_id=p["message_id"], sequence__lt=receipt.sequence
    ).order_by("-sequence").values_list("payload", flat=True).first()
    return (previous is not None and previous["kind"] in ("new", "edit")
            and all(previous[k] == p[k] for k in MESSAGE_CONTENT))


def superseded(receipt):
    # Interpretations returned after the channel moved on cannot become a current proposal.
    later = LiveSignalReceipt.objects.filter(stream_id=receipt.stream_id, sequence__gt=receipt.sequence)
    # Multiple collectors can deliver identical wording milliseconds apart.
    # Only a genuinely different revision or subsequent message invalidates it.
    p = receipt.payload
    return later.exclude(provider=receipt.provider,chat_id=receipt.chat_id,payload__kind__in=("new","edit"),**{
        "payload__"+k:p[k] for k in MESSAGE_CONTENT
    }).exists()


MANAGEMENT_CUE = re.compile(r"\b(?:move|close|stops?|stoploss\w*|atoploss\w*|sl|protect|exit|profits?|breakeven|flatten|adjust|tighten)\b", re.I)


def fallback_delivery(receipt, now):
    payload = receipt.payload
    if payload["kind"] != "new" or payload["capture_mode"] != "LIVE_CAPTURE":
        return {}
    body = payload.get('text') or ''
    if not MANAGEMENT_CUE.search(body) and not reviewed_action(body) and not reviewed_entry_exit(body):
        return {}
    event = observation(payload, receipt.chat_id)
    deadline = min(receipt.received_at, event.published_at) + WINDOW
    if (now >= deadline or route(event, receipt.provider, now=now) != "candidate" or superseded(receipt)
            or event.reply_to_chat_id not in (None, receipt.chat_id)):
        return {}
    review = getattr(receipt, "fallback_review", None)
    if review is None or review.state == "running":
        # A newer receipt supersedes this wait on the next poll. Local decisions never wait.
        # Marketing chatter may be interpreted independently of the execution queue.
        return None
    if review.state == "proposal" and agreed_intent(event.text, review.proposal):
        return {"fallback_proposal": review.proposal}
    return {}


@transaction.atomic
def reserve(started_at, now):
    SignalFallbackService.objects.get_or_create(pk=1)
    service = SignalFallbackService.objects.select_for_update().get(pk=1)
    if service.active_review_id:
        if service.busy_until > now:
            return "busy", None
        SignalFallbackReview.objects.filter(pk=service.active_review_id, state="running").update(state="expired")
        service.active_review = None
        service.busy_until = None
        service.save()
    recent = LiveSignalReceipt.objects.order_by("-pk").values("pk")[:128]
    receipt = LiveSignalReceipt.objects.filter(
        pk__in=recent, received_at__gte=max(started_at, now - WINDOW),
        fallback_review__isnull=True).order_by("pk").first()
    if receipt is None:
        return "idle", None
    key = revision_key(receipt)
    deadline = receipt.received_at + WINDOW
    context = None
    if SignalFallbackReview.objects.filter(revision_key=key).exists() or unchanged_edit(receipt):
        state = "duplicate"
    else:
        try:
            event = observation(receipt.payload, receipt.chat_id)
            deadline = min(receipt.received_at, event.edited_at or event.published_at or receipt.received_at) + WINDOW
            state = "expired" if now >= deadline else route(event, receipt.provider, now=now)
            if state == "candidate" and event.reply_to_message_id:
                context = reply_context(receipt, event)
        except (KeyError, TypeError, ValueError, ArithmeticError):
            state = "ineligible_source"
    if state == "candidate":
        if superseded(receipt):
            state = "superseded"
        elif service.cooldown_until and now < service.cooldown_until:
            state = "cooldown"
        else:
            state = "running"
    review = SignalFallbackReview.objects.create(receipt=receipt, revision_key=key, deadline=deadline,
                                                state=state, model=settings.SIGNAL_FALLBACK_MODEL if state == "running" else "")
    if state != "running":
        return state, None
    service.active_review = review
    service.busy_until = deadline
    service.save()
    return state, (review, model_text(event.text), context)


@transaction.atomic
def finish(review, state, proposal, elapsed_ms):
    service = SignalFallbackService.objects.select_for_update().get(pk=1)
    if service.active_review_id != review.pk:
        return "expired"
    now = timezone.now()
    if state in OUTAGES:
        service.failures += 1
        if service.failures >= 3 or state in IMMEDIATE_COOLDOWN:
            service.cooldown_until = now + timedelta(minutes=5)
    else:
        service.failures = 0
        service.cooldown_until = None
    if proposal and (now >= review.deadline or superseded(review.receipt)):
        state = "expired" if now >= review.deadline else "superseded"
        proposal = {}
    service.active_review = None
    service.busy_until = None
    service.save()
    review.state, review.proposal, review.elapsed_ms = state, proposal, elapsed_ms
    review.save(update_fields=["state", "proposal", "elapsed_ms"])
    return state


def process_once(started_at, *, request=propose):
    if settings.SIGNAL_FALLBACK_MODE not in {"observe", "execute", "demo"}:
        return "off"
    state, job = reserve(started_at, timezone.now())
    if job is None:
        return state
    review, text, parent = job
    start = time.monotonic()
    result = {}
    try:
        dispatch_at = timezone.now()
        if gold_weekend_closed(dispatch_at):
            raise FallbackFailure("gold_weekend_closed")
        remaining = (review.deadline - dispatch_at).total_seconds()
        if remaining <= 0:
            raise FallbackFailure("expired")
        result = request(text, parent, settings.SIGNAL_FALLBACK_API_KEY, review.model, min(remaining, 9))
        state = result["outcome"]
    except FallbackFailure as exc:
        state = str(exc)
    except Exception:
        state = "internal_error"
    return finish(review, state, result, round((time.monotonic() - start) * 1000))
