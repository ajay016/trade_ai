November 17, 13:01 Dhaka — Both Ajay Real 1 and Ajay Dmo 3 are Listening after the tested MT5 update-recovery repair was loaded. [Current result, UI navigation and operator equivalents](product_mt5_update_recovery_20261117.md). No Windows restart or further manual activation is needed for these two accounts at this checkpoint. Risk settings unchanged; old signals skipped.

November 17 — Supersedes the PC-restart instruction: owner panel now provides Operations → Reload trading services with scoped Windows task/Python-tree checks, confirmation and inline feedback. Account recovery is a prominent red alert; progress/listening have distinct states. 25 isolated tests and the harmless Windows task reload/preservation test passed. No operational trading reload, orders, risk or ML changes; owner executes next. [Panel steps and results](product_panel_service_reload_20261117.md). No new environment variables.

November 17 — Recovery warnings now explain stopped trading, the Resume trading action and conditional success. Resume acknowledgement survives the immediate status poll. 15 isolated tests passed, plus the expanded progress/failure browser regression. No trading reload/resume, orders, risk or ML changes. Owner steps and tests: [recovery UI repair](product_recovery_message_ui_20261117.md). No new environment variables.

November 12 — Activity explanations and terminal-lock retry are loaded. Accounts → Signal history shows recorded decisions; Activity → Open account leads to current status/recovery. Unknown results are not labelled successful. [Results and regression commands](product_activity_recovery_20261112.md). No new environment variables or startup commands.

November 12 — **Normal recovery is now on the account card:** Accounts → Resume trading for an activated account needing attention. Wait for Listening for signals; progress refreshes every 15 seconds without navigation. Disabled accounts use Activate trading. Customers do not see server commands. Refresh the browser once after the update. [Optional operator command, test command and verified reload results](product_account_resume_20261112.md).

November 12 — **Recovery after MT5 update:** exact-config update startup now waits longer and known connection timeouts retry automatically. All three demo accounts verified Listening. Use Accounts (or Customers → View accounts) to confirm status. [Results, panel steps and optional operator commands](product_startup_recovery_20261112.md). A host check can resume activated accounts; it is not a read-only account diagnostic.

November 11 — **Recovery from the panel:** open the account’s Trading controls → Check recovery → Check recovery — no orders. The result appears in place. Use Back to trading controls afterward; recovery does not start trading. Refresh once with Ctrl+F5 after this UI update. [Steps, test command and limitations](product_recovery_ui_20261111.md).

Final November 10 check, 18:02:13 Dhaka: the tested fix is loaded into a new managed host; all three original workers are Listening for signals, publisher alive, all accounts flat. Saved risk hashes and lot overrides/revisions are unchanged.

November 10 continuation: [extended outage repair and test results](product_extended_recovery_20261110.md). The three-minute isolated gateway test reproduced a restart-budget defect, then passed on both Exness and IC Markets after repair. Known gateway outages now wait 60 seconds between read-only recovery attempts without consuming the crash budget; uncertain broker effects still block. No test orders were sent. Risk/lot rules and ML unchanged; no new environment variables.

