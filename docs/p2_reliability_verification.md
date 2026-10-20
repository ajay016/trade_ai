# P2 execution reliability verification — October 20, 2026

This is Phase 2.3f regression hardening, requested before relying on the
ten-day demo observation. It does not introduce another trading strategy or
change any approved setting. It does not replace Phase 2.1–2.2 operational
acceptance or establish zero-crash reliability.

## Executed result

**1,512 distinct P2 tests passed, with zero unresolved or missing tests.**
This count was checked against fresh unittest discovery, combining completed
tests from the bounded initial run, the resumed remainder and targeted reruns.
It is not a claim that one uninterrupted suite invocation passed.

The five new sequence tests passed, including ten repeated cycles with 40
simulated allocations. No production execution defect was demonstrated by this
run. One stale version assertion was fixed; all nine acceptance-report tests
then passed. One diagnostic-location assertion failed because the test runner
put temporary fixtures beneath the production-shaped `data/p2` ancestor.
Moving temporary fixtures outside that ancestor resolved it: all 51 recorder
tests passed. The logging implementation was not weakened.

The first sandbox attempt stalled on an asynchronous collection test and was
stopped. The outside-sandbox run reached its overall 180-second test-runner
deadline; the remainder used a per-test timeout and skipped previously passed
cases. Neither interruption was a production controller crash. There are no
unrun cases hidden by the final count.

Local evidence: `data/p2/reliability_verified_summary.json` and the five logs
named within it. Fault-injection runs also emitted content-free diagnostics
under `data/p2/logs` because of the initial temporary-folder placement; those
test-time errors must not be read as real order incidents. No existing logs were
deleted. Future test runs should use the normal system temporary directory or
`data/reliability_test_temp`, never nest generic fixtures beneath `data/p2`.

Verified the saved demo settings SHA-256 remained unchanged. No production
controller start/stop/resume, account connection, order or risk migration ran.

## Added tests

`tests/test_p2_reliability_sequences.py` runs the actual controller, parsing,
workflow, journals and native-broker adapter against invented broker API responses.
The production MT5 and Telegram clients are not connected.

| Sequence | Assertions |
|---|---|
| Ten successive two-group cycles | 40 allocations; short OPEN, later details, SL cap, EXTRA, targeted SL amendment, early TP1 close, runner protection, TP2 close, child close, controller recreation, duplicate delivery, then next cycle |
| Temporary history failure immediately after first fill | Both allocations eventually confirmed without resending the first; closes succeed; later entry accepted |
| Order-ticket history API unavailable | Exact-order time-window fallback confirms fills; management and later entry succeed |
| Account information unavailable with positions open | Monitoring pauses without an execution halt; recovered identity permits management and later entry |
| Second fill succeeds but response is lost | Protected positions remain; durable halt survives recreation; neither duplicate nor EXTRA instruction resends an order |

These sequences use the approved equity-tier and SL20/skip30 policy in temporary
fixtures. They exercise persistence and ownership rather than only matching
message text. The ten cycles simulate repeated operation, not ten market days.
Simulated close profits are invented and are not performance evidence.

The existing broader regression suites also cover first-signal inline validation,
concurrent groups and hedges, close-before-entry, ambiguous links, updated messages,
partial fills, pending expiry rounding, pending fill/cancel races, account changes,
missing history, failed modifications, durable stop, disk faults, locked display
files, Ctrl+C, watchdog cleanup, diagnostics and restart deduplication.

## Interpretation

A normal confirmed fill should not terminate the controller. A transient monitor
outage has a tested pause/recovery path. A transient confirmation failure can
recover within the existing bounded lookup attempts.

An order that may have filled but cannot be confirmed is different. The system
deliberately stops further submissions instead of blindly sending it again.
Persistent disk failures, changed account identity and unresolved ownership also
cannot be treated as successful recovery. These stops must be visible and
reconciled; making every error disappear would not make execution reliable.

Passing these tests supports the stated scenarios. It cannot guarantee future
broker behavior, network availability, filesystem health, every channel wording
or operation of a stale process that has not loaded current code. Actual demo
observation remains necessary.

## Running the checks

Open the repository in VS Code and select `venv\Scripts\python.exe` using
**Python: Select Interpreter**. In the terminal:

```powershell
.\venv\Scripts\Activate.ps1

# New mixed lifecycle/fault sequences; expect five tests and OK.
python -m unittest discover -s tests -p test_p2_reliability_sequences.py -v

# Entire P2 regression suite; expect OK. It can take several minutes.
python -m unittest discover -s tests -p "test_p2*.py" -v

# Read controller status separately; this does not start it.
python -m trading_app.services.p2_demo_run status
```

Do not rerun tests merely because this document exists: completed results are
recorded below. A test failure is not permission to delete a production ledger,
clear a halt, restart trading or change risk settings.

Start/stop/recovery instructions remain in
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). No demo controller command
was run for this verification. No `.env` change is required.

## Implementation scope and next work

Only the new regression test file and one stale acceptance-report version
assertion were changed in code. The latter expected version 5 despite the
existing version 10 report. It was corrected to the current version and retested.
No production execution behavior was changed or claimed fixed by this task.

Phase 2.3f receives additional regression evidence; Phase 2.1–2.2 still needs
the actual observation record and acceptance decision. The next planned research
implementation remains Phase 3.2's tied-quote ordering and outcome-ambiguity study.
These tests do not activate an ML model.
