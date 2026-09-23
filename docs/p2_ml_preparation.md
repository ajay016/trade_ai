# P2 Phase 3: frozen ML experiment and data readiness

## Acquisition update — 23 September 2026

The next job described below has now completed. See
[p2_independent_history.md](p2_independent_history.md): 21,214,949 independent
calendar-selected Exness ticks from 19 June–22 September 2026. Inventory now
recognizes this additional source, but the frozen training split has zero ticks.
Result remains NOT_READY with an explicit empty-training-split reason. Do not
repeat the download or silently move the dates. Previous 17-file inventory below
is the earlier preparation result; current inventory contains 18 metadata files.

23 September 2026. This is the roadmap's one bounded Phase 3 preparation package,
performed alongside Phase 2 demo observation. Result: **NOT_READY for training**.
It does not change demo trading, enable ML decisions, or require a restart.

## Outcome and why it matters

The new offline command registers an immutable local copy of
`docs/p2_ml_protocol.json` and inventories only known P2 market metadata. It avoids
reading Telegram bodies, tick arrays, trade outcomes or P1 sealed data. Repeating
the command refreshes the inventory, not the experiment definition. Changing the
registered protocol causes an explicit error rather than silently moving the goal.

Real run: 17 metadata files inspected, 29,669 bytes charged to the scan budget,
no malformed metadata, and the bounded metadata scan completed:

| Saved source category | Metadata files | Training conclusion |
|---|---:|---|
| Signal-selected historical downloads | 7 | Not an independent market sample |
| Signal-selected stop study | 1 | Not an independent market sample |
| Signal-selected daily audit | 1 | Not an independent market sample |
| Quote captures | 8 | Sampling/eligibility not verified |

These are files/runs, **not unique signals or independent examples**. The daily
audit metadata declares 110,269 ticks from 21 September 2026 08:48:13 UTC through
17:00:32.300436 UTC. This task did not open or revalidate those tick arrays. The
download starts relative to a channel signal, so price-only columns do not make
its selection independent. Existing trading analysis remains useful and unchanged.

No verified independent calendar dataset or independently defined hold/replace
episodes are present in this inventory. Independent decision frequency, split
sample counts, censoring and complete historical broker-cost coverage are unknown.
The tool cannot certify READY merely from metadata claims. This is a data-readiness
finding, **not a model result, trading loss, or evidence that ML cannot help**.

## Exactly what is frozen

The provider-learning route still needs a separately eligible dataset. The current
fallback asks whether broker-market features improve holding versus replacing a
position at an **independently generated** opposite breakout setup. It cannot
establish whether replacement improves Telegram-triggered trades.

- Exness-only calendar data: 23 September 2025 through 22 September 2026 UTC.
  No cross-broker merge or automatic P1 data reuse.
- Independent 20-minute breakout setup, completed M1 bars, causal ATR, fixed
  original SL, TP1/TP2, common 120-minute branch deadline and no recursive reversal.
  These are research baseline choices, not newly optimized trading settings.
- Fixed train/validation/test dates, purge/embargo, causal features and no-action,
  missing, infeasible and censored cases. Unknown cost is not zero.
- Minimum 300 training, 100 validation and 185 resolved nonoverlapping test
  decisions, at least 30 test market dates, no more than 10% censored per split.
  The 185 floor targets a conservative 10-percentage-point binary-rate precision
  under independence assumptions; it does not establish net-return power or
  independence. The protocol records that actual independent frequency is unknown.
- Two families, six candidate fits and one selected refit; absolute ceiling 12.
  No obligation to spend the five unused fits. Three fixed validation thresholds.
- Test once; require positive cost-stressed improvement, positive daily-bootstrap
  lower confidence bound, no increased drawdown, stability and sufficient actions.
  Otherwise reject or conclude inconclusive. No tuning to rescue the result.

Full machine-readable definitions, costs, gaps, feature availability, thresholds
and limits: [p2_ml_protocol.json](p2_ml_protocol.json). No feature extraction,
labels, model fitting, candidate or trading approval was produced this turn.

## Commands and files

Open this repository in VS Code and select `venv\Scripts\python.exe`. If the
terminal is not already activated, run `.\venv\Scripts\Activate.ps1` once.

Already run successfully; optional reproduction, no need to rerun now:

```powershell
python -m trading_app.services.p2_ml_preparation
python -m unittest discover -s tests -p "test_p2_ml_preparation.py" -q
```

Expected command success is exit code 0 and **NOT_READY**, with explicit missing
evidence. NOT_READY is a completed assessment, not a command crash. Tests actually
run: **12 passed in 0.253 seconds**. They cover eligibility separation, private
content exclusion, immutable protocol registration, corruption, bounds, timezone
validation, unchanged inputs and the fixed fit/split/sample constraints. No full
execution-suite rerun, broker call, new download, strategy replay or training.

Saved ignored outputs:

- `data/p2/reports/ml_preparation/protocol.json`: registered protocol and digest.
- `data/p2/reports/ml_preparation/report.json`: aggregate readiness and metadata inventory.

Error codes `P2_ML_PROTOCOL_CHANGED_REQUIRES_NEW_EXPERIMENT` and
`P2_ML_FROZEN_PROTOCOL_CORRUPT` require inspecting the definition/registration;
do not delete the registration to bypass them. File/line diagnostics without raw
content go to `data/p2/logs/`. Invalid source metadata is listed without promoting
it; an exceeded scan bound explicitly reports an incomplete inventory.

No `.env` edits or dependencies. Both broker example blocks are untouched. Demo,
status, stop and report-watcher commands remain in
[p2_demo_acceptance.md](p2_demo_acceptance.md); leave a running controller alone.

## What comes next, and where this ends

Phase 3 preparation closes **NOT_READY**. Phase 4 is blocked, not silently started.
Phase 2 observation and its fixed acceptance review continue independently.
The next research implementation, if continuing the ML route, is **one bounded
independent Exness calendar-data acquisition and quality assessment** under the
frozen limits: one job, at most 365 days / 30 million ticks / 4 GB / one hour,
whichever stops it first. Report unavailable history and close the attempt; do not
repeat downloads, enlarge limits or open P1 data automatically. Complete data still
needs the frozen causal episode construction and readiness checks before any fit.
Those are explicit missing prerequisites within Phase 3, not completed work or
new unnamed phases. Acquisition is not running now.

Remaining roadmap: Phase 2 acceptance/P1 findings; Phase 4 bounded model evaluation
only when ready; Phase 5 ten-day shadow; optional approved Phase 6 ten-day ML demo;
Phase 7 hosting; Phase 8 two-user demo; Phase 9 explicit real-money release.
An unsuccessful ML attempt does not hold demo operation or hosting hostage.
P1's saved next work remains Phase 1.3 path/geometry/wait supervision, then 1.4
assembly/quality. This task did not edit or run P1.
