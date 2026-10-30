# P1 S: bounded ordered-candle forecast experiment

Latest: S2.1 is now implemented/tested. S2.2 stopped at CPU preflight before real
training; see `p1_sequence_forecast_training.md` for the measured budget limit and
status/start commands. The S1 record below is historical; its artifact/spec remain
unchanged. No new forecast-quality result or model approval exists.

## Current outcome — S1 completed 30 October 2026

S1 is implemented, tested, built on real historical inputs and independently
checked. **S2 model training and S3 forecast judgement have NOT happened.**
The previous C3 result stays negative; no P1 model is approved for trading.

The owner approved the proposed S1–S3 follow-up after C3. This narrowly permits
one small offline neural experiment after the already completed simple baselines;
it is not permission for RL, large-model searches, orders or P2 changes.

Real artifact, already built here:

`data/features/xauusd/candle_sequences/icmarkets-xauusd-candle-sequences-20261030-01`

| Input | Unique actual candles | Checkpoints with full window | Partial warmup | Current frame unavailable |
| --- | ---: | ---: | ---: | ---: |
| M5, last 96 observed candles | 199,353 | 199,258 | 95 | 0 |
| H1, last 48 observed candles | 15,920 | 190,275 | 564 | 8,514 |

All 199,353 parent checkpoints are retained in exactly the same order across
35 monthly partitions. Total artifact size 4,819,112 bytes (4.82 decimal MB).
Full window means the required number of observed candles, NOT uninterrupted
clock time. Weekends/outages can make 48 H1 candles span more than 48 hours.
This is reused ICMarkets development history, not a new broker download.

## What changed, in ordinary language

Previously the models saw numerical summaries of a chart: indicators, swing
measurements and setup states. Those bounded comparisons did not establish
reliable forecast superiority. More context columns did not fix that.

This experiment asks a different question: can a model learn something useful
from the **order of the actual candles** that our summaries did not preserve?
Two recent charts might have similar averages but one consists of a sharp rise
then a gradual retreat, while the other rises steadily. The ordered representation
keeps that distinction. It adds no new market information and may still fail.

At each five-minute checkpoint we now reconstruct two notebooks: the last 96
complete M5 candles and the last 48 observed complete H1 candles. Each candle
has open, high, low, close, age, preceding gap and an observed/not-observed mask.
No H1/D1 upward prerequisite is imposed. Future direction remains either up or
down; extrema and uncertainty are separate forecast outputs, not order requests.

For example, with current gold price 3300 and a past volatility scale of 2,
a candle with OHLC 3298/3302/3297/3301 is encoded as -1/1/-1.5/0.5.
The scale makes moves comparable across periods; it is not a proposed stop loss.
Scales/fallbacks must use past prices and FIT-only estimates in S2. S1 stores raw
prices and accepts a supplied scale when assembling a batch; it estimates no
validation statistics. A masked zero is padding, not a fake zero-price candle.

The last candle of a frame is usable only when its expected completed bucket is
present. If the current expected H1 bucket is missing, the whole H1 branch is
masked for that checkpoint. Earlier bank history is retained internally for
later valid checkpoints. We do not fill gaps or claim they are scheduled closures.

## Finite experiment and stopping conditions

S1.1 **DONE:** causal candle banks, indexed windows and tests. Store each candle
once rather than repeat a large rolling-history tensor. Batches are limited to
4096 checkpoints; source hashes, chronology, exact joins and atomic publication
protect against accidental reuse of corrupted/incomplete data.

S1.2 **DONE:** freeze architecture, inputs, sampling, references, budgets and gates
in `sequence_windows.EXPERIMENT`, copied with its hash into the artifact's request
and manifest. Metadata/dependency-resolution preflight completed; runtime training
preflight belongs to S2. This is not a claim that the neural runtime is installed.

S2.1 **NEXT:** implement the fixed regularized linear sequence comparator and one
small temporal convolutional network (TCN), plus matched references and reporting.
Check the CPU dependency additions, runtime import, synthetic learning/causality,
parameter count and bounded compute estimate before real fitting. No further
protocol-only preparation cycle is scheduled: implement and run the comparison
in S2 if the runtime fits the declared budget.

