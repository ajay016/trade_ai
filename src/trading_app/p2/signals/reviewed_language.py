"""Reviewed spelling and complete-clause variants; never fuzzy order extraction.

The raw observation stays immutable. Conditions, negations and unknown prose are
not removed. Size annotations remain annotations, never an owner-policy override.
"""
import re


# A change of paragraph does not change the meaning of these explanations.
# Unknown sentences must never strip a qualification from an exit.
_EXIT_NOTE = re.compile(
    r"(?:LET'?S WAIT (?:PATIENTLY )?FOR GOLD TO MOVE"
    r"|I (?:DON'?T|DO NOT) LIKE HOW (?:IT'?S|GOLD IS) MOVING(?: NOW)?"
    r"|(?:I )?(?:DON'?T|DO NOT) (?:WANNA|WANT TO) TAKE A (?:BIG )?RISK(?: HERE)?"
    r"|NO NEED TO RISK MORE|BAD VOLUME NOW)"
)


def entry_exit_parts(lines):
    """Separate a complete entry-relative exit from reviewed non-order reasons."""
    if not lines or len(lines) > 32 or ' ENTRY' not in lines[0]:
        return None
    sentences = re.split(r'(?<![.!])[.!]+ +|\n', '\n'.join(lines))
    if not all(_EXIT_NOTE.fullmatch(note) for note in sentences[1:]):
        return None
    # NOW starts the existing price check. It cannot cancel the entry condition.
    match = re.fullmatch(r'(.+?) (?:NOW |HERE )?((?:AT|AROUND) ENTRY)(?: NOW)?', sentences[0])
    return match.groups() if match else None


def size_note(line):
    return re.sub(r'\b(?:LOTSZIE|LOTSOZE|LOTSIXE)\b', 'LOTSIZE', line)


def management_wording(lines):
    """Normalize complete, observed directives while retaining the untouched evidence."""
    number = r'[0-9]+(?:[.][0-9]+)?'
    lines = [re.sub(r'^MOVE ALL GOLD ATOPLOSSES TO (' + number + r')$',
                    r'MOVE ALL GOLD STOPLOSSES TO \1', line) for line in lines]
    if (len(lines) == 3 and lines[1:] == ["WE HIT SL IN THE MORNING BECAUSE WE DIDN'T DO THIS",
                                         "LET'S NOT MAKE THE SAME MISTAKE AGAIN"]
            and re.fullmatch(r'MOVE GOLD STOPLOSS TO ' + number + ' FOR SPREAD WICKS AND RIDE IT OUT', lines[0])):
        return [lines[0].removesuffix(' AND RIDE IT OUT')]
    if (len(lines) == 3 and lines[2] == 'WE RUN FOR JACKPOT'
            and re.fullmatch(r'MOVE ALL GOLD STOPLOSSES TO ' + number, lines[0])
            and re.fullmatch(r'& OPEN EXTRA GOLD (BUYS|SELLS) HERE', lines[1])):
        return [lines[0].replace('STOPLOSSES', 'SL'), lines[1]]
    if lines[1:] == ['WE GONNA OPEN EXTRA GOLD BUYS SOON, BE READY', 'WE GOING FOR THE JACKPOT']:
        if re.fullmatch(r'MOVE ALL GOLD STOPLOSSES TO ' + number, lines[0]):
            return lines[:1]
    if lines[:2] == ['NICE', "THAT'S ANOTHER OPPORTUNITY. WAIT FOR MY SIGN"] and len(lines) == 3:
        if re.fullmatch(r'MOVE ALL GOLD STOPLOSSES TO ' + number, lines[2]):
            return lines[2:]
    if lines[:3] == ['IT IS A RISK', 'NEWS CAN BE ALSO AGAINST MY POSITIONS', 'TIME WILL SHOW. 15 MINUTES'] and len(lines) == 4:
        match = re.fullmatch(r'TO BE SAFE FROM ANY KIND OF LIQUIDITY WICKS I AM MOVING ALL MY GOLD STOPLOSSES TO (' + number + ')', lines[3])
        if match:
            return ['MOVE ALL GOLD STOPLOSSES TO ' + match[1]]
    if lines == ['MOVE ALL GOLD STOPLOSSES TO ENTRY', "LET'S RIDE IT OUT ALL RISK FREE", 'SIMPLEEEEEEE']:
        return lines[:1]
    if len(lines) >= 3 and lines[-1] == 'MOVE YOUR SL BACK TO ENTRY' and lines[0].startswith('TP '):
        historical = (r'I USED DOUBLE LOTSIZE SO THAT MEANS \+ [0-9]+ PIPS PROFIT|'
                      r'& I ALSO OPENED (?:ONE|[0-9]+) EXTRA GOLD (?:SELL|BUYS?) POSITIONS? WHICH I JUST CLOSED (?:WITH )?\+ [0-9]+ PIPS')
        return [line for line in lines if not re.fullmatch(historical, line)]
    if lines[:2] == ['COME IN', 'ANYONE WITH BALLS?'] and len(lines) == 3:
        if re.fullmatch(r'OPENING EXTRA GOLD (BUYS|SELLS) HERE', lines[2]):
            return lines[2:]
    if len(lines) == 2 and lines[1] in ("LET'S GO UP NOW", "LET'S GO DOWN NOW"):
        if re.fullmatch(r'OPENING ONE EXTRA GOLD (?:BUY|SELL) HERE AT ' + number, lines[0]):
            return lines[:1]
    return lines


