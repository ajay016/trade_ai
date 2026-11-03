# Account message inbox — Local PC8.6c.3a

This implements the message-delivery foundation of the planned multi-account
Telegram adapter. It does not yet subscribe to Telegram, interpret messages or
call a broker. All delivery states are explicitly named `replay_*`.

## What is implemented

- A stream preserves arrival order separately from provider publication time.
- Explicit account routes receive future arrivals, without replaying earlier
  entry calls when a new account joins.
- A stable event UUID makes retrying an import idempotent. Reusing that UUID
  with changed content is rejected. Future Telegram ingestion must derive and
  persist stable event identifiers; random IDs on every retry are incorrect.
- Original text, reply IDs, edits and deletion events are retained separately.
  A deleted Telegram message does not erase its original linking evidence.
- Each account has separate delivery/receipt state. An expired replay claim can
  be retried with a new token; the old worker cannot acknowledge it afterward.
  Later details or closes cannot overtake a busy earlier event in that stream.
- Billing expiry does not remove management messages from transport. The future
  execution adapter must apply current entitlement and risk checks before entries.
- Every route change records its owner actor, enabled state and time.

No route or message is imported into the actual product database automatically.
This page is for explicit local rehearsal. Existing Telegram sessions, demo
controller, ledgers, account limits and risk settings remain unchanged.

## Screen

Start Django and sign in as owner. Open **Controllers → Message delivery
rehearsal**, or http://localhost:8000/controllers/message-inbox/.

1. Name a stream (for example `local-replay`) and select a demo account.
2. Save its route. Repeat for another account to test fan-out.
3. Upload a private JSON sequence to that stream.
4. Use **Record next replay receipt** for each account independently.
5. Inspect delivery state, arrival number, message/reply IDs and attempts.

The screen shows the latest100 deliveries and up to300 account routes; this is
not a production-wide search interface. Customers cannot access the page.

## Commands

Open the repository in VS Code and select `web/.venv/Scripts/python.exe`.
Run from the repository root; ACCOUNT_UUID means the product account identifier.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
.\web\.venv\Scripts\python.exe web/manage.py product_signal_inbox route --owner platformowner --stream local-replay --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_signal_inbox import --owner platformowner --stream local-replay --file 'data\product_platform\private-replay.json'
.\web\.venv\Scripts\python.exe web/manage.py product_signal_inbox replay --owner platformowner --stream local-replay --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_signal_inbox status --owner platformowner --stream local-replay
.\web\.venv\Scripts\python.exe web/manage.py product_signal_inbox route --owner platformowner --stream local-replay --account ACCOUNT_UUID --disable
```

Disabling a route stops future delivery and retains its queued evidence. It does
not stop workers or close trades. Every command is bounded; there is no new
background task or process to start/stop for this replay feature.

Example private file (replace event keys for genuinely different events):

```json
[
  {"event_key":"787c7edf-9828-40f7-bc36-c309d002c66a","message_id":1,"kind":"new","reply_to":null,"text":"OPEN GOLD SELLS","published_at":"2026-11-03T10:00:00+00:00"},
  {"event_key":"ba24699b-0971-48fb-a246-ddb218ae5a3c","message_id":2,"kind":"new","reply_to":1,"text":"Close TP1 and move SL to entry","published_at":"2026-11-03T10:01:00+00:00"}
]
```

Keep real channel text in ignored private files, not Git. Each import is limited
to200 envelopes/2MB and is atomic: a rejected envelope rolls back that batch.
`REPLAY_BATCH_RECORDED` means stored, `REPLAY_RECEIPT_RECORDED` means delivered,
and `NO_REPLAY_DUE_OR_BUSY` means an empty/busy queue. None means an order occurred.

## Tests and next step

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_signal_inbox portal.test_browser.TemplateBrowserTests.test_message_replay_routing_import_receipt_and_customer_denial
```

Eleven focused tests passed, including browser navigation at390/768/1440px,
concurrent duplicate ingestion and claims,300 simulated account deliveries,
crash recovery, wrong-account acknowledgement, edits/deletes, and consecutive
OPEN → EXTRA → details → TP1 close/SL-to-entry → numeric SL → TP2 close envelopes.
This verifies transport preservation, not language interpretation or executions.

Next8.6c.3b is account-specific interpretation/execution with private ledgers,
submission/reconciliation records, fresh8.4f checks and existing risk rules.
8.6c.3c requires actual multi-account demo acceptance, alongside fresh managed
terminal login acceptance. Neither stage is certified by inbox replay tests.

Final verification:362 full product tests passed225.833seconds.16 focused tests passed after final malformed-input and reporting-status fixes; browser journey passed again after checkbox layout review. Migration0006 applied after a50-table restore-verified backup. No real stream routes/messages were seeded.

## Account interpretation continuation

The same screen now includes a broker-free interpreter bridge with private account
context, checkpoints, results, bounded retry and fair ticks. See
[product_account_interpretation.md](product_account_interpretation.md).
The earlier receipt-only replay action is unchanged; interpreting a message does
not make it execution-eligible.
