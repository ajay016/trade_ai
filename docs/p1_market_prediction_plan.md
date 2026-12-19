# P1 continuous market prediction — plan of 5 December 2026

**19 December:** Preserved forecast work. The current local experiment is
[strategy-first Batch 1](p1_strategy_shapes.md), with its own phase numbers.
This does not reopen prior outcomes or change the protocols below.

## December 5 refinement: bounded missing-concept screen M1–M3

Owner requested research and tests of missing chart concepts, especially liquidity
sweeps and order blocks. This adds a finite Phase2 feature-family experiment,
not an execution change or a new promise of profitable prediction. See
`p1_chart_concept_screen.md` for research sources, exact definitions, commands,
limits and results. Previous negative comparisons stay negative and unchanged.

- M1 DONE: audit of current feature allowlist and research into missing concepts.
- M2 DONE: causal M5/M15/H1 sweep/reclaim, OB/FVG proxies, MACD/DMI/ADX/stochastic,
  candle interactions and tick-activity features; no actual hidden-order claims.
- M3 DONE, NEGATIVE: seven configurations, shared chronological FIT/CAL/VAL,
  15/60/240-minute targets, primary60, 315 nominal estimator fits, 45-minute cap,
  two numerical threads, no tuning or final-test access. Test each family and
  the combination against existing GRAPH and a common-metadata control.

Completed attempt02:315 real fits/108 cells in1,499.45s. Primary60-minute15,823
rows: best new direction score52.23% (ZONES) vs simple CAL baseline52.26%; all
new endpoint errors worse than zero-change. No family meets combined/incremental
criteria. Four-hour ALL accuracy improves descriptively, but endpoint and
probability errors still fail simple references; no horizon switch after results.
Attempt01 remains incomplete after105 fits/Windows rename denial;02 changed only
new cell publication with bounded retry.24 focused tests pass; broad legacy suite
has unresolved intermittent directory-rename PermissionErrors. See the guide.

This is a screen of specific operational definitions, not every possible chart
technique. Unavailable order-book/actual-volume/options/event-arrival data are
not invented from candles. Unsupported results stop this screen; a passing
candidate needs separately frozen confirmation, not immediate trading approval.
S2's previously frozen 7200-second cap/artifact remains unchanged/incomplete.
No automatic budget increase, restart or joining of P2/Telegram data is authorized.

Phases1 and the original Phase2 comparisons/C1–C3 remain completed. S1 and S2.1
engineering remain completed; real sequence training S2.2 and evaluation S3 are
not complete. Phases3 (final evidence),4 (rolling read-only forecasts),5 (separate
trading usefulness) remain conditional and incomplete. No P1 approved model.

Next decision: close M without retuning. S2.2/S3 remain the preserved alternative
experiment, pending a separately approved compute remedy. Do not automatically
expand its cap or append M features. No new collection or user command is needed
to reproduce this screen's already saved result; use `inspect`.

## Ownership and priority

This chat owns ML market-prediction research; another chat owns Telegram execution.
Do not edit Telegram execution, change risk/configuration, operate demo trading,
switch the terminal account, or change the existing Windows collector/task here.
No P1 model is approved for trading. No direct model-to-order connection.

This owner-approved sequencing refinement supersedes the *next-step ordering* in
the September six-phase roadmap, not the product blueprint or frozen artifacts.
Prediction is first: direction, movement magnitude/range and uncertainty, refreshed
as new candles arrive. Close/HOLD, TP/SL geometry and execution are later tasks.
Do not wait for complete lifecycle assembly to run forecasting experiments.

## Evidence already available

- Chart features, causal swing/channel measurements and independent setup states
  are implemented and built on bound ICMarkets Standard XAUUSD history.
- `outcomes.price_paths()` already supplies cost-independent BID endpoint/up/down
  movements. These are not executed trades, P&L, or predicted values.
- The inherited data is explicitly PREVIOUSLY_INSPECTED_DEVELOPMENT_ONLY. Later
  chronological validation can measure development generalization but is not an
  untouched final test. Do not relabel inspected data as a holdout.
