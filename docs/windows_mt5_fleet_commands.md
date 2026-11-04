Customer provenance after capture import: `.\web\.venv\Scripts\python.exe web/manage.py product_report_attribute --product-account --owner platformowner --account ACCOUNT_UUID --file "PRIVATE_BROKER_CAPTURE.json"`. Current phase checklist: [product_remaining_work.md](product_remaining_work.md).

Current account configuration / read-only recovery: [product_account_configuration.md](product_account_configuration.md). Start/stop/restart remain separate owner runtime requests.

# Windows account workers: local setup and recovery

November 4 execution-worker/supervisor commands and limitations are documented
in [product_account_runtime.md](product_account_runtime.md). This includes owner
start/stop/restart/status buttons and equivalent CLI. The host execution supervisor
may launch approved demo workers; it is **not** the read-only observer command.
No new scheduled task or execution process was started. Existing commands below
retain their read-only scope unless explicitly labelled otherwise.

For new unassigned accounts, the 8.4e.1 owner preparation screen and matching
commands are in [product_terminal_preparation.md](product_terminal_preparation.md).
Preparation reserves a disabled slot. No credentials, automatic login, new task
or execution are enabled by this addition.

Open this repository in VS Code and select **web/.venv/Scripts/python.exe**.
Use PowerShell in the repository root. These commands operate the new **read-only
demo connection workers**, not the legacy trading controller. They cannot place,
close or modify orders. No broker passwords are command-line arguments.

## What is installed on this PC

Host `local-pc`: three configured capacity slots, three concurrent observation
processes maximum. Two owner demo accounts are now registered and verified:
Exness at `E:\Software\MetaTrader5 Apps\exness_demo_1\terminal64.exe` and IC Markets
at `E:\Software\MetaTrader5 Apps\icmarket__demo_1\terminal64.exe` (November3).
This is observer capacity, not a change to the trading signal-group/risk limits.
Windows task `TradeAI-ReadOnly-Fleet-local-pc` runs one bounded tick each minute
and at sign-in. Keep Windows signed in and awake. Task success means the tick
ran; inspect account codes to determine whether MT5 is connected.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_fleet status
.\web\scripts\product_fleet_task.ps1 -Action Status -HostName local-pc
```

Success: account code `READ_ONLY_READY`, recent successful observation and current
host heartbeat. `trading_enabled` remains false. `WAITING_FOR_MT5` means the exact
configured terminal is not running; `MT5_DISCONNECTED` means the broker connection
is unavailable. These retry automatically. `IDENTITY_MISMATCH`/`NOT_DEMO` blocks
only that connection; verify the account in the separate terminal before recheck.
`FLEET_STORAGE_UNAVAILABLE` means PostgreSQL is unreachable; no new work starts.

## A second terminal for the real multi-account test

Run the broker's **installer**, select **Settings before Next**, and choose a new
installation folder such as `C:\TradingTerminals\Exness-Demo-2`. Launch that folder's
`terminal64.exe`, then log into a different demo account in MT5 itself. Keep the
first terminal/account unchanged. Opening the original shortcut twice does not
create an independent installation. Never send credentials to chat or Git.

Register the matching account through the product (active trial/subscription),
then find its product UUID on the owner's account page. Replace `ACCOUNT_UUID`
below; it is a product identifier, not the broker account number. The account's
broker/server metadata must match its actual terminal. For this first connection
gate, slots are **preconfigured**, not automatically installed from credentials.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_fleet slot --host local-pc --slot exness-demo-2 --account ACCOUNT_UUID --terminal-path "C:\TradingTerminals\Exness-Demo-2\terminal64.exe"
.\web\.venv\Scripts\python.exe web/manage.py product_fleet enqueue --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_fleet tick --host local-pc
```

New demo accounts registered through the product are queued automatically.
`enqueue` is idempotent for older accounts. No new server is created per user.
Unassigned accounts wait for a compatible free slot. Secure automatic terminal
provisioning and trading dispatch remain subsequent acceptance gates.

## Stop, restart and inspect these observers

For a reinstalled terminal, open the owner's account operations page and use
**Verify replacement terminal**, or run the matching trusted-server command:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_fleet_relocate --owner platformowner --account ACCOUNT_UUID --terminal-path "E:\Software\MetaTrader5 Apps\exness_demo_1\terminal64.exe"
```

This must verify the existing demo identity before rebinding; a wrong terminal or
an active observation leaves the old binding unchanged. It preserves stopped
observer state and history. This changes neither reporting-task configuration nor
the legacy trading controller. The owner report task's Exness path was separately
updated after verified capture; its account binding and schedule were preserved.

```powershell
# Disable future scheduled checks; any current bounded read finishes.
.\web\scripts\product_fleet_task.ps1 -Action Disable -HostName local-pc

# Reinstall/re-enable the same task, preserving all connection/event records.
.\web\scripts\product_fleet_task.ps1 -Action Install -HostName local-pc

# After correcting a blocked connection, use the auditable owner command.
.\web\.venv\Scripts\python.exe web/manage.py product_account_control recheck --owner platformowner --account ACCOUNT_UUID --reason "Connection corrected"
.\web\.venv\Scripts\python.exe web/manage.py product_fleet tick --host local-pc
```

These do not stop MT5 or demo trading. Do not delete ledgers/halts. A single host
lock prevents overlapping supervisors from duplicating checks. Every account has
a separate lease/token; a crashed reader is retried with 5–300 second backoff,
subject to scheduler cadence. A stale reader cannot replace newer results.

For development without Task Scheduler, use `product_fleet run --host local-pc`;
Ctrl+C stops that observer loop. It does not stop an independently scheduled task.
The loop checks every five seconds; healthy accounts are due every30 seconds.
Native reader deadline35 seconds; lease60 seconds; task deadline2 minutes. A hung
reader is killed/reaped, not the MT5 terminal. This is **not order-aware recovery**.

## New Windows host bootstrap (operator, not per customer)

Install Python/project dependencies and approved broker terminal templates once
per host. Configure private database/network access and separate service identity
only through the future deployment acceptance work; do not expose PostgreSQL.
Register measured capacity, for example:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_fleet host --host windows-node-2 --capacity 10 --concurrency 4
```

The numbers are an example, not a measured MT5 capacity recommendation. Do not run
another machine under the `local-pc` identity. Remote authenticated node enrollment,
credentials, portable template provisioning and execution fencing are pending.

## Test and website commands

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_fleet
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver
```

Tests use the disposable PostgreSQL cluster on55438 and fake broker boundaries.
They include actual child-process crashes/timeouts, placement races, 300 customers
with600 accounts, and Chromium owner/customer navigation. They do not send orders.
Open http://localhost:8000/controllers/ as the owner for host/account observations.
Legacy demo start/stop/resume commands remain in `p2_project_start_commands.md`.
