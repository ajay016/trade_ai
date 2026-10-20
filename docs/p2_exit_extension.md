# Phase 3.2: one bounded exit-data extension

## Executed result - October 21, 2026

**READY_FOR_PROTOCOL: all six exploratory sample checks now pass.**
Completed all 1,728 page intervals, retaining 1,060,600 ticks, 5,691 distinct
candles and 15,772,975 compressed bytes (about 15.0 MiB). 1,104 pages had quotes;
624 had none. These are queried intervals, not a claim of uninterrupted coverage.

The extension selected 42 independent broker-market setups: 38 yielded decision
rows, two had no usable decisions, one was embargoed and one lacked a full
in-window horizon. There are 293 new decisions: 284 resolved and nine censored.
They are not 284 trades. Relative bar/tick alignment matched all 3,298 sampled
comparisons at zero offset; this does not independently establish absolute UTC.

| Split | Before TP1: resolved setups / floor | After TP1: resolved setups / floor |
|---|---:|---:|
| Training (unchanged) | 30 / 10 | 17 / 10 |
| Validation (unchanged) | 11 / 5 | 6 / 5 |
| Development evaluation, old + extension | 41 / 10 | 30 / 10 |

The previous post-TP1 evaluation shortage is closed: five original plus 25 new
resolved independent setups equals 30. Original file hashes, labels and split
boundaries were verified unchanged. Original boundary-purged rows remain purged.

**82 distinct automated tests passed**: one 80-test regression run, then the final
18-test extension suite including two additional cases (overlap counted once).
The initial sandbox run was blocked by Windows temporary-directory permissions;
the actual offline test runs passed outside that sandbox. Cases cover budgets,
checkpoint recovery, source/identity changes, corrupt pages, causal data, tied
quotes, split preservation, worker timeout and the no-order API allowlist.

Actual operator commands: register; one 12-page connection test; the remaining
143 batches; offline build; status/health reads. No model fitting or research
orders occurred. The owner's demo kept running: the post-build 01:42 Dhaka
snapshot was CONNECTED_IDLE / DEMO_EXECUTION, orders_enabled=true, quote_quality=OK,
last_error=null, fresh heartbeat and unchanged settings digest. It reported one
open position. No demo start/stop, recovery, migration or risk changes were run.

**Conclusion:** this finite data-extension package is complete. The next planned
implementation is the remaining Phase 3.2 experiment protocol and later untouched
evaluation reservation, followed by Phase 4's bounded model comparison. This
report is capacity evidence, not ML accuracy, profitability or a deployed model.


This implementation queries October 14, 2026 at 00:10 through October 20 at
00:10 Dhaka (exclusive end). It is historical broker data, not new Telegram
signals or a replay of the owner's exact trades. The window and limits were
documented before this acquisition: 1,728 five-minute pages, five million ticks,
100 MiB compressed pages, at most 30 minutes per collection command.

## What changed and why

The previous dataset had five independent resolved post-TP1 evaluation setups;
its frozen exploratory minimum is ten. This package adds one development block
and counts its usable evidence once. It does not lower sample requirements,
repartition training/validation, alter the previous labels or reopen previously
purged boundary episodes. Repeated decisions from one setup count once per stage.

The extension reuses the existing broker-only breakout selection, two-hour
reserved paths, causal market features, five-second quote-gap checks, conservative
same-millisecond ordering certificate and gross close-versus-hold labels.
A one-hour embargo separates extension decisions from the old window; no setup
is selected using its profit. The outcome horizon must be observed in full.
Warmup revisions cannot retroactively replace earlier candles. Retrieval times
are saved, but are not claimed to be original live receipt times.

## Isolation from demo trading

All new data/checkpoints live under `data/p2/research/exit_extension_v1/`.
This separate research root contains the reused collector's
`data/p2/market/prospective_exit_v1/` layout; it is not the original source folder.
No existing runtime module, terminal configuration, Telegram session, execution
ledger, approval, lot tier or SL/TP rule is changed. `.env.example` needs no change;
both broker alternatives remain available.

The collector uses a separate Python process. Its MT5 interface only permits
initialization/shutdown of that process's connection, identity/connection checks
and quote/bar history reads. Orders, login/account switching and symbol changes
are forbidden by an allowlist. It checks the demo heartbeat before each batch;
an unhealthy running demo stops the research collection, never the controller.
Each worker has a timeout. Completed pages remain verified and resumable.
Individual page hashes, source identity, frozen protocol, previous dataset and
calculation code are bound before analysis. Changed evidence fails explicitly.

