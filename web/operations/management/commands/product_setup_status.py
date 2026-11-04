import json
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management.base import BaseCommand,CommandError
from django.test.client import RequestFactory
from operations.setup_status import inventory


class Command(BaseCommand):
    help='Read-only, paginated account setup inventory. Does not connect MT5 or start workers.'

    def add_arguments(self,parser):
        parser.add_argument('--owner',required=True)
        parser.add_argument('--page',type=int,default=1)
        parser.add_argument('--search',default='')

    def handle(self,*args,**options):
        try:
            actor=get_user_model().objects.get(username=options['owner'])
            request=RequestFactory().get('/controllers/setup/',{'page':options['page'],'search':options['search']})
            result=inventory(actor,request)
        except (get_user_model().DoesNotExist,PermissionDenied,ValueError) as exc:
            raise CommandError('Owner access and valid table query required') from None
        self.stdout.write(json.dumps(result))
