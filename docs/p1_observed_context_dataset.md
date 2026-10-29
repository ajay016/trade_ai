# P1 C2 observed-candle context — implemented and built, 30 October 2026

## What this does, in plain English

The original feature notebook discarded its indicator history whenever a candle
interval was missing. That protected its meaning of continuous time, but prevented
longer M30/H1 indicators from warming up. C1 measured that limitation.

C2 creates a SECOND notebook. It keeps the last observed complete candles across
breaks, together with their real timestamps and information about those breaks.
The first notebook remains unchanged. C3 has now compared predictions with and
without the second notebook: small mixed changes, no supported forecast model.
See `p1_context_forecast_comparison.md` for the completed30October experiment.
The availability gains below remain valid; they are not prediction-accuracy gains.

Example: 60 observed hourly candles can span more than 60 clock hours because of
overnight/weekend gaps. We can calculate their average without inventing the
missing candles, but must not call it an uninterrupted 60-hour average. The new
inputs explicitly describe the span and gaps. This is not a rule to BUY whenever
an hourly average rises, and does not introduce an H4/D1 alignment requirement.

## Actual build result

Input is the previously inspected DEVELOPMENT dataset
`icmarkets-xauusd-price-forecast-dev-20261025-01`, bound to the completed C1 audit.
The builder reads its saved chart snapshots, not MT5 or another broker feed.

Output: `data/features/xauusd/observed_context/icmarkets-xauusd-observed-context-20261030-01`.
199,353 exact matching checkpoints, 35 monthly files, **34 additional columns**.
Approximately 5.7 MB for data/report/request; original 969 columns remain in their
original directory. No copied or changed labels, folds, or row-admission matrices.

| Input available at a checkpoint | Original strict context | New observed context |
|---|---:|---:|
| H1 EMA20 distance | 16,270 / 8.16% | 190,599 / 95.61% |
| H1 EMA60 distance | 0 / 0% | 190,131 / 95.37% |
| H1 return across 60 observed intervals | 0 / 0% | 190,119 / 95.37% |
| M30 EMA20 distance | 106,505 / 53.43% | 195,315 / 97.97% |
| M30 EMA60 distance | 0 / 0% | 195,081 / 97.86% |
| M30 return across 60 observed intervals | 0 / 0% | 195,075 / 97.85% |

These percentages describe FEATURE AVAILABILITY, not accuracy or profitable
trades. Denominator: all 199,353 checkpoints, not a target-valid validation subset.
M30/H1 complete candles: 32,600/15,920. Retained gap counts: 761/754, exactly matching
C1. Missing current buckets, initial warmup and undefined denominators stay missing.

**Conclusion: longer context is now computable and saved for the comparison.
Its predictive benefit is NOT TESTED.** No model nomination or trading approval.

## Exact fields and time semantics

Each frame has ten observed-bar fields (prefix `OBS_M30.` or `OBS_H1.`):
`rsi14`, `atr20`, `return_20`, `ema20_distance_V`, `ema60_distance_V`,
`sma60_distance_V`, `ema60_slope_V`, `return_60`, `efficiency_60`,
`compression20_60`.

Plus seven metadata fields per frame:

- `bars_retained`: up to 61 completed observed candles.
- `span_minutes`: from the first retained candle's start to the last one's end.
- `missing_minutes`: sum of intervals between retained complete candles.
- `gap_count`: number of those positive intervals.
- `max_gap_minutes`: largest such interval in the retained window.
- `bucket_age_minutes`: elapsed time since the current completed bucket ended.
- `cumulative_gap_count`: all earlier gaps in the recursive EMA/RSI history.

EMA/RSI advance once per observed candle, with the same seeds/formulas as the old
calculation, not once per missing clock interval. True range includes the actual
observed price jump after a gap. The normalization scale retains the original
ATR20/median-spread/tick-size formula, now over observed candles. This is feature
scaling, not a newly introduced execution-cost test.

Gap metadata concerns COMPLETE buckets: it can include discarded partial buckets.
It does not prove broker-outage duration or classify a gap as a scheduled closure.
The policy is frozen with no gap-duration optimization. A missing expected CURRENT
bucket still makes all 17 outputs for that frame unavailable; internal memory is
retained but stale values are not published. No H4/D1 or synthetic candle added.

Historical timestamps represent reconstructed candle-close knowledge; original
source retrieval provenance remains bound. Live arrival parity is not yet proven.
The later C3 join must match the bound parent timestamps exactly, append these
columns, and retain existing FIT/CAL/VAL roles, purges and target-validity masks.

## Files and important functions

