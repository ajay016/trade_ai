"""Presentation only: recorded decisions never become claims of current fills."""
import re
from operations.account_messages import MESSAGES

LABELS = {
    'LIMIT_CANCEL_NO_RESTING_ORDERS': 'No pending limit orders remain in the selected trade group',
    'P2_DEMO_PENDING_NOT_APPROVED': 'Pending-order management is disabled for this account',
    'P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED': 'New entry blocked. The prior group’s closure could not be verified.',
    'P2_MANAGEMENT_UNCONFIRMED': 'Broker confirmation is still required',
    'MORE_TARGETS_IN_WORKER_JOURNAL': 'Additional position results are recorded in the worker journal',
    'P2_DEMO_NO_UNFILLED_LINKED_PAIR': 'No matching pending limit order was found',
    'P2_PENDING_CANCEL_TARGET_AMBIGUOUS': 'Multiple pending groups match. Reply to the intended limit order.',
    'P2_PENDING_CANCEL_SOURCE_CHANGED': 'The original limit instruction changed',
    'NOT_SENT_QUOTE_STALE': 'The quote was stale at submission',
    'P2_MANAGEMENT_WAITING_QUOTE': 'Waiting for a fresh quote before the instruction expires',
    'P2_MANAGEMENT_WAITING_GRANT': 'Waiting for permission to submit the update',
    'NOT_SENT_EXPIRED': 'Instruction expired before submission',
    'queued': 'Waiting for processing', 'claimed': 'Processing', 'done': 'Processing recorded',
    'new': 'New message', 'edit': 'Edited message', 'delete': 'Deleted message', 'redact': 'Removed message',
    'running': 'Reported running', 'halted': 'Reported paused', 'failed': 'Reported failure',
    'stopped': 'Reported stopped', 'unknown': 'Current status unknown',
    'none': 'No operation', 'read': 'Account check', 'entry': 'Trade entry',
    'close': 'Close trade', 'modify': 'Update trade protection',
    'HEARTBEAT': 'Account status recorded', 'QUOTE_STALE': 'The latest price was too old',
    'BROKER_UNCONFIRMED': 'The broker result needs verification',
    'MANAGEMENT_EXPIRED': 'The trade-update instruction expired',
    'WORKER_EXCEPTION': 'The trading worker reported an error', 'RECOVERED': 'Recovery was recorded',
    'STOPPED': 'Processing stopped', 'FAILED': 'Processing failed', 'RUNNING': 'Reported running',
    'HALTED': 'Reported paused', 'WAITING_FOR_MT5': 'Waiting for the MT5 connection',
    'EXECUTION_PAUSED': 'Trade execution paused', 'status': 'Status report', 'halt': 'Saved pause',
    'recovery': 'Recovery check', 'diagnostic': 'Diagnostic event',
    'PROVISIONAL_OPEN_PAIR': 'Trade group recorded with temporary SL and targets',
    'P2_PROVISIONAL_PRECEDING_SL_NOT_CONFIRMED': 'New entry blocked. The stop-loss change was not confirmed for every open position in the original group.',
    'P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING': 'Could not identify one eligible open group for this linked entry.',
    'P2_WORKFLOW_ADDON_NOT_ENABLED': 'Additional entries are disabled for this account.',
    'OPEN_PAIR': 'Trade group recorded',
    'PROVISIONAL_DETAILS_UPDATED': 'Later signal details applied',
    'PROVISIONAL_DETAILS_PARTIAL_OR_BLOCKED': 'Later details were only partly applied or blocked',
    'MANAGEMENT_PROCESSED': 'Trade-management instruction processed',
    'MANAGEMENT_PARTIAL_OR_BLOCKED': 'Trade-management instruction partly applied or blocked',
    'MANAGEMENT_CONTEXT_ONLY': 'Context saved; no direct trade action',
    'NOT_PARSED_INITIAL_SIGNAL': 'No supported entry or trade update was identified',
    'PARTIAL_VOLUME_UNSPECIFIED': 'Partial close skipped because the amount to close was unspecified',
    'P2_ENTRY_RISK_REDUCTION_UNSPECIFIED': 'Extra entry skipped because the reduced risk was not defined',
    'P2_PROVISIONAL_SHARED_STOP_INVALID': 'Extra entry skipped because the shared stop was invalid or exceeded the risk limit',
    'NO_DECISION_RECORDED': 'No processing decision recorded',
    'UNSENT': 'Order was not sent',
    'PARTIAL_PAIR_FILLED': 'Only part of the trade group filled. Check the individual order results.',
    'P2_BINDING_NO_OWNED_ENTRY': 'This account has no recorded entry for the update',
    'DECISION_EVIDENCE_UNAVAILABLE': 'Processing evidence is unavailable',
    'SOURCE_REMOVED': 'Source message removed',
    'P2_STOP_EDIT_DUPLICATE': 'The stop price was unchanged. No second update was needed.',
    'P2_STOP_EDIT_INVALID': 'The stop edit could not be verified.',
    'P2_STOP_EDIT_STALE': 'The edited stop arrived too late.',
    'P2_STOP_EDIT_EXPIRED': 'The original stop instruction had expired.',
    'P2_STOP_EDIT_CONTEXT_CHANGED': 'The edit changed the original trade reference.',
    'P2_STOP_EDIT_OUT_OF_ORDER': 'The edit could not be placed after the last stop update.',
    'P2_STOP_EDIT_SCOPE_CHANGED': 'The edit changed more than the stop price.',
    'P2_STOP_EDIT_NO_CONFIRMED_SOURCE': 'The previous stop was not confirmed for the full group in this session.',
    'P2_STOP_EDIT_TARGET_CHANGED': 'The original positions or their protection changed. Check the current stops.',
    'PROVIDER_STOP_DISTANCE_EXCEEDED': 'The requested stop exceeded the pip limit stated in the message.',
    'EDIT_HAS_PRIOR_SNAPSHOT': 'Earlier version already recorded; edit not used for a new entry',
    'P2_PROVISIONAL_EDIT_HAS_PRIOR_SNAPSHOT': 'Earlier version already recorded; edit not used for a new entry',
    'P2_LINKED_ENTRY_CONTEXT_REVISED': 'The linked entry context changed',
    'EDIT_PREDATES_SESSION': 'Edit predates this trading session',
    'P2_PROVISIONAL_EDIT_PREDATES_SESSION': 'Edit predates this trading session',
    'P2_PROVISIONAL_PRE_SESSION': 'Early entry message predates this trading session',
    'P2_DEMO_PRE_SESSION_RECEIPT': 'Message predates this trading session',
    'P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED': 'The earlier entry call has no executed trade to update',
    'P2_MANAGEMENT_PRE_SESSION_OR_REVISED': 'Update predates this session or conflicts with a revised message',
    'P2_GROUP_MARGIN_LIMIT': 'Entry exceeds the available margin allowance',
    'P2_GROUP_GROSS_RISK_LIMIT': 'New entry blocked by the combined risk limit for open groups',
    'P2_DEMO_COMBINED_MARGIN_LIMIT': 'Combined entries exceed the available margin allowance',
    'OWNER_ENTRIES_STOPPED': 'New entries stopped by the owner',
    'PROVISIONAL_OWNER_ENTRIES_STOPPED': 'New entries stopped by the owner',
    'CORRECTED_ENTRY_OWNER_ENTRIES_STOPPED': 'New entries stopped by the owner',
    'CONTEXT_ENTRY_OWNER_ENTRIES_STOPPED': 'New entries stopped by the owner',
    'P2_ACCOUNT_EQUITY_NOT_POSITIVE': 'Account equity is zero or below; new trades cannot be opened',
    'P2_ACCOUNT_FREE_MARGIN_NEGATIVE': 'Available margin is below zero; new trades cannot be opened',
    'P2_MANAGEMENT_AGGREGATE_MARGIN_LIMIT': 'Update exceeds the combined margin allowance',
    'P2_PENDING_STOP_UNSUPPORTED': 'This signal requires a pending stop order, which this worker cannot place.',
    'TRADING_PERMISSION_EXPIRED': 'Skipped because trading permission had expired when the message arrived.',
    'P2_DEMO_STALE_SIGNAL': 'Signal was too old to execute',
    'PROVISIONAL_P2_DEMO_STALE_SIGNAL': 'Early entry signal was too old to execute',
    'P2_PROVISIONAL_STALE_MESSAGE': 'Early entry message was too old to execute',
    'NO_SUPPORTED_INSTRUCTION': 'No supported trading instruction was found',
    'MISSING_SIGNAL_ENVELOPE': 'Required entry details were missing',
    'EMPTY_TEXT': 'Message contained no text', 'INVALID_PRICE_GEOMETRY': 'Entry, SL and target prices were inconsistent',
    'FILLED': 'Fill recorded', 'PENDING': 'Pending order recorded', 'REJECTED': 'Rejected',
    'UNKNOWN': 'Result unconfirmed', 'CLOSED': 'Closure recorded', 'CANCELLED': 'Cancellation recorded',
    'ALREADY_PROTECTED': 'Required protection was already in place',
    'CONTEXT_OR_DEPENDENCY_ONLY': 'Context or prerequisite recorded; no direct broker action',
    'NO_OWNED_OPEN_ALLOCATION': 'No matching open bot trade was found',
    'UNRESOLVED_SOURCE_REFERENCE': 'Could not identify which signal this instruction refers to',
    'CONFIRMED': 'Broker action confirmed', 'P2_MANAGEMENT_EXPIRED': 'Trade-update instruction expired',
    'RETRY_PENDING': 'Waiting for another permitted attempt', 'ALREADY_CLOSED': 'The intended trades were already closed; no update was needed',
    'P2_MANAGEMENT_CHECK_REJECTED': 'MT5 rejected the trade-update check; no update was sent',
    'P2_MANAGEMENT_STOP_DISTANCE': 'The requested stop is too close to the current price',
    'P2_MANAGEMENT_FROZEN': 'MT5 temporarily prevents changes near this price',
    'ENTRY_STOP_CROSSED_CLOSE_CONFIRMED': 'Trade closed at market because price crossed the requested entry stop',
    'WAITING_CONFIRMED_TP1_CLOSE': 'Waiting for confirmed TP1 closure',
    'P2_DEMO_RESTART_CHECK_PASSED': 'Recovery check passed; starting is a separate step',
    'ACCOUNT_RECONCILED_START_SEPARATELY': 'Recovery check passed; starting is a separate step',
    'TERMINAL_PATH_MISSING': 'The reporting terminal could not be found',
    'COLLECTED': 'Report collection completed', 'SUCCESS': 'Completed',
    **MESSAGES,
}


