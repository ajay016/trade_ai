"""Block writes as soon as a confirmed account deletion commits."""
from django.core.exceptions import ValidationError

from .models import AccountDeletion

BUSY = 'Deletion is already in progress for this account.'


def pending():
    return AccountDeletion.objects.all()


def require_not_deleting(account_id):
    if pending().filter(account_id=account_id).exists():
        raise ValidationError(BUSY)
