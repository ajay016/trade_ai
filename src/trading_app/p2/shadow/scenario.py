"""Explicit settings saved before capture; no inferred owner risk or costs."""

from dataclasses import fields
from datetime import timedelta
from decimal import Decimal
import json

from trading_app.p2.shadow.inputs import Assumptions, fingerprint, timestamp
from trading_app.p2.signals.parser import PROFILES

VERSION = 'p2-capture-scenario-1'
FACTS = ('contract_size', 'volume_min', 'volume_max', 'volume_step',
         'stops_distance', 'freeze_distance')
PARAMETERS = {f.name for f in fields(Assumptions)} - {'valid_from', 'valid_until'}
ENTRY_FIELDS = {'entry_policy','max_entry_deviation_price_units'}


def draft(provider, facts):
    if provider not in PROFILES:
        raise ValueError('P2_SCENARIO_PROVIDER_INVALID')
    values = dict.fromkeys(sorted(PARAMETERS))
    values.update({k: facts[k] for k in FACTS})
    values.update(broker=facts['broker'], symbol=facts['symbol'], evidence='UNVERIFIED_SCENARIO')
    values.update(entry_policy='strict-zone',max_entry_deviation_price_units=None)
    return {'version': VERSION, 'provider': provider, 'scope': 'THIS_CAPTURE', 'parameters': values}


def validate(plan, *, complete=True):
    if (set(plan) != {'version', 'provider', 'scope', 'parameters'} or plan['version'] != VERSION or
            plan['provider'] not in PROFILES or plan['scope'] != 'THIS_CAPTURE' or
            set(plan['parameters']) not in (PARAMETERS, PARAMETERS-ENTRY_FIELDS)):
        raise ValueError('P2_SCENARIO_SCHEMA_INVALID')
    # Legacy plans retain strict-zone behavior and original binding bytes. A
    # nullable cap is valid only for strict-zone, never an inferred market cap.
    optional = {'max_entry_deviation_price_units'} if plan['parameters'].get('entry_policy','strict-zone')=='strict-zone' else set()
    missing = sorted(k for k, v in plan['parameters'].items() if (v is None or v == '') and k not in optional)
    if missing:
        if complete:
            raise ValueError('P2_SCENARIO_INCOMPLETE')
        return missing
    if plan['parameters']['evidence'] != 'UNVERIFIED_SCENARIO':
        raise ValueError('P2_SCENARIO_EVIDENCE_INVALID')
    # Dummy dates validate numbers only. Real validity is the explicitly chosen
    # whole-capture scope, resolved from its actual local START/END timestamps.
    Assumptions(**plan['parameters'], valid_from='2000-01-01T00:00:00+00:00',
                valid_until='2000-01-01T00:00:01+00:00')
    return []


def load(path):
    if path.stat().st_size > 16000:
        raise ValueError('P2_SCENARIO_FILE_LIMIT')
    try:
        plan = json.loads(path.read_text(encoding='utf-8-sig'))
        validate(plan)
        return plan
    except (TypeError, KeyError, json.JSONDecodeError):
        raise ValueError('P2_SCENARIO_SCHEMA_INVALID') from None


def bind(plan, spec, started_at):
    validate(plan)
    policy = resolve(plan, started_at, started_at)
    if (policy.broker, policy.symbol) != (spec['broker'], spec['symbol']):
        raise ValueError('P2_SCENARIO_BROKER_MISMATCH')
    if any(policy.d(k) != Decimal(str(spec[k])) for k in FACTS):
        raise ValueError('P2_SCENARIO_SYMBOL_FACTS_MISMATCH')
    # Round-trip makes an independent snapshot: later edits to the draft cannot
    # alter a running collector's settings or its report.
    snapshot = json.loads(json.dumps(plan))
    return {'plan': snapshot, 'digest': fingerprint(snapshot), 'recorded_at': started_at}


def resolve(plan, start, end):
    validate(plan)
    # This is a data coverage boundary, never a forced liquidation timeout.
    finish = max(timestamp(end or start), timestamp(start) + timedelta(microseconds=1))
    return Assumptions(**plan['parameters'], valid_from=start, valid_until=finish.isoformat())


def bound_assumptions(capture, provider):
    binding = capture.get('scenario_binding')
    if binding is None:
        return None
    try:
        plan = binding['plan']
        validate(plan)
        if (binding['digest'] != fingerprint(plan) or plan['provider'] != provider or
                binding['recorded_at'] != capture['started_at']):
            raise ValueError('P2_SCENARIO_BINDING_INVALID')
        return resolve(plan, capture['started_at'], capture['ended_at'])
    except (KeyError, TypeError):
        raise ValueError('P2_SCENARIO_BINDING_INVALID') from None
