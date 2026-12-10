# P1 chart-concept research and bounded test — 5 December 2026

## What changed and why

The owner asked to research and test missing trading concepts. This is **M1–M3,
a bounded missing-concept screen within Phase 2**, not a replacement for the
continuous market-prediction objective. It predicts direction, endpoint movement
and up/down excursion over 15/60/240 minutes; primary horizon stays 60 minutes.
It does not learn CLOSE/HOLD, tune protective stops, or operate Telegram trading.

M1: audit/research and fixed operational definitions. M2: causal feature extraction
and tests. M3: one seven-configuration tree comparison and a clear decision.
Here M1/M2/M3 are milestone labels, not one-/two-/three-minute candle periods.
S2's frozen sequence experiment remains incomplete, unchanged and separate.
No budget amendment to S2 is implied by this new screen.

## What already existed vs what this experiment adds

| Concept | Existing P1 implementation/use | This screen |
|---|---|---|
| EMA/SMA, RSI, ATR, Bollinger, returns/range compression | `chart_features.py`, allowlisted by `forecast_features.py` | Reuse, not a new discovery |
| Confirmed swings, higher/lower highs/lows, channels, support/resistance | Delayed causal pivots and chart distances in GRAPH | Reuse |
| Third touch, breakout/retest, structural transitions | Explicit `setup_states.py`; prior SETUP model comparison included them | Preserve, do not claim newly added |
| Failed break/reclaim | Existing prior20 setup-state proxy | Add explicit breach depth, closing reclaim and near-extreme bar counts |
| Order blocks / fair-value gaps | No explicit feature family in current forecasting path | Add fixed candle-zone proxies, both sides |
| MACD, DMI/ADX, stochastic | Not in current forecasting allowlist | Add fixed observed-candle calculations |
| Engulfing, inside/outside bars | Body/wick ratios existed, not explicit two-candle interactions | Add explicit interactions and close location |
| Volume-weighted activity | Tick volume already existed | Add relative tick activity and tick-weighted typical-price distance; NOT true VWAP |
| Session timing | UTC hour/weekday already present | Reuse; no hindsight-selected session filter |

Not implemented/tested by this screen: full head-and-shoulders/triangle/wedge
recognition, Fibonacci anchoring variants, Elliott-wave counting, session-specific
opening ranges, anchored market/volume profiles, actual liquidity/order-book
imbalance, aggressor delta/CVD/footprint, options chains/GEX, and news-surprise or
sentiment arrival streams. Some are redundant with existing structure; some need
new objective definitions; others need data not supplied by OHLC. **Untested is
not the same as failed.** There is no claim to have tested every trading idea.
No automatic queue of ever-more indicators: a further test needs a distinct
hypothesis, available causal inputs and a finite comparison before fitting.

## Research findings and sources

