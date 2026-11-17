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
    # Observe a manually tightened stop only after the original fill was
    # verified. This changes no order or approved contract and cannot excuse
    # missing protection, wider risk, changed TP, identity or volume.
    direction = 1 if request['side'] == 'BUY' else -1
    if (previously_verified(broker, request, attempt)
            and number(evidence['sl']) > 0 and number(expected['sl']) > 0
            and direction * (number(evidence['sl']) - number(expected['sl'])) > 0
            and confirmed(request, dict(evidence, sl=expected['sl']))):
        evidence['sl_tightening'] = dict(policy='OBSERVE_TIGHTER_SL_V1',
            client_key=request['client_key'], expected_sl=str(expected['sl']),
            observed_sl=evidence['sl'], unchanged_tp=evidence['tp'], origin='UNESTABLISHED')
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


def valid_tightening(request, evidence, expected):
    proof = evidence.get('sl_tightening', {})
    direction = 1 if request['side'] == 'BUY' else -1
    return (proof.get('policy') == 'OBSERVE_TIGHTER_SL_V1'
            and proof.get('client_key') == request['client_key']
            and proof.get('expected_sl') == str(expected['sl'])
            and proof.get('observed_sl') == evidence.get('sl')
            and proof.get('unchanged_tp') == evidence.get('tp')
            and number(evidence['sl']) > 0 and number(expected['sl']) > 0
            and direction * (number(evidence['sl']) - number(expected['sl'])) > 0
            and number(evidence['tp']) == number(expected['tp']))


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
