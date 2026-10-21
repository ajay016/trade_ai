# P2 management price precision and close continuity

## Scope

Phase 2.3f corrective maintenance. Trading was not started, stopped or restarted.
No actual order, close, SL/TP modification, account recovery, approval migration,
risk setting or environment setting was changed. Private message/account audit
files and replay artifacts remain local and must not be staged or uploaded.

## Runtime changes

- `management_execution.broker_price` normalizes native prices only when their
  distance from a valid symbol tick is within four binary-double ULPs, capped at
  one millionth of a tick. Materially off-grid prices remain rejected. Explicit
  channel prices continue to require exact tick alignment.
- Automatic TP1-to-entry protection uses the normalized fill and broker stops.
  Native confirmation and owned-position binding use the same representation,
  including after controller reconstruction. Position IDs, volumes, side,
  source binding and genuine protection mismatches remain checked.
- Native preflight rejection now carries typed proof that submission was not
  attempted. The automatic runner monitor can continue after an unsent price-
  step, stop-distance, freeze or order-check rejection, recording the reason.
  A similarly named exception after submission is not treated as unsent.
  Unknown acknowledgements still halt; submitted actions are never blindly resent.
- The previously implemented AROUND ENTRY parser policy recognizes that wording
  and waits for the actual fill price or better. It does not mean an immediate
  loss-taking close, and does not use the advertised channel entry as the fill.

## Approved conditional-close lifetime

The owner approved waiting up to five minutes after publication. Newly accepted
entry-or-better and explicit price-band closes use the existing 300-second signal
age window. Initial validation still requires the existing 10-second processing
window. These are different checks: acceptance must happen promptly, but the
accepted price condition may take longer to occur.

Each operation stores its own immutable deadline. Immediate closes, SL/TP
amendments and automatic runner protection retain their short deadlines. A
mixed-operation binding cannot extend an unrelated amendment. Duplicate delivery
does not reset expiry. Existing saved plans without per-operation deadlines keep
their old deadlines; restart, changed source and superseding instructions still
cancel outstanding conditions. Expiry is exclusive: at publication + 300 seconds
no close is sent. Actual fill or better remains the entry trigger, with no new
loss tolerance. No settings, approvals or risk limits were migrated.

## Previous precision verification (before the lifetime extension)

New fake-native regressions cover SELL and BUY fill residue, TP1 broker closure,
automatic runner protection, explicit TP2 close, subsequent entries, overlapping
groups and wrong-target prevention, confirmation residue, restart idempotency,
genuine off-grid rejection, lost acknowledgements, and the same exception name
after submission. The original controller halt was reproduced before the fix.

The saved-day runner uses all retrieved messages in chronological order, saved
bid/ask ticks, the pending-order fake adapter and optional float residue injection.
It retains per-message decisions, frozen management outcomes, all fake management
requests and final fake positions. This verifies workflow execution, not actual
profitability or complete message acceptance. Latest historical text and assumed
receipts cannot reconstruct unknown edits/delivery delays. Fast storage omits
fsync and redundant healthy polls only inside disposable test fixtures.

331 distinct tests passed across the main run and focused reruns. The initial
331-test run had two test failures: an obsolete around-entry expectation and
a comparison of newly included temporary diagnostic IDs across two replays.
The policy expectation was corrected to the already-approved actual-entry-or-
better rule; private diagnostics are now included only when requested. All26
tests in those two suites then passed. Nine focused precision regressions also
passed after strengthening entry and rejection assertions.

The complete165-message replay used206,577 saved ticks and injected native fill
residue:24 simulated allocations,32 simulated management requests, zero halts,
zero actual orders. Explicit TP2 close completed; TP1 runner protection was
confirmed. The around-entry event was recognized but expired under the unchanged
10-second deadline. No profitability conclusion is drawn.
No new live-broker execution test was performed, as the owner requested no restart.

## Conditional lifetime verification (approved follow-up)

141 distinct selected tests passed across the regression run and focused reruns:
entry exits, exact range exits, binding, management execution, price precision,
remaining workflow sequences, controller streams, saved replay and core engine.
Initial failures exposed old 10-second fixture settings, a test publication
predating its target trade, an over-tight fake-send boundary, and an unsupported
compound wording used in a binding-only test. Fixtures were corrected and the
affected suites rerun successfully; no parser capability is claimed from the
synthetic mixed-operation binding test.

