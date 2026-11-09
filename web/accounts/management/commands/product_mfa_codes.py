"""Optional console equivalent of Profile → Security; never accepts secrets as arguments."""
from getpass import getpass
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.test.client import RequestFactory
from accounts.models import User, RootAuthenticator
from accounts.admin_throttle import reserve_attempt
from accounts.recovery import generate_codes


class Command(BaseCommand):
    help = 'Generate replacement MFA backup codes after password and fresh authenticator verification.'

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)

    def handle(self, *args, **options):
        user = User.objects.filter(username=options['username'], is_active=True).first()
        if not user:
            raise CommandError('Active user not found.')
        request = RequestFactory().post('/', REMOTE_ADDR='127.0.0.1')
        if not reserve_attempt(request, user.email, namespace='mfa_codes'):
            raise CommandError('Too many attempts. Wait 15 minutes.')
        device = RootAuthenticator.objects.filter(user=user, confirmed=True).first()
        if not device:
            raise CommandError('Sign in and verify an authenticator first.')
        try:
            codes = generate_codes(user, getpass('Password: '), getpass('Fresh authenticator code: '), str(device.version))
        except (ValidationError, ImproperlyConfigured) as exc:
            raise CommandError(str(exc)) from None
        self.stdout.write('Save these privately. Each works once. All previous backup codes are invalid.')
        for code in codes:
            self.stdout.write(code)