- The P2 close/HOLD experiment and Windows holdout collector answer a different
  question. Preserve their frozen records and reserved outcomes; do not join them
  into this dataset or wait for them to finish before P1 development experiments.
- No predictive advantage follows from data quality tests or successful assembly.

The current experiment uses existing ICMarkets history for a concrete starting
point, not an exclusive broker policy. Other accessible free MT5 sources can add
dates or cross-feed robustness in separately versioned data. Do not postpone this
experiment to collect them, switch P2's terminal, or count same-date broker copies
as independent training/test history. Results initially apply to the bound feed.

## Finite phases and subphases

### Phase 1: prediction data (completed)

1.1 Reuse audited historical features and price-only answers. No new acquisition
required to begin development. IMPLEMENTED AND BUILT.

1.2 Assemble at five-minute checkpoints for 15/60/240-minute horizons; primary60.
Keep BASIC, GRAPH and SETUP feature groups identifiable. H4/D1 and unavailable
context stay missing, never synthetic. IMPLEMENTED AND BUILT.

1.3 Persist separate feature, target and chronological admission matrices, with
source hashes, missingness, masks, horizon counts and tests. All horizon labels
at a checkpoint share one role per fold. IMPLEMENTED, BUILT AND VERIFIED:
199,353 checkpoints,20 folds;36 new tests and152 related P1 tests pass. Actual
counts/limitations/independent checks are recorded in
`p1_market_prediction_dataset.md` and the shared handoff.

Exit: verified development matrices usable by the bounded experiment. This is
not the complete lifecycle episode dataset and not a profitability gate.
Final-test provenance assignment remains Phase3.1, not a reason to stall Phase2.

### Phase 2: fixed forecasting experiment

2.1 Freeze an experiment specification before fitting: exact input encodings,
normalization/imputation using FIT only, forecasting tasks, model parameters,
baselines, calibration method, metric decision thresholds and compute limit.
No separate endless protocol-only cycle: implement the runner and its tests in
the same delivery, then run the bounded comparison if resources allow.

2.2 Compare zero-change, recent-momentum and earlier-history empirical-distribution
baselines. Do not use NO_TRADE as a substitute for a forecasting benchmark.

2.3 Compare two model families (regularized linear and gradient-boosted trees)
with three cumulative input sets (BASIC; BASIC+GRAPH; BASIC+GRAPH+SETUP): six
declared candidate configurations. Horizons15/60/240 and multiple targets/folds
mean more than six actual fits; log the real count and runtime. No open-ended
hyperparameter search. Missing-category encoding and all transforms are FIT-only.

2.4 Report direction and probability scores, endpoint/up/down errors, quantile
loss, uncertainty-interval coverage AND width, chronological stability, missing
sample coverage, and time/volatility conditions defined from past data. Separate
endpoint uncertainty from extrema along the path. Count overlapping rows honestly;
use chronological blocks for uncertainty, not independent-row significance.

Success requires predeclared improvement over relevant baselines, calibrated
uncertainty and stability; primary60 cannot be replaced after seeing results.
Publish negative and inconclusive results. A candidate may be useful only for a
specific target/horizon: no claim that every output works. One bounded, justified
revision at most (four extra configurations); otherwise close the experiment.
Numeric thresholds, encodings, model parameters and compute limits are now
implemented and frozen before fitting in the research artifact's `request.json`.
See `p1_market_prediction_research.md`: three preselected folds (1/10/20),
20,000 chronological FIT examples maximum per cell, two numerical threads and a
45-minute cumulative budget. Six configurations across three horizons and three
folds mean 54 model cells and nominally 216 estimator fits, not six total fits.
The other 17 development folds are not part of this initial bounded comparison.

**Phase2.1–2.4 implemented, run and inspected (25 October):** 216 estimator fits
completed in478.56s plus aggregation;25 new tests and188 regression tests pass.
Primary60m validation15,823 rows across three months: best model endpoint MAE
5.9906 versus zero-change5.9820; best direction accuracy52.15%; all six fail the
declared combined forecast criteria. No model nominated, TEST unopened.
See the research guide for complete scores, calibration, samples and failures.

