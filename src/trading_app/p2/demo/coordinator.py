"""Fresh-receipt rehearsal: persist, parse, apply core gates, native checks; no fills."""
from collections import Counter
import re

from trading_app.p2.demo.engine import candidate, plans
from trading_app.p2.demo.delivery import delivery_blocker
from trading_app.p2.recorder import Recorder
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.storage.journal import atomic_json, utcnow


def conflicting_revision(journal, row):
    """Transport metadata/cosmetic edits cannot change a parsed trade contract."""
    fields = ('status','action','symbol','side','entry_kind','entry_low','entry_high',
              'stop_loss','targets','expires_at','operations')
    def contract(r):
        parsed = parse_observation(observation_from_row(r), r['provider_id'], r['revision']).to_dict()
        if parsed['status'] != 'PARSED' or parsed['action'] not in ('NEW_SIGNAL','REPLACE_PENDING'):
            return None
        return [parsed[k] for k in fields]
    initial = contract(row)
    return initial is None or any(contract(r) != initial or
        r['observation']['published_at'] != row['observation']['published_at']
        for r in journal.rows.values() if r['key'] == row['key'] and r['revision'] != row['revision'])


class ShadowRecorder(Recorder):
    def __init__(self, *args, broker, settings, report_path, clock=utcnow, **kwargs):
        super().__init__(*args, **kwargs)
        self.broker, self.settings, self.report_path, self.clock = broker, settings, report_path, clock
        self.broker.quote_age_limit=float(settings.max_quote_age_seconds)
        self.started_at = clock()
        self.seen = set(self.journal.rows)
        self.reasons = Counter()
        self.evaluated = self.passed = 0
        self.passed_revisions = set()
        self.last_check_at = None

    def status(self, state, **extra):
        super().status(state, **extra)
        # Finishing a bounded retry loop without ever connecting is not a quiet
        # successful observation window. Keep that distinction in the public report.
        if state == 'STOPPED' and self.last_roundtrip is None:
            state = 'FAILED'
        atomic_json(self.report_path, {
            'status': 'P2_DEMO_SHADOW_' + state, 'state': state,
            'heartbeat_at': self.clock().isoformat(), 'started_at': self.started_at.isoformat(),
            'settings_digest': self.settings.digest, 'evaluated_initial_signals': self.evaluated,
            'passed_initial_signals': self.passed, 'reasons': dict(self.reasons),
            'last_check_at': self.last_check_at, 'orders_sent': 0, 'orders_enabled': False,
            'telegram_connected_once': self.last_roundtrip is not None,
            'last_telegram_roundtrip_at': self.last_roundtrip,
            'last_error': self.last_error, 'reconnects': self.reconnects,
            'proposal_approved': False, 'native_submission_implemented': False,
            'fresh_signal_shadow_verified': bool(self.passed_revisions & self.journal.rows.keys()) and state != 'FAILED',
            'interpretation': 'REQUEST_REHEARSAL_ONLY_NO_FILLS_OR_TRADE_OUTCOMES',
        })

    def persist(self, events, cursors=None):
        super().persist(events, cursors)
        fresh = [r for rev, r in self.journal.rows.items() if rev not in self.seen]
        self.seen.update(self.journal.rows)
        self.check_rows(fresh)

    def check_rows(self, fresh):
        """Validate already persisted rows without replaying receipts or sending orders."""
        for row in fresh:
            observation = row['observation']
            blocker = delivery_blocker(self.journal, row, self.started_at)
            if blocker:
                if observation['capture_mode'] == 'LIVE_CAPTURE':
                    self.reasons[blocker] += 1
                continue
            parsed = parse_observation(observation_from_row(row), row['provider_id'], row['revision']).to_dict()
            self.journal.save_signal_parses({row['revision']: parsed})
            if parsed['status'] != 'PARSED' or parsed['action'] != 'NEW_SIGNAL':
                self.reasons[parsed['reason']] += 1
                continue
            self.evaluated += 1
            result = {'checked_at': self.clock().isoformat(), 'settings_digest': self.settings.digest,
                      'orders_sent': 0, 'execution_eligible': False, 'status': 'REJECTED', 'blockers': []}
            try:
                from trading_app.p2.shadow.inputs import timestamp
                if timestamp(observation['observed_at']) < self.started_at:
                    raise ValueError('P2_DEMO_PRE_SESSION_RECEIPT')
                # A later edit in the same committed batch invalidates its earlier
                # NEW snapshot; evaluating the earlier text would ignore known data.
                if conflicting_revision(self.journal, row):
                    raise ValueError('P2_DEMO_REVISED_SIGNAL')
                signal = candidate(self.journal.rows[row['revision']], self.clock(), self.settings,
                                   pending_enabled=getattr(self.broker,'pending_enabled',False))
                snapshot = self.broker.snapshot()
                requests = plans(signal, snapshot, self.settings, self.clock())
                result.update(snapshot=snapshot, requests=requests)
                result.update(self.broker.check_pair(requests, snapshot, self.settings))
                # A slow native call cannot certify a request that expired meanwhile.
                candidate(self.journal.rows[row['revision']], self.clock(), self.settings,
                                   pending_enabled=getattr(self.broker,'pending_enabled',False))
                plans(signal, snapshot, self.settings, self.clock())
                if not result['blockers']:
                    result['status'] = 'PASSED_REQUEST_CHECKS'
                    self.passed += 1
                    self.passed_revisions.add(row['revision'])
            except Exception as error:
                code = str(error)
                result['blockers'] = [code if re.fullmatch(r'P2_[A-Z0-9_]+', code) else 'P2_DEMO_CHECK_FAILED']
            self.last_check_at = result['checked_at']
            self.reasons.update(result['blockers'] or ['PASSED_REQUEST_CHECKS'])
            self.journal.save_demo_check(row['revision'], result)
