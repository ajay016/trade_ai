"""Account-bound independent-group policy loading. No adoption or order commands."""
from trading_app.p2.demo.controller import unseal

POLICY='INDEPENDENT_GROUPS_V1'


def configure(broker, path, secret):
    """An absent policy preserves single-group operation and all old digests.

    Adoption/migration is deliberately separate: existing reservation bindings
    cannot silently change while owned exposure or uncertain attempts remain.
    """
    if not path.exists():return
    def checked():
        value=unseal(path,secret)
        count=value.get('max_groups')
        if (value.get('policy')!=POLICY or value.get('scope')!='owner_demo' or
                value.get('account_key')!=broker.account_key() or
                value.get('settings_digest')!=broker.settings.digest or
                value.get('gross_risk_limit_usd')!=broker.settings.max_combined_risk_usd or
                type(count) is not int or count<2):
            raise ValueError('P2_GROUP_CONCURRENCY_APPROVAL_INVALID')
        return count
    limit=checked()
    def guard():
        if checked()!=limit or broker.max_active_groups!=limit:
            raise ValueError('P2_GROUP_CONCURRENCY_APPROVAL_CHANGED')
    broker.max_active_groups=limit
    broker.concurrency_guard=guard
