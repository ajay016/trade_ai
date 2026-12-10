"""Deterministic trade-group executor against an injected broker boundary.

Broker adapters are injected. No native order API is imported here.
Caller approval is an exact-settings digest, not an enable flag in a message.
"""
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timedelta
from decimal import Decimal
import json
from time import sleep

from trading_app.p2.demo.quote_guard import DecisionRejected, NoSendQuoteMove, retry_unsent_check, require_fresh_snapshot
from trading_app.p2.demo.group_sizing import volumes
from trading_app.p2.demo.delivery import live_snapshot
from trading_app.p2.shadow.inputs import fingerprint, number, timestamp
from trading_app.p2.signals.parser import PARSER_VERSION, PROFILES
from trading_app.p2.storage.journal import WriterLock, atomic_json
from trading_app.p2.demo.equity_sizing import POLICY as EQUITY_POLICY, PRICE_POLICIES, lots, exceeds_cap
from trading_app.p2.demo.stop_distance import POLICY as DISTANCE_RISK, select as select_stop
from trading_app.p2.demo.equity_stop import POLICY as EQUITY_STOP, entry_stop


@dataclass(frozen=True)
class Settings:
    expected_server: str
    broker_symbol: str
    lots_per_allocation: str
    max_combined_risk_usd: str
    loss_limit_usd: str  # Legacy signed-setting field; no longer an entry/recovery gate.
    max_spread: str
    max_entry_deviation: str
    slippage_buffer: str
    cost_buffer_usd: str
    max_signal_age_seconds: str
    max_quote_age_seconds: str
    max_processing_age_seconds: str = '10'

    def __post_init__(self):
        validate_settings(self, 'Exness')

    @property
    def digest(self):
        return fingerprint(asdict(self))


def validate_settings(settings, broker_name, *, reviewed_product=False):
    """Share numeric validation without changing legacy serialized settings."""
    from trading_app.p2.shadow.quote_capture import GOLD_SYMBOLS
    if reviewed_product:
        if any(not isinstance(v,str) or not v.strip() or len(v)>120 or not v.isprintable()
               for v in (broker_name,settings.expected_server,settings.broker_symbol)):
            raise ValueError('PRODUCT_CONTRACT_INVALID')
    elif (broker_name not in GOLD_SYMBOLS or broker_name.lower() not in settings.expected_server.lower()
            or settings.broker_symbol not in GOLD_SYMBOLS[broker_name]):
        raise ValueError('P2_DEMO_CONFIG_INVALID')
    for field in fields(Settings):
        key,value=field.name,getattr(settings,field.name)
        if key not in {'expected_server','broker_symbol','broker_name'}:
            if (key == 'lots_per_allocation' and value == EQUITY_POLICY or
                    key == 'max_combined_risk_usd' and value in PRICE_POLICIES):
                continue
            number(value,positive=key not in {'slippage_buffer','cost_buffer_usd'})
    if (settings.lots_per_allocation == EQUITY_POLICY) != (settings.max_combined_risk_usd in PRICE_POLICIES):
        raise ValueError('P2_EQUITY_POLICY_SETTINGS_MISMATCH')


def allocation_targets(provider_targets):
    targets = dict(provider_targets)
    if targets.keys() == {1, 2, 3}:
        # The channel counts ten gold pips per price unit, regardless of MT5 quote precision.
        gap = abs(number(targets[2], positive=True) - number(targets[1], positive=True))
        second_target = 3 if gap < Decimal('5.00') else 2
        return {1: targets[1], 2: targets[second_target]}
    return targets


