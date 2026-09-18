# P2 demo execution core — 17 September 2026

Latest 18 September update: native demo adapter and persistent broker
reconciliation are implemented but disarmed; no submission CLI or actual sends.
Owner keeps $100 and two .01-lot trades. New read-only account inspection/report
fields, tests and remaining controller/approval work: [p2_native_demo.md](p2_native_demo.md).
Older slice descriptions below are retained as historical implementation evidence.

Stage 3 is started, not complete. This slice implements and tests the deterministic
two-allocation engine against a fake broker and adds an actual read-only MT5
preflight. Follow-up: the read-only live signal coordinator is now implemented;
see [p2_demo_shadow.md](p2_demo_shadow.md). Native submission remains unimplemented. No order-send API is imported or called by this slice. The existing
AST prohibition on order submission across P2 remains passing.

## What works

`p2/demo/engine.py` provides Settings, candidate(), plans(), confirmed() and Engine.
It requires matching settings approval digest, Exness USD demo/hedging identity,
matching server/symbol and persistent account binding. Candidates must be parsed
by the current profile, match their source, be fresh LIVE_CAPTURE NEW observations,
not edited/backfilled/recovered old instructions, and include provider entry/SL/TP1/TP2.
It checks lot minimum/step, source quote age, spread, entry deviation including
slippage buffer, initial stop/target tick geometry, combined two-leg risk, loss
budget, existing exposure and pending orders. At most one signal pair is allowed.

Each simulated submission has a durable intent written BEFORE the injected broker
side effect. Retries/restarts do not resend a used signal. Lost acknowledgements,
partial fills, excess fill slippage, missing SL/TP or second-allocation failure
halt the engine. They do not assume a reject means no exposure. A previously
filled first allocation remains protected; no automatic rollback/close is claimed.
Both requests attach the provider's original SL; TP1 and TP2 are separate equal
allocations. A TP1 close does not move the survivor's SL. Reconciliation requires
broker evidence, including verified closure history; absence alone is not closure.
Reconciliation never automatically clears a halt or sends a missing allocation.
The persistent stop marker can block leg two while leg one is in flight; it does
not cancel a request already sent or close existing positions.

`p2/demo/fake.py` supplies invented fills, rejections, partial fills, lost replies,
missing protection, bad slippage and closure evidence. It has no native connection.
The future real adapter must measure account loss (including relevant realized and
floating exposure), margin, fills/protection and exact ticket/deal identity. Those
broker facts are synthetic inputs to the engine tests today; there is no live loss
monitor or live recovery certification yet. Settings-digest matching is a library
contract; a durable owner approval/activation workflow remains to be connected.

`services/p2_demo.py` adds proposal and preflight. Proposal saves an unapproved
local draft; a differing existing file is not overwritten. Preflight validates the
connected Exness USD demo account, requires hedging, fresh quotes and trading
permissions, checks FOK availability, then uses order_check on four hypothetical
BUY/SELL allocation requests. It sends NO orders. A child has a 30-second deadline
and the quote lock stays held until it exits. No account login/name/credentials
are logged. This check does not certify margin for a combined pair or actual fills.

