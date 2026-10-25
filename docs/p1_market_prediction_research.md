# P1 market-movement forecasting experiment — 25 October 2026

## Latest status — the planned revision has now completed

The Phase2.5 recency experiment described as "next" in this historical guide was
subsequently implemented and run. It also produced no supported model. The one
revision allowance is consumed and this bounded family is closed. Read
`p1_market_prediction_recency.md` and the active plan/handoff for current results;
do not repeat the proposed revision below or open reserved final-test outcomes.

## What question this answers

Can numerical descriptions of the chart forecast future gold movement better
than simple forecasts? This is not a close/HOLD, stop/target, Telegram or P&L model.
It predicts endpoint change and maximum upward/downward movement over15/60/240m.
Primary horizon is60m; secondary horizons cannot replace a failed primary result.
Directions use the sign of the endpoint, not whether a predefined target won.

Dataset: `icmarkets-xauusd-price-forecast-dev-20261025-01`, unchanged. It contains
previously inspected development history. Chronological validation here is out
of each model's fitting period, but NOT a genuinely untouched project final test.

## Frozen comparison and compute limits

The command writes `request.json` before fitting. It binds dataset manifest,
source code hashes, package versions and the complete specification. Changing
code, data or settings cannot silently resume the same research ID.

- Fold IDs1/10/20 chosen before fitting: development validation November2024,
  August2025 and June2026. Their inherited FIT/CAL/VAL embargo boundaries remain.
  All other folds remain unused in this initial bounded experiment.
- Horizons15/60/240. Six candidate configurations: LINEAR or TREE crossed with
  BASIC; BASIC+GRAPH; BASIC+GRAPH+SETUP. No hyperparameter search.
- Each cell uses up to20,000 evenly spread chronological eligible FIT rows,
  not a shuffled split and not all199,353 historical rows. Full eligible CAL
  and VAL intervals are retained. Baselines use the same selected FIT sample.
- Two numerical CPU threads;45-minute cumulative run budget checked between
  fits/cells, not a hard interrupt in the middle of a numerical fit. Completed
  cells checkpoint atomically; interrupted/incomplete runs cannot nominate a model.
- Nine fold/horizon combinations x six candidates =54 candidate cells.
  LINEAR cells fit Ridge, direction LogisticRegression, probability calibrator;
  TREE cells fit three regressors, direction classifier and calibrator. Nominal
  total216 estimator fits if both direction classes are present. Baseline
  distribution calculations are separate, not counted as estimator fits.

## Libraries and functions

- **NumPy:** matrix loading, numerical transforms, residual quantiles, scoring.
- **scikit-learn:** Ridge, LogisticRegression, HistGradientBoostingRegressor,
  HistGradientBoostingClassifier and ROC AUC. No deep learning or reinforcement learning.
- **threadpoolctl:** limits numerical threads in this process only.
- **joblib:** saves our own fitted bundles; inspect never unpickles model files.

`forecast_models.py`:

- `Encoder.fit()` learns usable columns, imputation/scaling and observed nominal
  categories from FIT only. All-missing or constant FIT columns are omitted.
  `transform()` applies that fixed mapping; numeric standardized inputs clip to
  [-10,10]. Missingness has FIT-defined indicators; categories are not strengths.
- `fit_model()` learns three movement answers and a direction probability.
  Ridge alpha1000 uses LSQR; direction logistic C0.01, max500iterations.
  Trees use60iterations, learning rate0.05, seven leaves, minimum200leaf samples,
  L2=10 and a fixed seed. Random early-stopping splits are disabled.
- `ForecastModel.predict()` returns three quantiles and upward probability.
  Training answers are normalized by past M1 ATR20. Missing volatility uses the
  FIT median; its floor is max(FIT fifth percentile,0.01).
- CAL adjusts residual quantiles10/50/90% and maps raw direction logits using a
  separate logistic calibrator. Validation labels never calibrate or refit models.
