# Phase 4.2: reserved collection and one-time ML evaluation

Latest October 24 update: [automatic collection](p2_exit_holdout_auto.md) uses
Windows Task Scheduler every 15 minutes and at login. The Codex schedule was
deleted. Keep Windows signed in, the PC awake and MT5 connected; Codex may be closed.
This supersedes the historical Codex/no-scheduler notes below.

October 24 operations update: preflight, persistent failure diagnostics and
backlog status are now implemented; **166 tests passed**. Actual collection is
blocked by saved demo health, with zero pages collected. See
[collection operations and commands](p2_exit_holdout_operations.md).

**Collection and evaluation tooling is implemented and tested. Actual future
evaluation remains pending.** This is the next planned step after Phase 4.1's
twelve fixed fits, not another training cycle.

## What was built

- An isolated, resumable read-only collector for the already reserved interval:
  **24 October 00:00 UTC–7 November 00:00 UTC, exclusive**. In Dhaka this is
  **24 October 06:00–7 November 06:00**.
- Five-minute closed pages with bid/ask ticks, M1 warmup candles, arrival times,
  hashes and checkpoints. Failed reads retry the uncommitted page. Previously
  committed pages cannot silently change. The broker/server/symbol must match
  the source used for training, including on the first collection attempt.
- Bounded acquisition: at most 4,032 pages, 10 million ticks and 512 million
  compressed bytes; each command has a 30-minute worker limit. It terminates only
  its own read-only worker on timeout. Unhealthy demo status blocks research
  collection instead of stopping the demo controller.
- A single-use evaluator that verifies sealed models and source bindings,
  preserves the fixed embargo/horizon, reconstructs the same setup/exit labels,
  applies frozen predictions and compares first-close policies with baselines.
- The fixed criteria check all three scopes (pre-TP1, post-TP1, combined), three
  CLOSE-cost stresses and all baselines. Minimum coverage is ten shared resolved
  setups and ten distinct UTC decision dates per scope, with at least 80% shared
  resolution. Paired lower 95% date-cluster intervals must exceed zero and paired
  tenth-percentile advantage must be at least -0.25 ATR.

Insufficient coverage/alignment produces `INCONCLUSIVE`; failed model comparisons
produce `NO_PROMOTION`. Even a gross-criteria pass produces
`GROSS_CRITERIA_MET_DEPLOYMENT_BLOCKED`: net costs, broker rejects, margin/capital
and original live receipt timing remain unverified. Models cannot send orders.

Evaluation is blocked until the window ends and collection finishes (or reaches
its fixed budget). It records STARTED before assembling outcome labels. A failure
after that point consumes the evaluation and requires inspection; deleting the
receipt to retry or retune is not permitted. A completed result is hash-verified
and reused. No extra fits, new holdout dates or automatic promotion are introduced.

## Actual results on 23 October

Ran `register`, `collect` and an early `evaluate` attempt:

- Registration passed; **zero pages/ticks and zero new fits/orders**.
- Collection returned before creating a native worker because no page in the
  future interval was available. MT5 was not connected by this research run.
- Evaluation returned `P2_EXIT_HOLDOUT_WINDOW_NOT_FINISHED`. This is the expected
  guard, not a trading failure; no evaluation receipt was consumed.
- **153 research/collector tests passed**, including **23 new tests**. They cover
  retry/checkpoints, broker matching, changed pages/model bindings, premature and
  repeated evaluation, interrupted evaluation, inadequate samples/dates/coverage,
  all-scope criteria, flat-market assembly and runtime-file isolation.

The running controller was checked read-only at **17:12:44 Dhaka**. It reported
`CONNECTED_IDLE`, `DEMO_EXECUTION`, orders enabled, heartbeat age 0.5 seconds,
quote quality OK and no current error. Its start time was unchanged. No stop,
restart, risk-setting change or actual broker order was performed by this work.

Controller acceptance also passed **202/202** offline scenarios. The saved-week
fake replay passed **160/160 reviewed expectations** across 780 messages with
zero halts; 620 messages remain unlabelled. Source-matched acceptance validation
passed. These checks do not establish universal message recognition or profit.

**Conclusion:** the pipeline is ready to collect and evaluate the reserved data.
There is no new profitability finding today. Phase 4.1's unfavourable development
result remains unchanged, and these models remain disabled in demo trading.

## Run commands

Open the project in VS Code; choose **Python: Select Interpreter →
venv/Scripts/python.exe**. In a second PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1

