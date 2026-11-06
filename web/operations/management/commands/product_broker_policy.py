from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from operations.automation import install_broker_policy


class Command(BaseCommand):
    help='Validate and publish an account-independent policy for one broker template.'
    def add_arguments(self,parser):
        parser.add_argument('--owner',required=True)
        parser.add_argument('--template',required=True)
        parser.add_argument('--renew-while-active',action='store_true')
        parser.add_argument('--file',type=Path,required=True)
    def handle(self,*args,**options):
        try:
            actor=get_user_model().objects.get(username=options['owner'])
            with options['file'].open('rb') as source:
                preset=install_broker_policy(actor,options['template'],source.read(32769),renew=options['renew_while_active'])
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,OSError,ValueError) as exc:
            message=' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Policy file, template or owner unavailable.'
            raise CommandError(message) from None
        self.stdout.write(f'Published broker policy {preset.pk}. No worker started.')
