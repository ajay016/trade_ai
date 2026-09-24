# Complete VIP signal and overlap analysis

25 September 2026. This corrects the earlier eight-pair, loss-budget-limited
comparison. That earlier account replay remains a funding experiment; it could
not establish that overlap policies were equivalent across three months.

## What was actually analyzed

Frozen source window: **26 June 2026 14:23:56 UTC to 24 September 2026 14:23:56 UTC**
(20:23:56 Dhaka on both dates). Existing 4,008 observations, 513 recognized signal
snapshots, and 19,218,796 saved Exness bid/ask ticks. No new Telegram/MT5 connection.
Every recognized snapshot receives an outcome or rejection; this does not certify
all other messages as non-signals. Original edits, delivery times and informal
management instructions may be missing.

The corrected opportunity experiment keeps evaluating after losses. It uses fixed
0.01 lots for TP1 plus 0.01 for TP2, current entry qualifications, original targets,
CAP_BELOW_500_V1 with constant reference equity $100, and 0.10 adverse entry/exit
slippage. It removes lifetime account depletion and margin funding only OFFLINE.
These are not returns achievable by a $100 account. Actual demo safeguards remain.
Commission/swap are a zero-cost scenario, with a separate extra-$1-per-pair check.

## Full-period results at assumed 10-second receipt delay

Counts below are signal pairs (two allocations), not individual MT5 positions.
Profit/loss counts classify combined pair P&L, including early replacement exits.

| Rule | Filled pairs | Profitable | Losing | Gross gains $ | Gross losses $ | Net $ | Maximum drawdown $ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hold one active pair | 278 | 231 | 47 | 1909.49 | 1742.22 | +167.26 | 227.96 |
| Every qualified signal, including overlaps | 365 | 291 | 74 | 2461.62 | 2530.43 | -68.81 | 340.50 |
| At most two pairs, shared $50 initial risk | 287 | 237 | 50 | 2008.78 | 1764.62 | +244.16 | 227.96 |
| At most three pairs, shared $50 initial risk | 288 | 237 | 51 | 2008.78 | 1774.92 | +233.87 | 227.96 |
| Replace on qualified opposite market signal | 297 | 244 | 53 | 2010.71 | 1634.87 | +375.84 | 215.78 |
| Replace on opposite market signal only while losing | 296 | 244 | 52 | 2016.85 | 1626.79 | +390.06 | 215.78 |

Independent capped paths: 291 both-target outcomes, 52 SL-before-TP1, 22 TP1-then-SL.
All 513 assessed: 365 filled, 148 not filled/rejected (125 entry-distance, 12 unfilled
LIMITs, 4 unsupported entry kinds, 3 missing targets, 2 missing entry quotes, 1 stale
saved revision, 1 non-resting LIMIT). No unresolved filled pairs in this dataset.
The unlimited-overlap diagnostic reached six simultaneous pairs and $178.34 initial
risk. It is not an approved execution mode.

One-pair skipped-overlap opportunities independently include 59 winning and 26 losing
filled pairs, net -$239.65, plus six unfilled pending opportunities. Portfolio deltas
also include different pending replacement behavior, so they are not identical to
this subset's P&L.

## What opposite replacement actually did

Losing-only replacement closed 12 old pairs early. Nine would eventually have lost,
but THREE would eventually have won. Early exits total -$155.24 versus -$318.80 if
those same old pairs continued naturally: $163.56 exit-only improvement, before
counting the replacement trades. Later opposite signals do not prove an old trade
will inevitably hit its SL. Always-opposite replaced 14 pairs: nine eventual losers
and five eventual winners; its exit-only improvement was $137.02.

Replacement decisions use only current quote, opposite direction, current floating
P&L and occupied exposure. Incoming signals must first qualify. Resting LIMIT signals
do not forcibly close active positions. Bounded rules keep one pending instruction;
new qualified candidates may replace it. No future outcome selects an entry.

## Robustness, capital and costs

| Assumed delay | Hold one pair net $ | Opposite net $ | Opposite while losing net $ |
|---|---:|---:|---:|
| 10 seconds | 167.26 | 375.84 | 390.06 |
| 60 seconds | 104.75 | 293.61 | 365.62 |
| 120 seconds | -99.32 | 291.89 | 257.20 |

The replacement family beats holding across these delays, but losing-only is not
best at 120 seconds. Later-30-day totals: hold $196.70, losing-only $244.78; bounded
two-pair $273.61. No universal winner across every slice.

The predeclared 1,000-resample paired-week improvement interval for losing-only is
[-$59.33, +$590.38]; all alternatives' intervals include zero. None meets the whole
frozen admission criterion. These are exploratory comparisons, not an untouched
validation test or proof of future profitability. The finite analysis pass is done;
do not keep tuning this cohort until a desired result passes.

