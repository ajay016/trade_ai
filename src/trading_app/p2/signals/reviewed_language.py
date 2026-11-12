"""Reviewed spelling and complete-clause variants; never fuzzy order extraction.

The raw observation stays immutable. Conditions, negations and unknown prose are
not removed. Size annotations remain annotations, never an owner-policy override.
"""
import re


def size_note(line):
    return re.sub(r'\b(?:LOTSZIE|LOTSOZE|LOTSIXE)\b', 'LOTSIZE', line)


def lines_for_workflow(lines):
    result=[]
    for line in lines:
        line=size_note(line).strip(' .!;🚀✅❤️')
        # Only these observed misspellings in an otherwise complete OPEN clause.
        if re.fullmatch(r'OPEN (?:NEW |NEE )?(?:GOLD|GOKD) (?:BUYS{1,3}|SELLS{1,3}|ZELLS)',line):
            line=line.replace('NEE ','NEW ').replace('GOKD','GOLD').replace('ZELLS','SELLS')
        line=re.sub(r'^(OPEN(?: AGAIN)?(?: NEW)? GOLD )(BUYS|SELLS)S{1,2}$',r'\1\2',line)
        line=re.sub(r'^OPEN AGAIN NEW GOLD ', 'OPEN NEW GOLD ',line)
        line=re.sub(r'^OPEN LAST GOLD ', 'OPEN NEW GOLD ',line)
        line=re.sub(r'^ENTER AGAIN GOLD ', 'OPEN AGAIN GOLD ',line)
        line=re.sub(r'^OPEN ALSO EXTRA GOLD ', 'OPEN EXTRA GOLD ',line)
        line=re.sub(r'^OPEN MORE (BUYS|SELLS)$',r'OPEN EXTRA GOLD \1',line)
        line=re.sub(r'^(OPEN GOLD (?:BUYS?|SELLS?)) AGAIN NOW$',r'\1 NOW',line)
        line=re.sub(r'^FUCK IT (OPEN GOLD (?:BUYS?|SELLS?) AGAIN)$',r'\1',line)
        line=re.sub(r'^(OPEN GOLD (?:BUYS?|SELLS?)) AGAIN$',r'\1',line)
        sized=re.fullmatch(r'(OPEN (?:NEW |EXTRA )?GOLD (?:BUYS?|SELLS?)) ((?:DOUBLE|TRIPLE) LOT(?:SIZE|S)?)',line)
        if sized:
            result.extend(sized.groups());continue
        hedge=re.fullmatch(r"(OPEN (?:ADDITIONAL )?GOLD (?:BUYS?|SELLS?)) LET'?S HEDGE(?:, (KEEP (?:THE )?GOLD (?:BUYS?|SELLS?) OPEN))?",line)
        if hedge:
            result.extend([hedge[1].replace('ADDITIONAL ','EXTRA '),'WE GONNA HEDGE'])
            if hedge[2]:result.append(hedge[2])
            continue
        hedge=re.fullmatch(r'(OPEN GOLD (BUYS?|SELLS?)) KEEP (BUYS?|SELLS?) OPEN ASWELL',line)
        if hedge:
            result.extend([hedge[1],'KEEP THE GOLD '+hedge[3]+' OPEN']);continue
        if line in ('LETS HEDGE',"LET'S HEDGE",'WE GONNA HEDGEE'):line='WE GONNA HEDGE'
        line=re.sub(r'^OPEN ADDITIONAL GOLD ', 'OPEN EXTRA GOLD ',line)
        if line=='CLOSE AT ENT RY':line='CLOSE AT ENTRY'
        if line=='CLOSE ENTRY':line='CLOSE AT ENTRY'
        if line=='CLOSE AROUND ENTRY ZONES':line='CLOSE AROUND ENTRY'
        line=re.sub(r'^(CLOSE (?:THIS(?: ONE)? )?(?:AT|AROUND) ENTRY) FOR NOW$',r'\1',line)
        line=re.sub(r'^CLOSE THIS NOW AT ENTRY$', 'CLOSE THIS ONE NOW AT ENTRY',line)
        line=re.sub(r'^(CLOSE (?:THIS ONE|GOLD BUYS|GOLD SELLS)) HERE AROUND ENTRY$',r'\1 AROUND ENTRY',line)
        if line=='CLOSE FOR NOW AND STAY READY':line='CLOSE NOW'
        if line=='CLOSE AT ENTRY WE CONTINUE TOMORROW':line='CLOSE AT ENTRY'
        if line=='KEEP THE BUYS OPEN STILL LEGENDS':line='KEEP GOLD BUYS OPEN'
        result.append(line)
    # ENTRY on a separate line qualifies this explicit close. It must never
    # become an unconditional close merely because the first line matched.
    if len(result)==2 and re.fullmatch(r'CLOSE GOLD (?:BUYS|SELLS)',result[0]) and result[1]=='ENTRY':
        return [result[0]+' AT ENTRY']
    if result==['KEEP GOLD BUYS OPEN','AND SELLS']:
        return ['KEEP GOLD BUYS OPEN','KEEP GOLD SELLS OPEN']
    return result