- `baseline_forecasts()` builds empirical past-distribution, zero endpoint-change
  and five-minute momentum-extrapolation references. Baseline uncertainty/range
  comes from earlier normalized FIT movements, not validation outcomes.

Probability means UP **conditional on a nonflat endpoint**. Flat price moves are
excluded from binary fitting/scoring and separately counted. It is not a full
three-class distribution and not a probability of a profitable trade.

Uncertainty uses volatility-scaled CAL residual bands, not direct conditional
quantile regression or a distribution-free guarantee under market drift. The
three movement outputs are marginal forecasts, not a guaranteed coherent joint
future trajectory. Path extrema are nonnegative; candle ordering is not inferred.

`forecast_research.py`:

- `load_data()` verifies allowlisted matrices, hashes, shapes, masks and inherited
  role admission. It does not read raw markets, P2 data or reserved outcomes.
- `cell_inputs()` selects the chronological training sample, scales and masks.
- `lock_request()` freezes the experiment; `run_research()` executes/resumes only
  matching cells, counts attempts/completed fits and checks the compute budget.
- `save_cell()` persists validation predictions, metrics, FIT timestamps and
  fitted bundle. `summarize()` makes the declared primary decision, not a trade.
- `inspect_research()` checks every cell/report hash without fitting or loading
  pickle objects. A running lock rejects a second concurrent process. A crash
  lock requires checking that the old process ended; never blindly delete it.

`forecast_metrics.py`: `score()` calculates forecast errors/calibration;
`conditions()` reports fixed UTC session, FIT-defined volatility thirds and
past M5 efficiency conditions; `weekly_difference_ci()` resamples calendar-week
blocks, not correlated individual five-minute observations; `development_gate()`
applies the frozen criteria below.

`services/market_prediction_research.py` exposes run/inspect.
`tests/test_market_prediction_research.py` tests arithmetic, models, chronology,
FIT/CAL isolation, artifacts, full synthetic orchestration and no-refit resume.

## What success means (declared before fitting)

At primary60m, a configuration must satisfy ALL:

1. Endpoint MAE at least2% lower than the strongest of the three baselines.
2. Mean quantile/pinball error across the three movement outputs at least2% lower
   than the strongest baseline for that metric.
3. Direction Brier probability error at least1% lower than the best baseline.
4. Nominal80% endpoint interval covers75–85% of observations in EACH fold.
5. Endpoint MAE beats the best baseline in at least two of the three folds.
6. Balanced direction accuracy exceeds50% in at least two folds.
7. Positive lower95% calendar-week-block interval for endpoint absolute-error
   improvement, with at least12 distinct weeks and1,000 fixed-seed resamples.

These are practical research gates, not universal statistical laws or profit
guarantees. Block intervals are descriptive and not corrected for six-way model
selection; an untouched final test is still required. If multiple pass, nominate
the largest primary endpoint MAE improvement (name breaks ties). Otherwise report
no supported configuration. No automatic retuning, more horizons or order access.

MAE: average absolute size of forecast mistakes in quoted price units, not lot P&L.
Brier: probability error, lower is better. Pinball: quantile forecast error,
lower is better. Interval coverage must be read with interval width; enormous
bands are not useful just because they contain many outcomes. Accuracy ignores
movement size; a directional improvement alone is not the full success criterion.

## Commands — existing VS Code venv already activated

Open the repository root and select `venv/Scripts/python.exe`. No .env changes,
new package installation, MT5 login, PYTHONPATH or Telegram command is required.

