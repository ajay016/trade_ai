import re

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


REGISTRATION_BROKER = 'Exness'
# Only names with an explicit type are suitable for a pre-login mismatch check.
# Other Exness servers still go through the broker-reported trade mode check.
EXNESS_TYPED_SERVER = r'^Exness-MT5(Real|Trial|Demo)[0-9]*$'


def server_type_error(server, environment):
    match = re.fullmatch(EXNESS_TYPED_SERVER, server.strip(), re.IGNORECASE | re.ASCII)
    if not match:
        return ''
    actual = 'Real' if match[1].casefold() == 'real' else 'Demo'
    selected = 'Real' if environment == 'live' else 'Demo'
    if actual == selected:
        return ''
    return f'You selected {selected}, but {server.strip()} is a {actual} server. Choose {actual} or enter a {selected} server.'



def registration_brokers():
    return Broker.objects.filter(active=True, name__iexact=REGISTRATION_BROKER)


def selected_broker(identifier):
    try:
        return registration_brokers().get(pk=identifier)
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
