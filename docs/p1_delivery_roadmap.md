# Finite P1 delivery roadmap

## October 25 sequencing refinement — prediction first

The active owner-approved sequence is now [p1_market_prediction_plan.md](p1_market_prediction_plan.md).
Reuse the components below, but assemble the price-prediction subset of old1.4
first and run forecasting baselines/models without waiting for full lifecycle
assembly. TP/SL and close/HOLD are later trading research, not substitutes for
continuous market prediction. Old protocols/artifacts remain unchanged; the
six-phase text below records the earlier broader roadmap. P2 remains separate.

## Ownership and scope

This roadmap records the six-phase plan explained to the owner on 22 September
2026. It refines, rather than replaces, `trading_system_blueprint.tex`. The phase
numbers here describe this graph-first research cycle, not the blueprint's global
product phase numbers. P1 uses the existing repository and venv; no duplicate
project, broker account switch, or P2 runtime changes. No P1 candidate is approved
for trading. Sealed TEST/holdout/prospective outcomes stay sealed.

The destination is independent LONG/SHORT opportunity estimates combined into
LONG/SHORT/WAIT, with deterministic sizing/protection and dynamic HOLD/EXIT.
Describing a chart is not yet predicting it. Good predictions are not yet a
profitable executable policy. Each phase must make that distinction explicit.

## Phase 1 — actual graph-and-path dataset

1.1 Causal chart measurements: raw path/volatility, delayed swings, developing
turns, HH/HL/LH/LL, repeated levels/third-touch, channels, breakout/retest and
compact indicators. **Implemented components:** streaming chart core
(`p1_chart_component.md`) and repeated zones/separated touches/channel-touch
history (`p1_setup_component.md`). Calendar-dependent higher context is still
missing. Neither component is the complete model-ready episode dataset.

1.2 Six explicit setup-state families, independent LONG/SHORT: trend pullback,
zone/channel rejection, breakout/retest, failed-break reclaim, range reversal,
structural transition. Describe forming/triggered/failed/invalidated/expired
states without claiming profitable entries. No mandatory timeframe agreement.
**Implemented** on complete M5/M15/M30/H1, with k2/k5 retained separately and
independent LONG/SHORT. H4/D1 explicitly unavailable pending calendar support.

1.3 Separate future labels: favorable/adverse movement, event ordering and
horizons, alternative stop/zone geometry, waiting, and remaining opportunity
after entry. Keep verified ticks distinct from candle proxies. Stop labels and
supervision at invalid data or hard stops; no hindsight recovery.
**Implemented M1 component:** cost-independent price labels, two-sided proxy
paths/cost stress, geometry, waiting probes and stop-bounded supervision
(`p1_m1_outcome_component.md`). **Tick component also implemented and built**
(`p1_tick_outcome_component.md`):40,117,559 quotes,17,207 tick-range checkpoints,
explicit gap/order censoring. Phase1.3 component builds are complete for available
bound evidence; assembly/model readiness is not. Only33 four-hour tick paths per
side meet frozen continuity rules; do not discard the broad M1 learning dataset.

1.4 Build the bound historical dataset, assign complete episodes to chronological
development intervals, and publish quality/coverage counts with explicit missing
or censored values. Hand-calculated examples must pass before the full build.

Exit: an actual, complete, source-bound episode dataset. **No profitability gate
and no extra capacity-audit stage.** Intermediate feature artifacts must say that
they are incomplete and not model-ready. Chunked coding deliveries do not create
new research phases or justify another round of strategy experiments.

Next coding delivery is **Phase1.4**: feature/setup/M1/tick-label assembly,
remaining context handling, whole-episode chronological admission and complete
quality output. Phase1.3's component builds do not imply a trained model. Tick
coverage is a separate evidence tier, not a mandatory filter on all older rows.
No new capacity-audit stage or research hypothesis has been inserted.

### Supporting data expansion (27 September clarification)

