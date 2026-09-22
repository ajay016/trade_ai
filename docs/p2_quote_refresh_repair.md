# 22 September missed signals: diagnosis and quote-refresh repair

The controller was running with a recent heartbeat, DEMO_EXECUTION, valid rehearsal,
PENDING_V1 and no execution error. Both parsed initial signals were received. This
was not a crash or another rehearsal. Native ledger contained only the prior day's
closed allocation; no order was submitted for either inspected signal today.

| Bangladesh publication time | Receipt delay | Recorded rejection |
|---|---:|---|
| 14:58:13 | 9.092 seconds | P2_DEMO_ENTRY_DISTANCE |
| 19:49:40 | 3.650 seconds | P2_DEMO_STALE_QUOTE |

Two read-only MT5 tick requests retrieved85 ticks in short windows around receipt
and decision. Historical latest bid for the first was4329.287 versus SELL entry4333;
with0.10 adverse buffer the distance is3.813, above the approved2.00 cap. Historical
ask at the second decision was4340.961 versus BUY entry4338; buffered distance3.061
also exceeds2.00. Historical quote ages at decision were0.753s and0.011s respectively.
These quotes were retrieved later. They do not establish what the terminal returned
at runtime, why its cache was stale, what a future retry would return, or a fill.
The original decisions stored only rejection codes, so those facts cannot be recovered.

Conclusion: both signals arrived; one was rejected by the entry-price control and
one by quote freshness. Fresh historical prices also imply the second would fail
the current entry-price control at that instant. Do not claim this repair would
necessarily have traded either signal. No profitability analysis or SL/TP outcome
claim was made here. No risk/distance setting was widened to force an entry.

## Repair

- Native execution now checks the approved2-second quote age independently of the
  general recorder tolerance (configured300seconds). Status no longer treats a
  3-second quote as execution-ready merely because the recorder accepts it.
- On stale quote only, poll current MT5 quotes again with at most10 waits of0.1s.
  Never retry an order, substitute historical quotes, alter timestamps or extend
  the signal's publication/receipt validity. Terminal disconnect/clock errors block.
- Refresh a quote that ages during account/deal reconciliation before returning
  the execution snapshot. Recheck signal age after waiting and before initial intent.
- Save quote timestamps, bid/ask, measured age, age limit, retry count, and numeric
  entry-distance rejection values with the source's demo_decision. Existing journal
  privacy/retention/deletion rules apply. No credentials/account identifiers included.

Changed functions: quote_guard.quote_facts/DecisionRejected; NativeChecks.quote_snapshot;
NativeBroker.snapshot; engine.plans/execute; DemoController.record_decision; rehearsal
age binding in ShadowRecorder. Tests are in test_p2_quote_refresh.py.

636 P2 tests passed in39.996seconds, including8 new tests: bounded stale rejection,
fresh-tick recovery, no-wait monitoring, slow reconciliation, disconnect rejection,
unchanged receipt deadline, persisted distance evidence and no duplicate submission.
Real investigation was read-only. No orders, controller restarts or settings changes
were made. Tests verify behavior, not guaranteed fills, profit or an error-free system.

## Load the fix

In VS Code, keep the existing interpreter venv\Scripts\python.exe. In the RUNNING
DEMO TERMINAL press Ctrl+C and wait for the PowerShell prompt. Then run ONE command:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Do not run a second controller. The saved pending policy and approval persist.
In another activated terminal:

```powershell
python -m trading_app.services.p2_demo_run status
```

Expect a new started_at, recent heartbeat, CONNECTED_IDLE/RECORDING, no last_error,
pending_policy PENDING_V1. Quote problems can still block entries when genuinely
stale; entry-distance/risk checks remain. No --seconds means continuous operation
until stopped or faulted. Old signals are not re-entered. No .env/install change.
Stopping does not close positions/cancel broker-held pending orders.

Tests already run as part of full suite; optional reproduction:

```powershell
python -m unittest discover -s tests -p "test_p2_quote_refresh.py" -q
python -m unittest discover -s tests -p "test_p2_*.py" -q
```

Next remains Phase2.1 demo observation/reconciliation and Phase2.2 acceptance/P1
findings. This is a scoped operational repair, not another implementation phase.
P1 next step remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