- Stop clustering/cascades have empirical support in specific currency-market
  research. That motivates testing breach/continuation/reversal measurements,
  but does not establish gold prediction skill or reveal individual stops:
  [New York Fed, Osler](https://www.newyorkfed.org/research/staff_reports/sr150.html).
- MACD expresses differences between moving averages; ADX measures directional
  strength, not a guarantee of reversal. Stochastic measures close position in
  a recent range. Definitions: [Fidelity MACD](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/macd),
  [Fidelity stochastic](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/fast-stochastic),
  [MetaTrader ADX](https://www.metatrader5.com/en/terminal/help/indicators/trend_indicators/admi).
  We explicitly use Wilder smoothing and SMA seeds; no broker-indicator bitwise
  parity claim. Adding transformations does not add independent market data.
- FVG and order-block labels can be reduced to candle geometry:
  [FinanceToolkit author's definitions](https://www.jeroenbouma.com/projects/financetoolkit/docs/technicals/fair-value-gaps).
  Our OB proxy is independently specified below, not an exact copy of that
  library. Institutional-order interpretations are hypotheses, not observations.
- Forex/CFD tick volume can count price updates, not traded units:
  [TradingView explanation](https://www.tradingview.com/support/solutions/43000481397-the-volume-indicator-on-my-chart-looks-odd-or-displays-zero-or-n-a-values/).
  Therefore a tick-weighted mean must not be represented as actual exchange VWAP,
  liquidity, signed trade flow, or a complete volume profile.

These sources justify definitions/research questions, not profitability claims.

Additional research: [Lo, Mamaysky and Wang](https://www.nber.org/papers/w7613)
tested automated chart patterns on historical US stocks and found some
incremental information. This is a reason to formulate objective chart hypotheses,
not proof that gold head-and-shoulders predicts intraday returns. Any future
pattern algorithm must be causal: a smoothing method using future candles cannot
be copied into a live-forecast feature. [CME's liquidity discussion](https://www.cmegroup.com/education/articles-and-reports/assessing-liquidity)
also distinguishes multiple liquidity measurements; a wick is not a direct
measurement of depth or execution capacity. These concepts remain distinct.

## Exact definitions (frozen before fitting)

All new features use complete M5, M15 and H1 candles and historical reconstructed
UTC close availability. A five-minute prediction never receives an unfinished
H1 candle. There are 129 columns: 120 measurements and nine shared gap/warmup
metadata fields. No future-labelled pivot or later candle is read to annotate
an earlier row. The source cutoff remains 2026-07-03 exclusive.

1. **SWEEP:** previous 20 observed candles define high/low. A high breach with a
   close back below is a bearish reclaim; a low breach with a close back above
   is bullish. Record breach/reclaim distances divided by **previous** ATR20.
   Count previous bars within 0.1 previous ATR of each extreme. Those counts are
   NOT independent touches, actual liquidity, or known stop positions.
2. **ZONES:** a bullish three-consecutive-candle FVG has current low above the
   first candle's high; bearish is mirrored. A candidate OB is the last opposing
   candle among the preceding five, confirmed only when the current body is at
   least one previous ATR and its close breaks the preceding five-candle range.
   Use the full high–low zone. Retain latest zone per kind/side, with width,
   signed midpoint distance, age and presence. FVG expires on far-edge wick fill;
   OB on close beyond its far edge. All zones expire after 20 observed candles
   and clear at a time gap. No future revisits are used to choose zones.
3. **INDICATORS:** MACD12/26, signal9 and histogram scaled by previous ATR;
   Wilder DMI/ADX14; fast stochastic14 and three-value mean. Warmup is missing,
   not fabricated zero. Recursive state crosses observed gaps with metadata.
4. **CANDLES:** bullish/bearish real-body engulfing, strict inside/outside bars,
   current close position, range/previous ATR, current tick activity/previous20
   mean, and current close minus previous20 tick-weighted typical price / ATR.

Patterns requiring consecutive bars cannot bridge a missing interval. Indicators
retain observed-bar state; absent expected current frames publish NaN, not stale
features. The common metadata exposes observed history count, last gap minutes
and gap count in the last61 bars. Models may learn gap dependencies; this is not
a guarantee of robustness to another feed or a different broker clock.

## Fixed comparison and stopping rules

Seven configurations: GRAPH; GRAPH_METADATA; metadata control + each of SWEEP,
ZONES, INDICATORS, CANDLES separately; metadata control + ALL four families.
Metadata is shared across augmented models, so an indicator gain cannot be
silently attributed to a different missing-data signal. GRAPH remains an exact
original-feature control. Existing 34-column C2 context is not added here.

Reuse the three preselected folds (1/10/20), November2024/August2025/June2026
validation months, FIT-only encoding, 20,000 FIT cap per cell, later chronological
CAL and existing purges/masks. Same fixed gradient-boosted trees, seeds, targets,
calibration and original criteria. No parameter search, selected sessions, label
change, direction-only redefinition, or post-result primary-horizon switch.

315 nominal estimator fits; 108 saved cells including five simple references.
Two numerical threads, 45-minute cap including assembly, no automatic retry of an
incomplete ID. Report every family, horizon, fold, volatility/time condition,
probability score and uncertainty coverage, not only a winning accuracy number.

Family support requires original combined primary gates AND >=1% endpoint MAE
improvement over GRAPH_METADATA with positive lower95 week-block interval and
at least12 blocks. These are development screening criteria, not formal correction
for all the experiments already performed. Even a passing family requires a
separate confirmation plan; reserved final outcomes are not opened here.
If none pass, close this screen without threshold retuning or an indicator sweep.

## Code map

- `src/trading_app/decision_episodes/concept_features.py`: `ConceptState.push()`
  computes the four families; `ConceptStream.push()` enforces closed-candle
  availability, monotonic snapshots and unchanged repeated candles.
- `src/trading_app/decision_episodes/concept_research.py`: `assemble()` writes
  timestamp-exact feature sidecars; `configuration_schema()` isolates families;
  `run()` freezes inputs/settings and executes the bounded experiment;
  `summarize()` compares forecasts and gates; `inspect()` verifies saved hashes
  without unpickling models or rereading source outcomes.
- `src/trading_app/services/market_prediction_concepts.py`: `main()` provides
  the offline run/inspect commands and concise primary-score output.
- `src/trading_app/decision_episodes/concept_artifacts.py`: `save_cell()` keeps
  the old cell format and scoring; `publish_directory()` retries only a denied
  Windows directory rename for up to five seconds. It never overwrites a target,
  retries model fitting, or changes frozen older experiment writers.
- `tests/test_market_prediction_concepts.py`: math, both-direction patterns,
  no repaint/future access, family isolation and complete/incomplete artifacts.
- Reused unchanged: `forecast_research.cell_inputs()` for chronological splits,
  `forecast_models.fit_model()` for three regressors, direction classifier and
  probability calibration; `forecast_metrics.score()` for evaluation.

## Commands (VS Code PowerShell, repo root, existing venv activated)

No MT5 terminal, settings changes, API keys, new venv or package install needed.
Do not switch the account or interfere with the other chat's processes.

```powershell
python -m unittest discover -s tests -p "test_market_prediction_concepts.py" -v
python -m trading_app.services.market_prediction_concepts inspect --research "data\research\xauusd\concept_forecasts\icmarkets-xauusd-concept-screen-20261205-02"
git status --short
```

The generation command, for reproducibility (not necessary after completion):

```powershell
python -m trading_app.services.market_prediction_concepts run --research-id icmarkets-xauusd-concept-screen-20261205-02
```

The ID is exactly the output folder name supplied above; no account identifier.
The same completed ID verifies/returns saved results. A changed or interrupted
ID is not overwritten; inspect `state.json` and diagnose rather than choosing
another ID repeatedly to seek better results. No reserved test command is given.

Artifacts: `request.json`, monthly `features/*.concepts.npz`, feature manifest,
state, cell metrics/forecasts/model objects, aggregate `report.json`, hash manifest
under `data/research/xauusd/concept_forecasts/<research-id>`. Data stays out of Git.
Unpickle only locally trusted artifacts; the inspect command never unpickles.

## Results

Operational record: attempt `...-01` stopped after 105 completed estimator fits
and 609.31 seconds with Windows `PermissionError` while renaming a saved result
directory. Its request, cells and incomplete state remain untouched; it has no
complete performance conclusion. Similar intermittent directory-renaming errors
occurred during broad legacy tests both inside and outside the sandbox; the
precise Windows lock owner is not established. Do not mislabel this as bad model
performance or a confirmed sandbox-only cause.

The operational repair adds bounded PermissionError-only directory-publish retry
to the **new** writer. Attempt `...-02` repeats the identical feature definitions,
settings, chronology and criteria under a new code-bound request. This is one
recorded infrastructure repair, not a score-driven candidate revision. No cells
are silently promoted from the interrupted attempt. New focused tests:24 passed,
including transient/persistent rename failures, no-overwrite and non-permission
errors. The full legacy regression command has not passed cleanly (intermittent
directory rename errors); report that limitation rather than claim all green.

**Attempt02 COMPLETED and hash inspection passed:**315 real estimator fits,
108 cells,1,499.45 seconds (~25 minutes),199,353 source checkpoints. Across both
attempts420 fits ran;105 were repeated because01 did not finish. The37 completed
cells common to01 and02 have exactly identical saved predictions (max absolute
difference0). The publication repair did not change forecasts.

Primary60-minute results,15,823 validation rows across November2024, August2025,
June2026. Accuracy excludes flat endpoints; it is direction accuracy, not trade
win rate. Endpoint MAE is absolute XAUUSD price-movement error, not money earned
or lost on a position. Lower MAE/Brier is better.

| Inputs/reference | Direction accuracy | Endpoint MAE | Brier |
|---|---:|---:|---:|
| Simple CAL direction-frequency + zero-change endpoint reference |52.26%|5.9820|0.250139|
| Existing GRAPH |51.94%|5.9916|0.250597|
| GRAPH + common metadata |51.94%|5.9916|0.250597|
| + sweep/reclaim measurements |51.43%|5.9926|0.250706|
| + OB/FVG zone proxies |52.23%|5.9931|0.250204|
| + MACD/DMI/ADX/stochastic |51.60%|5.9914|0.250524|
| + candle/activity measurements |52.19%|5.9894|0.250307|
| + all four families |51.71%|5.9908|0.250402|

The fixed50/50 probability reference has Brier0.250000: no augmented model beats
it at the primary horizon. ZONES improves accuracy by0.291 percentage points vs
GRAPH_METADATA, but misses the simple direction-frequency reference and worsens
endpoint error. CANDLES improves endpoint MAE by only0.0372% vs metadata control;
its15-week block interval for error reduction is[-0.00844,+0.01531], which includes
no gain. Every family fails5 of7 original combined gates and the added incremental
support rule. All primary endpoint80% interval coverages are about79.7–79.9% and
pass the per-fold coverage check; sensible coverage is not directional skill.

Secondary evidence is mixed, not hidden:15-minute validation has16,408 rows.
At240 minutes (13,480 rows), ALL direction accuracy is52.01% vs GRAPH50.78% and
CAL_PRIOR51.44%; balanced accuracy improves too. But ALL endpoint MAE12.7833 is
worse than zero-change12.7695, and Brier0.250341 is worse than50/50 at0.25. Its
endpoint error improvement interval vs metadata control also crosses zero.
These secondary changes do not override the declared primary or prove a reliable
four-hour model. Full per-fold/session/volatility, range errors, interval widths,
probability bins and comparisons are retained in `report.json`/cell metrics.

**Conclusion:** `NO_SUPPORTED_FEATURE_FAMILY_STOP_THIS_SCREEN`; candidates=[];
no P1 trading approval. This closes these four fixed representations with this
model/data/split, not every application of chart analysis or every SMC definition.
The data is reused development evidence, not an untouched final test. Do not
reinterpret a small accuracy uptick as established profit or tune the same screen.

Verification:24 new focused tests pass; `pip check` reports no broken requirements;
real108-cell saved-artifact inspection passes. Last broad legacy discovery ran207
tests with5 PermissionErrors during directory publication, so it is NOT all green.
Do not change frozen legacy code to hide this. No new packages or `.env` changes.
No training process from this task remains running after completion.

## What remains / next decision

M1 research, M2 implementation and M3 real comparison are DONE. Keep results as a
negative reference; do not promote these families into production or silently
append them to the frozen sequence experiment. S1/S2.1 engineering remains done;
S2.2 real sequence training and S3 evaluation remain incomplete because the old
runtime preflight exceeded its cap. A resource-only amendment or faster approved
compute is still a separate decision, not authorized by this screen. If resumed,
finish that fixed sequence-vs-linear/tree comparison rather than starting another
indicator sweep. Phase3 final evaluation, Phase4 rolling read-only forecasts and
Phase5 separate trading usefulness remain conditional. P2 continues under its
other owner without changes or automatic training-data integration here.
