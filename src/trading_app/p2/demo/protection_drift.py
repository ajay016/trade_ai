"""Explicit observation of TP-only drift; stop risk and immutable intent stay intact."""
import json

from trading_app.p2.shadow.inputs import number

POLICY = 'OBSERVE_TP_ONLY_V1'


def previously_verified(broker, request, attempt):
    if attempt.get('protection_verified') is True:
        return True
    if not broker.engine_path.exists():
        return False
    engine = json.loads(broker.engine_path.read_text())
    if (engine.get('account_key') != broker.account_key()
            or engine.get('settings_digest') != broker.settings.digest):
        return False
    record = engine.get('signals', {}).get(request['signal_key'], {})
    for leg in record.get('legs', []):
        if leg.get('request') != request:
            continue
        # FILLED is persisted only after exact initial protection verification.
        # Legacy halted records can also retain the execution-quality annotation
        # written only after that same check; neither native retcode nor a mere
        # history FILLED status alone is proof of initial protection.
        return (leg.get('status') == 'FILLED' or
                leg.get('confirmation_error') == 'P2_DEMO_POSITION_PROTECTION_MISMATCH'
                and leg.get('fill_warning') == 'P2_DEMO_SLIPPAGE_EXCEEDED'
                and 'adverse_slippage' in leg)
    return False


def attach(broker, request, attempt, evidence, expected):
    from trading_app.p2.demo.engine import confirmed
    if (number(evidence['tp']) == number(expected['tp'])
            or not previously_verified(broker, request, attempt)):
        return evidence
    direction = 1 if request['side'] == 'BUY' else -1
    # The only permitted difference is a positive TP on the profit side of the
    # actual fill. All identity, size and exact expected SL checks still apply.
    probe = dict(evidence, tp=expected['tp'])
    if (not confirmed(request, probe) or number(evidence['sl']) <= 0
            or number(evidence['tp']) <= 0
            or direction * (number(evidence['tp']) - number(evidence['price'])) <= 0):
        return evidence
    evidence['tp_drift'] = dict(policy=POLICY, client_key=request['client_key'],
        expected_tp=str(expected['tp']), observed_tp=evidence['tp'],
        unchanged_sl=evidence['sl'], origin='UNESTABLISHED')
    return evidence


def valid(request, evidence, expected):
    warning = evidence.get('tp_drift', {})
    direction = 1 if request['side'] == 'BUY' else -1
    return (warning.get('policy') == POLICY and warning.get('client_key') == request['client_key']
            and warning.get('expected_tp') == str(expected['tp'])
            and warning.get('observed_tp') == evidence.get('tp')
            and warning.get('unchanged_sl') == evidence.get('sl')
            and number(evidence['sl']) == number(expected['sl']) > 0
            and number(evidence['tp']) > 0
            and direction * (number(evidence['tp']) - number(evidence['price'])) > 0)