S2.2 **NOT STARTED:** actual development training/evaluation. Fixed folds 1/10/20
(validation November 2024, August 2025, June 2026); 15/60/240-minute targets,
primary 60. Inherited chronological FIT/CAL/VALIDATION boundaries, purging and
per-horizon target eligibility are unchanged. No random split of overlapping
observations; no filtering out hard examples based on sequence availability.

Two feature approaches: flattened ordered candles with regularized linear
models; one two-branch causal TCN. References are no-change, momentum, empirical
history, fair 50/50, calibration-only prevalence and a matched refit of C3's
TREE_GRAPH_CONTEXT configuration. Thus improvement must beat simple forecasts,
not merely a weak previous model. Do not reuse old control scores as if FIT
samples were identical when the joint sequence training pool differs.

Implementation clarification frozen BEFORE training: choose at most 20,000
chronologically spaced FIT checkpoints eligible for at least one horizon **once
per fold**, then mask invalid horizons in every model/reference loss. The TCN
predicts all three horizons jointly: nine movement medians plus three direction
logits. This makes three folds times three fixed seeds **nine neural runs**, not
27 independent horizon runs. Refit the tree/linear models on the identical
shared pool with the same horizon masks for a fair comparison.

TCN: 70,988 intended parameters, two seven-channel branches, width 32, six
two-convolution residual blocks with dilations 1/2/4/8/16/32, kernel 3, left-only
padding, ReLU, dropout 0.1, concatenated last-step readouts, linear 12-output head.
AdamW lr0.001/weight-decay0.01, batch256, gradient-norm cap1, 20 fixed epochs.
Masked normalized L1 plus binary cross-entropy; no best-epoch selection on VAL.
Three seeds 1729/1730/1731, equally averaged before CAL calibration; no best-seed
selection. Linear Ridge alpha1000/logistic C0.01, max500iterations. FIT-only
transforms; existing CAL probability mapping and residual-quantile uncertainty.
Two CPU threads; maximum 7200 seconds cumulative training budget. No architecture,
lookback, horizon or parameter sweep; **zero revisions**. If runtime/dependencies
or resource limits prevent completion, report INCOMPLETE, not a model rejection.

S3 **NOT STARTED:** report direction accuracy/balanced accuracy/AUC/Brier,
endpoint and up/down movement errors, quantile errors, interval coverage AND
width, sample counts and performance across chronological/volatility/session
conditions. Overlapping checkpoints are not independent market events. Use
week-block comparisons and disclose repeated development-month inspection.

Inherited primary gates: at least 2% endpoint-MAE improvement, 2% aggregate
quantile-error improvement and 1% Brier improvement over strongest relevant
references; 80% endpoint intervals must cover 75–85% in each fold, with positive
endpoint/balanced-direction evidence in at least two folds; at least 12 week
blocks and a positive lower 95% block improvement bound. The TCN must justify
its complexity against LINEAR_SEQUENCE, not just beat the old tree. Range-only
or direction-only gains do not approve the whole system. Publish all results.

If unsupported: close S, preserve the negative result, no automatic rescue loop.
If supported: Phase3.1 assigns genuinely uninspected final provenance without
opening outcomes; Phase3.2 evaluates one frozen candidate once. Only then consider
Phase4 read-only rolling forecasts and Phase5 separate cost/risk/trading tests.
The final test remains unassigned/unopened; existing P1/P2 reservations are not
available simply because this new experiment needs a test.

## Actual checks and limits

- 31 new tests pass; 167 forecast/sequence +26 chart-audit +152 decision-episode
  tests = **345 distinct targeted P1 tests passed**. No full repository/P2 claim.
- All 35 parent feature hashes and all 199,353 timestamps independently verified;
  101,808 independently reconstructed window scalars and 156 directly sampled
  source OHLC values match. CLI inspect with full shard verification also passed.
- Tests cover future-price perturbations, gaps, month continuity, masks, repeated
  completed candles, corrupt hashes/semantic arrays, no overwrite, interrupted
  publication, forbidden outcome reads and disk limits. A synthetic test initially
  shared mutable snapshot references; fixed the fixture and reran successfully.