**Phase2.5 completed — the single allowed bounded revision:**
Four TREE configurations, BASIC or BASIC+GRAPH crossed with trailing6/12-month
FIT windows, retained model parameters,20k FIT cap, CAL/VAL boundaries, horizons,
primary60m and criteria. Dates and budget were frozen before fitting. Comparison
included original evidence, window-matched baselines,50/50 probability and
CAL-only prevalence. This tested recency/regime drift, not a promise of accuracy.
No new setups/parameter search, selected sessions or primary-horizon switch.
The predeclared stopping rule was to close this family if unsupported; otherwise
Phase3.1 would follow. The outcome below applies that rule. Phases3–5 remain
unbuilt for this forecast system. Negative comparisons are completed evidence,
not broken implementations or proof that all market prediction is impossible.

Actual recency run completed25 October:180/180 estimator fits,126 cells,295.59s.
21 new tests plus213 regression tests pass. Artifact inspect and independent
score/sample/training-window checks pass. Best revision direction52.54%, versus
52.26% from CAL-only prevalence without chart inputs. Best endpoint MAE5.9844
still loses to ZERO5.9820; every model Brier exceeds50/50's0.25. No candidate
passes. See `p1_market_prediction_recency.md` for exact settings, all results and
failure analysis. Original source code and artifacts are unchanged.

**Current decision: BOUNDED_FORECAST_FAMILY_CLOSED_NO_SUPPORTED_MODEL.**
Phase1 and Phase2.1–2.5 are complete as implementations and experiments, not
as approved predictive performance. The sole revision allowance is consumed.
Phases3–5 remain conditional and have no eligible model. No further automatic
training/parameter-window trials or final-test opening under this experiment.
The immediate next action is this documented closeout, completed with the run.
Any new implementation needs a genuinely distinct, explicitly bounded hypothesis.
The owner's next-implementation request continues the distinct context-availability
hypothesis below. It is not another recency revision or a model approval. P2
ownership and reservations remain unchanged.

### Bounded context follow-up C: diagnose inputs before any new training

This is an explicitly identified addition after the closed Phase2 family, not a
renumbering of Phases3–5. Hypothesis: strict resets at every missing interval make
some longer M30/H1 inputs unavailable; measured complete-bar context might add
information. Missing inputs do NOT establish the cause of poor model performance.

C1. Audit existing DEVELOPMENT feature matrices and their bound chart snapshots.
Reconcile missingness; report field availability, actual contiguous bucket lengths,
resets and monthly counts. Count an optimistic no-reset warmup upper bound without
computing replacement features, classifying closures, opening targets or fitting.
Deliver code, tests and a real audit in this delivery. Stop if source hashes,
chronology, or missingness do not reconcile; do not silently repair old artifacts.
See `p1_chart_context_audit.md` for the inspected result and completion status.

**C1 COMPLETE, 29 October:** 199,353 rows reconciled across 35 monthly partitions;
26 new and234 regression tests pass. M30/H1 maximum contiguous lengths45/22;
EMA60 and return60 never available; H1 EMA20 distance available8.16% of checkpoints.
Independent matrix/count/reset checks pass. A material availability limitation is
confirmed, not the cause of failure or a prediction improvement. C2 is justified
as a narrowly bounded input implementation; no model training occurred in C1.

C2. If C1 confirms a material limitation, build ONE separately versioned parallel
context representation: the last observed COMPLETE M30/H1 buckets, with explicit
elapsed-time, missing-interval and maximum-gap information. Preserve existing
strict-continuity inputs, frozen experiments, labels and their admission rules.
No fabricated candles and no claim that an unknown outage is a scheduled closure.
Such context describes observed bars, NOT an uninterrupted 60-hour return.
Keep this narrow: the ten audited indicator/return/range fields per frame plus
gap/span metadata; do not add H4/D1, news, new setups or change training targets.
Deliver the builder, causal/prefix and gap tests, and new feature artifact together.
Stop on parity/chronology failure; do not train against broken inputs.

