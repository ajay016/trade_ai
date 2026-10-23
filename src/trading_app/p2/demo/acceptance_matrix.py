"""Finite offline acceptance contract. Test success never enables execution."""
from html import escape
import json

VERSION='workflow-acceptance-13'


def case(module, cls, method, label, kind='WORKFLOW'):
    return dict(test=f'{module}.{cls}.test_{method}', label=label, kind=kind)


CASES = [
    case('test_p2_controller_stream','ControllerStreamTests','tp_closes_during_snapshot_then_management_overlap_and_next_signal','TP closes during reconciliation; management, overlap and next signal continue'),
    case('test_p2_snapshot_race','PendingSnapshotTests','pending_fill_during_snapshot_reloads_exposure_without_resend','Pending fill between account reads refreshes exposure without resend'),
    *[case('test_p2_snapshot_race','SnapshotRaceTests',method,label) for method,label in [
        ('tp_close_between_balance_and_history','TP closure between balance and history recovers'),
        ('sl_close_between_balance_and_history','SL closure between balance and history recovers'),
        ('two_closes_between_reads','Two closures during observation reconcile together'),
        ('close_after_own_evidence_before_account_history','Late own close in account history reloads earlier evidence'),
        ('close_after_balanced_fast_path_is_still_detected','Close after balance match cannot return stale exposure'),
        ('break_even_close_detected_even_if_balance_unchanged','Zero-net closure detected through exposure'),
        ('ordinary_floating_price_changes_do_not_retry','Floating prices do not cause lifecycle retry'),
        ('persistent_mismatch_remains_blocked_with_numeric_diagnostics','Persistent mismatch remains blocked with local numeric diagnostics'),
        ('identity_error_not_retried','Identity fault is not retried'),
        ('external_manual_close_still_requires_explicit_resume','External manual close still requires resume'),
        ('account_history_lag_recovers_but_persistent_unmapped_deal_blocks','History lag recovers; persistently missing/unmapped evidence blocks'),
        ('diagnostic_disk_failure_does_not_undo_recovered_snapshot','Diagnostic disk failure cannot halt a recovered snapshot'),
        ('continuously_changing_exposure_has_bounded_reads','Unstable observation retries are bounded')]],
    case('test_p2_equity_stop','SelectionTests','both_sides_threshold_inclusive_and_no_skip30','Equity90/cap32 BUY/SELL boundary selection'),
    case('test_p2_equity_stop','SelectionTests','market_and_pending_pair_risk_uses_two_lots','Market and pending combined allocation risk'),
    case('test_p2_equity_stop','LifecycleTests','open_extra_details_widen_noop_tp1_entry_tp2_then_next_signal','Equity-stop OPEN/EXTRA/details/SL/TP/closes/full next signal'),
    case('test_p2_equity_stop','LifecycleTests','unfunded_details_and_numeric_update_cap32_without_skip','Details and amendment cap32 without skip30'),
    case('test_p2_equity_stop','LifecycleTests','equity_change_during_preflight_does_not_send_wide_stop','Recheck equity after broker preflight'),
    case('test_p2_equity_stop','LifecycleTests','management_unknown_profit_and_wrong_reply_send_nothing','Unknown valuation and wrong target cannot amend'),
    case('test_p2_equity_stop','RetryTests','refresh_refuses_changed_target_or_volume_or_lineage_or_native_attempt','Cap32 reservation refresh preserves immutable ownership'),
    case('test_p2_equity_stop','PendingTests','pending_fill_tp1_entry_stop_tp2_then_next_open','New-policy pending fill, TP1, entry-stop, TP2 and next signal'),
    case('test_p2_settings_migration','MigrationTests','equity_stop_migration_preserves_open_requests_positions_and_halt','No-order policy migration preserves owned open positions'),
    case('test_p2_stop_distance','StopDistanceTests','buy_sell_boundaries_and_tick_rounding','SL20 cap / skip30 exact BUY and SELL boundaries'),
    case('test_p2_stop_distance','StopDistanceTests','market_and_limit_use_executable_entry_and_keep_targets','Market and pending entries apply owner stop-distance policy'),
    case('test_p2_stop_distance','StopLifecycleTests','short_call_capped_details_closes_and_restart','Short-call detail cap, TP closes, restart and break-even'),
    case('test_p2_stop_distance','StopLifecycleTests','thirty_unit_details_preserve_provisional_protection','Oversized later details retain existing protection'),
    case('test_p2_stop_distance','StopLifecycleTests','full_signal_thirty_rejected_without_native_send','Oversized full signal sends no orders'),
    case('test_p2_stop_distance','StopLifecycleTests','numeric_sl_is_capped_and_break_even_still_works','Numeric SL cap preserves move-to-entry management'),
    case('test_p2_workflow_binding','BindingTests','expired_limit_without_source_does_not_block_new_context','Verified expired limit does not require expired source'),
    case('test_p2_workflow_binding','BindingTests','unverified_expiry_without_source_still_blocks','Unverified expiry cannot bypass ownership checks'),
    case('test_p2_weekly_workflow','WeeklyLanguageTests','reviewed_short_call_word_order_and_lead_ins','Reviewed NOW/AGAIN short calls and bounded lead-ins'),
    case('test_p2_weekly_workflow','WeeklyLanguageTests','short_call_lead_ins_do_not_erase_conditions_or_retrospectives','Short-call negatives and historical claims cannot execute'),
    case('test_p2_provisional','ProvisionalTests','reviewed_short_call_sequence_uses_same_positions','Reviewed short call, details, closes and next opposite call'),
    case('test_p2_provisional','ProvisionalTests','again_entry_does_not_close_existing_pair','AGAIN opens independent group without implicit close; capacity retained'),
    case('test_p2_acceptance_sequences','AcceptanceSequences','entry_sl_tp_amend_early_close_restart_and_entry_exit','Entry, SL/TP amendments, early close, restart and entry exit'),
    case('test_p2_acceptance_sequences','AcceptanceSequences','range_hold_entry_expiry_then_new_explicit_closes','Range wait, HOLD, entry-trigger expiry and fresh closes'),
    case('test_p2_acceptance_sequences','AcceptanceSequences','corrected_entry_then_amend_restart_and_management','Corrected entry, target amendment, restart and linked closes'),
    case('test_p2_acceptance_sequences','AcceptanceSequences','early_tp1_restart_tp2_and_duplicate_receipt','Early TP1 close, runner protection, restart, TP2 close and duplicate'),
    case('test_p2_acceptance_sequences','AcceptanceSequences','wrong_reply_then_linked_close_and_numeric_runner_stop','Wrong reply, correct close, numeric SL amendment, TP2 close'),
    case('test_p2_acceptance_sequences','AcceptanceSequences','conditional_context_does_not_replace_explicit_close','Conditional context followed by an explicit applicable close'),
]
for method, label in [
    ('explicit_short_hedge_details_and_closes_retain_parent','Explicit hedge, retained parent, details, closes and duplicate after restart'),
    ('buy_hedge_against_sell_parent','BUY provisional hedge retains SELL parent'),
    ('hedge_without_parent_never_becomes_independent','Missing hedge parent never becomes an independent entry'),
    ('hedge_wrong_reply_and_historical_source_do_not_enter','Wrong reply and historical hedge cannot enter'),
    ('contradictory_or_conditional_hedge_cannot_open','Contradictory and conditional hedge messages cannot enter'),
    ('short_hedge_lost_ack_preserves_parent_and_does_not_repeat','Lost hedge acknowledgement preserves parent and prevents resend'),
    ('hedge_hold_supersedes_unsent_parent_close','Retain-parent HOLD supersedes its older unsent conditional close'),
    ('hedge_hold_does_not_hide_failed_close_submission','HOLD cannot bypass failed close submission evidence'),
    ('first_call_details_and_close_using_details_reply','Short call, protected pair, details alias, TP1/TP2 closes'),
    ('late_details_no_entry_distance_check_and_restart_no_duplicates','Later details amend after restart without another entry'),
    ('extra_group_has_parent_and_third_call_hits_limit','EXTRA group preserves parent and aggregate limits'),
    ('latest_extra_details_do_not_open_third_or_modify_parent','Latest EXTRA details bind the child, never the parent'),
    ('risk_increasing_details_keep_original_protection','Over-cap details retain existing protection under the legacy signed cap'),
    ('wider_provider_stop_allowed_within_aggregate_cap','Wider provider SL accepted under account-wide risk check'),
    ('wider_stop_counts_other_open_group','Other open groups count before widening SL'),
    ('risk_changed_during_native_preflight_prevents_widening','Revalue aggregate exposure after broker preflight'),
    ('equity_policy_short_call_details_and_tp1_close_sequence','Equity sizing, provisional prices, wider details, EXTRA and linked closes'),
    ('lost_amend_ack_preserves_binding_and_no_resend','Lost amendment acknowledgement cannot replay'),
    ('lost_entry_ack_stops_second_leg_without_resend','Lost short-entry acknowledgement cannot replay'),
]:
    CASES.append(case('test_p2_provisional','ProvisionalTests',method,label))