- `pip check`: no broken requirements. Python3.13.8/64-bit, NumPy2.5.0,
  scikit-learn1.9.0 unchanged. **Torch is not installed and was not imported.**
- Official CPU-index `pip install --dry-run` resolved torch2.15.0+cpu plus eight
  currently absent dependencies, with zero existing-package replacements when
  NumPy/sklearn were pinned. Saved ignored report:
  `data/research/xauusd/p1-sequence-dependency-preflight-20261030-01.json`.
  This establishes wheel/dependency resolution only, not DLL/import correctness,
  learning behaviour, training speed or a guarantee of no future conflicts.

No new model fitted, no accuracy measured, no development target/admission
payloads opened, no final-test/holdout/prospective outcomes opened, no P&L/orders.
No MT5 connection, Telegram/P2 runtime/settings access, package installation or
background collector. Historical bar-close availability is reconstructed, not
a claim that these bars were recorded live with original arrival timestamps.

## Files and important functions

- `decision_episodes/sequence_windows.py`: `CandleIndex.push()` validates and
  deduplicates completed candles; `batch_windows()` assembles ordered normalized
  masked windows. `CONTRACT` and `EXPERIMENT` define the immutable specification.
- `decision_episodes/sequence_dataset.py`: `build_sequence_dataset()` binds audited
  sources, joins timestamps and publishes monthly banks; `inspect_sequence_dataset()`
  verifies saved metadata/hashes/semantics; `load_sequence_dataset()` loads compact
  banks; `environment_preflight()` reports installed versions without importing
  Torch or changing the environment.
- `services/market_prediction_sequences.py`: `main()` exposes build/inspect/preflight.
- `tests/test_market_prediction_sequences.py`: 31 offline tests of these guarantees.
- Active plan, shared handoff, commands and file map updated. `.env.example` and
  `.env` unchanged; both broker presets preserved. There is no S1 setting to add.

## Exact VS Code PowerShell commands

Open the repository root, select `venv\Scripts\python.exe` using Python: Select
Interpreter. Your venv is already activated; use `python`, no PYTHONPATH required.
No MT5 account change or Telegram command is needed.

**Run now if you want to inspect what I already built:**

```powershell
python -m trading_app.services.market_prediction_sequences inspect --dataset "data\features\xauusd\candle_sequences\icmarkets-xauusd-candle-sequences-20261030-01" --verify-shards
```

Expected: `SEQUENCE_INPUTS_BUILT_NOT_TRAINED checkpoints=199353 rows_dropped=0`,
M5 full199258/partial95, H1 full190275/partial564/unavailable8514. All training,
target-access, order and P2 flags print False. That means S1 is ready, not trained.

**Tests / non-mutating environment check (already run here):**

```powershell
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
python -m trading_app.services.market_prediction_sequences preflight
git status --short
```

Expected counts167/26/152 and `OK`; pip says `No broken requirements found`.
`TORCH_NOT_INSTALLED` is expected now, not a broken S1 installation. S2 performs
the dependency/runtime step. Git may still show unrelated owner/P2 work; do not
clean or stage it wholesale. To run only new tests, use
`python -m unittest discover -s tests -p "test_market_prediction_sequences.py" -v`.

**Recorded build command, ALREADY EXECUTED — do not run again with this ID:**

```powershell
python -m trading_app.services.market_prediction_sequences build --dataset-id icmarkets-xauusd-candle-sequences-20261030-01
```

The ID is the output folder name, already supplied in that exact command. You
do not need an account ID or invent another value. It uses the bound existing
prediction dataset and C1 audit as defaults. An existing-ID error protects this
completed artifact; inspect it instead. Missing-source errors mean the bound
earlier artifacts are absent; hash/contract errors mean stop and inspect changed
sources, not bypass checks. Low disk aborts without publishing partial output.
Import errors generally mean VS Code selected the wrong interpreter/editable
installation; choose the existing venv, and only if necessary run
`python -m pip install -e .`. No neural installation or training command is needed
from you during S1. S2 is the next implementation, not something running silently.
