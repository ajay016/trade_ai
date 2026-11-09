from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from .models import Broker, BrokerEvent, BrokerServer,BrokerCatalogueEvent


@transaction.atomic
def save_broker(actor, name, active=True):
    if not actor.is_active or not actor.is_superuser:
        raise PermissionDenied('Administrator access required')
    if (not isinstance(name, str) or not 1 <= len(name.strip()) <= 80
            or any(ord(c) < 32 for c in name) or type(active) is not bool):
        raise ValidationError('Enter a broker name of 1 to 80 characters')
    row, _ = Broker.objects.get_or_create(name__iexact=name.strip(),
        defaults={'name': name.strip(), 'active': active})
    row.active = active
    row.save(update_fields=['active', 'updated_at'])
    BrokerEvent.objects.create(broker=row, actor=actor, active=active)
    return row


def selected_broker(identifier):
    try:
        return Broker.objects.get(pk=identifier, active=True)
    except (Broker.DoesNotExist, ValueError, TypeError, ValidationError):
        raise ValidationError('Select an available broker added by your administrator') from None


@transaction.atomic
def save_entry(actor,broker,server,environment,active=True):
    if not actor.is_active or not actor.is_superuser:raise PermissionDenied('Owner required')
    if environment not in ('demo','live') or type(active) is not bool:raise ValidationError('Choose Demo or Real')
    for value,limit in ((broker,80),(server,120)):
        if not isinstance(value,str) or not 1<=len(value.strip())<=limit or any(ord(c)<32 for c in value):
            raise ValidationError('Enter a valid broker and server name')
    # Casefold uniqueness matches the existing account identity fingerprint.
    row,_=BrokerServer.objects.get_or_create(broker__iexact=broker.strip(),server__iexact=server.strip(),
        environment=environment,defaults={'broker':broker.strip(),'server':server.strip(),'active':active})
    row.active=active;row.save()
    BrokerCatalogueEvent.objects.create(entry=row,actor=actor,active=active)
    return row