def lines_for_workflow(lines):
    if (len(lines) == 3 and lines[0] == 'CLOSE TP 1 HERE' and re.fullmatch(r'\+ ?[0-9]+ PIPS PROFIT', lines[1])
            and re.fullmatch('MOVE SL BACK TO ENTRY AND RIDE IT OUT RISK[ -]FREE', lines[2])):
        return ['CLOSE TP1 HERE', 'MOVE SL TO ENTRY']
    exit_parts = entry_exit_parts(lines)
    if exit_parts and re.fullmatch(r'CLOSE (?:ALL )?GOLD (?:BUYS|SELLS)(?: ALSO)?', exit_parts[0]):
        # Reuse the same side, reply resolution and execution rules as the
        # original CLOSE GOLD SELLS AROUND ENTRY form.
        return [' '.join(exit_parts)]
    if (len(lines) == 2 and lines[0] == 'IF YOU HAVE BALLS'
            and re.fullmatch(r'OPEN MORE GOLD (BUYS|SELLS)', lines[1])):
        return [lines[1]]
    if lines == ["CLOSE NOW", "DON'T WANNA RISK"]:
        return ['CLOSE HERE']
    if len(lines) == 3 and lines[1:] == ['BE READY FOR THE JACKPOT! ☕️', "REMEMBER YESTERDAY... LET'S DO THE SAME BABY"]:
        stop = re.fullmatch(r'MOVE SL TO ([0-9]+(?:[.][0-9]+)?) AS WE OPENED A COUNTER TRADE', lines[0])
        if stop:
            return ['MOVE SL TO ' + stop[1]]
    if (len(lines) == 3 and lines[0] == 'TP 1 ISHIT HIT ✅'
            and re.fullmatch(r'\+ ?[0-9]+ PIPS PROFIT SECURED(?: *🔥)+', lines[1])
            and lines[2] == 'MOVE YOUR SL BACK TO ENTRY'):
        return ['TP1 HIT', 'MOVE SL TO ENTRY']
    # Accept the observed rationale only with the exact unconditional instruction.
    # Markdown hard breaks may survive copying from the channel as literal slashes.
    if lines in (['CLOSE NOW', 'RESISTANCE HERE'], ['CLOSE NOW \\', '\\', 'RESISTANCE HERE']):
        return ['CLOSE HERE']
    # Keep qualifiers attached to their entire instruction. Never discard arbitrary
    # commentary, especially conditions that would otherwise become market entries.
    if lines == ['CLOSE']:
        return ['CLOSE HERE']
    if len(lines) == 2:
        first, second = lines
        if first in ('CLOSE AROUND ENTRY', 'CLOSE AT ENTRY') and second == 'WAIT FOR MY SIGN':
            return [first]
        if re.fullmatch(r'CLOSE [+-] ?[0-9]+ PIPS?', first) and second == 'WAIT FOR NEW ENTRY':
            return ['CLOSE HERE']
        # The second line is emphasis, never an independent re-entry.
        # Only drop it when the entire first line is an unconditional call.
        if (re.fullmatch(r'OPEN (?:NEW |EXTRA )?GOLD (?:BUYS|SELLS)', first)
                and re.fullmatch(r"(?:LET'?S )?FIRE(?: AGAIN)?", second)):
            return [first]
        if re.fullmatch(r'MOVE ALL (?:GOLD )?SL TO [0-9]+(?:[.][0-9]+)?', first) and second == 'BIG DROP ONCOMING':
            return [first]
        if (re.fullmatch(r'RUNNING [+-] ?[0-9]+ PIPS? (?:IN )?PROFIT', first)
                and re.fullmatch('MOVE SL BACK TO ENTRY AND RIDE IT OUT RISK[ -]FREE', second)):
            return ['MOVE SL TO ENTRY']
        if (first == 'NOW MAKE SURE TO HAVE YOUR STOPLOSSES AT ENTRY.. MARKET IS GONNA SHAKE IN 15 MINUTES'
                and second == 'HIGH IMPACT NEWS INCOMING'):
            return ['MOVE ALL SL TO ENTRY']
    if (len(lines) == 4 and lines[1] == 'WE WILL OPEN A NICE COUNTER TRADE SOON FOR THE JACKPOT, BE READY'
            and lines[2].rstrip(' .!👏') == 'TODAY WILL BE BIG GLORY' and lines[3] == 'TRUST THE PLAN'):
        stop = re.fullmatch(r'MOVE YOUR GOLD STOPLOSS TO ([0-9]+(?:[.][0-9]+)?)', lines[0])
        if stop:
            return ['MOVE SL TO ' + stop[1]]
    result=[]
    for line in lines:
        line=size_note(line).strip(' .!;🚀✅❤️')
        line=re.sub(r'^OPE\. EXTRA GOLD (BUYS|SELLS)$', r'OPEN EXTRA GOLD \1', line)
        line=re.sub(r'^(OPEN NEW GOLD (?:BUYS|SELLS)) HERE$', r'\1', line)
        line=re.sub(r'^ENTER GOLD (BUYS|SELLS)$', r'OPEN GOLD \1', line)
        if line=='OPEN EXTRA GOLD SELLA':line='OPEN EXTRA GOLD SELLS'
        if line=='OPEN GOLD SELLE':line='OPEN GOLD SELLS'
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
        if line=='CLOSE NOW AT ENTRY WAIT FOR MY NEXT TRADE':line='CLOSE AT ENTRY'
        side_close=re.fullmatch(r'CLOSE (?:ALL (?:THE )?|THE )?(BUYS|SELLS|BUY TRADES|SELL TRADES)(?: HERE)?',line)
        if side_close:
            line='CLOSE GOLD '+('BUYS' if side_close[1].startswith('BUY') else 'SELLS')
        if line in ('CLOSE ENTRY', 'CLOSE HERE AT ENTRY'):line='CLOSE AT ENTRY'
        if line=='MOVE YOUR SL BACK TO ENTRY':line='MOVE SL TO ENTRY'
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
    if len(result)==2 and result[0]=='CLOSE HERE' and re.fullmatch(r'TP ?[123]',result[1]):
        return ['CLOSE TP'+result[1][-1]+' HERE']
    if result==['KEEP GOLD BUYS OPEN','AND SELLS']:
        return ['KEEP GOLD BUYS OPEN','KEEP GOLD SELLS OPEN']
    return result


