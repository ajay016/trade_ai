"""Offline channel-intent ledger. No broker import, order capability or model calls."""
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import re
import unicodedata

from trading_app.p2.signals.management import interpret
from trading_app.p2.signals.parser import NUMBER, PROFILES, parse_observation
from trading_app.p2.signals.workflow_phrases import reviewed_clause

VERSION = 'channel-workflow-1'
GRAMMAR_VERSION = 'channel-workflow-23'  # Separate from durable ledger schema version.


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


@dataclass(frozen=True)
class Operation:
    action: str
    scope: str = 'CONTEXT'
    side: str | None = None
    allocation: str = 'OPEN'
    price: str | None = None
    condition: str | None = None
    evidence_line: int = 0

    def __post_init__(self):
        if self.action not in {'ENTRY','PRECURSOR','SIZE','ADD','HEDGE','CLOSE','AMEND_SL',
                               'AMEND_TP','MOVE_SL_TO_ENTRY','HOLD','CONDITION','CONTINUE_CLOSE','CORRECTION','CLAIM'}:
            raise ValueError('P2_WORKFLOW_ACTION')
        if self.scope not in {'CONTEXT','SIDE','BASKET','NONE'} or self.side not in (None,'BUY','SELL'):
            raise ValueError('P2_WORKFLOW_SCOPE')
        if self.allocation not in ('OPEN','1','2','3'):
            raise ValueError('P2_WORKFLOW_ALLOCATION')
        if self.price is not None and (not re.fullmatch(NUMBER,self.price) or Decimal(self.price)<=0):
            raise ValueError('P2_WORKFLOW_PRICE')


@dataclass(frozen=True)
class Intent:
    status: str
    operations: tuple[Operation, ...] = ()
    reason: str = 'FULL_MESSAGE_MATCH'
    # Original lines support review without treating text as executable input.
    evidence: tuple[str, ...] = ()


def understand(event, provider):
    return _understand(event, provider)


def _understand(event, provider, parsed=None):
    try:
        return _parse_intent(event, provider, parsed)
    except ValueError as exc:
        if str(exc) != 'P2_WORKFLOW_PRICE':
            raise
        return Intent('UNSUPPORTED', reason='INVALID_PRICE')


