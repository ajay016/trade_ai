# P2 fresh-signal request rehearsal - 18 September 2026

Latest 18 September update: native demo adapter and persistent broker
reconciliation are implemented but disarmed; no submission CLI or actual sends.
Owner keeps $100 and two .01-lot trades. New read-only account inspection/report
fields, tests and remaining controller/approval work: [p2_native_demo.md](p2_native_demo.md).
Older slice descriptions below are retained as historical implementation evidence.

This adds the foreground link from the Telegram recorder to the demo engine's
candidate/risk checks and native Exness request checks. It does not submit orders.
The earlier real preflight passed four hypothetical requests; this workflow checks
the actual entry/SL/TP instructions of a newly received signal instead.

## What works and where

- `p2/demo/coordinator.py`, `ShadowRecorder.persist()`: commits incoming messages
  first, parses new live revisions, calls the existing `candidate()` and `plans()`
  gates, then checks both requests with MT5. Source publication, local receipt,
  quote source/receipt and decision times remain separate. Rechecks age after
  native calls; a slow check cannot certify a now-stale signal/quote.
- `p2/demo/native_checks.py`, `NativeChecks.snapshot()`: reads the actual Exness
  USD demo/hedging account, terminal permissions, gold contract/quote, free margin
  and all account exposure. Missing positions/orders responses are errors, not
  empty lists. Account identity remains checked without logging account numbers.
  `check_pair()` checks FOK support, asks MT5 to calculate each allocation's margin
  and loss at its SL, sums both allocations, reserves modeled stop risk from free
  margin and performs two native `order_check` calls. These are checks, not fills.
- `p2/storage/journal.py`, `save_demo_check()`: saves the first decision under
  `demo_shadow` in its retained source revision. Requests/quotes do not go into
  detached reports. Existing deletion, provider purge and retention remove the
  derived content too. Repeated deliveries/restarts do not replace an earlier
  decision with a newer quote.
- `services/p2_demo_shadow.py`: bounded foreground `run` and content-free `status`.
  Uses the saved settings proposal and existing Telegram allowlist/session.
  Acquires demo, Telegram and quote writer locks; a child process contains native
  hangs. No heartbeat progress for 45 seconds, total duration overrun or Ctrl+C
  stops the child before releasing locks. Recorder recovery/backoff/privacy
  verification remain active. MT5 is checked at startup and at each candidate;
  idle status is recorder health, not continuous market-feed verification.
- `tests/test_p2_demo_shadow.py`: invented native responses and message fixtures
  cover combined margin/risk, missing/rejected broker responses, identity changes,
  stale/backfilled/edited/pre-session messages, duplicates/restarts, slow calls,
  deletion/expiry, recorder delivery/cleanup and private-error suppression.

The recorded result is a rehearsal under the **unapproved draft**, not approval.
Two allocations remain 0.01 lot each, 0.02 total, TP1/TP2, original provider SL.
No .env changes are required. Active ICMarkets and commented Exness examples stay
unchanged; this command applies the saved Exness proposal only within P2.

## What it cannot do

No native submission, actual fills, position management, broker-ticket/deal
reconciliation, approved activation or P&L outcomes. It does not simulate holding
a portfolio: each passing request pair is a separate rehearsal, not an open
shadow trade. It does not record a continuous post-signal price path in this
command; existing paired-capture/replay tools handle that research separately.

The run-local equity-decline check is labeled SHADOW_SESSION_EQUITY_DECLINE_ONLY.
It is not persistent execution loss accounting and can include unrelated account
activity. Native execution must implement persistent account-bound loss/deal
reconciliation before activation. The cost buffer is an assumption, not verified
commission/swap. Stop risk is modeled, not a guaranteed loss ceiling.

Only complete, fresh, unedited LIVE_CAPTURE NEW signals pass the current core.
An edit completing an initially incomplete post is still rejected in this version;
the rejection is evidence for a specific policy review, not permission to invent
an earlier complete signal. History and recovered messages cannot trigger orders
or satisfy this fresh-signal gate. Later edits in the same batch invalidate the
earlier snapshot. No ML, P1 research, VPS or paid data was added.

## Commands to run locally

Open this repository in VS Code and select `venv\Scripts\python.exe`.
Existing installation/session/configuration are reused; no reinstall is needed.