def extra_clause(line,lines,number):
    """Return explicit operation dictionaries, annotation [], or None."""
    if line=='I SEE BEARISH VOLUME GONNA SHOOT IT' and 'OPEN GOLD SELLS' in lines:
        return []
    if line in ('WE CONTINUE TOMORROW', 'WE TRY AGAIN LATER','WAIT FOR MY NEXT TRADE') and 'CLOSE AT ENTRY' in lines:
        return []
    if line=="I DON'T LIKE HOW GOLD IS MOVING" and any(
            re.fullmatch(r'I AM MOVING SL TO '+number+r' TO BE SAFE FROM WICKS', x) for x in lines):
        return []
    if line in ('TP 1 & 2 ARE BOTH HIT', 'TP 1 & 2 & 3 ARE ALL HIT'):
        # The raw evidence retains all claimed targets. Only two allocations
        # exist in this system. Claims never authorize closing either one.
        return [dict(action='CLAIM', allocation=a, condition='TP_HIT') for a in ('1','2')]
    if re.fullmatch(r'\+ ?'+number+r" PIPS PROFIT SECURED(?: ON DOUBLE LOTSIZE(?: THAT'S \+ ?[0-9]+ PIPS)?)?!?(?: *🔥)*", line) and any(
            x in ('TP 1 & 2 ARE BOTH HIT', 'TP 1 & 2 & 3 ARE ALL HIT') for x in lines):
        return []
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
    stop=re.fullmatch(
        r'(?:I AM )?(?:MOVE|MOVING|KEEP) (?:(?:ALL(?: YOUR| MY)?|YOUR|MY) )?(?:GOLD )?'
        r'(?:SL|STOP[ -]?LOSS(?:ES)?) (?:LAST TIME )?(?:TO|AT) ('+number+r')'
        r'(?: ONE LAST TIME| TO BE SAFE FROM (?:ANY KIND OF LIQUIDITY |ANY SPREAD )?WICKS'
        r'|,? FOR (?:THE |ANY )?(?:LIQUIDITY |SPREAD |CANDLE )?WICKS?)?',line)
    if stop:
        return [dict(action='AMEND_SL',price=stop[1],scope='BASKET' if re.search(r'\bALL\b|STOP[ -]?LOSSES',line) else 'CONTEXT')]
    target=re.fullmatch(r'MOVE TP ?([123]) TO ('+number+r') INSTEAD OF ('+number+r')',line)
    if target:return [dict(action='AMEND_TP',allocation=target[1],price=target[2])]
    if line == 'MOVE ALL SL TO ENTRY':
        return [dict(action='MOVE_SL_TO_ENTRY', scope='BASKET')]
    extra = re.fullmatch(r'CLOSE (?:THE )?EXTRA GOLD (BUYS?|SELLS?) HERE'
                         r'(?: WITH [+] ?' + number + r' PIPS?(?: PROFIT)?)?', line)
    if extra:
        # A singular extra must resolve to the replied/latest idea and pass
        # the add-on ownership check. It must never sweep the entire side.
        return [dict(action='CLOSE', scope='SIDE' if extra[1].endswith('S') else 'CONTEXT',
                     side='BUY' if extra[1].startswith('BUY') else 'SELL',
                     condition='EXTRA_GROUPS_ONLY')]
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