def activity_label(value):
    leg = re.fullmatch(r'GROUP_([0-9]+)_TP([123])_(MOVE_SL_TO_ENTRY|AMEND_SL|AMEND_TP|CLOSE)_([A-Z0-9_]+)', value) if isinstance(value, str) else None
    if leg:
        action = {'MOVE_SL_TO_ENTRY': 'Move stop to entry', 'AMEND_SL': 'Change stop-loss',
                  'AMEND_TP': 'Change target', 'CLOSE': 'Close position'}[leg[3]]
        result = LABELS.get(leg[4], 'Result needs verification')
        return f'Signal {leg[1]} · TP{leg[2]} · {action} · {result}'
    # Never echo unknown exceptions, paths or raw internal codes to a customer.
    if isinstance(value, str) and value.startswith(('TP1_SL_', 'TP2_SL_', 'TP3_SL_')):
        leg, code = value.split('_SL_', 1)
        detail = {'CONFIRMED': 'stop-loss change confirmed',
                  'ALREADY_PROTECTED': 'requested stop-loss already in place',
                  'P2_MANAGEMENT_STOP_DISTANCE': 'stop-loss change blocked by broker distance rules',
                  'P2_MANAGEMENT_EXPIRED': 'stop-loss instruction expired',
                  'P2_MANAGEMENT_CHECK_REJECTED': 'broker rejected the stop-loss check'}.get(code, 'stop-loss change unconfirmed')
        return f'Original group · {leg} · {detail}'
    if isinstance(value,str) and value.startswith(('TP1_PROTECTION_','TP2_PROTECTION_','TP3_PROTECTION_')):
        leg,outcome=value.split('_PROTECTION_',1)
        detail={'CONFIRMED':'SL and TP confirmed by the broker',
                'P2_MANAGEMENT_EXPIRED':'instruction expired before the update was sent',
                'P2_MANAGEMENT_QUOTE_STALE':'latest quote was too old to send the update',
                'ALREADY_PROTECTED':'requested protection already in place',
                'ALREADY_CLOSED':'position already closed',
                'SUPERSEDED_CLOSED':'position closed before the update completed'}.get(outcome,'protection update unconfirmed')
        return f'{leg} position · {detail}'
    return LABELS.get(value, 'Unclassified recorded event; review is required') if isinstance(value, str) and value else 'Not recorded'


