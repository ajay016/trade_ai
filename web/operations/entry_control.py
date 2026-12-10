"""Explicit owner control over authorization of new orders across accounts."""
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import PlatformControl, TradeGroupSettings
from .services import _root


def state():
    row = PlatformControl.objects.filter(pk=1).values('entries_blocked', 'stop_epoch').first()
    return row or {'entries_blocked': True, 'stop_epoch': 0}


@transaction.atomic
def change(actor, *, blocked, expected_epoch, confirmed):
    _root(actor)
    if confirmed is not True or type(blocked) is not bool or type(expected_epoch) is not int:
        raise ValidationError('Confirm this change to new entries.')
    control, _ = PlatformControl.objects.select_for_update().get_or_create(pk=1)
    if control.entries_blocked != blocked:
        if expected_epoch != control.stop_epoch:
            raise ValidationError('Entry permissions changed in another session. Review the current status.')
        control.entries_blocked = blocked
        control.stop_epoch += 1
        control.save(update_fields=['entries_blocked', 'stop_epoch'])
        LogEntry.objects.create(user_id=actor.pk, content_type=ContentType.objects.get_for_model(control),
                                object_id=str(control.pk), object_repr='Platform entry permissions',
                                action_flag=CHANGE, change_message='Stopped new entries' if blocked else 'Resumed new entries')
    return {'entries_blocked': control.entries_blocked, 'stop_epoch': control.stop_epoch}


def group_size():
    return TradeGroupSettings.objects.filter(pk=1).values_list('trades_per_group', flat=True).first() or 2


@transaction.atomic
def set_group_size(actor, size, expected):
    _root(actor)
    if size not in ('2', '3') or expected not in ('2', '3'):
        raise ValidationError('Choose two or three trades per group.')
    control, _ = TradeGroupSettings.objects.select_for_update().get_or_create(pk=1)
    if control.trades_per_group != int(size):
        if control.trades_per_group != int(expected):
            raise ValidationError('Another owner changed this setting. Review the current selection.')
        control.trades_per_group = int(size)
        control.save(update_fields=['trades_per_group'])
        LogEntry.objects.log_actions(user_id=actor.pk, queryset=[control], action_flag=CHANGE,
                                     change_message=f'Changed trades per signal group to {size}.')
    return control.trades_per_group
