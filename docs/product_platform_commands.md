# Product platform — local commands

Open the repository in VS Code. For this web app select `web/.venv/Scripts/python.exe`
as the Python interpreter. Keep the existing trading terminal and root `.env` alone.
These commands are for the separate product platform, not demo trading.

Run from `E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai`.

## Environment setup (already performed; owner creation is separate)

```powershell
python -m venv web/.venv
.\web\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
.\web\.venv\Scripts\python.exe -m playwright install chromium
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py init --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/manage.py migrate
```

`init` creates only the project's development cluster and ignored web/.env with
random secrets. It refuses existing files. Do not repeat init for an existing
cluster. For another PostgreSQL installation, edit web/.env using web/.env.example;
never use production DB credentials for tests. Development role has CREATEDB for
Django's disposable test DB; production must use separate restricted credentials.
Broker ICMarkets/Exness configuration remains in the unchanged root config.

## Start and stop

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py status --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8018 --noreload
```

Only run `start` when status says this project cluster is stopped. Open
http://127.0.0.1:8018/admin/ for the framework admin; API health is
http://127.0.0.1:8018/api/v1/health/. `execution_connected:false` is intentional.
Ctrl+C stops this web server only. To stop the isolated product database afterward:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin "E:\Software\PostgreSQL18\bin"
```

## Test

```powershell
.\web\.venv\Scripts\python.exe web/manage.py test accounts tests.test_browser_foundation --noinput
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py makemigrations --check --dry-run
```

Expected: tests OK, system check no issues, no model changes. Current complete-suite results are in product_platform_acceptance_20261101.md. Tests create/drop
`test_product_platform`, never the trading ledger. Browser tests use fictional users.
Connection refused: start the isolated PG cluster. Password error: check web/.env.
Missing Chromium: run the Playwright install command. CSRF403: reload/login through
the session flow; don't disable CSRF. This development server is not production hosting.

## Responsive interface (Phase 8.2)

Keep the Django server on8018 in one terminal. In another:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open http://127.0.0.1:5178/ to sign in, or
http://127.0.0.1:5178/preview/customer/overview for clearly labelled fictional UI.
Owner preview: /preview/root/overview. Ctrl+C stops only the frontend server.
Do not mistake preview figures or badges for your real broker account state.

```powershell
npm.cmd run build
npm.cmd test
npm.cmd audit
```

Build checks TypeScript and production assets;5unit tests check pricing/navigation.
From the repository root, with ports8018/5178 free (stop only the web/frontend
servers you started, NOT demo trading):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py test tests.test_browser_workspace --noinput
```

This starts its own temporary web/frontend servers and uses PostgreSQL test data.
The workspace label runs 15 browser journeys; adding tests.test_browser_foundation runs one additional admin journey. They cover five viewport widths and real session scope.
Screenshots/traces: frontend/test-results (ignored, fictional accounts only).

Optional native scaffold, from frontend, only once for a new checkout:

```powershell
npm.cmd exec cap add android
npm.cmd run native:sync
```

Sync copies web assets; it does NOT build/test an Android app. Android SDK/JDK and
emulator/device still required. iOS requires a macOS/Xcode environment. Generated
native directories are ignored and reproducible; no native login is enabled yet.

## Billing workflows (Phase 8.3)

Apply migrations, then start the two web/frontend terminals above. Root can create
immutable package versions under Packages, grant trials under Users, and approve
requests or grant extensions directly. Customers see their subscription and may
request extensions; requests alone do not change their deadline. Root default
trial/grace policy is currently under /admin/billing/billingpolicy/.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py test accounts billing trading reporting operations tests.test_product_acceptance tests.test_browser_foundation tests.test_browser_workspace --noinput
```

Keep ports8018/5178 free for browser tests. Run one suite at a time: concurrent
suites share test_product_platform and must not drop each other's database.
All CLI test discovery is now bounded to web/, even from the repository root.
Billing tests verify calendar/DST boundaries, grace gaps, payment idempotency,
trial eligibility, root permissions and concurrent duplicate settlements.
No payment provider is selected and no command here collects real payment.
API contracts: product_platform_api.md. No signup or password-reset email is sent.