## Files and functions

- `docs/p2_exit_extension_protocol.json`: fixed dates, acquisition limits and
  development-only classification.
- `src/trading_app/p2/exit_extension.py`: `register`/`inspect` bind and verify the
  source; `BudgetSource` checks limits before page commits; `collect` checkpoints;
  `build` assembles new decisions/labels; `merge_capacity` preserves old splits.
- `src/trading_app/services/p2_exit_extension.py`: bounded read-only CLI worker,
  MT5 allowlist and passive demo-health guard.
- `tests/test_p2_exit_extension.py`: isolation, limits, source integrity,
  checkpoints, assembly, original partition preservation and worker failures.
- `data/p2/reports/exit_extension/`: ignored HTML/JSON report, source binding,
  episode records, features and outcome labels. Features and labels stay separate.

## Run and verify in VS Code

Open the repository and select `venv\Scripts\python.exe` using
**Python: Select Interpreter**. Leave the existing trading terminal running.
In a separate terminal:

```powershell
.\venv\Scripts\Activate.ps1

# Freeze this exact block once; repeating verifies the same binding.
python -m trading_app.services.p2_exit_extension register

# Read-only historical collection. Stops at the window/budget, not indefinitely.
python -m trading_app.services.p2_exit_extension collect --batches 144 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Inspect saved collection progress without connecting to MT5.
python -m trading_app.services.p2_exit_extension status

# Offline calculation after WINDOW_QUERIED or BUDGET_REACHED.
python -m trading_app.services.p2_exit_extension build
Start-Process ".\data\p2\reports\exit_extension\index.html"

# Offline tests; successful execution ends with OK.
python -m unittest discover -s tests -p test_p2_exit_extension.py -v
python -m unittest discover -s tests -p test_p2_exit_ties.py -v
python -m unittest discover -s tests -p test_p2_exit_capacity.py -v
python -m unittest discover -s tests -p test_p2_exit_activity.py -v
python -m unittest discover -s tests -p test_p2_prospective_dataset.py -v
python -m unittest discover -s tests -p test_p2_prospective_market.py -v
```

`WINDOW_QUERIED` means every page interval was requested; empty/gappy pages do
not become complete paths. `BUDGET_REACHED` stops acquisition with committed pages
preserved. `RETRYABLE_FAILURE` preserves the cursor; fix the reported connection
problem and repeat collection. `DEMO_NOT_HEALTHY`/`DEMO_HEARTBEAT_STALE` stops only
research. A binding/hash mismatch requires investigation, not deleting evidence.

Trading commands are unchanged. Do not start a second controller while one runs:

```powershell
# Inspect the already-running demo from a second terminal.
python -m trading_app.services.p2_demo_run status

# Only when you choose to stop the controller; positions/orders remain at broker.
python -m trading_app.services.p2_demo_run stop

# Start ONE controller only when it is stopped.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Only if stopped with a saved halt: reconcile, then start after CHECK_PASSED.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Refresh the owner's account page.
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

## Conclusion boundary and remaining plan

`READY_FOR_PROTOCOL` means the exploratory sample floors pass, not that a model
has been trained or proven profitable. The next existing Phase 3.2 step is to
freeze the bounded model experiment, costs, metrics and a genuinely later
untouched evaluation interval before Phase 4 fitting. `INCONCLUSIVE` closes this
capacity attempt with exact missing evidence; no automatic further collection.

| Phase/subphase | Status after this package |
|---|---|
| 1.1-1.2 pending entries | Previously implemented/tested. |
| 2.1-2.2 operational acceptance | Ten active trading days and reconciliation remain. |
| 2.3a-f supported workflow | Previously implemented/tested; observed demo verification continues. |
| 3.1 eligibility/datasets | Existing causal tools reused; original evidence preserved. |
| 3.2 preparation | This bounded extension implemented; executed result below. Protocol finalization is next if ready. |
| 4.1-4.2 model fitting/evaluation | Prior bounded cycle closed; next model comparison remains conditional. |
| 5.1-5.2 recommendation shadow | Remains conditional on an evaluated candidate. |
| 6.1-6.2 ML-assisted demo | Remains conditional on shadow results and approved policy. |
| 7.1-7.2 hosting | Remains; can proceed independently of successful ML after operational acceptance. |
| 8.1-8.3 multi-user/accounting | Remains. |
| 9.1-9.2 real-money release | Remains; not authorized by this research. |
