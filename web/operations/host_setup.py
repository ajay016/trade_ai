from django.core.exceptions import ValidationError
from django.db import transaction
from billing.models import BillingAudit
from .services import _root
from .fleet import register_host
from .models import WorkerHost


def machines_with_counts():
    from django.db.models import Count, Exists, OuterRef, Subquery
    from django.db.models.functions import Coalesce
    from .capacity import accepting_hosts
    from .deletion_check import pending
    from .models import TerminalSlot, WindowsSeat
    # Count independently; joining both one-to-many relations multiplies seats by slots.
    installed = TerminalSlot.objects.filter(host_id=OuterRef('pk'),parked__isnull=True)
    reserved = WindowsSeat.objects.filter(host_id=OuterRef('pk'))
    checking = pending().filter(account__terminalpreparation__slot__host_id=OuterRef('pk'),
                                account__terminalpreparation__slot__parked__isnull=False)
    def count_per_host(rows, field='host_id'):
        return Coalesce(Subquery(rows.order_by().values(field).annotate(n=Count('pk')).values('n')),0)
    return WorkerHost.objects.select_related('hostconnection').annotate(
        installed=count_per_host(installed), reserved=count_per_host(reserved),
        checking=count_per_host(checking, 'account__terminalpreparation__slot__host_id'),
        accepts_bookings=Exists(accepting_hosts().filter(pk=OuterRef('pk'))))


def machine_counts(host):
    committed = host.installed + host.reserved
    minimum = max(1, committed, host.installed + host.checking, host.concurrency)
    return dict(installed=host.installed, reserved=host.reserved, committed=committed,
                available=max(0,host.capacity-committed) if host.accepts_bookings else 0, checking=host.checking,
                unused=max(0,host.capacity-committed), minimum=minimum, accepts_bookings=host.accepts_bookings)


def inventory_slots():
    from .models import TerminalSlot
    return TerminalSlot.objects.select_related(
        'host','parked','terminalcleanup','terminalpreparation__account__owner',
        'terminalpreparation__account__accountruntimecontrol','assignment__account__owner',
        'assignment__account__accountruntimecontrol').order_by('host__name','name','pk')


def local_terminal_paths():
    from .terminal_resources import checked, windows_snapshot
    try:
        return {p['path'].casefold() for p in checked(windows_snapshot())['processes']}
    except ValidationError:
        return None


def slot_inventory_rows(slots):
    from django.conf import settings
    paths = local_terminal_paths() if any(slot.host.name==settings.LOCAL_MT5_NODE for slot in slots) else None
    rows=[]
    for slot in slots:
        prep=getattr(slot,'terminalpreparation',None)
        account=prep.account if prep else getattr(getattr(slot,'assignment',None),'account',None)
        cleanup=getattr(slot,'terminalcleanup',None)
        desired=getattr(getattr(account,'accountruntimecontrol',None),'desired',None)
        windows=('Unknown' if paths is None or slot.host.name!=settings.LOCAL_MT5_NODE else
                 'Open' if slot.terminal_path.casefold() in paths else 'Closed')
        rows.append(dict(has_preparation=bool(prep), imported=bool(prep and prep.code=='EXISTING_OBSERVER_PREPARED'), machine=slot.host.label, machine_key=slot.host.name, account=account, label=account.label if account else
                         cleanup.label if cleanup else slot.name, windows=windows,
                         occupies=not hasattr(slot,'parked'),
                         reserved='Releasing after deletion' if cleanup else 'Released' if hasattr(slot,'parked') else 'In use',
                         automation={'running':'Requested on','close_only':'Closing positions'}.get(desired,'Off')))
    return rows


@transaction.atomic
def resize_host(actor, name, capacity, previous):
    _root(actor)
    host = WorkerHost.objects.select_for_update().filter(name=name).first()
    if not host or host.capacity != previous:
        raise ValidationError('The host or its slot limit has changed. Refresh before saving.')
    from .capacity import occupied
    from .deletion_check import physical_load
    minimum = max(1, occupied(host), physical_load(host), host.concurrency)
    if not minimum <= capacity <= 300:
        raise ValidationError(f'Choose a limit between {minimum} and 300 to cover existing slots and concurrent checks.')
    host.capacity = capacity
    host.save(update_fields=['capacity'])
    BillingAudit.objects.create(actor=actor, action='host_capacity_changed', reason='Owner adjusted terminal slots',
        before={'host':str(host.pk),'capacity':previous}, after={'host':str(host.pk),'capacity':capacity})
    if capacity > previous:
        from billing.background import capacity_changed
        capacity_changed()
    return host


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


@transaction.atomic
def set_host_drain(actor, name, drain):
    _root(actor)
    host = WorkerHost.objects.select_for_update().get(name=name)
    if host.draining != drain:
        host.draining = drain
        host.save(update_fields=['draining'])
        BillingAudit.objects.create(actor=actor, action='host_admission_changed', reason='Owner changed new assignments',
            before={'host':str(host.pk), 'draining':not drain}, after={'host':str(host.pk), 'draining':drain})
        from billing.background import capacity_changed
        capacity_changed()
    return host
