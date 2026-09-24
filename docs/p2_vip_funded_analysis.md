# VIP account-funded comparison: results and commands

25 September 2026. Owner requested comparing $100, $400 and $500 with fixed lots,
wide-stop alternatives and losing-only opposite replacement. This completes that
finite offline comparison; it does not activate replacement or change a demo account.

## Main finding

A larger balance alone does not make the earlier capital-unconstrained +$390.06
achievable. All balances retain the signed $50 pair-risk cap and $100 cumulative
loss budget. At assumed 10-second receipt delay:

| Starting balance | Current hold net / final equity | Losing-only replacement net / final equity | Filled pairs / win / loss |
|---|---|---|---|
| $100 | -$57.474 / $42.526 | -$57.474 / $42.526 | 8 / 5 / 3 |
| $400 | -$57.474 / $342.526 | -$57.474 / $342.526 | 8 / 5 / 3 |
| $500 | -$82.178 / $417.822 | -$82.178 / $417.822 | 3 / 1 / 2 |

$100 and $400 consumed $95.995 of the $100 gross-loss budget, leaving $4.005.
Profits do not replenish it: net loss $57.474 is DIFFERENT from consumed gross
losing-leg allowance $95.995. 367 later decisions reject remaining risk budget.
At $500 initial equity, SL capping is initially off. Current equity determines
later switching below/above $500; the rule is not frozen at starting balance.

No opposite replacement passed these funded cases. This does not disprove its
full-cohort opportunity advantage; it shows that the opportunity and current
account constraints do not lead to the same executable sequence. No automatic
strategy selection, account reset, loss-limit increase or deposit recommendation.

Original SL / split targets: at 10s, all three balances yield 3 pairs, 1 winning /
2 losing, -$82.178. Original SL / BOTH allocations at TP1: same counts, -$83.178.
Minimum lot is already 0.01: reduce-size-to-fit cannot produce a smaller valid
allocation, so wide original stops are rejected, not modified. There is no
single-allocation or 0.005-lot assumption hidden in the TP1-only results.

At 60s, current-cap hold/replacement nets are -$0.296 for $100/$400, -$1.196 for
$500; at 120s they are -$1.948 for $100/$400 and -$20.794 for $500. Replacement
remains inactive after account qualification. Do not select a better delay after
viewing results; these are fixed sensitivity probes, not actual measured latency.

Extra $1 per filled pair changes 10s current-policy results to -$65.474 at $100/
$400 and -$85.178 at $500. Five-times-margin stress does not change those current
policy totals, but BOTH $100 original-SL TP1-only rules breach equity/margin:
-$102.64 diagnostic net, -$2.64 minimum equity. Those scenarios are INVALID for
fundability. Broker liquidation/negative-balance protection is not simulated; this
negative path is not a claimed actual account liability or executable return.

## What was built and run

- `src/trading_app/p2/shadow/vip_funded.py`: offline event-ordered `replay` with
  balance/equity, lifetime loss budget, projected replacement-close costs, margin
  reservation, pending expiry/replacement, equity-driven SL threshold and TP1-only
  exits. It returns a reason for every signal and marks breaches invalid.
- `src/trading_app/services/p2_vip_funded.py`: `prepare` reuses validated independent
  paths; `build` checks saved settings/revisions/margin inputs and runs 90 fixed
  scenarios; `render` builds HTML/aggregate JSON. No native broker methods.
- `docs/p2_vip_funded_protocol.md`: frozen before results; no parameter search.
- `tests/test_p2_vip_funded.py`: 20 new tests, including $500 crossings, cumulative
  loss budget, projected costs, valid/invalid reversal, TP1 exits, pending state,
  margin stress, source expiry, future-path independence and a legacy replay match.

Actual inputs: June 26 2026 14:23:56 UTC to September 24 2026 14:23:56 UTC;
4,008 retained observations, 513 recognized signal snapshots, 19,218,796 saved
Exness ticks. Reused archive; no Telegram/MT5 login/download/order command.
54 primary cases = six policies x three balances x three delays. 36 stress cases =
18 extra-cost and 18 high-margin cases, both at 10s. All 90 scenarios completed.

