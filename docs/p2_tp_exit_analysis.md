# TP1 versus TP2: full-cohort decision study

25 September 2026. Owner requested selective TP1 exits for distant TP2/wide SL,
and a bounded ML path. The previous 3/8/8 account-funded replay did not answer
this strategy question. This report does: it evaluates the entire eligible cohort
without cumulative account losses suppressing later observations.

## Scope and measured outcome

Existing VIP window June 26 2026 14:23:56 UTC through September 24 2026 14:23:56 UTC;
4,008 observations, 513 recognized snapshots, 19,218,796 saved Exness bid/ask ticks.
No new source acquisition, broker connection or process control. Fixed 0.01 + 0.01,
ORIGINAL provider SL, no stop clipping or stop move, independent signal paths.
Current entry/quote/spread/geometry checks remain; $50 risk, cumulative loss,
margin funding and overlap exclusion do NOT remove research opportunities.

At 10s assumed receipt delay, all 513 assessed: 365 filled, 148 nonfill/rejection.
Reasons: 125 entry-distance, 12 unfilled LIMIT, 4 unsupported kinds, 3 missing TP1/2,
2 unavailable quotes, 1 stale saved revision, 1 non-resting LIMIT. No filled unresolved
outcomes in this saved run. Full-table P&L includes losses BEFORE TP1.

| Exit policy, 10s entry | Winning / losing pairs | Closed-pair net USD | Difference vs original split |
|---|---|---:|---:|
| Original TP1/TP2 split | 295 / 70 | -30.523 | 0 |
| Both targets pre-set at TP1 | 316 / 49 | -120.670 | -90.147 |
| Observe TP1, close remaining after 1s | 316 / 49 | -108.160 | -77.637 |
| Observe TP1, close remaining after 5s | 316 / 49 | -105.405 | -74.882 |
| TP2/TP1 distance >=4, reactive 1s | 297 / 68 | -142.219 | -111.696 |
| Same ratio AND pair risk >$50, reactive 1s | 295 / 70 | -30.523 | 0 (no qualifying closes) |
| Remaining TP2 >=4 ATR and weak momentum, reactive 1s | 295 / 70 | -76.506 | -45.983 |

A higher win count did not produce a better monetary result. Blanket TP1-only and
the predeclared simple distance/momentum rules did not improve the baseline.
The 30 comparisons are ten policies (two precommitted + four rules at each of two
reaction delays) at entry delays 10/60/120s. Split vs precommitted TP1-only totals:
60s +8.791 vs -67.686; 120s -173.821 vs -185.892. Reactive alternatives and paired
same-case totals are in the page. No threshold tuned after seeing these results.

These results isolate EXIT choice with original stops and independent opportunities.
They are not the earlier capped-SL/opposite-replacement portfolio yielding +390.06;
they also are not fundable account returns, trading approval or a deposit recommendation.
Commission/swap are zero assumptions with separate $1-per-closed-pair sensitivity;
bid/ask and 0.10 adverse slippage are included. Actual broker acceptance is unknown.

## The cases the owner was concerned about

- 295 reached both targets; 49 hit original SL before TP1; 21 hit TP1 then original SL.
- 74 eventual TP2 winners revisited entry after TP1. This supports caution about
  blindly moving the second allocation's SL to entry; no move was added here.
- Four original TP2 winners would lose the second allocation under the existing
  capped-stop diagnostic. Three of those hit the cap before even reaching TP1.
- Median entry-to-TP1 10.470 minutes (90th percentile 82.290); TP1-to-TP2 among
  295 winners 1.031 minutes (90th percentile 45.564). Among 21 TP1-then-SL cases,
  median TP1-to-SL 108.279 minutes (90th percentile 452.440).
- No filled signal in this cohort has original entry-to-SL distance >=50 price
  units. In particular, the supplied 4257/4370 example is not represented. Do not
  claim this comparison resolves $113-stop trades or every future VIP format.

Entry-time group TP2/TP1 distance 2 to <4 contains 35 filled signals and shows
+$80.929 for precommitted TP1-only versus split. The >=4 group contains 19 filled
signals and shows -$110.871. Among the 14 >=4 cases actually reaching TP1, reactive
closing helped two but hurt twelve. Distance alone is not a monotonic predictor.
The favourable 2-to-4 group is an exploratory lead from an inspected dataset,
not permission to add that rule after the fact or label it a validated strategy.

