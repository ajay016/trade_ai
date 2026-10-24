# Automatic ML data collection — Phase 4.2

**Enabled:** the Codex chat schedule **Collect MT5 ML holdout data** checks every
15 minutes. It runs the separate research command only; demo trading is independent.

Keep the PC awake, Codex running, and MT5 connected to the approved demo account.
This is a Codex schedule, not a standalone Windows service, and scheduled agent
runs use Codex account usage. If the PC sleeps or Codex is closed, runs cannot
execute then. The next successful collection catches up from the saved cursor,
subject to broker history availability and the frozen acquisition budget.

See [official scheduled-task documentation](https://learn.chatgpt.com/docs/automations?surface=app)
for the local-app requirements.

## Behaviour

1. Check the research enable flag and frozen experiment integrity.
2. If the collection window is complete, the budget is exhausted, or evaluation
   already started, disable collection. The schedule is instructed to report once
   and pause itself. It never starts evaluation or extends the window.
3. Check the running MT5 executable matches the configured path. If absent, wait
   for the next scheduled tick. Recheck before the collector initializes MT5.
4. Run up to 24 existing batches, with the existing worker time limit, separate
   locks, source identity checks, demo health checks and checkpoint protections.
5. Persist the outcome. Retry a transient failure on a later tick from the saved
   cursor. Notify on new actionable failures, recovery and completion; stay quiet
   for routine success, empty weekends and MT5 being closed.

It cannot send orders, alter risk settings, clear a halt, start/restart trading,
train models or evaluate labels. Broker credentials are never sent to the scheduler.
MT5 may close between a process check and initialization; this check is not an
operating-system guarantee against that race. No explicit terminal-launch command
is used. Broker identity is still checked after connection.

## Commands

In VS Code, select `venv/Scripts/python.exe` and open a terminal in the project:

```powershell
.\venv\Scripts\Activate.ps1

# Automatic collection configuration and most recent tick.
python -m trading_app.services.p2_exit_holdout_auto status

# Collection progress and report (no MT5 connection).
python -m trading_app.services.p2_exit_holdout status
Start-Process ".\data\p2\reports\exit_holdout\index.html"

# Stop future collection ticks; demo trading is unaffected.
python -m trading_app.services.p2_exit_holdout_auto disable

# Re-enable local collection. Also resume the schedule if paused in Codex.
python -m trading_app.services.p2_exit_holdout_auto enable

# Optional manual bounded tick; normally the schedule does this.
python -m trading_app.services.p2_exit_holdout_auto tick --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Offline tests; expected ending: OK.
python -m unittest discover -s tests -p "test_p2_exit_holdout*.py"
```

Use Codex's **Scheduled** view to pause/resume the named schedule. Local `disable`
prevents later ticks; an already-running bounded collection may finish. A future
scheduled tick seeing DISABLED is instructed to pause the schedule, so re-enabling
may require both the local flag and Scheduled's resume control.

| State | Meaning |
| --- | --- |
| WAITING_FOR_MT5 | Matching terminal not running; no collection attempted |
| WAITING_FOR_CLOSED_PAGE | Caught up for now |
| READY_TO_COLLECT | Current tick made progress; more closed pages may remain |
| AUTO_TICK_BUSY / COLLECTOR_BUSY | Another collector owns the lock; no duplicate launched |
| BLOCKED | Inspect `error`; the next tick may retry, but never clears a trading halt |
| DISABLED | Local research flag is off |
| FINISHED | Window/budget/evaluation terminal state reached; no further automatic collection |

## Verification and remaining work

180 research tests passed, including 14 new automatic-collection tests. Tests cover
MT5 absent/disappearing, health failures, retry, disable, duplicate runs, budget and
window completion, safe path passing, report consistency and no evaluation side effects.
The frozen protocol/model/evaluator binding still verifies unchanged.

The initial real tick added four empty weekend intervals: 209 total through
October 24 23:25 Dhaka, zero ticks and no read errors. These records are not usable
ML examples. Demo remained STOPPED / READY_TO_START, orders disabled, one open
position preserved and the saved settings digest unchanged. No `.env.example`
changes were needed; both broker examples remain.

Implementation is within **Phase 4.2**. This automates acquisition; it does not
complete the experiment. Continue the reserved window, then run the single frozen
evaluation after **November 7, 06:00 Dhaka** and collection completion. Phase 5 ML
shadow remains conditional on evidence. The ten-day operational demo trial and
later MetaApi migration keep their existing order.