ACTUALLY RUN: `python -m trading_app.services.p2_vip_funded`, then aggregate JSON
inspection. All 90 scenario decision counts sum to 513; pair counts and balances
reconcile. The initial verification assumption of zero margin breaches failed;
inspection correctly found the two invalid stress cases above, not a software
exception in the replay. The report labels their failure explicitly.
`python -m unittest discover -s tests -p 'test_p2_vip_*.py' -q`: 55 tests PASSED,
including the 20 new tests and relevant existing VIP regressions. No full project
suite or native execution drills this turn. Tests validate mechanisms, not edge.

## Limits and supplied wide-stop example

The owner example SELL 4257 / SL 4370 / TP1 4253 / TP2 4240 is not matched in the
frozen cohort. Its later price path was NOT evaluated. The arithmetic is $113 risk
per 0.01, $226 per pair before costs; original SL exceeds the unchanged $50 pair
cap at all three balances. TP1-only changes reward/holding duration, not that initial
risk. No conclusion that its capped SL actually hit before TP1/TP2 is asserted.

Current saved broker margin scaled by entry price is an explicit historical
assumption (saved per-leg margins approximately $2.13-$2.16); 5x is a sensitivity,
not measured historical HMR. Actual broker acceptance/partial fills/stop-out and
historical commission/swap are unknown. Bid/ask, 0.10 adverse slippage, source
revision/latency uncertainty and >60s/ambiguous-exit quote flags are retained.
A scenario without a breach is CONDITIONALLY feasible, not broker-certified.

Accounts start fresh with zero historical loss used. Actual demo balance/prior
losses remain untouched and may reject a different set. No lot tiers/DOUBLE LOTSIZE,
ML, P1 model work, order closing/reversal or deployment. Reports persist aggregate
counts/returns only; per-signal source rows are not exported into unmanaged files.
No .env edits or new dependencies; ICMarkets and commented Exness example blocks
remain unchanged. No controller restart needed. No current uptime claim was made.

## Exact commands (VS Code PowerShell)

Open this repository in VS Code; select existing `venv\Scripts\python.exe`.
The analysis and tests below were ALREADY RUN. Repeat is optional; viewing the
report does not require regenerating it. No new venv/install/PYTHONPATH needed.

```powershell
.\venv\Scripts\Activate.ps1
# Offline saved-data analysis; can coexist with the demo. Already run.
python -m trading_app.services.p2_vip_funded
# Open result, no analysis rerun needed.
Start-Process '.\data\p2\reports\vip_funded\index.html'
# Already run: new funded tests plus existing VIP regressions.
python -m unittest discover -s tests -p 'test_p2_vip_*.py' -q
```

Success: `status: COMPLETE`, `cases: 90`, `orders_sent: 0`; ignored output files
`data/p2/reports/vip_funded/summary.json` and `index.html`. There is no background
analysis watcher. Source/settings/margin errors stop the report, write a redacted
local diagnostic, and require checking consistent saved inputs. Retention can
change future cohort counts; never bypass checks to reproduce an old number.

Existing demo commands below were NOT run by this implementation. Start ONLY if
no controller is already running; otherwise use status in a second terminal.
Run continuously until stopped or a fault/guard pauses it; never start two copies.

```powershell
# MT5 must already be on the approved Exness DEMO; owner controls startup.
python -m trading_app.services.p2_demo_run run --terminal-path 'C:\Program Files\MetaTrader 5\terminal64.exe'
# Second terminal: read-only status. Check heartbeat freshness, mode and reasons.
python -m trading_app.services.p2_demo_run status
# Optional separate acceptance-report watcher; skip if already running.
python -m trading_app.services.p2_demo_acceptance --watch
# Open saved operational report (watcher command occupies its own terminal).
Start-Process '.\data\p2\reports\acceptance\index.html'
# Stop only when desired; existing broker positions/server SL/TP remain.
python -m trading_app.services.p2_demo_run stop
```

