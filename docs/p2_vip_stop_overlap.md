# VIP stop cap and 90-day overlap study

## Corrected full-cohort VIP overlap analysis — 25 September 2026

The previous eight-pair funding replay did not establish overlap equivalence.
Completed all 513 recognized VIP snapshots, June 26–September 24, using 19,218,796
saved Exness ticks. At 10s: hold 231 winning/47 losing pairs, +$167.26; every qualified
signal 291/74, -$68.81; two shared-risk pairs +$244.16; three +$233.87; opposite
replacement +$375.84; opposite only while losing 244/52, +$390.06. Opportunity totals
remove funding depletion OFFLINE; minimum path -$199.22 prevents a $100-fundability
claim. No rule passes the full predeclared robustness criterion; no execution change.
12 losing-only switches cut nine eventual losers and three eventual winners.
Full independent capped SL is $38.29 worse than original SL; owner cap unchanged.

Details, limits, files and commands: [p2_vip_complete_analysis.md](p2_vip_complete_analysis.md).
Aggregate report `data/p2/reports/vip_complete/index.html`; private row publication
skipped while controller owns lock. Analysis actually run, JSON inspected; 17 targeted
tests passed (including 30 seeded reference price-path comparisons). No MT5/Telegram
connection, order, ML, .env edit or controller stop/restart. Existing nine phases and
P1 next step preserved. Next recommendation: one actual-account-constrained,
read-only HOLD/opposite-if-losing counterfactual within Phase 2; equity LOT tiers
remain pending. Old monetary wallet replay is separate, not a full-cohort ranking.

24 September 2026. Owner authorized clipping an over-cap SL below $500 equity,
requested VIP history/overlap analysis, and authorized stopping the running demo.

## Implemented execution rule

CAP_BELOW_500_V1 applies to NEW pairs only, both market and LIMIT entries.
At current verified equity below $500, retain the provider SL if combined estimated
stop risk fits $50. Otherwise move it toward entry until both 0.01-lot allocations
plus the existing $1 cost buffer fit $50. Round toward entry to a valid broker tick.
SELL LIMIT 4273 / provider SL 4300 becomes SL 4297.50 on both allocations.
For market orders use the executable quote plus the existing adverse-entry buffer.
At equity >= $500, preserve the provider SL and keep enforcing the existing caps.
If equity subsequently falls below $500 the clipping rule applies again.

Freeze the chosen SL for both legs before submission. Persist provider SL,
effective SL, equity and policy alongside each request. Existing positions/pending
orders are not modified. A broker/loss/margin/quote rejection can still prevent
entry. The $50 number is an estimate, not a guaranteed maximum realized loss:
stop gaps, fills and actual charges can differ. Original TP1/TP2 remain.

The signed additive policy binds the existing account and settings. Revalidate
it before native sends; retain original account/loss anchors, attempts and rehearsal.
No risk-budget reset, cap increase or real-money permission. The requested equity
LOT tiers remain a separate next implementation; sizing is still 0.01 + 0.01.

## Actual work and results

Owner-authorized stop completed at 14:22:51 UTC (20:22:51 Dhaka), flat with no pending
orders at that snapshot, balance/equity $79.53 and old actual loss $20.47.
No assistant order submissions, position closes or pending cancellations.

Requested window: 26 June 14:23:56 UTC through 24 September 14:23:56 UTC (90 days).
Accessible backfill reached that boundary after 41 pages, retaining 4,008 message
observations. First attempt hit a transient source error after 30 pages; resumed
from the saved cursor with slower pacing. All history is HISTORICAL_BACKFILL;
source publication/edit time is separate from actual retrieval time. Missing edits,
deletions, inaccessible history and unsupported formats remain unknown.

Selected 513 parsed NEW_SIGNAL snapshots; three lack the required TP1/TP2 pair
and are explicitly rejected in replay. This does not certify all messages/signals
were supported. Reused the independent Exness archive and downloaded recent quotes
only; 19,218,796 ticks cover the requested window. No independent-year re-download.

Each scenario starts at hypothetical $100, fixed 0.01 + 0.01, uniform 10-second
arrival after retained publication/edit, $50 pair risk, $100 persistent gross-loss
budget. No daily reset or hypothetical account top-ups. Near-endpoint LIMIT orders
expire after one hour. Current contract/stops and price-scaled current margin are
assumptions; historical bid/ask and 0.10 adverse exit slippage are included. Commission
and swap are assumed zero. Broker rejects, stop-out and asymmetric pending fills
are not simulated. Informal provider management updates are not applied.

| Scenario | Entered pairs | Profitable / losing pairs | Simulated net USD | Maximum drawdown USD |
|---|---:|---:|---:|---:|
| Original SL, one pair | 3 | 1 / 2 | -82.178 | 87.148 |
| Capped SL, one pair | 8 | 5 / 3 | -57.474 | 74.028 |
| Capped SL, up to two pairs, shared $50 risk cap | 8 | 5 / 3 | -57.474 | 74.028 |
| Capped SL, up to three pairs, shared $50 risk cap | 8 | 5 / 3 | -57.474 | 74.028 |
| Capped SL, qualified opposite-market replacement | 8 | 5 / 3 | -57.474 | 74.028 |

