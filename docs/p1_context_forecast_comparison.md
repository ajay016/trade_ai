# P1 C3: paired forecasts with/without observed context

## Actual result — completed 30 October 2026

**C3 is implemented, trained, evaluated and independently checked. The context
hypothesis closes without a supported model.** There are small improvements in
some measures, not a convincing overall forecast advantage. This is a completed
negative experiment, not an interrupted run or proof that all gold forecasting
is impossible. Spreads/commissions did not cause this rejection: this experiment
tests price prediction without trading costs.

Artifact:
`data/research/xauusd/market_prediction_context/icmarkets-xauusd-context-forecast-20261030-01`.
All90estimator fits/63cells completed in262.76seconds (about4.4minutes including
loading/evaluation). WITHOUT reproduces every original control probability and
quantile exactly: maximum difference0 at all three horizons.

### Main question: one-hour forecasts

15,823 eligible validation checkpoints, including13flat endpoints. Direction
scores use15,810nonflat rows; these overlapping checkpoints are not15,810
independent market episodes. Validation covers three months/15calendar-week
blocks. No final-test outcomes were opened.

| Measure | Without context | With 34 context columns | Relevant simple comparison |
| --- | ---: | ---: | ---: |
| Direction accuracy | 51.94% | 51.80% | CAL-only prevalence 52.26% |
| Balanced direction accuracy | 51.96% | 52.05% | Equal-direction reference 50% |
| Endpoint average absolute error | 5.9916 | 5.9853 | Zero-change 5.9820 |
| UP-probability error, Brier (lower better) | 0.250597 | 0.249861 | Constant 50/50: 0.250000 |
| Direction ranking, AUC | 0.5212 | 0.5338 | Constant 50/50: 0.5000 |
| Mean quantile error, all3targets | 1.51089 | 1.51001 | Zero reference 1.52035 |
| Endpoint 80% interval coverage | 79.86% | 79.71% | Zero reference 79.11% |
| Average endpoint interval width | 19.5784 | 19.5345 | Zero reference 19.4903 |
| Maximum-up movement MAE | 3.6639 | 3.6668 | Empirical reference 3.7402 |
| Maximum-down movement MAE | 4.0951 | 4.0916 | Empirical reference 4.1369 |

Plain English: the new notebook reduces endpoint error by only0.0063price units
(0.105%) relative to the old model, while the no-change guess still wins. Its
direction ranking improves slightly, but ordinary correct-direction percentage
falls0.139percentage points. Better ranking, balanced accuracy, Brier and ordinary
accuracy can move differently; none is automatically a profitable trade signal.
The Brier gain over50/50 is0.055%, below the declared1% threshold. Quantile-error
gain versus the best simple reference is0.680%, below2%.

The80% uncertainty range contains79.71% of actual endpoints, which is close to
its advertised frequency. But simple reference ranges also do this, with similar
width. Useful uncertainty calibration alone does not establish useful direction
or endpoint estimates. Mean absolute price errors are not account profits/losses.

Week-block95% endpoint-error-improvement interval WITH versus WITHOUT:
[-0.00483,+0.01739]. Versus ZERO: [-0.03492,+0.02545]. Both include zero and
negative values, so a reliable endpoint improvement is not demonstrated.

### Stability, other horizons and failure criteria

| Validation month | Rows at60m | ZERO endpoint MAE | WITHOUT | WITH | WITH direction accuracy |
| --- | ---: | ---: | ---: | ---: | ---: |
| November2024 | 5,205 | 3.9115 | 3.9378 | 3.9341 | 51.47% |
| August2025 | 5,260 | 3.6223 | 3.6242 | 3.6086 | 51.98% |
| June2026 | 5,358 | 10.3100 | 10.3108 | 10.3111 | 51.95% |

WITH beats ZERO endpoint error in only1of3months. It passes2of7combined checks:
endpoint interval coverage and balanced direction above50% in two folds. It
fails endpoint improvement, quantile improvement, probability improvement,
endpoint stability across two folds and the positive week-block evidence check.

The report retains per-fold session, past-volatility and past-efficiency groups.
For example, June's HIGH_VOL group contains4,968rows: WITH endpoint MAE10.6575
versus WITHOUT10.6570 and ZERO10.6551. Some earlier groups improve; others worsen.
June LOW_VOL has only5rows and is explicitly sparse/unscored. These inspected
subgroups are diagnostic, not authorization to cherry-pick a trading session.