**C2 COMPLETE, 30 October:** separate observed-context sidecar built and inspected
on all 199,353 parent checkpoints, 35 months, 34 additional columns (10 measured
fields +7 gap/span fields per M30/H1). Old 969 columns and all labels/folds remain
unchanged; target/admission payloads were not opened. H1 EMA60 availability rises
from0 to95.37%, M30 from0 to97.86%; this is INPUT availability, not prediction accuracy.
30 new tests +260 regression tests pass; 4,311 independent sampled numerical
comparisons, all-row alignment/count checks and parent-feature hashes verified.
See `p1_observed_context_dataset.md` for semantics, actual output and commands.
At the end of C2 no new model had been trained. C3 has since completed below.

C3. If C2 passes, freeze and run ONE paired development comparison of the fixed
TREE_GRAPH forecasting configuration with/without that context. Retain original
FIT/CAL/VAL boundaries, FIT cap, 15/60/240m horizons, primary60 and success gates;
include ZERO/MOMENTUM/empirical and FAIR/CAL_PRIOR references. At most two feature
configurations, no parameter/window search and no second revision in this track.
Report all failures and the reuse of already inspected development months. Only
supported improvement permits Phase3. Failure closes this context hypothesis;
it does not authorize another automatic rescue loop or opening final outcomes.

Prediction quality is not measured in C1/C2. These are bounded input diagnosis
and engineering steps; C3 is the experiment that can accept/reject their benefit.

**C3 COMPLETE, 30 October — CONTEXT_HYPOTHESIS_CLOSED_NO_SUPPORTED_MODEL.**
Implemented and ran the exact paired comparison:90estimator fits,63cells,
262.76seconds; original WITHOUT control reproduced exactly at all horizons.
Primary60m,15,823validation rows: endpoint MAE5.9916 WITHOUT ->5.9853 WITH, still
worse than ZERO5.9820; accuracy51.94% ->51.80%, versus CAL-only52.26%. WITH Brier
0.249861 versus50/50's0.25 is a small improvement, not the declared1% gain.
Ranking AUC0.5212 ->0.5338; interval coverage79.71% is reasonable, but simple
reference ranges also calibrate adequately. Endpoint gain occurs in only1of3
months; its week-block interval versus ZERO crosses zero. Fiveof7gates fail.
At240m direction accuracy improves to52.50% but endpoint error worsens: not a
reason to switch primary horizon after inspection. No final test/P2 data opened.
314distinct targeted P1 tests pass (24new), pipcheck clean; saved predictions,
control/sample parity and source bindings independently verified. See
`p1_context_forecast_comparison.md` for full measurements, commands and functions.

**C3 exit: close out C1–C3 with no nominee (completed).**
No automatic C4, hyperparameter/window search, selective session/horizon rescue,
or final-test opening. Phase3 is conditional and NOT eligible now. The complete
continuous forecasting product remains unvalidated. A genuinely distinct future
experiment needs an explicit bounded hypothesis/plan; this result neither proves
all market prediction impossible nor authorizes endless revisions of this family.

### Bounded sequence follow-up S: ordered candles, not more indicator columns

Owner approved the proposed S1–S3 experiment after C3's closeout. It tests whether
ordered OHLC paths contain useful patterns lost by our fixed summaries, not
whether another context-column tweak can rescue C3. No new market information
is created and no profitable outcome is promised. This narrow offline small
neural comparison follows completed linear/tree baselines; no RL/general search.
See `p1_sequence_forecast_experiment.md` and the frozen `sequence_windows.EXPERIMENT`.

S1.1 **DONE, 30 October:** indexed complete-candle banks for96observedM5 and
48observedH1, seven channels including elapsed age/gaps/mask, no invented candles.
All199,353parent rows retained,35months,4.82MB. M5 full199,258/partial95;
H1 full190,275/partial564/unavailable8,514. No outcome/admission payloads read.

S1.2 **DONE:** freeze protocol and dependency-resolution preflight.31new tests;
345targeted P1 tests pass; all-row timestamps/35parent hashes,101,808window
scalars/156source OHLC values independently verified. Existing venv unchanged,
Torch absent. Official CPU wheel dry-run resolves nine additions with no existing
replacements; import/learning/runtime budget smoke is explicitly S2 work.

