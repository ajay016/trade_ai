# Automatic ML collection — Windows Task Scheduler

**Installed and enabled. The Codex schedule was deleted. Codex may be closed;
collection uses no AI API or Codex quota.** Windows starts your project's Python
collector every 15 minutes and when you sign in. Your code checks MT5, retrieves
data, handles errors and saves checkpoints.

Task name on this computer: `TradeAI-ML-Holdout-aecf4c165c27`.

Keep Windows signed in (locking the screen is fine), the PC awake and MT5 connected.
The task runs as your current user with least privilege and no stored password.
It does not wake the PC. After sleep/reboot, collection catches up from the saved
cursor when it can run, subject to broker history availability and frozen budgets.
No terminal window, VS Code or Codex is required. Do not move the project or delete
its venv without reinstalling the task from the new location.

## Commands

For manual control, open the project in VS Code, select `venv/Scripts/python.exe`,
and open a PowerShell terminal in the project:

```powershell
.\venv\Scripts\Activate.ps1

# Windows task status, next run, last result and collector outcome.
python -m trading_app.services.p2_exit_holdout_task status

# Optional immediate research collection through Windows Task Scheduler.
python -m trading_app.services.p2_exit_holdout_task run

# Stop future collection starts. This does not stop demo trading.
python -m trading_app.services.p2_exit_holdout_task disable

# Re-enable automatic collection after disabling it.
python -m trading_app.services.p2_exit_holdout_task enable

# Uninstall only this project's scheduled task; saved data remains.
python -m trading_app.services.p2_exit_holdout_task remove

# Install/reinstall from this project (already done on this computer).
python -m trading_app.services.p2_exit_holdout_task install

# Data status and report; no broker connection.
python -m trading_app.services.p2_exit_holdout status
Start-Process ".\data\p2\reports\exit_holdout\index.html"

# Offline focused tests: success ends with OK.
python -m unittest discover -s tests -p "test_p2_exit_holdout*.py"
```

`disable` prevents future starts; a collector already running may finish its bounded
run. None of these commands starts, stops, restarts or reconciles demo trading.
For trading commands use [p2_project_start_commands.md](p2_project_start_commands.md).

## Expected results and limits

- Windows state `Ready` means enabled and waiting; `Running` means a tick is active.
- `last_result: 0` means the last task command succeeded. Check the collector state:
  `WAITING_FOR_MT5` is a successful skip, not proof that market data was collected.
- `WAITING_FOR_CLOSED_PAGE` means caught up; empty weekend intervals are not samples.
- `BLOCKED` or Windows result `2`: inspect the saved error. Connectivity failures
  can retry on the next tick, but the task never clears a controller halt or changes
  risk settings. A failed run is not permission to bypass a gate.
- Unexpected task actions produce `P2_HOLDOUT_TASK_ACTION_MISMATCH` rather than
  overwriting another program. Windows registration/permission failures produce
  `P2_HOLDOUT_TASK_WINDOWS_COMMAND_FAILED`; local diagnostics retain the details.
- On completed acquisition, exhausted budget, or started evaluation, local
  collection disables itself and the Windows worker disables its task. It does
  not evaluate labels, fit models, expand the window or promote ML to trading.

The exact MT5 executable is checked before collection and again before native
initialization. The terminal can still exit between those checks; failures preserve
the last committed cursor. Existing source identity and demo-health checks remain.

The Windows task ignores overlapping starts; project locks also protect automatic
and manual collection. Each tick uses up to 24 existing batches, the collector's
30-minute worker limit, and Windows' 35-minute outer task limit.

Logs are local:

- `data/p2/research/exit_holdout_v2/windows_task.log` (latest run)
- `data/p2/research/exit_holdout_v2/windows_task.previous.log` (previous run)
- `data/p2/research/exit_holdout_v2/automation_status.json` (last outcome)
- `data/p2/logs/` (detailed failures)

There are no Codex chat notifications for this Windows task. Inspect status or the
report when needed. The task works independently of Codex.

## Verification and phase

**194 offline tests passed**, including 14 new Windows task tests covering XML,
least privilege, quoting, ownership, installation failure, enable/disable/removal,
logging and status. Existing tests cover MT5 absent/disappearing, duplicate runs,
retry, timeouts, budget boundaries, checkpoint integrity and frozen model bindings.

Actual Windows installation and start-on-demand succeeded, ending with result 0.
Disable/enable also passed and the task was left enabled. The first Windows run
added six empty weekend intervals: 215 total through October 24 23:55 Dhaka,
zero ticks, no errors. All 29 captured trading/configuration files remained
byte-unchanged; demo remained STOPPED / READY_TO_START, orders disabled.
No `.env.example` change was needed; both broker presets remain.

This is **Phase 4.2 acquisition automation**. Next remains collection across the
reserved window and one-time evaluation after **November 7, 06:00 Dhaka**, once
collection completes. Phase 5 ML shadow remains conditional on evidence. The
ten-day demo acceptance and later MetaApi migration keep their existing order.
