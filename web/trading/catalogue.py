from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from .models import BrokerServer,BrokerCatalogueEvent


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