for method, label in [
    ('hedge_marker_keeps_opposite_side_then_full_details_enter','Hedge marker can retain opposite side before complete entry'),
    ('hedge_marker_hold_same_as_new_side_blocks','Conflicting retained-side hedge marker blocks complete entry'),
]:
    CASES.append(case('test_p2_linked_entries','LinkedTests',method,label))
for cls,method,label in [
    ('EquitySizingTests','every_boundary_and_just_below','Every equity tier and boundary'),
    ('EquitySizingTests','plan_sizes_both_targets_retains_provider_stop_over_fifty','Provider stop retained above old USD50 cap'),
    ('EquitySizingTests','provisional_buy_and_sell_approved_price_distances','Temporary BUY/SELL SL20 TP5/10'),
    ('EquitySizingTests','legacy_cap_still_applies_without_migration','Existing signed settings stay enforced'),
    ('EquityNativeTests','native_entry_two_allocations_and_duplicate_restart','Equity-sized native fake fills and duplicate protection'),
    ('EquityNativeTests','native_equity_change_after_first_fill_does_not_resize_second','Tier frozen between allocations'),
    ('EquityNativeTests','insufficient_margin_still_prevents_orders','Native margin guard remains'),
    ('EquityMigrationTests','existing_concurrent_policy_migrates_without_rewriting_requests','Migration preserves original requests and halt'),
    ('EquityMigrationTests','new_policy_crash_rolls_back_old_binding','Interrupted policy migration rollback'),
]:
    CASES.append(case('test_p2_equity_sizing',cls,method,label))
