import json
from django.core.management.base import BaseCommand
from accounts.mail_check import check


class Command(BaseCommand):
    help='Verify configured SMTP TLS/authentication; sends no email.'

    def handle(self,*args,**options):
        self.stdout.write(json.dumps(check()))
