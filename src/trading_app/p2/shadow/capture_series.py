"""Bounded chronological composition; replay the inputs, never trust saved P&L."""

from decimal import Decimal

from trading_app.p2.shadow.inputs import fingerprint, timestamp, validate_quotes
from trading_app.p2.shadow.scenario import bound_assumptions


def combine(captures, quote_batches, provider):
    if not 1 <= len(captures) <= 24 or len(captures) != len(quote_batches):
        raise ValueError('P2_SERIES_CAPTURE_LIMIT')
    if len({c['run_id'] for c in captures}) != len(captures):
        raise ValueError('P2_SERIES_DUPLICATE_RUN')
    first = captures[0]
    plans, windows, boundaries, quotes = [], [], [], []
    for index, (cap, batch) in enumerate(zip(captures, quote_batches)):
        if (cap.get('broker', 'ICMarkets'), cap.get('broker_symbol', 'XAUUSD')) != (first.get('broker', 'ICMarkets'), first.get('broker_symbol', 'XAUUSD')):
            raise ValueError('P2_SERIES_BROKER_MISMATCH')
        start, end = timestamp(cap['started_at']), timestamp(cap['ended_at'] or cap['started_at'])
        if end < start or cap['quote_provenance'] != 'LIVE_CAPTURE':
            raise ValueError('P2_SERIES_CAPTURE_INVALID')
        if any(Decimal(v) != Decimal(first['measured_symbol_facts'][k])
               for k, v in cap['measured_symbol_facts'].items()) or cap['source_clock'] != first['source_clock']:
            raise ValueError('P2_SERIES_BROKER_FACTS_CHANGED')
        policy = bound_assumptions(cap, provider)
        plans.append(cap['scenario_binding']['plan'] if policy else None)
        if plans[-1] != plans[0]:
            raise ValueError('P2_SERIES_SETTINGS_CHANGED')
        if index:
            prior = captures[index - 1]
            previous_end = timestamp(prior['ended_at'] or prior['started_at'])
            if start < previous_end:
                raise ValueError('P2_SERIES_OVERLAP_OR_ORDER')
            boundaries.append({'after_run': prior['run_id'], 'before_run': cap['run_id'],
                               'unrecorded_seconds': (start - previous_end).total_seconds()})
        windows.append([cap['started_at'], cap['ended_at'] or cap['started_at']])
        validate_quotes(batch)
        for quote in batch:
            if not start <= timestamp(quote.received_at) <= end:
                raise ValueError('P2_SERIES_QUOTE_OUTSIDE_CAPTURE')
            if quotes and (quote.to_dict() | {'received_at':quotes[-1].received_at}) == quotes[-1].to_dict():
                continue  # Only an identical boundary delivery is a duplicate.
            quotes.append(quote)
            if len(quotes) > 100000:
                raise ValueError('P2_SERIES_QUOTE_LIMIT')
    validate_quotes(quotes)  # Regressing/conflicting source times never get sorted away.
    aggregate = dict(first)
    for key in ('spread_min','spread_max','raw_snapshot_spread_min','raw_snapshot_spread_max',
                'quote_age_seconds_min','quote_age_seconds_max','max_observed_quote_gap_seconds',
                'duplicate_snapshots','status'):
        aggregate.pop(key, None)  # Per-run measurements remain in series_runs, not mislabelled as series totals.
    aggregate.update(run_id='SERIES', started_at=first['started_at'], ended_at=captures[-1]['ended_at'],
                     capture_digest=fingerprint([c['capture_digest'] for c in captures]),
                     quote_fingerprint=fingerprint([q.to_dict() for q in quotes]),
                     quotes_exported=all(c['quotes_exported'] for c in captures),
                     issues=sorted({issue for c in captures for issue in c['issues']}),
                     samples=sum(c['samples'] for c in captures), distinct_quotes=len(quotes),
                     series_runs=captures, receipt_windows=windows, capture_boundaries=boundaries,
                     state='STOPPED' if all(c['state']=='STOPPED' for c in captures) else 'INCOMPLETE',
                     coverage='EXPLICIT_CAPTURE_SERIES_SAMPLED_QUOTES_WITH_VISIBLE_GAPS')
    # The same frozen parameters must exist in EVERY member. Coverage dates now
    # span the series, but no entry from an unrecorded receipt window is selected.
    assumptions = bound_assumptions(aggregate, provider)
    return aggregate, quotes if aggregate['quotes_exported'] else [], assumptions