- `decision_episodes/observed_context.py`: `ObservedContext.push()` consumes one
  complete bucket; `values()` calculates the ten fields and seven metadata values.
  `ContextStream.push()` deduplicates repeated M5 snapshots and rejects future,
  stale or changed completed candles. No label/model/MT5 argument exists.
- `decision_episodes/context_dataset.py`: `bind_inputs()` verifies the C1 audit,
  parent contract and chart hashes. `build_context_dataset()` builds month-sized
  `X_context`/`time_utc_s` arrays and publishes only a completed artifact.
  `inspect_context_dataset()` verifies the saved result; `verify_shards=True`
  additionally checks array hashes, timestamps, shapes and availability counts.
- `services/market_prediction_context.py`: `main()` exposes build/inspect with
  readable output and safe errors. The input/output IDs are folder names, not
  broker accounts or credentials.
- `tests/test_market_prediction_context.py`: 30 synthetic/offline tests for math,
  causality, gap semantics, identity, immutability and forbidden-source access.
- Active plan and shared handoff/command/file maps contain the updated C2/C3 status.

Existing chart/forecast/model/simulator/P2 execution code is UNCHANGED. This sidecar
does not plug itself into the old trainer automatically; C3 integration is next.

## Verification actually performed

- Implemented and tested: 30 new tests. Contiguous-history parity checks all ten
  fields against the old calculation for both frames; gap tests check real span,
  observed jumps, warmup, flat cases and missing-current-bucket behavior.
- Causality test perturbs later raw candles and verifies earlier outputs do not
  change. Its first fixture was too short to warm up indicators; expanded to 30
  hours, then rerun successfully. No runtime workaround was made for that fixture.
- Final regression: 112 forecasting tests (includes the 30 new), 152 related
  decision-episode tests, 26 C1 tests = **290 distinct passing targeted P1 tests**.
  `pip check`: no broken requirements. This is not a full P2/shared suite claim.
- Real build command ran to completion; saved output inspected with shard checks.
- Independent checks: all 199,353 timestamps aligned to parent, all 34 availability
  counts reconciled, all 35 parent FEATURE payload hashes unchanged. Independently
  recomputed 4,311 sampled numerical feature values over the first two months,
  carrying state through their month boundary; all agreed within 1e-10 tolerance.
- No real target/admission/reserved outcomes opened, no training or trading, no P2
  runtime access, no collector/account/settings changes. No task process left running.

## Commands now — existing activated venv in VS Code PowerShell

Open the existing repository root and select `venv\Scripts\python.exe` as VS
Code's interpreter. No installation, PYTHONPATH, MT5 login or `.env` edits needed.
Both ICMarkets and Exness `.env.example` presets are unchanged.

The build is ALREADY DONE. Read it now; do not rebuild with the same ID:

```powershell
python -m trading_app.services.market_prediction_context inspect --dataset "data\features\xauusd\observed_context\icmarkets-xauusd-observed-context-20261030-01" --verify-shards
```

Successful output includes `checkpoints=199353 additional_columns=34`, the table
counts above, `OBSERVED_CONTEXT_BUILT_PREDICTIVE_BENEFIT_NOT_TESTED`, and false
flags for training, target/test opening, orders and modification of old features.

To repeat the targeted tests/dependency check (no trading processes started):

```powershell
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m pip check
git status --short
```

Expect 112/152/26 tests ending `OK` and `No broken requirements found.` Pre-existing
dirty/untracked files in Git status are not setup failures; do not reset them.
To run only the 30 new tests: `python -m unittest discover -s tests -p "test_market_prediction_context.py" -v`.

Historical command already executed, NOT a request to run it again:

```powershell
python -m trading_app.services.market_prediction_context build --dataset-id icmarkets-xauusd-observed-context-20261030-01
```

`dataset ID exists`: use inspect. Missing file: check working folder/local data.
Hash/binding/chronology mismatch: stop and investigate, never bypass or overwrite
the frozen source. Low-space failure: incomplete output is not published; free
space before retrying. No C3 training command exists yet.

## Where we are and next step

Original Phase1.1–1.3 complete. Original Phase2.1–2.5 complete, closed with no
supported model. Follow-up C1 audit complete; **C2 implemented, built and verified
here**. **C3 NEXT**, from the recorded plan: one fixed TREE_GRAPH comparison with
and without this context, unchanged chronological roles/cap/primary60/gates,
15/60/240-minute forecasts and simple baselines, no parameter/window search.
Publish direction, movement, uncertainty and failure results; close this hypothesis
if unsupported. Current development months remain previously inspected, not a final test.

Original Phase3.1–3.2 final evaluation, 4.1–4.2 read-only rolling forecasts, and
5.1–5.2 trading translation/shadow/demo remain conditional on appropriate evidence.
The system cannot yet claim validated continuous predictions or P1 trade readiness.