def _parse_intent(event, provider, parsed):
    body=event.text or event.caption or ''
    if provider not in PROFILES or event.text and event.caption or len(body)>8192:
        return Intent('UNSUPPORTED',reason='INVALID_SCOPE_OR_TEXT')
    if str(event.kind) in ('DELETE','REDACT'):
        return Intent('REMOVED',reason='SOURCE_REMOVED')
    if any(unicodedata.category(c).startswith('C') and c not in '\r\n\t' for c in body):
        return Intent('UNSUPPORTED',reason='CONTROL_CHARACTER')
    if parsed is None:
        parsed=parse_observation(event,provider,digest(asdict(event)))
    if parsed.status == 'PARSED' and parsed.reason == 'EXPLICIT_LIMIT_CANCEL':
        return Intent('PENDING_CANCEL', reason=parsed.reason, evidence=(body,))
    if parsed.status=='PARSED' and parsed.action in ('NEW_SIGNAL','REPLACE_PENDING'):
        if parsed.reason=='EXPLICIT_CLOSE_THEN_ENTRY':
            from trading_app.p2.signals.compound import parts
            prefix,_=parts(event,provider)
            return Intent('INTERPRETED',prefix.operations+(Operation('ENTRY',side=parsed.side),),evidence=(body,))
        return Intent('ENTRY',(Operation('ENTRY',side=parsed.side),),evidence=(body,))
    evidence=tuple(x.strip() for x in body.splitlines() if x.strip())
    if not evidence:return Intent('MEDIA_OR_EMPTY',reason='NO_TEXT')
    if len(evidence)>32:return Intent('UNSUPPORTED',reason='LINE_LIMIT')
    lines=[re.sub(r'\s+',' ',unicodedata.normalize('NFKC',x).upper()).replace('\u2019',"'").strip(' .!') for x in evidence]
    from trading_app.p2.signals.reviewed_language import lines_for_workflow,extra_clause,management_wording
    lines = management_wording(lines)
    # Match the entire stop-and-add message. A connector inside a TP claim,
    # negation or conditional sentence cannot become an independent order.
    joined = '\n'.join(lines)
    # Preserve the provider's risk qualification. Do not turn a pip figure
    # into an execution price or silently remove it as commentary.
    limited_stop = re.fullmatch(
        r"MOVE SL TO (" + NUMBER + r")\nIF WE HIT SL, IT'S JUST A SMALL LOSS AND WE CONTINUE TOMORROW"
        r"\nDON'T WANNA RISK MORE THAN ([1-9][0-9]{0,3}(?:-[1-9][0-9]{0,3})?) PIPS ON THIS TRADE", joined)
    if not limited_stop:
        limited_stop = re.fullmatch(
            r"BUT WE DON'T NEED TO TAKE RISKS\nMOVE GOLD SL TO (" + NUMBER + r")"
            r"\nLET'S RISK MAX ([1-9][0-9]{0,3}) PIPS HERE, IN CASE IT WANTS TO GO UP ALREADY", joined)
    if limited_stop:
        return Intent('INTERPRETED', (Operation('AMEND_SL', price=limited_stop[1],
                      condition='MAX_GOLD_PIPS:' + limited_stop[2],
                      evidence_line=joined.count('\n', 0, limited_stop.start(1))),), evidence=evidence)
    explicit_extra = re.fullmatch(r'(?:OPENING ONE EXTRA|OPEN ONE MORE) GOLD (BUY|SELL) HERE AT (' + NUMBER + ')', joined)
    if explicit_extra:
        return Intent('INTERPRETED', (Operation('ADD', scope='NONE', side=explicit_extra[1],
                      price=explicit_extra[2], condition='MISSING_COMPLETE_CONTRACT'),), evidence=evidence)
    close_extra = re.fullmatch(r'(?:NICE\n)?EXTRA (BUY|SELL) OF (' + NUMBER +
                               r') IS RUNNING \+ [0-9]+ PIPS PROFIT\nTAKE PROFITS ON THAT ONE HERE', joined)
    if not close_extra:
        close_extra = re.fullmatch(r'THE EXTRA GOLD (BUY|SELL) OF (' + NUMBER +
                                   r') YOU CAN CLOSE HERE WITH \+ [0-9]+ PIPS', joined)
    if close_extra:
        return Intent('INTERPRETED', (Operation('CLOSE', scope='SIDE', side=close_extra[1],
                      price=close_extra[2], condition='EXTRA_ENTRY_REFERENCE'),), evidence=evidence)
    # A partial exit without a quantity cannot become a full exit. Preserve
    # the independent stop instruction and report the unresolved portion.
    protection = re.fullmatch(
        r'(?:RUNNING \+ ?' + NUMBER + r' PIPS? PROFIT\n)?'
        r'(?:(TAKE SOME PROFITS?(?: HERE)?)\n)?MOVE (ALL (?:YOUR )?(?:GOLD |XAUUSD )?|YOUR )?'
        r'(?:SLS?|STOP[- ]?LOSS(?:ES)?) (?:BACK )?TO (?:ENTRY|BREAKEVEN)'
        r'(?:(?:\n| AND )RIDE IT OUT RISK[- ]FREE)?', joined)
    if protection:
        ops = (Operation('CLOSE', condition='PARTIAL_VOLUME_UNSPECIFIED',
                         evidence_line=lines.index(protection[1])),) if protection[1] else ()
        scope = 'BASKET' if (protection[2] or '').startswith('ALL ') else 'CONTEXT'
        return Intent('INTERPRETED', ops + (Operation('MOVE_SL_TO_ENTRY', scope=scope,
                      evidence_line=next(i for i, line in enumerate(lines) if line.startswith('MOVE '))),),
                      evidence=evidence)
    if joined in ('BUY TRADE ACTIVATED ✅', 'SELL TRADE ACTIVATED ✅'):
        # A provider's activation report cannot create a missing limit fill.
        return Intent('INTERPRETED', (Operation('CLAIM', scope='NONE', condition='ACTIVATION_REPORTED'),),
                      evidence=evidence)
    risk_note = re.fullmatch(r'OPEN EXTRA GOLD (BUYS|SELLS)\nLESS RISK ONLY [0-9]+ PIPS? FROMM? HERE', joined)
    if risk_note:
        # Retain a new entry boundary even when there is no defined instruction
        # for converting "less risk" to a quantity or a broker stop price.
        return Intent('INTERPRETED', (Operation('ADD', scope='NONE', side='BUY' if risk_note[1]=='BUYS' else 'SELL',
                      condition='UNSPECIFIED_RISK_REDUCTION'),), evidence=evidence)
    side_exit = re.fullmatch(r'(?:NOPE\.{3} WEAK REACTION\n)?CLOSE (?:ALL )?GOLD (BUYS|SELLS)'
                             r"(?: HERE)?!*\s+WITH SMALL LOSS(?:\nI DON'T LIKE IT)?", joined)
    if side_exit:
        return Intent('INTERPRETED', (Operation('CLOSE', scope='SIDE',
                      side='BUY' if side_exit[1]=='BUYS' else 'SELL',
                      evidence_line=int(joined.startswith('NOPE'))),), evidence=evidence)
    if joined == 'IF A TP HITS\nMOVE YOUR SL BACK TO ENTRY DIRECTLY':
        return Intent('INTERPRETED', (Operation('MOVE_SL_TO_ENTRY', condition='BROKER_TP_HIT'),), evidence=evidence)
    limit_note = re.fullmatch(r'MOVE ALL GOLD STOPLOSSES TO (' + NUMBER +
                              r')\nOPEN THE GOLD SELL LIMIT WITH DOUBLE LOTSIZE\n' + NUMBER + '-' + NUMBER +
                              r' AREA IS A PERFECT SELL AREA', joined)
    if limit_note:
        # A reference to a previously published limit lacks its own complete SL/TP contract.
        return Intent('INTERPRETED', (Operation('AMEND_SL', scope='BASKET', price=limit_note[1]),
                      Operation('SIZE', scope='NONE', condition='DOUBLE_REQUEST_ONLY')), evidence=evidence)
    new_extra = re.fullmatch(r'MOVE GOLD STOPLOSSES ONE MORE TIME TO (' + NUMBER +
                             r')\n&\nOPEN EXTRA GOLD (BUYS|SELLS) HERE(?: AT (' + NUMBER + '))?', joined)
    if new_extra:
        return Intent('INTERPRETED', (Operation('AMEND_SL', scope='BASKET', price=new_extra[1]),
                      Operation('ADD', scope='NONE', side='BUY' if new_extra[2]=='BUYS' else 'SELL',
                                price=new_extra[3], condition='MISSING_COMPLETE_CONTRACT')),
                      reason='STOP_THEN_ADD', evidence=evidence)
    reversal = re.fullmatch(r'CLOSE WITH LOSS\nOPEN GOLD (BUYS|SELLS)(?:\n(DOUBLE LOT))?', joined)
    if reversal:
        ops = (Operation('CLOSE'), Operation('PRECURSOR', scope='NONE',
               side='BUY' if reversal[1] == 'BUYS' else 'SELL',
               condition='MISSING_COMPLETE_CONTRACT', evidence_line=1))
        if reversal[2]:
            ops += (Operation('SIZE', scope='NONE', condition='DOUBLE_REQUEST_ONLY', evidence_line=2),)
        return Intent('INTERPRETED', ops, reason='CLOSE_THEN_SHORT_CALL', evidence=evidence)
    # These complete forms explicitly request a stop change with an additional
    # entry. Preserve whether the stop refers to all gold positions or one parent.
    if (event.reply_to_message_id and event.reply_to_chat_id in (None, event.chat_id)
            and len(lines) == 3 and lines[0] == 'TAKE LITTLE PROFIT OF EXTRA TRADE HERE'
            and re.fullmatch(r'\+ ?' + NUMBER + r' PIPS? PROFIT', lines[1])
            and lines[2] == 'MOVE SL BACK TO ENTRY'):
        return Intent('INTERPRETED', (
            Operation('CLOSE', condition='PARTIAL_VOLUME_UNSPECIFIED'),
            Operation('MOVE_SL_TO_ENTRY', condition='REPLIED_EXTRA_ONLY', evidence_line=2),
        ), evidence=evidence)
    protected_extra = re.fullmatch(r'OPEN EXTRA GOLD (BUYS|SELLS)\nKEEP ALL SL AT (' + NUMBER +
                                   r")(?: SO IT'S RISK FREE)?", joined)
    if protected_extra:
        # Confirm the existing basket's stop first. The new leg must also use
        # this stop instead of the normal temporary distance.
        return Intent('INTERPRETED', (
            Operation('AMEND_SL', scope='BASKET', price=protected_extra[2], evidence_line=1),
            Operation('ADD', scope='NONE', side='BUY' if protected_extra[1]=='BUYS' else 'SELL',
                      condition='EXPLICIT_SHARED_STOP'),
        ), reason='STOP_THEN_ADD', evidence=evidence)
    basket_add = re.fullmatch(r'OPEN EXTRA GOLD (BUYS|SELLS) FUCK IT\nMOVE ALL SL TO (' + NUMBER
                              + r')\nBIG DROP ONCOMING', joined)
    prior_basket = re.fullmatch(r'MOVE ALL GOLD STOPLOSSES TO (' + NUMBER
                                + r') TO BE SAFE FROM WICKS\n&\nOPEN EXTRA GOLD (BUYS|SELLS) HERE', joined)
    parent_add = re.fullmatch(r"I AM OPENING MORE GOLD (BUYS|SELLS) HERE AND CHANGING THE SL TO (" + NUMBER
                              + r") ONE LAST TIME\nIT'S EITHER JACKPOT OR BIG HIT", joined)
    basket_stop_first = re.fullmatch(r'MOVE ALL (?:GOLD )?SL TO (' + NUMBER +
                                     r')(?:\s+ONE LAST TIME)?\s*&\s*OPEN EXTRA (?:GOLD )?(BUYS|SELLS)(?: HERE)?:?', joined)
    stop_first = prior_basket or basket_stop_first
    if basket_add or stop_first or parent_add:
        side, price = stop_first.group(2, 1) if stop_first else (basket_add or parent_add).groups()
        if Decimal(price) <= 0:
            return Intent('UNSUPPORTED', reason='INVALID_STOP_PRICE', evidence=evidence)
        basket = bool(basket_add or stop_first)
        direction = 'BUY' if side == 'BUYS' else 'SELL'
        return Intent('INTERPRETED', (
            Operation('AMEND_SL', scope='BASKET' if basket else 'CONTEXT',
                      side=None if basket else direction, price=price),
            Operation('ADD', scope='NONE', side=direction, condition='UNSPECIFIED_SIZE_AND_COUNT',
                      evidence_line=joined.count('\n', 0, stop_first.start(2)) if stop_first else 0),
        ), reason='STOP_THEN_ADD', evidence=evidence)
    stop_add = re.fullmatch(r'MOVE (?:YOUR )?(?:SL|STOP LOSS) TO (' + NUMBER + r')'
                            r'(?:\s*&\s*|\s+AND\s+|\n)([^\n]+)', joined)
    if stop_add and Decimal(stop_add[1]) > 0:
        add_lines = lines_for_workflow([stop_add[2]])
        addition = reviewed_clause(add_lines[0], add_lines) if len(add_lines) == 1 else None
        priced = re.fullmatch(r'OPEN EXTRA GOLD (BUYS?|SELLS?) HERE AT (' + NUMBER + ')', stop_add[2])
        if priced:
            addition = [dict(action='ADD', scope='NONE', side='BUY' if priced[1].startswith('BUY') else 'SELL',
                             price=priced[2], condition='UNSPECIFIED_SIZE_AND_COUNT')]
        if addition and len(addition) == 1 and addition[0]['action'] == 'ADD' and addition[0].get('side'):
            return Intent('INTERPRETED', (
                Operation('AMEND_SL', side=addition[0]['side'], price=stop_add[1]),
                Operation(**addition[0], evidence_line=joined.count('\n', 0, stop_add.start(2))),
            ), reason='STOP_THEN_ADD', evidence=evidence)
    lines=lines_for_workflow(lines)
    # A reviewed close followed by an entry announcement still lacks a full
    # contract. Execute the close; the later complete signal must verify it.
    lines=[clause for line in lines for clause in re.split(
        r'\s+(?:AND THEN|THEN|AND)\s+(?=OPEN(?:ING)?(?: ONE)?(?: NEW)? GOLD (?:BUYS?|SELLS?)\b)',line)]
    # Standalone urgency is valid only beside a reviewed directional short call.
    # Do not turn NOW alone, conditional wording or unknown clauses into entries.
    if any(re.fullmatch(r'(?:NOW )?(?:OPEN|OPENING)(?: ONE)?(?: NEW| MORE| EXTRA| AGAIN)? GOLD (?:BUYS?|SELLS?)(?: POSITION)?(?: NOW)?',line) for line in lines):
        lines=[line for line in lines if line!='NOW']
    joined='\n'.join(lines)
    first=re.fullmatch(r'CLOSE THE FIRST GOLD (BUYS|SELLS) (?:AROUND|AT) ENTRY',joined)
    if first:
        return Intent('INTERPRETED',(Operation('CLOSE',scope='SIDE',
            side='BUY' if first[1]=='BUYS' else 'SELL',condition='FIRST_ENTRY_AT_OR_BETTER'),),evidence=evidence)
    # Reviewed three-clause instruction: immediate side protection followed by
    # a conditional close. Both stated price conditions survive interpretation.
    compound=re.fullmatch(r'KEEP YOUR GOLD (BUY|SELL) STOPLOSSES AT ('+NUMBER+r')\n'
        r'IF IT COMES CLOSE TO ENTRY ('+NUMBER+r')[-\u2013]('+NUMBER+r')\nCLOSE AROUND ENTRY',joined)
    if compound:
        if Decimal(compound[3])>Decimal(compound[4]):
            return Intent('UNSUPPORTED',reason='INVALID_EXIT_RANGE',evidence=evidence)
        return Intent('INTERPRETED',(
            Operation('AMEND_SL',scope='SIDE',side=compound[1],price=compound[2]),
            Operation('CLOSE',scope='SIDE',side=compound[1],price=compound[3],
                      condition='ENTRY_EXIT_RANGE:'+compound[4],evidence_line=2)),evidence=evidence)
    if lines and lines[0] == 'ENTER AGAIN' and all(x in ('DOUBLE LOTSIZE','DOUBLE LOT') for x in lines[1:]):
        operations = (Operation('PRECURSOR',scope='NONE',condition='REENTER_RECENT_CONTRACT'),)
        if len(lines) == 2:
            operations += (Operation('SIZE',scope='NONE',condition='DOUBLE_REQUEST_ONLY'),)
        return Intent('INTERPRETED',operations,evidence=evidence)
    precursor=re.fullmatch(r'OPEN GOLD (BUYS|SELLS) DOUBLE LOTSIZE\n('+NUMBER+r')',joined)
    if precursor:
        return Intent('INTERPRETED',(Operation('PRECURSOR',scope='NONE',side='BUY' if precursor[1]=='BUYS' else 'SELL',
                       price=precursor[2],condition='MISSING_COMPLETE_CONTRACT'),
                       Operation('SIZE',scope='NONE',condition='DOUBLE_REQUEST_ONLY')),evidence=evidence)
    conditional=re.fullmatch(r"IF IT DIDN'T HIT FOR YOU\nHOLD TILL ("+NUMBER+r')',joined)
    if conditional:
        return Intent('INTERPRETED',(Operation('CONDITION',price=conditional[1],condition='ALLOCATION_STILL_OPEN'),),evidence=evidence)
    conditional=re.fullmatch(r'IF YOU ENTERED AT ('+NUMBER+r')\nMOVE TP TO ('+NUMBER+r')',joined)
    if conditional:
        return Intent('INTERPRETED',(Operation('AMEND_TP',price=conditional[2],
                       condition='ENTRY_AND_ALLOCATION_REQUIRED:'+conditional[1]),),evidence=evidence)
    ops=[]
    for index,line in enumerate(lines):
        def add(action,**kw):ops.append(Operation(action,evidence_line=index,**kw))
        expanded=extra_clause(line,lines,NUMBER)
        if expanded is not None:
            for operation in expanded:add(**operation)
            continue
        reviewed=reviewed_clause(line,lines)
        if reviewed is not None:
            for operation in reviewed:add(**operation)
            continue
        # Only reviewed annotation forms may be ignored. Unknown clauses invalidate
        # the entire proposal; negations/conditions cannot leave a partial action.
        if line in ('OK','OKAY','PROFIT','DOUBLE LOTSIZE','DOUBLE LOT','DOUBLE LOTSIXE','DOUBLE LOTSIZE NOW'):
            if line.startswith('DOUBLE'):add('SIZE',scope='NONE',condition='DOUBLE_REQUEST_ONLY')
            continue
        if re.fullmatch(r'[+-] ?'+NUMBER+r' (?:PIPS?|POPS)(?: PROFIT(?: SECURED)?)?',line):continue
        if line in ("WE GONNA HEDGE","LET'S HEDGE AGAIN"):
            add('HEDGE',scope='NONE');continue
        if line=='AND CLOSE THERE TP 1':
            add('CONTINUE_CLOSE',allocation='1');continue
        correction=re.fullmatch(r'I MEAN ('+NUMBER+r')\*?(?: LOL)?',line)
        if correction:add('CORRECTION',price=correction[1]);continue
        if line=='ENTER THIS ONE WITH HIGH LOT':
            add('SIZE',scope='NONE',condition='UNSPECIFIED_SIZE');continue
        opened=re.fullmatch(r'(?:NOW )?(?:OPEN|OPENING)(?: ONE)?(?: NEW| MORE| EXTRA| AGAIN)? GOLD (BUYS?|SELLS?)(?: POSITION)?(?: NOW| ASWELL FOR THE HEDGE)?',line)
        if opened:
            add('ADD' if 'EXTRA' in line else 'PRECURSOR',scope='NONE',side='BUY' if opened[1].startswith('BUY') else 'SELL',
                condition='HEDGE_MISSING_COMPLETE_CONTRACT' if 'FOR THE HEDGE' in line else 'MISSING_COMPLETE_CONTRACT');continue
        if line in ('OPEN EXTRA POSITIONS HERE','WITH EXTRA POSITIONS ON GOLD SELLS'):
            add('ADD',scope='NONE',side='SELL' if line.endswith('SELLS') else None,condition='UNSPECIFIED_SIZE_AND_COUNT');continue
        closed=re.fullmatch(r'CLOSE (THIS HERE|GOLD BUYS|GOLD SELLS)(?: WITH)?(?: [+-] ?'+NUMBER+r' PIPS)?',line)
        if closed:
            side='BUY' if closed[1]=='GOLD BUYS' else 'SELL' if closed[1]=='GOLD SELLS' else None
            add('CLOSE',scope='SIDE' if side else 'CONTEXT',side=side);continue
        stop=re.fullmatch(r'(?:MOVE|MOVING|KEEP)? ?(?:(?:MY|YOUR|ALL) )?GOLD (?:(BUY|SELL) )?STOPLOSS(?:ES)? (?:BACK )?(?:TO|AT) (ENTRY|'+NUMBER+r')(?: TO BE SAFE FROM WICKS| AND TRUST THE PROCESS)?',line)
        if not stop:
            stop=re.fullmatch(r'MOVE SL OF GOLD (BUYS|SELLS) BACK TO (ENTRY)',line)
        if stop:
            side=('BUY' if stop[1].startswith('BUY') else 'SELL') if stop[1] else None
            scope='SIDE' if side else 'BASKET' if ('ALL ' in line or 'STOPLOSSES' in line) else 'CONTEXT'
            add('MOVE_SL_TO_ENTRY' if stop[2]=='ENTRY' else 'AMEND_SL',scope=scope,side=side,price=None if stop[2]=='ENTRY' else stop[2]);continue
        if line=='KEEP THE GOLD BUYS OPEN':
            add('HOLD',scope='SIDE',side='BUY');continue
        if line=='EXPECTING THE NEWS TO PUMP UP THE PRICE' and lines[0]=='KEEP THE GOLD BUYS OPEN':continue
        if line=='THIS ONE IS STILL RUNNING':add('HOLD');continue
        if line=='SL HIT':add('CLAIM',condition='SL_HIT');continue
        # Reuse reviewed full-clause grammar, preserving its TP1 confirmation condition.
        old=interpret(replace(event,text=line,caption=None),provider)
        if old['status'] in ('INTERPRETED','CLAIM_ONLY'):
            for o in old['operations']:
                add(o['action'],allocation=str(o['allocation']),price=o.get('price'),
                    condition='CONFIRMED_TP1_CLOSE' if o.get('requires_confirmed_tp1_close') else None)
            for c in old['claims']:
                if c['kind']=='TP_CLAIM':add('CLAIM',allocation=str(c['allocation']),condition='TP_HIT')
            continue
        return Intent('UNSUPPORTED',reason='UNRECOGNISED_CLAUSE',evidence=evidence)
    # A claim is not a command or a broker fill. Only an explicit TP1 close
    # requires closing that allocation before protecting the runner.
    first=any(o.allocation=='1' and o.action=='CLOSE' for o in ops)
    if first:
        ops=[replace(o,allocation='2',condition='CONFIRMED_TP1_CLOSE') if o.action=='MOVE_SL_TO_ENTRY' and o.scope=='CONTEXT' else o for o in ops]
    # An unspecified TP boast supplies no allocation or fill evidence. Preserve
    # a separate explicit move-to-entry instruction for the owned open legs.
    if any(o.action=='HOLD' for o in ops) and any(o.action=='CLOSE' for o in ops):
        return Intent('UNSUPPORTED',reason='CONFLICTING_ACTIONS',evidence=evidence)
    return Intent('INTERPRETED' if ops else 'ANNOTATION',tuple(ops),evidence=evidence)


