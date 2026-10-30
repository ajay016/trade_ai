# SL/TP expiry and stale-quote repair — October 30, 2026

**Implemented and tested on disk. Not activated by restarting the real controller.**

The adapter previously persisted an `ATTEMPTED` management intent, then checked
the deadline and quote age before calling MT5. A failure in that gap wrote the
global stop marker even though `order_send` had not been called. Later signals
were collected but could not execute. The old error also used one code for both
deadline expiry and stale quotes.

## What changed

- Expiry and quote staleness now have separate reasons:
  `P2_MANAGEMENT_EXPIRED` and `P2_MANAGEMENT_QUOTE_STALE`.
- When this invocation proves it never called MT5, it saves
  `NOT_SENT_EXPIRED` or `NOT_SENT_QUOTE_STALE`, records the failed check, and
  corrects the send count. It does not create a global stop.
- Stale quotes get at most three preparation attempts per dispatch, using fresh
  snapshots and the original deadline. Existing ownership, SL/TP, risk, margin,
  authorization and broker checks run again. Expired channel instructions are
  not revived or given extra time.
- Later-details batches keep a result for each allocation. One known-unsent
  timing failure does not prevent checking the other allocation. Confirmed
  partial updates stay confirmed, and the details-to-trade alias remains usable
  by later close/SL/TP instructions.
- Automatic runner protection can try again on a later monitor after a proven
  unsent check. This is the existing TP1-close protection duty, not a replay of
  an expired channel instruction. Newer instructions still supersede old work.
- Once a send actually begins, lost responses and unknown effects still require
  reconciliation. A missing response alone never proves that nothing was sent.
  Failure to persist the no-send proof also keeps execution blocked.

Lot sizes, equity sizing, stop policy, three-group limit, quote-age limit,
message deadlines, approvals and other risk settings were not changed.
No production ledger was edited, no real orders were sent, and the real
controller was not stopped, resumed or restarted by this task.

## Verification

**184 distinct tests passed:** 182 affected regressions plus a final 21-test
focused run, with 19 overlapping tests and two additional SELL stream tests.
Do not add these runs together as 203 different tests.

The tests use the real controller receive loop, supervisor, parsers, journal,
linking and native adapter with fake Telegram/MT5 boundaries. They cover:

| Case | Verified result |
|---|---|
| Deadline expires after durable intent, before send | Zero sends; durable unsent result; no global pause |
| Quote becomes stale during order check or intent persistence | Fresh preparation; at most one successful send per allocation |
| Repeated stale quotes | Bounded attempts; no deadline extension; later instructions work |
| First allocation succeeds, second expires | Partial success preserved; later signals still execute |
| First allocation fails unsent, second remains eligible | Second allocation can update independently |
| Both allocations expire | Both results recorded; later details aliases still target correctly |
| BUY and SELL sequences | OPEN, details, overlapping EXTRA, TP/SL changes, TP1 close, runner entry stop, TP2 close, next OPEN |
| Lost acknowledgement or same-named error after send | No blind resend; uncertain intent stays protected |
| No-send proof cannot be saved | Execution stays blocked rather than assuming safety |
| Position changed or newer instruction arrived | No stale retargeting or overwrite |

The first sandbox attempt could not create temporary fixture journals. The
tests were rerun outside that sandbox with fake brokers. Initial new stream
assertions incorrectly assumed JSON dictionary order matched allocation order;
they were corrected to check allocation identity, then passed.

Local evidence: `data/p2/reports/management_unsent_20261030/` contains
`regression.json`, `regression.log`, `focused.json`, `focused.log`,
`verified.json` and `controller_after.json`. These remain outside Git.

## Run the tests

In VS Code open the repository and select `venv/Scripts/python.exe` through
**Python: Select Interpreter**. From a PowerShell terminal at the project root:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_management_unsent*.py" -v
```

This runs all 21 new tests with fake MT5, including nine full-controller streams.
Success is `Ran 21 tests` followed by `OK`; it does not start demo trading.

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_management_retry.py -v
```

This checks the existing 13 broker-rejection, cooldown and lost-response cases.

## Current deployment and next step

The final read-only check reported `STOPPED`, with the old expiry error saved.
Its last heartbeat was **18:57:25 Dhaka, October 30**. This task did not stop it.
The settings digest matched the investigation's initial snapshot. The displayed
positions and balance were from an older reconciliation; no current MT5 account
inventory is claimed.

An old `ATTEMPTED` record is not automatically relabelled as unsent: it predates
the new durable proof. After authorization, inspect/reconcile that saved incident
before restarting. Never delete the halt or ledger files. A successful `resume`
must return `P2_DEMO_RESTART_CHECK_PASSED`; if it does not, inspect the reported
cause rather than starting another controller. Exact operator commands are in
[p2_project_start_commands.md](p2_project_start_commands.md).

This is a Phase 2 execution/recovery repair, primarily 2.3c and 2.3f. It does not
close the separate remaining message-interpretation cases or the Phase 2.1–2.2
operational acceptance requirement. Real-broker observation after an authorized
restart remains necessary. ML work remains with the other chat.
