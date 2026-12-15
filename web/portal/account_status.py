"""One account presentation for the directory, detail, connection and live updates."""
from hashlib import sha256
import re

from django.db.models import Case, When, Value
from django.utils import timezone
from operations.enrollment import connection_status, with_connection_status, TRANSIENT, PERMANENT, REFRESH_PENDING, PAUSED
from .templatetags.presentation import connection_label


def status_accounts(accounts):
    # A verification result can arrive before the setup notification is processed.
    # Read both records together without loading either set of encrypted credentials.
    return with_connection_status(accounts).select_related('pendingaccountsetup', 'partneradmission').defer(
        'pendingaccountsetup__protected_details').annotate(
            credentials_saved=Case(When(brokerenrollment__protected_secret__isnull=True, then=Value(False)),
                                   When(brokerenrollment__protected_secret=b'', then=Value(False)),
                                   default=Value(True)))


def login_snapshot(account, notice):
    row = getattr(account, 'brokerenrollment', None)
    job = getattr(account, 'pendingaccountsetup', None)
    code, verified = connection_status(account)
    setup = job.state if job else ''
    if setup == 'connected' or (verified and setup in ('verifying', 'attention')):
        setup = ''
    verified = verified and not setup and not notice.get('server_type_conflict')
    # A remote registration is saved before the first check is claimed. There
    # need not be a PendingAccountSetup when a slot was immediately available.
    queued = bool(not setup and code == 'CREDENTIALS_ENROLLED' and row.enabled and account.credentials_saved
                  and getattr(row.host, 'hostconnection', None))
    checking = queued or bool(row and row.lease_until and row.lease_until > timezone.now()) or code in (
        'REMOTE_VERIFICATION_PENDING', 'DEMO_LOGIN_CHECKING', 'LIVE_LOGIN_CHECKING', REFRESH_PENDING)
    retrying = bool(row and row.enabled and not checking and code in TRANSIENT and row.next_attempt_at
                    and setup not in ('waiting', 'cancelled', 'attention')
                    and (setup == 'verifying' or getattr(row.host, 'hostconnection', None)))
    if setup == 'verifying' and (code in PERMANENT or code == PAUSED):
        # The notification job can lag behind a definitive broker rejection.
        setup = ''
    proof = account.partner_feedback
    if notice.get('server_type_conflict'):
        label = 'Unverified registration'
    elif code == PAUSED:
        label = 'MT5 verification paused'
    elif retrying:
        label = 'MT5 connection retry scheduled'
    elif setup:
        label = job.display_state
    elif queued:
        label = 'MT5 login verification pending'
    elif checking and not verified:
        label = 'Verifying MT5 login'
    elif notice.get('verification_required'):
        label = 'MT5 login unverified'
    else:
        label = connection_label(code) if code else 'Setup required'
    # Refresh the connection form only when its underlying result changes.
    stamp = '|'.join((setup, code or '', str(checking), str(verified), proof['state'] if proof else '',
                      str(bool(notice.get('permission_restricted'))),
                      row.verified_at.isoformat() if row and row.verified_at else '',
                      row.next_attempt_at.isoformat() if row and row.next_attempt_at else ''))
    return dict(setup_state=job.display_state if setup else '', connection_label=label,
                retrying_login=retrying, partner_feedback=proof,
                login_verified=verified, connection_stamp=sha256(stamp.encode()).hexdigest()[:20],
                view_connection=bool(verified or setup or retrying or code == PAUSED or account.environment == 'live'),
                setup_pending=setup in ('waiting', 'verifying'),
                checking_login=checking or (setup == 'verifying' and not retrying))


def account_message(message):
    """Keep operational failures in diagnostics, including unexpected service errors."""
    if re.search(r'(?i:\b(?:workers?|windows|hosts?|machines?|gateways?|heartbeats?|terminals?|leases?|'
                 r'publishers?|nodes?|processes|provisioning|infrastructure)\b)|\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b',
                 message):
        return 'We couldn’t complete this request. Please check your account status and contact support if this continues.'
    return message


def card_activity(state):
    """Keep private runtime observations in the operations tools."""
    card = {key: state[key] for key in ('account_id', 'activated', 'execution_connected',
            'resume_pending', 'state', 'message', 'partner_feedback', 'access_notice')}
    card['state'] = {
        'Waiting for worker': 'Starting trading',
        'Waiting for gateway': 'Recovering connection',
        'Waiting for Telegram publisher': 'Waiting for signal feed',
        'No signal route': 'Waiting for signal access',
    }.get(state['state'], state['state'])
    if state['state'] == 'Waiting for worker' and not state['message']:
        card['message'] = 'We’re confirming your trading status. This page updates automatically.'
    if state['state'] == 'Waiting for Telegram publisher':
        card['message'] = 'Your account is connected. We’ll resume checking signals when they’re available.'
    return card
