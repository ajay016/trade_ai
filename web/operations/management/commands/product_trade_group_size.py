from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from operations.entry_control import group_size, set_group_size


class Command(BaseCommand):
    help = 'Set trades per new signal group on all accounts.'
    def add_arguments(self, parser):
        parser.add_argument('size', choices=['2', '3'])
        parser.add_argument('--owner', required=True)

    def handle(self, *args, **options):
        owner = get_user_model().objects.get(username=options['owner'])
        size = set_group_size(owner, options['size'], str(group_size()))
        self.stdout.write(f'Trades per signal group: {size}')
