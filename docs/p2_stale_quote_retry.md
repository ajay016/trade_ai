# Stale-quote recovery before entry submission

## What changed

A quote could be fresh when read, then exceed the approved age while the
controller resolved the parent trade, checked exposure, or previewed requests.
OPEN and EXTRA could therefore be rejected before any order was submitted.

The controller now reads a fresh snapshot after parent resolution and retries
read-only preflight work when it reports `P2_DEMO_STALE_QUOTE`. The engine also
retries stale reads before submitting either allocation. A confirmed first
allocation is preserved; only the unsent allocation can be retried.

Every retry rechecks the original message deadline. A continuously failing quote
read can no longer postpone that check until a read succeeds. There are at most
100 attempts per retry boundary, with 0.1-second pauses; the original deadline
normally ends retries sooner. Native read/check duration also consumes that
deadline. This is a bounded retry, not permission to use an old quote.

The provisional source entry bounds and protection envelope stay fixed during
refreshes. Existing sizing, stop policy, entry-distance, spread, margin, ownership
and group limits still apply. The existing approved stop-selection calculation
still runs when planning requests. No saved risk setting or approval changes.

The retry callback cannot submit orders or repeat a HOLD/close operation.
After submission starts, a generic error or missing acknowledgement is not proof
that no order was sent. Such cases still require reconciliation. Existing typed
native pre-send proof remains the only adapter exception allowing a send retry.

Decision diagnostics and the engine ledger retain retry stage, reason and
`native_send_attempted=false` evidence. Exhaustion or ineligibility records why
the unsent allocation was skipped.

## Tests and conclusions

The focused suite covers:

- OPEN, later details, overlapping EXTRA, its later details, numeric SL/TP
  changes, TP1 close plus SL-to-entry, TP2 close, then another entry.
- EXTRA after a skipped full signal, with a slow parent lookup.
- Quote aging during projection, native preview, initial reads and either leg.
- A stale second allocation expiring while the first stays manageable; the next
  eligible signal can still execute.
- Duplicate delivery, lost acknowledgements, stop requests, original deadlines,
  entry distance, spread/margin rejection and a stalled clock.

Final verification: **320 tests passed, zero failures/errors**, across 17
controller, native broker, linking, quote-retry, pending, risk, reservation and
management suites, including 16 new stale-preflight tests. A focused 77-test
boundary run also passed. Earlier runs exposed a duplicate-planning check and a
quote-age diagnostic regression during development; both were corrected before
the final full run. The private final log is
`data/p2/stale_verified_regression.log`.
These are automated tests of the actual controller/engine with fake broker and
Telegram boundaries and temporary ledgers. They are not real MT5 fills or proof
that every future failure is eliminated. No real/demo broker orders were sent.

## Files and plan

- `quote_guard.py`: bounded read-only retry and snapshot-age check.
- `provisional.py`: refresh after lineage work; retry the unsent OPEN/EXTRA preview.
- `engine.py`: retry preflight and unsent allocation checks; enforce deadlines
  before quote reads as well as afterward.
- `controller.py`: include preflight retry evidence in decision diagnostics.
- `tests/test_p2_stale_preflight.py`: full-sequence and failure regressions.

This is Phase 2.3e/f reliability and acceptance maintenance. Phase 2.1-2.2 actual
ten-trading-day acceptance remains separate. The Phase 3/4 ML experiment and
reserved holdout plan are unchanged. Next operational work is operator-controlled
recovery/restart and observation of fresh channel signals using this code.

## Run and verify

In VS Code, open the repository and select `venv/Scripts/python.exe` as the Python
interpreter. In a separate PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p "test_p2_stale_preflight.py" -v
python -m unittest discover -s tests -p "test_p2_quote_retry.py" -v
python -m unittest discover -s tests -p "test_p2_pending_sequences.py" -v
python -m trading_app.services.p2_demo_run status
```

The first three commands exercise recovery, native pre-send retry and pending
order sequences. Success is `OK` with no failures/errors. Status only reads the
saved controller state; an old heartbeat or `HALTED` is not ready to trade.
The tests do not stop/restart a running controller or use its ledgers. Restricted
environments may need permission for local asyncio sockets and a writable
temporary directory; these are test-host requirements, not broker failures.

**Implemented on disk; the existing controller was not stopped or restarted.**
An existing process does not load this fix automatically. It also does not replay
old rejected messages. Start, stop and recovery instructions remain in
[p2_project_start_commands.md](p2_project_start_commands.md). A saved halt requires
the documented read-only resume/reconciliation before a deliberate new start.
No recovery/start command was executed during this repair. `.env.example` and
both broker presets remain unchanged.

## Current saved runtime status

A read-only check during this repair found a separate saved
`P2_DEMO_ACCOUNT_MOVEMENTS_REQUIRE_RESUME` halt, orders disabled and a stale
heartbeat. This is not a successful running-state check. Account-movement
reconciliation, clearing the halt and starting trading were not performed.
