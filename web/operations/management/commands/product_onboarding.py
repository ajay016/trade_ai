import json
import time
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, InterfaceError, close_old_connections
from operations.models import WorkerHost
from operations.onboarding import tick


class Command(BaseCommand):
    help='Run bounded local onboarding independently of trading and observation. Ctrl+C stops this loop only.'

    def add_arguments(self,parser):
        parser.add_argument('action',choices=['tick','run'])
        parser.add_argument('--owner',required=True)
        parser.add_argument('--host',required=True)

    def handle(self,*args,**options):
        while True:
            try:
                actor=get_user_model().objects.get(username=options['owner'])
                host=WorkerHost.objects.get(name=options['host'])
                self.stdout.write(json.dumps(tick(actor,host.pk)))
                if options['action']=='tick': return
                close_old_connections()
                time.sleep(10)
            except KeyboardInterrupt:
                self.stdout.write('ONBOARDING_STOPPED_NO_TERMINALS_CLOSED')
                return
            except (OperationalError,InterfaceError):
                close_old_connections()
                if options['action']=='tick': raise CommandError('ONBOARDING_STORAGE_UNAVAILABLE') from None
                self.stdout.write('ONBOARDING_STORAGE_UNAVAILABLE_RETRYING')
                time.sleep(10)
            except (ObjectDoesNotExist,PermissionDenied,ValidationError):
                raise CommandError('ONBOARDING_CONFIGURATION_REQUIRES_REVIEW') from None
