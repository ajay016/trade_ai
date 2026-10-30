# P1 S2: actual training runner, CPU preflight stopped the market experiment

## Outcome — 30 October 2026

**S2.1 implemented and tested. S2.2 attempted but stopped before real training.**
This is a resource-limit result, NOT a negative gold-prediction result. S3 cannot
judge the hypothesis until a complete matched comparison exists.

Saved record:
`data/research/xauusd/sequence_forecasts/icmarkets-xauusd-sequence-forecast-20261030-01`.
Status `INCOMPLETE_NO_SELECTION`; completed/started market neural runs0/0;
real estimator fits0; real epochs0; development target payloads unopened.
No final TEST, holdout, prospective or P2 outcomes opened. No task process remains.

The actual CPU preflight measured median0.478656seconds per synthetic batch.
Projection:9,448.43seconds (2h37m28s), versus frozen7,200seconds. The estimate
includes79batches×20epochs×9runs,30%headroom and600seconds for other work. It is
an estimate, not measured full training duration. It stopped after8.63seconds,
not after spending two hours. No model was accepted/rejected on forecast quality.

Torch2.15.0+cpu imported successfully. The intended70,988parameter network ran
forward/backward optimization. Synthetic loss over six updates decreased from
1.5745 to1.4904. This proves the numerical training path executes, NOT that gold
accuracy improved. Tests separately verify learning on a simple synthetic task.

## What was implemented and how it helps

`sequence_models.py`:

- `make_tcn(seed)` constructs the frozen two-branch temporal convolutional network.
  Causal left-only convolutions consume ordered M5/H1 candles; missing branches
  have zero embeddings. Three horizons are predicted jointly, no order functions.
- `train_tcn()` performs FIT-only AdamW training with per-horizon masks, fixed
  epochs/seeds, finite-gradient checks, gradient clipping and per-batch budget
  checks. `masked_loss()` excludes unavailable horizons and flat direction labels.
- `predict_tcn()` returns normalized endpoint/up/down estimates and UP probabilities
  in bounded batches. `LinearSequence.fit()/raw()` provide the flattened ordered-
  candle comparator with FIT-only scaling/constant-column removal, no clipping.
- `Calibration.fit()/predict()` use CAL only for residual quantiles/probability
  mapping. These are marginal uncertainty bands, not a joint future-price path.
- `runtime_smoke()` uses synthetic inputs only to check the CPU runtime and estimate
  the fixed nine-run cost. It does not use validation answers to change settings.

`sequence_research.py`:

- `lock_experiment()` binds unchanged S1 specification, source hashes, code and
  installed versions before fitting. Paths are constrained to P1 development roots.
- `fold_inputs()` supplies one shared20kFITpool per fold, horizon masks and a
  FIT-only volatility scale. No model gets a more favourable sample than another.
- `run_experiment()` coordinates preflight, data loading, threefold/three-seed
  training, equal-seed averaging, linear/control fits, calibration and72forecast
  cells. Neural weights, fixed FIT/CAL/VAL indices, losses, raw predictions, models,
  metrics and provenance are persisted; only complete results get a final manifest.
