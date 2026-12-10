"""Test fixture for reconciling combined commands issued by older releases."""
from . import close_all
from .models import PlatformControl


def historical_close(actor, request_id, reason, **kwargs):
    batch, created = close_all.request(actor, request_id, reason, target='positions', **kwargs)
    batch.scope = batch.scope.removeprefix('positions_')
    batch.save(update_fields=['scope'])
    PlatformControl.objects.filter(pk=1).update(entries_blocked=True)
    return batch, created
