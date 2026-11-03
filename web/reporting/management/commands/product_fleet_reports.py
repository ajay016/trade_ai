import json
import time
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist,PermissionDenied,ValidationError
from django.core.management.base import BaseCommand,CommandError
from django.db import OperationalError,InterfaceError,close_old_connections
from operations.models import WorkerHost
from operations.services import _root
from reporting.models import CollectionProgress
from reporting.fleet_collection import tick


class Command(BaseCommand):
    help='Read-only multi-account reporting; never starts MT5 or trading.'

    def add_arguments(self,parser):
        parser.add_argument('action',choices=['tick','run','status'])
        parser.add_argument('--owner',required=True)
        parser.add_argument('--host',required=True)

    def handle(self,*args,**options):
        while True:
            try:
                actor=get_user_model().objects.get(username=options['owner']);_root(actor)
                host=WorkerHost.objects.get(name=options['host'])
                if options['action']=='status':
                    rows=CollectionProgress.objects.filter(account__accountworker__slot__host=host).values(
                        'account_id','status','failure_count','covered_until','next_due_at')[:300]
                    self.stdout.write(json.dumps({'accounts':list(rows),'orders_sent':0},default=str));return
                self.stdout.write(json.dumps(tick(actor,host.pk)))
                if options['action']=='tick':return
                close_old_connections();time.sleep(5)
            except KeyboardInterrupt:
                self.stdout.write('FLEET_REPORTS_STOPPED_NO_TRADING_CHANGED');return
            except (OperationalError,InterfaceError):
                close_old_connections()
                if options['action']=='tick':raise CommandError('REPORTING_STORAGE_UNAVAILABLE') from None
                self.stdout.write('REPORTING_STORAGE_UNAVAILABLE_RETRYING');time.sleep(10)
            except (ObjectDoesNotExist,PermissionDenied,ValidationError):
                raise CommandError('FLEET_REPORTING_CONFIGURATION_REQUIRES_REVIEW') from None