Phase 8.4 account registration is under Accounts -> Register account details.
A root-granted trial/subscription and a free slot are required. Registration does
not connect MT5. The separate web/.env needs WEB_ACCOUNT_FINGERPRINT_KEY (random
32+ characters, generated by local setup). Keep it stable; do not put it in Git.
See product_platform_acceptance_20261101.md for the current complete-suite count. For capacity only:
` .\web\.venv\Scripts\python.exe web/manage.py test trading --noinput `.

## Reports and diagnostic observations (Phase 8.5)

After migrations, customers use Trades & reports for their accounting rows/CSV
and Notifications for stored controller events. Root sees the scoped fleet.
No live records are imported yet. Empty reports are expected in a fresh DB.

` .\web\.venv\Scripts\python.exe web/manage.py test reporting --noinput `

Checks cost/cashflow separation, currencies, report/export isolation, event retry
idempotency, concurrent ingestion, chronology and stale status. Browser tests
navigate the report filters/download and diagnostic details with synthetic data.

## Operation contract tests (Phase 8.6)

` .\web\.venv\Scripts\python.exe web/manage.py test operations --noinput `

Tests fake close-all (manual/bot/pending), idempotency, lease takeover, unknown
acknowledgements, crash isolation and root permissions. No real broker is used.
Root Controllers shows read-only operation history. There is intentionally no
command to connect this prototype to the existing demo controller yet.

## Local backup and restore drill (Phase 8.7)

Run from the repository root with the isolated product PostgreSQL cluster on.
The PowerShell variable below holds backup metadata/path, not credentials:

```powershell
$backup = .\web\.venv\Scripts\python.exe web/manage.py product_backup create --bin "E:\Software\PostgreSQL18\bin" | ConvertFrom-Json
.\web\.venv\Scripts\python.exe web/manage.py product_backup verify --bin "E:\Software\PostgreSQL18\bin" --archive $backup.archive
.\web\.venv\Scripts\python.exe web/manage.py product_readiness
```

Success: BACKUP_CREATED, then RESTORE_CHECK_PASSED. Verify uses and removes a
new disposable database, never the source. Archives/manifests stay in ignored
data/product_platform/backups; treat backups as private. This is not an encrypted
production backup system. Keep web secret keys stable and separately backed up.
A tampered/missing manifest, different database, remote host or wrong port is
rejected. A failed PostgreSQL tool returns failure rather than claiming recovery.
Root Help & status shows the same release blockers as product_readiness.
`product_readiness --require-release` intentionally exits nonzero while gates remain.

## Create your owner login and authenticator (not run for your real account)

After the isolated DB is running, create the owner once. The example username is
platformowner; you may choose another. Enter your password privately in the CLI.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py createsuperuser --username platformowner
.\web\.venv\Scripts\python.exe web/manage.py root_mfa platformowner
```

The second command prints a PRIVATE setup key. Add it manually to your own
compatible authenticator app as a time-based, six-digit, 30-second account.
Do not send the setup key here, save it in Git or include it in screenshots.
Sign in at http://127.0.0.1:5178/ using username, password and the current owner
code. Django admin requires the same code. Customers leave the owner code blank.
A code cannot be reused; wait for the next code if you just used it elsewhere.
Five rejected MFA attempts cause a 15-minute lock. Root admin password attempts
are separately throttled. Both web and Django admin enforce owner MFA.

For an operator-controlled lost-device recovery only:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py root_mfa platformowner --confirm-reset --reason "Owner replaced a lost authenticator"
```

Reset is audited, invalidates existing root MFA sessions, and prints a new private
setup key. This command requires trusted server/DB access. There is no public MFA
reset endpoint. Keep WEB_MFA_ENCRYPTION_KEY stable and separately recoverable;
it is generated in ignored web/.env by local setup. Changing it without migration
makes existing authenticator seeds unreadable. Production always requires root MFA;
WEB_REQUIRE_ROOT_MFA=0 is only a development/test option and not a release approval.