Normal controls remain in [Accounts](http://127.0.0.1:8000/accounts/). [No-order recovery tests and commands](product_extended_recovery_20261110.md#panel-use-and-optional-operator-commands) include the explicit `--setup-only --gateway-outage-seconds 180` acceptance mode. This is not a normal startup command; stop only the participating flat source workers first, then reconcile and restore afterward. Customer processes are separate from the isolated test.

November 10, 16:26:42 Dhaka: [manual trading, cashflow and natural-fill recovery](product_cashflow_natural_acceptance_20261110.md). All three account workers are Listening for signals with the tested cashflow fix loaded; final broker checks found no open positions or pending orders. Risk/lot settings unchanged. Actual natural fills and 30-second isolated gateway recovery passed on both brokers; favorable-price SL-to-entry remains unproven. No new environment variables. Earlier runtime observations below are historical.

Normal operation remains through [Accounts](http://127.0.0.1:8000/accounts/): status, Signal history, Reports and existing activation controls. [Regression and opt-in demo acceptance commands](product_cashflow_natural_acceptance_20261110.md#optional-operator-verification-commands) are documented separately; the natural-fill script sends demo orders and is not a startup command. It requires the participating owner workers stopped and accounts flat, with verified test evidence import and read-only reconciliation before restoring original workers.

November 10, 15:44 Dhaka: [ordinal targeting and actual pending replacement](product_ordinal_replacement_20261110.md). All three workers are Listening for signals with tested code loaded. Exness and IC Markets pending replacement, old-reference isolation and final cancellation passed; no filled trades or realized P&L in this test. Risk/lot settings and ML unchanged. No new environment variables.

November 10, 15:08 Dhaka: [actual broker results and recovered workers](product_recovery_pending_acceptance_20261110.md). Both Exness halts were reconciled; all three workers are Listening for signals with tested code loaded. Both brokers passed pending placement/cancellation, independent worker recovery and subsequent market-pair TP1/TP2 closes. Break-even was not demonstrated in that run. All accounts were flat; risk/lot rules unchanged. No new environment variables. Earlier dated runtime observations below are historical.

November 10, 13:10 Dhaka: [new pending/targeting/recovery fixes and verification commands](product_pending_target_recovery_20261110.md). Code tested but not loaded into existing workers. IC Markets was Listening; both Exness workers needed reconciliation. No orders sent or services restarted in this continuation. No new environment variables. Earlier reload notes below describe earlier checks.

November 10 / existing Phase 8.6g: **Operations -> Local resource measurements -> Start observation** now records bounded CPU/RAM windows with progress, coverage, gaps and stop controls, without trading actions. [Panel steps, equivalent commands and test results](product_resource_observation_20261110.md). No new environment variables.

November 9 reporting: **Trades & reports → TP1 / TP2 outcomes / Signal outcomes**. View/export from the panel; no trading commands are needed. [Outcome meanings, migration and isolated test commands](product_execution_outcomes_20261109.md). No new environment variables.

# Open and operate the Django product

Run these in the VS Code terminal or PowerShell. No npm command is required.

**Current status is per account, not a promise from an earlier test.** Open [Accounts](http://127.0.0.1:8000/accounts/) after signing in. Inspect each account's activity, signal history and reports. A process being alive is not the same as listening or a signal being eligible.

Windows managed-host scheduling and recovery are implemented separately from the web process. The November 10 approved reload loaded the tested native repair into all three workers; verify current account status rather than repeating a restart. Actual host/market acceptance remains in the [current checklist](product_remaining_work.md).

Lost-authenticator preparation: **Profile → Security and backup codes**. [Recovery steps and optional commands](product_local_repairs_20261109.md#normal-panel-steps).

On a Windows execution host, set `WEB_MT5_INSTALL_ROOT` in `web/.env` before preparing terminals. Your PC defaults to `E:\Software\MetaTrader5 Apps`. On another host use its own absolute local folder, for example `WEB_MT5_INSTALL_ROOT="D:\Trading\MT5"`. SignalDesk prepares managed terminals beneath its `SignalDesk` subfolder. Changing the setting does not relocate existing accounts.

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Set `WEB_PUBLIC_URL=http://127.0.0.1:8000` in `web/.env` for this local launch. Open verification and reset emails on the same PC. Deployment uses the public HTTPS address.

Open **http://127.0.0.1:8000/**. Sign in with your existing owner email and password,
then complete the separate authenticator step. Internal username `platformowner`
is for management commands. Your password was not changed by this implementation.

The November 5 reference-led redesign is at **http://127.0.0.1:8000/overview/**.
It uses the same Django server and login; no npm or second frontend is needed.
The owner maintenance screens at `/admin/` also use the product sidebar and
palette. Refresh with Ctrl+F5 if an already-open page shows the previous design.
Tables start at 10 rows, with 25/50/100 choices and continuous serial numbering.
Click **10 / 25 / 50 / 100** to change page size. Search and filters use **Apply filters**.
Use the header **Appearance** menu to select **Ivory jade** or **Reference lime**
(the original eSIM colour combination). The choice is saved in this browser only. The old Glacier selection now falls back
to Ivory jade. Use Ctrl+F5 to load the new section and palette assets.

- **Overview:** `/overview/` — saved account/report coverage.
- **Accounts:** `/accounts/` — add/connect Demo or Real accounts; Activate trading and Disable automation.
- **Account setup centre:** `/controllers/setup/` — every recorded setup step and
  links to configuration, connection and worker controls.
- **Operations:** `/controllers/` — account workers, status and incident history.
- **Reports:** `/trades/`; **Customers:** `/users/`; **Plans/payments:** `/packages/`.
- **Hosting:** `/controllers/hosts/`; **Brokers:** `/controllers/brokers/`.

Stop the website with **Ctrl+C in its terminal**. Start it again with the same
runserver command. This does not stop MT5 or a separately running trading worker.

## Check setup without starting anything

Use another terminal in the same folder:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_setup_status --owner platformowner
.\web\.venv\Scripts\python.exe web/manage.py product_setup_status --owner platformowner --search Exness
.\web\.venv\Scripts\python.exe web/manage.py root_mfa platformowner --status
```

For a specific account, copy its UUID from its product page URL:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_enrollment status --user platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_entry_access --user platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID
```

The verified connection result is **DEMO_LOGIN_VERIFIED** or **LIVE_LOGIN_VERIFIED**, matching the registered type. This proves connection
verification only. Admin-owned accounts are subscription-exempt; customer accounts
need an eligible package or trial. Use the setup centre for the current account's
approvals, routes and execution switches rather than assuming a historical status.

**The product account workers are not ready for unattended customer trading yet.**
Start/stop/restart/reconcile commands and their prerequisites are in
[product_account_runtime.md](product_account_runtime.md) and
[product_account_configuration.md](product_account_configuration.md).
A worker stop leaves positions open. Owner Close all is a separate broker action.
The old single-owner Telegram controller is separate; its instructions remain in
[p2_project_start_commands.md](p2_project_start_commands.md).

## Run isolated tests

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

Success ends with **OK**. Tests use the existing disposable PostgreSQL55438,
separate from your product database5432. They include Chromium navigation and
simulated broker failures; they do not spend demo balance or change risk settings.
If the disposable database is unavailable, use its setup instructions in
[product_platform_commands.md](product_platform_commands.md); do not point tests
at the product database.


## Private localhost gateway (does not start trading)

The local certificate is already initialized. Inspect it with:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_gateway_tls status
```

`web/.env` contains WEB_WORKER_CA_FILE pointing to the private ca.pem. Do not set
certificate verification off. To serve this local HTTPS gateway in a separate
terminal:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_gateway_tls serve
```

Ctrl+C in that terminal stops only the gateway. Serving the gateway does not itself
enable account execution or change dispatch settings. This command is not an account-worker start.
For a fresh installation only, run `product_gateway_tls init` once (or use Hosting
→ Create local HTTPS certificate). It refuses to overwrite existing certificates.
Keep web/.env and the encrypted key directory private. The certificate lasts 30
days; rotation is a stopped-service operator task until automated renewal exists.
Do not reuse this localhost certificate for a public/live Windows node.


### Connect Telegram from the owner panel

Open **Operations → Telegram connection**, or visit http://127.0.0.1:8000/controllers/telegram/.
Sign in as the owner. Enter the phone number with country code, choose **Send login code**,
and enter the code on this page. Telegram may also ask for the two-step password.
**Check connection** verifies the saved product session. A verified session can later
be used by the separate collector. This sign-in flow only authenticates Telegram.

Reports filter fix (November 6): open http://127.0.0.1:8000/trades/ and press Ctrl+F5. Filter bars now fill their section; the account selector supports search and multiple chips without a nested input border. Server commands and colours are unchanged.


Populated UI audit (November 6): no new service, migration or environment setting.
Keep the existing Django start command and refresh the panel with Ctrl+F5.
To rerun the complete local UI regression against an isolated test database:
```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal tests.test_browser_foundation billing.test_payment_paging operations.test_setup_status
```
Expected result: `OK`; populated viewport evidence is generated under
`data/product_platform/browser/full-ui-audit/`. See `product_ui_audit_20261106.md`.


Telegram status and sign-in now update in place on the owner screen. A connection check preserves an in-progress code/password challenge. Provider rejection or wait messages appear in Connection status.


Accounts: open the card directory at /accounts/. Choose Add account to open the dialog. Select Demo or Real and enter the MT5 server and numeric login. After registration, use Continue to account connection. Credentials, terminal verification and readiness are separate steps. Saving and verification update the current page and report the result inline.

Open /packages/ in the owner workspace. Choose Create plan, or use the tabs for customer invoices and USDT quotes, submitted receipts, and receiving destinations. Use Receipt reviews → Review receipt for an individual decision. All actions use the dashboard; no new startup command.


## Original Exness controller and product account routes

Use **Operations → Exness Telegram demo controller** (local Windows only),
or open /controllers/demo-session/. Exact original PowerShell equivalents for
Start, Stop, Restart, status and read-only recovery are in p2_project_start_commands.md.
For a private read-only diagnostic from the project directory:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_owner_console status
.\venv\Scripts\python.exe -m trading_app.services.p2_owner_console coverage
.\venv\Scripts\python.exe -m trading_app.services.p2_owner_console evidence --page 1
.\web\.venv\Scripts\python.exe web/manage.py product_terminal_resources baseline --owner platformowner
```

**Account setup centre → Account configuration → Connect reviewed message routes**
registers the channels in that account’s exact prepared manifest. This is separate
from replay routing and from permission to execute orders. The equivalent is
`product_account_configuration routes --owner platformowner --account ACCOUNT_UUID --configuration CONFIGURATION_UUID --reviewed-digest REVIEWED_DIGEST`
through the existing web/manage.py command runner. No new database migration.

The owner’s accounts no longer need a subscription or account slots. Customer rules still apply to customer-owned accounts. The Telegram page’s **Prepare publisher transport** checks the approved channel set and creates/reuses an encrypted publish-only credential without exposing its secret. Equivalent command: `.\web\.venv\Scripts\python.exe web/manage.py product_publisher_setup --owner platformowner`. This validates the publisher configuration without starting the collector or enabling the gateway.

## Account automation (November 7)

Normal use is through [Accounts](http://127.0.0.1:8000/accounts/). Follow [the panel steps](product_account_self_service.md). Leave the original single-account Telegram controller stopped when using the product worker for the same broker login. The product launches its own host on activation. A Django restart does not stop account workers.

Operator equivalents (replace the angle-bracket values; activation can send demo orders):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_automation activate --user platformowner --account <account-uuid>
.\web\.venv\Scripts\python.exe web/manage.py product_account_automation disable --user platformowner --account <account-uuid>
.\web\.venv\Scripts\python.exe web/manage.py product_managed_host --host <host-uuid> --owner platformowner --recovery-task Status
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration reconcile --owner platformowner --account <account-uuid> --configuration <configuration-uuid>
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

**Install** and **Disable** can replace **Status** to manage the local recovery task. Reconciliation reads broker state. The test command uses the disposable PostgreSQL cluster. The explicit `web/scripts/demo_pair_acceptance.py --run-demo` test can send actual orders on the two demo accounts. It is not a routine startup command. Use `--setup-only` to verify both workers without publishing an order instruction. Combining it with `--test-recovery` interrupts one isolated test worker and verifies a replacement lease and continuity of its peer.

## Customer-entered MT5 servers and per-account evidence (November 7)

1. Start Django with the commands at the top of this file. Open http://127.0.0.1:8000/accounts/ and sign in with email, password and the prompted authentication step.
2. Select **Add account**, then **Demo** or **Real**. Choose a listed broker server or **Enter my server** and enter the broker and exact MT5 server from that account's broker portal. Enter the MT5 login. Open **Connect account**, save the protected credentials, and verify. Read the result there. A real verified login can be inspected but cannot submit orders.
3. Open **Signal history** on the account card to filter product deliveries by message number or state. Open **View collected broker deals** for historical accounting evidence. A delivery acknowledgement alone does not establish a fill. The separate legacy controller journal is available from Operations.
4. For a prepared broker, an owner can publish the reviewed broker policy in **Operations → Terminal preparation**. Checking the renewal option delegates extension of this exact approval on an active worker up to its current account credential expiry. Leaving it clear preserves fixed expiry. The account's lot editor continues to use its saved values.
5. For an eligible demo account, **Activate trading** is the separate order-enabled action. Opening the website, connecting an account, publishing a policy, running tests and reading signal history do not activate trading.

From the project folder in PowerShell:
```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate --noinput
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

In a second terminal, the full isolated PostgreSQL product suite and synthetic publisher tests:
```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_publisher.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_adapter.py
```

Optional owner CLI for the same broker policy upload. Supply a real template ID and a previously reviewed policy file. Run with `--help` to see the optional renewal flag.
```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_broker_policy --help
.\web\.venv\Scripts\python.exe web/manage.py product_broker_policy --owner platformowner --template TEMPLATE_UUID --file "C:\path\reviewed-policy.json"
```

Rebuild the October 30 private audit from its local snapshot (no broker connection):
```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_message_evidence_audit --snapshot-dir data/product_platform/acceptance/telegram-20261030 --dates 2026-10-30
```
Open the printed index.html locally. Keep this report private.

## One MT5 installation for multiple accounts

**One-time owner setup.** Open Operations → Terminal preparation. Choose the host, select **Use as shared MT5 base for multiple brokers**, leave Broker name blank and choose the installed terminal64.exe. On this PC the shared source is already pinned. Its path is `E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe`. Keep the existing host's specific broker installations if they are still used by older accounts.

**Policy.** On an approved administrator account's configuration page, **Use on shared base for this server** copies that exact reviewed policy. **Use as shared default for verified UTC-feed accounts** explicitly broadens the scope to compatible accounts. Server-specific broker clocks take priority. Publishing a policy does not start an account. Exness and IC Markets have exact-server policies on the local shared base.

**Customer or admin.** Sign in → Accounts → Add account. Enter the broker's exact server, MT5 login and account label. Select **Continue to account connection**, save the MT5 login/password and choose **Connect and verify demo account**. After verification, **Activate trading** on the account card is a separate, order-enabled action. From **Signal history**, inspect delivery, decision and ticket evidence; from Trades & reports, inspect broker accounting. When the host's execution services are disabled, Activate explains the refusal without starting a worker. An English MT5 company-directory screen is currently required for automatic discovery on a fresh installation. The checked builds use the terminal's built-in search. [MetaTrader company search](https://www.metatrader5.com/en/releasenotes/terminal/page5)

**Optional server equivalents** (PowerShell, repository root):
```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_provision template --owner platformowner --host local-pc --broker '*' --terminal-path 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe'
.\web\.venv\Scripts\python.exe web/manage.py product_account_automation publish-base-server --user platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_automation publish-base-default --user platformowner --account ACCOUNT_UUID
```

**Tests.** The first command below creates an isolated database, uses the two owner's already-protected demo credentials, runs real Chromium login/registration, checks the disabled Activate guard and verifies terminal permissions without placing orders. It requires stopped product controllers, the two approved local demo configurations, a trusted executable and the Windows service identity that can read the protected credentials. Test terminals are closed at the end. The second command runs the isolated product suite with synthetic broker fixtures.
```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --clean-login --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```


**Dispatch timing (8.6g).** Operations → MT5 resource measurements shows recent account-delivery counts and median/95th-percentile receipt-to-first-entry-attempt times from the product ledger. Old deliveries without timestamps are excluded. View the same report without activating trading:
```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_terminal_resources dispatch --owner platformowner
```


## Fresh-base isolated acceptance — November 7

The regular product/controller is not started by these tests. They use a private
PostgreSQL database and fresh account folders; the existing approved numerical
settings are copied unchanged. Two supplied demo logins are test fixtures, not a
limit on how many accounts the product supports. Close your ordinary workers first.

```powershell
Set-Location 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin 'E:\Software\PostgreSQL18\bin'
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe' --setup-only --test-recovery
```

The last command tests fresh setup, both worker interruptions and the customer's
Disable/Activate service without publishing trading instructions. Expected output
includes two `interrupted worker recovered` results and `customer disable and
activate passed`. Every final exposure must be zero. It does not prove fills.

For the separately authorized order-enabled test, omit `--setup-only`:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe' --test-recovery
```

This may spend demo balance. Exit 2 with `order sequence blocked` means at least
one broker failed the fresh-quote preflight; it is not an accepted trading run.
It leaves original controllers stopped. Never clear a halt or relax freshness to
force the test. A terminal with unknown/remaining exposure is retained for review.

Regression commands (simulated brokers; no actual orders):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_account*.py'
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_management*.py'
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_demo_acceptance_probe.py
```

For normal use, open `/login/`, complete email/password then MFA, and use
`/accounts/` → **Connect account** → **Activate trading**. **Disable account**
stops its worker; it does not close positions. Owner Operations offers status,
recovery and Close all separately. The regular legacy controller's instructions
remain in `p2_project_start_commands.md`; no legacy start/resume was run here.

## November 7 — shared account modes and automatic key renewal

Demo and Real product accounts now use the same trading implementation. Existing risk settings remain unchanged. See [implementation, tests and limits](product_shared_execution_20261107.md). No npm or separate real-account controller is needed. Open Accounts → Add account → enter MT5 login/password/exact server and select Demo or Real → verify → Activate trading. Activation of a Real account can send real-money orders; no Real account was activated during this implementation.

Active account transport keys rotate automatically before expiry; no daily/manual renewal command is needed. On another installation apply the additive schema update before launching the updated gateway/workers:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate worker_gateway
```

This migration has already been applied on this PC. It does not start or restart trading. Existing processes must load the new release through their normal lifecycle; do not assume a running old worker hot-loads fixes. Use account status and Signal history to verify actual readiness and outcomes.
