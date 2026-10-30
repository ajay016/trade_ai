# P2 demo trading: start, status, stop and restart

October 30: [unsent SL/TP expiry and stale-quote handling fixed and tested](p2_management_unsent_recovery.md).
No new start command or settings change. This task did not restart the controller.
The last check showed STOPPED with the old expiry incident saved: follow step 6
before starting, and require `P2_DEMO_RESTART_CHECK_PASSED`. Do not delete ledgers.

October29 eight-day audit: [new wording/linking fixes and remaining cases](p2_eight_day_message_audit.md).
The controller was left running. New code loads only after your authorized restart;
no risk settings changed and no new trading command is needed. To inspect without
interrupting it: `python -m trading_app.services.p2_demo_run status`.

October 29 repairs: rejected SL/TP changes have [guarded retries](p2_management_retry.md),
and [TP-only warnings and execution pauses](p2_execution_isolation.md) preserve message collection.
No new start command is needed. A saved halt still requires step 6; this code update
does not itself clear the halt or restart the controller.

At 21:31 Dhaka October 29, read-only recovery cleared the saved TP-only halt,
preserved both open positions and left trading stopped. Start with step 2, then
check step 3. This snapshot does not rule out a later halt.

ML collection is separately [scheduled by Windows every 15 minutes](p2_exit_holdout_auto.md).
It neither starts nor requires demo trading. Keep Windows signed in, the PC awake
and MT5 connected. Codex may be closed; the Codex schedule has been deleted.

Read-only ML collection has separate [commands and recovery notes](p2_exit_holdout_operations.md).
It does not require starting the trading controller; MT5 must remain connected.

## 1. Prepare once per terminal

Open this project in VS Code. Select **Python: Select Interpreter â†’ venv/Scripts/python.exe**.
Open MT5, connect your approved Exness **demo** account and enable **Algo Trading**.
In the VS Code PowerShell terminal:

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\venv\Scripts\Activate.ps1
```

Keep the PC awake, internet connected, MT5 open and the trading terminal open.

## 2. Start trading â€” Terminal 1

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

**Start only one controller.** This runs continuously until you stop it or a fatal
process/storage fault stops it. An execution fault can pause orders while message
collection continues. It can place demo orders on the first eligible fresh signal after validation.
Leave this terminal running. You do not need a separate SELL LIMIT start command;
the saved pending-order policy is loaded automatically.

Your latest October 23 limit is **three signal groups**, normally six trades.
It is staged separately from the running process. After your next restart, status
should show `max_active_groups: 3` and `group_capacity_policy: COUNT_LIMITED`;
equity/risk checks still apply. A fourth group is rejected until a slot frees; it is not automatically replayed.
An older running process continues using its old limit until you restart it.

## 3. Check status â€” Terminal 2

Open another VS Code terminal, repeat step 1, then run:

```powershell
python -m trading_app.services.p2_demo_run status
```

Run it again after a few seconds. `heartbeat_at` should advance, heartbeat age
should stay small, and `last_error` should be `null`. `CONNECTED_IDLE` means the
controller is connected and waiting. `WAITING_FOR_FRESH_SHADOW` is a legacy label
for initial inline validation; it does not mean the first eligible signal is discarded.
`orders_enabled: false` alone does not prove it stopped. `FAILED`, `HALTED`,
`STALE_PROCESS` or an ageing heartbeat requires investigation/recovery below.

`EXECUTION_PAUSED` with `message_collection_active: true` means Telegram collection
continues, **but new orders and trade management are blocked**. Stop normally, then
follow step 6. Messages received during that pause are not replayed as new orders.
`protection_warnings` can report a TP-only difference without pausing execution;
the original intent and current broker target are both retained for inspection.

## 4. Stop automation

Press **Ctrl+C in Terminal 1**, or run this in Terminal 2:

```powershell
python -m trading_app.services.p2_demo_run stop
```

**Wait until Terminal 1 returns to the PowerShell prompt.** Then check `status`.
`STOP_REQUESTED` only means the request was saved; it is not confirmation of exit.

**Stopping automation does not close open trades or cancel pending orders.**
Existing broker SL/TPs remain, but channel instructions are no longer processed.
For a completely flat account, after stopping the controller use MT5 to close
remaining positions and cancel pending orders. Confirm both lists are empty.

## 5. Restart after a normal stop / PC restart / code update

Make sure the old controller has exited. Repeat step 1 if needed, run the
**start command in step 2**, then check status using step 3.
Normal restarts do not require `resume` unless a saved halt is reported.

## 6. Restart after `P2_DEMO_HALTED` or a crash

With MT5 connected and the old controller stopped, run:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

This checks broker records and clears a recoverable halt. **It does not start
trading or send orders.** Verified bot-owned open trades and pending orders can
remain open: recovery preserves their sizes, SL/TPs and identities. With the
approved manual-coexistence policy, manual positions can remain open too; their
exposure counts, but the bot never closes or modifies them. Unknown
positions, missing protection or unresolved submissions still block recovery.
You do **not** need to close verified bot trades just to restart.

Only after **`P2_DEMO_RESTART_CHECK_PASSED`**, run:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Check status in Terminal 2. If recovery does not pass, keep the error output;
do not repeatedly run startup or delete halt/ledger files. `run` deliberately
refuses an unresolved saved halt so it cannot trade using unverified account state.

`P2_DEMO_ACCOUNT_MOVEMENTS_REQUIRE_RESUME` means account history needs reconciliation;
use the same `resume` command above. The former `RESUME_REQUIRES_FLAT_ACCOUNT`
deadlock is fixed for verified owned exposure. `resume` success leaves automation
stopped (`READY_TO_START`, orders disabled); the following `run` starts it.

**Routine: start â†’ check status â†’ Ctrl+C/stop â†’ wait for exit.**
**After a halt: resume â†’ wait for PASSED â†’ start â†’ check status.**

Manual coexistence setup (once, controller stopped, only after owner authorization):
`python -m trading_app.services.p2_manual_trades`. It saves observation-only
support; it changes no risk settings and starts nothing. See
[p2_manual_trade_coexistence.md](p2_manual_trade_coexistence.md).

First-fill slippage no longer cancels TP2 in the updated code. A running process
needs a normal owner-controlled restart to load this change. See
[p2_slippage_continuation.md](p2_slippage_continuation.md).

The partial-group admission repair also requires a normal restart to load. It
does not increase the saved maximum number of automated signal groups.
