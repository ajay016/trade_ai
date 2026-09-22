# P1 chart-feature component — Phase 1.1

## What this delivery is

This implements the first **runtime feature component** of the already locked
decision-episode build protocol. It turns bound saved ICMarkets Standard XAUUSD
candles into past-only chart descriptions. It is not another protocol lock, not a
complete decision-episode dataset, and not model training.

Example: if a high is above the previous two highs, we still cannot call it a
confirmed k=2 swing high. After two subsequent candles close below that high, the
component records both the original pivot time and the later confirmation time.
Only snapshots at or after confirmation can use it. Three confirmed highs/lows
can define sloping channel lines; successive highs/lows can describe UP, DOWN or
MIXED structure. These are descriptions, not automatic BUY/SELL instructions.

## What is implemented

- Complete M1/M5/M15/M30/H1 candles, UTC aligned, using saved normalized M1 OHLC.
- Candle body, range, wicks, gaps, returns, path efficiency and developing-turn
  measurements, including distances to prior extremes (current bar excluded).
- ATR20, volatility scale V, SMA/EMA20/60, Wilder RSI14 and Bollinger20.
- Strict delayed k=2/k=5 pivots, last-20 per kind, HH/HL/LH/LL structure, breaks,
  three-pivot OLS channel lines, and confirmed-pivot RSI divergence.
- Recorded spread and broker tick-volume context. Tick volume is not global
  traded volume. Higher-frame spread here is its last recorded minute's spread,
  not executable ask OHLC or an intrabar spread reconstruction.
- Broad past-five-minute checkpoints, monthly compressed feature-only shards,
  hashes, provenance, fold interval definitions and a component quality report.
- Immutable publication; an existing dataset ID cannot be overwritten. A failed
  temporary build cannot be mistaken for a published dataset.

## What is still missing

Repeated-zone clustering, separated touch counts (including third touch), channel
touch counts and all six setup-state machines remain to be implemented. A range
break flag is **not** a complete breakout/retest setup. Channel contact flags are
not a history of separated touches. H4/D1 and calendar-dependent reference levels
have no bound trading calendar and are explicitly missing, not guessed. Tick
activity, future path/geometry/wait tables, stop-bounded supervision and whole-
episode fold admission remain unfinished. The artifact lists every missing part.

Consequently `model_ready=False`, `targets_generated=False`, no ML, P&L, MT5,
orders or P2 access. Do not feed this partial artifact to earlier training CLIs.
This implementation does not change any earlier model's rejection or approval.

## Important data caveats

The historical candles were retrieved later. `available_at` means reconstructed
candle-close knowledge, **not proof of historical local arrival time**. Source
retrieval timestamps remain in the immutable raw data, linked by hashes. The
artifact explicitly denies recorded-live-arrival parity. Historical broker
execution rules are not inferred from the later-observed symbol specification.

Absent a bound session/holiday calendar, technical windows reset after missing
minutes. This deliberately reduces higher-timeframe coverage rather than filling
missing candles or declaring an unknown gap harmless. Particularly long H1
windows can remain missing. That is an input limitation to report, not an adverse
strategy outcome or a reason to silently loosen the rules.

The prior capacity audit required 20 past minutes **and an entry-minute record**.
The locked builder instead specifies any complete preceding five minutes, with
warm-up values nullable. The builder reconciles the earlier capacity count
separately and reports extra broad checkpoints. It does not use future entry
availability to decide whether a chart snapshot exists.

## Files and important functions

| File | Responsibility |
| --- | --- |
| `src/trading_app/decision_episodes/chart_features.py` | `Bar` validates candles; `FrameAggregator.push()` builds complete buckets; `ChartState.push()` updates past-only indicators and delayed swings; `ChartState.snapshot()` calculates structure/channel descriptions; `GraphFeatureStream.push()` assembles broad M5 snapshots without outcomes. |
| `src/trading_app/decision_episodes/chart_dataset.py` | `source_chunks()` validates the locked M1 source and hashes; `iter_bars()` checks every row and chronology; `build_chart_dataset()` streams monthly shards and atomically publishes; `inspect_chart_dataset()` verifies saved evidence without reopening raw markets. |
| `src/trading_app/services/decision_episode_chart_dataset.py` | `main()` provides build/inspect commands and reports incomplete/model-not-ready status plainly. No configuration, MT5 or P2 imports. |
| `tests/test_decision_episode_chart.py` | Hand-calculated math, causality, missing-data, provenance, atomic storage, failure and synthetic CLI tests. |
| `docs/p1_delivery_roadmap.md` | Records the six finite phases, subphases, bounded model comparisons and research stopping rules. |

