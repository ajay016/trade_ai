"""Account-scoped consent and fresh-signal demo controller. No native API calls."""
from collections import Counter
from dataclasses import asdict
import hashlib
import hmac
import json
from datetime import timedelta

from trading_app.p2.demo.coordinator import ShadowRecorder, conflicting_revision
from trading_app.p2.demo.delivery import delivery_blocker
from trading_app.p2.demo.engine import Engine
from trading_app.p2.demo.native_broker import DemoPermit, signed
from trading_app.p2.recorder import Recorder
from trading_app.p2.shadow.inputs import timestamp, fingerprint
from trading_app.p2.shadow.quote_capture import AccountInfoUnavailable
from trading_app.p2.signals.parser import PARSER_VERSION, parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import GRAMMAR_VERSION
from trading_app.p2.storage.journal import atomic_json, status_json, utcnow


def seal(value, secret):
    body = json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
    return {'value': value, 'signature': hmac.new(secret, body, hashlib.sha256).hexdigest()}


def unseal(path, secret):
    data = json.loads(path.read_text(encoding='utf-8'))
    expected = seal(data['value'], secret)['signature']
    if not hmac.compare_digest(data['signature'], expected):
        raise ValueError('P2_DEMO_APPROVAL_INVALID')
    return data['value']


def consent(path, settings, secret, now, digest):
    if digest != settings.digest:
        raise ValueError('P2_DEMO_SETTINGS_NOT_APPROVED')
    if path.exists():
        # Repeating approval must not erase the account binding or reset a halt.
        value = unseal(path, secret)
        if value['settings_digest'] != digest:
            raise ValueError('P2_DEMO_SETTINGS_CHANGED')
        return value
    value = {'version': 1, 'scope': 'owner_demo', 'approved_at': now.isoformat(),
             'settings_digest': digest, 'settings': asdict(settings), 'account_key': None,
             'starting_balance_usd': '100', 'stop_policy': 'KEEP_ORIGINAL_SL'}
    atomic_json(path, seal(value, secret))
    return value


def bind_consent(path, settings, secret, broker):
    value = unseal(path, secret)
    if (value['version'] != 1 or value['scope'] != 'owner_demo' or
            value['settings_digest'] != settings.digest or value['settings'] != asdict(settings)):
        raise ValueError('P2_DEMO_APPROVAL_INVALID')
    if value['account_key'] is None:
        facts = broker.snapshot()
        if (facts['positions'] or facts['pending_orders'] or
                float(facts['balance_usd']) != 100 or broker.read()['attempts']):
            raise ValueError('P2_DEMO_INITIAL_ACCOUNT_NOT_EMPTY_100')
        value['account_key'] = broker.account_key()
        atomic_json(path, seal(value, secret))
    if value['account_key'] != broker.account_key():
        raise ValueError('P2_DEMO_APPROVED_ACCOUNT_CHANGED')
    return value


