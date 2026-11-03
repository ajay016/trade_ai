# Multi-account reporting — Local PC 8.5d

Open the repository in VS Code and select `web/.venv/Scripts/python.exe`.
The existing windowless reporting task now checks all bound account workers,
one due account per minute. It does not start MT5, log in, send orders or run ML.
Increasing the account count requires measured scheduling capacity; this is not
a promise of one-minute coverage for300 accounts on one PC.

## Screen and commands

Start the Django website, then sign in as owner:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open http://localhost:8000/controllers/report-collection/ (also linked from
Controllers). **Collect next account** runs one bounded read-only check. The
screen displays account-specific coverage, failures and next check time.

Equivalent commands from the repository root:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_fleet_reports tick --owner platformowner --host local-pc
.\web\.venv\Scripts\python.exe web/manage.py product_fleet_reports status --owner platformowner --host local-pc
```

For foreground continuous reporting use `run` instead of `tick`; Ctrl+C stops
only that loop. Repeat `run` to restart using the same checkpoints. Normally the
existing Windows task handles this, so a second loop is unnecessary.

```powershell
.\web\scripts\product_reporting_task.ps1 -Action Status
.\web\scripts\product_reporting_task.ps1 -Action Disable
.\web\scripts\product_reporting_task.ps1 -Action Install -Owner platformowner -HostName local-pc
```

Disable stops future scheduled reporting, not terminals or trades; a bounded
in-flight read may finish. Install re-enables/replaces the same task. It uses
pythonw and a windowless child; no command-window flashing. It runs while the
Windows user is signed in, not as an accepted production server service.

## Results and failures

- `CAUGHT_UP`: verified history imported through the reported timestamp.
- `NOT_DUE`, `NO_REPORTS_DUE`, `COLLECTOR_BUSY`: normal waits; do not reset cursors.
- `WAITING_FOR_MT5`: exact configured terminal is absent; no discovery/login.
- `WORKER_REPORT_BINDING_REJECTED`: account/slot identity needs review. Retries
  wait60seconds so another account can proceed. Imported coverage is retained.
- `SOURCE_RETRY_REQUIRED` for attribution: accounting imported, but bot/manual
  origin lacks matching ledger evidence. It is not a failed broker collection.

Real November3 checks: Exness and IC Markets both caught up with zero failures,
zero orders and unchanged controller state. Stored accounting rows294 and1;
these are not trade counts. Exness attribution verified; IC attribution remains
unverified. Task result0 confirmed after fleet-mode installation.

## Tests

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
.\web\.venv\Scripts\python.exe web/scripts/test_product_task_hidden.py
```

351 product tests passed, including Chromium navigation and phone/tablet/desktop
checks; four launcher tests passed. Tests cover isolation, failed-account queue
fairness, overlapping collection, checkpoints and no duplicate accounting rows.
The first task installation exposed PowerShell null-path conversion; fixed by
using an explicit previous-config backup and verified by successful installation.
No environment/risk variables changed. Existing broker presets are retained.
