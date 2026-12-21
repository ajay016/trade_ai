"""The only bridge from a team login to existing owner-scoped operations."""
import hashlib
import uuid
from html import unescape

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.html import strip_tags

from .access import authorize
from .data import target_for
from .models import Event
from .policy import FEATURES
from .services import event


LABELS = {
    "edit-name": "Edit name", "approve": "Approve trial", "decline": "Decline trial",
    "review": "Mark reviewed", "rename": "Edit display name", "resize": "Edit limit",
    "drain": "Pause assignments", "resume": "Resume assignments", "delete-user": "Delete customer",
    "delete-account": "Delete trading account", "close": "Close all positions", "refund": "Record refund",
    "terms": "Edit terms", "monthly": "Edit grace periods", "trial-settings": "Edit trial settings",
    "notifications": "Edit recipients", "help": "Edit help links", "publish": "Publish page",
}


def actions(key, obj):
    labels = LABELS.copy()
    if key == "trials" and obj.state != "pending" or key == "enquiries" and obj.reviewed_at:
        return {}
    if key == "servers":
        return {"resume": labels["resume"]} if obj.draining else {"drain": labels["drain"]}
    if key == "access":
        labels.update(free="Remove free access" if obj.free_access else "Grant free access",
                      sandbox="Remove tester" if obj.sandbox_access else "Add tester")
    if key == "brokers":
        labels["broker"] = "Disable broker" if obj.active else "Enable broker"
    if key == "entries":
        labels["entries"] = "Resume new entries" if obj.entries_blocked else "Stop new entries"
    if key == "plans":
        labels["availability"] = "Deactivate" if obj.active else "Activate"
        if obj.billing_type != "monthly":
            return {"availability": labels["availability"]}
    return {verb: labels[verb] for verb in FEATURES[key].actions}


def build_form(verb, obj, data):
    from billing.forms import MonthlyGraceForm, MonthlyPlanForm, TrialForm
    from operations.capacity_alerts import CapacitySettingsForm
    from portal.help_center import PublicationForm
    if verb == "terms":
        form = MonthlyPlanForm(data, plan=obj)
    elif verb in ("monthly", "trial-settings", "notifications"):
        form = {"monthly": MonthlyGraceForm, "trial-settings": TrialForm,
                "notifications": CapacitySettingsForm}[verb](data, instance=obj)
    elif verb == "help":
        form = PublicationForm(data, current=obj)
    else:
        form = forms.Form(data)
        if verb == "edit-name":
            form.fields.update(first_name=forms.CharField(max_length=150, initial=obj.first_name),
                               last_name=forms.CharField(max_length=150, required=False, initial=obj.last_name))
        elif verb == "resize":
            form.fields["capacity"] = forms.IntegerField(min_value=1, max_value=300, initial=obj.capacity)
        elif verb == "rename":
            form.fields["name"] = forms.CharField(max_length=80, initial=obj.display_name or obj.name)
        elif verb == "publish":
            form.fields["body"] = forms.CharField(max_length=150000, widget=forms.Textarea, initial=obj.body)
        elif verb == "refund":
            form.fields.update(amount=forms.DecimalField(decimal_places=2, max_digits=14),
                               reference=forms.CharField(max_length=120), reason=forms.CharField(max_length=300),
                               refunded_at=forms.DateTimeField(label="Refunded at (UTC)", initial=timezone.now,
                                   widget=forms.DateTimeInput(attrs={"type":"datetime-local"}, format="%Y-%m-%dT%H:%M")))
        elif verb == "close":
            form.fields["reason"] = forms.CharField(max_length=300)
        phrase = {"close": "CLOSE ALL", "entries": "CHANGE ENTRIES", "delete-user": getattr(obj, "email", ""),
                  "delete-account": getattr(obj, "label", "")}.get(verb)
        if phrase:
            form.fields["phrase"] = forms.CharField(label=f"Type {phrase} to confirm", max_length=254)
    form.fields["acknowledge"] = forms.BooleanField(label="I confirm this action and its scope.")
    return form


def fingerprint(member, key, verb, obj):
    # Bind confirmation to the displayed state. Ignore heartbeats and usage
    # counters, which change continuously and are checked by the domain service.
    fields = {
        "limits": ("name", "display_name", "capacity"), "servers": ("name", "draining"),
        "access": ("email", "free_access", "sandbox_access"),
        "notifications": ("email_enabled", "extra_emails", "telegram_enabled", "telegram_chat"),
        "close": ("entries_blocked", "stop_epoch"),
    }.get(key, FEATURES[key].fields)
    values = [str(getattr(obj, f)) for f in fields if "__" not in f]
    return hashlib.sha256(repr((member.pk, member.revision, key, verb, obj.pk, values)).encode()).hexdigest()


def confirmation(member, key, verb, obj):
    return signing.dumps([fingerprint(member, key, verb, obj), str(uuid.uuid4())], salt="team.action")


