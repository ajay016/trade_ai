from django.core.management.base import BaseCommand
from django.db import transaction

from billing.models import WebsitePolicy
from billing.website_policies import CLEANER, DEFAULTS, TITLES


class Command(BaseCommand):
    help = 'Create the About page and any missing public policies. Existing documents and contact details are preserved.'

    @transaction.atomic
    def handle(self, *args, **options):
        for slug, title in TITLES.items():
            body = (DEFAULTS / f'{slug}.html').read_text(encoding='utf-8')
            _, created = WebsitePolicy.objects.get_or_create(pk=slug, defaults={'body': CLEANER.clean(body)})
            self.stdout.write(f'{title}: {"created" if created else "preserved"}')
