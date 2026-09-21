"""Deterministic two-allocation executor against an injected broker boundary.

Broker adapters are injected. No native order API is imported here.
Caller approval is an exact-settings digest, not an enable flag in a message.
"""
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from decimal import Decimal
import json

from trading_app.p2.shadow.inputs import fingerprint, number, timestamp
from trading_app.p2.signals.parser import PARSER_VERSION, PROFILES
from trading_app.p2.storage.journal import WriterLock, atomic_json


@dataclass(frozen=True)
class Settings:
    expected_server: str
    broker_symbol: str
    lots_per_allocation: str
    max_combined_risk_usd: str
    loss_limit_usd: str
    max_spread: str
    max_entry_deviation: str
    slippage_buffer: str
    cost_buffer_usd: str
    max_signal_age_seconds: str
    max_quote_age_seconds: str
    max_processing_age_seconds: str = '10'

    def __post_init__(self):
        from trading_app.p2.shadow.quote_capture import GOLD_SYMBOLS
        if 'exness' not in self.expected_server.lower() or self.broker_symbol not in GOLD_SYMBOLS['Exness']:
            raise ValueError('P2_DEMO_CONFIG_INVALID')
        for key,value in asdict(self).items():
            if key not in {'expected_server','broker_symbol'}:
                number(value,positive=key not in {'slippage_buffer','cost_buffer_usd'})

    @property
    def digest(self):
        return fingerprint(asdict(self))


def candidate(row, now, settings):
    obs, parsed = row['observation'], row['signal_parse']
    if (parsed.get('parser_version')!=PARSER_VERSION or row['provider_id'] not in PROFILES or
            parsed.get('provider_id')!=row['provider_id'] or parsed.get('source_revision')!=row['revision'] or
            parsed.get('source_key')!=row['key']):
        raise ValueError('P2_DEMO_PARSE_SOURCE_MISMATCH')
    if (obs['capture_mode']!='LIVE_CAPTURE' or obs['kind']!='NEW' or obs['edited_at'] or
            parsed['status']!='PARSED' or parsed['action']!='NEW_SIGNAL' or parsed['entry_kind']!='PROVIDER_PRICE' or
            parsed['symbol']!='XAUUSD' or parsed['side'] not in {'BUY','SELL'} or
            not {1,2} <= dict(parsed['targets']).keys()):
        raise ValueError('P2_DEMO_FRESH_INITIAL_SIGNAL_REQUIRED')
    for field in ('published_at','observed_at'):
        age=(now-timestamp(obs[field])).total_seconds()
        limit = settings.max_signal_age_seconds if field == 'published_at' else settings.max_processing_age_seconds
        if not 0<=age<=float(limit):
            raise ValueError('P2_DEMO_STALE_SIGNAL')
    if parsed.get('expires_at') and now>=timestamp(parsed['expires_at']):
        raise ValueError('P2_DEMO_EXPIRED_SIGNAL')
    # Provider delivery delay is different from our own processing backlog.
    # A minute-old post can be actionable immediately on receipt; receipt must
    # never reset the publication-age bound or allow an old queued callback.
    deadline = min(timestamp(obs['published_at']) + timedelta(seconds=float(settings.max_signal_age_seconds)),
                   timestamp(obs['observed_at']) + timedelta(seconds=float(settings.max_processing_age_seconds)))
    if parsed.get('expires_at'):
        deadline = min(deadline, timestamp(parsed['expires_at']))
    return {'key':fingerprint(row['key']), 'side':parsed['side'], 'entry_low':parsed['entry_low'],
            'valid_until':deadline.isoformat(),
            'entry_high':parsed['entry_high'], 'sl':parsed['stop_loss'], 'targets':dict(parsed['targets'])}


