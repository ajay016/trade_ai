"""Finite offline acceptance contract. Test success never enables execution."""
from html import escape


def case(module, cls, method, label, kind='WORKFLOW'):
    return dict(test=f'{module}.{cls}.test_{method}', label=label, kind=kind)


CASES = [
    case('test_p2_acceptance_sequences','AcceptanceSequences','early_tp1_restart_tp2_and_duplicate_receipt','Early TP1 close, runner protection, restart, TP2 close and duplicate'),
    case('test_p2_acceptance_sequences','AcceptanceSequences','wrong_reply_then_linked_close_and_numeric_runner_stop','Wrong reply, correct close, numeric SL amendment, TP2 close'),
    case('test_p2_acceptance_sequences','AcceptanceSequences','conditional_context_does_not_replace_explicit_close','Conditional context followed by an explicit applicable close'),
]
for method,label,kind in [
    ('directional_basket_close_targets_both_owned_legs','Side-specific close selects owned allocations','WORKFLOW'),
    ('exact_stop_correction_uses_new_price_without_rewriting_old','New numeric correction preserves earlier decision history','WORKFLOW'),
    ('risk_widening_remains_blocked','Risk-widening SL instruction is rejected','GUARD'),
    ('conflicting_stop_commands_do_not_send_either','Conflicting SL instructions send nothing','GUARD'),
    ('crash_after_first_confirmed_close_no_replay_of_remaining_leg','Crash after first close does not replay remaining actions','GUARD'),
    ('second_close_lost_ack_preserves_first_and_reconciles_without_send','Lost close acknowledgement reconciles without resend','GUARD'),
    ('revised_compound_and_backfill_are_not_executed','Backfilled management does not execute','GUARD'),
    ('explicit_hedge_does_not_trigger_opposite_replacement','Explicit hedge remains unsupported; no accidental reversal','UNSUPPORTED'),
    ('pending_conditional_instruction_does_not_close_now','Future-price conditional continuation remains unsupported','UNSUPPORTED'),
]: CASES.append(case('test_p2_workflow_execution','WorkflowExecutionTests',method,label,kind))
for method,label in [
    ('native_tp1_triggers_stop_but_manual_or_sl_close_does_not','Broker TP1 exit triggers runner protection only with applicable evidence'),
    ('sell_runner_uses_ask_to_close_and_entry_stop_above_market','SELL runner uses the correct close side and stop geometry'),
    ('unplaceable_entry_stop_can_retry_without_repeat_close','Broker stop restriction delays SL move without repeating close'),
    ('revoked_policy_immediately_before_send_never_submits','Revoked management permission prevents submission'),
]: CASES.append(case('test_p2_management_execution','ManagementExecutionTests',method,label,'GUARD'))
for method,label in [
    ('controller_rehearsal_pending_execution_linked_cancel_and_status','Controller pending entry, linked cancel and status'),
    ('both_fills_then_closes_use_deals_and_preserve_stop','Pending pair fills and closes with native deal evidence'),
    ('fill_wins_cancel_race_no_replacement_or_position_close','Fill during cancellation prevents replacement'),
    ('broker_minute_floor_confirms_live_pair_without_duplicate_send','Minute-rounded expiry does not cause duplicate submission'),
]: CASES.append(case('test_p2_pending_native','PendingNativeTests',method,label))
for method,label in [
    ('pair_reserved_before_first_native_call','Both allocations reserved before the first native attempt'),
    ('reservation_write_failure_sends_nothing','Reservation write failure prevents native submission'),
    ('second_allocation_price_refresh_keeps_pair_identity','Second allocation can refresh price within the same protected contract'),
    ('partial_pair_close_then_readonly_recovery_releases_unsent_leg','Partial pair closes; resume retires only proven-unsent allocation'),
    ('unknown_attempt_is_never_called_unsent','Unknown native attempt cannot be retired as unsent'),
]: CASES.append(case('test_p2_native_groups','NativeGroupTests',method,label,'GUARD'))
CASES.append(case('test_p2_native_groups','GroupManagementIntegration','reservation_fault_does_not_disable_valid_tp1_close','Reservation error does not disable an otherwise valid TP1 close','GUARD'))
for method,label in [
    ('close_both_before_opening_new_pair_and_no_duplicate','Approved replacement closes old pair before new entry'),
    ('disabled_policy_keeps_old_pair','Disabled replacement leaves existing pair untouched'),
]: CASES.append(case('test_p2_replacement','ReplacementTests',method,label,'GUARD'))
for method,label in [
    ('known_open_pair_survives_monitoring_outage_without_resend','Monitoring outage preserves owned pair without resend'),
    ('outage_signal_is_saved_with_decision_and_never_replayed','Outage signal is recorded but not replayed as fresh'),
]: CASES.append(case('test_p2_broker_recovery','BrokerRecoveryTests',method,label,'GUARD'))
for method,label in [
    ('continuous_can_execute_after_two_hours_with_short_native_permits','Continuous controller remains available beyond one hour'),
    ('graceful_stop_blocks_entry_without_creating_hard_halt','Operator stop prevents new entry'),
    ('weekend_stale_quote_can_monitor_but_cannot_enter','Stale weekend quotes allow monitoring but not entry'),
]: CASES.append(case('test_p2_demo_continuous','ContinuousTests',method,label,'GUARD'))