60 filled paths have >60-second gaps or conflicting exit ticks. On the remaining
305, precommitted TP1-only minus split is -$183.960 and reactive 1s is -$175.143.
This descriptive exclusion cannot repair paths or remove selection bias. Source
edits/true receipt times may be unavailable; backfill never impersonates live capture.

## What a reactive decision means

At the first observed TP1 tick, compute features using ONLY that tick and earlier
history. The model/rule cannot promise the price of an earlier TP1 touch. A close
request is simulated at the first executable quote after 1s or 5s (at most 2s later).
If broker SL/TP2 executes before or at that quote it takes priority. Missing quote
means unresolved, not a fabricated profit or silent HOLD. There are 21 server exits
before the 1s reaction and 53 before the 5s reaction in the 10s-entry run.

Available features: entry TP2/TP1 distance ratio, original SL distance, remaining
TP2 distance/ATR14, direction-signed 5-minute return, time to TP1, adverse movement
before TP1 and current spread. ATR/return use 15 consecutive valid COMPLETED M1
bars, existing 5s coverage/ambiguous-close checks; no incomplete/future bar.
Missing volatility is missing, not zero or an inferred weak market.

## ML readiness: implemented preparation, NOT a trained model

The new exit question has its own frozen protocol; prior hold/replace ML v1/v2
remain unchanged. There are 314 potential decisions with an allocation remaining
at TP1 (two hit TP1/TP2 simultaneously), 314 resolved paired alternatives, 252
feature-complete/quality-unflagged rows and 233 connected outcome-interval clusters.
Of the 252: closing better 11, holding better 228, ties 13. These are NOT 252
independent samples; interval clusters are a dependence diagnostic, not proof.

Exit-v1 preparation ends NOT_READY for training:
1. This historical period's outcomes have already been inspected. Later calendar
   slices here are descriptive, not a genuinely untouched ML evaluation set.
2. Provider-derived selection/levels/timing are not an independent broker-only
   dataset; training eligibility remains unestablished under the existing project
   data plan. No training-eligible provenance is invented.
3. New exit-specific split/sample/cost criteria must be frozen before fitting;
   prior hold/replace thresholds cannot silently stand in for a different question.

This is a completed bounded readiness result, not an automatic extra acquisition
cycle or endless tuning. No model was fitted. The future cap remains two families
(logistic and small gradient boosting) and at most 12 fits if Phase 3 becomes READY.
A high classification accuracy from always HOLD would not establish useful selection.
Causal features and outcomes are calculated in memory for analysis; only aggregate
results persist outside the source-managed caches. No raw training table exported.

## Files and verification

- `src/trading_app/p2/shadow/tp_exit.py`: `Context.at` provides completed-bar inputs;
  `features` stops at TP1; `choose` implements frozen hypotheses; `reactive` handles
  latency/server exits; `summarize`, `bins`, `readiness` generate paired evidence.
- `src/trading_app/services/p2_tp_exit.py`: validates saved source/settings, reuses
  existing opportunity paths, builds 30 comparisons and the HTML/JSON report.
- `docs/p2_tp_exit_protocol.json`: frozen question, hypotheses, bins, scope and
  future ML limits; no runtime execution configuration.
- `tests/test_p2_tp_exit.py`: 17 new tests, including pre-TP1 losses, reaction prices,
  SL/TP2 races, unknown quotes, SELL ask-side, missing context, future-path/bar
  independence, unresolved denominators, paired identity and report escaping.

ACTUALLY RUN: real report build completed; saved JSON inspected, all 30 policy
counts and profit/loss sums reconciled. Each delay accounts for all 513 snapshots;
filled counts 365/284/270 are entry-qualification changes, not account-budget cutoff.
17 new tests passed; 55 existing VIP tests passed (72 total). No full project/native
execution regression rerun, because no execution code changed. Software tests do
not establish strategy profitability or an error-free trading system.

## Commands now (VS Code PowerShell)

Open the repo in VS Code and select existing `venv\Scripts\python.exe`. No new
venv, editable reinstall, PYTHONPATH or .env edits. Both broker example blocks unchanged.

```powershell
.\venv\Scripts\Activate.ps1
# ALREADY RUN successfully. Optional saved-data regeneration; no broker connection.
python -m trading_app.services.p2_tp_exit
# View the already-generated page; no rerun needed.
Start-Process '.\data\p2\reports\tp_exit\index.html'
# ALREADY RUN: 17 new tests and 55 relevant existing tests.
python -m unittest discover -s tests -p 'test_p2_tp_exit.py' -q
python -m unittest discover -s tests -p 'test_p2_vip_*.py' -q
```