| Horizon | Validation rows | Accuracy WITHOUT -> WITH | Endpoint MAE WITHOUT -> WITH | ZERO MAE |
| --- | ---: | ---: | ---: | ---: |
| 15min | 16,408 | 50.35% ->50.86% | 2.9198 ->2.9200 | 2.9195 |
| 60min (primary) | 15,823 | 51.94% ->51.80% | 5.9916 ->5.9853 | 5.9820 |
| 240min | 13,480 | 50.78% ->52.50% | 12.7745 ->12.8597 | 12.7695 |

The four-hour direction gain is worth recording, but endpoint error worsens and
its Brier0.250304 still loses to50/50. We do not switch the primary horizon after
seeing this result. Nothing here validates a continuous tradable forecast system.

### Verification completed here

- 24new C3 tests;136forecast/context tests total,26context-audit tests and152
  decision-episode regression tests: **314distinct targeted P1 tests passed**.
- `pip check`: no broken requirements. Not a whole-repository/P2 test claim.
- Real `run` and `inspect` completed. No task-owned process left running.
- Independently recomputed MAE, Brier, accuracy, coverage and quantile error for
  all21aggregate score sets from saved prediction arrays; checked63cells and
  162payload hashes. Nine WITH/WITHOUT/original FIT timestamp pairs, validation
  times/answers, scales and control predictions match; bound manifests unchanged.
- Encoded input counts increased by66in every cell (new values/missingness flags),
  not34new training rows. All raw34context fields were presented to the FIT encoder.
- Initial test fixture incorrectly passed an audit result dictionary as a path;
  corrected before real training. Final tests above all passed. A nonfatal joblib
  Windows physical-core warning appeared; the real computation completed.

### Done and remaining

Phase1.1–1.3 COMPLETE. Phase2.1–2.4 and its sole revision2.5 COMPLETE/negative.
C1 audit, C2 sidecar and **C3 paired experiment COMPLETE**. This implementation
belongs exactly to C3, not a new trading or lifecycle phase.

The scheduled next decision is now the C3 closeout, recorded here: **no nominee;
stop this context hypothesis, no automatic retraining**. Phase3.1/3.2(final-test
assignment/evaluation),4.1/4.2(rolling read-only forecasts/monitoring) and5.1/5.2
(trading research/shadow/demo approvals) remain NOT STARTED for this forecast
system and conditional on a supported candidate. There is no eligible Phase3
implementation now. A distinct future experiment must explicitly change the
bounded hypothesis/plan; do not disguise more of the same tuning as the next phase.

## Question and method

C2 made 34 longer M30/H1 context inputs available. C3 asks whether those inputs
actually help predict gold, rather than assuming that more inputs mean a better
model. It does not change the question to close/HOLD or TP/SL optimization.

The same gradient-boosted forecasting system is fitted twice:

- `TREE_GRAPH`: original BASIC+GRAPH inputs, without the new context.
- `TREE_GRAPH_CONTEXT`: exactly those inputs plus the 34 C2 columns.

Both exclude SETUP columns. The parent still contains 969 columns; its GRAPH
allowlist selects 77 BASIC +220 GRAPH columns before FIT-only removal of constant
or unavailable columns. WITH adds 34 raw columns, not a different training sample.
Missingness indicators can increase the final encoded width. The original
encoder, estimator settings, target definitions and datasets are not edited.

For each five-minute checkpoint, forecasts describe the endpoint change and
maximum upward/downward movement over 15, 60 and 240 minutes, plus uncertainty.
The main decision remains the 60-minute result. For example, if gold starts at
3300 and the endpoint forecast is +2, that means a forecast of 3302 after an hour;
it is not an order, take-profit instruction, or promise about the path in between.
Direction probability is UP conditional on a nonflat endpoint, not the chance
that a proposed trade makes money. Price-unit errors are not account P&L.

Earlier FIT rows train the model. The following CALIBRATION interval calibrates
probabilities and uncertainty bands. Later VALIDATION rows measure performance.
Existing chronological gaps/purges remain intact. These three validation months
were already inspected in prior experiments; they are not a fresh final test.

Frozen comparison:

- Parent: `icmarkets-xauusd-price-forecast-dev-20261025-01`, 199,353 checkpoints.
- Context: `icmarkets-xauusd-observed-context-20261030-01`, exact timestamp join.
- Original control: `icmarkets-xauusd-price-forecast-research-20261025-01`.
- Folds 1/10/20: validation November 2024, August 2025 and June 2026.
- Original full FIT intervals, deterministic maximum 20,000 eligible FIT rows
  per cell; no new recency windows, random split, or parameter search.
- Same simple references: empirical history, zero change, recent momentum,
  50/50 direction probability, CAL-only direction prevalence.
- Two model configurations x3 horizons x3 folds =18 fitted forecasting systems;
  each normally fits three regressors, a classifier and a probability calibrator:
  90 estimator fits. Together with 45 reference cells, 63 result cells.
