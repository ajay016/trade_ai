import json
from django.core.management.base import BaseCommand,CommandError
from django.core.exceptions import ValidationError,ImproperlyConfigured
from operations import gateway_tls


class Command(BaseCommand):
    help='Initialize, inspect or serve the localhost-only HTTPS worker gateway. Does not enable trading.'

    def add_arguments(self,parser):
        parser.add_argument('action',choices=('init','status','serve'))

    def handle(self,*args,**options):
        try:
            if options['action']=='serve':return gateway_tls.serve()
            result=gateway_tls.initialize() if options['action']=='init' else gateway_tls.status()
        except (ValidationError,ImproperlyConfigured):raise CommandError('Gateway TLS configuration unavailable or already initialized; inspect local setup.') from None
        self.stdout.write(json.dumps(result))