S2 design (implementation/result status updated below): fixed linear sequence
and70,988parameter causal TCN runners, matched references, tests and runtime smoke;
three
fixedfolds/three seeds=9joint neural fits, all15/60/240horizons, primary60.
One20kFITpoolperfold eligible for anyhorizon; same per-horizon masks in allmodels
and matched C3 tree control. This is the explicit joint-training clarification,
not nine fits secretly expanded to27 or comparison against mismatched old scores.
20epochs,2CPUthreads,7200s training limit, no sweeps/revisions/bestseed selection.
Reuse original chronological boundaries, masks, calibration and numerical gates.
Implement and run S2 if resources permit; do not insert another preparation phase.

S3 **not started:** judge direction/magnitude/uncertainty/stability against simple
and matched learned references, with week blocks and inspected-development caveats.
TCN must justify complexity versus linear; partial range-only gains are not whole
system approval. If unsupported close S, not another automatic revision. Budget
or runtime failure means incomplete, not a negative completed experiment.

**S2.1 COMPLETE, 30 October:** fixed linear/TCN/control training, calibration,
reporting, complete/incomplete inspection and tests implemented. CPU Torch installed
as nine pinned additions without upgrading existing packages. Actual import and
synthetic learning pass;70,988parameters verified.18new tests, including a fake-
estimator nine-run/72-cell orchestration test (not real market training).

**S2.2 ATTEMPTED, INCOMPLETE:** saved run `icmarkets-xauusd-sequence-forecast-20261030-01`
projected9,448.43seconds against7,200seconds cap. Stopped after8.63seconds BEFORE
development labels:0marketfits,0neuralruns,0epochs. Not a model rejection. S3 has
no new forecast-quality evidence. See `p1_sequence_forecast_training.md`.

**October next-action proposal (ordering superseded by M1–M3 above):**
Recommend one authorized2->3hour cap change, new ID, unchanged original artifact,
architecture/epochs/seeds/folds/inputs/targets/gates. Not yet applied; no automatic
restart or cap expansion. Faster approved compute with original cap is alternative.
This does not restart the strategy plan or require new market collection.
S1 engineering succeeded; forecasting improvement remains unknown. C3 stays
closed negative. No P1 model approved; Phase3–5 below remain conditional. No P2
operations, sealed outcomes, environment/settings changes or orders in S1.

### Phase 3: frozen final evaluation

3.1 Identify and document a genuinely uninspected final period, source provenance
and exclusions without opening its outcomes. Existing P1/P2 reservations retain
their ownership. If no such historical period can be established, reserve a new
forward period; do not falsely call familiar historical data unseen.

3.2 Only a supported frozen candidate proceeds to one final evaluation. No tuning
on this result. Failure or insufficient evidence is reported, not repaired by
repeatedly opening the same final test.

### Phase 4: read-only rolling forecasts

4.1 Replay sequentially, then build read-only live forecasts every five minutes
from completed bars. Validate live/historical feature parity, latency and outage
behavior. Forecast refresh is not automatic retraining.

4.2 Save timestamped predictions before outcomes, monitor calibration and errors.
No trades. No requirement to change the P2 terminal/account; arrange data access
without interfering with its approved operation.

### Phase 5: separate trading layer

5.1 Test whether forecasts help entries/waiting, target/stop proposals and dynamic
exits after spreads, slippage, latency, commissions and broker/risk constraints.
5.2 Shadow/demo only after their separate approvals and gates. Forecast quality
does not authorize orders or guarantee profit. No live execution in this plan.

## Relationship to the old roadmap

Old Phase1.1/1.2/1.3 components are retained. The prediction subset of old1.4 is
now newPhase1; full lifecycle assembly is deferred to newPhase5 as needed.
Old reference/model phases2/3 are brought together into newPhase2 to avoid another
preparation detour. Old simulation4 remains later, with explicit final-test and
rolling-forecast phases preceding trading evaluation. P2 phase numbers are separate.

## Sources informing the recommendation

Linear versus tree models and quantile forecasts are practical alternatives, not
proven winners for gold. Chronological evaluation and quantile-error/coverage
checks follow standard forecasting practice:

- https://scikit-learn.org/stable/auto_examples/applications/plot_time_series_lagged_features.html
- https://otexts.com/fpp3/

Do not assume a generic library example establishes financial forecasting skill.