Watcher Ctrl+C stops only the watcher. Demo-terminal Ctrl+C stops that controller.
Do not run a separate Telegram recorder/history session concurrently with demo.
The new offline report needs neither `resume` nor a fresh account approval.

## Phase and subphase accounting

This work is a requested deterministic policy/funding refinement supporting
**Phase 2.1**, with results documentation feeding **2.2**. It is not a new numbered
phase or completion of operational acceptance. Last inspected acceptance artifact
was generated September 24 09:29:36 UTC: INSUFFICIENT_OBSERVATIONS. It is a dated
saved artifact, not a fresh uptime audit. P1's separately recorded next step is
preserved; P1 phase numbers must not be confused with this P2 table.

| Phase / subphase | Current status | Remaining |
|---|---|---|
| 1.1 Pending replay/policy | DONE | No new pending-policy study required |
| 1.2 Native pending lifecycle/tests | Implementation DONE | Actual operational evidence belongs to 2.1/2.2 |
| 2.1 Demo observation/reconciliation | IN PROGRESS; tooling exists | Real VIP fills/reconciliation; proposed guarded opposite replacement is an owner-requested refinement here, not implemented by this comparison |
| 2.2 Acceptance/P1 findings | Report tooling DONE; release NOT complete | 10 active market dates / target 10 reconciled pairs; PASS/FAIL/INSUFFICIENT and P1 findings handoff |
| 3.1 Dataset/readiness | Bounded v1/v2 attempts CLOSED NOT_READY | No approved training-ready dataset; no automatic new acquisition cycle |
| 3.2 Frozen ML question/features/splits | Protocols and v2 causal input preparation DONE | Resolved training labels/readiness unavailable; no model fit |
| 4.1 Candidates; 4.2 later test/selection | NOT STARTED, conditional on Phase 3 READY | At most two families / 12 total fits; not part of this change |
| 5.1 ML recommendations; 5.2 paired decision | NOT STARTED, conditional | Fixed 10-market-day shadow trial only if a model qualifies |
| 6.1 Approved ML policy; 6.2 controlled evaluation | NOT STARTED, optional | Separate approval and 10-market-day evaluation |
| 7.1 Linux/MT5 feasibility; 7.2 hosted recovery | NOT STARTED | After Phase 2; independent of ML, no VPS purchase authorized here |
| 8.1 Two accounts; 8.2 private accounting; 8.3 isolation | NOT STARTED | Isolated two-demo-account pilot and fee policy |
| 9.1 Release decision; 9.2 bounded real deployment | NOT STARTED / not approved | Operational, strategy, cost/risk evidence and explicit live approval |

## Next implementation and decision

The finite funded comparison is DONE. It provides no evidence that depositing
$400/$500 alone or TP1-only solves the problem under the current signed limits.
Do not silently expand or reset the $100 lifetime loss budget to recover the
capital-unconstrained ranking. Owner must explicitly decide any changed risk
budget and reset period; this turn requests no such change.

The proposed next CODE task is guarded losing-only opposite-market replacement
for a controlled demo experiment under Phase 2.1: validate the incoming signal,
close and confirm old allocations, reconcile ambiguous outcomes/restarts, recheck
post-close costs/margin/loss limits and protect against duplicate sends. Include
per-switch reports feeding 2.2. It remains UNIMPLEMENTED/INACTIVE and preserves all
limits unless separately changed. Under the current limits it may rarely qualify;
do not advertise it as a demonstrated account-profit improvement.

The discussed fixed four-week strategy trial is separate from Phase 2's existing
10-market-date/10-pair operational acceptance target. Starting a trial requires the
new rule actually deployed and its start/end recorded; no trial clock started here.
The wider roadmap, conditional ML cap, hosting and multi-user milestones remain.
Requested equity LOT tiers are pending and excluded from this fixed-lot comparison.
