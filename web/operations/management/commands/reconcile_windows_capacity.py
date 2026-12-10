from django.core.management.base import BaseCommand
from operations.capacity import reconcile
from operations.models import CapacityNotice, WindowsSeat


class Command(BaseCommand):
    help = 'Reserve paid Windows capacity and refresh shortage alerts without starting any terminals.'

    def handle(self, **options):
        free, _ = reconcile() or ({}, {})
        self.stdout.write(f'Available {sum(free.values())} · Reserved {WindowsSeat.objects.count()} · '
                          f'Open alerts {CapacityNotice.objects.filter(resolved_at=None).count()}')
