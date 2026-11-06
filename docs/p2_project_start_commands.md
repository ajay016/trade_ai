# Demo trading: start, check, stop and recover

This guide starts the existing Telegram/MT5 demo controller. The Django website,
Whop payments and product reporting are separate. You do not need to start the
website, FastAPI, ML or Codex to run demo trading.

## Start, stop or recover from the owner screen

Open **Operations → Exness Telegram demo controller** at
[http://127.0.0.1:8000/controllers/demo-session/](http://127.0.0.1:8000/controllers/demo-session/).
Use the signed-in owner session on the Windows machine hosting MT5.
The product Telegram sign-in page also links here. The product collector session
and the original controller's Telegram session are separate.

| Button | Result to check |
|---|---|
| Start demo trading | May send approved Exness DEMO orders on eligible signals. Wait for **Listening for signals**, an advancing heartbeat and the session mode. |
| Stop controller | First shows a request. Confirm STOPPED and release of the controller lock. Open positions and pending orders stay in place. |
| Restart demo trading | Requests stop, waits for confirmed exit of the same session, then starts once. An unresolved exit or halt blocks the replacement. |
| Check recovery | Runs the original read-only resume operation. **Recovery passed** leaves the controller stopped until a separate Start. |
| Refresh status | Reads heartbeat, saved halt, error, recovery and last decision. A past recovery result is historical. |

**Messages & outcomes** searches retained local revisions by message ID or UTC
receipt date. **Day coverage** groups by UTC publication date and keeps the
frozen eight-day audit separate. **Incident log** shows sanitized recorded
diagnostics, including handled errors. A missing message, missing cause or
unconfirmed broker effect stays unknown. Opening these tabs sends no orders.

The controls are local-only and use the original risk checks, account binding
and terminal path. They never approve or revise a policy. If you moved the
Exness installation, set `WEB_OWNER_DEMO_TERMINAL` in `web/.env` and reload
Django. Do not run the original controller alongside a product execution worker.

## 1. Prepare

Open this repository in VS Code. Select **venv/Scripts/python.exe** using
**Python: Select Interpreter**. Keep MT5 open on the approved Exness demo account,
connected, with Algo Trading enabled. Keep Windows awake and connected.

Open a PowerShell terminal and run:

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
```

Commands below use the exact virtual-environment Python. Activation and changing
PowerShell execution policy are not required.

## 2. Start — Terminal 1

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run run --terminal-path "E:\Software\MetaTrader5 Apps\exness_demo_1\terminal64.exe"
```

Start **one controller only**. Leave this terminal open. It waits for fresh
eligible Telegram signals and applies existing account/risk/entry checks. It does
not intentionally discard the first eligible signal for a separate rehearsal.
It does not replay old missed signals as new trades.

## 3. Verify — Terminal 2

Open another terminal in the same repository:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run status
```

Repeat after a few seconds. A fresh, advancing `heartbeat_at` and
`CONNECTED_IDLE` indicate the process is connected and waiting. Check `last_error`
and execution state too; process presence alone is not trading readiness.
`WAITING_FOR_FRESH_SHADOW` is a legacy initial-validation label.
`orders_enabled: false` alone does not prove the process stopped.

`EXECUTION_PAUSED` means collection can continue but orders/management are blocked.
`FAILED`, `HALTED`, `STALE_PROCESS`, `P2_DEMO_CONTROLLER_INTERRUPTED` or an ageing
heartbeat require the recovery steps below. A status saved before recovery may
still show the historical failure until a new controller starts and updates it.

## 4. Stop automation

Press **Ctrl+C in Terminal 1**, or use Terminal 2:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run stop
```

Wait for Terminal 1 to return to the PowerShell prompt, then check `status`.
`STOP_REQUESTED` is not proof of exit.

**Stopping the controller does not close positions or cancel pending orders.**
Broker SL/TPs remain, but channel instructions are no longer processed. To leave
the account flat, stop the controller, close positions and cancel pending orders
in MT5, then verify both lists are empty. Do not close manual trades unintentionally.

## 5. Normal restart

After the old controller exits, run step 2, then step 3. Code changes load when
starting the new process. Do not start a second process over the first.

## 6. Saved halt, crash or execution pause

Stop the old controller first if it is still running. With MT5 connected:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run resume --terminal-path "E:\Software\MetaTrader5 Apps\exness_demo_1\terminal64.exe"
```

This reconciles the account; it **does not start trading or send orders**.
Only after **`P2_DEMO_RESTART_CHECK_PASSED`**, run the start command in step 2,
then verify with step 3. If reconciliation fails, retain the exact error and
ledger files; restarting repeatedly cannot resolve an unknown broker outcome.
Never delete halts, ledgers or approvals to force a start. Verified manual trades
can coexist under the existing policy; recovery does not close or modify them.

## Latest verified checkpoint — November 2, 2026

November3 path update: the owner uninstalled the old Program Files terminal.
The new Exness path in these commands was read-only verified as the same demo
account. No legacy controller run/resume/startup acceptance was performed during
that check. The IC Markets terminal is a separate read-only product worker;
do not launch a second legacy controller against shared ledgers.

At approximately 02:41 Dhaka, MT5 was running, the controller was stopped, and
read-only recovery returned `P2_DEMO_RESTART_CHECK_PASSED`. There were no open
positions or pending orders at that check, and zero orders were sent. This is a
historical startup check, not a guarantee about later account/network state.
The controller has not been started by this implementation session.

Automatic dashboard reporting has its own Windows task; it does not start or
stop trading. See [product commands](product_platform_commands.md). ML collection
is also independent and is maintained by the other chat.