Expected `status: COMPLETE`, `ml_status: NOT_READY`, `training_fits: 0`, `orders_sent: 0`.
NOT_READY is the research result, not a command failure. Outputs in ignored
`data/p2/reports/tp_exit/{summary.json,index.html}`. Settings/cohort changes, missing
files or invalid prices stop with a redacted diagnostic in `data/p2/logs`; never
bypass consistency checks to force a previous result. Retention can change later counts.

Existing demo commands below were NOT run in this turn. No restart is needed for
this offline-only addition. Start only if there is NO existing controller instance:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path 'C:\Program Files\MetaTrader 5\terminal64.exe'
# Read-only status from another terminal:
python -m trading_app.services.p2_demo_run status
# Optional separate acceptance watcher, only if one is not already running:
python -m trading_app.services.p2_demo_acceptance --watch
Start-Process '.\data\p2\reports\acceptance\index.html'
# Stop only when desired; broker positions and server stops remain:
python -m trading_app.services.p2_demo_run stop
```

Ctrl+C stops the process in that terminal. The offline report can coexist with
demo; do not start a separate Telegram recorder/history session. No watcher or
new background job was started by this task; no fresh controller uptime claim.

## Phases, conclusion and next work

This is a Phase 2.1 deterministic policy research refinement feeding 2.2 findings,
AND a bounded new exit-question preparation under 3.1/3.2. It does NOT complete
Phase 2 release, Phase 3 READY, or Phase 4 training. No new numbered subphase.

| Phase/subphase | Done | Left |
|---|---|---|
| 1.1 pending replay; 1.2 native pending lifecycle | Implementation complete | Actual lifecycle evidence feeds 2.1/2.2 |
| 2.1 observation/reconciliation | Tooling and this full-cohort exit comparison | Operational observations; guarded opposite replacement remains unimplemented |
| 2.2 acceptance/P1 findings | Report tooling and documented findings | 10 market-date / 10 completed-pair acceptance and final P1 handoff; no new PASS |
| 3.1 eligibility/readiness | Prior hold/replace v1/v2 closed NOT_READY; new exit-v1 readiness inspected | Eligible dataset and genuinely unexamined evaluation period |
| 3.2 frozen question/features/labels/splits/criteria | Exit-v1 question, causal features, paired outcomes and fixed baseline protocol implemented | Training/evaluation split, independent sample and cost criteria before any fit |
| 4.1 candidates; 4.2 untouched evaluation | Not started; zero fits | Conditional on Phase 3 READY; two families / at most 12 fits |
| 5.1 advice; 5.2 paired ML shadow decision | Not started | Conditional 10-market-day shadow |
| 6.1 ML demo policy; 6.2 evaluation | Not started, optional | Approval and bounded demo; no automatic promotion |
| 7.1 Linux/MT5 feasibility; 7.2 hosted demo | Not started | Can follow operational Phase 2 independently of ML |
| 8.1 two accounts; 8.2 private accounting; 8.3 isolation | Not started | Two-demo-account pilot, fee policy and isolation tests |
| 9.1 live release decision; 9.2 bounded deployment | Not started/approved | Reconciled evidence and explicit real-money approval |

Conclusion: keep TP1/TP2 splitting as the baseline; no tested selective-close rule
justifies promotion. Do not discard the 21 useful close cases or the clipping harm,
but do not let hindsight choose those cases. Original-SL policy in this experiment
does not remove the owner-approved capped-stop policy from the running demo.

The next proposed execution implementation from existing Phase 2.1 remains guarded
losing-only opposite replacement (qualification, confirmed close, reconciliation,
post-close risk recheck, duplicate protection) as a controlled demo experiment;
selective TP1 exits stay inactive. This exit result is not a replacement study or
permission to widen risk. Current funded constraints still apply.

For ML specifically, next is Phase 3.1/3.2 eligible fresh evaluation data plus a
frozen exit-specific sample/split/cost protocol, before Phase 4. No fit may be
advertised as independently validated on the already-inspected three-month period.
No automatic extension or collection job was started. The proposed four-week
strategy trial has not started and does not replace operational Phase 2's
10-market-date/10-reconciled-pair target. Equity lot tiers remain pending.
P1's recorded next step and unrelated dirty work are preserved.