def extra_clause(line,lines,number):
    """Return explicit operation dictionaries, annotation [], or None."""
    if line in ('DOUBLE LOTS','USE DOUBLE LOTSIZE'):
        return [dict(action='SIZE',scope='NONE',condition='DOUBLE_REQUEST_ONLY')]
    if line in ('HIGH LOTSIZE',):
        return [dict(action='SIZE',scope='NONE',condition='UNSPECIFIED_SIZE')]
    entry=any(re.fullmatch(r'OPEN (?:NEW |EXTRA )?GOLD (?:BUYS?|SELLS?)(?: NOW)?',x) for x in lines)
    if line in ('NOW','EXPECTING A PUSH','AGRESSIVE TODAY','WE GONNA PUMP',
                'ANYONE WITH BALLS','LETS TRY ONE MORE TIME','PUMP LOOKS CONFIRMED') and entry:
        return []
    if line in ('COME ON MANNN','LESS VOLUME','I WILL GIVE ANOTHER ONE SOON',
                'STAY TUNED:', 'NO NEED FOR RISK',"DON'T WANNA TAKE A RISK HERE",
                'WE WILL ENTER WHEN MORE VOLUME', 'I AM GONNA TRY A BUY') and any(x.startswith('CLOSE ') for x in lines):
        return []
    if line in ('BE READY FOR COUNTER TRADE','BE READY FOR A COUNTER TRADE ASWELL',
                'COUNTER TRADE INCOMING','BE READY','GREAT SUPPORT THERE',
                "LET'S GO AND HIT THE JACKPOT") and any(re.match(r'(?:I AM )?(?:MOVE|MOVING|KEEP) .*\b(?:SL|STOPLOSS)',x) for x in lines):
        return []
    if line=='NO NEED TO TISK' and 'MOVE SL TO ENTRY' in lines:return []
    stop=re.fullmatch(r'(?:I AM )?(?:MOVE|MOVING|KEEP) (?:(?:ALL(?: YOUR| MY)?|YOUR|MY) )?(?:GOLD )?(?:SL|STOPLOSS(?:ES)?) (?:LAST TIME )?(?:TO|AT) ('+number+r')(?:(?: ONE LAST TIME)| TO BE SAFE FROM (?:ANY KIND OF LIQUIDITY )?WICKS)?',line)
    if stop:
        return [dict(action='AMEND_SL',price=stop[1],scope='BASKET' if re.search(r'\bALL\b',line) or 'STOPLOSSES' in line else 'CONTEXT')]
    target=re.fullmatch(r'MOVE TP ?([12]) TO ('+number+r') INSTEAD OF ('+number+r')',line)
    if target:return [dict(action='AMEND_TP',allocation=target[1],price=target[2])]
    close=re.fullmatch(r'CLOSE (?:ALL )?GOLD (BUYS|SELLS)(?: ALSO)?(?: (?:HERE )?(AT|AROUND) ENTRY)?',line)
    if close:return [dict(action='CLOSE',scope='SIDE',side='BUY' if close[1]=='BUYS' else 'SELL',condition='ENTRY_AT_OR_BETTER' if close[2] else None)]
    close=re.fullmatch(r'CLOSE AROUND ('+number+r')\s*[-–]\s*('+number+r')',line)
    if close:return [dict(action='CLOSE',price=close[1],condition='EXIT_RANGE:'+close[2])]
    close=re.fullmatch(r'CLOSE HERE - ('+number+r') PIPS',line)
    if close:return [dict(action='CLOSE')]
    hold=re.fullmatch(r'KEEP (?:ALL YOUR |THE )?GOLD (BUYS|SELLS) OPEN',line)
    if hold:return [dict(action='HOLD',scope='SIDE',side='BUY' if hold[1]=='BUYS' else 'SELL')]
    hold=re.fullmatch(r'KEEP THE GOLD (BUYS|SELLS) OPEN WITH STOPLOSS AT ('+number+r')',line)
    if hold:
        side='BUY' if hold[1]=='BUYS' else 'SELL'
        return [dict(action='HOLD',scope='SIDE',side=side),dict(action='AMEND_SL',scope='SIDE',side=side,price=hold[2])]
    # A TP claim is context only. The entry annotation cannot select a position;
    # any separate explicit SL command is linked by native reply/current context.
    claim=re.fullmatch(r'TP ?1 HIT ON THE DOUBLE LOTSIZE ENTRY OF '+number,line)
    if claim:return [dict(action='CLAIM',allocation='1',condition='TP_HIT')]
    return None
