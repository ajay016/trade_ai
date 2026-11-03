"""Bounded, broker-free bridge to the existing Telegram language interpreter.

Run only in the repository trading Python environment. Input/output use pipes;
there is no MT5, Telegram session, order sender or customer credential here.
"""
from datetime import datetime
import json
import sys


def evaluate(payload):
    from trading_app.p2.schemas import MessageObservation, MessageEventKind, CaptureMode
    from trading_app.p2.signals.workflow import WorkflowLedger, GRAMMAR_VERSION
    if payload['grammar'] not in ('', GRAMMAR_VERSION):
        raise ValueError('INTERPRETER_VERSION_CHANGED')
    row = payload['event']
    event = MessageObservation(
        transport='product_replay', chat_id=payload['chat_id'], message_id=row['message_id'],
        kind=MessageEventKind(row['kind'].upper()), capture_mode=CaptureMode.BACKFILL,
        observed_at=datetime.fromisoformat(row['received_at']),
        published_at=datetime.fromisoformat(row['published_at']),
        edited_at=datetime.fromisoformat(row['received_at']) if row['kind']=='edit' else None,
        reply_to_message_id=row['reply_to'], text=row['text'], delivery_context='HISTORY_RETRIEVAL')
    ledger = WorkflowLedger(payload['provider'], payload['chat_id'], payload['context'] or None)
    # Arrival order is the available-information order. Never pretend an imported
    # historical message was received at its publication time or is entry eligible.
    result = ledger.apply(event, event.observed_at)
    if result is None:
        result = {'resolution':'DUPLICATE_CONTENT','intent':{'status':'DUPLICATE','operations':[]},
                  'links':[], 'execution_eligible':False,'broker_targets':[],'broker_state':'NOT_SUPPLIED'}
    result['timing_evidence']='IMPORT_RECEIPT_ONLY_NOT_LIVE_TIMING'
    return {'scope':payload['scope'], 'grammar':GRAMMAR_VERSION, 'context':ledger.state,
            'result':result, 'orders_enabled':False}


def main():
    try:
        raw=sys.stdin.buffer.read(4*1024*1024+1)
        if len(raw)>4*1024*1024:raise ValueError('INTERPRETER_CONTEXT_LIMIT')
        result=evaluate(json.loads(raw))
        encoded=json.dumps(result,default=str).encode()
        if len(encoded)>8*1024*1024:raise ValueError('INTERPRETER_CONTEXT_LIMIT')
        sys.stdout.buffer.write(encoded)
    except Exception as exc:
        known={'INTERPRETER_VERSION_CHANGED','INTERPRETER_CONTEXT_LIMIT'}
        code=str(exc) if isinstance(exc,ValueError) and str(exc) in known else 'INTERPRETER_FAILED'
        sys.stdout.write(json.dumps({'error':code,'orders_enabled':False}))
        return 1
    return 0


if __name__=='__main__':raise SystemExit(main())
