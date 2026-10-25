# P1 Phase 2.5 — the single bounded recency revision

## Purpose and scope

The first prediction experiment did not beat zero-change endpoint forecasting.
This revision asks one question: do more recent training examples help?
It does not change the forecasting task to close/HOLD, TP/SL or profit prediction.
It uses the existing P1 development dataset and preserves the original artifacts.
No MT5, Telegram, collector, order, account, risk or environment changes.

Four configurations only: TREE_BASIC and TREE_GRAPH, each with trailing six or
twelve calendar months of FIT. GRAPH includes BASIC. No SETUP or linear additions,
new features or hyperparameter search. Three horizons (15/60/240 minutes), primary
60; folds 1/10/20 and their complete CAL/VAL samples remain unchanged. This is
development already inspected by the project, not untouched final-test evidence.

## Frozen design

`request.json` binds the dataset, original experiment, exact windows, specification,
code hashes and library versions before fitting. Original model code is unchanged.
Window lower bounds are calendar subtraction from the original FIT end, clamped
to valid calendar days and intersected with original FIT. Original four-hour
purging remains. Features may look farther back than the window; only supervised
FIT examples are shortened. CAL and VAL rows/answers must match the original.

| Fold / validation month | Six-month FIT interval, UTC | Twelve-month FIT interval, UTC |
| --- | --- | --- |
| 1 / November 2024 | March 30–September 30, 2024 | October 1, 2023–September 30, 2024 |
| 10 / August 2025 | December 30, 2024–June 30, 2025 | June 30, 2024–June 30, 2025 |
| 20 / June 2026 | October 30, 2025–April 30, 2026 | April 30, 2025–April 30, 2026 |

Upper bounds are exclusive; label horizons must end strictly before them.
The first twelve-month interval is clipped to the original source's FIT start.
Each cell uses at most 20,000 evenly spaced eligible FIT rows, not a random split.
This changes both historical recency and sample spacing under the fixed cap; it
does not isolate those effects. Full eligible CAL and VAL are retained.

Unchanged tree settings: 60 iterations, learning rate .05, seven leaves,
minimum 200 leaf examples, L2=10, seed1729, no random early-stopping validation.
Past-volatility normalization and FIT-only imputation/encoding remain. CAL-only
residual bands and logistic probability calibration remain. Probability means
UP conditional on a nonflat endpoint, not a profitable order probability.

Two numerical threads; 45-minute cumulative budget checked between fits/cells.
36 candidate cells, nominally 180 estimator fits (three regressors, a direction
classifier and calibrator per cell). Ninety baseline cells: 126 saved cells total.
Each completed cell is immutable and checked on resume. Completed experiment IDs
inspect rather than retrain. A concurrent lock is never automatically removed.
Budget failure means incomplete, not a rejected model.

Window-matched references: empirical distribution, zero change, momentum,
FAIR probability .5, and CAL_PRIOR probability `(CAL up count+1)/(nonflat count+2)`.
FAIR/CAL_PRIOR reuse that window's ZERO range quantiles; only probability differs.
They do not learn a relationship between chart inputs and future prices.
Original simple baselines also remain in the comparison. The gate uses the best
baseline for each metric across this union; this strengthens, never relaxes,
the original criteria. Original matching tree results are shown separately.

All seven original primary criteria remain: 2% endpoint MAE improvement, 2%
all-target quantile error improvement, 1% probability Brier improvement,
75–85% nominal80 interval coverage in each fold, endpoint improvement and balanced
direction above .5 in at least two folds, and positive weekly-block lower95 error
improvement with at least12 weeks. No secondary horizon/session can replace60m.
Blocks are descriptive, not a correction for model selection or reused validation.
Regime volatility cutoffs differ by FIT window; subgroup membership can differ.

If none passes, the bounded forecast family closes. There is no third automatic
revision, opening of TEST, or order approval. A different hypothesis requires a
new explicit scope; do not disguise further tuning as a continuation of this test.
If supported, Phase3.1 final-test provenance is next, without first opening outcomes.

## Files and functions