```powershell
.\venv\Scripts\Activate.ps1

# Short real rehearsal ALREADY passed after MT5 restart. No need to repeat.
# Keep Exness demo connected and Algo Trading on for the longer observation.
python -m trading_app.services.p2_demo_shadow run --seconds 60 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Safe in a second terminal while the run is active.
python -m trading_app.services.p2_demo_shadow status

# Optional one-hour observation window after the short connection check works.
# Run INSTEAD of another run, not concurrently. Ctrl+C stops it.
python -m trading_app.services.p2_demo_shadow run --seconds 3600 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Focused tests: ALREADY ran; 33 passed, including 18 new tests.
python -m unittest discover -s tests -p "test_p2_demo*.py" -q

# Full P2 regression suite: 449 passed before the final status fix.
# Final status fix and its added regression test passed in the focused run.
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Do not run this beside `p2_recorder live`, `p2_capture record`, preflight, history,
parser/maintenance commands or another shadow run. They share writer locks.
`P2_ALREADY_RUNNING` means stop the existing foreground collector first, not
delete its lock file. No process is left running by the failed attempts.

During observation keep the PC awake, internet connected and MT5 running.
Outside the chosen session the PC can be turned off. The chat does not monitor.

## Success and failures

`P2_DEMO_SHADOW_STOPPED` with `telegram_connected_once=true` is a connected, completed run.
A run that never connected is marked FAILED; last roundtrip/error/reconnect fields
distinguish network trouble from a quiet channel. `evaluated_initial_signals=0` means no
qualifying initial signal was examined; it is neither success of the fresh-signal
gate nor evidence against the strategy. `passed_initial_signals>0` and
`fresh_signal_shadow_verified=true` mean at least one retained fresh signal passed
the request rehearsal under the recorded settings digest. `orders_sent` stays 0.
The counts-only latest report is `data/p2/reports/demo_shadow.json`.

Reasons explain rejection: stale signal/quote, revised signal, entry distance,
spread, lot/stop geometry, exposure, combined margin/risk, or native check failure.
`P2_MT5_CONNECTION_FAILED`: reopen the specified terminal and finish its demo
login/startup dialogs. It is not evidence that the signal strategy failed.
`P2_DEMO_EXPOSURE_LIMIT`: existing account positions or pending orders prevent a
first-pair rehearsal; this program never closes them. A blocked provider or
Telegram access error follows existing privacy/recorder rules.

## Actual verification this turn

- Full P2 suite: **449 tests passed in 19.510 seconds**. After improving the
  never-connected status and adding its regression test, the final focused suite
  passed **33 tests**, including **18 new tests**. No strategy evidence is inferred.
- First two attempts failed MT5 initialization. After the owner restarted MT5,
  the sandboxed run reached MT5 but could not reach Telegram. Retried with network
  access: successful connected run **05:09:02-05:10:03 UTC** on September 18.
- Final 15-second verification of improved status: **05:10:56-05:11:12 UTC**,
  STOPPED, telegram_connected_once=true, zero reconnects, no last error, zero
  initial signals evaluated and zero orders. No collector remains running.
- Reopened the saved final report AND journal: **6,875 retained revisions**, zero
  saved demo checks. The connected 60-second recovery increased retained revisions
  from 6,752 to 6,875 (123 recovered revisions, not 123 new signals). Recovery
  remains HISTORICAL_BACKFILL. No fresh initial signal arrived in either connected
  window; fresh_signal_shadow_verified remains false.
- Conclusion: real connectivity and recorder/coordinator startup work. Actual
  fresh-signal native request checks await a new qualifying signal. Existing
  historical findings are unchanged; no fills, P&L, ML or P1 results were produced.

## Remaining to first demo order

1. Run this workflow on a working terminal until one fresh eligible signal passes.
   A quiet 60-second interval does not require more historical research.
2. Implement native demo-only submission and broker-ticket/deal reconciliation,
   persistent loss accounting and approved activation, reusing the tested core
   and request checks. Verify rejects, lost acknowledgements and protection.
3. Present final account-bound settings for owner approval, then activate for the
   next fresh eligible signal and inspect the actual fills and original SL/TP.

Stage 3 remains open until that first verified demo order. No further bulk history
gate is added. P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Native semantics checked against official MetaQuotes documentation:
[order_check](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercheck_py),
[order_calc_margin](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcmargin_py),
[order_calc_profit](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcprofit_py).
