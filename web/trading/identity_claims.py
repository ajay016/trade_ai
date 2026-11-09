"""Short-lived global draft reservations; successful broker proof is authoritative."""
import hashlib
import hmac
import json
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone
from .models import TradingAccount, AccountIdentityClaim


def lock_server(server):
    # Same lock as enrollment's alias check, shared by every owner and broker label.
    key=int.from_bytes(hashlib.sha256(('verified-mt5-server:'+server.strip().casefold()).encode()).digest()[:8],'big',signed=True)
    with connection.cursor() as cursor:cursor.execute('SELECT pg_advisory_xact_lock(%s)',[key])


def key_for(server, login):
    value=json.dumps(['mt5-server-login',server.strip().casefold(),str(int(login))]).encode()
    return hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),value,hashlib.sha256).hexdigest()


def reserve_key(server, login, *, now=None):
    """Caller must hold an atomic transaction until it assigns the claim."""
    lock_server(server)
    key=key_for(server,login)
    now=now or timezone.now()
    claim=AccountIdentityClaim.objects.select_for_update().filter(pk=key).first()
    if claim and (claim.verified or claim.expires_at and claim.expires_at>now):
        raise ValidationError('This MT5 server and login are already registered or being verified. An unfinished reservation expires after 15 minutes. Contact support if you own an account already verified elsewhere.')
    # Existing verified accounts predate claims. Compare with each stored broker
    # label so changing the public broker name cannot bypass global uniqueness.
    for broker, identity in TradingAccount.objects.filter(server__iexact=server.strip(),identity_fingerprint__isnull=False).values_list('broker','identity_fingerprint'):
        value=json.dumps([broker.strip().casefold(),server.strip().casefold(),str(int(login))]).encode()
        expected=hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),value,hashlib.sha256).hexdigest()
        if hmac.compare_digest(expected,identity):
            raise ValidationError('This MT5 server and login are already registered.')
    return key


def assign(key, account, *, now=None):
    AccountIdentityClaim.objects.update_or_create(key=key,defaults=dict(account=account,verified=False,expires_at=(now or timezone.now())+timedelta(minutes=15)))


def verify(account):
    """Broker proof wins over an expired/unverified reservation, never a verified one."""
    if not account.identity_claim_key:
        return  # Legacy verified identities retain their existing alias/unique checks.
    lock_server(account.server)
    claim=AccountIdentityClaim.objects.select_for_update().filter(pk=account.identity_claim_key).first()
    if claim and claim.verified and claim.account_id!=account.pk:
        raise ValidationError('Account identity already verified')
    AccountIdentityClaim.objects.update_or_create(key=account.identity_claim_key,defaults=dict(account=account,verified=True,expires_at=None))
