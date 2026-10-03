# Contextual management execution — 3 October 2026

## Outcome

Phase 2.3c/d direct-management integration is implemented. The controller now uses
the expanded interpreter, owned-allocation binding and frozen targets for supported
close/SL/TP instructions when the existing signed management policy is enabled.
The NativeBroker remains the only sender; every action still passes existing
approval, account, ownership, deadline, quote, geometry and risk checks.

No controller was started/stopped, MT5 connected, or actual order sent this turn.
The market-closed implementation was verified with fake broker responses. This is
not observed operational acceptance or a new profitability result. No model was
trained. `.env`, both broker example blocks, sizing, approvals and limits are unchanged.

Supported now through the controller: reviewed close wording with annotations,
TP1/TP2-specific closes, whole-trade and side/basket operations on owned positions,
SL/TP amendments, entry stops, compound TP1-close/runner protection, and numeric SL
corrections that unambiguously reference a prior SL instruction. Corrections take
effect at the new receipt, never by rewriting the earlier action. A stop widening
beyond the approved original risk remains blocked. Source claims alone cannot
prove a TP1 fill or authorize runner protection.

Conditional future-price continuations remain `MANAGEMENT_CONTEXT_ONLY`; no price
watcher or delayed conditional close is activated. Missing/ambiguous targets remain
blocked. Hedge/add-on entries are not enabled: explicit hedge context is now blocked
with `P2_WORKFLOW_HEDGE_NOT_ENABLED` rather than entering the opposite-replacement
path and potentially closing the trade the channel intended to retain.

## Important code changes

- `p2/demo/workflow_execution.py`: `context()` reconstructs only retained source
  context available by the instruction, never submits historical commands.
  `qualify_unscoped()` permits a unique owned latest idea but does not select an
  older trade when a newer channel signal was skipped. `process()` persists the
  frozen plan before actions, checks exact request identity, submits per allocation,
  and records partial outcomes. Conflicting actions targeting the same allocation
  are rejected before any send. `first_closed()` requires verified TP1 closure by
  TP or a confirmed bot close. `reconcile_events()` updates outcomes from native
  evidence without sending orders.
- `p2/demo/controller.py`: routes expanded management through that pipeline;
  context-only messages receive explicit decisions. Status includes
  `management_workflow_version: CONTEXT_MANAGEMENT_1` when management is enabled.
  Existing pre-session, revision, freshness, pause and halt behaviour remains.
- `p2/demo/management_execution.py`: native preflight verifies the frozen position
  ID, ticket, volume and actual entry; reconciliation updates workflow events.
  Existing `protect_runner()` remains responsible for retrying an entry-stop
  preflight when price/freeze constraints clear, without repeating the TP1 close.
- `p2/demo/workflow_binding.py`: excludes verified closed allocations before
  requiring old source context. Cached verified closures avoid repeated history
  queries; missing expired messages for a settled trade cannot block unrelated
  current management. Active uncertain ownership still blocks.
- `p2/demo/management_audit.py` and `services/p2_management_audit.py`: join expanded
  instructions to their actual action keys and show per-allocation outcomes,
  including blocked and not-attempted members. Legacy event/action IDs still work.
- `tests/test_p2_workflow_execution.py`: 14 new controller-to-native fixture tests.

Execution records stay in the existing account-bound `.management.json` ledger.
Frozen plans use the sibling `<ledger-stem>.workflow-<provider/chat-hash>.json`.
These ignored runtime files contain no raw message bodies. Preserve them with the
execution ledgers; do not delete them to clear a fault or force resubmission.

## Recovery guarantees and limits

Each target has a stable action key. An uncertain native send halts further sends;
read-only reconciliation can confirm its result later. A deterministic preflight
rejection is recorded per allocation and can leave independent members processable.
Duplicate messages never restart the basket. If processing dies after the first
close, the unsent second target remains NOT_ATTEMPTED; it is not silently submitted
after restart with a stale instruction. Operator inspection is necessary after a
partial failure. Existing broker SL/TP remains where the broker accepted it.

This is deliberate uncertainty handling, not a promise that every command succeeds.
The native broker can reject a stop or close. A success on one member is never
reported as success for the entire basket. No additional position is opened to
compensate for a failed close.

## Checks actually run

