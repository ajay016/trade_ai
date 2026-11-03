from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from accounts.models import User
from accounts.mfa import enroll_root


class Command(BaseCommand):
    help = "Provision owner TOTP locally; the output is a private authenticator setup secret"

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--confirm-reset", action="store_true")
        parser.add_argument("--reason", default="")
        parser.add_argument("--status", action="store_true", help="Show enrollment state without printing or changing a secret")

    def handle(self, *args, **options):
        try:
            user=User.objects.get(username=options["username"])
            if options['status']:
                from accounts.models import RootAuthenticator
                import json
                if not user.is_active or not user.is_superuser:raise ValidationError('Active owner required')
                device=RootAuthenticator.objects.filter(user=user).first()
                self.stdout.write(json.dumps({'status':'CONFIRMED' if device and device.confirmed else
                    'AWAITING_FIRST_CODE' if device else 'NOT_ENROLLED','secret_disclosed':False}))
                return
            secret=enroll_root(user,reset=options["confirm_reset"],reason=options["reason"])
        except (User.DoesNotExist, ValidationError) as exc:
            raise CommandError(str(exc)) from None
        self.stdout.write("PRIVATE: enter this setup key in your authenticator app (time based, 6 digits, 30 seconds). Do not share or commit it.")
        self.stdout.write(secret)
        self.stdout.write("Use the generated six-digit code with your password. Reset invalidates existing root MFA sessions.")