The final full-day replay processed 165 messages and 206,577 saved ticks using
300-second publication age and injected floating-point fill residue: 22 simulated
allocations, 30 simulated management requests, zero halts and zero actual orders.
The early around-entry condition completed both intended closes after waiting.
Another accepted condition expired without satisfying its price trigger. The
unchanged group cap and unresolved/context-only messages still caused rejections.
An earlier close changes later exposure: the later TP1/TP2 example had no owned
allocation in this full replay because its entry was rejected by the group cap.
Separate complete fake-native tests verify TP1 close, entry-stop protection and
TP2 close on owned positions. Do not claim every instruction executed, that this
reproduces actual fills/profit, or that ten-day operational acceptance is done.

The first replay in this follow-up still inherited the core fixture's 10-second
signal age. That artifact is superseded by `conditional_exit_day_final`; the
saved-sequence runner now constructs its fixture with 300 seconds before creating
approvals/ledgers, and tests assert both timing settings. Runtime settings remain
unchanged. Local reports and underlying messages/account audit stay out of Git.

## Files

- `src/trading_app/p2/demo/management_execution.py`: normalization, confirmation,
  runner protection and typed preflight outcome.
- `src/trading_app/p2/demo/native_broker.py`: normalize native protection evidence;
  distinguish preparation rejection from post-send uncertainty.
- `src/trading_app/p2/demo/workflow_binding.py`: compare native tick representations
  consistently when binding a management message to owned allocations.
- `src/trading_app/p2/demo/workflow_execution.py`: execute/poll each frozen operation deadline; retain legacy-plan expiry.
- `tests/test_p2_entry_exits.py`, `tests/test_p2_exit_conditions.py`, `tests/test_p2_workflow_binding.py`: publication expiry, initial validation, duplicate/restart behavior and deadline isolation.
- `tests/test_p2_management_precision.py`: complete fake-native regressions.
- `tests/replay_p2_channel_sequence.py`: optional fill residue injection, progress,
  final management ledger/requests and positions.
- `tests/replay_p2_saved_day.py`: reusable private saved-day replay command.

## Commands (no trading)

Open this repository in VS Code, choose `venv/Scripts/python.exe` as the Python
interpreter, and open a PowerShell terminal in the repository folder:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p test_p2_management_precision.py -v
python -m unittest discover -s tests -p test_p2_remaining_workflow.py -v
python -m unittest discover -s tests -p test_p2_entry_exits.py -v
python -m unittest discover -s tests -p test_p2_exit_conditions.py -v
python -m unittest discover -s tests -p test_p2_workflow_binding.py -v
python -m unittest discover -s tests -p test_p2_saved_sequence_replay.py -v
python -m unittest discover -s tests -p test_p2_controller_stream.py -v
python -m trading_app.services.p2_demo_run status
```

Tests should finish with `OK`; status is read-only and a stale heartbeat does not
prove a controller is running. A saved halt is not removed by these commands.

Replay the locally saved audit inputs, without connecting to MT5 or Telegram:

```powershell
python tests/replay_p2_saved_day.py --messages data/p2/reports/message_review_20261021.json --ticks data/p2/audit_ticks_20261021.npz --output data/p2/reports/conditional_exit_day_final --fast-storage --broker-float-residue
Start-Process ".\data\p2\reports\conditional_exit_day_final\index.html"
```

Missing private input files are a replay-input error. The output must show
`halted: false` and `actual_orders_sent: 0`; inspect individual rejected/waiting
messages as well. These test commands cannot recover or manage real positions.

## Phase and next step

This is Phase 2.3f reliability work, not an ML training result. The approved
conditional-exit lifetime is now implemented and tested. The next operational
step is owner-authorized read-only recovery and a separately authorized restart;
this task does neither. Existing open positions and old instructions must not be
silently replayed. Phases 2.1-2.2 still require ten trading days of operational
evidence; Phase 3 research/model evaluation remains separate. Not every wording
or broker failure is solved, and no crash-free guarantee is claimed.
