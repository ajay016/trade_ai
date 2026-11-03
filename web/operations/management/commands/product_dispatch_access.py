import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from operations.enrollment import account_access
from operations.entry_access import dispatch_checks


class Command(BaseCommand):
    help='Read-only entry/management prerequisites. Does not start a worker or grant execution.'

    def add_arguments(self,parser):
        parser.add_argument('--user',required=True)
        parser.add_argument('--account',required=True)
        parser.add_argument('--operation',choices=['entry','management','cancel','replacement_close'],default='entry')
        parser.add_argument('--worker')
        parser.add_argument('--epoch',type=int)

    def handle(self,*args,**options):
        try:
            actor=get_user_model().objects.get(username=options['user'])
            account_access(actor,options['account'])
            result=dispatch_checks(options['account'],operation=options['operation'],worker_id=options['worker'],epoch=options['epoch'])
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,ValueError):
            raise CommandError('Account access or prerequisites unavailable') from None
        self.stdout.write(json.dumps(result))
