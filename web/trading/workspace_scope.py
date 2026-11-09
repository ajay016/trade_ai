"""Explicit personal/customer views without weakening existing operator access."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.contrib.auth import get_user_model
from .models import TradingAccount


def customer(request):
    value=request.GET.get('customer')
    if not value:
        return None
    if not request.user.is_superuser:
        raise PermissionDenied('Customer administration requires administrator access')
    try:
        return get_user_model().objects.get(public_id=value)
    except (get_user_model().DoesNotExist, ValueError, ValidationError):
        raise Http404('Customer not found') from None


def accounts(request):
    query=TradingAccount.visible_to(request.user)
    selected=customer(request)
    if selected:
        return query.filter(owner=selected)
    scope=request.GET.get('scope')
    if scope=='personal':
        return query.filter(owner=request.user)
    if scope=='fleet' and not request.user.is_superuser:
        raise PermissionDenied('Fleet reports require administrator access')
    if scope not in (None,'','fleet'):
        raise Http404('Unknown account scope')
    # Unscoped operator APIs retain existing fleet authorization. Personal HTML
    # workspaces explicitly supply scope=personal, including export URLs.
    return query