def candidate(row, now, settings, *, pending_enabled=False):
    obs, parsed = row['observation'], row['signal_parse']
    if (parsed.get('parser_version')!=PARSER_VERSION or row['provider_id'] not in PROFILES or
            parsed.get('provider_id')!=row['provider_id'] or parsed.get('source_revision')!=row['revision'] or
            parsed.get('source_key')!=row['key']):
        raise ValueError('P2_DEMO_PARSE_SOURCE_MISMATCH')
    if live_snapshot(obs) and parsed['status']=='PARSED' and parsed['action']=='NEW_SIGNAL' and parsed['entry_kind']=='STOP':
        raise ValueError('P2_PENDING_STOP_UNSUPPORTED')
    if (not live_snapshot(obs) or
            parsed['status']!='PARSED' or parsed['action']!='NEW_SIGNAL' or parsed['entry_kind'] not in ({'PROVIDER_PRICE','LIMIT'} if pending_enabled else {'PROVIDER_PRICE'}) or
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
    from .channel_sizing import requested
    return {'key':fingerprint(row['key']), 'side':parsed['side'], 'entry_low':parsed['entry_low'],
            'channel_size_request':requested(row), 'provider_targets':dict(parsed['targets']),
            **({'trades_per_group': row['provisional_entry']['trades_per_group']}
               if 'trades_per_group' in row.get('provisional_entry', {}) else {}),
            'valid_until':deadline.isoformat(), 'entry_kind':parsed['entry_kind'],
            'provider_expires_at':parsed.get('expires_at'),
            'entry_high':parsed['entry_high'], 'sl':parsed['stop_loss'], 'targets':allocation_targets(parsed['targets'])}


def account_mode_allowed(snapshot, settings):
    # Only an explicitly bound product adapter can use a real account. Legacy
    # demo commands continue rejecting live snapshots, even with forged markers.
    if snapshot['demo'] is True:
        return snapshot.get('execution_environment', 'demo') == 'demo'
    from .account_adapter import AccountSettings
    return (isinstance(settings, AccountSettings) and snapshot['demo'] is False
            and snapshot.get('execution_environment') == 'live')


def plans(signal, snapshot, settings, now):
    """Revalidate combined risk and broker geometry before either allocation."""
    from .account_funds import require_entry_equity
    # Legacy geometry-only simulations omit account funds. Native admission
    # always requires them; actual broker snapshots include equity_usd.
    if 'equity_usd' in snapshot:
        require_entry_equity(snapshot)
    if signal.get('entry_kind') == 'LIMIT':
        from trading_app.p2.demo.pending import limit_plans
        return limit_plans(dict(signal, entry_kind='LIMIT_GEOMETRY'), snapshot, settings, now)
    if (snapshot['broker']!=getattr(settings,'broker_name','Exness') or snapshot['server']!=settings.expected_server or
            snapshot['symbol']!=settings.broker_symbol or snapshot['currency']!='USD' or
            not account_mode_allowed(snapshot, settings) or snapshot['hedging'] is not True or
            snapshot['connected'] is not True or snapshot['trade_allowed'] is not True):
        raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
    age=require_fresh_snapshot(snapshot,settings,now)
    bid,ask=number(snapshot['bid'],positive=True),number(snapshot['ask'],positive=True)
    if ask<bid or ask-bid>number(settings.max_spread):
        raise ValueError('P2_DEMO_SPREAD_LIMIT')
    sizing = signal.get('equity_sizing')
    if settings.lots_per_allocation == EQUITY_POLICY and sizing is None:
        from .equity_sizing import freeze_entry
        sizing = freeze_entry(snapshot, signal.get('channel_size_request',1))
    lot=lots(settings,snapshot,sizing)
    if not number(snapshot['volume_min'],positive=True)<=lot<=number(snapshot['volume_max'],positive=True) or lot%number(snapshot['volume_step'],positive=True):
        raise ValueError('P2_DEMO_VOLUME_INVALID')
    long=signal['side']=='BUY'; direction=Decimal(1) if long else Decimal(-1)
    entry=ask if long else bid; exit_price=bid if long else ask
    worst=entry+direction*number(settings.slippage_buffer)
    distance=max(number(signal['entry_low'])-worst,worst-number(signal['entry_high']),Decimal(0))
    if distance>number(settings.max_entry_deviation):
        raise DecisionRejected('P2_DEMO_ENTRY_DISTANCE',{'quote_at':snapshot['quote_at'],
            'quote_age_seconds':age,'bid':str(bid),'ask':str(ask),'entry_low':signal['entry_low'],
            'entry_high':signal['entry_high'],'checked_entry':str(worst),'entry_distance':str(distance),
            'max_entry_deviation':settings.max_entry_deviation,'slippage_buffer':settings.slippage_buffer})
    sl=number(signal['sl'],positive=True)
    stop_audit=signal.get('stop_audit')
    if settings.max_combined_risk_usd == EQUITY_STOP:
        sl,stop_audit=entry_stop(sl,entry,signal['side'],snapshot,lot,settings)
    elif settings.max_combined_risk_usd == DISTANCE_RISK:
        # Before a fill exists use the executable quote (LIMIT uses its price).
        # Slippage remains included separately in money-risk/funding checks.
        sl,stop_audit=select_stop(sl,entry,signal['side'],snapshot['tick_size'])
    elif signal.get('apply_stop_cap') and settings.max_combined_risk_usd not in PRICE_POLICIES:
        from trading_app.p2.demo.stop_cap import capped_stop
        sl,stop_audit=capped_stop(sl,worst,signal['side'],snapshot,settings)
    minimum=number(snapshot['stops_distance'])
    tick=number(snapshot['tick_size'],positive=True)
    group_mode = signal.get('trades_per_group', snapshot.get('trades_per_group', 2))
    if group_mode not in (2, 3):
        raise ValueError('P2_DEMO_GROUP_MODE_INVALID')
    group_layout = {}
    if group_mode == 3:
        source = signal.get('provider_targets', signal['targets'])
        if sorted(source) not in ([1, 2], [1, 2, 3]):
            raise ValueError('P2_DEMO_PROTECTION_INVALID')
        prices = [number(source[i], positive=True) for i in sorted(source)]
        if any(direction * (b-a) <= 0 for a, b in zip(prices, prices[1:])):
            raise ValueError('P2_DEMO_PROTECTION_INVALID')
        amounts = volumes(lot, len(prices), snapshot['volume_min'], snapshot['volume_step'])
        group_layout = dict(allocations=list(amounts), provider_prices=[str(value) for value in prices],
                            volume_min=str(snapshot['volume_min']), volume_step=str(snapshot['volume_step']))
        targets = [prices[i-1] for i in amounts]
    else:
        amounts = {1: lot, 2: lot}
        targets = [number(signal['targets'][i], positive=True) for i in amounts]
    if direction*(targets[1]-targets[0])<=0 or any(price%tick for price in [sl,*targets]) or direction*(exit_price-sl)<=0 or direction*(exit_price-sl)<minimum or any(direction*(tp-exit_price)<minimum or direction*(tp-worst)<=0 for tp in targets):
        raise ValueError('P2_DEMO_PROTECTION_INVALID')
    # Owner removed the lifetime loss allowance on 2026-10-15. Historical
    # losses remain in the ledger; only this pair's risk is compared with its cap.
    risk=abs(worst-sl)*number(snapshot['contract_size'],positive=True)*lot*2+number(settings.cost_buffer_usd)
    if exceeds_cap(settings,risk):
        raise ValueError('P2_DEMO_COMBINED_RISK_LIMIT')
    if snapshot['pending_orders'] or any(p['signal_key']!=signal['key'] for p in snapshot['positions']) or len(snapshot['positions'])>1:
        raise ValueError('P2_DEMO_EXPOSURE_LIMIT')
    # Two sequential orders are not an atomic transaction. Every request carries
    # its own server-side protection; no post-fill SL attachment is assumed.
    return [{'client_key':fingerprint([signal['key'],i]),'signal_key':signal['key'],
             'allocation':i,'side':signal['side'],'symbol':settings.broker_symbol,
             'volume':str(amounts[i]),'price':str(entry),'sl':str(sl),'tp':str(target),
             **({'group_layout':group_layout} if group_layout else {}),
             'entry_context':{k:signal[k] for k in ('entry_low','entry_high','sl')},
             **({'equity_sizing':sizing} if sizing else {}),
             **({'stop_audit':stop_audit} if stop_audit else {}),
             'combined_risk_usd':str(risk),'slippage_buffer':settings.slippage_buffer,
             'contract_size':snapshot['contract_size'], 'valid_until':signal['valid_until']} for i,target in zip(amounts, targets)]


def confirmed(request, evidence):
    """Known, correctly sized and protected position; price quality is separate."""
    direction=Decimal(1) if request['side']=='BUY' else Decimal(-1)
    managed=evidence.get('managed_protection')
    if managed is not None and managed.get('client_key')!=request['client_key']:return False
    expected=managed if managed is not None else request
    from trading_app.p2.demo.protection_drift import valid as valid_tp_drift
    tp_matches=(evidence.get('tp') is not None and number(evidence['tp'])==number(expected['tp']))
    if not tp_matches and evidence.get('tp_drift'):
        tp_matches=valid_tp_drift(request,evidence,expected)
    from trading_app.p2.demo.protection_drift import valid_tightening
    sl_matches=(evidence.get('sl') is not None and number(evidence['sl'])==number(expected['sl']))
    if not sl_matches and evidence.get('sl_tightening'):
        sl_matches=valid_tightening(request,evidence,expected)
    from .partial_reduction import volume_confirmed
    return (evidence.get('status')=='FILLED' and evidence.get('client_key')==request['client_key'] and
            evidence.get('price') is not None and
            direction*(number(evidence['price'],positive=True)-number(request['sl']))>0 and
            direction*(number(request['tp'])-number(evidence['price'],positive=True))>0 and
            all(evidence.get(k)==request[k] for k in ('side','symbol')) and volume_confirmed(request,evidence) and
            sl_matches and tp_matches)


def adverse_slippage(request, evidence):
    direction=Decimal(1) if request['side']=='BUY' else Decimal(-1)
    return max(Decimal(0),direction*(number(evidence['price'])-number(evidence.get('submitted_price',request['price']))))


def confirmation_problem(request, evidence):
    """Explain a rejected fill without relaxing identity or protection checks."""
    if evidence.get('status')=='FILLED' and evidence.get('client_key')==request['client_key']:
        if evidence.get('sl') is not None and number(evidence['sl'])==0:
            return 'P2_DEMO_POSITION_STOP_MISSING'
        expected=evidence.get('managed_protection') or request
        if any(evidence.get(k) is not None and number(evidence[k])!=number(expected[k]) for k in ('sl','tp')):
            return 'P2_DEMO_POSITION_PROTECTION_MISMATCH'
    return 'P2_DEMO_FILL_OR_OWNERSHIP_UNCONFIRMED'


def accepted(request,evidence):
    from trading_app.p2.demo.pending import pending_confirmed
    return confirmed(request,evidence) or pending_confirmed(request,evidence)


def verified_unsent_partial(record, broker):
    """A proved one-fill/one-unsent pair is exposure, not an unknown submission.

    Native reservation checks still count its slot and actual risk. Never infer
    no-send from a missing engine leg alone, or retroactively submit that leg.
    """
    legs=record.get('legs',[])
    if (record.get('state')!='OPEN_PARTIAL'
            or record.get('completion') not in ('PARTIAL_PAIR_SLIPPAGE','PARTIAL_PAIR_QUOTE_MOVED')
            or record.get('unsent_allocations')!=[2] or len(legs)!=1
            or legs[0].get('status')!='FILLED' or legs[0]['request'].get('allocation')!=1):
        return False
    request=legs[0]['request']
    native=broker.read().get('attempts',{})
    attempts={k:a for k,a in native.items() if a['request']['signal_key']==request['signal_key']}
    if (set(attempts)!={request['client_key']}
            or attempts[request['client_key']]['request']!=request
            or attempts[request['client_key']]['status']!='FILLED'):
        return False
    return confirmed(request,broker.evidence(request))


class Engine:
    def __init__(self,path,settings,clock, *, pending_enabled=False, stop_cap_enabled=False, replacement_enabled=False, replacement_shadow=False):
        self.retry_sleep = sleep
        self.replacement_enabled=replacement_enabled
        self.replacement_shadow=replacement_shadow
        self.stop_cap_enabled=stop_cap_enabled
        self.path,self.settings,self.clock=path,settings,clock
        self.pending_enabled=pending_enabled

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

    def execute(self,row,broker,approved_digest,*,entry_lineage=None,pending_target=None):
        with WriterLock(self.path.with_suffix('.lock')):
            state=self.read()
            if approved_digest!=self.settings.digest:
                raise ValueError('P2_DEMO_SETTINGS_NOT_APPROVED')
            if state['halted']:
                raise ValueError('P2_DEMO_HALTED')
            replacing = row['signal_parse']['action'] == 'REPLACE_PENDING'
            if replacing != (pending_target is not None) or replacing and entry_lineage:
                raise ValueError('P2_PENDING_REPLACEMENT_TARGET_REQUIRED')
            if replacing:
                row = dict(row, signal_parse=dict(row['signal_parse'], action='NEW_SIGNAL'))
            entry_started=self.clock()
            signal=candidate(row,entry_started,self.settings,pending_enabled=self.pending_enabled)
            signal.setdefault('trades_per_group', getattr(broker, 'trades_per_group', 2))
            key=signal['key']
            if self.stop_cap_enabled and self.settings.max_combined_risk_usd not in PRICE_POLICIES:
                signal['apply_stop_cap']=True
            if key in state['signals']:
                return state['signals'][key]
            if key in state.get('replacements',{}):
                raise ValueError('P2_DEMO_REPLACEMENT_ALREADY_ATTEMPTED')
            active = [r for r in state['signals'].values() if r['state']!='SETTLED']
            concurrent=getattr(broker,'max_active_groups',1)>1
            if concurrent:
                if not hasattr(broker,'concurrency_guard'):
                    raise ValueError('P2_GROUP_CONCURRENCY_NOT_APPROVED')
                broker.concurrency_guard()
                # An unresolved submission is not another available group slot.
                # Concurrent independent ideas never trigger opposite replacement.
                if any(r['state'] not in ('OPEN_PAIR','PENDING_PAIR')
                       and not verified_unsent_partial(r,broker) for r in active):
                    raise ValueError('P2_GROUP_RECONCILIATION_REQUIRED')
            if replacing:
                if hasattr(broker,'check_replacement_entry'):
                    broker.check_replacement_entry(signal)
                self._retire_pending(state, pending_target, signal, row, broker, concurrent)
                active = [r for r in state['signals'].values() if r['state'] != 'SETTLED']
            if not concurrent and (self.replacement_enabled or self.replacement_shadow) and len(active)==1 and active[0]['state']=='OPEN_PAIR':
                if hasattr(broker,'check_replacement_entry'):
                    broker.check_replacement_entry(signal)
                self._replace_record(state,active[0],signal,row,broker)
                active=[]
            if active and not concurrent:
                if not self.pending_enabled or len(active)!=1 or active[0]['state']!='PENDING_PAIR':
                    raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
                # Validate the incoming instruction BEFORE retiring a valid old pair.
                snapshot=broker.snapshot()
                if state['account_key']!=snapshot['account_key']:
                    raise ValueError('P2_DEMO_ACCOUNT_CHANGED')
                allowed={leg['request']['signal_key'] for leg in active[0]['legs']}
                if snapshot['positions'] or any(p.get('signal_key') not in allowed for p in snapshot['pending_orders']):
                    raise ValueError('P2_DEMO_EXPOSURE_LIMIT')
                preview=plans(signal,dict(snapshot,pending_orders=[]),self.settings,self.clock())
                if broker.check_pair(preview,dict(snapshot,pending_orders=[]),self.settings)['blockers']:
                    raise ValueError('P2_DEMO_BROKER_CHECK_REJECTED')
                if hasattr(broker,'check_replacement_entry'):
                    broker.check_replacement_entry(signal)
                self._cancel_record(state,active[0],broker)
                if active[0]['state']!='SETTLED':
                    raise ValueError('P2_DEMO_PENDING_ACTIVATED')
            from trading_app.p2.demo.native_groups import NativeGroups
            preflight_rejections=getattr(broker,'last_preflight_quote_rejections',[])
            broker.last_preflight_quote_rejections=preflight_rejections
            def validate_preflight():
                if self.path.with_suffix('.stop').exists():
                    raise ValueError('P2_DEMO_HALTED')
                candidate(row,self.clock(),self.settings,pending_enabled=self.pending_enabled)
            def preview(*, refresh=False):
                snapshot=broker.snapshot()
                if state['account_key'] and snapshot['account_key']!=state['account_key']:
                    raise ValueError('P2_DEMO_ACCOUNT_CHANGED')
                if concurrent:snapshot=NativeGroups(broker).project(snapshot,key)
                requests=plans(signal,snapshot,self.settings,self.clock())
                if entry_lineage:
                    for request in requests:request['entry_lineage']=dict(entry_lineage)
                if concurrent and not refresh:NativeGroups(broker).preview(requests)
                require_fresh_snapshot(snapshot,self.settings,self.clock())
                return snapshot,requests
            # This callback only observes/previews; persisted entry intent and
            # broker.submit are below, outside the retry boundary.
            snapshot,requests=retry_unsent_check(preview,validate_preflight,self.retry_sleep,
                self.clock,preflight_rejections,'ENGINE_PREVIEW')
            if requests[0].get('equity_sizing'):
                signal['equity_sizing'] = requests[0]['equity_sizing']
            if self.stop_cap_enabled and self.settings.max_combined_risk_usd not in PRICE_POLICIES:
                # Freeze one SL for both allocations, even if equity/quotes move
                # between sends. Rechecks may reject, never silently resize risk.
                signal['sl']=requests[0]['sl']
                signal['stop_audit']=requests[0]['stop_audit']
                signal.pop('apply_stop_cap',None)
            # A bounded quote wait must not outlive the original receipt deadline.
            candidate(row,self.clock(),self.settings,pending_enabled=self.pending_enabled)
            if snapshot['positions']:
                raise ValueError('P2_DEMO_EXPOSURE_LIMIT')
            if signal.get('entry_kind')=='LIMIT':
                signal['pending_expires_at']=requests[0]['expires_at']
            state['account_key']=snapshot['account_key']
            record={'state':'PREPARED','revision':row['revision'],'legs':[],
                    'entry_started_at':entry_started.isoformat(),'pair_prepared_at':self.clock().isoformat()}
            if signal['trades_per_group'] == 3:
                if not getattr(broker, 'paired_entries', False):
                    raise ValueError('PRODUCT_PAIR_DISPATCH_NOT_ENABLED')
                record['trades_per_group'] = 3
                record['allocations'] = [r['allocation'] for r in requests]
            if preflight_rejections:
                record['preflight_quote_rejections']=list(preflight_rejections)
            if entry_lineage:record['entry_lineage']=dict(entry_lineage)
            if row.get('provisional_entry'):
                record['provisional_entry'] = row['provisional_entry']
            if row.get('context_entry'):
                record['context_entry'] = row['context_entry']
            if row.get('entry_correction'):
                # Persist the exact two-source lineage before any external send.
                record['entry_correction']=row['entry_correction']
            state['signals'][key]=record
            if replacing:
                record['pending_replacement_target'] = pending_target
                state['pending_replacements'][key]['state'] = 'ENTRY_ATTEMPTED'
            if key in state.get('replacements',{}):
                state['replacements'][key]['state']='ENTRY_ATTEMPTED'
            atomic_json(self.path,state)
            try:
                if getattr(broker, 'paired_entries', False):
                    for attempt_no in range(100):
                        try:
                            if attempt_no:
                                validate_preflight()
                                _, requests = preview(refresh=True)
                                broker.prepare_pair(requests)
                            record.update(state='SUBMITTING', legs=[{'request':r, 'status':'SUBMITTING'} for r in requests])
                            atomic_json(self.path,state)
                            evidence_pair = broker.submit_entry_pair(requests)
                            break
                        except ValueError as error:
                            # Retry the entire pair only with proof neither request reached MT5.
                            attempts = broker.read()['attempts']
                            if any(r['client_key'] in attempts for r in requests):
                                raise
                            reason = getattr(error,'diagnostics',{}).get('reason',str(error))
                            if reason in {'P2_DEMO_STALE_QUOTE','P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED'}:
                                record.setdefault('quote_rejections', []).append(dict(at=self.clock().isoformat(),
                                    allocations=[r['allocation'] for r in requests], native_send_attempted=False, reason=reason))
                                if attempt_no < 99:
                                    record.update(state='PREPARED', legs=[])
                                    atomic_json(self.path,state)
                                    self.retry_sleep(0.1)
                                    continue
                                reason = 'P2_DEMO_QUOTE_RETRY_EXHAUSTED'
                            elif not isinstance(error,NoSendQuoteMove) and reason not in {
                                'P2_DEMO_STALE_SIGNAL','P2_DEMO_BROKER_CHECK_REJECTED','PRODUCT_GRANT_UNAVAILABLE',
                                'OWNER_ENTRIES_STOPPED','SUBSCRIPTION_EXPIRED','P2_DEMO_LIMIT_NOT_RESTING',
                                'P2_ACCOUNT_EQUITY_NOT_POSITIVE','P2_ACCOUNT_FREE_MARGIN_NEGATIVE',
                                'P2_DEMO_ENTRY_DISTANCE','P2_DEMO_SPREAD_LIMIT','P2_DEMO_PROTECTION_INVALID',
                                'P2_GROUP_MARGIN_LIMIT','P2_GROUP_GROSS_RISK_LIMIT','P2_MANUAL_RISK_UNKNOWN',
                                'P2_STOP_DISTANCE_30_OR_MORE','P2_DEMO_COMBINED_RISK_LIMIT','P2_DEMO_COMBINED_MARGIN_LIMIT'}:
                                raise
                            record.update(state='SETTLED',legs=[],unsent_allocations=[r['allocation'] for r in requests],
                                          completion='PAIR_PREFLIGHT_REJECTED',retry_rejection=reason)
                            atomic_json(self.path,state)
                            return record
                    for leg, evidence in zip(record['legs'], evidence_pair, strict=True):
                        leg['status'] = evidence['status']
                        if confirmed(leg['request'], evidence):
                            slip = adverse_slippage(leg['request'], evidence)
                            if slip > number(leg['request']['slippage_buffer']):
                                leg.update(fill_warning='P2_DEMO_SLIPPAGE_EXCEEDED', adverse_slippage=str(slip))
                    if not all(accepted(r,e) for r,e in zip(requests,evidence_pair)):
                        from .pending import terminal_confirmed
                        if all(accepted(r,e) or terminal_confirmed(r,e)
                               for r,e in zip(requests,evidence_pair)):
                            completion = ('PAIR_BROKER_REJECTION' if any(e['status']=='REJECTED' for e in evidence_pair)
                                          else 'PAIR_LEG_TERMINATED')
                            record.update(completion=completion,state='OPEN_PARTIAL'
                                          if any(accepted(r,e) for r,e in zip(requests,evidence_pair)) else 'SETTLED')
                            atomic_json(self.path,state)
                            return record
                        raise ValueError('P2_DEMO_FILL_UNCONFIRMED')
                    record['state']='PENDING_PAIR' if all(e['status']=='PENDING' for e in evidence_pair) else 'OPEN_PAIR'
                    if key in state.get('replacements',{}):
                        state['replacements'][key].update(state='REPLACEMENT_OPENED',completed_at=self.clock().isoformat())
                    atomic_json(self.path,state)
                    return record
                for index in range(2):
                    if self.path.with_suffix('.stop').exists():
                        raise ValueError('P2_DEMO_HALTED')
                    for quote_attempt in range(100):
                        leg = None
                        try:
                            if self.path.with_suffix('.stop').exists():
                                raise ValueError('P2_DEMO_HALTED')
                            # Validate before reading too: a stream of failed
                            # quote reads must not bypass the original deadline.
                            candidate(row,self.clock(),self.settings,pending_enabled=self.pending_enabled)
                            fresh=broker.snapshot()
                            if fresh['account_key']!=state['account_key']:
                                raise ValueError('P2_DEMO_ACCOUNT_CHANGED')
                            candidate(row,self.clock(),self.settings,pending_enabled=self.pending_enabled)
                            if concurrent:fresh=NativeGroups(broker).project(fresh,key)
                            current_requests=plans(signal,fresh,self.settings,self.clock())
                            if entry_lineage:
                                for r in current_requests:r['entry_lineage']=dict(entry_lineage)
                            request=current_requests[index]
                            if index:
                                first = record['legs'][0]['request']
                                fill = broker.evidence(first)
                                if not accepted(first, fill):
                                    raise ValueError('P2_DEMO_FIRST_LEG_NOT_PROTECTED')
                                if signal.get('entry_kind') != 'LIMIT':
                                    actual_risk=abs(number(fill['price'])-number(first['sl']))*number(first['volume'])*number(first['contract_size'])
                                    combined=actual_risk+(number(request['combined_risk_usd'])-number(self.settings.cost_buffer_usd))/2+number(self.settings.cost_buffer_usd)
                                    if exceeds_cap(self.settings,combined):
                                        raise ValueError('P2_DEMO_COMBINED_RISK_LIMIT')
                            if hasattr(broker, 'prepare_pair'):
                                if index:
                                    current_requests[0] = record['legs'][0]['request']
                                broker.prepare_pair(current_requests)
                            if broker.check(request) is not True:
                                raise ValueError('P2_DEMO_BROKER_CHECK_REJECTED')
                            leg={'request':request,'status':'SUBMITTING'}
                            record['legs'].append(leg); record['state']='SUBMITTING'
                            # Durable engine intent precedes every native call.
                            atomic_json(self.path,state)
                            evidence=broker.submit(request)
                        except ValueError as error:
                            from .quote_guard import OwnerEntriesStopped
                            if isinstance(error,OwnerEntriesStopped) and request['client_key'] not in broker.read()['attempts']:
                                if leg is not None:
                                    record['legs'].pop()
                                record.update(state='OPEN_PARTIAL' if index else 'SETTLED',
                                    completion='ENTRY_PERMISSION_DENIED',retry_rejection=str(error),
                                    unsent_allocations=[2] if index else [1,2])
                                atomic_json(self.path,state)
                                return record
                            # No leg has been persisted and submit has not been
                            # invoked for this allocation. Refresh stale reads,
                            # preserving any confirmed first allocation exactly.
                            stale_unsent = leg is None and str(error)=='P2_DEMO_STALE_QUOTE'
                            # A quote retry can become ineligible. With no new
                            # submit intent, ordinary price/funding rejection is
                            # a skipped remainder, not an uncertain execution.
                            retry_rejections = {
                                'P2_DEMO_ENTRY_DISTANCE', 'P2_DEMO_STALE_SIGNAL',
                                'P2_DEMO_STALE_QUOTE', 'P2_DEMO_SPREAD_LIMIT',
                                'P2_DEMO_PROTECTION_INVALID', 'P2_STOP_DISTANCE_30_OR_MORE',
                                'P2_DEMO_COMBINED_RISK_LIMIT', 'P2_DEMO_COMBINED_MARGIN_LIMIT', 'P2_GROUP_MARGIN_LIMIT',
                                'P2_GROUP_GROSS_RISK_LIMIT','P2_MANUAL_RISK_UNKNOWN'}
                            # A limit can cease resting between initial planning
                            # and this pre-submit recheck, even on attempt zero.
                            # No leg means no native submission for this allocation;
                            # preserve any accepted first leg, never chase the price.
                            invalid_unsent_limit = (signal.get('entry_kind')=='LIMIT'
                                and str(error)=='P2_DEMO_LIMIT_NOT_RESTING')
                            # A just-placed limit can fill before allocation two.
                            # Preserve that proven protected fill when the existing
                            # exposure rule rejects leg two; never resend or relax it.
                            filled_limit_first = (signal.get('entry_kind')=='LIMIT' and index==1
                                and leg is None and str(error)=='P2_DEMO_EXPOSURE_LIMIT'
                                and len(record['legs'])==1
                                and confirmed(record['legs'][0]['request'],broker.evidence(record['legs'][0]['request'])))
                            if leg is None and not stale_unsent and (invalid_unsent_limit or filled_limit_first or str(error) in retry_rejections):
                                record.update(state='OPEN_PARTIAL' if index else 'SETTLED',
                                    completion='PARTIAL_PAIR_QUOTE_MOVED' if index else 'UNSENT_QUOTE_MOVED',
                                    unsent_allocations=[2] if index else [1,2],
                                    retry_rejection=str(error))
                                atomic_json(self.path,state)
                                return record
                            # A generic failure after submit remains uncertain.
                            # Only the adapter's typed pre-intent proof permits
                            # removing this unsent engine leg and refreshing it.
                            if (not stale_unsent and (str(error) != 'P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED' or
                                    leg is not None and not isinstance(error, NoSendQuoteMove))):
                                raise
                            if leg is not None:
                                record['legs'].pop()
                            record['state'] = 'SUBMITTING' if record['legs'] else 'PREPARED'
                            record.setdefault('quote_rejections', []).append(dict(
                                allocation=index+1, at=self.clock().isoformat(), native_send_attempted=False,
                                reason=str(error),
                                diagnostics=getattr(error,'diagnostics',{})))
                            atomic_json(self.path,state)
                            # Proven pre-send failures may refresh either allocation;
                            # ambiguous submits never enter this handler.
                            if quote_attempt == 99:
                                record['retry_rejection']='P2_DEMO_QUOTE_RETRY_EXHAUSTED'
                                record.update(state='OPEN_PARTIAL' if index else 'SETTLED',
                                    completion='PARTIAL_PAIR_QUOTE_MOVED' if index else 'UNSENT_QUOTE_MOVED',
                                    unsent_allocations=[2] if index else [1,2])
                                atomic_json(self.path,state)
                                return record
                            # Bounded by the original receipt/publication deadline on
                            # every replan, plus a hard cap for a stalled test/system clock.
                            self.retry_sleep(0.1)
                            continue
                        break
                    if not accepted(request,evidence):
                        from trading_app.p2.demo.pending import terminal_confirmed
                        if (evidence.get('status')=='REJECTED' or request.get('entry_kind')=='LIMIT') and terminal_confirmed(request,evidence):
                            leg['status']=evidence['status']
                            record.update(state='OPEN_PARTIAL' if index else 'SETTLED',
                                completion='BROKER_REJECTED' if evidence['status']=='REJECTED' else 'PENDING_TERMINATED_BEFORE_CONFIRMATION',
                                unsent_allocations=[] if index else [2])
                            atomic_json(self.path,state)
                            return record
                        raise ValueError('P2_DEMO_FILL_UNCONFIRMED')
                    leg['status']=evidence['status']
                    if confirmed(request,evidence) and adverse_slippage(request,evidence)>number(request['slippage_buffer']):
                        # Slippage is execution-quality evidence, not permission
                        # to discard TP2. The next iteration rechecks protection,
                        # actual first-fill risk, fresh quote and account funding.
                        leg['fill_warning']='P2_DEMO_SLIPPAGE_EXCEEDED'
                        leg['adverse_slippage']=str(adverse_slippage(request,evidence))
                    atomic_json(self.path,state)
                record['state']='PENDING_PAIR' if all(l['status']=='PENDING' for l in record['legs']) else 'OPEN_PAIR'
                if key in state.get('replacements',{}):
                    state['replacements'][key].update(state='REPLACEMENT_OPENED',completed_at=self.clock().isoformat())
            except Exception:
                state['halted']=True; record['state']='REQUIRES_REVIEW'
                atomic_json(self.path,state)
                raise
            atomic_json(self.path,state)
            return record

    def _retire_pending(self, state, target, signal, row, broker, concurrent):
        from trading_app.p2.demo.native_groups import NativeGroups
        from trading_app.p2.demo.pending import terminal_confirmed
        key = signal['key']
        record = state['signals'].get(target)
        transactions = state.setdefault('pending_replacements', {})
        old = transactions.get(key)
        if old:
            if (old['target'] != target or old['revision'] != row['revision']
                    or old['state'] != 'CANCEL_CONFIRMED'):
                raise ValueError('P2_PENDING_REPLACEMENT_RECONCILIATION_REQUIRED')
        if (not record or len(record.get('legs', [])) != len(record.get('allocations', [1, 2])) or signal['entry_kind'] != 'LIMIT'
                or any(l['request'].get('entry_kind') != 'LIMIT'
                       or l['request']['side'] != signal['side'] for l in record['legs'])):
            raise ValueError('P2_PENDING_REPLACEMENT_CONTRACT_CONFLICT')
        def canceled():
            return all((e := broker.evidence(l['request'])).get('status') in ('CANCELED', 'EXPIRED')
                       and terminal_confirmed(l['request'], e) for l in record['legs'])
        if old:
            if record['state'] != 'SETTLED' or not canceled():
                raise ValueError('P2_PENDING_REPLACEMENT_RECONCILIATION_REQUIRED')
            return
        if record['state'] != 'PENDING_PAIR':
            raise ValueError('P2_DEMO_NO_UNFILLED_LINKED_PAIR')
        snapshot = broker.snapshot()
        if snapshot['account_key'] != state['account_key']:
            raise ValueError('P2_DEMO_ACCOUNT_CHANGED')
        if concurrent:
            snapshot = NativeGroups(broker).project(snapshot, key)
        else:
            if snapshot['positions'] or any(p.get('signal_key') != target for p in snapshot['pending_orders']):
                raise ValueError('P2_DEMO_EXPOSURE_LIMIT')
            snapshot = dict(snapshot, pending_orders=[])
        requests = plans(signal, snapshot, self.settings, self.clock())
        require_fresh_snapshot(snapshot, self.settings, self.clock())
        if concurrent:
            NativeGroups(broker).preview(requests, replacing_pending=target)
        if broker.check_pair(requests, snapshot, self.settings)['blockers']:
            raise ValueError('P2_DEMO_BROKER_CHECK_REJECTED')
        candidate(row, self.clock(), self.settings, pending_enabled=self.pending_enabled)
        if self.path.with_suffix('.stop').exists():
            raise ValueError('P2_DEMO_HALTED')
        # Freeze the target before any cancellation. A replay cannot select a
        # different surviving pair after cancellation, expiry or a fill race.
        transactions[key] = dict(target=target, revision=row['revision'], state='CANCEL_STARTED')
        atomic_json(self.path, state)
        self._cancel_record(state, record, broker)
        if record['state'] != 'SETTLED' or not canceled():
            transactions[key]['state'] = 'FILL_RACE_NO_REPLACEMENT'
            atomic_json(self.path, state)
            raise ValueError('P2_DEMO_PENDING_ACTIVATED')
        transactions[key]['state'] = 'CANCEL_CONFIRMED'
        record['replaced_by'] = key
        atomic_json(self.path, state)

    def _replace_record(self,state,record,signal,row,broker):
        from trading_app.p2.demo.replacement import preview, POLICY
        from trading_app.p2.demo.pending import terminal_confirmed
        snapshot=broker.snapshot()
        if snapshot['account_key']!=state['account_key']:
            raise ValueError('P2_DEMO_ACCOUNT_CHANGED')
        for leg in record['legs']:
            evidence=broker.evidence(leg['request'])
            if not (confirmed(leg['request'],evidence) or
                    (evidence.get('status')=='CLOSED' and terminal_confirmed(leg['request'],evidence))):
                raise ValueError('P2_DEMO_REPLACEMENT_EXPOSURE_UNKNOWN')
        requests,projected,audit=preview(signal,record,snapshot,self.settings,self.clock())
        if broker.check_pair(requests,projected,self.settings)['blockers']:
            raise DecisionRejected('P2_DEMO_REPLACEMENT_CHECK_REJECTED',audit)
        candidate(row,self.clock(),self.settings,pending_enabled=self.pending_enabled)
        if self.replacement_shadow:
            raise DecisionRejected('P2_DEMO_REPLACEMENT_SHADOW_QUALIFIED',audit)
        key=signal['key'];old_key=record['legs'][0]['request']['signal_key']
        transaction=dict(policy=POLICY,state='CLOSING',old_signal=old_key,incoming=signal,
                         qualified=audit,started_at=self.clock().isoformat())
        state.setdefault('replacements',{})[key]=transaction;record['state']='CLOSING_FOR_REPLACEMENT'
        atomic_json(self.path,state)
        try:
            for leg in record['legs']:
                candidate(row,self.clock(),self.settings,pending_enabled=self.pending_enabled)
                if self.path.with_suffix('.stop').exists():raise ValueError('P2_DEMO_HALTED')
                evidence=broker.close_for_replacement(leg['request'],key)
                leg['status']=evidence['status'];atomic_json(self.path,state)
                if evidence.get('status')!='CLOSED' or not terminal_confirmed(leg['request'],evidence):
                    raise ValueError('P2_DEMO_REPLACEMENT_CLOSE_UNCONFIRMED')
            broker.reconcile()
            fresh=broker.snapshot()
            if fresh['account_key']!=state['account_key'] or fresh['positions'] or fresh['pending_orders']:
                raise ValueError('P2_DEMO_REPLACEMENT_NOT_FLAT')
            record['state']='SETTLED';record['replaced_by']=key
            transaction.update(state='FLAT_CONFIRMED',flat_at=self.clock().isoformat(),
                               loss_used_after_close_usd=fresh['loss_used_usd'])
            atomic_json(self.path,state)
            # execute() now performs the normal fresh entry/risk checks again.
            # Flat does not promise a replacement fill if prices or costs changed.
        except Exception:
            # A durable native intent precedes every possible close. If no such
            # intent exists, a late preflight failure is a skip, not a trading fault.
            try:attempted=broker.replacement_attempted(key)
            except Exception:attempted=True
            if attempted:
                state['halted']=True;record['state']='REQUIRES_REVIEW';transaction['state']='REQUIRES_REVIEW'
            else:
                record['state']='OPEN_PAIR';transaction['state']='SKIPPED_BEFORE_CLOSE'
            atomic_json(self.path,state)
            raise

    def _cancel_record(self,state,record,broker,*,remaining_limits=False):
        from trading_app.p2.demo.pending import pending_confirmed, terminal_confirmed
        requests=[leg['request'] for leg in record['legs']]
        def retired(request, evidence):
            return (request.get('entry_kind')=='LIMIT'
                    and (evidence.get('status') in {'CANCELED','EXPIRED','REJECTED'}
                         or remaining_limits and evidence.get('status') == 'CLOSED')
                    and terminal_confirmed(request,evidence))
        evidence=[broker.evidence(r) for r in requests]
        # A definitively rejected allocation must not orphan its resting sibling.
        # Filled/unknown evidence still forbids treating the pair as unfilled.
        if (len(requests)!=len(record.get('allocations', [1, 2]))
                or not any(pending_confirmed(r,e) for r,e in zip(requests,evidence))
                or not all(pending_confirmed(r,e) or retired(r,e) or remaining_limits and confirmed(r,e)
                           for r,e in zip(requests,evidence))):
            raise ValueError('P2_DEMO_PENDING_ACTIVATED')
        record['state']='CANCELING'
        atomic_json(self.path,state)
        try:
            for leg in record['legs']:
                evidence=broker.evidence(leg['request'])
                if retired(leg['request'],evidence) or remaining_limits and confirmed(leg['request'],evidence):
                    leg['status']=evidence['status']
                    continue
                # A fill can win after the first cancellation. Never open a replacement
                # or close that filled position to manufacture an atomic pair.
                evidence=broker.cancel(leg['request'])
                leg['status']=evidence['status']
                atomic_json(self.path,state)
                if confirmed(leg['request'],evidence):
                    if remaining_limits:
                        continue
                    record['state']='OPEN_PAIR'
                    atomic_json(self.path,state)
                    return
                if not terminal_confirmed(leg['request'],evidence):
                    raise ValueError('P2_DEMO_CANCEL_UNCONFIRMED')
            record['state']='OPEN_PAIR' if any(leg['status']=='FILLED' for leg in record['legs']) else 'SETTLED'
            atomic_json(self.path,state)
        except Exception:
            state['halted']=True; record['state']='REQUIRES_REVIEW'
            atomic_json(self.path,state)
            raise

    def cancel_pending(self,key,broker,approved_digest,*,expected_side=None,remaining_limits=False):
        with WriterLock(self.path.with_suffix('.lock')):
            state=self.read()
            if not self.pending_enabled or approved_digest!=self.settings.digest or state['halted']:
                raise ValueError('P2_DEMO_PENDING_NOT_APPROVED')
            record=state['signals'].get(fingerprint(key))
            if not record or record['state'] not in {'PENDING_PAIR','OPEN_PAIR','OPEN_PARTIAL'}:
                return 'P2_DEMO_NO_UNFILLED_LINKED_PAIR'
            # A reply establishes identity but cannot override a contradictory
            # explicit direction in the cancellation instruction.
            if expected_side is not None and (expected_side not in ('BUY','SELL') or
                    any(leg['request']['side']!=expected_side for leg in record['legs'])):
                raise ValueError('P2_PENDING_CANCEL_SIDE_CONFLICT')
            self._cancel_record(state,record,broker,remaining_limits=remaining_limits)
            return record['state']

    def reconcile(self,broker,*,monitoring=False):
        state, _ = self.reconcile_with_snapshot(broker, monitoring=monitoring)
        return state

    def reconcile_with_snapshot(self, broker, *, monitoring=False):
        """Return the account observation used in this reconciliation pass."""
        with WriterLock(self.path.with_suffix('.lock')):
            state=self.read()
            closed_proofs = {}
            if monitoring and hasattr(broker, 'reconciliation_snapshot'):
                snapshot, closed_proofs = broker.reconciliation_snapshot()
            else:
                snapshot=broker.snapshot(require_fresh_quote=False) if monitoring else broker.snapshot()
            if state['account_key']!=snapshot['account_key'] or not account_mode_allowed(snapshot, self.settings):
                raise ValueError('P2_DEMO_ACCOUNT_CHANGED')
            for signal_key, record in state['signals'].items():
                settled_unsent = (record.get('completion') == 'UNSENT_QUOTE_MOVED' or
                                  (record.get('completion') == 'PAIR_PREFLIGHT_REJECTED' and
                                   record.get('unsent_allocations') == record.get('allocations', [1, 2])))
                if (not record['legs'] and settled_unsent
                        and record['state']=='SETTLED' and hasattr(broker,'read')
                        and not any(a['request']['signal_key']==signal_key
                                    for a in broker.read()['attempts'].values())):
                    continue  # Durable no-send proof; never a missing-fill inference.
                if record['state']=='CLOSING_FOR_REPLACEMENT':
                    # Restart never resumes half a reversal or infers completion
                    # from missing positions. Explicit read-only recovery follows.
                    state['halted']=True
                statuses=[]
                if 'allocations' in record and sorted(leg['request']['allocation'] for leg in record['legs']) != record['allocations']:
                    record.update(state='REQUIRES_REVIEW', review_reasons=['P2_GROUP_INCOMPLETE_LEDGER'])
                    state['halted'] = True
                    continue
                for leg in record['legs']:
                    if (record.get('completion')=='PAIR_WITH_UNSENT_ALLOCATIONS' and leg.get('status')=='NOT_SENT'
                            and leg['request']['client_key'] not in broker.read()['attempts']):
                        statuses.append('NOT_SENT');continue
                    request = leg['request']
                    proof = closed_proofs.get(request['client_key'])
                    evidence = proof[1] if proof and proof[0] == request else broker.evidence(request)
                    if evidence.get('tp_drift'):leg['protection_warning']=evidence['tp_drift']
                    else:leg.pop('protection_warning',None)
                    if evidence.get('sl_tightening'):leg['observed_sl_tightening']=evidence['sl_tightening']
                    else:leg.pop('observed_sl_tightening',None)
                    from trading_app.p2.demo.pending import terminal_confirmed
                    status=(evidence['status'] if terminal_confirmed(leg['request'],evidence) or
                            accepted(leg['request'],evidence) else 'UNKNOWN')
                    if status=='UNKNOWN':
                        leg['confirmation_error']=confirmation_problem(leg['request'],evidence)
                    else:leg.pop('confirmation_error',None)
                    leg['status']=status
                    statuses.append(status)
                # Explicit skip proof or checked recovery can retire a partial
                # pair. An uncertain one-leg record still cannot clear itself.
                recovered_partial = (len(statuses)==1 and
                                     record.get('completion') in {'PARTIAL_PAIR_CLOSED','PARTIAL_PENDING_RETIRED','PAIR_WITH_UNSENT_ALLOCATIONS','PARTIAL_PAIR_SLIPPAGE','PARTIAL_PAIR_QUOTE_MOVED','BROKER_REJECTED','PENDING_TERMINATED_BEFORE_CONFIRMATION'})
                if (len(statuses)==len(record.get('allocations', [1, 2])) or recovered_partial) and all(s in {'CLOSED','CANCELED','EXPIRED','REJECTED','NOT_SENT'} for s in statuses):
                    record['state']='SETTLED'
                elif (len(statuses)==1 and statuses[0] in ('FILLED','PENDING') and
                      record.get('completion') in ('PARTIAL_PAIR_SLIPPAGE','PARTIAL_PAIR_QUOTE_MOVED')):
                    record['state']='OPEN_PARTIAL'
                elif (record.get('completion') in {'PAIR_BROKER_REJECTION','PAIR_LEG_TERMINATED'}
                      and any(s in {'CLOSED','CANCELED','EXPIRED','REJECTED'} for s in statuses)
                      and any(s in {'FILLED','PENDING'} for s in statuses)):
                    record['state']='OPEN_PARTIAL'
                elif len(statuses)==len(record.get('allocations', [1, 2])) and all(s in {'CLOSED','FILLED','PENDING','CANCELED','EXPIRED','REJECTED'} for s in statuses):
                    record['state']='PENDING_PAIR' if all(s=='PENDING' for s in statuses) else 'OPEN_PAIR'
                else:
                    record['state']='REQUIRES_REVIEW'; state['halted']=True
                    record['review_reasons']=sorted({leg['confirmation_error'] for leg in record['legs']
                                                     if leg.get('confirmation_error')})
                    if record['review_reasons']:state['halt_reason']=record['review_reasons'][0]
            # Reconciliation reports evidence; it never clears the stop switch
            # or resubmits a missing/ambiguous allocation.
            atomic_json(self.path,state)
            return state, snapshot