## VS Code and commands

Open the existing project root. Select **Python: Select Interpreter** and choose
`venv\Scripts\python.exe`. Use a **separate terminal**, not P2's running terminal.
No `.env` or `.env.example` changes; preserve both broker example blocks and all
approved P2 settings. Do not change MT5 accounts. No new install is needed when
the existing editable install is working.

Run the focused tests (offline, no MT5 needed):

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_decision_episode_chart.py" -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_decision_episode*.py" -v
.\venv\Scripts\python.exe -m pip check
```

Inspect the created dataset; rerunning **inspect** is safe:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.decision_episode_chart_dataset inspect --dataset "data\features\xauusd\decision_episode_chart\icmarkets-xauusd-decision-chart-v1-20260922-01" --verify-shards
git status --short
```

Creation command for reference, **not an instruction to rerun an existing ID**:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.decision_episode_chart_dataset build --protocol "data\research_protocols\xauusd\decision_episode_build\icmarkets-xauusd-decision-episode-build-v1-20260922-01" --dataset-id icmarkets-xauusd-decision-chart-v1-20260922-01
```

The dataset ID is the literal output directory name after `--dataset-id`. It is
not an account ID, key, value to retrieve elsewhere or `.env` setting. Existing
ID means inspect what is already built. Do not create alternate IDs just to work
around a failure whose cause has not been understood.

Successful output must include
`status=CHART_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE`,
`invariant_failures=0`, `model_ready=False`, `targets=False`, `training=False`.
"INCOMPLETE" is intentional scope, not a runtime crash.

Common failures: permission denied means local filesystem access, not model
rejection; source hash mismatch means a bound file changed; count mismatch means
the input/output reconciliation needs investigation; disk warnings mean free
space before retrying; missing import means check interpreter/editable install.
Never relax source verification to bypass those errors. If needed, repair an
editable install with `.\venv\Scripts\python.exe -m pip install -e .`.

## Verification and actual result

The new 24 tests passed within all 51 related decision-episode tests, which passed
together in 2.099s. `pip check` found no broken requirements. A fresh-process import check
loaded no MetaTrader5, P2 or configuration module. No P2 runtime/suite was run.

The real build command above completed and verified all saved shard hashes:

```text
status=CHART_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE
bars=999527 checkpoints=199353 hourly=15960
invariant_failures=0 shard_hashes_verified=True
targets=False model_ready=False training=False orders=False mt5=False p2=False
```

Inspected the saved manifest and quality report, not just console output. There
are 35 monthly feature shards (September 2023–July 2026, with partial edge months),
about 726 MiB including metadata. Source candle starts span September 5, 2023
through July 2, 2026. Only 33 completed months supply the protocol's 20 development
folds; copied fold intervals are not final episode admission.

The original capacity count of 197,006 checkpoints/15,946 hourly seeds reconciled
exactly. The broader locked sampling adds 2,347 checkpoints (14 hourly). The M5
k=2 description counts are UP=51,928, DOWN=46,886, MIXED=84,019, unavailable=16,520.
Those are repeated chart snapshots, **not independent trades or wins/losses**.

H4/D1 are missing in all 199,353 snapshots because their calendar is unbound.
H1 has 8,514 missing complete buckets; the remaining 190,839 snapshots each have
at least one warm-up field (not necessarily all fields missing). Unknown-gap
resets prevent long H1 windows from becoming reliable. Do not claim full multi-
timeframe feature coverage or use these nulls as false/zero. Calendar handling is
still a Phase 1 completeness requirement, not an additional research experiment.

Conclusion: this code now computes real past-only chart inputs on the bound
history. It supplies the input side of later learning. It does not establish an
edge, improve a model's accuracy, or approve a strategy. Phase 1 is still open.

## Next step and P2 boundary

Continue Phase 1 with repeated zones/separated touches and the six independent
LONG/SHORT setup-state machines. Then add separate outcomes/supervision and
complete episode admission. The remaining phases are understandable comparisons,
bounded model training, full simulation, research decision and frozen shadow.
The full scope and stopping rules are in `p1_delivery_roadmap.md`.

This task does not start/stop/restart P2, touch runtime journals, change its
approved Exness settings, or imply which commit its running process has loaded.
P2 resumes observation/reconciliation and an acceptance report independently.