**142 automated tests passed:** 14 workflow execution, 21 binding, 25 interpretation/
context, 26 existing management execution, 13 audit, 21 controller and 22 native
broker tests. They verify early TP1 close/runner stop, annotated TP2 close,
directional amendments, risk rejection, corrections, duplicate receipts, changed
position tickets, hedge blocking, ambiguous references and per-target audit linkage.

Fault results: crash after first confirmed close preserves its evidence and never
resends the remaining leg; lost second-close acknowledgement reconciles both closed
positions without another send; unconfirmed first close blocks the second. Fake
quotes initially beyond TP1 or stale were rejected correctly; fixtures were adjusted
to present valid quotes for the intended amendment test, without weakening guards.

The saved-evidence management report was also regenerated and inspected: 122
interpreted receipts, 1 visible journal-confirmed historical action, 0 actions
corroborated by the current saved broker snapshot. Its
READY_FOR_MANUAL_LIFECYCLE_REVIEW label means a review page is available, not that
the new implementation passed demo acceptance. No current account query was made.

## Commands

Open the repository in VS Code; select `venv\Scripts\python.exe`. No install or
environment edits needed. Tests and the one-shot audit below were ALREADY RUN;
there is no need to repeat them unless reviewing changes.

```powershell
.\venv\Scripts\Activate.ps1
foreach ($testFile in @('test_p2_workflow_execution.py','test_p2_workflow_binding.py','test_p2_workflow.py','test_p2_management_execution.py','test_p2_management_audit.py','test_p2_demo_controller.py','test_p2_native_broker.py')) {
    python -m unittest discover -s tests -p $testFile
    if ($LASTEXITCODE -ne 0) { throw "Test failed: $testFile" }
}
python -m trading_app.services.p2_management_audit
Start-Process ".\data\p2\reports\management_audit\index.html"
```

Test success is OK for all seven groups. The audit uses saved files only and sends
no orders. For ongoing report updates, run ONE watcher in a separate terminal:

```powershell
python -m trading_app.services.p2_management_audit --watch
```

The watcher was NOT started here. Ctrl+C stops only that watcher.

When you intend to resume demo operation, use ONE controller terminal. These
commands were NOT run here; no need to start on the closed-market weekend for testing:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In a second activated terminal:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
```

The existing signed management approval remains required and is not changed by an
update. With it enabled, a NEW controller process uses the new code. An already
running process must be stopped and restarted to load it; do not launch a duplicate.
If a saved halt prevents start, inspect status and use the existing read-only check:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Only after RESTART_CHECK_PASSED should you run again. Resume never places orders.
Stop/Ctrl+C does not close positions or cancel pending orders. Never delete halt,
approval, execution or binding files. Start/status/stop guide: `p2_demo_operator_guide.md`.
Account page remains available with `python -m trading_app.services.p2_account_report`.

## Plan status and next implementation

| Phase/subphase | Status |
|---|---|
| 1.1–1.2 pending entries | Existing implementation preserved |
| 2.3a interpretation; 2.3b binding | Implemented, now connected for supported direct instructions; unseen wording remains unproven |
| 2.3c/d direct management/recovery | Implemented and fake-broker tested this turn; conditional price triggers remain explicitly unsupported |
| 2.3e hedge/add-on groups and portfolio risk | NEXT planned implementation; existing size and one-pair limits unchanged until a concrete policy is reviewed |
| 2.3f complete sequence/fault acceptance | Partial targeted coverage; full workflow and unresolved-condition disposition remain |
| 2.1–2.2 monitoring/reporting | Reporting updated; observed dynamic demo acceptance still pending |
| 3.1–3.2 dataset/preparation | Existing independent broker-only work preserved |
| 4.1–4.2 ML evaluation | Pending after operational repair; two families/max 12 fits retained |
| 5.1–5.2 ML shadow; 6.1–6.2 optional ML demo | Pending/conditional |
| 7.1–7.2 hosting; 8.1–8.3 multi-user; 9.1–9.2 real-money release | Pending; live-money execution not authorized |

The next step is the already named 2.3e package: separate original/hedge/add-on
groups and validate total exposure/margin rather than treating a hedge as a
replacement. Build/test the policy before activation; do not infer approval to
increase positions, volume or loss limits from this implementation. Conditional
future-price instructions remain an explicit acceptance gap, not an enabled feature.
No P1 work or saved next step was changed. ML remains planned; explicit applicable
channel management does not wait for market prediction.