Lowest cumulative liquidation P&L was **-$199.22** for hold and both replacement
rules. A $100 account cannot fund that whole path, even before margin. Drawdown is
not the same as net loss from the initial balance. The actual account's risk/loss
rules can reject trades, so these rankings must not be presented as actual returns.
With an additional $1 charge per entered pair: hold -$110.74, losing-only +$94.06.
These charges are sensitivity assumptions, not verified broker costs.

56 independent pairs, 33 hold pairs and 35 losing-only pairs have >60-second holding
gaps or conflicting exit-millisecond quotes. Excluding flagged pairs descriptively
leaves hold +$140.27 and losing-only +$356.10. This cannot repair missing paths;
replacement pairs conservatively inherit the natural path's coverage flag.

Original-provider-SL independent diagnostic: 295 winners / 70 losers, net -$30.52,
versus capped-SL -$68.81. Thus capping was $38.29 WORSE on this complete independent
cohort, despite looking better in the old funding-limited run. Owner-approved cap
has not been silently changed. Relaxing entry distance with original SL gives
461 filled pairs / +$28.79; this is a separate diagnostic, not an approved policy.

## Code, reports and verification

- `src/trading_app/p2/shadow/vip_opportunities.py`: deterministic independent paths,
  event-ordered portfolios, pending reservations, replacement, drawdown and counts.
- `src/trading_app/services/p2_vip_complete.py`: saved-input validation, 3 independent
  diagnostics, 18 portfolio/delay cases, temporal/cost/quality checks, HTML/JSON.
- `docs/p2_vip_complete_protocol.md`: comparison and admission rules frozen before
  the corrected result. No new fit or parameter search.
- `tests/test_p2_vip_opportunities.py`: 14 tests, including 30 seeded buy/sell price
  paths compared with the existing simulator, SL chronology, future-outcome
  independence, pending expiry/replacement, loss continuation and exposure.
- `tests/test_p2_vip_complete_report.py`: 3 tests for chronological cohorts, paired
  week deltas and report labels/escaping.

ACTUALLY RUN: corrected analysis successfully completed using the saved inputs;
aggregate JSON inspected and HTML regenerated. Both targeted suites passed, 17 tests
total. No full P2 regression rerun this turn; no execution code changed. Software
checks validate these mechanisms, not strategy profitability or broker acceptance.

Aggregate report: `data/p2/reports/vip_complete/index.html` and `summary.json`.
Detailed per-signal rows were calculated in memory. The active controller owns the
source writer lock, so publishing the private detail cache was skipped
(`private_details_saved: false`). The aggregate report is still saved. No controller
stop is needed to inspect it. When the controller is already stopped, a later run
may publish details to the existing privacy-managed `vip_study` cache; do not delete
locks or interrupt execution just to publish that cache.

## Commands (VS Code PowerShell, existing venv)

Select `venv\Scripts\python.exe` in VS Code. No .env edits or new dependencies.
Both ICMarkets and Exness example blocks remain unchanged.

```powershell
.\venv\Scripts\Activate.ps1
# Already run successfully; optional repeat. Offline, no orders or connections.
python -m trading_app.services.p2_vip_complete
# Open the saved aggregate report; no rerun is needed to view it.
Start-Process '.\data\p2\reports\vip_complete\index.html'
# Already run: test paths/decisions and summary/report generation.
python -m unittest discover -s tests -p 'test_p2_vip_opportunities.py' -q
python -m unittest discover -s tests -p 'test_p2_vip_complete_report.py' -q
# Read-only status for the existing controller, in a SECOND terminal.
python -m trading_app.services.p2_demo_run status
```

Success: summary JSON and HTML, 513 recognized snapshots for this retained frozen
cohort, 18 cases and explicit candidate checks. `private_details_saved: false` with
an active controller is expected. Settings/cohort-change errors require inspecting
the local diagnostic log and rebuilding from consistent saved inputs, not bypassing
checks. Retention/deletions can change later rerun counts; old counts are not fixed
configuration requirements. No repeat backfill is needed.

The already running demo requires no restart for this analysis. Its existing start
command is below ONLY when no controller is running; do not launch a second copy.

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path 'C:\Program Files\MetaTrader 5\terminal64.exe'
# Stop only when YOU want to stop the controller (server positions remain).
python -m trading_app.services.p2_demo_run stop
```

## Conclusion and finite next step

Reject blind overlap as the preferred policy on this evidence. Controlled opposite
replacement is the strongest observed family, but it has not passed the frozen
promotion criterion and cannot solve the $100 funding problem. Current execution,
approved stop cap and lots remain unchanged. No ML, live orders or demo submissions.

Next implementation recommendation within existing Phase 2: add a read-only
counterfactual comparison of HOLD versus OPPOSITE_IF_LOSING using incoming VIP
receipts, with the ACTUAL account risk/margin/loss constraints, logging each switch
and its later paired outcome. This is one concrete decision comparison, not another
open-ended model search. Do not automatically promote it from retrospective total
alone. Requested equity sizing remains separately pending; nine delivery phases
and P1's saved next step are preserved. No new ML phase or hosting purchase.
