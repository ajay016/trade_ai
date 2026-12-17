"""Repeat a local, simulated checkout and read-only account setup from scratch."""
from hashlib import sha256
from time import monotonic, sleep

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError

from accounts.models import AuthenticationAudit, LoginAttempt, RootAuthenticator
from billing.gateway_models import CryptoCheckout, CryptoEvent, CryptoPayment
from billing.models import BillingAudit, BillingNotice, CustomerAccessGrant, Invoice, Subscription
from operations.models import (AccountManifestCleanup, AccountRuntimeControl, ExecutionCommand, TerminalCleanup,
                               TerminalPreparation, TerminalSlot, TerminalTransfer)
from trading.account_removal import confirm_removal
from trading.models import ExnessClientClaim, TradingAccount


def require_local():
    db = connection.settings_dict
    if not (settings.LOCAL_COMPOSE_CONTAINER and settings.DEBUG
            and settings.NOWPAYMENTS_ENVIRONMENT == 'sandbox'
            and db['NAME'] == 'product_platform' and db['HOST'] == 'host.docker.internal'):
        raise CommandError('Only available in the local Docker development project with sandbox payments.')


def single(query):
    rows = list(query.select_for_update()[:2])
    if len(rows) != 1:
        raise CommandError(f'Expected exactly one eligible {query.model._meta.verbose_name}. No reset performed.')
    return rows[0]


def checked(email):
    user = single(get_user_model().objects.filter(email__iexact=email))
    if user.is_staff or user.is_superuser or user.groups.exists() or user.user_permissions.exists():
        raise CommandError('Staff and privileged profiles cannot be reset.')
    grant = single(CustomerAccessGrant.objects.filter(Q(tester=user) | Q(email__iexact=email)))
    sub = single(Subscription.objects.filter(owner=user))
    invoice = single(Invoice.objects.filter(subscription=sub))
    item = single(CryptoCheckout.objects.filter(invoice=invoice))
    if (grant.kind != CustomerAccessGrant.SANDBOX or grant.tester_id != user.pk
            or grant.email.lower() != email or item.tester_grant_id != grant.pk
            or item.provider != 'nowpayments' or item.environment != 'sandbox' or item.state != 'test_settled'
            or invoice.payment_reference != 'sandbox:' + str(item.pk) or not invoice.paid_at
            or invoice.manual_payments.exists() or invoice.payment_quotes.exists()
            or CryptoPayment.objects.filter(checkout=item).exclude(environment='sandbox').exists()
            or CryptoEvent.objects.filter(checkout=item).exclude(environment='sandbox').exists()
            or not BillingAudit.objects.filter(subscription=sub, action='sandbox_settlement',
                                               reason='Owner simulated payment').exists()):
        raise CommandError('Requires one owner-simulated sandbox invoice with no other payment evidence.')
    claims = ExnessClientClaim.objects.filter(owner=user)
    if user.conflicting_exness_claims.exists() or claims.filter(conflicting_profiles__isnull=False).exists():
        raise CommandError('A shared partner claim requires review.')
    return user, grant, sub, invoice, item


def erase_profile(user, grant, sub, invoice, item):
    email = user.email.lower()
    for session in Session.objects.iterator():
        data = session.get_decoded()
        if (data.get('_auth_user_id') == str(user.pk) or
                (not data.get('_auth_user_id') and isinstance(data.get('signup_proof'), list)
                 and data['signup_proof'][:1] == [str(user.public_id)])):
            session.delete()
    keys = ['email:' + email] + [f'{name}:user:{value.lower()}'
        for name in ('identity','web_login','web_mfa','admin') for value in (email, user.username)]
    LoginAttempt.objects.filter(key__in=[sha256(key.encode()).hexdigest() for key in keys]).delete()
    CryptoEvent.objects.filter(checkout=item, environment='sandbox').delete()
    CryptoPayment.objects.filter(checkout=item, environment='sandbox').delete()
    item.delete()
    BillingNotice.objects.filter(invoice=invoice).delete()
    invoice.access_intervals.all().delete()
    BillingAudit.objects.filter(subscription=sub).delete()
    invoice.delete()
    sub.delete()
    grant.delete()
    AuthenticationAudit.objects.filter(user=user).delete()
    RootAuthenticator.objects.filter(user=user).delete()
    ExnessClientClaim.objects.filter(owner=user).delete()
    user.delete()