for method,label,kind in [
    ('early_close_then_runner_protection_and_tp2_close','Corrected entry retains TP1/TP2 ownership','WORKFLOW'),
    ('newer_skipped_corrected_idea_does_not_close_older_pair','Skipped corrected idea cannot close older pair','GUARD'),
    ('uncertain_first_send_persists_lineage_and_never_resends','Uncertain corrected entry keeps lineage and does not resend','GUARD'),
    ('stale_original_receipt_is_not_reset_by_correction','Correction cannot refresh original receipt deadline','GUARD'),
]: CASES.append(case('test_p2_corrected_entries','CorrectedEntryTests',method,label,kind))
for method,label,kind in [
    ('sell_waits_for_ask_not_bid','SELL entry exit uses actual fill and ask','WORKFLOW'),
    ('each_allocation_uses_its_own_fill','Allocations use individual entry thresholds','WORKFLOW'),
    ('price_falling_back_during_preflight_does_not_send','Price must qualify after native preflight','GUARD'),
    ('restart_cancels_pending_entry_exit','Restart cancels an unsent trigger','GUARD'),
    ('lost_close_reply_does_not_duplicate_or_continue_blindly','Uncertain close cannot blindly continue','GUARD'),
    ('unknown_or_ambiguous_condition_never_becomes_market_close','Around-entry tolerance is not invented','UNSUPPORTED'),
]: CASES.append(case('test_p2_entry_exits','EntryExitTests',method,label,kind))

