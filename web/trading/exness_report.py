"""Read the first-level Exness partner report. Credentials never leave the configured Exness host."""
import base64
import hashlib
import hmac
import http.client
import json
import time
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from django.conf import settings
from django.views.decorators.debug import sensitive_variables


class ReportUnavailable(Exception):
    pass


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


@sensitive_variables()
def read_page(offset, timeout, *, limit=100):
    hosts = {'https://api.exness.com': 'api.exness.com', 'https://api.exness-api.com': 'api.exness-api.com'}
    host = hosts.get(settings.EXN_API_BASE_URL)
    if not host or not settings.EXN_API_KEY or not settings.EXN_PRIVATE_KEY:
        raise ReportUnavailable('configuration')
    path = f'/v1/partnership/reports/clients/accounts?limit={limit}&offset={offset}'
    timestamp = time.time_ns() // 1_000_000
    payload = json.dumps(dict(api_key=settings.EXN_API_KEY, idempotency_key='', timestamp=timestamp,
        sign_version=1, method='GET', path=path, body_hash=encode(hashlib.sha256(b'').digest())),
        separators=(',', ':')).encode()
    conn = http.client.HTTPSConnection(host, timeout=timeout)
    try:
        try:
            secret = bytes.fromhex(settings.EXN_PRIVATE_KEY)
        except ValueError:
            raise ReportUnavailable('signing_key') from None
        if len(secret) not in (32, 64):
            raise ReportUnavailable('signing_key')
        signature = Ed25519PrivateKey.from_private_bytes(secret[:32]).sign(payload)
        conn.request('GET', path, headers={'EXN-API-KEY': settings.EXN_API_KEY, 'EXN-TIMESTAMP': str(timestamp),
            'EXN-SIGN-VERSION': '1', 'EXN-DATA': encode(payload), 'EXN-SIGN': encode(signature),
            'Accept': 'application/json'})
        response = conn.getresponse()
        if response.status != 200:
            reason = {401: 'authentication', 403: 'access', 429: 'rate_limit'}.get(response.status, 'provider')
            raise ReportUnavailable(reason)
        data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise ReportUnavailable
        return json.loads(data)
    except (OSError, http.client.HTTPException):
        raise ReportUnavailable('network') from None
    except ValueError:
        raise ReportUnavailable('response') from None
    finally:
        conn.close()


def lookup(account):
    # A permanent claim can only use the fingerprint already proved by MT5.
    return lookup_fingerprint(account.broker, account.server, account.identity_fingerprint)


def lookup_fingerprint(broker, server, fingerprint):
    """Compare locally against the full signed report. Never send a customer login."""
    if not fingerprint:
        raise ReportUnavailable('missing_identity')
    secret = settings.ACCOUNT_FINGERPRINT_KEY.encode()
    prefix = [broker.strip().casefold(), server.strip().casefold()]
    offset = 0
    total = None
    found = set()
    deadline = time.monotonic() + 15
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ReportUnavailable
        page = read_page(offset, min(5, remaining))
        if not isinstance(page, dict) or not isinstance(page.get('totals'), dict):
            raise ReportUnavailable
        rows, count = page.get('data'), page['totals'].get('count')
        if not isinstance(rows, list) or type(count) is not int or count < 0 or len(rows) > 100:
            raise ReportUnavailable
        if (total is not None and count != total) or offset + len(rows) > count:
            raise ReportUnavailable
        total = count
        for row in rows:
            if not isinstance(row, dict) or 'platform' not in row:
                raise ReportUnavailable
            if str(row['platform']).lower() != 'mt5':
                continue
            login = str(row.get('client_account', ''))
            if not login.isascii() or not login.isdigit() or len(login) > 20:
                raise ReportUnavailable
            identity = json.dumps([*prefix, str(int(login))]).encode()
            if hmac.compare_digest(hmac.new(secret, identity, hashlib.sha256).hexdigest(), fingerprint):
                try:
                    found.add(UUID(str(row['client_uid'])))
                except (KeyError, ValueError):
                    raise ReportUnavailable from None
        offset += len(rows)
        if offset >= count:
            break
        if not rows:
            raise ReportUnavailable
    if len(found) > 1:
        raise ReportUnavailable
    return next(iter(found), None)
