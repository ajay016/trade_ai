# Causal dynamic-exit dataset — 30 September 2026

## What was built and why

Phase **3.1 protocol / 3.2 dataset construction** now has an implemented, executed
historical close-versus-hold experiment. This is a different target from the older
15-minute price-direction dataset. It asks, at repeated decisions before TP1 and
after TP1: would closing the still-open allocation(s) have beaten continuing the
frozen TP1/TP2 plus runner-entry-stop policy?

It uses **independent broker-only breakout setups**, not the 513 VIP signals or
Telegram-derived training inputs. It prepares market-exit modelling; it does not
establish that a model transfers to VIP positions. No messages, P1 datasets or sealed
outcomes are joined. No training, broker connection, trading start/stop, orders,
approvals, sizing/risk changes or .env changes occurred. Existing ICMarkets and
commented Exness blocks remain intact.

The full 2,708 previously selected setups were considered. No new selection based
on winners/losers was performed. The old setup/outcome dataset and its partitions
remain untouched. This new experiment derives its own calendar partitions from
the first/last nonempty tick-page availability, before calculating exit labels.

## Actual results

- Tick-envelope partitions, UTC, with end exclusive: train **June 19–August 15**,
  validation **August 15–September 3**, evaluation **September 3–23, 2026**.
- **2,708** original setups audited; **2,012** outside or purged from the new
  tick partitions. Others can have no decision before an early exit or invalid data.
- **855** decision rows from **317 distinct setups**.
- **258 resolved** gross comparisons from **71 distinct setups**; **597 unknown**
  labels. Unknown paths are never converted into losses or a recommendation.
- A gap/quality failure censored the later exposed path in 626 episode scans.
  Sixty-four grid points lacked a current quote; two entries were invalid/ambiguous,
  three lacked an entry quote. Counts describe different units and must not be added
  as if all were distinct excluded trades.

| Partition / stage | Decision rows | Resolved rows | Distinct setups with resolved rows | Close better | Hold better | Tie |
|---|---:|---:|---:|---:|---:|---:|
| Train / before TP1 | 428 | 126 | 38 | 94 | 32 | 0 |
| Train / after TP1 | 47 | 30 | 16 | 15 | 14 | 1 |
| Validation / before TP1 | 176 | 46 | 15 | 36 | 10 | 0 |
| Validation / after TP1 | 24 | 9 | 6 | 1 | 8 | 0 |
| Evaluation / before TP1 | 164 | 41 | 10 | 17 | 24 | 0 |
| Evaluation / after TP1 | 16 | 6 | 5 | 3 | 3 | 0 |

**Conclusion:** both close-better and hold-better outcomes exist. That gives a
concrete exploratory modelling target, not evidence that either is predictable.
Repeated rows and pre/post groups overlap within setups: do not sum rows as trades
or their advantages as account profit. Post-TP1 evaluation has only five resolved
setups; it cannot support a reliable model deployment conclusion. Evaluation data
has already been inspected historically and is not an untouched final test.

## Protocol and functions

- `docs/p2_dynamic_exit_protocol.json`: frozen research question, entry/barrier
  geometry, decision cadence, execution proxy, censoring and partition rules.
- `src/trading_app/p2/dynamic_exit_dataset.py::availability_splits`: derives
  60/20/20 calendar boundaries from tick availability only.
- `episode_rows`: makes one-minute causal feature snapshots, simulates CLOSE and
  HOLD separately, respects earlier server exits and leaves unresolved labels null.
- `build`: verifies source hashes/alignment metadata, groups whole episodes into
  partitions, writes separate feature/outcome files and a readable report.
- `src/trading_app/services/p2_dynamic_exit_dataset.py`: offline build command;
  logs failures without exposing private data.
- `tests/test_p2_dynamic_exit_dataset.py`: 18 tests for both sides, pre/post-TP1,
  future-data isolation, server priority, entry-stop activation, gaps, bad quotes,
  split rules, repeatability, separate labels and source/protocol mutation refusal.

Research geometry: entry uses ask for BUY/bid for SELL plus 0.10 adverse slippage;
SL is 2 entry ATR, TP1 1 ATR and TP2 2 ATR. Decision grid begins 60 seconds after
the simulated fill and ends before the two-hour episode deadline. Entry ATR stays
fixed. After simulated TP1, entry-stop activation waits at least one second and
requires a quote on the profitable side of entry; original protection remains
until then. This zero broker stop-distance assumption is a proxy, not proof of
broker acceptance. Earlier/equal server exits precede a requested reactive close.

Features use the last fully completed M1 row plus quote/position state known at the
decision: EMA/SMA/RSI inputs, movement, spread, age, observed favorable/adverse
excursion, distances, entry-stop state and time since TP1. No future exit result
enters the feature file. Missing quotes (>5-second path gap), timestamp conflicts,
bad prices and missing completed features are explicit. Historical reconstruction
is not an invented original live receipt. Net labels remain null; historical fills,
rejections, margin, commissions and stop/freeze rules are not verified.

