import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist,PermissionDenied,ValidationError
from django.core.management.base import BaseCommand,CommandError
from django.core.serializers.json import DjangoJSONEncoder
from operations.services import _root
from operations.enrollment import account_access
from operations.native_authorization import approval_status


class Command(BaseCommand):
    help='Inspect account authorization evidence only; no activation or send command.'

    def add_arguments(self,parser):
        parser.add_argument('action',choices=['status'])
        parser.add_argument('--owner',required=True)
        parser.add_argument('--account',required=True)

    def handle(self,*args,**options):
        try:
            actor=get_user_model().objects.get(username=options['owner']);_root(actor)
            account=account_access(actor,options['account'])
            result=approval_status(account.pk)
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,ValueError):
            raise CommandError('Owner account access required') from None
        self.stdout.write(json.dumps(result,cls=DjangoJSONEncoder))
