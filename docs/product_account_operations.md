# Owner account screens and equivalent server commands

## Local PC

Phase8.6d.1 is the shared owner screen/CLI for **read-only observers**. Real
trading Start/Stop/Resume/Restart is8.6d.2, after the account execution adapter.
Close all trades is8.6e, a separate operation. Neither is enabled by this change.

Open the repository in VS Code and select `web/.venv/Scripts/python.exe`.
Start the Django website from a PowerShell terminal in the repository root:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver
```

Open http://localhost:8000/, sign in as your owner with MFA, choose **Controllers**,
then **Status, controls & server commands** under an account. Each control shows
its equivalent command with the correct account UUID already inserted.
Customers cannot use this page or submit its operations.

### Available controls

| Button | Meaning | CLI action |
|---|---|---|
| Refresh status | Read saved status, host freshness and last50 events/requests | status |
| Start observer | Enable read-only scheduled checks; queue a fresh check | start |
| Stop observer | Prevent new checks; let an existing bounded read finish | stop |
| Resume observer | Enable checks after correcting a connection problem | resume |
| Restart observer checks | Queue a new identity check once no read is running | restart |
| Check connection again | Queue a fresh check on an enabled observer | recheck |

These operate on **one account observer**, not the Windows task, MT5 app, or demo
trading controller. They do not close positions or change risk settings. An
unassigned account waits for compatible capacity. A queued request is not proof
of a successful connection; wait for a new READ_ONLY_READY result and current
host heartbeat. Stopped/stale observations never show a confirmed connection.

### Commands

Replace `ACCOUNT_UUID` with the product identifier shown in the page's commands.
It is not the broker login. `platformowner` is the existing owner username;
server operators need trusted OS access to this checkout and product DB secrets.
The CLI is not a public authentication endpoint. Web sessions still require MFA
and CSRF. Both interfaces use the same active-root authorization and audit logic.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_control status --owner platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_control start --owner platformowner --account ACCOUNT_UUID --reason "Start connection checks"
.\web\.venv\Scripts\python.exe web/manage.py product_account_control stop --owner platformowner --account ACCOUNT_UUID --reason "Pause connection checks"
.\web\.venv\Scripts\python.exe web/manage.py product_account_control resume --owner platformowner --account ACCOUNT_UUID --reason "Connection corrected"
.\web\.venv\Scripts\python.exe web/manage.py product_account_control restart --owner platformowner --account ACCOUNT_UUID --reason "Fresh connection check"
.\web\.venv\Scripts\python.exe web/manage.py product_account_control recheck --owner platformowner --account ACCOUNT_UUID --reason "Verify connection"
```

Every mutation returns a request UUID and result. To retry exactly the same
request, pass `--request-id RETURNED_UUID` with the same action, account and
reason. Reusing the key with different details is rejected. A repeated request
returns its original receipt without undoing later operations. Do not put
credentials in reasons. UI/API responses never expose worker tokens or terminal
account fingerprints.

`OBSERVER_CHECK_QUEUED` means the next host tick will check; `OBSERVER_WAITING_CAPACITY`
means no slot yet. `OBSERVER_STOPPED_READ_FINISHING` means future checks are stopped
while the current read completes. A busy-read error means wait for the bounded
lease; it never kills the terminal. A worker identity failure stays recorded and
a recheck must establish identity afresh. Selecting `--component trading` fails
explicitly with TRADING_INTEGRATION_UNAVAILABLE, with no trading action.

### Replacement terminal and reporting recovery — November3

The account page now includes **Verify replacement terminal** with an equivalent
`product_fleet_relocate --owner platformowner --account ACCOUNT_UUID --terminal-path "NEW_PATH"`
command (prefix with `.\web\.venv\Scripts\python.exe web/manage.py`). It checks the
already-running terminal's demo identity before rebinding and refuses active-read,
duplicate-slot or wrong-account cases. No login/password is requested.

The configured `C:\Program Files\MetaTrader 5\terminal64.exe` no longer existed
at the read-only check. Owner/account binding was valid. The collector now saves
TERMINAL_PATH_MISSING, retains its history checkpoint and retries. Controllers
shows the cause. It does not guess another terminal path or switch accounts.
Restore the verified installation or separately verify/configure its replacement.
Later November3, the owner supplied two running replacements. Both Exness and
IC Markets workers passed together. The Exness report task recovered to CAUGHT_UP,
zero failures and LastTaskResult0 at15:26 Dhaka after its path was updated.
IC Markets has a captured report and automatic connection checks; automatic
incremental IC Markets deal-report scheduling is not configured by this change.

### Tests

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_controls operations.test_fleet reporting.test_collection
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_owner_account_operations_and_matching_server_commands
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

Tests use isolated PostgreSQL55438 and simulated brokers, not the product5432
data or MT5 orders. The browser journey clicks controls, checks phone/tablet/
desktop layout and rejects customer access. No new environment variables.

## Live server

The same commands/service are intended for restricted server operators. Server
identity, network, secrets, boot/logoff/service behavior, capacity and recovery
still require8.7/8.8 acceptance. The current local observer is not a trading worker.

## Payment + email

Whop plus crypto are deferred until domain/hosting are finalized. Secondary
personal email testing requires secure provider configuration. No payment/email
was sent and no provider credentials were changed in this implementation.