def plans(signal, snapshot, settings, now):
    """Revalidate combined risk and broker geometry before either allocation."""
    if (snapshot['broker']!='Exness' or snapshot['server']!=settings.expected_server or
            snapshot['symbol']!=settings.broker_symbol or snapshot['currency']!='USD' or
            snapshot['demo'] is not True or snapshot['hedging'] is not True or
            snapshot['connected'] is not True or snapshot['trade_allowed'] is not True):
        raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
    if number(snapshot['loss_used_usd'])>=number(settings.loss_limit_usd):
        raise ValueError('P2_DEMO_LOSS_LIMIT')
    age=(now-timestamp(snapshot['quote_at'])).total_seconds()
    if not 0<=age<=float(settings.max_quote_age_seconds):
        raise ValueError('P2_DEMO_STALE_QUOTE')
    bid,ask=number(snapshot['bid'],positive=True),number(snapshot['ask'],positive=True)
    if ask<bid or ask-bid>number(settings.max_spread):
        raise ValueError('P2_DEMO_SPREAD_LIMIT')
    lot=number(settings.lots_per_allocation,positive=True)
    if not number(snapshot['volume_min'],positive=True)<=lot<=number(snapshot['volume_max'],positive=True) or lot%number(snapshot['volume_step'],positive=True):
        raise ValueError('P2_DEMO_VOLUME_INVALID')
    long=signal['side']=='BUY'; direction=Decimal(1) if long else Decimal(-1)
    entry=ask if long else bid; exit_price=bid if long else ask
    worst=entry+direction*number(settings.slippage_buffer)
    if max(number(signal['entry_low'])-worst,worst-number(signal['entry_high']),Decimal(0))>number(settings.max_entry_deviation):
        raise ValueError('P2_DEMO_ENTRY_DISTANCE')
    sl=number(signal['sl'],positive=True)
    minimum=number(snapshot['stops_distance'])
    tick=number(snapshot['tick_size'],positive=True)
    targets=[number(signal['targets'][i],positive=True) for i in (1,2)]
    if direction*(targets[1]-targets[0])<=0 or any(price%tick for price in [sl,*targets]) or direction*(exit_price-sl)<=0 or direction*(exit_price-sl)<minimum or any(direction*(tp-exit_price)<minimum or direction*(tp-worst)<=0 for tp in targets):
        raise ValueError('P2_DEMO_PROTECTION_INVALID')
    risk=abs(worst-sl)*number(snapshot['contract_size'],positive=True)*lot*2+number(settings.cost_buffer_usd)
    if risk>number(settings.max_combined_risk_usd) or risk+number(snapshot['loss_used_usd'])>number(settings.loss_limit_usd):
        raise ValueError('P2_DEMO_COMBINED_RISK_LIMIT')
    if snapshot['pending_orders'] or any(p['signal_key']!=signal['key'] for p in snapshot['positions']) or len(snapshot['positions'])>1:
        raise ValueError('P2_DEMO_EXPOSURE_LIMIT')
    # Two sequential orders are not an atomic transaction. Every request carries
    # its own server-side protection; no post-fill SL attachment is assumed.
    return [{'client_key':fingerprint([signal['key'],i]),'signal_key':signal['key'],
             'allocation':i,'side':signal['side'],'symbol':settings.broker_symbol,
             'volume':str(lot),'price':str(entry),'sl':str(sl),'tp':str(targets[i-1]),
             'combined_risk_usd':str(risk),'slippage_buffer':settings.slippage_buffer,
             'contract_size':snapshot['contract_size'], 'valid_until':signal['valid_until']} for i in (1,2)]


def confirmed(request, evidence):
    direction=Decimal(1) if request['side']=='BUY' else Decimal(-1)
    return (evidence.get('status')=='FILLED' and evidence.get('client_key')==request['client_key'] and
            evidence.get('price') is not None and
            direction*(number(evidence['price'],positive=True)-number(request['sl']))>0 and
            direction*(number(request['tp'])-number(evidence['price'],positive=True))>0 and
            direction*(number(evidence['price'],positive=True)-number(request['price']))<=number(request['slippage_buffer']) and
            all(evidence.get(k)==request[k] for k in ('side','symbol','volume','sl','tp')))


