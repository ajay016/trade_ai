"""Presentation only: recorded decisions never become claims of current fills."""
from operations.account_messages import MESSAGES

LABELS = {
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
    'PROVISIONAL_OPEN_PAIR': 'Entry pair recorded with temporary SL and targets',
    'OPEN_PAIR': 'Entry pair recorded',
    'PROVISIONAL_DETAILS_UPDATED': 'Later signal details applied',
    'PROVISIONAL_DETAILS_PARTIAL_OR_BLOCKED': 'Later details were only partly applied or blocked',
    'MANAGEMENT_PROCESSED': 'Trade-management instruction processed',
    'MANAGEMENT_PARTIAL_OR_BLOCKED': 'Trade-management instruction partly applied or blocked',
    'MANAGEMENT_CONTEXT_ONLY': 'Context saved; no direct trade action',
    'NOT_PARSED_INITIAL_SIGNAL': 'Message was not recognized as a supported entry',
    'NO_DECISION_RECORDED': 'No processing decision recorded',
    'DECISION_EVIDENCE_UNAVAILABLE': 'Processing evidence is unavailable',
    'SOURCE_REMOVED': 'Source message removed',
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
    'P2_DEMO_COMBINED_MARGIN_LIMIT': 'Combined entries exceed the available margin allowance',
    'P2_ACCOUNT_EQUITY_NOT_POSITIVE': 'Account equity is zero or below; new trades cannot be opened',
    'P2_ACCOUNT_FREE_MARGIN_NEGATIVE': 'Available margin is below zero; new trades cannot be opened',
    'P2_MANAGEMENT_AGGREGATE_MARGIN_LIMIT': 'Update exceeds the combined margin allowance',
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
    # Never echo unknown exceptions, paths or raw internal codes to a customer.
    return LABELS.get(value, 'Unclassified recorded event; review is required') if isinstance(value, str) and value else 'Not recorded'


def activity_guidance(code):
    if code in ('P2_MANAGEMENT_CHECK_REJECTED','P2_MANAGEMENT_STOP_DISTANCE','P2_MANAGEMENT_FROZEN'):
        return 'This check did not send a trade update. Review the position’s current SL/TP and Signal history; do not assume the stop moved. Temporary failures can retry only while the instruction remains valid.'
    if code in ('P2_ACCOUNT_EQUITY_NOT_POSITIVE', 'P2_ACCOUNT_FREE_MARGIN_NEGATIVE'):
        return 'Check your balance, open positions and available margin with your broker. Recovery does not add funds or replay missed signals.'
    if code in ('HEARTBEAT', 'RECOVERED', 'STOPPED'):
        return 'This is a historical report. Check the account card for its current status.'
    if code in ('QUOTE_STALE', 'MANAGEMENT_EXPIRED', 'P2_MANAGEMENT_EXPIRED'):
        return 'Review Signal history for the recorded instruction and result. This event alone does not mean the controller stopped.'
    return 'Check the account card. If the activated account needs attention, use Resume trading and follow the result. An unresolved broker action must be verified before trading resumes.'