ENTRY_MARKER_SECONDS = 300


def is_entry_marker(action, condition):
    return action in ('HEDGE', 'ADD') or condition == 'HEDGE_MISSING_COMPLETE_CONTRACT'


def entry_marker(events, at):
    """Latest explicit, unconsumed hedge/add context; never supplies order fields."""
    recent=[x for x in events if 0<(at-datetime.fromisoformat(x['context_at'])).total_seconds()<=ENTRY_MARKER_SECONDS]
    hedge=next((x for x in reversed(recent) if any(is_entry_marker(o['action'], o.get('condition'))
                for o in x['intent']['operations'])),None)
    prior_entries=[x for x in recent if hedge and x['context_at']>=hedge['context_at'] and x['intent']['status']=='ENTRY']
    return hedge if hedge and not prior_entries else None


def entry_mode(events, at):
    marker=entry_marker(events,at)
    if not marker:return 'INDEPENDENT_IDEA'
    return 'HEDGE_CANDIDATE' if any(o['action']=='HEDGE' or o.get('condition')=='HEDGE_MISSING_COMPLETE_CONTRACT'
                                  for o in marker['intent']['operations']) else 'ADDON_CANDIDATE'


class WorkflowLedger:
    """Durable, replayable channel ideas, NEVER broker positions or fill evidence."""
    def __init__(self, provider, chat_id, state=None):
        self.provider,self.chat_id=provider,chat_id
        self.state=state or dict(version=VERSION,provider=provider,chat_id=chat_id,events=[],ideas={},nodes={},seen=[],last_at=None)
        self.state.setdefault('rejected_contracts',{})
        if (self.state['version'],self.state['provider'],self.state['chat_id'])!=(VERSION,provider,chat_id):
            raise ValueError('P2_WORKFLOW_BINDING')

    def save(self,path):
        from trading_app.p2.storage.journal import atomic_json
        atomic_json(path,self.state)

    def apply(self,event,at,*,reviewed_intent=None):
        if event.chat_id!=self.chat_id:raise ValueError('P2_WORKFLOW_CHANNEL')
        if at.utcoffset() is None:raise ValueError('P2_WORKFLOW_TIME')
        identity=digest(asdict(event));s=self.state
        if identity in s['seen']:return None
        if s['last_at'] and at<datetime.fromisoformat(s['last_at']):raise ValueError('P2_WORKFLOW_OUT_OF_ORDER')
        parsed = parse_observation(event,self.provider,identity)
        intent=_understand(event,self.provider,parsed);key=str(event.message_id)
        if reviewed_intent is not None and intent.status == 'UNSUPPORTED':
            intent = reviewed_intent
        result=dict(event_id=identity,message_id=event.message_id,source_at=str(event.published_at),received_at=str(event.observed_at),
                    edited_at=event.edited_at.isoformat() if event.edited_at else None,
                    context_at=at.isoformat(),capture_mode=str(event.capture_mode),kind=str(event.kind),intent=asdict(intent),
                    links=[],execution_eligible=False,broker_targets=[],broker_state='NOT_SUPPLIED')
        semantic=digest([event.text,event.caption,event.reply_to_message_id,event.reply_to_chat_id,str(event.published_at)])
        previous=s['nodes'].get(key)
        if previous:
            result['resolution']='DUPLICATE_CONTENT' if previous['semantic']==semantic and intent.status!='REMOVED' else 'REVISION_REVIEW_REQUIRED'
            if result['resolution']=='REVISION_REVIEW_REQUIRED':
                previous['invalidated']=True
                if key in s['ideas']:s['ideas'][key]['invalidated']=True
                for idea in s['ideas'].values():
                    if idea.get('correction_message_id')==event.message_id:idea['invalidated']=True
                for old in s['events']:
                    proposal=old.get('correction_proposal')
                    if proposal and (old['message_id']==event.message_id or proposal['source_key'].endswith(':'+key)):
                        proposal.pop('corrected_contract',None)
                        proposal.update(status='CORRECTION_BLOCKED',reason='SOURCE_REVISION_CHANGED')
        elif intent.status=='REMOVED':
            result['resolution']='SOURCE_REMOVED'
            s['nodes'][key]=dict(semantic=semantic,reply=None,at=at.isoformat(),targets=[],invalidated=True)
        else:
            self._resolve(event,at,intent,result,parsed)
            if parsed.reason=='INVALID_PRICE_GEOMETRY':
                s['rejected_contracts'][key]=json.loads(json.dumps(asdict(event),default=str))
            if (event.reply_to_chat_id in (None,event.chat_id) and event.reply_to_message_id is not None
                    and str(event.reply_to_message_id) in s['rejected_contracts']):
                reference=str(event.reply_to_message_id)
                node=s['nodes'].get(reference,{})
                operations=[o for o in intent.operations if o.action in ('CORRECTION','AMEND_SL') and o.price]
                if len(operations)==1 and len(intent.operations)==1 and not node.get('invalidated',True):
                    from trading_app.p2.signals.corrections import propose_stop_correction
                    from trading_app.p2.signals.pipeline import observation_from_row
                    result['correction_proposal']=propose_stop_correction(observation_from_row({'observation':s['rejected_contracts'][reference]}),
                                                                         event,self.provider,operations[0].price)
            s['nodes'][key]=dict(semantic=semantic,reply=event.reply_to_message_id,at=at.isoformat(),
                                 targets=sorted({x for link in result['links'] for x in link['targets']}),invalidated=False)
        s['events'].append(result);s['seen'].append(identity);s['last_at']=at.isoformat()
        if intent.status=='REMOVED':
            # Preserve the removal decision, not the removed text/parsed payload.
            for old in s['events']:
                if old['message_id']==event.message_id:
                    old['intent']=asdict(Intent('REMOVED',reason='SOURCE_REMOVED'));old['links']=[]
            s['ideas'].pop(key,None)
            for idea_key in list(s['ideas']):
                if s['ideas'][idea_key].get('correction_message_id')==event.message_id:
                    s['ideas'].pop(idea_key)
            s['rejected_contracts'].pop(key,None)
            # Derived proposals contain fields from the removed contract too.
            for old in s['events']:
                proposal=old.get('correction_proposal')
                if old['message_id']==event.message_id or proposal and proposal['source_key'].endswith(':'+key):
                    old.pop('correction_proposal',None)
        return result

    def _reply(self,event,at):
        if event.reply_to_chat_id not in (None,event.chat_id):return [],'CROSS_CHANNEL_REPLY'
        key=str(event.reply_to_message_id);visited=set()
        for _ in range(8):
            if key in visited:return [],'REPLY_CYCLE'
            visited.add(key);node=self.state['nodes'].get(key)
            if not node or node.get('invalidated') or datetime.fromisoformat(node['at'])>at:return [],'REPLY_UNAVAILABLE'
            if key in self.state['ideas']:return [key],'EXACT_REPLY' if len(visited)==1 else 'REPLY_CHAIN'
            if node['reply'] is not None:key=str(node['reply']);continue
            if len(node['targets'])==1:
                target=node['targets'][0]
                if target not in self.state['ideas'] or self.state['ideas'][target].get('invalidated'):
                    return [],'REPLY_UNAVAILABLE'
                return node['targets'],'REPLY_TO_LINKED_INSTRUCTION'
            return [],'REPLY_UNRESOLVED'
        return [],'REPLY_DEPTH_LIMIT'

    def _resolve(self,event,at,intent,result,parsed):
        s=self.state;key=str(event.message_id);result['resolution']=intent.status
        ideas={k:v for k,v in s['ideas'].items() if not v.get('invalidated')}
        for op in intent.operations:
            targets=[];reason='NO_TRADE_REFERENCE';extra={}
            if op.action=='ENTRY':
                # Context marker is bounded and never fills missing order fields.
                mode=entry_mode(s['events'],at)
                s['ideas'][key]=dict(side=parsed.side,at=at.isoformat(),source_key=parsed.source_key,sl=parsed.stop_loss,
                                    entry_low=parsed.entry_low,entry_high=parsed.entry_high,
                                    targets=dict(parsed.targets),mode=mode,invalidated=False,broker_status='UNKNOWN')
                targets=[key];reason='NEW_IDEA_NOT_ORDER';extra['entry_mode']=mode
                if mode=='HEDGE_CANDIDATE':extra['retain_opposite_candidates']=[k for k,v in ideas.items() if v['side']!=parsed.side]
            elif op.condition=='FIRST_ENTRY_AT_OR_BETTER':
                reason='ORDINAL_BROKER_COHORT_REQUIRED'
            elif op.action in ('PRECURSOR','ADD','SIZE','HEDGE'):
                reason='CONTEXT_ONLY_NO_ORDER'
            elif op.action in ('CORRECTION','CONTINUE_CLOSE'):
                action='AMEND_SL' if op.action=='CORRECTION' else 'CONDITION'
                limit=1800 if op.action=='CORRECTION' else 120
                prior=[(x,l) for x in s['events'] if 0<(at-datetime.fromisoformat(x['context_at'])).total_seconds()<=limit
                       for l in x['links'] if l['operation']['action']==action]
                if op.condition=='ALLOCATION_FRAGMENT':
                    prior=[(x,l) for x,l in prior if l['operation'].get('condition')=='ALLOCATION_UNSPECIFIED']
                if event.reply_to_message_id:
                    reply_targets,_=self._reply(event,at)
                    prior=[(x,l) for x,l in prior if reply_targets and l['targets']==reply_targets]
                if prior:
                    latest=max(x['context_at'] for x,_ in prior)
                    prior=[(x,l) for x,l in prior if x['context_at']==latest]
                    # A correction after two simultaneous/compound SL directives
                    # must not pick the last clause merely by list order.
                    if len(prior)!=1:prior=[]
                if prior:
                    x,l=prior[-1]
                    # A new idea or intervening directive may change the referent.
                    intervening=[v for v in s['events'][s['events'].index(x)+1:]
                                 if v['intent']['status']=='ENTRY' or any(z['action'] not in ('CLAIM','SIZE') for z in v['intent']['operations'])]
                    if not intervening:
                        targets=l['targets'];reason=('CORRECTION_REFERENCE' if op.action=='CORRECTION' else
                            'ALLOCATION_FRAGMENT_REFERENCE' if op.condition=='ALLOCATION_FRAGMENT' else 'CONDITIONAL_REFERENCE')
                        extra=dict(prior_message_id=x['message_id'],condition_price=l['operation'].get('price'),
                                   prior_link_reason=l['reason'],effective_from=at.isoformat())
                if reason=='NO_TRADE_REFERENCE':reason='MISSING_UNIQUE_CONTINUATION'
            else:
                if event.reply_to_message_id:
                    targets,reason=self._reply(event,at)
                    if op.side and any(ideas.get(k,{}).get('side')!=op.side for k in targets):targets=[];reason='REPLY_SIDE_CONFLICT'
                elif op.scope in ('SIDE','BASKET'):
                    targets=[k for k,v in ideas.items() if op.side is None or v['side']==op.side]
                    reason='BASKET_CANDIDATES_REQUIRE_BROKER_STATE' if targets else 'NO_MATCHING_IDEAS'
                else:
                    # An older unresolved runner is NOT silently assumed closed.
                    candidates=[k for k,v in ideas.items() if datetime.fromisoformat(v['at'])<at]
                    targets=candidates if len(candidates)==1 else []
                    reason='UNIQUE_SOURCE_CONTEXT' if targets else 'AMBIGUOUS_SOURCE_CONTEXT' if candidates else 'NO_MATCHING_IDEAS'
                    extra['candidates']=candidates
                if op.condition in ('ENTRY_REFERENCE','ENTRY_REFERENCE_AT_OR_BETTER','EXTRA_ENTRY_REFERENCE'):
                    targets=[k for k in targets if ideas[k].get('entry_low') is not None and
                             Decimal(ideas[k]['entry_low'])<=Decimal(op.price)<=Decimal(ideas[k]['entry_high'])]
                    if not event.reply_to_message_id:
                        targets=[k for k,v in ideas.items() if (op.side is None or v['side']==op.side) and v.get('entry_low') is not None and
                                 Decimal(v['entry_low'])<=Decimal(op.price)<=Decimal(v['entry_high'])]
                    if len(targets)!=1:targets=[];reason='AMBIGUOUS_ENTRY_REFERENCE'
                    else:reason='EXPLICIT_ENTRY_REFERENCE'
                if op.action=='AMEND_SL' and op.price:
                    extra['risk_widening_candidates']=[k for k in targets if
                        (Decimal(op.price)-Decimal(ideas[k]['sl']))*(1 if ideas[k]['side']=='BUY' else -1)<0]
            result['links'].append(dict(operation=asdict(op),targets=targets,reason=reason,**extra))