```powershell
# Run/resume only this exact frozen experiment; completed runs inspect, not refit.
python -u -m trading_app.services.market_prediction_research run --research-id icmarkets-xauusd-price-forecast-research-20261025-01

# Inspect the completed report and all cell hashes; never trains.
python -m trading_app.services.market_prediction_research inspect --research "data\research\xauusd\market_prediction\icmarkets-xauusd-price-forecast-research-20261025-01"

# Read last saved progress if the experiment is incomplete/running.
Get-Content "data\research\xauusd\market_prediction\icmarkets-xauusd-price-forecast-research-20261025-01\state.json"

# Offline tests and environment check.
python -m unittest discover -s tests -p "test_market_prediction_research.py" -v
python -m unittest discover -s tests -p "test_market_prediction_dataset.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

The ID is a local experiment folder name, not an account ID. Do not invent new
IDs to repeatedly retune the same validation months. The recorded next action
depends on the final results below; no collection or new dataset build is needed.

Success: a nine-row primary comparison table, completed fit count, explicit
conclusion and `final_test_opened=False orders_enabled=False`. Tests end in `OK`.

Failures: source/hash mismatch means stop and check provenance; frozen-request
mismatch forbids modifying a running experiment; existing `running.lock` means
do not launch another copy without checking the original process; exhausted
budget means incomplete, not model rejection. Missing `report.json` is expected
before completion. The `state.json` elapsed time is the last checkpoint, not a
live process heartbeat. A Windows WMIC physical-core warning may fall back to
logical-core detection; the explicit numerical thread cap remains in effect.

## Verification and real results

Actual frozen run completed and was inspected on 25 October 2026:
`data/research/xauusd/market_prediction/icmarkets-xauusd-price-forecast-research-20261025-01`.
216 attempts,216 completed estimator fits;81 saved model/baseline cells;
478.56 seconds through comparison completion (final aggregation/inspection extra).
Nothing from this run remains running. The existing P2/Windows processes were
neither inspected nor controlled. A nonfatal Windows WMIC core-discovery warning
fell back to logical cores; numerical thread limit remained two.

25 new tests,36 prediction-dataset tests and152 related decision-episode tests
passed (213 total); pip check reported no broken requirements. Tests ran with
normal Windows temporary-directory access because of sandbox restrictions.
Independent NumPy recomputation of MAE, Brier, coverage, row counts and timestamp
ordering matched all27 pooled configuration/horizon scores. CLI inspect verified
the request, report and81 cell artifacts. Import check found no MT5/P2/config
modules loaded by this CLI. These checks verify software, not profitable trading.

### Primary one-hour result

15,823 validation observations;13 exact-flat endpoints excluded from direction
scores. Months:November2024 (5,205),August2025 (5,260),June2026 (5,358).
These are overlapping five-minute checkpoints, NOT15,823 independent trials;
the paired error intervals resample15 calendar-week blocks.

| Configuration | Direction accuracy | Endpoint MAE | Brier | 80% interval coverage |
| --- | ---: | ---: | ---: | ---: |
| Empirical | 48.70% | 6.0044 | 0.2512 | 79.11% |
| Zero change | 48.70% | 5.9820 | 0.2512 | 79.11% |
| Momentum | 49.45% | 21.2886 | 0.2530 | 29.01% |
| Linear BASIC | 51.82% | 6.0149 | 0.2503 | 79.56% |
| Linear + GRAPH | 52.15% | 6.0629 | 0.2504 | 79.64% |
| Linear + SETUP | 50.77% | 6.1022 | 0.2506 | 79.94% |
| Tree BASIC | 51.85% | 5.9927 | 0.2500 | 79.69% |
| Tree + GRAPH | 51.94% | 5.9916 | 0.2506 | 79.86% |
| Tree + SETUP | 51.76% | 5.9906 | 0.2505 | 79.81% |

Zero-change's direction forecast uses the earlier FIT up-frequency; it does not
claim the zero endpoint itself is UP. Accuracy excludes flats. Tree BASIC's
balanced accuracy is52.02%, AUC0.5269; linear GRAPH's balanced accuracy52.10%.
The probability scores near0.25 are also close to a plain50/50 forecast's Brier
score0.25. An accuracy increase alone is not robust forecast evidence.

**Conclusion: `NO_CONFIGURATION_PASSES_DECLARED_PRIMARY_FORECAST_CRITERIA`.**
There is no nominated model and no authority to open final TEST or trade.
This is not caused by spread/commission filtering: those are not used here.

Why: every candidate's endpoint MAE was worse than zero-change, not merely below
an arbitrary promotion margin. Best model endpoint error (TREE_SETUP) was0.14%
worse. Its paired error-improvement95% block interval spans -0.03668 to+0.01726
price units, including no improvement. All six passed marginal endpoint coverage
in all three folds, but not the full error/probability/stability criteria.

There is limited positive evidence worth retaining, not exaggerating:

- TREE_SETUP improves pooled60m quantile error0.64% and upward/downward extent
  MAE about2.06%/0.99% versus zero-change. Endpoint error still fails.
- At240m TREE_BASIC quantile error is about2.6% lower than zero-change, with
  upward-extent MAE7.5871 versus8.1885. Endpoint error12.7995 is still worse than
  12.7695. This secondary observation cannot replace the declared primary60m.
- At15m TREE_SETUP endpoint error2.9170 versus2.9195 is only about0.08% lower.
- An80% endpoint band covered about80%, but the60m average width was about19.5
  quoted price units. Calibration is useful; it is not precise turning-point
  prediction. A6-unit MAE means roughly6 units of price error, not account P&L.

Graph/setup features were actually tested, not postponed. Adding GRAPH raised
linear direction accuracy but worsened endpoint error; adding SETUP did not
produce a supported advantage over BASIC trees. This does not prove all chart
methods useless, just that this encoding/model/sample comparison was weak.

### Stability, samples and limitations

TREE_BASIC60m endpoint MAE versus ZERO:
November2024 3.9315 vs3.9115; August2025 3.6241 vs3.6223;
June2026 10.3202 vs10.3100. Balanced direction accuracy49.84%/51.73%/50.91%.
The nominal80% endpoint coverages were80.77%/80.15%/78.18%.
June contains much larger moves; raw price-unit error therefore dominates pooled
averages. High volatility by earlier FIT thresholds comprises4,968/5,358 June
rows; its low-volatility subset has only5 and is explicitly not scored.

Session performance is inconsistent: TREE_BASIC London endpoint error improves
1.20%/0.25% in the first two folds then worsens0.43% in June; overlap worsens
3.15%/0.56% then improves0.74%. No session is selected after these results.
Other session, volatility and past-trend measurements are saved per cell.

Eligible primary FIT counts67,190/117,477/173,629 were capped to20,000 per fold;
CAL used5,500/5,453/5,217. Full eligible validation was used. Training was real,
but not on every historical row. Source quality/missing-H4/D1 restrictions from
the dataset guide remain. No news, alternative feed or reserved period was added.

### Next bounded step — not implemented in this delivery

Phase2.5 is the plan's ONE permitted revision: test whether older market regimes
dilute prediction. Freeze four TREE configurations: BASIC or BASIC+GRAPH crossed
with trailing6- or12-month FIT windows; retain the same model parameters,
20,000-row cap, CAL/VAL boundaries, three horizons and primary60m gates. Compare
against original artifacts and window-matched simple baselines. Include a50/50
direction reference and a CAL-only prevalence reference so improvement cannot
be mistaken for merely updating the recent proportion of upward moves.

The motivation is the observed time variation and weak/nonpersistent signal,
not proof that recency will fix it. No extra parameter/feature search, no relaxed
criteria, no selection of a profitable-looking session/horizon. Lock exact dates,
baseline definitions and budget before fitting. If this also fails, close this
bounded model family and publish the limitation; a materially different idea
requires a new explicit hypothesis, not automatic endless tweaking. If supported,
proceed to Phase3.1 final-test provenance without opening outcomes first.

Automated tests do not establish forecast skill. Final-test provenance, rolling
forecasts and all trade policy work remain separate phases in the active plan.