# This inventory is intentionally separate from passing checks. Unsupported
# functionality must not disappear behind a green rejection-test result.
LIMITS=[
    ('AROUND_ENTRY','Owner-approved actual fill or better; no adverse tolerance is invented.'),
    ('EXTENDED_WAIT','Accepted conditional closes wait at most five minutes after publication; initial processing remains10seconds and restart cancels unsent triggers.'),
    ('LINKED_ENTRY_LIMITS','Signed concurrency policy required; one linked child per original. Explicit directional EXTRA can use provisional protection; ambiguous/recursive entries remain blocked.'),
    ('PROVISIONAL_DETAILS','Equity policy uses owner-selected temporary SL20/TP1 5/TP2 10 price units; legacy policy retains 1R/2R. Later details may widen under account funding/risk checks; missing details retain protection. Neither policy proves an optimal exit.'),
    ('INCOMPLETE_REFERENCE','Ambiguous trade/allocation references and conditional continuations can remain blocked.'),
    ('CORRECTION_SCOPE','Corrections require exact replies, valid complete contracts and both sources fresh in the same healthy session.'),
    ('REAL_BROKER','Actual broker reconciliation and observed operational acceptance remain pending.'),
    ('ML_HOSTING_LIVE','No ML, multi-user, hosting or real-money approval is established by this matrix.'),
]
for method,label,kind in [
    ('directional_basket_close_targets_both_owned_legs','Side-specific close selects owned allocations','WORKFLOW'),
    ('exact_stop_correction_uses_new_price_without_rewriting_old','New numeric correction preserves earlier decision history','WORKFLOW'),
    ('risk_widening_remains_blocked','Risk-widening SL instruction is rejected','GUARD'),
    ('conflicting_stop_commands_do_not_send_either','Conflicting SL instructions send nothing','GUARD'),
    ('crash_after_first_confirmed_close_no_replay_of_remaining_leg','Crash after first close does not replay remaining actions','GUARD'),
    ('second_close_lost_ack_preserves_first_and_reconciles_without_send','Lost close acknowledgement reconciles without resend','GUARD'),
    ('revised_compound_and_backfill_are_not_executed','Backfilled management does not execute','GUARD'),
    ('explicit_hedge_does_not_trigger_opposite_replacement','Absent hedge permission prevents accidental reversal','GUARD'),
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


# Fixed concurrent workflow and migration checks; no native account access.
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','two_independent_groups_remain_open','Two independent groups remain open'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','reply_to_older_group_closes_only_its_tp1_and_protects_its_runner','Reply to older group closes only its tp1 and protects its runner'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','sl_and_tp_amendments_do_not_leak_between_groups','Sl and tp amendments do not leak between groups'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','third_group_rejection_does_not_halt_or_cancel_existing_groups','Third group rejection does not halt or cancel existing groups'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','gross_risk_not_per_group_budget_blocks_without_halt','Gross risk not per group budget blocks without halt'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','unscoped_close_uses_latest_entry_and_preserves_older_group','Latest causal entry resolves unscoped close; older group untouched'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','explicit_buy_basket_closes_both_buy_groups','Explicit buy basket closes both buy groups'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','restart_retains_targeting_and_duplicates_do_not_reopen','Restart retains targeting and duplicates do not reopen'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','revoked_policy_prevents_next_entry','Revoked policy prevents next entry'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','policy_revoked_between_allocations_stops_second_send','Policy revoked between allocations stops second send'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','missing_policy_keeps_new_broker_single_group','Missing policy keeps new broker single group'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','closed_group_releases_slot_without_disturbing_other_group','Closed group releases slot without disturbing other group'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','foreign_position_blocks_new_group','Foreign position blocks new group'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','lost_first_ack_of_second_group_does_not_resend','Lost first ack of second group does not resend'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','opposite_independent_signal_does_not_replace_old_group','Opposite independent signal does not replace old group'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentTests','forged_account_policy_rejected','Forged account policy rejected'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentPendingTests','second_pending_group_does_not_cancel_first','Second pending group does not cancel first'))
CASES.append(case('test_p2_concurrent_groups','ConcurrentPendingTests','two_filled_groups_reconcile_without_replacing','Two filled groups reconcile without replacing'))
CASES.append(case('test_p2_linked_entries','LinkedTests','explicit_hedge_retains_parent_and_persists_lineage','Explicit hedge retains parent and persists lineage'))
CASES.append(case('test_p2_linked_entries','LinkedTests','addon_uses_complete_new_contract_and_existing_size','Addon uses complete new contract and existing size'))
CASES.append(case('test_p2_linked_entries','LinkedTests','marker_alone_never_opens','Marker alone never opens'))
CASES.append(case('test_p2_linked_entries','LinkedTests','missing_parent_never_falls_back','Missing parent never falls back'))
CASES.append(case('test_p2_linked_entries','LinkedTests','wrong_direction_does_not_become_independent','Wrong direction does not become independent'))
CASES.append(case('test_p2_linked_entries','LinkedTests','reply_to_hedge_closes_hedge_only','Reply to hedge closes hedge only'))
CASES.append(case('test_p2_linked_entries','LinkedTests','historical_marker_cannot_enable_hedge','Historical marker cannot enable hedge'))
CASES.append(case('test_p2_linked_entries','LinkedTests','restart_does_not_repeat_child','Restart does not repeat child'))
CASES.append(case('test_p2_linked_entries','LinkedTests','two_possible_parents_require_reply','Two possible parents require reply'))
CASES.append(case('test_p2_linked_entries','LinkedTests','child_cannot_create_recursive_addon','Child cannot create recursive addon'))
CASES.append(case('test_p2_linked_entries','LinkedTests','lost_child_ack_never_repeats_after_restart','Lost child ack never repeats after restart'))
CASES.append(case('test_p2_linked_entries','LinkedTests','marker_before_restart_does_not_become_fresh','Marker before restart does not become fresh'))
CASES.append(case('test_p2_linked_entries','LinkedTests','second_child_for_same_parent_is_blocked_without_halt','Second child for same parent is blocked without halt'))
CASES.append(case('test_p2_workflow_activation','ActivationTests','prepare_does_not_change_original_state','Prepare does not change original state'))
CASES.append(case('test_p2_workflow_activation','ActivationTests','adoption_preserves_originals_and_selects_settled_generation','Adoption preserves originals and selects settled generation'))
CASES.append(case('test_p2_workflow_activation','ActivationTests','wrong_digest_cannot_change_policy','Wrong digest cannot change policy'))
CASES.append(case('test_p2_workflow_activation','ActivationTests','repeat_adoption_does_not_overwrite_generation','Repeat adoption does not overwrite generation'))
CASES.append(case('test_p2_workflow_activation','ActivationTests','crash_before_policy_publishing_leaves_old_runtime_selected','Crash before policy publishing leaves old runtime selected'))
CASES.append(case('test_p2_workflow_activation','ActivationTests','open_account_cannot_adopt','Open account cannot adopt'))
CASES.append(case('test_p2_workflow_activation','ActivationTests','policy_change_requires_new_review','Policy change requires new review'))
CASES.append(case('test_p2_linked_entries','LinkedTests','overlapping_full_lifecycle_restart_and_slot_reuse','Overlapping parent and hedge lifecycle, restart, duplicate and slot reuse'))
CASES.append(case('test_p2_workflow_activation','ActivationTests','failed_acceptance_cannot_publish_policy','Failed or stale acceptance prevents policy publication','GUARD'))

CASES.append(case('test_p2_entry_dependencies','DependencyTests','close_confirmed_before_new_entry','Close confirmed before new entry'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','rejected_close_blocks_new_entry_without_halting','Rejected close blocks new entry without halting'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','partial_close_does_not_allow_replacement','Partial close does not allow replacement'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','lost_close_response_never_opens_or_resends','Lost close response never opens or resends'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','unresolved_reference_blocks_replacement','Unresolved reference blocks replacement'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','plain_new_signal_still_overlaps','Plain new signal still overlaps'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','tp1_partial_exit_does_not_imply_close_all','Tp1 partial exit does not imply close all'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','restart_never_replays_old_close_or_entry','Restart never replays old close or entry'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','same_message_close_then_complete_entry','Same message close then complete entry'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','same_message_failed_close_never_opens','Same message failed close never opens'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','compound_without_management_permission_never_opens','Compound without management permission never opens'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','negated_close_prefix_cannot_leave_entry_executable','Negated close prefix cannot leave entry executable'))
CASES.append(case('test_p2_settings_migration','MigrationTests','settings_changed_history_and_halt_preserved','Settings changed history and halt preserved'))
CASES.append(case('test_p2_settings_migration','MigrationTests','repeat_is_idempotent','Repeat is idempotent'))
CASES.append(case('test_p2_settings_migration','MigrationTests','recovered_controller_uses_new_lots_and_old_history','Recovered controller uses new lots and old history'))
CASES.append(case('test_p2_settings_migration','MigrationTests','crash_blocks_start_and_rolls_back_then_retries','Crash blocks start and rolls back then retries'))
CASES.append(case('test_p2_settings_migration','MigrationTests','open_account_blocks_without_settings_change','Open account blocks without settings change'))
CASES.append(case('test_p2_settings_migration','MigrationTests','wrong_settings_request_is_rejected','Wrong settings request is rejected'))
CASES.append(case('test_p2_settings_migration','MigrationTests','acceptance_failure_preserves_files','Acceptance failure preserves files'))
CASES.append(case('test_p2_settings_migration','MigrationTests','rollback_does_not_overwrite_external_changes','Rollback does not overwrite external changes'))

CASES.append(case('test_p2_entry_dependencies','DependencyTests','already_closed_allocation_does_not_block_next_signal','Already closed allocation does not block next signal'))

CASES.append(case('test_p2_entry_dependencies','DependencyTests','backfilled_close_does_not_create_live_dependency','Backfilled close does not create live dependency'))
CASES.append(case('test_p2_entry_dependencies','DependencyTests','identical_edit_keeps_confirmed_close_valid','Identical edit keeps confirmed close valid'))

CASES.append(case('test_p2_entry_dependencies','DependencyTests','failed_replacement_does_not_poison_later_independent_entry','Failed replacement does not poison later independent entry'))

CASES.append(case('test_p2_first_signal','FirstSignalTests','first_signal_validates_then_executes_once_across_restart','First signal validates then executes once across restart'))
CASES.append(case('test_p2_first_signal','FirstSignalTests','failed_validation_sends_nothing_and_next_signal_can_execute','Failed validation sends nothing and next signal can execute'))
CASES.append(case('test_p2_first_signal','FirstSignalTests','rejected_row_is_not_retried_when_later_batch_row_passes','Rejected row is not retried when later batch row passes'))
CASES.append(case('test_p2_first_signal','FirstSignalTests','slow_validation_does_not_refresh_receipt','Slow validation does not refresh receipt'))
CASES.append(case('test_p2_first_signal','FirstSignalTests','price_change_after_validation_is_rechecked','Price change after validation is rechecked'))
CASES.append(case('test_p2_first_signal','FirstSignalTests','stop_after_validation_prevents_execution','Stop after validation prevents execution'))
CASES.append(case('test_p2_first_signal','FirstSignalTests','lost_ack_on_first_signal_halts_without_resend','Lost ack on first signal halts without resend'))
CASES.append(case('test_p2_first_signal','FirstSignalTests','backfill_and_conflicting_batch_cannot_certify_startup','Backfill and conflicting batch cannot certify startup'))
CASES.append(case('test_p2_first_signal','FirstSignalTests','crash_after_proof_does_not_replay_saved_signal_on_restart','Crash after proof does not replay saved signal on restart'))

for method in (
    'tp1_claim_and_explicit_stop_protect_both_open_allocations',
    'claim_alone_does_not_close_or_move_any_stop',
    'reply_to_older_details_amends_only_older_group',
    'unscoped_instruction_only_latest_open_group',
    'missing_reply_does_not_guess_surviving_group',
    'rejected_new_entry_does_not_redirect_stop',
    'duplicate_and_restart_never_resend_old_instruction',
    'changed_reply_source_never_falls_back',
    'rejected_compound_close_cannot_unlock_runner_stop',
):
    CASES.append(case('test_p2_explicit_entry_stop', 'ExplicitEntryStopTests', method,
                      method.replace('_', ' ').capitalize()))


for module, cls, methods in (
    ('test_p2_quote_retry','QuoteRetryTests',(
        'fresh_eligible_quote_moving_over_point_one_sends_both_without_retry',
        'four_proven_unsent_failures_recover_inside_original_deadline',
        'final_check_distance_failure_does_not_crash_or_send',
        'lost_ack_after_refresh_is_not_retried',
        'second_allocation_exhaustion_keeps_first_and_can_close_then_continue')),
    ('test_p2_context_entry','ContextEntryTests',(
        'unsent_full_signal_then_enter_again_close_and_next_signal',
        'reentry_while_original_open_targets_new_group_only',
        'unknown_reply_does_not_fall_back_to_latest')),
):
    for method in methods:
        CASES.append(case(module,cls,method,method.replace('_',' ').capitalize()))


def summarize(rows):
    expected={c['test'] for c in CASES}
    contracts={c['test']:(c['label'],c['kind']) for c in CASES}
    complete=(len(rows)==len(CASES) and {r['test'] for r in rows}==expected
              and all(r['outcome']=='PASS' and (r['label'],r['kind'])==contracts[r['test']] for r in rows))
    return dict(version=VERSION,status='OFFLINE_ACCEPTANCE_PASSED' if complete else 'OFFLINE_ACCEPTANCE_FAILED',
        checked=len(rows),passed=sum(r['outcome']=='PASS' for r in rows),
        unsupported_cases=sum(c['kind']=='UNSUPPORTED' for c in CASES),
        limitations=[dict(code=k,description=v) for k,v in LIMITS],
        operational_acceptance='PENDING',execution_eligible=False,actual_orders_sent=0)


def render(report):
    e=lambda value:escape(str(value))
    rows=[]
    for r in report.get('cases',[]):
        disposition=('UNSUPPORTED — guard verified' if r['kind']=='UNSUPPORTED' and r['outcome']=='PASS' else r['outcome'])
        trace=('<details><summary>Sequence steps</summary><pre>'+e(json.dumps(r['steps'],indent=2))+'</pre></details>') if r.get('steps') else ''
        rows.append('<tr><td>'+e(r['label'])+trace+'</td><td>'+e(r['kind'])+'</td><td>'+e(disposition)+'</td><td><code>'+e(r['test'])+'</code></td></tr>')
    return '''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>P2 workflow acceptance matrix</title><style>body{font:16px system-ui;margin:28px;background:#f5f7fa;color:#17364e}td,th{padding:12px;border-bottom:1px solid #ccc;text-align:left}table{border-collapse:collapse;background:white}code{overflow-wrap:anywhere}.note{padding:16px;background:#fff0ca}</style>
<h1>P2 workflow acceptance matrix</h1><p class="note">FAKE BROKER / INVENTED MESSAGES ONLY. No actual trading, account inspection, strategy-profit evidence or operational acceptance.</p>'''+(
        '<h2>'+e(report['status'])+'</h2><p>Generated: '+e(report.get('generated_at',''))+'</p><p>'+e(report.get('passed',0))+' / '+e(len(CASES))+' checks passed. Operational acceptance: PENDING.</p>'
        '<p>Source fingerprint: <code>'+e(report.get('source_digest','unavailable'))+'</code></p>'
        '<p>This is a saved run, not a live status page. Rerun the command after code changes. No configuration or approval is changed by this report.</p>'
        '<table><tr><th>Sequence / requirement</th><th>Type</th><th>Result</th><th>Executable test</th></tr>'+''.join(rows)+'</table>'
        '<h2>Remaining limits</h2><ul>'+''.join('<li><strong>'+e(k)+'</strong>: '+e(v)+'</li>' for k,v in LIMITS)+'</ul>'
        '<p>A passing rejection test does not implement the rejected behavior. Next: read-only broker reconciliation, then observed dynamic-demo acceptance under phases 2.1–2.2 after explicit start instruction.</p>'
        '<p>Failure code: '+e(report.get('failure_code','none'))+'. Skipped, missing, failed and unexpected-success tests cannot produce a passing report.</p>')