# Registration is already done. Repeating verifies the same fixed registration.
python -m trading_app.services.p2_exit_holdout register

# Status/report; no MT5 connection, fitting or evaluation of new labels.
python -m trading_app.services.p2_exit_holdout status
Start-Process ".\data\p2\reports\exit_holdout\index.html"

# After the window starts: retrieve up to 24 hours of available pages.
# MT5 must be connected to the approved demo account. Demo can keep running.
python -m trading_app.services.p2_exit_holdout collect --batches 24 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# ONLY after November 7, 06:00 Dhaka, and after collection finishes:
python -m trading_app.services.p2_exit_holdout evaluate

# New synthetic tests; no native broker calls.
python -m unittest discover -s tests -p "test_p2_exit_holdout.py"

# Read the demo controller's status without changing it.
python -m trading_app.services.p2_demo_run status
```

**This is a finite collection command, not an always-running service. No scheduler
was installed.** Run collection periodically during the interval and repeat to
catch up from its saved cursor; `--batches 24` allows at most 288 five-minute pages
per call. It returns early when no complete page is available. Default `--batches
1` permits twelve pages. Historical availability depends on the broker; retrieval
timestamps are retained and are not presented as original live arrivals. Empty
weekend pages are recorded without inventing trades or treating gaps as losses.

Success indicators: `CHECKPOINTED` or `WAITING_FOR_CLOSED_PAGE` during collection,
then `WINDOW_QUERIED`. `BUDGET_REACHED` means stop at the frozen limit and report
insufficient evidence; do not expand automatically. `RETRYABLE_FAILURE` preserves
the cursor; inspect diagnostics, restore connectivity, then rerun collection.
Changed binding/page errors require investigation, not deletion of artifacts.

The complete regression command used was:

```powershell
@'
import sys, unittest
sys.path.insert(0, 'tests')
parts = ['holdout', 'training', 'experiment', 'extension', 'ties', 'capacity', 'activity', 'baselines']
names = ['test_p2_exit_' + p for p in parts] + ['test_p2_prospective_market', 'test_p2_prospective_dataset']
result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromNames(names))
raise SystemExit(not result.wasSuccessful())
'@ | python
```

Tests should finish `OK`. All trading start, stop and recovery instructions remain
in [p2_project_start_commands.md](p2_project_start_commands.md). No controller
restart is needed for this research change. No `.env` changes or new dependencies
are required; Exness and ICMarkets example configurations are preserved.

## Files and phase status

| File | Purpose |
| --- | --- |
| `src/trading_app/p2/exit_holdout.py` | `frozen` binds models/source; `register`/`inspect`/`collect` handle isolated storage; `assemble` builds fixed labels; `verdict` checks criteria; `evaluate` enforces one use |
| `src/trading_app/services/p2_exit_holdout.py` | CLI and bounded read-only child process; no order/account-switch API |
| `tests/test_p2_exit_holdout.py` | 23 synthetic integrity, collection and evaluation tests |
| `data/p2/research/exit_holdout_v2/` (ignored) | Registration, checkpoints/pages, eventual evaluation receipt and result |
| `data/p2/reports/exit_holdout/` (ignored) | Local status/evaluation HTML and JSON |

| Phase/subphase | State / remaining work |
| --- | --- |
| 1.1–1.2 pending support | Implemented/tested |
| 2.1–2.2 operational acceptance | Tooling implemented; ten-day demo evidence and decision remain |
| 2.3a–f supported channel workflow | Implemented/tested; continued operational observation |
| 3.1–3.2 dataset/protocol | Complete for this bounded experiment |
| 4.1 fixed candidates | Complete: twelve fits; no new fitting here |
| **4.2 future evaluation** | **Tooling completed here; actual collection and one-time result still pending** |
| 5.1–5.2 ML shadow | Conditional; not enabled by gross-only results |
| 6.1–6.2 approved ML demo | Conditional and requires approval |
| 7.1–7.2 MetaApi/Linux migration | After ten-day operational trial; separately tested |
| 8.1–8.3 multi-user/accounting/isolation | Pending |
| 9.1–9.2 readiness/approved real deployment | Pending |

Next planned action is to run the bounded collection as data becomes available,
then perform the single evaluation and issue NO_PROMOTION, INCONCLUSIVE or a
gross-only result with deployment blockers. There is no automatic tuning cycle.
The demo ten-day operational trial continues independently throughout this work.
