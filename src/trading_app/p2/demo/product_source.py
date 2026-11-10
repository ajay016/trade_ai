"""MT5 data for either registered account mode, with an exact identity and symbol."""
from trading_app.p2.shadow.quote_capture import LocalMT5Source, CaptureError, AccountInfoUnavailable
from trading_app.p2.storage.journal import utcnow


class ProductMT5Source(LocalMT5Source):
    def __init__(self, settings, *, module=None, clock=utcnow, source_clock='utc', environment='demo'):
        if (not settings.allow_real_mt5 or settings.account_type!='demo' or settings.canonical_symbol!='XAUUSD'
                or not settings.mt5_terminal_path or not settings.broker_server or not settings.broker_symbol
                or source_clock not in ('utc','icmarkets-server') or environment not in ('demo','live')):
            raise CaptureError('PRODUCT_SOURCE_CONFIG_INVALID')
        if module is None:
            import MetaTrader5 as module
        self.module,self.settings,self.clock=module,settings,clock
        self.source_clock=source_clock
        self.environment=environment
        self._account_token=None

    def check_identity(self):
        terminal=self.module.terminal_info()
        if terminal is None or not getattr(terminal,'connected',False):
            # Cached account data does not prove the broker connection is alive.
            raise AccountInfoUnavailable()
        account=self.module.account_info()
        if account is None:raise AccountInfoUnavailable()
        if (account.server!=self.settings.broker_server or account.trade_mode!=(2 if self.environment=='live' else 0) or account.currency!='USD'
                or account.margin_mode!=2 or not account.login):
            raise CaptureError('P2_MT5_IDENTITY_MISMATCH')
        if self._account_token is not None and self._account_token!=account.login:
            raise CaptureError('P2_MT5_IDENTITY_CHANGED')
        self._account_token=account.login
        return account

    def specification(self):
        self.check_identity()
        symbol=self.module.symbol_info(self.settings.broker_symbol)
        if symbol is None:raise CaptureError('P2_MT5_SYMBOL_UNAVAILABLE')
        known_ic=(self.settings.broker_name=='ICMarkets' and self.settings.broker_symbol=='XAUUSD')
        if not known_ic and getattr(symbol,'currency_base',None)!='XAU':
            raise CaptureError('P2_MT5_GOLD_CONTRACT_UNVERIFIED')
        return dict(super().specification(),account_type=self.environment)
