# Owned-allocation workflow binding — 3 October 2026

## Result and scope

Implemented the next planned Phase 2.3b library: connect interpreted channel ideas
to owned broker allocations and freeze each instruction's targets. The module
has a read-only adapter for the existing controller/NativeBroker interfaces;
the controller does not call it yet. No connection, trading start/stop, real order,
account inspection, ML fit, size/risk/approval or environment change was performed.
Both ICMarkets and commented Exness blocks remain intact. P1 work is preserved.

This prevents a future management executor from closing the wrong allocation,
selecting a manual position, or adding a new trade to an old basket after restart.
It does not by itself fix the running controller's expanded-message coverage.

## Changed files and functions

- `src/trading_app/p2/demo/workflow_binding.py`:
  - `capture(controller, workflow)` reads existing source rows, engine requests,
    durable broker attempts, native fill evidence and positions. It verifies
    account/settings identity, source ownership and exact position contract.
    Missing fill time is rejected, not replaced with a guessed receipt time.
    Before/after position and ledger checks reject changing snapshots. Manual
    positions are not admitted merely because their symbol or direction matches.
  - `bind(...)` selects only open owned allocations from the interpreter's source
    references. TP1 selects allocation 1, TP2 selects 2, OPEN selects remaining
    allocations. Replies never fall back to a different trade. Unknown fills and
    ambiguous source references block the affected operation. Closed allocations
    are excluded. Later-opened positions, historical/edited messages, expired
    instructions and stale snapshots cannot become fresh binding proposals.
  - `freeze(...)` atomically saves targets, stable per-allocation action keys and
    the original deadline under account/settings/provider/channel binding. Repeat
    delivery/restart reuses the original membership. Changed instructions and
    invalidated/removed source ideas cannot reuse the saved plan.
- `src/trading_app/p2/signals/workflow.py`: records the actual edit timestamp so
  the binding gate can distinguish a revised NEW observation from an original.
- `src/trading_app/services/p2_workflow_binding_selftest.py`: six invented examples
  and a local HTML/JSON report. No MT5 or Telegram connection. Temporary binding
  state is isolated from the real execution ledgers.
- `tests/test_p2_workflow_binding.py`: broker-shaped fixtures exercise the real
  capture adapter as well as selection, persistence and rejection paths. The
  fixture creates fake positions; every test checks that binding adds no sends.

`BOUND_FOR_PREFLIGHT` means a target has been selected, NOT permission to execute.
Every result retains `execution_eligible=false`. Saved snapshots are not execution
authorization: the next executor must recheck identity, ownership, current
position volume/protection, deadline, price geometry and risk before each send.
A repeated frozen result may be expired; its original deadline is never extended.

TP1-close/runner-entry-stop dependency is preserved but not executed here.
Conditional continuations and corrections are retained as dependency-only plans,
not automatically submitted. Hedge/add-on requests do not open extra exposure.
Unscoped instructions remain ambiguous when multiple channel ideas are possible,
even when only one was actually traded; a skipped newer idea cannot silently be
interpreted as a command about the older owned trade.

## Validation actually completed

- 21 new binding tests passed, including exact TP selection, whole trade, manual
  exclusion, closed TP1, partial volume, side separation, bad reply, skipped newer
  idea, history/edits, expiry, snapshot mutation, unavailable exposure, duplicate
  ownership, changed account binding, restart, duplicate delivery, revised intent,
  removed source, unknown fill time, late position and runner dependency cases.
- 25 existing workflow and 26 existing management-execution tests passed:
  **72 automated tests total** in this turn. Initial fixtures lacked broker deal
  timestamps and a duplicate test changed publication time; fixtures were corrected
  without weakening the time checks.
- Self-test report: **6 passed, 0 failed, 0 orders**. Its examples are invented,
  not today's account trades or historical P/L.
- Re-ran saved 227-message Oct1–2 replay: **227 expectations matched**. These
  include explicit unresolved cases; no claim of 100% future-language accuracy.
  That historical input has no corresponding point-in-time account snapshots,
  so it was NOT assigned invented broker positions or called execution-tested.

## Run and inspect

Open the repository in VS Code and select `venv\Scripts\python.exe`. No installation
or `.env` edits required. These validation commands were ALREADY RUN successfully;
you do not need to repeat them. They can run without stopping an existing controller.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_workflow_binding_selftest
Start-Process ".\data\p2\reports\workflow_binding\index.html"

foreach ($testFile in @('test_p2_workflow_binding.py','test_p2_workflow.py','test_p2_management_execution.py')) {
    python -m unittest discover -s tests -p $testFile
    if ($LASTEXITCODE -ne 0) { throw "Test failed: $testFile" }
}

# Optional: rebuild the prior retained-message report, also already run.
python -m trading_app.services.p2_workflow_replay --input data/p2/reports/message_review_20261002.json --expectations data/p2/reports/workflow_expected_20261002.json
```

Self-test success prints SYNTHETIC_ONLY_NOT_ACCOUNT_RESULTS, passed 6, failed 0,
orders_sent 0. Unit test groups report OK. A binding error such as STALE_SNAPSHOT,
POSITION_CHANGED, FILL_TIME_UNKNOWN or SOURCE_CHANGED means evidence is unusable;
it must be refreshed/reconciled rather than deleting ledgers or ignoring the error.
The self-test never opens a terminal connection to repair an error automatically.

Existing demo operation remains in `docs/p2_demo_operator_guide.md`. These commands
were NOT run in this implementation; start only if you intend to run the existing
approved, narrower policy, and never start two controllers:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In another activated terminal:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
```

Starting this command does not enable the new binding library. Stop/Ctrl+C does
not close broker positions or cancel pending orders. No current running/account
state is claimed by this offline implementation. Existing account report command:

```powershell
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

## Phase accounting and next step

| Phase/subphase | Status |
|---|---|
| 1.1–1.2 pending support | Existing implementation preserved |
| 2.3a interpretation | Reviewed deterministic extension implemented; unseen wording not proven |
| 2.3b ownership/context | Binding adapter, selector and frozen-target persistence implemented and fake-tested this turn; controller wiring/real observation pending |
| 2.3c/d execution/recovery | NEXT: wire expanded interpretation and binding into guarded close/amend processing, preserve per-target outcomes, reconcile uncertain results |
| 2.3e hedge/add-on groups and aggregate risk | Pending; limits unchanged |
| 2.3f full sequence/fault acceptance | Partial unit coverage exists; integrated execution acceptance pending |
| 2.1–2.2 monitoring/reporting | Existing tools; expanded-workflow operational acceptance pending |
| 3.1–3.2 causal dataset/preparation | Existing broker-only work preserved |
| 4.1–4.2 bounded ML evaluation | Pending after operational repair; two families/max 12 fits retained |
| 5.1–5.2 ML shadow; 6.1–6.2 optional ML demo | Pending/conditional |
| 7.1–7.2 hosting; 8.1–8.3 multi-user; 9.1–9.2 live release | Pending; no real-money authorization |

This was the named 2.3b step, not an added phase. The next implementation is the
existing 2.3c/d integration: send applicable closes/amendments through the guarded
native boundary, wait for confirmed TP1 closure before runner protection, record
partial basket results, and reconcile on restart without duplicate sends. Test
those paths using fake broker effects before any owner-authorized operation.
Predictive ML remains later; it does not decide whether to obey an explicit,
applicable channel close instruction. P1's saved next step is unchanged.
