"""Post-outage proof for isolated acceptance; a live PID is not readiness."""
from datetime import datetime


def ready_report(value, account_id, restored, now, lease_epoch):
    try:
        stamp=datetime.fromisoformat(value['heartbeat_at'])
        return (value['account_id']==str(account_id) and value['state']=='RUNNING'
            and not value.get('last_error') and type(value['epoch']) is int
            and value['epoch']==lease_epoch and lease_epoch>0
            and stamp.tzinfo is not None and restored<=stamp<=now
            and (now-stamp).total_seconds()<=45)
    except (KeyError,TypeError,ValueError):
        return False


def validate_outage(seconds, setup_only):
    # This longer outage is a flat-account exercise, never an implicit order test.
    if type(seconds) is not int or seconds not in (0,90,180):
        raise ValueError('Choose 0, 90 or 180 seconds for the isolated gateway outage.')
    if seconds and not setup_only:
        raise ValueError('The longer gateway outage requires --setup-only (no signal orders).')
    return seconds


def no_order_proof(before, after, counts_before, counts_after, exposure):
    """Assert observed evidence, not a hard-coded 'orders_sent=0' label."""
    if (before!=after or counts_before!=counts_after or not exposure
            or any(p.get('positions')!=0 or p.get('pending')!=0 for p in exposure)):
        raise RuntimeError('No-order recovery evidence changed or exposure is not flat')
    return dict(native_attempts_unchanged=True,grant_and_delivery_counts_unchanged=True,
                broker_flat=True,orders_sent=0)