@transaction.atomic
def execute(request, key, verb, pk):
    m = authorize(request, key, write=True)
    obj = target_for(key, pk)
    label = actions(key, obj).get(verb)
    if not label:
        raise PermissionDenied
    try:
        expected, nonce = signing.loads(request.POST.get("ticket", ""), salt="team.action", max_age=900)
    except signing.BadSignature:
        raise ValidationError("Confirmation expired. Reopen the action to review it again.") from None
    if expected != fingerprint(m, key, verb, obj) or Event.objects.filter(request_id=nonce).exists():
        raise ValidationError("The record or your access changed. Reopen the action and review it again.")
    if verb == "notifications":
        from operations.notifications import revision
        previous = revision(obj)
    form = build_form(verb, obj, request.POST)
    if not form.is_valid():
        return form
    data = form.cleaned_data.copy()
    data.pop("acknowledge")
    target = str(obj.pk)
    # Owner-only services verify the workspace authority. The actual operator
    # and the exact action are recorded atomically, never by swapping request.user.
    event(m, request.user, label, feature=FEATURES[key].label, target=target, request_id=nonce)
    if verb == "notifications":
        from operations import notifications
        notifications.save(m.owner, request.POST, previous, confirmed=True)
    else:
        _apply(m.owner, obj, verb, data, nonce)
    return None


def _apply(owner, obj, verb, data, nonce):
    from billing import commercial, trials
    from billing.customer_access import set_membership
    from operations import host_setup, entry_control
    if verb == "edit-name":
        obj.first_name, obj.last_name = data["first_name"], data["last_name"]
        obj.save(update_fields=("first_name", "last_name"))
    elif verb in ("free", "sandbox"):
        set_membership(owner, verb, obj.email, add=not getattr(obj, verb + "_access"), customer_id=obj.pk)
    elif verb in ("approve", "decline"):
        trials.decide(owner, obj.pk, verb)
    elif verb == "review":
        if not type(obj).objects.filter(pk=obj.pk, reviewed_at=None).update(reviewed_at=timezone.now()):
            raise ValidationError("Already reviewed.")
    elif verb == "delete-user":
        from .data import records
        user = records("delete-customers").select_for_update(of=("self",)).get(pk=obj.pk)
        if user.email != data["phrase"] or user.ever_paid_at or user.groups.exists() or user.user_permissions.exists():
            raise ValidationError("Check the email. Only unused customer logins can be removed here.")
        # Even CASCADE relationships must not be erased by a delegated delete.
        if any(rel.related_model.objects.filter(**{rel.field.attname: user.pk}).exists()
               for rel in user._meta.related_objects if not rel.many_to_many):
            raise ValidationError("This customer has linked records. The owner must review them.")
        user.delete()
    elif verb == "delete-account":
        from trading.account_removal import confirm_removal
        confirm_removal(owner, obj, data["phrase"])
    elif verb == "resize":
        host_setup.resize_host(owner, obj.name, data["capacity"], obj.capacity)
    elif verb == "rename":
        host_setup.save_host(owner, obj.name, data["name"], obj.capacity, obj.concurrency)
    elif verb in ("drain", "resume"):
        host_setup.set_host_drain(owner, obj.name, verb == "drain")
    elif verb == "broker":
        from trading.catalogue import save_broker
        save_broker(owner, obj.name, not obj.active)
    elif verb == "entries":
        if data["phrase"] != "CHANGE ENTRIES":
            raise ValidationError("Type CHANGE ENTRIES to confirm.")
        entry_control.change(owner, blocked=not obj.entries_blocked, expected_epoch=obj.stop_epoch, confirmed=True)
    elif verb == "close":
        from operations import close_all
        if data["phrase"] != "CLOSE ALL":
            raise ValidationError("Type CLOSE ALL to confirm.")
        close_all.request(owner, nonce, data["reason"], confirmed=True, include_real=True)
    elif verb in ("monthly", "trial-settings"):
        commercial.configure_policy(owner, **data)
    elif verb == "terms":
        commercial.revise_package(owner, obj.pk, data)
    elif verb == "availability":
        commercial.manage_package(owner, obj.pk, "deactivate" if obj.active else "activate")
    elif verb == "refund":
        from billing.adjustments import record_refund
        record_refund(owner, obj.pk, **data)
    elif verb == "help":
        from portal.help_center import publish
        publish(owner, data)
    elif verb == "publish":
        from billing.website_policies import CLEANER, TITLES
        body = CLEANER.clean(data["body"])
        if obj.pk not in TITLES or not unescape(strip_tags(body)).strip():
            raise ValidationError("Enter valid policy text.")
        if not type(obj).objects.filter(pk=obj.pk, revision=obj.revision).update(
                body=body, revision=F("revision")+1, updated_at=timezone.now()):
            raise ValidationError("A newer version exists. Reload before publishing.")
    else:
        raise PermissionDenied