- `summarize()` reports all horizons, folds, conditions, calibration and week-block
  uncertainty. `checked_gate()` applies inherited thresholds and handles undefined
  relative improvements against perfect/flat references without inventing skill.
  Linear is checked against all six references; TCN also against linear using the
  same gates (concrete implementation of S1's complexity justification).
- `inspect_experiment()` verifies completed artifacts without unpickling models.
  `experiment_status()` explains incomplete runs without presenting partial fits
  as a finished comparison. An incomplete ID cannot silently restart/reset budget.

`services/market_prediction_sequence_research.py`: `main()` exposes run/inspect/
status/smoke. The service is offline and has no MT5 or Telegram integration.

This completes the training machinery for the approved hypothesis: whether ordered
candles improve direction, movement magnitude and uncertainty beyond simple
guesses and the matched prior tree. It is not a close/HOLD or TP/SL tuning model.

## What was tested, and what was not

18 new automated tests pass. They cover exact parameter count, deterministic seed,
causal convolutions, masks/gradients, real synthetic learning, FIT-only inputs,
calibration math, scale isolation, shared sampling, budget exclusion before real
labels, source binding, corruption and incomplete-run status. The full nine-run/
72-cell persistence/report path was exercised with fake estimators in a temporary
fixture; that is explicitly NOT real market training. A fixture missing the full
forecast contract was corrected; a zero-error reference exposed a division-by-zero
edge case, now handled locally without changing older frozen experiment code.

Full targeted regression:185forecast/sequence+26audit+152episode tests=363passed;
18are new. Pipcheck clean. Frozen runner code hashes and all three bound source
manifest hashes independently verified unchanged after the attempted run.
No entire-repository/P2 test claim. No real new accuracy, MAE, Brier, coverage or
profit results exist. C3's negative result and no-P1-trading approval remain intact.

Installed only nine exact previously absent CPU-runtime dependencies from the
official PyTorch CPU index, using `--no-deps` so existing packages could not be
upgraded. Versions are in `requirements-p1-sequence-cpu.txt`; NumPy2.5.0 and
sklearn1.9.0 unchanged; pipcheck clean. `.env`, `.env.example`, pyproject, broker
presets, P2 execution/risk/collector/runtime and running processes are unchanged.
Adding files to venv does not imply any existing P2 process loaded them.

## Bounded next action and phase status

- Phase1.1–1.3 and Phase2.1–2.5: completed; original model family unsupported.
- C1–C3: completed; context hypothesis unsupported.
- S1.1/S1.2: complete, historical sequences/spec unchanged.
- S2.1: implemented and tested, including actual runtime import/synthetic learning.
- S2.2: blocked by measured projected CPU budget, no market fitting started.
- S3: no forecast conclusion possible yet.
- Phase3.1/3.2 final evaluation,4.1/4.2rolling forecasts,5.1/5.2trading: conditional.

Recommendation: authorize a single **budget-only amendment from2to3hours** and a
new run ID while preserving this stopped record. Keep architecture, epochs, seeds,
inputs, folds, targets, primary horizon and gates exactly unchanged. Do not edit
the original S1 artifact or overwrite this ID. This is not a new strategy or an
extra hypothesis search. Three hours is a cap, not a guaranteed completion time.
Alternatively use faster approved compute with the unchanged two-hour cap.
The amendment is PROPOSED, not implemented/authorized automatically here. Next
work remains S2.2, then S3: actual training and a keep-or-close decision, not
another data-collection or protocol-only phase. Nothing needs to wait for new days.

## Exact VS Code PowerShell commands

Open project root and select existing `venv\Scripts\python.exe`. Venv is already
activated: use `python`, not PYTHONPATH. No `.env` changes or MT5 account switch.

**Run now: read the stopped run (no training):**

```powershell
python -m trading_app.services.market_prediction_sequence_research status --research "data\research\xauusd\sequence_forecasts\icmarkets-xauusd-sequence-forecast-20261030-01"
```

Expected `INCOMPLETE_NO_SELECTION`, projection9448.43seconds, `budget_feasible=false`,
zero neural runs/epochs/estimator fits and `running_lock_present=false`. This is
not a prediction rejection. There is no completed `report.json` or model to score.

**Verification commands (safe to repeat):**

```powershell
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Just new tests: `python -m unittest discover -s tests -p "test_market_prediction_sequence_research.py" -v`.
`python -m trading_app.services.market_prediction_sequence_research smoke` is an
optional synthetic CPU benchmark, not training on gold; timings vary. Do not
repeat until a lucky timing permits entry. All optional Torch tests should run,
not skip, in this installed environment.

**Start command, already attempted — reference only, do NOT rerun this ID:**

```powershell
python -m trading_app.services.market_prediction_sequence_research run --research-id icmarkets-xauusd-sequence-forecast-20261030-01
```

The ID names this output folder; it is not an account number. Repeating it now
fails with `incomplete run preserved` to prevent budget resets. A future approved
amendment will provide an exact new command/ID. The `inspect --research ...`
command is for a COMPLETED report; use `status` for this stopped run.

Installation was already done here; do not reinstall or upgrade packages now.
For a future matching Windows/Python environment, after dependency review:

```powershell
python -m pip install --only-binary=:all: --no-deps --index-url https://download.pytorch.org/whl/cpu -r requirements-p1-sequence-cpu.txt
python -m pip check
```

Missing-Torch/DLL errors concern installation/runtime, not forecasting ability.
Hash/contract mismatch means source/code changed: stop and inspect, do not disable
checks. Budget rejection means the declared workload does not fit the cap. Never
delete a running lock without confirming the owning research process has stopped;
this task must not stop or restart P2 processes. No new data collection is required.
