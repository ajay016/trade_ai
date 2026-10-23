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
    linked=unseal(path,secret).get('linked_entries',False)
    ledger=unseal(path,secret).get('group_ledger')
    expected=broker.path.stem+'.groups.concurrent.json'
    if ledger not in (None,expected):raise ValueError('P2_GROUP_CONCURRENCY_APPROVAL_INVALID')
    if type(linked) is not bool:raise ValueError('P2_GROUP_CONCURRENCY_APPROVAL_INVALID')
    def guard():
        if (checked()!=limit or broker.max_active_groups!=limit or
                unseal(path,secret).get('linked_entries',False)!=linked or
                unseal(path,secret).get('group_ledger')!=ledger or
                broker.linked_entries_enabled!=linked):
            raise ValueError('P2_GROUP_CONCURRENCY_APPROVAL_CHANGED')
    broker.max_active_groups=limit
    broker.linked_entries_enabled=linked
    if ledger:
        broker.group_reservation_path=broker.path.with_name(ledger)
        if not broker.group_reservation_path.is_file():raise ValueError('P2_GROUP_MIGRATION_MISSING')
    broker.concurrency_guard=guard
    from trading_app.p2.demo.group_capacity import configure_capacity
    configure_capacity(broker,path,secret)
