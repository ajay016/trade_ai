# P1 price-forecast development dataset

## What this builds and why

The model needs paired examples: what the chart looked like at a decision, and
what price did afterward. This assembler joins existing immutable components;
it does not download prices, train a model or run trades. It uses no position,
stop, target, close/HOLD or Telegram outcome to define a forecasting answer.

Features and targets are separate files. A five-minute checkpoint has three
answers (15,60,240 minutes): endpoint change, maximum upward movement and maximum
downward movement from the reference bid. Primary research horizon is60 minutes.
Values are quote-price changes, NOT money earned on a position. Endpoint may be
down even when price rose first. OHLC extrema cannot establish intraminute order.

Example: reference3300, endpoint3302, highest3304, lowest3299 -> targets
`[+2,4,1]`, directionUP. This is historical truth used for learning, not a forecast.

## Important files/functions

- `decision_episodes/forecast_features.py`: `feature_schema()` defines the fixed
  BASIC/GRAPH/SETUP input allowlist; `chart_inputs()` validates latest completed
  buckets/pivot availability; `setup_inputs()` as-of joins both directions and
  refuses stale higher-frame states. Unavailable inputs are NaN, not zero.
- `decision_episodes/forecast_dataset.py`: `checked_rows()` verifies hashes,
  chronology, counts and identity; `targets()` validates cost-independent labels;
  `admit()` puts all horizons into one chronological role, with a240m boundary;
  `build_forecast_dataset()` streams monthly matrices and publishes atomically;
  `inspect_forecast_dataset()` verifies the artifact inventory/report/hashes.
- `services/market_prediction_dataset.py`: `main()` exposes build/inspect and
  readable counts. Defaults identify the existing September protocol/components.
- `tests/test_market_prediction_dataset.py`: synthetic pipeline, manual movement
  arithmetic, missingness, role boundaries, source isolation and corruption tests.

Existing chart/setup/source protocols are not changed. The new contract is
`price_forecast_dataset_v1`, under a separate `market_prediction` output root.

## Data format and boundaries

`manifest.json` contains source-manifest digests, code digests, the ordered969
input columns, category mappings, target/role definitions and20 expanding folds.
The source code computes column count; do not hard-code it in future readers.
Categorical state numbers are category IDs, not ordinal strength scores. Encode
appropriately using the schema; imputation/scaling/encoding decisions are FIT-only.

Per month, three NumPy compressed files (read with `allow_pickle=False`):

- `*.features.npz`: `time_utc_s`, `X` (rows x columns). No future targets, labels,
  validity masks, IDs or outcome metrics are included in X.
- `*.targets.npz`: `y` (rows x3horizons x3measurements), `valid`, `direction`,
  `reason`, `reference_bid`. Direction -1DOWN/0FLAT/+1UP;9 means unavailable.
  Censored y is NaN. Do not train on9 or interpret missing targets as zero moves.
- `*.admission.npz`: `roles` (rows x20folds),0excluded/1FIT/2CALIBRATION/3VALIDATION.
  Same monthly row indices link all three files. Source checkpoint IDs are
  validated before assembly; source and UTC timestamp give a reproducible identity.

Every checkpoint requires decision>=role start and decision+240minutes<role end.
This conservative shared-horizon purge applies even if the240m answer is censored.
Inherited one-day fold gaps remain. Overlapping observations within a role are
not independent experiments. Earlier development validation can enter a later
fold's FIT chronologically; no final test is assigned here.

The last pre-cutoff candle ends exactly at2026-07-03T00:00Z. Its checkpoint is
retained with unavailable future targets. Checkpoints after that boundary and
complete target windows crossing it are rejected. This is not an extension into
sealed dates. A full-build test caught and corrected an initially too-strict
checkpoint-equality rejection; the failed build published no finished dataset.

H4/D1 remain unavailable without a recorded calendar. Existing graph features can
use past recorded spread in their volatility normalization, but no future spread
or execution cost enters these target values. Features are reconstructed bar-close
knowledge, not evidence that software received those bars live at that time.

Only explicitly bound development chart/setup/price_paths shards are parsed.
No tick, lifecycle-label, raw-market, P2 or sealed-outcome payloads are read.
Input metadata inspection may verify sizes and quality reports for the existing
component inventory without opening other outcome payloads.

## Commands (VS Code PowerShell, venv already active)

Open the repository root in VS Code and select `venv/Scripts/python.exe`.
No .env changes, MT5 login, PYTHONPATH setting or dependency installation needed.

