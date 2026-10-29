# P1 chart-context availability audit — 29 October 2026

**30 October continuation:** C2 is now implemented, built and verified; C3 is next.
See [observed-candle context dataset](p1_observed_context_dataset.md). The dated C1
results and next-step description below are preserved as the original audit record.

## Outcome in plain English

We found a specific input limitation, **not a successful prediction model**.
The original chart builder forgets its indicator history whenever a complete
candle is missing. That protects its claim of continuous time. But a 60-candle
hourly average needs 60 completed hourly candles in a row. In this dataset the
longest such sequence is only 22. The model therefore never receives that average.

Think of trying to calculate a student's 60-day average but throwing away the
notebook every weekend. The calculation never gets enough entries. A different
calculation could use the last 60 observed days and explicitly record the breaks.
Those two calculations mean different things; we must not silently replace one
with the other or pretend that a missing day was observed.

This was already identified as a possible limitation in Phase1. This delivery
quantifies it and reconciles it with the exact features passed to the models.
It does NOT prove that missing context caused the failed forecasts or that repaired
inputs will create an edge. No accuracy score changed today; no new model trained.

## Real artifact inspected

- Input: `data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01`.
- Output: `data/research/xauusd/chart_context_audit/icmarkets-xauusd-chart-context-20261029-01`.
- 199,353 checkpoints, 35 monthly partitions, 969 columns; September 5, 2023
  19:15 UTC through July 3, 2026 00:00 UTC. Previously inspected DEVELOPMENT only.
- Of 154 entirely missing columns, 4 are BASIC, 14 GRAPH and 136 SETUP. Do not
  describe all 154 as broken indicators: setup-strength fields can be inapplicable.

| Measurement | M30 | H1 |
|---|---:|---:|
| Distinct complete candles | 32,600 | 15,920 |
| Gap resets | 761 | 754 |
| Longest uninterrupted sequence | 45 candles | 22 candles |
| Checkpoints with a current complete frame | 195,435 | 190,839 |
| EMA20 distance available | 106,505 / 53.43% | 16,270 / 8.16% |
| EMA60 distance available | 0 / 0% | 0 / 0% |
| Return across 60 candle intervals available | 0 / 0% | 0 / 0% |

Percentages use ALL 199,353 checkpoints, not only target-valid validation rows.
EMA20 distance is divided by the existing volatility scale, which requires 21
completed candles. A return across 60 candle intervals requires 61 closes.

Most higher-frame gaps start at 20/21 UTC, but this audit does not classify them
as scheduled closures. A gap between complete H1 buckets can include discarded
partial buckets; a two-hour bucket gap does NOT prove a two-hour broker outage.
Missing expected buckets remain missing and are counted separately from warmup.

The report also counts an intentionally optimistic upper bound: ignoring all
resets would supply enough observed buckets for the 60-interval return at 195,075
M30 / 190,119 H1 checkpoints. These are **counts, not computed valid features**;
unknown gaps, zero denominators, and other quality checks are not waived.

## What changed and which functions do it

- `src/trading_app/decision_episodes/context_audit.py`:
  - `FrameAudit.push()` deduplicates repeated M5 snapshots of each M30/H1 candle,
    reconstructs uninterrupted sequence lengths, validates the recorded resets,
    and separates warmup, missing-frame and other missing-field reasons.
  - `FrameAudit.report()` exposes counts, monthly availability and the explicitly
    optimistic no-reset count bound. It calculates no replacement prices/features.
  - `audit_context()` follows the forecast manifest's bound chart source only,
    verifies hashes/current feature implementation, streams past chart snapshots,
    and compares their missingness to every saved BASIC/GRAPH matrix column. It
    publishes request/report/manifest together under a new immutable audit ID.
  - `inspect_audit()` verifies and reads the small saved audit, without reopening
    chart matrices, markets, targets, model artifacts or any P2 files.
- `src/trading_app/services/chart_context_audit.py`: `main()` provides `run` and
  `inspect` commands with readable counts and safe errors.
- `tests/test_chart_context_audit.py`: 26 offline tests of real synthetic chart
  snapshots, daily resets, warmup thresholds, flat-price cases, stale/future data,
  source corruption, no-target access, immutable output and the CLI.