## Customer signup and password recovery

Open /register, /resend-verification or /forgot-password in the product web app.
These routes are implemented, but real email delivery is disabled in this local
installation. No external email was sent during tests. Configure only web/.env
using its example: WEB_IDENTITY_EMAIL_ENABLED, WEB_PUBLIC_URL, WEB_EMAIL_HOST,
WEB_EMAIL_PORT, WEB_EMAIL_USER, WEB_EMAIL_PASSWORD, WEB_EMAIL_USE_TLS,
and WEB_FROM_EMAIL. Production requires an HTTPS public URL and TLS SMTP.
Keep credentials private. Test delivery before enabling customer onboarding.

A verification link lasts 30 minutes and requires the registration password.
Forgot-password can recover a pending signup. Resetting the password invalidates
old login sessions; root users still need MFA. Unverified customers cannot sign in
or read private APIs. Disabled accounts are not reactivated by password reset.
Verification does not activate a paid subscription or trial.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py test accounts.test_identity tests.test_browser_workspace.WorkspaceBrowserTests.test_customer_registration_verification_and_password_recovery --noinput
```

Success: 17 tests, OK. Tests use an in-memory mailbox and synthetic users, including
actual browser navigation through signup, verification and password recovery.
Email-unavailable means SMTP has not been configured; expired/used links need a
new link. Do not disable verification as a workaround for production onboarding.

## Renewal invoice maintenance

```powershell
.\web\.venv\Scripts\python.exe web/manage.py billing_tick --limit 100 --ahead-hours 24
.\web\.venv\Scripts\python.exe web/manage.py test billing tests.test_browser_workspace.WorkspaceBrowserTests.test_renewal_invoice_and_grace_visible_in_customer_workspace --noinput
```

The first command creates at most 100 due renewal invoices, up to 24 hours before
paid access ends. It never charges payments, sends mail or invokes trading.
BILLING_MAINTENANCE_COMPLETE and orders_sent:0 indicate a completed bounded batch.
Repeated/concurrent runs cannot duplicate invoices. Run again to process a larger
backlog. Trials and inactive owners are excluded. A late job does not claim that
access was provided during an earlier suspension gap. Local tests: 41 passed.

Deployment must schedule this command regularly (for example every five minutes)
and alert on failures; no scheduler was installed during this implementation.
Only the product database is affected. Worker entitlement enforcement remains a
separate integration gate. A database failure is a failed run, not a successful
renewal, and can be retried after recovery without charging the customer twice.

## Final local acceptance

The full suite command above passed 167 tests (including 17 browser journeys).
Five frontend unit tests and the production build passed. See
product_platform_acceptance_20261101.md for results, limitations and remaining
integration gates. Real SMTP remains disabled; owner login/MFA setup is still
an operator step. Product servers are separate from demo trading.

## Binance Pay / USDT wallet payments (Phase 8.4)

```powershell
.\web\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py test billing.test_payments tests.test_browser_workspace.WorkspaceBrowserTests.test_manual_usdt_invoice_quote_reference_and_owner_receipt_review --noinput
```

Owner: Packages -> receiving instructions -> customer invoice -> USDT quote.
Customer: Subscription -> payment instructions -> submit transaction reference.
Owner: Packages -> Receipt reviews -> verify receipt in Binance -> approve/reject.
A claimed payment never changes access by itself. Real addresses/Pay ID are entered
privately in the owner UI, not in .env, Git or this chat. No Binance API key is used.
Complete setup, timing, QR and review limitations: product_manual_payments.md.
New package UI defaults to USDT. Root ICMarkets/Exness presets are unchanged.

Payment-only regression expects 20 tests and OK (19 backend plus one browser journey).
The browser test uses synthetic destinations and receipts, never a real transfer.
