# Stopped-account closure and recovery — Phase 8.6f

November 4, 2026. Local implementation and injected-broker tests; real customer
account activation and broker acceptance remain separate. No demo controller was
started/restarted, no risk settings changed and no ML work was performed.

## What now works

- An uncertain owner close can be proved from broker history without resending it.
  A flat snapshot alone is insufficient. The product cross-checks every outstanding
  close grant against the private effect journal; missing/wrong-account evidence blocks recovery.
- A stopped account can run a separate **closure-only worker** for an existing
  owner Close all request. Its command-specific lease cannot consume Telegram
  messages, obtain entry/SL/TP grants, or start the ordinary trading loop.
- It closes manual and bot demo positions and cancels pending orders using fresh
  identity/price/permission checks. Partial closes, lost acknowledgements and
  pending-fill races use the durable journal; unknown effects are not resent.
- Empty positions/orders are not reported as flat while an earlier ordinary
  entry remains unresolved in the native ledger.
- After same-host supervisor/process loss, the supervisor schedules a read-only
  reconciliation after 15/30/60-second backoff, at most three checks per revision.
  It must acquire both account and terminal OS locks, wait for the old lease,
  resolve execution evidence and recheck approval/configuration/owner intent.
  It never adopts or kills a saved PID. Failed proof blocks automatic launch.

The ordinary worker stop marker and halt are not cleared by the closure-only
worker. A successful read-only recovery may clear a reconciled engine halt;
it never silently clears an explicit worker stop marker. A stopped account
does not become a normally running account after closure.

## Website and exact commands

Open the repository in VS Code. Use `web/.venv/Scripts/python.exe` for the Django
product and the root `venv/Scripts/python.exe` for account-adapter unit tests.
From PowerShell:

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open http://localhost:8000/ and sign in as your owner. **Controllers → account →
trading worker** shows requested state, lease, process, recovery events, the
closure-only button and matching CLI. Ctrl+C stops the website only.

Read-only checks, in another terminal:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_close_all status --owner platformowner
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID
```

`ACCOUNT_UUID` is the product account identifier in its page URL. These are not
broker login numbers. For each distinct action, generate a new request UUID:

```powershell
$requestId = [guid]::NewGuid().ToString()
```

**The following requests can cause demo positions to close when an approved
supervisor/worker is running. They were not executed during implementation.**

1. Owner **Close all demo exposure** (global scope: all registered demo accounts)
   creates the close commands and blocks new entries. Running workers handle them.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_close_all request --owner platformowner --request-id $requestId --reason "Owner emergency closure" --confirm-all-demo-exposure
```

2. For an account whose ordinary worker is already stopped, request the dedicated
   worker. Use a new UUID for this separate request:

```powershell
$requestId = [guid]::NewGuid().ToString()
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime close_only --owner platformowner --account ACCOUNT_UUID --request-id $requestId --reason "Complete owner Close all on stopped account"
```

3. A configured host supervisor dispatches the request. This command can launch
   approved account workers; do not use it as a status check:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_supervisor --host HOST_UUID --config-dir "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai\data\product_platform\account_runtime\configs"
```

4. Use both status commands above. `CLOSE_ALL_FLAT` means broker flatness was
   acknowledged for that account. A queued request, live process or active lease
   alone does not mean positions are closed. Stop a worker using the existing
   account `stop` request with a new UUID; this does not liquidate positions.
   Normal start/restart remains explicit: [runtime commands](product_account_runtime.md).
   The old owner demo start guide remains [p2_project_start_commands.md](p2_project_start_commands.md).

## Expected blockers

- `CLOSE_ALL_COMMAND_REQUIRED`: no pending owner Close all request for the account.
- `STOP_WORKER_BEFORE_CLOSE_ONLY`: ordinary worker is requested running or a
  lease is still active; use the running worker's Close all path or stop it first.
- `ACCOUNT_EXECUTION_APPROVAL_REQUIRED` / `PRODUCT_RUNTIME_NOT_ACTIVATED`:
  product setup is incomplete. No policy is created or flag enabled automatically.
- `OWNER_CLOSE_*`, `ACCOUNT_CLOSE_RECOVERY_EVIDENCE_REQUIRED`: missing/ambiguous
  broker or journal proof. Inspect account evidence; do not delete ledgers.
- An orphan with a changed owner revision still needs the existing read-only
  resume workflow. Automatic host-loss recovery is for unchanged approved intent
  on the same host/storage, not migration to a new machine.

## Tests

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
Push-Location tests
..\venv\Scripts\python.exe -m unittest discover -p "test_p2_account*.py"
Pop-Location
```

The product suite uses disposable PostgreSQL55438 and Chromium. Account tests
use injected brokers and temporary ledgers. `OK` is automated acceptance, not
proof of live Windows service/reboot or real broker acceptance. The migration
adds purpose/command fencing to leases and controls, and mode to process records.
No new environment variables are required; Exness/ICMarkets presets are unchanged.

Final validation:513 integrated product tests passed282.797s;120 account tests
passed31.610s;32finalfocused recovery/UI tests passed7.153s after adding sanitized,
account/epoch-matched failure codes to owner status and durable recovery events.
Suites overlap. Migrations0019/0020 were applied after a76-table/55-migration
backup restore verification. Actual owner MFA remains NOT_ENROLLED; product
configurations/active approvals and running/closure-only requests are zero.

## File purposes

- `account_emergency.py`: closure-only pump; no normal controller/Telegram loop.
- `account_close_all.py`: strict effect journal and broker-history resolution.
- `recovery_evidence.py`: database-grant versus private-journal cross-check.
- `runtime_lease.py`, `services.py`, `native_authorization.py`, `close_all.py`:
  command-specific fencing and strict close-only grant path.
- `account_supervisor.py`, `account_auto_recovery.py`: isolated dispatch and
  proof-before-replacement on the same host.
- Migration0019: additive lease purpose/command, desired close command, process mode.

Current completed/left categories: [product_remaining_work.md](product_remaining_work.md).