class Command(BaseCommand):
    help = 'Remove a local simulated tester and wait for its private MT5 cleanup. Preview by default.'

    def add_arguments(self, parser):
        parser.add_argument('email')
        parser.add_argument('--delete', action='store_true')

    def handle(self, email, delete=False, **options):
        require_local()
        email = email.strip().lower()
        with transaction.atomic():
            user, grant, sub, invoice, item = checked(email)
            identity = user.public_id, grant.pk, sub.pk, invoice.pk, item.pk
            accounts = list(TradingAccount.objects.select_for_update().filter(owner=user))
            if (len(accounts) > 1 or AccountRuntimeControl.objects.filter(account__in=accounts).exists()
                    or ExecutionCommand.objects.filter(account__in=accounts).exists()
                    or TerminalTransfer.objects.filter(account__in=accounts).exists()
                    or TerminalPreparation.objects.filter(account__in=accounts, code='EXISTING_OBSERVER_PREPARED').exists()):
                raise CommandError('Only a single test account without activation, transfers or imported terminals is eligible.')
            slots = set(TerminalPreparation.objects.filter(account__in=accounts).values_list('slot_id', flat=True))
            slots.update(TerminalCleanup.objects.filter(owner=user).values_list('slot_id', flat=True))
            self.stdout.write(f'Local sandbox tester {email}, {len(accounts)} accounts, {len(slots)} terminal slots.')
            if not delete:
                return 'Preview only. Add --delete to remove the test profile and its simulated payment.'
            for account in accounts:
                confirm_removal(user, account, account.label)
        started = monotonic()
        next_update = started + 10
        while (TradingAccount.objects.filter(owner=user).exists() or TerminalCleanup.objects.filter(owner=user).exists()
               or AccountManifestCleanup.objects.filter(owner=user).exists()
               or TerminalSlot.objects.filter(pk__in=slots).exists()):
            now = monotonic()
            if now >= started + 600:
                raise CommandError('Cleanup still pending. The slot is protected. Check the server and rerun the same command.')
            if now >= next_update:
                job = TerminalCleanup.objects.filter(owner=user).select_related('slot__host').first()
                if job:
                    stage = ('Retrying terminal or file removal' if job.issue == 'files'
                             else 'Waiting for terminal cleanup confirmation')
                    stage += ' on ' + job.slot.host.name
                elif AccountManifestCleanup.objects.filter(owner=user).exists():
                    stage = 'Waiting for account file removal'
                else:
                    stage = 'Removing the trading account'
                self.stdout.write(f'{stage} ({int(now - started)}s). Please keep this window open.')
                self.stdout.flush()
                next_update = now + 20
            sleep(1)
        try:
            with transaction.atomic():
                user, grant, sub, invoice, item = checked(email)
                if (identity != (user.public_id, grant.pk, sub.pk, invoice.pk, item.pk)
                        or TradingAccount.objects.filter(owner=user).exists()
                        or AccountManifestCleanup.objects.filter(owner=user).exists()
                        or TerminalCleanup.objects.filter(owner=user).exists()):
                    raise CommandError('The profile changed during cleanup. Reset stopped.')
                erase_profile(user, grant, sub, invoice, item)
        except ProtectedError as exc:
            raise CommandError('Other protected records exist. Profile removal rolled back.') from exc
        return 'Test customer removed. No account or terminal cleanup remains for this customer.'