The feature path follows the fixed HOLD reference policy. If a learned policy closes
earlier, its later decision rows would no longer occur; future policy evaluation
must replay each episode sequentially, not sum independently chosen row rewards.

## Files and commands

Outputs under `data/p2/reports/dynamic_exit_dataset/` (ignored in Git):

- `decisions.jsonl`: causal features, decision time, group, stage and partition.
- `outcomes.jsonl`: separate future labels, close-minus-hold ATR proxy and censoring.
- `episodes.jsonl`: all 2,708 source setup coverage/partition decisions.
- `binding.json`: frozen protocol and source hashes; changed inputs require a new
  experiment version/output location, not deleting the binding to mix versions.
- `report.json`, `index.html`: totals, limitations and output hashes.

Open this repository in VS Code and choose `venv\Scripts\python.exe` using
**Python: Select Interpreter**. No .env edits or package installation are required.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY RUN: full-cohort local build. No downloads, models or orders.
python -m trading_app.services.p2_dynamic_exit_dataset
Start-Process ".\data\p2\reports\dynamic_exit_dataset\index.html"

# ALREADY RUN: 47 targeted tests, 18 new, all passing in 0.644 seconds.
python -c "import unittest; patterns=['test_p2_dynamic_exit_dataset.py','test_p2_market_outcomes.py','test_p2_market_features.py']; suite=unittest.TestSuite(unittest.defaultTestLoader.discover('tests',pattern=p) for p in patterns); r=unittest.TextTestRunner(verbosity=1).run(suite); raise SystemExit(not r.wasSuccessful())"
```

You do not need to rerun these to complete this turn. The final full build took
7.01 seconds on this PC with warm local cache. Saved IDs/hashes were inspected:
all 855 IDs match across files, every feature timestamp is <= decision time, all
output hashes match, and zero net labels exist. Tests and synthetic paths verify
software behaviour, not profitability or live execution.

Success is `DYNAMIC_EXIT_PROXY_DATASET_BUILT`, 2,708 source setups and zero orders/
training fits. `SOURCE_CHANGED` or `BINDING_CHANGED` means incompatible inputs;
do not delete source/binding files. `RELATIVE_ALIGNMENT_UNRESOLVED` blocks labels
until source timestamp alignment is reviewed. Missing files require the existing
local P2 archives; private archives are not committed. No P1 collection rerun needed.

## Demo commands remain separate

**None of these activation/recovery/trading commands was run this turn.** This
offline dataset change does not require restarting an already running demo.
The commands below are reference instructions when you choose to activate/start it.
Before changing its policy, stop an old controller with Ctrl+C and wait for its prompt.
For the already requested dynamic policy, use the approved Exness demo in MT5:

```powershell
python -m trading_app.services.p2_demo_run adopt-management
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# ONLY after P2_DEMO_RESTART_CHECK_PASSED, start ONE trading controller:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# In another terminal, inspect/refresh reports:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_management_audit
Start-Process ".\data\p2\reports\management_audit\index.html"
# Optional report watcher; Ctrl+C stops reporting only:
python -m trading_app.services.p2_management_audit --watch

# Stop trading when wanted, in a free terminal:
python -m trading_app.services.p2_demo_run stop
```

Trading runs until stopped/faulted; the PC/MT5/internet must remain available.
Stopping does not close broker positions or cancel pending orders. This research
build does not enable/disable trading. Full operator detail remains in
[p2_management_execution.md](p2_management_execution.md).

## Phase/subphase status and next step

| Phase/subphase | Status |
|---|---|
| 1.1 / 1.2 pending replay and native lifecycle | Previously implemented |
| 2.3a / b / c / d interpretation, linkage, guarded actions, runner management | Previously implemented; actual dynamic broker verification remains |
| 2.1 / 2.2 monitoring/reporting | Implemented; actual operational acceptance remains |
| **3.1 exit experiment / 3.2 historical dataset** | **This turn: protocol, builder, full-cohort proxy dataset and verification complete. Prospective actual-fill data remains a separate requirement.** |
| **4.1 baselines/models / 4.2 chronological evaluation** | **Next bounded implementation:** compare always-close/always-hold with simple candidates; split/group by episode, train-only preprocessing; at most two model families and 12 fits total |
| 5.1 recommendations / 5.2 prospective ML shadow | Pending evaluated candidate and bounded observation; sparse proxy results do not promote a model |
| 6.1 approved ML policy / 6.2 demo evaluation | Pending; no model sends orders or overrides explicit applicable channel instructions |
| 7.1 Linux/MT5 feasibility / 7.2 hosting/recovery | Pending operational acceptance; independent of ML success |
| 8.1 isolation / 8.2 accounting / 8.3 multi-user tests | Pending |
| 9.1 live release / 9.2 deployment | Not approved or started |

The next experiment must finish with a measured comparison or an explicit insufficient-
evidence result, not an indefinite parameter search. No automatic demo promotion.
The existing provider-management demo can collect actual evidence separately; it
does not wait for ML training. P1 and its latest recorded next step remain preserved.
