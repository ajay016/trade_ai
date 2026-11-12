"""Reviewed channel clauses, including conditions that are NOT market orders.

No loose substring extraction: an unmatched clause invalidates the whole message
in the caller. Keeping conditions explicit prevents apparent parser coverage from
silently authorizing a different trade action.
"""
import re

from trading_app.p2.signals.parser import NUMBER


def reviewed_clause(line, lines):
    """Return operation kwargs, [] for a reviewed annotation, or None if unknown."""
    close_entry = re.fullmatch(r'CLOSE NOW ('+NUMBER+r') AT ENTRY', line)
    if close_entry:
        return [dict(action='CLOSE', price=close_entry[1], condition='ENTRY_REFERENCE_AT_OR_BETTER')]
    protect_entries = re.fullmatch(r'KEEP THE ('+NUMBER+r') AND ('+NUMBER+r') RUNNING WITH SL AT ENTRY', line)
    if protect_entries:
        return [dict(action='MOVE_SL_TO_ENTRY', price=price, condition='ENTRY_REFERENCE')
                for price in dict.fromkeys(protect_entries.groups())]
    priced = re.fullmatch(r'(?:& )?(OPEN NEW|OPENING ADDITIONAL) GOLD (BUYS?|SELLS?)'
                         r'(?: POSITIONS)? HERE AT ('+NUMBER+r')', line)
    if priced:
        return [dict(action='ADD' if priced[1]=='OPENING ADDITIONAL' else 'PRECURSOR',
                     scope='NONE', side='BUY' if priced[2].startswith('BUY') else 'SELL',
                     price=priced[3], condition='MISSING_COMPLETE_CONTRACT')]
    if line in ('I AM GONNA DO SOMETHING CRAZY', 'I AM GONNA DO SOMETHING CRAZY…') and any(
            re.fullmatch(r'OPENING ADDITIONAL GOLD (?:BUYS?|SELLS?) POSITIONS HERE AT '+NUMBER, x) for x in lines):
        return []
    # Reviewed burst wording. Match complete clauses; never strip a condition or
    # negation to salvage an order. Basket scope still resolves only owned gold.
    if line in ('TRIPLE LOTSIZE', 'TRIPLE LOT', 'TRIPLE LOTS', 'TRIPLE LOTSIZE JUST DO IT'):
        return [dict(action='SIZE',scope='NONE',condition='TRIPLE_REQUEST_ONLY')]
    extra = re.fullmatch(r'OPEN EXTRA GOLD (BUYS{1,3}|SELLS{1,3})', line)
    if extra:
        return [dict(action='ADD', scope='NONE',
                     side='BUY' if extra[1].startswith('BUY') else 'SELL',
                     condition='UNSPECIFIED_SIZE_AND_COUNT')]
    basket = re.fullmatch(r'(?:ALL STOPLOSSES AT|MOVE YOUR GOLD STOPLOSSES ONE LAST TIME TO) ('
                          + NUMBER + r')(?: PLEASE)?', line)
    if basket:
        return [dict(action='AMEND_SL', scope='BASKET', price=basket[1])]
    if line in ('FINAL POINT OF SUPPORT', "FROM HERE IT'S EITHER TARGET OR SL") and any(
            re.fullmatch(r'MOVE YOUR GOLD STOPLOSSES ONE LAST TIME TO '+NUMBER, x) for x in lines):
        return []
    # Only these reviewed lead-ins may accompany a complete explicit short call.
    # Never discard arbitrary introductory prose: it may negate/condition entry.
    if line in ('ANYWAYS', 'NEW SCALP') and any(
            re.fullmatch(r'(?:NOW )?OPEN(?: AGAIN)? GOLD (?:BUYS?|SELLS?)(?: NOW)?', x)
            for x in lines):
        return []
    if line in ('HIGH LOT',):
        return [dict(action='SIZE', scope='NONE', condition='UNSPECIFIED_SIZE')]
    if line in ('EXTRA POSITION', 'FUCK IT', 'FICK IT') and any(
            re.fullmatch(r'(?:I AM )?(?:OPEN|OPENING) (?:ONE MORE|MORE|EXTRA) GOLD (?:BUY|SELL)S?', x)
            for x in lines):
        return []
    if line in ('BE READY FOR COUNTERS', 'TARGETS GONNA COME', 'WE GONNA DROP IN THE END') and any(
            re.fullmatch(r'MOVE (?:ALL GOLD STOPLOSSES|GOLD STOPLOSSES|SL) TO '+NUMBER+
                         r'(?: TO BE SAFE FROM WICKS)?', x) for x in lines):
        return []
    if line in ('BAD VOLUME NOW', 'WE CONTINUE LATER', 'BORING EVENING',
                'NO NEED TO RISK MORE') and any(x.startswith('CLOSE ') for x in lines):
        return []
    if re.fullmatch(r'IT MISSED TP BY '+NUMBER+r' PIPS LOL', line) and 'CLOSE AT ENTRY' in lines:
        return []
    if line in ('GOLD IS PLAYING A LITTLE', 'WAIT PATIENTLY FOR THE TARGETS') and any(
            re.fullmatch(r'MOVE SL TO '+NUMBER+r' TO BE SAFE FROM WICKS', x) for x in lines):
        return []
    if line == '+ IP PIPS PROFIT' and 'TP 1 HIT' in lines:
        return []  # Reviewed malformed boast; never an execution price or fill.
    added = re.fullmatch(r'(?:I AM )?(?:OPEN|OPENING) (?:ONE MORE|MORE|EXTRA) GOLD '
                         r'(BUYS?|SELLS?)(?: POSITIONS?| ASWELL| HERE)?', line)
    if added:
        return [dict(action='ADD', scope='NONE', side='BUY' if added[1].startswith('BUY') else 'SELL',
                     condition='UNSPECIFIED_SIZE_AND_COUNT')]
    held = re.fullmatch(r'(?:HOLD (?:YOUR )?GOLD (BUYS?|SELLS?)|KEEP (?:THE )?GOLD (BUYS?|SELLS?) OPEN)', line)
    if held:
        side = held[1] or held[2]
        return [dict(action='HOLD', scope='SIDE', side='BUY' if side.startswith('BUY') else 'SELL')]
    held = re.fullmatch(r'LET THE (BUY|SELL) OF ('+NUMBER+r') RUN', line)
    if held:
        return [dict(action='HOLD', side=held[1], price=held[2], condition='ENTRY_REFERENCE')]
    close = re.fullmatch(r'TP ?([12]) CLOSE(?: HERE| NOW)?', line)
    if close:
        return [dict(action='CLOSE', allocation=close[1])]
    close = re.fullmatch(r'CLOSE (BUY|SELL) HERE', line)
    if close:
        # Singular with reply is one idea; never broaden to a whole side basket.
        return [dict(action='CLOSE', side=close[1])]
    if line == 'TP HIT':
        return [dict(action='CLAIM', condition='TP_UNSPECIFIED')]
    if line in ('MMOVE SL TO ENTRY', 'MOVE SL TO ENTEY'):
        return [dict(action='MOVE_SL_TO_ENTRY')]
    if line == 'CLOSE HERE':
        return [dict(action='CONDITION', condition='ALLOCATION_UNSPECIFIED')]
    fragment = re.fullmatch(r'TP ?([12])', line)
    if fragment:
        return [dict(action='CONTINUE_CLOSE', allocation=fragment[1], condition='ALLOCATION_FRAGMENT')]
    if re.fullmatch(r'TP ?1 HERE', line) and any(x in ('MOVE SL TO ENTRY','MOVE SL TO BREAKEVEN') for x in lines):
        return [dict(action='CLOSE', allocation='1')]
    correction = re.fullmatch(r'I MEAN ('+NUMBER+r') SL', line)
    if correction:
        return [dict(action='CORRECTION', price=correction[1])]
    stop = re.fullmatch(r'(?:MOVE ALL GOLD SL TO|ONE LAST TIME STOPLOSS ADJUSTMENT TO|'
                        r'MOVE SL TO) ('+NUMBER+r')(?: TO BE SAFE FROM WICKS)?', line)
    if stop:
        return [dict(action='AMEND_SL', price=stop[1],
                     scope='BASKET' if line.startswith('MOVE ALL ') else 'CONTEXT')]
    # Owner-approved: AT/AROUND ENTRY both use the actual fill or better.
    # A supplied but incomplete numeric band still needs explicit interpretation.
    close = re.fullmatch(r'CLOSE (?:(BUY|SELL|THIS ONE) )?(?:ALSO )?(?:NOW )?'
                         r'(AT|AROUND) ENTRY(?: NOW)?(?: BETWEEN ('+NUMBER+r'))?', line)
    if close:
        return [dict(action='CLOSE', side=close[1] if close[1] in ('BUY','SELL') else None,
                     price=close[3], condition='ENTRY_AT_OR_BETTER' if close[3] is None
                     else 'ENTRY_EXIT_CONDITION')]
    close = re.fullmatch(r'CLOSE SOMEWHERE BETWEEN ('+NUMBER+r')-('+NUMBER+r')', line)
    if close:
        return [dict(action='CLOSE', price=close[1], condition='EXIT_RANGE:'+close[2])]
    return None
