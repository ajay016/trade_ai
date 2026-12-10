"""Account permissions reported by MT5, independent of terminal preferences."""

PERMISSION_MESSAGES = {
    'ACCOUNT_BROKER_TRADING_DISABLED': (
        'Broker trading permission required',
        'The previous MT5 check recorded only a combined permission result. Check the connection again for the individual permissions.'),
    'ACCOUNT_MT5_TRADE_DISABLED': (
        'MT5 has disabled trading for this login.',
        'Expert Advisor permission is on, but the account trading permission is off. Ask your broker why account trading is disabled for this login.'),
    'ACCOUNT_MT5_EXPERT_DISABLED': (
        'MT5 has disabled automated trading for this login.',
        'Account trading is allowed. Ask your broker to enable Expert Advisor trading for this account.'),
    'ACCOUNT_MT5_BOTH_DISABLED': (
        'MT5 has disabled both trading permissions for this login.',
        'Account trading and Expert Advisor trading are both off. Check this account’s trading access with your broker.'),
    'ACCOUNT_MT5_PERMISSION_UNKNOWN': (
        'MT5 did not confirm both trading permissions.',
        'Check the connection again to refresh this account’s trading permissions.'),
}


def permission_facts(account):
    allowed = getattr(account, 'trade_allowed', None)
    expert = getattr(account, 'trade_expert', None)
    return dict(trade_allowed=allowed, trade_expert=expert,
                broker_trading_allowed=allowed is True and expert is True)


def permission_error(facts):
    if 'trade_allowed' not in facts and 'trade_expert' not in facts:
        return None if facts.get('broker_trading_allowed') is True else 'ACCOUNT_BROKER_TRADING_DISABLED'
    allowed, expert = facts.get('trade_allowed'), facts.get('trade_expert')
    if type(allowed) is not bool or type(expert) is not bool:
        return 'ACCOUNT_MT5_PERMISSION_UNKNOWN'
    if not allowed:
        return 'ACCOUNT_MT5_TRADE_DISABLED' if expert else 'ACCOUNT_MT5_BOTH_DISABLED'
    return None if expert else 'ACCOUNT_MT5_EXPERT_DISABLED'
