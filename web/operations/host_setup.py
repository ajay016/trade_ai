from django.core.exceptions import ValidationError
from django.db import transaction
from billing.models import BillingAudit
from .services import _root
from .fleet import register_host


@transaction.atomic
def save_host(actor,name,label,capacity,concurrency):
    _root(actor)
    if not isinstance(label,str) or not 1<=len(label.strip())<=80 or any(ord(c)<32 for c in label):
        raise ValidationError('Enter a display name of up to 80 characters')
    host=register_host(name,'mt5_readonly',capacity,concurrency)
    # An existing host's limits cannot be silently changed from the label form.
    before=host.display_name
    host.display_name=label.strip();host.save(update_fields=['display_name'])
    BillingAudit.objects.create(actor=actor,action='host_display_saved',reason='Owner hosting setup',
        before={'host':str(host.pk),'label':before},after={'label':host.display_name,'capacity':host.capacity,'concurrency':host.concurrency})
    return host
