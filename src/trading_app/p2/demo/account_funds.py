"""Account observations may be signed; new entries still require funding."""


def require_entry_equity(snapshot):
    from .native_broker import signed
    # Zero broker-required margin does not make an unfunded account eligible.
    equity = signed(snapshot.get('equity_usd', snapshot.get('equity')))
    if equity <= 0:
        raise ValueError('P2_ACCOUNT_EQUITY_NOT_POSITIVE')


def require_entry_funds(snapshot):
    from .native_broker import signed
    require_entry_equity(snapshot)
    free = signed(snapshot.get('margin_free', snapshot.get('free_margin')))
    if free < 0:
        raise ValueError('P2_ACCOUNT_FREE_MARGIN_NEGATIVE')
