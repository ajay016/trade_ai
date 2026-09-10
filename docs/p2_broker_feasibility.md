# P2 published commission and broker lot/risk feasibility

Implemented 11 September 2026 (Dhaka): BUILD_P2_BROKER_LOT_RISK_FEASIBILITY.

## What changed and why

The owner has not executed the Telegram signals and misses many of them. Do not
keep querying deal history for those executions or require new trades to discover
costs. The owner thinks the connected account may be Raw Spread, but is unsure.
Shared local configuration says STANDARD; neither that example-derived setting
nor the uncertain recollection confirms the broker pricing subscription.

P2 now compares published Standard and Raw Spread commissions and calculates
money exposure for two explicitly supplied equal allocations using MT5 read-only
profit/margin functions. This is a small working calculator, not an automatic
signal-to-account simulation, tariff scraper, risk-policy approval or order gateway.

Published sources reviewed 11 September in Asia/Dhaka:
- [ICMarkets Global metal specification](https://cdn.icmarkets.com/uploads/FSA/Commodity-Specification-Sheet.pdf):
  USD Raw Spread gold commission is $7 per round-turn lot.
- [MetaTrader account overview](https://www.icmarkets-global.com/en/trading-accounts/overview):
  Standard has zero separate commission; its spread remains a cost.

The code stores those two conditional rates, source URLs and review date. They are
not automatically refreshed, measured on this account, or applicable to every
ICMarkets account/entity/promotion. Other tiers and platforms are unsupported.
Prorated amounts exclude broker rounding, rebates, swap and other charges. They
must be re-reviewed before reliance on a later account/tariff. Both cases remain
visible, confirmed_pricing_type=null. No .env value was silently changed.

## Actual result and conclusion

Agent ran a read-only calculation on the existing ICMarkets USD demo terminal.
Snapshot time: 10 September 19:05:52 UTC / 11 September 01:05:52 Dhaka. MT5
reported HEDGING mode. This is separate from Standard/Raw Spread pricing.

The deliberately hypothetical BUY example used entry 3000, SL 2990, TP1 3005,
TP2 3010 and **0.01 lot for each allocation**, total 0.02. These are diagnostic
fill prices, not a recommendation, current quote or one of the five Telegram cases.

| Calculation | Observed/calculated result |
|---|---:|
| Initial SL gross loss, each allocation | $10 |
| Combined initial SL gross loss | $20 |
| TP1 allocation gross proceeds | $5 |
| TP2 allocation gross proceeds | $10 |
| Standalone margin estimate, two allocations | $6 |
| Standard published separate commission, both round trips | $0 |
| Raw Spread prorated published commission, both round trips | $0.14 |
| Raw scenario combined SL loss plus commission only | $20.14 |
| Raw scenario both TPs minus commission only | $14.86 |

Volume/tick checks passed for the specification snapshot. No risk budget was
supplied, so risk-budget comparison is NOT_ASSESSED. No risk level was invented.
The remaining 0.01-lot allocation stopped at its entry would have zero gross price
profit but -$0.07 after the prorated Raw commission alone. Costs can prevent an
entry stop from producing a net breakeven exit.

These results verify the calculator on the connected broker. They do not measure
strategy performance, fill quality or net profitability. Five prior signal paths
are unchanged. This turn downloaded no new signal/market history and queried no
deal history. All unknowns remain explicit; execution_eligible=false.

## Important files/functions

- `src/trading_app/p2/shadow/broker_feasibility.py`: `request` validates finite
  positive prices, lots, optional budget and directional SL/TP geometry.
  `structural_issues` checks per-allocation min/max/step, tick grid, reported minimum
  stop distance relative to the supplied entry and symbol trade mode. It never
  rounds lots up. `FeasibilitySource.calculate` calls only order_calc_profit and
  order_calc_margin, rejects missing/inconsistent results and checks identity and
  connection. `probe` reads the specification/account mode and closes the client.
  `assess` builds both conditional tariff cases and optional budget comparisons.
- `src/trading_app/services/p2_broker_feasibility.py`: probe/check CLI, the existing
  explicit terminal/server overrides and shared quote writer lock; atomic snapshot
  with SHA256; `verify` reopens and recomputes the assessment. Private vendor errors
  are suppressed. A failed probe preserves the prior snapshot and timestamp.
- `tests/test_p2_broker_feasibility.py`: 11 tests covering BUY/SELL, two allocations,
  cost/budget boundaries, bad geometry/numbers, lot/tick/min-distance rejection,
  netting/unknown modes, missing broker calculations, disconnect/account switch,
  privacy, persistence/tampering/failure and writer exclusion. The fake refuses
  deal-history access and has no order-send method.
- `.env.example`: two clarifying comments only; both ICMarkets and commented
  Exness blocks/variables are preserved. No new dependency or config key.
- Ignored `data/p2/broker_feasibility/latest.json`: one current hypothetical
  calculation, broker measurements and conditional tariff assessment. No account
  identifiers, account names, balances or Telegram message bodies. Local deletion
  of this snapshot is possible when no writer is running; no automatic expiry.

## Commands and tests

Open this repository in VS Code, select venv\Scripts\python.exe and activate:

```powershell
.\venv\Scripts\Activate.ps1
```

Agent already ran the following using the existing venv Python. **No need to
repeat the probe or tests just to inspect the result.**

```powershell
python -m trading_app.services.p2_broker_feasibility probe --side BUY --entry 3000 --sl 2990 --tp1 3005 --tp2 3010 --lots 0.01 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_broker_feasibility check
python -m unittest discover -s tests -p "test_p2*.py"
```

Probe printed P2_FEASIBILITY_SAVED; check printed P2_FEASIBILITY_VERIFIED, both
saved_report_verified=true. Full suite: **293 tests passed in 10.290 seconds**.
Agent also reopened the actual saved JSON and inspected the inputs, measurements,
unknown pricing, no-order flags and raw commission result. Git ignore confirmed.
The 11 focused new tests passed separately before the complete suite.

To view now, no MT5 connection is needed:

```powershell
Get-Content .\data\p2\broker_feasibility\latest.json
```

`--lots` always means EACH of the two allocations. A new probe needs MT5 connected;
check is offline and validates integrity, not freshness. Optional `--risk-budget-usd`
compares a user-specified combined scenario limit; it is not an approved execution
budget and does not include unknown costs. Keep example values as hypothetical.
Run only one P2 quote/history/report writer at a time; do not delete its lock.
All project workflows remain in [project_commands.md](project_commands.md).

Common failures: P2_MT5_CONNECTION_FAILED requires the intended terminal to be
open/connected; identity mismatch requires correct demo/USD/server settings.
P2_FEASIBILITY_CALCULATION_UNAVAILABLE means MT5 returned no calculation, not zero.
Invalid lot/grid/distance produces structural_issues and skips broker calculations.
Bad geometry/nonfinite numbers fail before connecting. P2_ALREADY_RUNNING means
finish the other writer. A report-integrity failure requires investigation/rebuild.

## Limits and next implementation

No actual bid/ask path or spread is supplied to this hypothetical example. The two
tariff rows do NOT compare total Standard versus Raw trading costs. Current quote,
freeze/stop placement, broker acceptance and future spread/slippage remain untested.
The [MetaQuotes margin function](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcmargin_py)
ignores existing positions/orders. Summing two standalone estimates is not a
portfolio margin/free-margin/reserve check. Netting allocation management remains
unimplemented; hedging mode alone does not prove two orders would be accepted.
The [profit calculation API](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcprofit_py)
returns a current-account estimate; it is not an executed fill or historical tariff.

Next: BIND_P2_BROKER_FEASIBILITY_TO_REPLAY_AND_SHADOW. Attach per-allocation money
calculations and explicit cost scenarios to source-bound signal replay with proper
privacy invalidation; add exposure/margin reserve and risk-policy inputs before
any execution gate. Then prospective paired shadow measurement. No training,
deployment or orders. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; existing P1 work is preserved.
