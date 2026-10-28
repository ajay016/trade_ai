# Rejected SL/TP retry repair — October 29, 2026

## Cause established from local evidence

At 00:00:03 Dhaka on October 29, automatic TP1-to-runner protection requested
SL at the runner's actual fill (4041.861), retaining TP 4060. MT5 returned 10011
(request processing error). The adapter polled for confirmation but had no retry
path for an unchanged position after rejection. It persisted a stop and the
controller halted at 00:00:06.971. The hedge message at 00:04:45 arrived afterward.
This explains the missed hedge's timing; it does not establish that every wording
in that hedge sequence is supported by the parser.

Private evidence remains local under data/p2/reports/hedge_audit_20261029.json
and hedge_history_20261029.json. No account identifiers or raw channel export
are included in this document. Official return-code definitions:
https://www.mql5.com/en/docs/constants/errorswarnings/enum_trade_return_codes

## Implemented behavior

- Persist the exact position identity, volume, entry and existing SL/TP before submission.
- Confirm the requested effect first. Already-applied or closed positions are not resent.
- Permit SLTP retries only for explicit rejection codes 10004, 10011, 10016,
  10020, 10021, 10024 and 10029 AND independently verified unchanged owned position.
- Re-run authorization, ownership, fresh quote, broker stop/freeze, native order_check
  and existing risk checks before each retry. Keep the same intended SL/TP.
- Make at most three submissions per dispatch. Persist RETRY_PENDING with exponential
  backoff (1, 2, 4, 8, 16, then 30 seconds) if the known rejection persists.
  A future heartbeat can retry automatic runner protection without halting entry processing.
- Channel SL/TP retries retain the original instruction deadline and same-session/source
  validation. An expired or invalidated instruction cannot be revived by journal refresh.
- Newer management actions supersede old deferred retries. Duplicate receipts cannot
  produce duplicate modifications. Retry records retain original ordering and send counts.

The broker must still accept a modification: RETRY_PENDING is not confirmation that
SL has moved. During retries the last broker-confirmed protection remains in effect.
Timeouts, lost responses, unknown evidence, changed ownership/protection and uncertain
closes are not blindly retried. Close and entry submission policies are unchanged.
Legacy ATTEMPTED records without unchanged-position proof are not converted into retry
permission. Existing saved halts still require read-only reconciliation.

## Validation result

Validation: **145 automated tests passed, 0 failures, 0 errors** in the final
fake-broker regression run (88.884 seconds). Coverage: rejected SLTP and pending
runner continuation, complete consecutive/overlapping controller sequences,
management precision, channel workflow, entry-conditional exits, broker recovery,
acceptance sequences, recovery inspection and owned-open recovery. The fault-injection
fixture was corrected to reject runner protection after initial details succeeded;
the final combined run passed. Tests did not connect to MT5 or send real orders.
Private log: `data/p2/management_retry_final.log`. Sandbox-only preliminary runs
hit temp-directory permissions / Windows asyncio socket restrictions; the final
suite ran outside that sandbox with fake external boundaries.

## Test locally (no MT5 required)

Open the repository in VS Code; select venv/Scripts/python.exe. In its PowerShell terminal:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_management_retry.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_controller_stream.py -v
```

The first command checks rejection/retry, duplicate suppression, lost acknowledgements,
changed/closed positions, late confirmation, expiry and newer-instruction priority.
The second exercises the real controller/supervisor using fake Telegram and native
broker boundaries: consecutive/overlapping entries, details, amendments, closes,
pending runner recovery and subsequent entries. Expected result: OK, no failures/errors.

See [start/stop/recovery commands](p2_project_start_commands.md) for operation.
No extra retry command or configuration is required. A running process needs an
owner-controlled restart to load code; this implementation did not restart it,
clear its saved halt, send orders, change risk settings or edit .env.example.

## Status and remaining work

Phase 2.3e/f reliability maintenance. This repairs the rejected-modification path;
it is not completion of ten trading days or evidence that all controller faults are fixed.
Provisional later-details amendments receive bounded immediate retries, but this patch
does not add a background rescheduler for their separate detail-batch journal.
Exact hedge/re-entry language gaps and other previously recorded message-linking issues
remain separate. Unknown native/history outcomes still require reconciliation.
ML remains owned by the other chat.