- `decision_episodes/forecast_recency.py`: `subtract_months` and `window_bounds`
  define dates; `recent_inputs` shortens FIT without changing CAL/VAL or source
  matrices; `recent_baselines` constructs the probability controls;
  `lock_revision` binds evidence; `run_revision` trains/checkpoints; `assert_paired`
  prevents unpaired comparisons; `summarize_revision` compares all results and
  closes/nominates; `inspect_revision` verifies saved evidence without unpickling.
- Existing `forecast_models.fit_model` trains the trees, direction classifier and
  calibration, unchanged. Existing `forecast_metrics` measures performance and
  applies the original criteria, unchanged.
- `services/market_prediction_recency.py`: run/inspect command.
- `tests/test_market_prediction_recency.py`: calendar math, admission/scale
  isolation, probability controls, artifact binding, concurrent lock, incomplete
  budget, complete synthetic comparison and no-refit behavior.

Source paths above are under `src/trading_app/`, except the tests path.

## VS Code commands (venv already activated)

Open the repository root; select the existing venv interpreter. No installation,
MT5 login, account change, .env edit, PYTHONPATH or Telegram command is needed.

```powershell
# Execute/resume this frozen revision only if it is not already complete.
python -u -m trading_app.services.market_prediction_recency run --research-id icmarkets-xauusd-price-forecast-recency-20261025-01

# Inspect completed evidence without fitting; this is the normal follow-up.
python -m trading_app.services.market_prediction_recency inspect --research "data\research\xauusd\market_prediction_recency\icmarkets-xauusd-price-forecast-recency-20261025-01"

python -m unittest discover -s tests -p "test_market_prediction_recency.py" -v
python -m unittest discover -s tests -p "test_market_prediction_research.py" -v
python -m unittest discover -s tests -p "test_market_prediction_dataset.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Research ID means the output folder name, not an account number. Do not invent
new IDs to repeat trials. `state.json` in that folder is the last checkpoint, not
a live heartbeat. Missing report means incomplete/missing output, not permission
to retrain blindly. A hash mismatch means changed evidence; frozen-request mismatch
means incompatible code/data. A lock may indicate another active process; never
delete it without checking. `nominee=None` after a complete run is a research
result, not setup failure. A WMIC discovery warning can fall back to logical cores;
the numerical thread cap remains in effect.

## Results

Actual run and inspection completed on 25 October 2026. Artifact:
`data/research/xauusd/market_prediction_recency/icmarkets-xauusd-price-forecast-recency-20261025-01`.
180 attempts and180 completed estimator fits,126 saved cells,295.59 seconds
including aggregation. The request was frozen before fitting. No research worker
from this run remains active; other chats' workers were not inspected or changed.

### Primary one-hour result

| Configuration | Direction accuracy | Balanced accuracy | Endpoint MAE | Brier error | 80% interval coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| Six-month BASIC | 52.01% | 52.14% | 6.0007 | 0.250286 | 79.49% |
| Six-month GRAPH | 52.54% | 52.34% | 5.9844 | 0.250342 | 79.77% |
| Twelve-month BASIC | 51.52% | 51.36% | 5.9934 | 0.250149 | 79.86% |
| Twelve-month GRAPH | 50.60% | 50.65% | 5.9870 | 0.250801 | 79.88% |
| Simple ZERO endpoint + CAL frequency probability | 52.26% | 51.82% | 5.9820 | 0.250139 | 78.89% |
| Simple ZERO endpoint + 50/50 probability | 48.70%* | 50.00% | 5.9820 | **0.250000** | 78.89% |

*The .5 probability reference breaks ties as UP for accuracy; it is a probabilistic
50/50 benchmark, not randomized directional guesses. Reference intervals above
use six-month FIT distributions. Probability reference values are identical
between the six- and twelve-month variants because CAL/VAL do not change.

There are15,823 primary observations,13 flat endpoints,15 calendar-week blocks;
November2024,August2025,June2026 validation. These are overlapping checkpoints,
not15,823 independent trades. No final test was opened. This is a development
revision informed by earlier validation, not independent confirmation.

**Conclusion: `BOUNDED_FORECAST_FAMILY_CLOSED_NO_SUPPORTED_MODEL`.** No nominee.

The six-month GRAPH model improves direction from the original experiment's
best52.15% to52.54%, and its matching original TREE_GRAPH endpoint MAE from5.9916
to5.9844 (about0.12%). But that remains worse than zero-change5.9820 by0.04%.
Its weekly-block endpoint-improvement interval is [-0.04982,+0.04296] price units,
including no benefit. Its direction probability error is worse than both50/50
and CAL-frequency controls. Merely using recent UP prevalence already reaches
52.26% accuracy without chart inputs. That is why52.54% is not a breakthrough.

Both GRAPH windows beat the endpoint reference in two of three folds, and all
models pass the marginal interval-coverage condition. Neither fact rescues their
pooled error/probability/uncertainty-of-improvement failures. Six-month GRAPH
improves pooled quantile error only0.45% against the strongest simple reference,
below the frozen2% criterion. No criterion was weakened after results.

### Stability and secondary results

Six-month GRAPH endpoint MAE versus ZERO:
November3.9499 vs3.9115; August3.6158 vs3.6223; June10.2862 vs10.3100.
Balanced direction accuracy50.21%/52.48%/49.75%. June's raw direction accuracy
52.75% therefore does not mean it distinguishes both directions well.
The nominal80% interval covers80.35%/80.74%/78.26%; pooled mean width19.36
quoted price units. Calibration is approximate and the uncertainty remains wide.

Session endpoint gains are not stable: London+1.23%/+0.94%/-0.15%; overlap
-4.59%/-0.65%/+1.62%. High-volatility subsets under each six-month FIT threshold
show endpoint changes-1.42%/-1.30%/-0.03%. No winning-looking subgroup is selected.
These descriptive groups and their sample counts are in each cell's metrics.

At15m there are16,408 rows (24 flats); six-month GRAPH accuracy50.81%, endpoint
MAE2.919457 versus ZERO2.919462: negligible difference. At240m13,480 rows (9 flats),
six-month GRAPH endpoint MAE12.8124 versus ZERO12.7695 and Brier0.25412 versus.25.
Its path-up extent MAE7.5794 versus six-month empirical8.0518 is modestly better,
but secondary range estimation does not replace the failed primary direction/size
objective. No switch to a favorable horizon or target is authorized.

Primary eligible FIT rows: six-month34,019/33,537/33,061; twelve-month
67,190/67,303/67,380; each was capped at20,000. CAL5,500/5,453/5,217 and
VAL5,205/5,260/5,358 are unchanged. Older history was not deleted or overwritten.

### Verification and closure

21 new tests plus25 original forecasting,36 dataset and152 related P1 tests pass
(234 total); pip check clean. One first-pass test had an aliased synthetic fixture,
corrected before real fitting; the final full targeted run passed. Test temp files
required normal Windows access. No whole-repository/P2 suite was claimed.

Independent checks recalculated42 pooled scores (MAE/Brier/coverage/counts/time
ordering), verified all126 cells' validation timestamps/answers against the original,
and independently reconstructed all36 saved training selections from original
admission/validity matrices plus calendar bounds/cap/purge. All passed.
Six first-fold twelve-month prediction sets reproduce original predictions within
1e-12, as expected where the FIT interval is unchanged. Artifact inspect checks
all hashes; old source code and artifacts are unchanged. No MT5/P2/config imports.

Phase2.5 is complete, and the single revision allowance is consumed. Phases3–5
have no eligible candidate and must not start with this model. This closes the
bounded forecasting family, not the whole product or P2. No more automatic
window/parameter/feature variations and no sealed TEST opening.

There is no next eligible training implementation under this experiment. A
separate possible research hypothesis is session-aware longer chart context:
the prior dataset audit recorded missing M30/H1 long windows after daily gap
resets, with H4/D1 unavailable. Whether restoring justified context helps is
unknown. It would need a separately approved, bounded data/feature experiment,
not relabeling this negative result or silently adding a third revision. Do not
fabricate candles or treat missing context as the established cause of failure.