Relevant existing code, UNCHANGED: `ChartState.push()` in `chart_features.py`
resets at gaps; `ChartState.snapshot()` calculates indicators; `GraphFeatureStream`
rejects stale/incomplete buckets. `forecast_features.chart_inputs()` maps those
past-only values to the original model inputs. No original feature policy changed.

## Tests and evidence, kept separate

- Implemented: feature-only audit and inspect CLI, with safety/chronology comments.
- Automated tests actually run: 26 new + 82 forecasting + 152 decision-episode
  regression tests = **260 passing tests**. This is targeted P1 testing, not the
  entire shared/P2 suite. `pip check`: no broken requirements.
- Real command actually run: completed audit on the bound artifact above, then
  its `inspect` command. No operator rerun required.
- Independent checks: recomputed all 969 per-column availability counts directly
  from feature matrices; reconciled 199,353 rows, both reset totals with the old
  chart report, run-length totals, gap totals and missing-snapshot totals.
- Conclusion: a measurable input limitation; predictive benefit is still unknown.
  Phase2's closed negative result remains unchanged. No final-test opening.

## Commands now (VS Code PowerShell, existing venv already active)

Open the existing repository root and select `venv\Scripts\python.exe` as VS
Code's Python interpreter. Editable installation already works; no PYTHONPATH,
new environment, MT5 login or `.env` edit is needed. Both broker examples remain
unchanged. These commands do not start/stop Telegram execution.

Read the completed result; **run this now, not the build command again**:

```powershell
python -m trading_app.services.chart_context_audit inspect --audit "data\research\xauusd\chart_context_audit\icmarkets-xauusd-chart-context-20261029-01"
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

The test commands verify the audit (26), forecasting components (82) and related
chart/dataset components (152), respectively. Successful tests end `OK`; dependency
check says `No broken requirements found.` Git status may show other pre-existing
work; it is not a test failure and must not be reset or staged wholesale.

Successful inspection includes:

```text
checkpoints=199353 entirely_missing_columns=154/969
H1: complete_buckets=15920 resets=754 longest_contiguous_buckets=22
M30: complete_buckets=32600 resets=761 longest_contiguous_buckets=45
conclusion=INPUT_CONTEXT_LIMITATION_MEASURED_NOT_CAUSE_OF_MODEL_FAILURE_PROVEN
training=False targets_opened=False test_opened=False orders_enabled=False feature_policy_changed=False
```

Record of the build command already executed (do not repeat with this ID):

```powershell
python -m trading_app.services.chart_context_audit run --audit-id icmarkets-xauusd-chart-context-20261029-01
```

An ID names the local output folder, not an account or broker login. `audit ID
exists` means use `inspect`. Hash/implementation mismatch means the inputs differ
from the frozen evidence: stop and inspect, do not bypass the check. Missing path
usually means the wrong working folder or unavailable local data. A chronology or
missingness mismatch means the audit cannot safely substantiate its result.

## Phase status and next concrete delivery

- Original Phase1.1–1.3: completed dataset.
- Original Phase2.1–2.5: completed comparisons, **closed with no supported model**.
- New bounded follow-up C1: **implemented, run, inspected, complete** here.
- C2 NEXT: one additional observed-complete-bucket M30/H1 context representation,
  with elapsed-time and gap metadata; preserve strict original features and labels.
  Implement/test/build together, not another documentation-only delivery. No H4/D1,
  synthetic candles, extra targets, source acquisition or P2 operation.
- C3 AFTER C2: one paired forecasting experiment with/without this context, fixed
  TREE_GRAPH/settings/horizons/gates and simple baselines; no tuning loop. Stop
  this hypothesis if it fails. It is not a promise of improved accuracy.
- Original Phase3.1–3.2 final evaluation, Phase4.1–4.2 rolling read-only forecasts,
  Phase5.1–5.2 trading translation/shadow/demo remain pending and conditional.

The audit can diagnose input availability. It cannot predict current XAUUSD,
classify all market closures, repair historical inputs, approve trading, or open
an order. No process from this task is left running.
