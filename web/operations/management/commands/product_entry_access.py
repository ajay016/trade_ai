import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from operations.enrollment import account_access
from operations.entry_access import entry_checks


class Command(BaseCommand):
    help='Read-only product entry prerequisites; never grants risk approval or sends orders.'

    def add_arguments(self,parser):
        parser.add_argument('--user',required=True)
        parser.add_argument('--account',required=True)
        parser.add_argument('--worker')
        parser.add_argument('--epoch',type=int)

    def handle(self,*args,**options):
        try:
            actor=get_user_model().objects.get(username=options['user'])
            account_access(actor,options['account'])
            result=entry_checks(options['account'],worker_id=options['worker'],epoch=options['epoch'])
        except (ObjectDoesNotExist,PermissionDenied,ValidationError):
            raise CommandError('Account access or prerequisites unavailable') from None
        self.stdout.write(json.dumps(result))
