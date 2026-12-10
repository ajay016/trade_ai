"""Bounded quote reads and non-secret rejection evidence; never retry orders."""
from trading_app.p2.shadow.inputs import timestamp


class DecisionRejected(ValueError):
    def __init__(self,code,diagnostics):
        super().__init__(code)
        self.diagnostics=diagnostics


class OwnerEntriesStopped(ValueError):
    """The gateway explicitly refused this entry before a native send."""
    def __init__(self):
        super().__init__('OWNER_ENTRIES_STOPPED')


class NoSendQuoteMove(ValueError):
    """Native adapter proof: price check failed before its durable send intent."""
    def __init__(self, diagnostics=None):
        self.diagnostics = diagnostics or {}
        super().__init__('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')


def require_fresh_snapshot(snapshot, settings, now):
    """Recheck age after slow preview work without rebuilding order requests."""
    age = (now - timestamp(snapshot['quote_at'])).total_seconds()
    if not 0 <= age <= float(settings.max_quote_age_seconds):
        raise DecisionRejected('P2_DEMO_STALE_QUOTE', {
            'quote_at': snapshot['quote_at'], 'quote_age_seconds': age,
            'max_quote_age_seconds': float(settings.max_quote_age_seconds),
            'bid': snapshot['bid'], 'ask': snapshot['ask']})
    return age


def retry_unsent_check(check, validate, sleep, clock, rejections, stage):
    """Retry a read-only check, never a callback that submits or manages orders.

    Each callback is read-only entry or management preparation. Keep the original
    message deadline and a hard bound even if the clock stalls. Non-quote
    failures propagate unchanged; stale quotes do not grant risk exceptions.
    """
    for attempt in range(100):
        validate()
        try:
            result = check()
        except ValueError as error:
            if str(error) != 'P2_DEMO_STALE_QUOTE':
                raise
            rejections.append(dict(stage=stage, at=clock().isoformat(),
                native_send_attempted=False, reason=str(error),
                diagnostics=getattr(error, 'diagnostics', {})))
            if attempt == 99:
                raise DecisionRejected('P2_DEMO_QUOTE_RETRY_EXHAUSTED',
                                       {'stage': stage, 'refresh_attempts': 100}) from error
            sleep(0.1)
            continue
        validate()  # A slow read/check must not extend receipt/publication age.
        return result


def quote_facts(source,max_age,require_fresh,sleep):
    initial=None
    for attempt in range(11):
        quote=source.poll(); settled=False
        if quote['quality']=='SOURCE_TIME_FUTURE':
            ahead=(timestamp(quote['event_at'])-source.clock()).total_seconds()
            if 0<ahead<=1:
                sleep(ahead+0.01)
            settled=ahead<=1 and 0<=(source.clock()-timestamp(quote['event_at'])).total_seconds()<=max_age
        age=(source.clock()-timestamp(quote['event_at'])).total_seconds() if quote['event_at'] else None
        quality='OK' if settled else quote['quality']
        # The general recorder may allow old ticks. Execution uses the approved
        # demo age independently; do not mislabel its stale quote as tradable.
        if quality=='OK' and age is not None and age>max_age:
            quality='STALE_QUOTE'
        details={'quote_at':quote['event_at'],'quote_received_at':quote['received_at'],
                 'bid':quote['bid'],'ask':quote['ask'],'quote_age_seconds':age,
                 'max_quote_age_seconds':max_age,'quote_quality':quality,'refresh_reads':attempt}
        if initial is None: initial=dict(details)
        details['initial_quote_age_seconds']=initial['quote_age_seconds']
        details['initial_quote_at']=initial['quote_at']
        if quality=='STALE_QUOTE' and require_fresh and attempt<10:
            # At most one second of planned waiting. Poll current quotes only;
            # never reconstruct a live executable quote from historical ticks.
            sleep(0.1)
            continue
        if quality!='OK' and not (not require_fresh and quality=='STALE_QUOTE'):
            raise DecisionRejected('P2_DEMO_'+quality,details)
        return {'quote_at':quote['event_at'],'quote_received_at':quote['received_at'],
                'quote_quality_at_receipt':quote['quality'],'quote_quality':quality,
                'bid':quote['bid'],'ask':quote['ask']},details
    raise AssertionError('bounded quote loop must return or reject')