```powershell
# Inspect the artifact after it has been built; safe to repeat.
python -m trading_app.services.market_prediction_dataset inspect --dataset "data\features\xauusd\market_prediction\icmarkets-xauusd-price-forecast-dev-20261025-01" --verify-shards --examples

# New tests and related P1 regressions (offline; no MT5 needed).
python -m unittest discover -s tests -p "test_market_prediction_dataset.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Creation command (only when that output directory does not already exist):

```powershell
python -m trading_app.services.market_prediction_dataset build --dataset-id icmarkets-xauusd-price-forecast-dev-20261025-01
```

The ID is the output folder name, supplied by the command; no external account or
service ID is needed. Do not rebuild a completed ID. Inspect it instead. A later
intentional new experiment must use a new name; never overwrite old evidence.

Success says `PREDICTION_DEVELOPMENT_DATASET_READY`, horizon counts,
`training=False orders=False final_test_assigned=False`. Hash verification with
inspect says `shard_hashes_verified=True`. Tests finish with `OK`; pip check says
`No broken requirements found`. None of these is a model accuracy result.

Common failures:

- `dataset ID exists`: previous output is preserved; run inspect.
- `binding mismatch`/`hash mismatch`: inputs changed or wrong sources selected;
  stop, inspect provenance, do not bypass checks.
- `join mismatch`: feature/answer checkpoint inventory differs; no partial output
  is published. Repair source selection or the builder, not the answers.
- `need at least 2 GiB free`: free disk space, then retry. Below512MiB during a
  build fails without publishing a finished dataset.
- `Permission denied`: Windows/local sandbox access problem, not a market result.
- `ModuleNotFoundError`: select the existing venv, then `python -m pip install -e .`.

## Results and next step

No training occurs in this delivery. Next: freeze and run the six-configuration forecasting comparison
and simple forecasting baselines, as Phase2 in `p1_market_prediction_plan.md`.
Do not substitute close/HOLD fitting or wait for full lifecycle assembly.

### Verified real build — 25 October 2026

Artifact: `data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01`.
The build has already run successfully. Run inspect, not the creation command.

- 199,353 checkpoints across35 monthly partitions (September2023–July2026;
  first/last months partial),969 input columns,20 expanding development folds.
- 313,826 setup-frame snapshots read and as-of joined. 105 compressed NumPy
  files plus report/manifest,183,416,740 bytes total (about175MiB).
- Complete answers BEFORE fold admission:15m197,037;60m190,190;240m163,172.
  These horizons overlap and are not independent trades or model predictions.
- Primary60m usable FIT/CALIBRATION/VALIDATION: first fold67,190/5,500/5,205;
  last fold173,629/5,217/5,358. Development validation covers November2024 through
  June2026; no final test was assigned or opened.
- 969 columns =77BASIC +220GRAPH +672SETUP descriptors. They are not969 independent
  trading strategies. 154 columns are entirely missing in this archive. Many
  touch-count fields do not apply to their setup family; strict gap resets also
  prevent long M30/H1 windows from warming up across daily closures. Preserve
  this limitation. Training must determine/drop unusable columns using FIT only,
  not select columns from validation performance. Do not fabricate calendar bars.

36 new automated tests passed;152 existing related P1 tests passed; pip check
reported no broken requirements. Import isolation: MT5/P2/config all not imported.
The initial sandbox test run failed due to Windows temp permissions; rerunning
the offline tests outside that sandbox succeeded. No full P2 test suite was run.

Full artifact inspect with `--verify-shards --examples` passed. An independent
NumPy/stdlib verifier checked all199,353 rows,35 partitions,20-fold role matrices,
target masks/shapes, missingness counts and aggregate counts without calling the
builder's arithmetic/admission helpers. Four complete horizons from the first
two checkpoints were recalculated from original bound M1 OHLC; two missing
four-hour horizons were correctly censored. All checks passed.

Example at2023-09-05 19:15UTC: reference bid1925.94; after60minutes endpoint
change-0.07, maximum rise1.40, maximum fall0.17. So price rose as high as1927.34
along the way, but ended at1925.87. A direction label alone would miss that path.
These are historical answers, not forecasts or hypothetical profits.

Conclusion: **Phase1.1–1.3 prediction development assembly is complete for the
declared available inputs.** The evidence is correct paired data, not improved
accuracy or a validated trading edge. Next is the actual Phase2 forecasting
experiment; complete lifecycle assembly and H4/D1 context remain deferred.