class DemoController(ShadowRecorder):
    def __init__(self, *args, approval_path, proof_path, secret, expires_at, stop_path=None, exit_observer=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.exit_observer = exit_observer
        self.exit_checked_at = None
        self.approval_path, self.proof_path, self.secret = approval_path, proof_path, secret
        self.expires_at = expires_at
        self.stop_path = stop_path
        self.engine = Engine(self.broker.engine_path, self.settings, self.clock,
                             pending_enabled=getattr(self.broker,'pending_enabled',False),
                             stop_cap_enabled=getattr(self.broker,'stop_cap_enabled',False),
                             replacement_enabled=getattr(self.broker,'replacement_enabled',False),
                             replacement_shadow=getattr(self.broker,'replacement_shadow',False))
        self.execution_reasons = Counter()
        self.message_outcomes = Counter()
        self.last_message_decision = None
        self.execution_error = None
        self.last_native = {'attempts':{}}
        self.broker_error = None
        self.broker_retry_at = None
        self.broker_unavailable_since = None
        self.last_reconciled = None
        self.result = {}
        self.broker.permit = None
        # Authorization is checked again immediately before EACH native send.
        self.broker.authorization_guard = self.native_guard
        self.broker.management_authorization_guard = self.management_native_guard
        self.bind_approval()

    def bind_approval(self):
        return bind_consent(self.approval_path,self.settings,self.secret,self.broker)

    def native_guard(self):
        self.guard()

    def management_native_guard(self):
        self.guard(require_entry_proof=False)

    def preview_management(self,request,operation,key,deadline):
        from trading_app.p2.demo.management_execution import prepare
        return prepare(self.broker,request,operation,key,deadline)

    def stopping(self):
        return bool(self.stop_path and self.stop_path.exists())

    def expired(self):
        return self.expires_at is not None and self.clock() >= timestamp(self.expires_at)

    def proof_valid(self):
        if not self.proof_path.exists():
            return False
        proof = unseal(self.proof_path, self.secret)
        if proof['account_key'] != self.broker.account_key() or proof['settings_digest'] != self.settings.digest:
            return False
        row = self.journal.rows.get(proof['revision'])
        if not row:
            return self.deleted_execution_proof(proof)
        if row['provider_id'] in self.journal.blocked:
            return False
        check = row.get('demo_shadow', {})
        if check.get('provisional_entry'):
            from trading_app.p2.demo.provisional import verify
            try:
                verify(self, check)
            except ValueError:
                return False
            valid_source = True
        elif check.get('context_entry'):
            from trading_app.p2.demo.context_entry import verify
            try:
                verify(self,check)
            except ValueError:
                return False
            valid_source=True
        else:
            valid_source = not conflicting_revision(self.journal, row)
        return (check.get('status') == 'PASSED_REQUEST_CHECKS' and
                check.get('settings_digest') == self.settings.digest and
                check.get('checked_at') == proof['checked_at'] and
                valid_source)

    def deleted_execution_proof(self, proof):
        """Deletion cannot revoke a completed validation backed by a real fill.

        Unsent rehearsal, privacy removal, unknown ownership and revised sources
        remain invalid. Retain only identity; never recreate the removed text.
        """
        from trading_app.p2.demo.engine import confirmed
        source=proof.get('source_key')
        if not source:
            candidates=[r['provisional_entry']['parsed']['source_key']
                for r in self.engine.read()['signals'].values()
                if r.get('provisional_entry',{}).get('source_revision')==proof['revision']]
            if len(candidates)!=1:return False
            source=candidates[0]
        if self.journal.redactions.get(source,{}).get('reason')!='TELEGRAM_DELETE_NOTICE':return False
        parts=source.split(':')
        if len(parts)!=3 or parts[0]!='telegram-mtproto':return False
        provider=self.journal.providers.get(int(parts[1]))
        if not provider or provider in self.journal.blocked:return False
        record=self.engine.read()['signals'].get(fingerprint(source),{})
        attempts=self.broker.read()['attempts']
        for leg in record.get('legs',[]):
            request=leg['request'];attempt=attempts.get(request['client_key'],{})
            if attempt.get('request')!=request or attempt.get('status') not in ('FILLED','CLOSED'):continue
            evidence=self.broker.evidence(request)
            if confirmed(request,evidence) or (evidence.get('status')=='CLOSED'
                    and evidence.get('history_verified') is True and evidence.get('client_key')==request['client_key']):return True
        return False

    def guard(self, *, require_entry_proof=True):
        if self.broker_error:
            raise AccountInfoUnavailable()
        self.bind_approval()
        if self.engine.read()['halted']:
            raise ValueError('P2_DEMO_HALTED')
        if self.stopping():
            raise ValueError('P2_DEMO_STOP_REQUESTED')
        if self.expired():
            raise ValueError('P2_DEMO_SESSION_EXPIRED')
        if require_entry_proof and not self.proof_valid():
            raise ValueError('P2_DEMO_FRESH_SHADOW_REQUIRED')

    def reconcile(self):
        native = self.broker.reconcile()
        if self.broker.engine_path.exists():
            state, snapshot = self.engine.reconcile_with_snapshot(self.broker, monitoring=True)
            if state['halted']:
                raise ValueError(state.get('halt_reason') or 'P2_DEMO_HALTED')
            self.result = snapshot
        else:
            self.result = self.broker.snapshot(require_fresh_quote=False)
        from trading_app.p2.demo.native_groups import NativeGroups
        try:
            self.group_reservations = NativeGroups(self.broker).sync()
        except AccountInfoUnavailable:
            # A temporary identity-read outage belongs to the bounded broker
            # retry path. Do not continue into runner management on cached facts.
            raise
        except Exception as error:
            # Entry accounting failure must not disable a valid risk-reducing
            # channel close. Native entry admission independently fails closed.
            code=str(error) if isinstance(error,ValueError) and str(error).startswith('P2_GROUP_') else 'P2_GROUP_RECONCILIATION_FAILED'
            if getattr(self,'group_reservations',{}).get('last_error')!=code:
                from trading_app.p2.storage.diagnostics import record_error,log_directory
                record_error(log_directory(self.report_path),'group_reconciliation',error)
            self.group_reservations=dict(status='BLOCKED',last_error=code,execution_eligible=False)
        self.last_reconciled = self.clock().isoformat()
        return native

    def observe_exits(self, native):
        # Run outside the incoming-signal execution path. Only the periodic
        # status loop reads research ticks, never pre-order qualification.
        if self.exit_observer:
            if self.broker_error or self.execution_error:
                self.exit_observer.mark_error()
                return
            if self.exit_checked_at and (self.clock()-self.exit_checked_at).total_seconds() < 5:
                return
            self.exit_checked_at = self.clock()
            try:
                self.exit_observer.step(native, self.result, self.clock())
            except Exception as error:
                # An optional research failure cannot authorize or reject orders.
                # Shared journal failure remains fatal to the execution recorder.
                if self.journal.failed:
                    raise
                from trading_app.p2.storage.diagnostics import record_error, log_directory
                if self.exit_observer.last_error is None:
                    record_error(log_directory(self.report_path), 'exit_comparison', error)
                self.exit_observer.mark_error()

    def status(self, state, **extra):
        Recorder.status(self, state, **extra)
        verified = False
        try:
            if not self.execution_error and (not self.broker_retry_at or self.clock() >= self.broker_retry_at):
                if self.broker_error or self.last_reconciled is None or (self.clock()-timestamp(self.last_reconciled)).total_seconds() >= 5 or state == 'STOPPED':
                    self.reconcile()
                verified = self.proof_valid()
                # Only a complete reconciliation and identity/proof check restores
                # readiness; cached account facts cannot clear an outage.
                self.broker_error = self.broker_retry_at = self.broker_unavailable_since = None
        except AccountInfoUnavailable as error:
            self.pause_broker(error)
        except Exception as error:
            self.fail(error)
        if state == 'STOPPED' and self.last_roundtrip is None:
            state = 'FAILED'
        if self.execution_error and state not in ('FAILED','STOPPED'):
            state = 'EXECUTION_PAUSED'
        # An unavailable/wrong broker account must not break Telegram's recorder.
        # Cached account facts are labelled with last_reconciled_at and never arm
        # submission while paused. Do not touch the uncertain account again here.
        native = self.last_native
        if not self.execution_error:
            try:
                native = self.broker.read();self.last_native=native
            except Exception as error:
                self.fail(error)
                if state not in ('FAILED','STOPPED'):state='EXECUTION_PAUSED'
        if (getattr(self.broker,'management_enabled',False) and not self.execution_error and
                not self.broker_error and not self.stopping() and state in ('CONNECTED_IDLE','RECORDING')):
            try:
                from trading_app.p2.demo.management_execution import protect_runner
                from trading_app.p2.demo.workflow_execution import poll_conditions
                poll_conditions(self)
                protect_runner(self)
            except AccountInfoUnavailable as error:
                # Monitoring can lose MT5 between reconciliation and a runner
                # read. No-send outages must not create a permanent stop file.
                # Preserve an existing uncertain-send stop from the native layer.
                if self.engine.read()['halted']:
                    self.fail(error);state='EXECUTION_PAUSED'
                else:
                    self.pause_broker(error);verified=False
            except Exception as error:
                self.fail(error);state='EXECUTION_PAUSED'
        self.observe_exits(native)
        costs = {}
        for field in ('profit', 'commission', 'swap', 'fee'):
            amounts = [a.get('evidence', {}).get('broker_amounts_signed', {}).get(field)
                       for a in native['attempts'].values()]
            costs['tracked_' + field + '_usd'] = (str(sum(signed(v) for v in amounts))
                if amounts and all(v is not None for v in amounts) else None)
        status_json(self.report_path, {
            'status': 'P2_DEMO_CONTROLLER_' + state, 'state': state,
            'heartbeat_at': self.clock().isoformat(), 'started_at': self.started_at.isoformat(),
            'settings_digest': self.settings.digest, 'owner_approved': True,
            'fresh_signal_shadow_verified': verified, 'last_reconciled_at': self.last_reconciled,
            'mode': 'EXECUTION_PAUSED' if self.execution_error else 'WAITING_FOR_MT5' if self.broker_error else 'DEMO_EXECUTION' if verified else 'WAITING_FOR_FRESH_SHADOW',
            'message_collection_active': state in ('CONNECTED_IDLE','RECORDING','EXECUTION_PAUSED'),
            'execution_paused': bool(self.execution_error),
            'protection_warnings': [dict(a['evidence']['tp_drift'],client_key=k)
                for k,a in native['attempts'].items() if a.get('evidence',{}).get('tp_drift')],
            'orders_enabled': verified and not self.execution_error and not self.broker_error and not self.stopping() and
                getattr(self,'group_reservations',{}).get('status')!='BLOCKED' and
                self.result.get('manual_exposure',{}).get('risk_known',True) and
                state in ('CONNECTED_IDLE', 'RECORDING') and self.result.get('quote_quality') == 'OK',
            'group_reservations': getattr(self,'group_reservations',{'status':'NOT_INITIALIZED'}),
            'manual_exposure': self.result.get('manual_exposure'),
            'max_active_groups': getattr(self.broker,'group_capacity_limit',getattr(self.broker,'max_active_groups',1)),
            'group_capacity_policy': 'EQUITY_AND_RISK_ONLY' if getattr(self.broker,'group_count_unlimited',False) else 'COUNT_LIMITED',
            'concurrency_policy': ('INDEPENDENT_GROUPS_V1'
                if getattr(self.broker,'max_active_groups',1)>1 else 'DISABLED'),
            'entry_dispatch': 'PAIRED_MARKET_AND_LIMIT' if getattr(self.broker,'paired_entries',False) else 'SEQUENTIAL',
            'submission_attempts_total': len(native['attempts']),
            'confirmed_filled_or_closed_total': sum(a['status'] in ('FILLED', 'CLOSED') for a in native['attempts'].values()),
            'evaluated_initial_signals': self.evaluated, 'reasons': dict(self.reasons + self.message_outcomes),
            'last_message_decision': self.last_message_decision,
            'controller_version': 'signal-risk-5',
            'parser_version': PARSER_VERSION,
            'report_cleanup_pending': self.cleanup_pending,
            'execution_warnings': {key: [{'allocation':l['request']['allocation'],
                'warning':l['fill_warning'],'adverse_slippage':l.get('adverse_slippage')}
                for l in r['legs'] if l.get('fill_warning')]
                for key,r in self.engine.read()['signals'].items() if any(l.get('fill_warning') for l in r['legs'])},
            'last_error': self.execution_error or self.broker_error or self.last_error,
            'broker_unavailable_since': self.broker_unavailable_since,
            'broker_retry_in_seconds': max(0, (self.broker_retry_at-self.clock()).total_seconds()) if self.broker_retry_at else None,
            'telegram_connected_once': self.last_roundtrip is not None,
            'reconnects': self.reconnects,
            'last_telegram_roundtrip_at': self.last_roundtrip,
            'retry_in_seconds': extra.get('retry_in_seconds'),
            'balance_usd': self.result.get('balance_usd'), 'equity_usd': self.result.get('equity_usd'),
            'cumulative_loss_gate': 'REMOVED_BY_OWNER',
            'loss_accounting_purpose': 'REPORTING_ONLY_NOT_ENTRY_BUDGET',
            'max_combined_risk_usd': self.settings.max_combined_risk_usd,
            'lots_per_allocation': self.settings.lots_per_allocation,
            'loss_used_usd': self.result.get('loss_used_usd'), 'realized_net_usd': self.result.get('realized_net_usd'),
            'open_position_count': len(self.result.get('positions', [])),
            'pending_order_count': len(self.result.get('pending_orders', [])),
            'pending_policy': 'PENDING_V1' if self.engine.pending_enabled else 'DISABLED',
            'management_policy': 'CHANNEL_MANAGEMENT_V1' if getattr(self.broker,'management_enabled',False) else 'DISABLED',
            'management_workflow_version': 'CONTEXT_MANAGEMENT_1' if getattr(self.broker,'management_enabled',False) else 'DISABLED',
            'provisional_entry_policy': 'PROVISIONAL_ENTRY_1' if getattr(self.broker,'management_enabled',False) else 'DISABLED',
            'provisional_hedge_policy': ('EXPLICIT_HEDGE_V1' if getattr(self.broker,'management_enabled',False)
                                         and getattr(self.broker,'linked_entries_enabled',False) else 'DISABLED'),
            'linked_entries_enabled': getattr(self.broker,'linked_entries_enabled',False),
            'management_grammar_version': GRAMMAR_VERSION,
            'runner_stop_policy': 'ENTRY_AFTER_CONFIRMED_TP1_CLOSE' if getattr(self.broker,'management_enabled',False) else 'ORIGINAL_STOP',
            'stop_policy': (self.settings.max_combined_risk_usd if self.settings.max_combined_risk_usd in ('SL20_SKIP30_V1','EQUITY90_SL32_V1')
                            else 'KEEP_ORIGINAL_SL' if self.settings.max_combined_risk_usd=='PROVIDER_SL_V1'
                            else 'CAP_BELOW_500_V1' if self.engine.stop_cap_enabled else 'KEEP_ORIGINAL_SL'),
            'replacement_policy': 'LOSING_OPPOSITE_V1' if self.engine.replacement_enabled or self.engine.replacement_shadow else 'DISABLED',
            'replacement_mode': 'EXECUTE' if self.engine.replacement_enabled else 'SHADOW' if self.engine.replacement_shadow else 'DISABLED',
            'replacement_states':dict(Counter(t['state'] for t in self.engine.read().get('replacements',{}).values())),
            'exit_comparison_state': self.exit_observer.status if self.exit_observer else 'NOT_ATTACHED',
            'exit_comparison_error': self.exit_observer.last_error if self.exit_observer else None,
            'session_expires_at': self.expires_at,
            'run_mode': 'CONTINUOUS' if self.expires_at is None else 'BOUNDED',
            'stop_requested': self.stopping(),
            'quote_quality': 'ACCOUNT_INFO_UNAVAILABLE' if self.broker_error else self.result.get('quote_quality'),
            **costs,
            'interpretation': 'DEMO_ONLY_SERVER_STOPS_REMAIN_AFTER_PROCESS_STOPS',
        })

    def pause_broker(self, error):
        # A failed/uncertain submission is never downgraded to a connection pause.
        if self.execution_error or self.engine.read()['halted']:
            self.fail(error)
            return
        if not self.broker_error:
            from trading_app.p2.storage.diagnostics import record_error, log_directory
            record_error(log_directory(self.report_path), 'demo_broker_monitor', error)
            self.broker_unavailable_since = self.clock().isoformat()
        self.broker_error = str(error)
        self.broker.permit = None
        self.broker_retry_at = self.clock() + timedelta(seconds=5)

    def fail(self, error):
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error, log_directory
        if not self.execution_error:
            record_error(log_directory(self.report_path), 'demo_controller', error)
        self.execution_error = self.execution_error or safe_code(error)
        self.broker.permit = None
        self.engine.stop()

    def persist(self, events, cursors=None):
        self.delivery_started_at = self.clock().isoformat()
        events = list(events)
        previous = set(self.journal.rows)
        try:
            if self.broker_error:
                raise AccountInfoUnavailable()
            self.persist_ready(events, cursors)
        except AccountInfoUnavailable as error:
            # Collection continues during a monitoring outage, but the affected
            # messages are never replayed as new entries after recovery.
            if not self.broker_error:
                self.pause_broker(error)
            Recorder.persist(self, events, cursors)
            for revision in self.journal.rows.keys() - previous:
                row = self.journal.rows[revision]
                if row['observation']['capture_mode'] == 'LIVE_CAPTURE':
                    self.record_decision(row, str(error))
            self.seen.update(self.journal.rows)

    def persist_ready(self, events, cursors=None):
        if self.execution_error or self.expired() or self.stopping() or self.engine.read()['halted']:
            previous = set(self.journal.rows)
            Recorder.persist(self, events, cursors)
            for revision in self.journal.rows.keys() - previous:
                row = self.journal.rows[revision]
                if row['observation']['capture_mode'] == 'LIVE_CAPTURE':
                    self.record_decision(row, 'SESSION_NOT_ACCEPTING_ORDERS')
            self.seen.update(self.journal.rows)
            return
        Recorder.persist(self, events, cursors)
        fresh = [r for rev, r in self.journal.rows.items() if rev not in self.seen]
        self.seen.update(self.journal.rows)
        for row in fresh:
            self.processing_stage = (row['revision'], self.clock().isoformat())
            if self.execution_error or self.engine.read()['halted']:
                # Every member of an already-durable burst receives an explicit
                # blocked outcome; none is replayed after later recovery.
                self.record_decision(row,'SESSION_NOT_ACCEPTING_ORDERS')
                continue
            self.broker.last_quote_diagnostics={}
            self.broker.last_preflight_quote_rejections=[]
            from trading_app.p2.demo.pending_replacement import handle as replace_pending
            if replace_pending(self, row):
                continue
            from trading_app.p2.demo.context_entry import handle as handle_reentry
            if handle_reentry(self,row):
                continue
            from trading_app.p2.demo.provisional import FRESH_AFTER_STANDALONE_EXTRA, handle
            routing = handle(self, row)
            independent_extra = routing is FRESH_AFTER_STANDALONE_EXTRA
            if routing and not independent_extra:
                continue
            blocker = delivery_blocker(self.journal, row, self.started_at)
            stop_edit = False
            if blocker == 'EDIT_HAS_PRIOR_SNAPSHOT' and getattr(self.broker,'management_enabled',False):
                from .stop_revisions import stop_operation
                stop_edit = stop_operation(row) is not None
                if stop_edit:
                    blocker = None
            if blocker:
                if row['observation']['capture_mode'] == 'LIVE_CAPTURE':
                    self.record_decision(row, blocker)
                continue
            parsed = parse_observation(observation_from_row(row), row['provider_id'], row['revision']).to_dict()
            self.journal.save_signal_parses({row['revision']: parsed})
            from trading_app.p2.signals.management import conflicting_management_revision
            from trading_app.p2.signals.workflow import understand
            management=understand(observation_from_row(row),row['provider_id'])
            if management.status == "UNSUPPORTED" and getattr(self, "reviewed_fallback", None):
                revision, deadline, intent = self.reviewed_fallback
                if revision == row['revision'] and self.clock() < deadline:
                    management = intent
            if management.status=='INTERPRETED' and getattr(self.broker,'management_enabled',False):
                if any(op.condition == 'UNSPECIFIED_RISK_REDUCTION' for op in management.operations):
                    self.record_decision(row, 'P2_ENTRY_RISK_REDUCTION_UNSPECIFIED')
                    continue
                try:
                    from trading_app.p2.demo.corrected_entries import prepare
                    corrected=prepare(self,row)
                except ValueError as error:
                    from trading_app.services.p2_demo_shadow import safe_code
                    self.record_decision(row,safe_code(error),error=error)
                    continue
                if corrected is not None:
                    self.execute_entry(row,corrected)
                    continue
                if not any(o.action in ('CLOSE','AMEND_SL','AMEND_TP','MOVE_SL_TO_ENTRY','HOLD','CORRECTION','CONTINUE_CLOSE') for o in management.operations):
                    self.record_decision(row,'MANAGEMENT_CONTEXT_ONLY')
                    continue
                try:
                    if (timestamp(row['observation']['observed_at'])<self.started_at or
                            (not stop_edit and conflicting_management_revision(self.journal,row))):
                        raise ValueError('P2_MANAGEMENT_PRE_SESSION_OR_REVISED')
                    self.guard(require_entry_proof=False);self.reconcile();self.arm(require_entry_proof=False)
                    from trading_app.p2.demo.management_execution import protect_runner
                    from trading_app.p2.demo.workflow_execution import process
                    outcome=process(self,row,stop_edit=stop_edit,
                                    reviewed_intent=management if management.reason=="FALLBACK_VERIFIED" else None)
                    protect_runner(self)
                    self.record_decision(row,outcome)
                    if parsed.get('reason')=='EXPLICIT_CLOSE_THEN_ENTRY':
                        # The entry path independently verifies the frozen close
                        # targets against broker history; a parsed close is not proof.
                        self.execute_entry(row)
                except Exception as error:
                    from trading_app.services.p2_demo_shadow import safe_code
                    self.record_decision(row,safe_code(error),error=error)
                    if self.engine.read()['halted']:self.fail(error)
                    elif isinstance(error,AccountInfoUnavailable):self.pause_broker(error)
                finally:self.broker.permit=None
                continue
            if parsed['status']=='PARSED' and parsed['action']=='CANCEL' and self.engine.pending_enabled:
                try:
                    obs=row['observation']
                    by_limit = parsed['reason'] == 'EXPLICIT_LIMIT_CANCEL'
                    if ((not by_limit and not parsed.get('reply_target_key')) or conflicting_management_revision(self.journal,row) or
                            timestamp(obs['observed_at'])<self.started_at or
                            any(not 0<=(self.clock()-timestamp(obs[k])).total_seconds()<=float(limit)
                                for k,limit in [('published_at',self.settings.max_signal_age_seconds),
                                                ('observed_at',self.settings.max_processing_age_seconds)])):
                        raise ValueError('P2_DEMO_FRESH_LINKED_CANCEL_REQUIRED')
                    self.guard(require_entry_proof=False); self.reconcile(); self.arm(require_entry_proof=False)
                    from .pending_replacement import cancel_target
                    target = cancel_target(self, row, parsed) if by_limit else parsed['reply_target_key']
                    if by_limit:
                        from .provisional import fresh
                        fresh(self, row)
                    outcome=self.engine.cancel_pending(target,self.broker,self.settings.digest,
                                                       expected_side=parsed.get('side'), remaining_limits=by_limit)
                    if by_limit and outcome in ('SETTLED', 'OPEN_PAIR'):
                        outcome = 'LIMIT_CANCEL_NO_RESTING_ORDERS'
                    self.record_decision(row,outcome)
                except Exception as error:
                    from trading_app.services.p2_demo_shadow import safe_code
                    self.record_decision(row,safe_code(error))
                    if self.engine.read()['halted']:
                        self.fail(error)
                    elif isinstance(error, AccountInfoUnavailable):
                        self.pause_broker(error)
                finally:
                    self.broker.permit=None
                continue
            if parsed['reason'] == 'EXPLICIT_LIMIT_CANCEL' and not self.engine.pending_enabled:
                self.record_decision(row, 'P2_DEMO_PENDING_NOT_APPROVED')
                continue
            if parsed['status'] != 'PARSED' or parsed['action'] != 'NEW_SIGNAL':
                self.record_decision(row, 'NOT_PARSED_INITIAL_SIGNAL', parse_reason=parsed['reason'])
                continue
            # Entry rehearsal proof belongs to new entries. Existing positions
            # must remain manageable after proof expiry/removal; management and
            # cancellation above retain their own authorization/freshness checks.
            if not self.proof_valid():
                # Validate this receipt in sequence, then execute the SAME row
                # through the ordinary gates. Persist the entire batch first so
                # a later conflicting edit cannot authorize its earlier version.
                self.check_rows([row])
                row = self.journal.rows[row['revision']]
                check = row.get('demo_shadow')
                if not check or check['status'] != 'PASSED_REQUEST_CHECKS':
                    if check:
                        self.record_decision(row, 'REHEARSAL_' + check['status'])
                    continue
                # demo_shadow retains validation evidence. The immutable final
                # decision must describe execution/rejection, not intermediate PASS.
                proof = {'account_key': self.broker.account_key(), 'settings_digest': self.settings.digest,
                         'revision': row['revision'], 'source_key':row['key'], 'checked_at': check['checked_at']}
                atomic_json(self.proof_path, seal(proof, self.secret))
                # execute_entry counts this signal; validation is not a second signal.
                self.evaluated -= 1
            self.execute_entry(row, independent_extra=independent_extra)

    def execute_entry(self, row, corrected=None, *, provisional_lineage=None, independent_extra=False):
        """Both ordinary and corrected entries share every execution gate/sender."""
        self.evaluated += 1
        try:
            if (self.journal.rows[row['revision']].get('signal_parse',{}).get('reason')=='EXPLICIT_CLOSE_THEN_ENTRY'
                    and not getattr(self.broker,'management_enabled',False)):
                raise ValueError('P2_MANAGEMENT_NOT_APPROVED')
            lineage=provisional_lineage
            if corrected is None:
                if getattr(self.broker,'management_enabled',False) and not independent_extra:
                    from trading_app.p2.demo.linked_entries import resolve
                    lineage=resolve(self,self.journal.rows[row['revision']])
                if timestamp(row['observation']['observed_at']) < self.started_at:
                    raise ValueError('P2_DEMO_PRE_SESSION_RECEIPT')
                if conflicting_revision(self.journal, row):
                    raise ValueError('P2_DEMO_REVISED_SIGNAL')
            timings = self.entry_timings = {'revision':row['revision']}
            from time import perf_counter
            start = perf_counter()
            self.guard()
            self.reconcile()
            reconciled = perf_counter()
            timings['guard_and_reconcile_ms'] = round(1000 * (reconciled - start))
            if getattr(self.broker,'management_enabled',False):
                from trading_app.p2.demo.entry_dependencies import check
                check(self, self.journal.rows[row['revision']])
            checked = perf_counter()
            timings['entry_dependency_ms'] = round(1000 * (checked - reconciled))
            self.arm()
            timings['arm_ms'] = round(1000 * (perf_counter() - checked))
            result = self.engine.execute(corrected or self.journal.rows[row['revision']], self.broker, self.settings.digest,
                                         entry_lineage=lineage)
            if 'legs' in result and hasattr(self.broker, 'read'):
                attempts = self.broker.read()['attempts']
                captured = timestamp(row['observation']['observed_at'])
                elapsed = {}
                for leg in result.get('legs', []):
                    req = leg['request']
                    started_at = attempts.get(req['client_key'], {}).get('native_started_at')
                    if started_at:
                        elapsed[str(req['allocation'])] = round((timestamp(started_at)-captured).total_seconds()*1000)
                timings['capture_to_native_ms'] = elapsed
                timings['all_legs_submitted'] = set(elapsed) == {str(a) for a in result.get('allocations', [1, 2])}
            self.execution_reasons[result['state']] += 1
            prefix = ('PROVISIONAL_' if corrected and corrected.get('provisional_entry')
                      else 'CONTEXT_ENTRY_' if corrected and corrected.get('context_entry')
                      else 'CORRECTED_ENTRY_' if corrected else '')
            # Surface why an unsent entry ended instead of hiding it as SETTLED.
            outcome = result['state']
            if (result.get('completion') in ('UNSENT_QUOTE_MOVED', 'PARTIAL_PAIR_QUOTE_MOVED', 'PAIR_PREFLIGHT_REJECTED')
                    or result.get('retry_rejection')=='OWNER_ENTRIES_STOPPED'):
                outcome = result.get('retry_rejection', result['completion'])
            self.record_decision(row, prefix + outcome)
        except Exception as error:
            from trading_app.services.p2_demo_shadow import safe_code
            self.execution_reasons[safe_code(error)] += 1
            self.record_decision(row, safe_code(error), error=error)
            if self.engine.read()['halted']:
                self.fail(error)
            elif isinstance(error, AccountInfoUnavailable):
                self.pause_broker(error)
        finally:
            self.broker.permit = None

    def arm(self, *, require_entry_proof=True):
        self.guard(require_entry_proof=require_entry_proof)
        deadline=self.clock()+timedelta(seconds=30)
        if self.expires_at:
            deadline=min(deadline,timestamp(self.expires_at))
        self.broker.permit=DemoPermit(self.broker.account_key(),self.settings.digest,
                                     deadline.isoformat(),True,True)

    def record_decision(self, row, outcome, *, error=None, parse_reason=None):
        from trading_app.p2.demo.quote_guard import DecisionRejected
        diagnostics=dict(getattr(self.broker,'last_quote_diagnostics',{}) or {})
        stage = getattr(self, 'processing_stage', None)
        if stage and stage[0] == row['revision']:
            diagnostics.update(worker_received_at=self.delivery_started_at, handling_started_at=stage[1])
            if getattr(self, 'poll_timings', None):
                diagnostics['poll'] = dict(self.poll_timings)
        entry_timings = getattr(self, 'entry_timings', {})
        if entry_timings.get('revision') == row['revision']:
            diagnostics['entry_preparation_ms'] = {k:v for k,v in entry_timings.items() if k != 'revision'}
        if getattr(self.broker,'last_preflight_quote_rejections',None):
            diagnostics['preflight_quote_rejections']=list(self.broker.last_preflight_quote_rejections)
        if isinstance(error,DecisionRejected):
            diagnostics.update(error.diagnostics)
        decision = {
            'decided_at': self.clock().isoformat(), 'session_started_at': self.started_at.isoformat(),
            'settings_digest': self.settings.digest, 'outcome': outcome, 'diagnostics':diagnostics,
            'parse_reason': parse_reason}
        self.journal.save_demo_decision(row['revision'], decision)
        self.message_outcomes[parse_reason or outcome] += 1
        self.last_message_decision = {k: decision[k] for k in ('decided_at','outcome','parse_reason')}
        self.last_message_decision.update(provider_id=row['provider_id'],
            message_id=row['observation']['message_id'], kind=row['observation']['kind'])