def summarize(rows):
    expected={c['test'] for c in CASES}
    contracts={c['test']:(c['label'],c['kind']) for c in CASES}
    complete=(len(rows)==len(CASES) and {r['test'] for r in rows}==expected
              and all(r['outcome']=='PASS' and (r['label'],r['kind'])==contracts[r['test']] for r in rows))
    return dict(status='OFFLINE_ACCEPTANCE_PASSED' if complete else 'OFFLINE_ACCEPTANCE_FAILED',
        checked=len(rows),passed=sum(r['outcome']=='PASS' for r in rows),
        unsupported_cases=sum(c['kind']=='UNSUPPORTED' for c in CASES),
        operational_acceptance='PENDING',execution_eligible=False,actual_orders_sent=0)


def render(report):
    e=lambda value:escape(str(value))
    rows=[]
    for r in report.get('cases',[]):
        disposition=('UNSUPPORTED — guard verified' if r['kind']=='UNSUPPORTED' and r['outcome']=='PASS' else r['outcome'])
        rows.append('<tr><td>'+e(r['label'])+'</td><td>'+e(r['kind'])+'</td><td>'+e(disposition)+'</td><td><code>'+e(r['test'])+'</code></td></tr>')
    return '''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>P2 workflow acceptance matrix</title><style>body{font:16px system-ui;margin:28px;background:#f5f7fa;color:#17364e}td,th{padding:12px;border-bottom:1px solid #ccc;text-align:left}table{border-collapse:collapse;background:white}code{overflow-wrap:anywhere}.note{padding:16px;background:#fff0ca}</style>
<h1>P2 workflow acceptance matrix</h1><p class="note">FAKE BROKER / INVENTED MESSAGES ONLY. No actual trading, account inspection, strategy-profit evidence or operational acceptance.</p>'''+(
        '<h2>'+e(report['status'])+'</h2><p>Generated: '+e(report.get('generated_at',''))+'</p><p>'+e(report.get('passed',0))+' / '+e(len(CASES))+' checks passed. Operational acceptance: PENDING.</p>'
        '<p>Source fingerprint: <code>'+e(report.get('source_digest','unavailable'))+'</code></p>'
        '<p>This is a saved run, not a live status page. Rerun the command after code changes. No configuration or approval is changed by this report.</p>'
        '<table><tr><th>Sequence / requirement</th><th>Type</th><th>Result</th><th>Executable test</th></tr>'+''.join(rows)+'</table>'
        '<h2>Remaining limits</h2><ul><li>Explicit hedges/add-ons and future-price conditional continuations are not enabled. A passing rejection test does not implement them.</li><li>Language examples are finite; unseen wording and broker behavior remain unproven.</li><li>Models, real-money execution, multi-user operation and hosting are not accepted by this matrix.</li><li>Next: observed dynamic-demo reconciliation and reporting under phases 2.1–2.2.</li></ul>'
        '<p>Failure code: '+e(report.get('failure_code','none'))+'. Skipped, missing, failed and unexpected-success tests cannot produce a passing report.</p>')
