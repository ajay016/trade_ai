from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from team.access import authorize
from team.services import require_owner

from .models import Campaign, Spend


class SpendForm(forms.Form):
    day = forms.DateField(widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    amount = forms.DecimalField(max_digits=13, decimal_places=4, min_value=0,
                                widget=forms.NumberInput(attrs={"placeholder": "0.00"}))
    currency = forms.ChoiceField(choices=Spend.UNITS)
    replace = forms.BooleanField(required=False)

    def clean_day(self):
        day = self.cleaned_data["day"]
        if day > timezone.localdate():
            raise ValidationError("Enter a date up to today.")
        return day


@transaction.atomic
def record_spend(actor, campaign_id, form, *, request=None):
    member = None
    if request is not None and getattr(request, "team", None):
        member = authorize(request, "marketing", write=True)
        actor = member.user
    else:
        require_owner(actor)
    if not form.is_valid():
        return None
    # Serialize concurrent corrections, retaining the complete record of edits.
    group = Campaign.objects.select_for_update().get(pk=campaign_id)
    values = form.cleaned_data.copy()
    replace = values.pop("replace")
    current = Spend.objects.filter(campaign=group, current=True)
    existing = current.filter(day=values["day"]).first()
    if existing and not replace:
        form.add_error(None, f'This date already has {existing.amount} {existing.currency}. Confirm replacement.')
        return None
    if current.exclude(day=values["day"]).exclude(currency=values["currency"]).exists():
        form.add_error("currency", "Keep one currency per campaign.")
        return None
    if existing:
        existing.current = False
        existing.save(update_fields=["current"])
    spend = Spend.objects.create(campaign=group, actor=actor, **values)
    if member:
        member.events.create(actor=actor, action="Recorded campaign spend", feature="Marketing Analytics",
                             target=str(group.pk), changes={key: str(value) for key, value in values.items()})
    return spend
