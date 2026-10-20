# October 20: supervised controller stream verification

## Scope and outcome

This run tests the production `supervise` â†’ `Recorder.run` â†’ polling/history â†’
`DemoController.persist/status` â†’ parser/workflow â†’ execution engine â†’
`NativeBroker` path. Telegram transport and MT5 APIs are test doubles; the
application's persistent journals, reconciliation and execution logic are real.
It does not connect to Telegram, start the owner's controller, or place orders.
The actual DEMO broker smoke test from the previous turn remains separate.

The initial new test failed with `P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED`: an old close
received before the first fill could keep blocking later entries, even after a
new applicable close had closed both positions. This was an unnecessary rejection,
not a process crash. `entry_dependencies.later_close_confirmed` now releases only
that specific dependency when a later causally available full-close plan covers
the same owned allocations and broker history verifies every one closed.
Partial closes, other trades, missing history and unresolved references do not
release the dependency. No risk, sizing, approval or SL/TP policy was changed.

## Executed verification

**474 distinct execution tests passed, with zero failures or errors**, including
the 14 new supervised stream tests and the existing ten-cycle lifecycle (40
simulated entry allocations), close dependencies, pending orders, protection,
concurrency, native broker, quote and restart suites. Log:
`data/p2/controller_stream_regression.log`. Per-scenario traces and the generated
JSON/HTML report were inspected. No additional actual DEMO trades were needed:
the failures exercised here require controlled injection at API boundaries.

## New supervised scenarios

Fourteen tests in `tests/test_p2_controller_stream.py` exercise:

| Scenario | Required result |
|---|---|
| BUY entry â†’ details â†’ overlapping EXTRA â†’ TP/SL changes â†’ TP1/TP2 closes â†’ SELL â†’ restart â†’ next entry | Eight entry allocations across two supervised runs; no duplicate or halt |
| Queued close for an already-open trade followed by another entry | Close before entry; existing group capacity preserved |
| Close received before a fill, then a later valid close and next entry | Earlier close blocked; later confirmed close releases dependency |
| Later TP1-only close | Does not release a full-close dependency |
| Later close of another trade | Does not release the original trade's dependency |
| Stale quote and oversized stop, followed by a valid signal | Invalid entries skipped; valid next entry executes |
| Telegram disconnect/reconnect with historical duplicate and unseen backfill | Reconnect; no backfill orders; next fresh signal executes |
| Temporary deal-history failure after first fill | Read retries recover, both legs and next signal execute |
| Temporary MT5 account-info outage while positions exist | Pause, reconcile, then accept management and next entry |
| Moving price between allocations | Bounded pre-send rechecks, no duplicated first leg |
| Lost acknowledgement on second entry allocation | Durable halt; no third submission |
| Lost acknowledgement on close | One close attempt; halt; no repeated close |
| Lost acknowledgement on SL amendment | One amendment attempt; halt; no repeat |
| Journal write failure before the next entry | Source closes, failure propagates, no new order |

These tests verify **expected failure handling**, not that every failure should
be ignored. Lost acknowledgements still stop new submissions because the broker
may already have acted. A disk failure also ends the run. Neither is permission
to resend an uncertain order automatically.

## Remaining cases

- EXTRA with multiple plausible parent groups remains ambiguous without a reliable
  link. Later details can also be ambiguous after such an EXTRA call is rejected.
  This change does not guess the target or solve that language/context gap.
- The existing two-group limit still skips additional groups. This is a saved
  setting, not a controller crash.
- A close received before the position was filled is not retroactively executed.
  The repair handles a subsequent valid close; it does not invent one.
- Unknown/unconfirmed submissions and disk failures still require investigation
  or reconciliation before restarting.
- Live Telegram delivery, actual broker outages, broker-specific fills and a
  sustained operational period cannot be proved by simulated failure injection.
  The separate 10-trading-day acceptance record is still required.

## How to run

Open the repository in VS Code; select `venv\Scripts\python.exe`. In PowerShell:

```powershell
.\venv\Scripts\Activate.ps1

# Offline supervisor + controller sequences, including injected failures.
python -m unittest discover -s tests -p test_p2_controller_stream.py -v

# Existing ten-cycle mixed lifecycle plus transient/uncertain failure checks.
python -m unittest discover -s tests -p test_p2_reliability_sequences.py -v

# Close-before-entry checks, including failed/partial/unrelated closes.
python -m unittest discover -s tests -p test_p2_entry_dependencies.py -v
```

Success means `OK`, with every test's assertion satisfied. An expected halt in
a fault-injection case is a passing safety assertion, not a hidden failed test.
For saved per-step snapshots, optionally set this before the first test command:

```powershell
$env:P2_STREAM_RESULTS = "data/p2/controller_stream_tests"
```

This variable selects a local output folder for **test traces only**. It does not
configure the demo account. Remove it afterward with
`Remove-Item Env:P2_STREAM_RESULTS`.

The tests and saved traces were run and inspected by the agent; the owner does
not need to repeat them. See the generated report at
`data/p2/reports/controller_stream/index.html`.

Normal operator commands remain:

```powershell
# Only when the owner chooses to start: ONE controller, may send DEMO orders.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Another terminal: read status or request graceful shutdown.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
```

No start/stop/recovery command was issued in this turn. Read-only status showed
the previously saved STOPPED/READY_TO_START snapshot with orders disabled.
The last balance of 398.20 USD was from 21:03 Dhaka, not a new broker inspection.
No `.env.example` update is needed.

## Plan

This is Phase 2.3c/e/f execution reliability and verification maintenance.
Phase 2.1â€“2.2 operational acceptance remains. Next execution work is reliable
EXTRA/details association, with explicit wrong-target counterexamples. Phase 3
market-prediction research stays separate; no model was trained or enabled here.