Official references consulted: [order_check](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercheck_py)
and [order_send request/result semantics](https://www.mql5.com/en/docs/python_metatrader5/mt5ordersend_py).
A successful check is not an actual fill or an execution guarantee.

## Proposed settings — NOT approved, NOT enabled

| Setting | Draft value |
| --- | --- |
| Broker/symbol | Exness USD demo, XAUUSDm, hedging |
| Each allocation | 0.01 lot |
| Total per signal | 0.02 lots |
| Maximum simultaneous signals | One, two allocations |
| SL policy | Keep original provider SL |
| Estimated combined stop risk cap | $50, including $1 cost buffer |
| Loss budget | $100; further entries blocked if loss plus estimated new risk exceeds it |
| Maximum quoted spread | 0.50 gold price units |
| Maximum fill-distance estimate from entry zone | 2.00 price units |
| Adverse slippage buffer | 0.10 price units |
| Signal / quote age limits | 10 seconds / 2 seconds |

These are a concrete review draft, not a recommendation to risk an unknown share
of the account balance. Actual costs, balance/margin and exact activation settings
need verification/approval before sending orders. A stop-risk estimate cannot cap
realized loss through gaps, slippage or broker failures. The $1 buffer is an
assumption, not measured commission. No .env edits or new supported environment
keys were needed; both ICMarkets and commented Exness blocks remain untouched.

## Actual results

- Proposal command ALREADY ran; reopened `data/p2/demo/settings.proposed.json`:
  proposal_approved=false, orders_enabled=false, native_submission_implemented=false.
- Real preflight ALREADY attempted twice, including outside the sandbox. Both
  returned P2_MT5_CONNECTION_FAILED and orders_sent=0. The saved
  `data/p2/reports/demo_preflight.json` was reopened and checked. No real native
  order_check succeeded: connection failed before reaching it. This was not an
  automatic approval rejection. The owner has been asked to connect Exness MT5.
- Initial 13 targeted tests passed. Final full suite: **432 P2 tests passed in
  20.341 seconds**, including 15 new demo-core/preflight tests. Cases include
  duplicate/restart, crash after fill before acknowledgement, lost acknowledgement,
  partial and unprotected fills, second-leg rejection, stop during submission,
  stale/backfilled/edited signals, both trade directions, lot/risk/exposure limits,
  account changes, corrupt state and read-only fake preflight.
- No new signal outcome, Telegram history retrieval, ML, P1 run or orders occurred.
  The 139-signal historical findings are unchanged. Owner accepted this recognized
  subset as sufficient for a controlled demo experiment; broader parser coverage
  remains a documented limitation, not another required bulk-history stage.

## Connected-terminal follow-up - 17 September 2026

Actual read-only preflight at 09:03:29 UTC connected to the expected Exness demo;
XAUUSDm quote quality OK. Blocked only by AUTOMATED_TRADING_DISABLED; no order
checks or orders sent. Separate boolean-only diagnostic confirmed account
trade_allowed/trade_expert=true, terminal tradeapi_disabled=false, but terminal
trade_allowed=false. Next: owner enables the terminal Algo Trading switch, then
rerun the same preflight. Native submission remains unimplemented; proposal is
unapproved. No code changes or new test run; previous 432 tests remain the last
suite result. Historical findings and P1 next step remain unchanged.

## Exness real preflight passed - 18 September 2026 local time

Saved report inspected: September 17 22:08:47 UTC, P2_DEMO_PREFLIGHT_READY,
no blockers, fresh XAUUSDm quote and all four hypothetical native order_check
requests passed (BUY/SELL, allocations 1/2). Zero orders sent. This resolves
terminal permissions and stale-quote blockers from the preceding checks; it does
not prove fills or enable execution. Next: native demo adapter/live coordinator,
fresh-signal shadow, exact-settings approval, then first approved demo order.
No runtime changes or tests rerun; last full P2 suite remains 432 passed.
Historical study and P1 next step remain unchanged.

## Commands

Open the repository in VS Code and select `venv\Scripts\python.exe`.

```powershell
.\venv\Scripts\Activate.ps1
# Already ran; shows/saves the draft, never approves it.
python -m trading_app.services.p2_demo proposal
# Already passed: four hypothetical checks, zero orders. Optional repeat only.
python -m trading_app.services.p2_demo preflight --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Optional focused run: 15 tests already covered by the full suite.
python -m unittest discover -s tests -p "test_p2_demo.py" -q
# Already passed: 432 P2 tests.
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Expected real-check success: P2_DEMO_PREFLIGHT_READY, four check_passed=true entries,
orders_sent=0. It does NOT enable execution or satisfy the fresh-signal shadow gate.
Connection failure: open MT5, finish startup/login, connect the Exness demo account
and make XAUUSDm available. Enter credentials only in MT5. Trading-disabled flags:
inspect MT5/account algorithmic-trading permissions; enabling those permissions
still cannot activate orders through this version. FOK_NOT_SUPPORTED needs an
explicit supported-fill implementation, not silent fallback. Do not run preflight
beside a quote recorder holding the same lock. No process remains running.

## Remaining work to first demo order

1. DONE: real preflight passed on the connected terminal (four checks, zero orders).
2. Connect the native demo-only order/reconciliation adapter and foreground live
   Telegram coordinator to this core; verify broker request/result handling,
   combined margin and actual loss accounting. No historical message may trigger it.
3. Verify one fresh signal through the same path with submission disabled. Present
   final account-bound operating settings for approval, then enable the next fresh
   eligible demo signal and inspect its actual fills and SL/TP protection.

Real-money trading, VPS deployment, training and P1 changes remain out of scope.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