def activity_guidance(code):
    if isinstance(code,str) and code.endswith('OWNER_ENTRIES_STOPPED'):
        return 'The platform paused new orders. The owner can resume entries under Trading operations → Trade controls.'
    if code in ('P2_MANAGEMENT_CHECK_REJECTED','P2_MANAGEMENT_STOP_DISTANCE','P2_MANAGEMENT_FROZEN'):
        return 'This check did not send a trade update. Review the position’s current SL/TP and Signal history; do not assume the stop moved. Temporary failures can retry only while the instruction remains valid.'
    if code in ('P2_ACCOUNT_EQUITY_NOT_POSITIVE', 'P2_ACCOUNT_FREE_MARGIN_NEGATIVE'):
        return 'Check your balance, open positions and available margin with your broker. Recovery does not add funds or replay missed signals.'
    if code in ('HEARTBEAT', 'RECOVERED', 'STOPPED'):
        return 'This is a historical report. Check the account card for its current status.'
    if code in ('QUOTE_STALE', 'MANAGEMENT_EXPIRED', 'P2_MANAGEMENT_EXPIRED'):
        return 'Review Signal history for the recorded instruction and result. This event alone does not mean the controller stopped.'
    return 'Check the account card. If the activated account needs attention, use Resume trading and follow the result. An unresolved broker action must be verified before trading resumes.'
