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

## Remaining policy decision

The full saved-day replay exposed a separate lifetime limitation: an accepted
conditional close currently expires after the existing 10-second processing
window. A later return to entry cannot execute that expired instruction. The
owner has been asked whether accepted conditional closes should instead remain
active within the existing 5-minute publication-age window, while initial receipt
validation stays at 10 seconds. No extension has been applied without an answer.
Do not claim this conditional-close case is fully resolved or the system has
completed operational acceptance.

## Verification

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
residue:24 simulated allocations,32 simulated management requests,zero halts,
zero actual orders. Explicit TP2 close completed; TP1 runner protection was
confirmed. The around-entry event was recognized but expired under the unchanged
10-second deadline. No profitability conclusion is drawn.
No new live-broker execution test was performed, as the owner requested no restart.

## Files

- `src/trading_app/p2/demo/management_execution.py`: normalization, confirmation,
  runner protection and typed preflight outcome.
- `src/trading_app/p2/demo/native_broker.py`: normalize native protection evidence;
  distinguish preparation rejection from post-send uncertainty.
- `src/trading_app/p2/demo/workflow_binding.py`: compare native tick representations
  consistently when binding a management message to owned allocations.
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
python -m unittest discover -s tests -p test_p2_controller_stream.py -v
python -m trading_app.services.p2_demo_run status
```

Tests should finish with `OK`; status is read-only and a stale heartbeat does not
prove a controller is running. A saved halt is not removed by these commands.

Replay the locally saved audit inputs, without connecting to MT5 or Telegram:

```powershell
python tests/replay_p2_saved_day.py --messages data/p2/reports/message_review_20261021.json --ticks data/p2/audit_ticks_20261021.npz --output data/p2/reports/management_precision_day_final --fast-storage --broker-float-residue
Start-Process ".\data\p2\reports\management_precision_day_final\index.html"
```

Missing private input files are a replay-input error. The output must show
`halted: false` and `actual_orders_sent: 0`; inspect individual rejected/waiting
messages as well. These test commands cannot recover or manage real positions.

## Phase and next step

This is Phase 2.3f reliability work, not an ML training result. Finish the pending
conditional-exit lifetime decision, verify any resulting change, then perform
owner-authorized read-only recovery and a separately authorized restart. Existing
open positions and old instructions must not be silently replayed. Phases 2.1-2.2
still require the ten trading days of operational evidence; Phase 3 research and
later model evaluation remain separate. No claim that every possible crash or
language ambiguity is eliminated.