Investigate accessible MT5 sources beyond ICMarkets/Exness for older dates,
missing coverage and cross-feed robustness. MT5 availability must be measured,
not promised; any required new account is an owner access step. No P2 terminal
switch. Preserve source identity, keep same-date cross-broker observations in
the same chronological role and version expanded datasets separately. This does
not block the current bound build. No extra source was acquired in this delivery.
Cost-independent price prediction and executable-profit simulation are distinct;
missing commission data need not block valid price-only learning targets.

## Phase 2 — understandable reference comparisons

2.1 Fixed comparisons: NO_TRADE, trend pullback, repeated-level rejection,
breakout/retest. These are references, not dozens of optimized strategies.

2.2 Show chart examples of successes, failures and ambiguity, including exactly
what was known at each decision. 2.3 Measure direction, cost, risk and stability
over development periods. A losing reference does not automatically prohibit ML.

Exit: a reproducible comparison report that the owner can understand through
actual examples, not a claim of final profitability.

## Phase 3 — bounded model comparison

3.1 Two families only: a simple linear baseline and gradient-boosted trees.
Estimate direction/path, favorable versus adverse movement, horizon and
continuation. Fixed-barrier questions remain a component, not the whole system.

3.2 Chronological FIT, then CALIBRATION, then development VALIDATION. No sealed
outcomes. 3.3 Compare basic price/volatility, added graph structure and added
setup states. Freeze at most **12 candidate configurations** before fitting.
Side/target/fold fits can exceed 12; report their actual count honestly. Do not
describe twelve configurations as twelve individual model fits.

Exit: fixed comparison completed; nominate a simulation candidate or report no
useful predictive evidence. Do not automatically add deep learning or more grids.

## Phase 4 — complete cost-aware simulation

4.1 Combine independent LONG/SHORT forecasts into LONG/SHORT/WAIT after costs.
4.2 Compare declared structure/volatility geometries and forecast proposals;
deterministic risk sets or rejects size. 4.3 Compare three management approaches:
fixed stop/target, structure-based management, forecast-assisted HOLD/EXIT.
Partial reductions can be a later extension, not a blocker for this comparison.
4.4 Use verified quotes where available; keep candle-only uncertainty explicit.

Exit: an end-to-end simulated decision comparison. Simulator diagnostics do not
authorize trading, even when a candidate has positive simulated returns.

## Phase 5 — close this research cycle with a decision

- Supportive evidence: freeze one candidate for shadow observation.
- Specific repairable weakness: at most **one bounded revision round**, with at
  most **four additional configurations**, declared before evaluating them.
- Still negative or insufficient: close this cycle and state what was learned.

Bug corrections are allowed; changing targets, features or selection is research,
not a hidden bug fix. A subsequent cycle requires a new hypothesis and owner
decision. No promise that a profitable strategy must result.

## Phase 6 — frozen shadow, then a separate demo decision

6.1 Observe the frozen candidate for **10 active market days**, with a fixed
review point. Too few opportunities means insufficient evidence, not automatic
extension. This operational check alone does not prove profitability.

6.2 Compare expected versus observed decisions, costs, timing, safety and parity.
6.3 Demo execution requires explicit owner approval and broker compatibility
review. ICMarkets research does not authorize using P2's Exness account, changing
its settings or disturbing its process. Live trading remains out of scope.

## P2 combination is later, not a blocker

P2 remains operational observation/reconciliation, acceptance report and P1
findings handoff. A later approved comparison can examine P1 alone, P2 alone and
their combination. Telegram data is not silently joined into P1 training. Confirm
data-use terms and proper timestamps first.

## Progress reporting rule

Every handoff must name the current phase/subphase, actual code implemented,
tests run, real command/artifact inspected, research conclusion and remaining work.
Do not count tests or metadata locks as improved market prediction. Do not claim
this full plan is complete because one component artifact exists.
