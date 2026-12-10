from django.core.management.base import BaseCommand

from accounts.country_catalogue import seed_countries
from accounts.models import Country


class Command(BaseCommand):
    help = 'Seed or refresh the signup country list from bundled ISO codes. Works offline.'

    def handle(self, *args, **options):
        self.stdout.write(f'{seed_countries(Country)} countries and territories available.')
