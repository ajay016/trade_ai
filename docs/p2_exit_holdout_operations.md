# Phase 4.2 collection operations — October 24

Automatic collection is now configured every 15 minutes through Windows Task Scheduler. See
[automatic collection controls](p2_exit_holdout_auto.md). This supersedes the
earlier statements below about Codex or no installed scheduler; the collector itself
still runs as bounded, checkpointed calls.

**Update at 23:09 Dhaka:** owner-approved read-only reconciliation passed and
cleared the saved halt. Collection succeeded: 205 five-minute intervals covering
06:00–23:05 Dhaka were checkpointed, with zero ticks and zero candles returned.
These empty weekend records are not new ML samples. Collection is caught up,
waiting for the next closed page, with no error. Demo remains STOPPED / READY_TO_START,
orders disabled, one owned open position preserved, risk settings unchanged.
No new fitting or evaluation occurred. The earlier blocked attempt below is history.

**Earlier result: collector orchestration was implemented and tested; collection was blocked;
there is no new ML result and Phase 4.2 is not complete.**

The first real collection attempt exposed inadequate failure reporting: the child
printed `P2_EXIT_EXTENSION_DEMO_NOT_HEALTHY`, followed by the parent printing only
`P2_EXIT_HOLDOUT_WORKER_FAILED`. The report still looked merely registered.

The CLI now checks demo health before spawning, persists the specific sanitized
failure, and reports closed calendar pages due, current readiness and the last
attempt. It rechecks health between batches. Timeout and Ctrl+C stop only its own
read-only child. Completed pages remain checkpointed. Exhausted budgets do not
launch a worker. Diagnostics are outside the sealed experiment, so the frozen
models, selection, dates and one-time evaluation rules remain unchanged.

## Tests and actual result

- **166 tests passed**, including **13 new orchestration tests**. They cover
  boundary timing, health failure before launch and between batches, worker errors,
  unexpected child exit, launch failure, timeout, Ctrl+C, retry, budget exhaustion,
  completed evaluation status and privacy of errors. Existing tests cover page
  integrity, source matching, no duplicate pages, evaluation guards and model binding.
- Actual `collect --batches 24` returned `P2_EXIT_EXTENSION_DEMO_NOT_HEALTHY`.
  Updated status/report says `BLOCKED_BY_DEMO_HEALTH`, zero pages/ticks, evaluation
  not started. At 09:42 UTC there were 116 closed five-minute calendar pages due.
  This is a retrieval backlog, not a count of usable trading samples.
- No MT5 process was visible. Saved demo status was `FAILED`, with
  `P2_MT5_ACCOUNT_INFO_UNAVAILABLE` at 03:44 UTC and one recorded open position.
  This does not establish current broker exposure or why account-info disappeared.
- All 30 captured runtime/configuration files remained unchanged. No orders,
  native connection, controller restart, halt clearance or risk change occurred.

The test log is local: `data/p2/holdout_operations_tests.log`. A fake-worker success
test verifies orchestration only; it is not evidence of a successful broker download.

## Run locally

Open the repository in VS Code and select **Python: Select Interpreter →
venv/Scripts/python.exe**. Open a PowerShell terminal in the repository:

```powershell
.\venv\Scripts\Activate.ps1

# Inspect the saved demo state and collection readiness; no orders.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_exit_holdout status
```

For the current blocker, first open MT5 and connect the approved Exness demo account.
With the old controller exited, the owner can run read-only reconciliation:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Only `P2_DEMO_RESTART_CHECK_PASSED` confirms recovery. This leaves trading stopped;
it does not send orders or close positions. Do not delete a halt or ledger. If
recovery fails, inspect that error before retrying collection.

```powershell
# Trading may remain stopped; keep MT5 connected for these reads.
python -m trading_app.services.p2_exit_holdout collect --batches 24 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_exit_holdout status
Start-Process ".\data\p2\reports\exit_holdout\index.html"

# Offline collector/evaluation/orchestration tests; expected result: OK.
python -m unittest discover -s tests -p "test_p2_exit_holdout*.py"
```

`READY_TO_COLLECT` means the saved demo health/time checks allow a collection
attempt; it does not confirm an MT5 connection. `CHECKPOINTED` means saved progress;
`WAITING_FOR_CLOSED_PAGE` means caught up for now. A failure retains the cursor:
restore connectivity and rerun. `BUDGET_REACHED` stops at the frozen limit.
Use `operations.last_attempt.error` for failures before pages are read; the
collection manifest's `last_error` covers data-read failures.

This remains a finite command, with no scheduler installed. Repeat periodically
and catch up from the saved cursor. Never reset the registration or change the
reserved dates to improve results. Empty weekend pages are not fabricated samples.

```powershell
# Only after November 7, 06:00 Dhaka, and collection completion:
python -m trading_app.services.p2_exit_holdout evaluate
```

The full regression used these test modules:

```powershell
@'
import sys, unittest
sys.path.insert(0, 'tests')
parts = ['holdout_operations', 'holdout', 'training', 'experiment', 'extension', 'ties', 'capacity', 'activity', 'baselines']
names = ['test_p2_exit_' + p for p in parts] + ['test_p2_prospective_market', 'test_p2_prospective_dataset']
r = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromNames(names))
raise SystemExit(not r.wasSuccessful())
'@ | python
```

Demo start/status/stop/recovery commands remain in
[p2_project_start_commands.md](p2_project_start_commands.md). Starting demo trading
is a separate operator action; it is unnecessary for research collection.
No `.env.example` changes or dependencies are needed; both broker presets remain.

## Phase map and next step

| Phase | State |
| --- | --- |
| 1.1–1.2 pending support | Implemented/tested |
| 2.1–2.2 monitoring/reporting | Tooling implemented; ten-day operational acceptance pending |
| 2.3a–f supported channel workflow | Implemented/tested; current saved broker fault still requires recovery |
| 3.1–3.2 dataset/protocol | Complete for this bounded experiment |
| 4.1 candidate training | Complete: twelve fits; combined ML did not beat the development baseline |
| **4.2 reserved evaluation** | **This work belongs here. Operations tested; actual collection and single evaluation pending** |
| 5.1–5.2 ML shadow | Conditional on research evidence; not enabled |
| 6.1–6.2 ML demo | Conditional; requires approval |
| 7.1–7.2 MetaApi/Linux | After the ten-day trial; separate migration testing |
| 8.1–8.3 multi-user/accounting/isolation | Pending |
| 9.1–9.2 readiness/approved real deployment | Pending |

Next planned action remains Phase 4.2 collection, then its one-time evaluation.
No extra fits, early holdout scoring, trading promotion or calendar extension was
added. The eventual outcome can be NO_PROMOTION or INCONCLUSIVE; even a gross
criteria pass retains deployment blockers. Models still cannot send orders.