class Engine:
    def __init__(self,path,settings,clock):
        self.path,self.settings,self.clock=path,settings,clock

    def read(self):
        state=json.loads(self.path.read_text()) if self.path.exists() else {
            'version':1,'settings_digest':self.settings.digest,'account_key':None,'halted':False,'signals':{}}
        if state['version']!=1 or state['settings_digest']!=self.settings.digest:
            raise ValueError('P2_DEMO_SETTINGS_CHANGED')
        if self.path.with_suffix('.stop').exists():
            state['halted']=True
        return state

    def stop(self):
        # Independent of the execution lock so an operator can block the second
        # allocation while a first request is in flight. It cannot undo a fill.
        atomic_json(self.path.with_suffix('.stop'),{'stopped':True})

    def execute(self,row,broker,approved_digest):
        with WriterLock(self.path.with_suffix('.lock')):
            state=self.read()
            if approved_digest!=self.settings.digest:
                raise ValueError('P2_DEMO_SETTINGS_NOT_APPROVED')
            if state['halted']:
                raise ValueError('P2_DEMO_HALTED')
            signal=candidate(row,self.clock(),self.settings)
            key=signal['key']
            if key in state['signals']:
                return state['signals'][key]
            if any(s['state']!='SETTLED' for s in state['signals'].values()):
                raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
            snapshot=broker.snapshot()
            if state['account_key'] and snapshot['account_key']!=state['account_key']:
                raise ValueError('P2_DEMO_ACCOUNT_CHANGED')
            requests=plans(signal,snapshot,self.settings,self.clock())
            if snapshot['positions']:
                raise ValueError('P2_DEMO_EXPOSURE_LIMIT')
            state['account_key']=snapshot['account_key']
            record={'state':'PREPARED','legs':[]}
            state['signals'][key]=record
            atomic_json(self.path,state)
            try:
                for index in range(2):
                    if self.path.with_suffix('.stop').exists():
                        raise ValueError('P2_DEMO_HALTED')
                    fresh=broker.snapshot()
                    if fresh['account_key']!=state['account_key']:
                        raise ValueError('P2_DEMO_ACCOUNT_CHANGED')
                    candidate(row,self.clock(),self.settings)
                    current_requests=plans(signal,fresh,self.settings,self.clock())
                    request=current_requests[index]
                    if index and not confirmed(record['legs'][0]['request'],broker.evidence(record['legs'][0]['request'])):
                        raise ValueError('P2_DEMO_FIRST_LEG_NOT_PROTECTED')
                    if index:
                        first=record['legs'][0]['request']; fill=broker.evidence(first)
                        actual_risk=abs(number(fill['price'])-number(first['sl']))*number(first['volume'])*number(first['contract_size'])
                        combined=actual_risk+(number(request['combined_risk_usd'])-number(self.settings.cost_buffer_usd))/2+number(self.settings.cost_buffer_usd)
                        if combined>number(self.settings.max_combined_risk_usd) or combined+number(fresh['loss_used_usd'])>number(self.settings.loss_limit_usd):
                            raise ValueError('P2_DEMO_COMBINED_RISK_LIMIT')
                    if hasattr(broker, 'prepare_pair'):
                        if index:
                            current_requests[0] = record['legs'][0]['request']
                        broker.prepare_pair(current_requests)
                    if broker.check(request) is not True:
                        raise ValueError('P2_DEMO_BROKER_CHECK_REJECTED')
                    leg={'request':request,'status':'SUBMITTING'}
                    record['legs'].append(leg); record['state']='SUBMITTING'
                    # The durable intent precedes the external side effect. A
                    # crash here is uncertain, never permission to resend.
                    atomic_json(self.path,state)
                    evidence=broker.submit(request)
                    if not confirmed(request,evidence):
                        raise ValueError('P2_DEMO_FILL_UNCONFIRMED')
                    leg['status']='FILLED'
                    atomic_json(self.path,state)
                record['state']='OPEN_PAIR'
            except Exception:
                state['halted']=True; record['state']='REQUIRES_REVIEW'
                atomic_json(self.path,state)
                raise
            atomic_json(self.path,state)
            return record

    def reconcile(self,broker,*,monitoring=False):
        with WriterLock(self.path.with_suffix('.lock')):
            state=self.read()
            snapshot=broker.snapshot(require_fresh_quote=False) if monitoring else broker.snapshot()
            if state['account_key']!=snapshot['account_key'] or snapshot['demo'] is not True:
                raise ValueError('P2_DEMO_ACCOUNT_CHANGED')
            for record in state['signals'].values():
                statuses=[]
                for leg in record['legs']:
                    evidence=broker.evidence(leg['request'])
                    closed=evidence.get('status')=='CLOSED' and evidence.get('client_key')==leg['request']['client_key'] and evidence.get('history_verified') is True
                    statuses.append('CLOSED' if closed else 'FILLED' if confirmed(leg['request'],evidence) else 'UNKNOWN')
                # Checked recovery may retire one already-closed allocation.
                # Keep that explicit partial outcome across later reconciliations;
                # an unreviewed one-leg record still cannot clear itself.
                recovered_partial = (len(statuses)==1 and
                                     record.get('completion')=='PARTIAL_PAIR_CLOSED')
                if (len(statuses)==2 or recovered_partial) and all(s=='CLOSED' for s in statuses):
                    record['state']='SETTLED'
                elif len(statuses)==2 and all(s in {'CLOSED','FILLED'} for s in statuses):
                    record['state']='OPEN_PAIR'
                else:
                    record['state']='REQUIRES_REVIEW'; state['halted']=True
            # Reconciliation reports evidence; it never clears the stop switch
            # or resubmits a missing/ambiguous allocation.
            atomic_json(self.path,state)
            return state