- Same original primary thresholds: endpoint and all-target quantile error gains of
  at least 2%; probability error gain at least 1%; 80% endpoint interval coverage
  75–85% in each fold; endpoint and balanced-direction stability in at least two
  folds; positive lower week-block error-improvement bound with at least12weeks.
- Two numerical threads, 45-minute cumulative budget. Interrupted work is
  INCOMPLETE, not a failed forecasting hypothesis. Resume verifies existing cells.

The WITHOUT predictions must reproduce the original control within 1e-12 before
any comparison is accepted. This catches accidental changes elsewhere. Frozen
request/source/code hashes, row alignment and all saved-cell hashes are checked.
Weekly intervals account for overlap by resampling calendar weeks, but are only
development summaries, not corrections for every past research search.

## Code and important functions

- `src/trading_app/decision_episodes/context_research.py`:
  `lock_comparison()` validates/binds the parent, context and earlier control,
  then freezes the specification before fitting. `append_context()` joins the
  sidecar without dropping rows or changing answers/admission. `configuration_schema()`
  allows the new inputs only for WITH. `run_comparison()` runs/resumes bounded
  offline fits; `summarize_comparison()` checks control reproduction and compares
  errors, calibration, conditions and declared gates. `paired_delta()` measures
  gains/losses on the same rows; `inspect_comparison()` verifies saved evidence
  without fitting or unpickling model files.
- `src/trading_app/services/market_prediction_context_research.py`: `main()`
  provides the `run` and `inspect` commands and a compact primary-result summary.
- `tests/test_market_prediction_context_research.py`: synthetic, isolation,
  math, provenance, corruption, resumption and estimator tests.
- Reused unchanged: `forecast_research.cell_inputs()` sets chronological samples
  and past-volatility scales; `forecast_models.fit_model()` uses scikit-learn's
  histogram gradient boosting and CAL-only logistic probability calibration;
  `forecast_metrics.score()` and `development_gate()` compute/report the original
  measures. `forecast_recency.recent_baselines()` supplies the five simple
  references; reusing this function does NOT use recency-window training.

## Commands

Open this repository root in VS Code and select its existing
`venv\Scripts\python.exe` interpreter. Your activated terminal uses `python`.
No installation or `.env` edit is needed. No MT5/P2 process needs to be operated.

Inspect the result (does not retrain):

```powershell
python -m trading_app.services.market_prediction_context_research inspect --research "data\research\xauusd\market_prediction_context\icmarkets-xauusd-context-forecast-20261030-01"
```

Tests and dependency check:

```powershell
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Recorded experiment command, not an instruction to start another experiment:

```powershell
python -m trading_app.services.market_prediction_context_research run --research-id icmarkets-xauusd-context-forecast-20261030-01
```

That exact ID is the output folder name. An identical completed request is
verified and returned without refitting. Interrupted work can resume with the
same ID only while the frozen inputs/code/settings match. Do not rename IDs to
bypass a mismatch or repeatedly search after a negative result.

Expected software success: result table, a conclusion, 90 completed fits, and
final-test/orders/P2 flags false. A negative research conclusion is not a setup
error. Tests finish `OK`; pip reports `No broken requirements found.` Git status
may list pre-existing shared work; do not discard it.

Common failures:

- `frozen C3 request differs`: inputs/code changed; preserve the old experiment,
  inspect the discrepancy rather than overwriting it.
- `control failed to reproduce`: the fair comparison is not verified; no
  performance conclusion can be drawn.
- Hash/timestamp/partition errors: damaged or mismatched artifacts; stop before
  training or reporting a result.
- `running.lock` exists: another run may own the output; do not delete the lock
  blindly or start competing jobs.
- Budget/space errors: incomplete computation, not rejection of the model.
- A joblib warning about missing Windows `wmic`/physical-core detection can fall
  back to logical cores; if the command completes it is not a failed fit. This
  runner still limits numerical work to two threads. No installation is needed.

## Boundaries and stopping rule

This adds offline forecast comparison, not a live forecast service or trading
approval. No P&L, orders, MT5 connection, Telegram data, P2 runtime, reserved TEST,
holdout or prospective outcomes are used. `.env.example` remains unchanged with
both broker presets. All new artifacts stay in ignored `data/research`.

If C3 meets the original criteria, Phase3.1 is final-test provenance assignment
before any outcome opening. Otherwise C1–C3 closes as a negative context
hypothesis. No automatic C4, extra horizon/session selection, retraining loop,
or final-test opening is authorized by a failed comparison. A genuinely distinct
future experiment requires its own bounded question; the code and evidence remain
reusable without pretending this forecast system has passed.