All entered legs closed in these runs; floating P&L zero. Capped policy: 11 TP leg
exits, five SL exits, $95.995 cumulative gross losses and $38.521 gains. Only $4.005
of the $100 loss budget remains, so many later signals cannot qualify. Original
policy gross losses $86.326. Profits do not replenish this cumulative budget.
125 signals fail entry distance; two lack a timely quote; four have unsupported
entry kinds; three lack TP1/TP2. Full decisions are in the report JSON/HTML.

The cap improved this conditional historical total by $24.704, but neither policy
was profitable. Overlap policies never exceeded one filled pair: shared risk and
funding constraints prevent extra entries; this is NOT proof overlaps never help.
Do not increase exposure just to manufacture a better backtest. Keep one-pair demo
execution. No overlap policy was promoted. The study is exploratory, not ML or
out-of-sample proof. Two original-policy pairs and three capped-policy pairs span
quote gaps over five seconds; largest holding gaps 5.265s and 8.238s respectively.
Unobserved touches cannot be excluded. Archive-wide missing coverage is not called
an outage or deletion. No claim of all 513 signals actually being traded.

## Commands (VS Code / existing venv)

Select venv\Scripts\python.exe in this repository. ALREADY RUN: stop, bounded VIP
history acquisition, recent quote download, five-case replay, adopt-stop-cap and
account report refresh. Do not repeat the download/adoption. The controller is
STOPPED; owner starts it when ready. No .env edits required; both broker example
blocks unchanged. One trading terminal only:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Second terminal, read-only status; stop only when wanted:

```powershell
python -m trading_app.services.p2_demo_run status
# Expect fresh heartbeat, DEMO_EXECUTION, orders_enabled true,
# pending_policy PENDING_V1, stop_policy CAP_BELOW_500_V1.
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
# Optional acceptance watcher (one separate reporting process):
python -m trading_app.services.p2_demo_acceptance --watch
# To stop trading: Ctrl+C in the trading terminal, or:
python -m trading_app.services.p2_demo_run stop
```

Open the saved study BEFORE restarting collection:

```powershell
Start-Process ".\data\p2\reports\vip_study\index.html"
```

Detailed source-derived reports are invalidated on journal changes/deletion/retention,
so this HTML may disappear after recording resumes. Aggregate findings above remain.
To regenerate with saved inputs while the recorder/controller is stopped:

```powershell
python -m trading_app.services.p2_vip_study
```

Implemented acquisition commands, already run, not needed again now:

```powershell
python -m trading_app.services.p2_vip_history
python -m trading_app.services.p2_vip_study --download-recent
python -m trading_app.services.p2_demo_run adopt-stop-cap
```

A process-lock error means another recorder/controller owns the session: do not
run a second instance. Missing/changed/expired source or quote metadata requires
review, not bypassing binding checks. A risk/margin rejection may remain after
clipping. A genuine unknown fill still halts for reconciliation rather than retry.
No guarantee of error-free operation, fills or profitability is implied.

## Code and validation

- p2/demo/stop_cap.py: capped_stop computes directional, tick-safe effective SL.
- p2/demo/engine.py: select once, freeze across legs, persist stop_audit; existing
  deterministic checks and partial-fill handling remain authoritative.
- p2/demo/controller.py and native_broker.py: opt-in policy wiring, status and
  signed-policy guard before sends.
- services/p2_demo_run.py: adopt-stop-cap saves account-bound policy while stopped;
  future normal run commands load it. No changed settings digest/loss reset.
- services/p2_account_report.py: distinguish last-run and next-run stop policy.
- services/p2_vip_history.py: bounded, resumable existing-session VIP acquisition,
  privacy/access checks, original chronology, no executions.
- services/p2_vip_study.py: fixed cohorts, archive hashes, matched policy comparisons,
  margins/coverage assumptions, all-signal decisions and private report.
- p2/shadow/day_audit.py: optional offline clipping and limited overlap scenarios;
  no execution-policy change. p2/storage/live_report_cache.py invalidates VIP report.
- tests/test_p2_stop_cap.py, test_p2_vip_history.py, test_p2_vip_study.py cover
  boundaries, freezing, native-shaped market/pending orders, no duplicate retries,
  signed policy, bounded source acquisition, aggregate exposure, chronology and privacy.

ALREADY RUN: full P2 regression, 758 tests passed (47.175s). Following report/metadata
refinements, seven VIP-study tests, two history tests and six account-report tests
passed. Real saved JSON/HTML totals, individual results and quote-gap sizes inspected.
No real capped order was placed; fake broker tests do not establish strategy returns.

```powershell
python -m unittest discover -s tests -p "test_p2_stop_cap.py" -q
python -m unittest discover -s tests -p "test_p2_vip_history.py" -q
python -m unittest discover -s tests -p "test_p2_vip_study.py" -q
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Next: owner restarts capped VIP demo; observe actual acceptance and costs within
Phase 2. Implement the previously requested equity lot schedule separately. Further
overlap changes require evidence and explicit risk bounds, not blanket acceptance.
The nine-phase roadmap remains; this comparison neither opens an unlimited ML
cycle nor authorizes a Telegram/P1 training-data join. P1 work and next step preserved.
