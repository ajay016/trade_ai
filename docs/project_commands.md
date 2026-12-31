## P2 · Customer email logo

In [Customer emails](https://tradehum.com/users/emails/), choose Preview email to see the TradeHum logo on the dark header. Edit message returns to the composer without sending. A logo in the browser uses the static service. The received HTML uses one inline copy of that same PNG.

After the [isolated test environment setup](#p2--customer-service-emails), run `& $py manage.py test accounts.test_customer_notices portal.test_browser.TemplateBrowserTests.test_customer_email_composer --noinput --keepdb` to verify the HTML image reference, decoded PNG, paragraph layout and plain fallback without a live send. The full regression command below includes these checks.

## P2 · Customer service emails

**Owner** — Open [Customer management → Customer emails](https://tradehum.com/users/emails/). Enter a subject and compose the message in Quill. Use Enter for a new line and Enter twice for a blank line. Select text to add emphasis, a list or a full HTTP or HTTPS link. Preview shows the exact email template and the number of active, verified customer accounts including those without plans. Staff, superusers, pending and unverified registrations are excluded. Use Edit message to revise. Only **Send to N customers** queues it. Review the selected report or return to Delivery history. Refresh status checks existing rows. A changed recipient count needs another preview. A signed preview lasts 30 minutes.

**Formatting check** — Paste several paragraphs with a blank line, a bullet and an ampersand. Bold two words. Select Preview email, Edit message and Preview email again. Check that line breaks and emphasis match the original. Stop there for a preview-only check. The test suite below also compares the preview and report HTML with the decoded message sent to a simulated SMTP server, including the plain alternative and recipient envelope.

**Local PC** — Open the isolated `tradehum-notices` folder in VS Code, choose the sibling `trade_ai\web\.venv\Scripts\python.exe` and use a PowerShell terminal in `web`. These temporary variables target the isolated test cluster on 55438. The generated credentials expire when you close this test shell. The tests use synthetic records and a simulated mail backend.

```powershell
$py=(Resolve-Path '..\..\trade_ai\web\.venv\Scripts\python.exe').Path
$env:PYTHONPATH=(Resolve-Path ..\src).Path
$env:PYTHONDONTWRITEBYTECODE='1'
$env:WEB_SECRET_KEY=[guid]::NewGuid().ToString('N')
$env:WEB_ACCOUNT_FINGERPRINT_KEY=[guid]::NewGuid().ToString('N')
$env:WEB_MFA_ENCRYPTION_KEY=(& $py -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())")
$env:WEB_DB_HOST='127.0.0.1'
$env:WEB_DB_PORT='55438'
$env:WEB_DB_USER='platform_bootstrap'
$env:WEB_DB_PASSWORD=(Get-Content -LiteralPath '..\..\trade_ai\data\product_platform\bootstrap-password' -Raw).Trim()
$env:WEB_TEST_DB_NAME='test_th_service_notices'
$env:WEB_DEBUG='1'
$env:DJANGO_SETTINGS_MODULE='config.test_settings'
$env:WEB_WORKER_GATEWAY_ENABLED='0'
$env:WEB_NATIVE_GRANTS_ENABLED='0'
$env:WEB_LIVE_SIGNALS_ENABLED='0'
$env:WEB_NOWPAYMENTS_ENABLED='0'
$env:WEB_BILLING_EMAIL_ENABLED='0'
$env:WEB_IDENTITY_EMAIL_ENABLED='0'
$env:WEB_SIGNAL_FALLBACK_MODE='off'
& $py manage.py test accounts.test_customer_notices portal.test_browser.TemplateBrowserTests.test_customer_email_composer billing.test_trial_schedule billing.test_trial_requests billing.test_background billing.test_billing_delivery portal.test_navigation_delivery team.test_access --noinput --keepdb
$env:DJANGO_SETTINGS_MODULE='config.settings'
$env:WEB_DB_NAME='test_th_service_notices'
$env:WEB_TEST_DB_NAME='test_th_service_ephemeral'
$env:WEB_DEBUG='0'
& $py manage.py check
if ($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
& $py manage.py makemigrations --check --dry-run
if ($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
& $py manage.py collectstatic --noinput
```

Expect OK, no system check issues, no migration drift and a post-processed static manifest. If the isolated database is offline, run `& $py ..\..\trade_ai\web\scripts\local_postgres.py start --bin 'E:\Software\PostgreSQL18\bin'` before testing. To review locally with fixtures, switch back to `config.test_settings`, set `WEB_DEBUG=1`, keep the test database above, and run `& $py manage.py runserver 127.0.0.1:8091`. Sign in as the fixture primary owner. External email remains disabled in this shell.

**Operator equivalent** — In the web service environment under the service account, from the web directory, use a new UUID for one intended announcement. Retain the subject, message, UUID and reviewed count for any retry. The body is read from standard input.

```bash
ref=$(python -c 'import uuid;print(uuid.uuid4())')
python manage.py customer_notice --owner-id "$owner" --reference "$ref" --subject "$subject" < notice.txt
# Optional formatted preview. Use the same --quill flag and input file if sending later.
python manage.py customer_notice --owner-id "$owner" --reference "$ref" --subject "$subject" --quill < operations.json
# Only for an authorized actual send, using the reviewed recipient count
python manage.py customer_notice --owner-id "$owner" --reference "$ref" --subject "$subject" --confirm-count "$count" < notice.txt
python manage.py customer_notice --owner-id "$owner" --reference "$ref" --status
```

Set owner to the primary owner's numeric user ID, subject to the approved subject, and count to the preview total. No SMTP credentials belong in the command. The existing billing email switch, SMTP sender and billing_mail communications job must be active. A send records an immutable notice and recipient rows. The next background pass handles up to 20 messages. Pending rows persist across restarts. For failed or uncertain attempts check the mail provider before further action. An accepted message can still bounce. The page never changes trial deadlines or subscriptions.

## P2 · Worker status after automatic renewal

**Owner check** — Open [Accounts](https://tradehum.com/accounts/) and leave the cards open for at least a minute. An active account needs a fresh runtime heartbeat, a current lease and a published route to show **Listening for signals**. An MT5 login badge or a successful reporting sync alone cannot establish this. The dashboard refreshes automatically. Do not toggle an account or re-pair a server to refresh this status.

**Local verification** — In VS Code, open the isolated `tradehum-journey` folder and select the sibling `trade_ai\web\.venv\Scripts\python.exe`. Use the PowerShell setup in [Customer journey and trial welcome](#p2--customer-journey-and-trial-welcome) through the line setting `WEB_SIGNAL_FALLBACK_MODE`. This starts the local test database if needed, makes the shared Python modules available and disables external operations for the test shell. Run these commands in `web` instead of the marketing test commands.

```powershell
$env:WEB_TEST_DB_NAME = 'test_th_renewal_status'
& $py manage.py test operations.test_credential_rollover.PairedRenewalStatusTests --keepdb --noinput
& $py manage.py test operations.test_credential_rollover operations.test_remote_hosts operations.test_account_configuration operations.test_activity_clock operations.test_runtime_lease operations.test_runtime_controls operations.test_account_access_status operations.test_entry_access operations.test_account_auto_recovery operations.test_account_supervisor operations.test_live_signals operations.test_native_authorization operations.test_host_transfer worker_gateway --keepdb --noinput
$env:WEB_TEST_DB_NAME = 'test_th_renewal_cards'
& $py manage.py test portal.test_browser.TemplateBrowserTests.test_setup_to_listening_without_reloading_accounts portal.test_browser.TemplateBrowserTests.test_process_status_refreshes_without_a_click_or_navigation portal.test_browser.TemplateBrowserTests.test_owner_account_has_no_permission_countdown_on_load_or_poll portal.test_browser.TemplateBrowserTests.test_readable_activity_and_signal_history_for_customer_and_owner portal.test_browser.TemplateBrowserTests.test_account_card_readable_recovery_status_desktop_tablet_mobile --keepdb --noinput
```

The short test is included in the larger suite. It drives the paired host sync after expiry and key changes. The larger suite also checks authorization, recovery and signals. The last command checks live updates in local Chromium, including mobile and desktop. Look for `OK` at the end of each run. A database timeout means the test cluster on port 55438 is unavailable from this shell. A stale report, changed lease epoch or changed policy must never be counted as fresh.

**Deployment** — The Linux worker gateway owns the change. No Windows installation, migration, static assets or web restart is needed. Check current positions, queues and lease health before restarting the gateway and its linked lease service. Verify that both heartbeat timestamps keep advancing through the 45-second freshness window. A pause or missing route must remain visible.

## P2 · Customer journey and trial welcome

**Owner view** — Sign in and open [Customer management → Marketing Analytics](https://tradehum.com/workspace/marketing/#journey). Set the UTC signup dates, source and campaign and select **Apply filters**. Open a campaign name to compare links, then select a content tag to see that link's journey. Clear the tag with the × beside its name. The summary, receipts, costs and spend stay campaign-wide. Team members need Marketing Analytics access.

**Reading the report** — Each milestone counts a customer once, including later activity. An enabled button can be served below the fold. “Button in view” requires half of it in the foreground viewport. This does not establish that a person read it. Browser privacy controls and JavaScript settings can leave gaps. A dash indicates missing pre-release history. Requests and approvals use the stored decisions. Errors count customers who saw a failed submission, including those who later succeeded. The lower panel excludes people who successfully requested a trial or paid. A recorded MT5 addition does not imply a connection or trade.

**Customer view** — After verification, eligible first-time customers see [Packages](https://tradehum.com/billing/offers/) with the configured trial duration, allowance, review process, email notice and paid alternative. Use **Request my free trial** only with an authorized fixture. The expected next view is **Free trial · Pending approval**. The [Free trials queue](https://tradehum.com/users/free-trials/?status=pending) retains the existing owner review step. Neither a visit nor a pending request reserves a slot.

**Local verification** — In VS Code open the isolated `tradehum-journey` folder and select the sibling `trade_ai\web\.venv\Scripts\python.exe` interpreter. Use a fresh PowerShell terminal there. These settings apply only to this shell, select the isolated PostgreSQL test cluster and disable external side effects. Start the test cluster only if it is stopped. Tests create their own temporary website and synthetic users.

```powershell
$py = (Resolve-Path '..\trade_ai\web\.venv\Scripts\python.exe').Path
& $py ..\trade_ai\web\scripts\local_postgres.py start --bin 'E:\Software\PostgreSQL18\bin'
Set-Location web
$env:PYTHONPATH = (Resolve-Path ..\src).Path
$env:WEB_SECRET_KEY = [guid]::NewGuid().ToString('N')
$env:WEB_ACCOUNT_FINGERPRINT_KEY = [guid]::NewGuid().ToString('N')
$env:WEB_MFA_ENCRYPTION_KEY = (& $py -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
$env:WEB_DB_HOST = '127.0.0.1'
$env:WEB_DB_PORT = '55438'
$env:WEB_DB_USER = 'platform_bootstrap'
$env:WEB_DB_PASSWORD = (Get-Content -LiteralPath ..\..\trade_ai\data\product_platform\bootstrap-password -Raw).Trim()
$env:WEB_TEST_DB_NAME = 'test_th_journey_verify'
$env:WEB_DEBUG = '1'
$env:DJANGO_SETTINGS_MODULE = 'config.test_settings'
$env:WEB_WORKER_GATEWAY_ENABLED = '0'
$env:WEB_NATIVE_GRANTS_ENABLED = '0'
$env:WEB_LIVE_SIGNALS_ENABLED = '0'
$env:WEB_NOWPAYMENTS_ENABLED = '0'
$env:WEB_BILLING_EMAIL_ENABLED = '0'
$env:WEB_SIGNAL_FALLBACK_MODE = 'off'
& $py manage.py test marketing billing.test_trial_requests billing.test_trial_schedule billing.test_commercial_browser portal.test_navigation_delivery billing.test_customer_directory --keepdb --noinput
& $py manage.py test billing.tests billing.test_commercial billing.test_public_pages billing.test_card_descriptions accounts team.test_access trading.tests trading.test_catalogue --keepdb --noinput
& $py manage.py test marketing billing.test_trial_requests billing.test_commercial billing.test_customer_directory portal.test_navigation_delivery portal.test_browser.TemplateBrowserTests.test_trial_review_no_capacity_keeps_request_pending portal.test_browser.TemplateBrowserTests.test_trial_server_picker_fits_dialog --keepdb --noinput
$env:DJANGO_SETTINGS_MODULE = 'config.settings'
$env:WEB_DB_NAME = 'test_th_journey_verify'
$env:WEB_TEST_DB_NAME = 'test_journey_ephemeral'
$env:WEB_DEBUG = '0'
& $py manage.py check
& $py manage.py makemigrations --check --dry-run
& $py manage.py collectstatic --noinput
```

Expect `OK` after each suite, no migration drift and a successful static build. Browser examples use test data in `data/product_platform/browser/marketing`. If port 55438 is unavailable, check the isolated cluster. For missing Chromium, install the Playwright browser with `& $py -m playwright install chromium`. If you started the test cluster yourself, stop it after all test runs with `& $py ..\..\trade_ai\web\scripts\local_postgres.py stop --bin 'E:\Software\PostgreSQL18\bin'`. Close this shell to drop temporary environment values.

**Release** — Apply marketing migration 0002 on Linux before loading the new app, collect static files, restart `tradehum_web` and verify the web service, hashed assets, report and pending-trial boundary. No Windows worker, ad or payment changes are required.

## P2 · Individual trial deadlines

**Owner panel.** Open [Free trials → Active](https://tradehum.com/users/free-trials/?status=active) or [Customers → Active trial](https://tradehum.com/users/?trial=active). In local development use the same paths on the local website. Open **Manage trial** beside the intended customer. The owner's customer billing page has the same editor. Check email, plan, start and current end. Choose a day and enter a time in UTC. The preview shows the change. The +2 days shortcut adds a weekend to the current end of an active trial. It never runs automatically. Set the reason and save. Shortening requires a future time. For immediate expiry choose **End trial now**, check the customer again and confirm. No trades are closed and no accounts are deleted by this action. Existing complimentary or team access is separate.

**Email and status.** Refresh the Active or Expired queue to see the most recent change email. Queued means delivery is pending. Accepted by mail server means the sender accepted the message. Inbox delivery remains unconfirmed. A stale edit requires refreshing the current deadline before retrying. A disabled or unverified customer may need account review. Paid renewal grace is separate.

**Equivalent commands.** Open the isolated checkout in VS Code. Select Python: Select Interpreter and choose the sibling web virtual environment. Run these commands from the web folder. In a server shell open the deployed web folder with its Python environment. Replace OWNER and CUSTOMER with the primary owner's username and the exact customer email. Run show first and copy the complete revision, including any spaces. The examples below are alternatives. Each write changes access and queues one real email in production. Use a fresh revision each time.

```bash
python manage.py product_billing_operations --owner OWNER trial-schedule show --customer CUSTOMER
python manage.py product_billing_operations --owner OWNER trial-schedule extend --customer CUSTOMER --revision "REVISION" --end-at "YYYY-MM-DDTHH:MM" --reason "Weekend closure"
python manage.py product_billing_operations --owner OWNER trial-schedule shorten --customer CUSTOMER --revision "REVISION" --end-at "YYYY-MM-DDTHH:MM" --reason "Corrected deadline"
python manage.py product_billing_operations --owner OWNER trial-schedule end --customer CUSTOMER --revision "REVISION" --confirmed --reason "Customer requested cancellation"
```

**Local verification.** From the isolated checkout on this PC, use its own disposable PostgreSQL cluster and the sibling web interpreter. The local start command is needed only if that cluster is stopped. $py holds the interpreter path for this PowerShell session. The first test command checks existing workflows, the second checks the editor and worker release, and collectstatic builds the assets. Stop this test cluster only if you started it. The test runner creates or reuses a separate test database. The schema check should detect no migration drift and the test output should say OK.

```powershell
$py = '..\trade_ai\web\.venv\Scripts\python.exe'
& $py web/scripts/local_postgres.py start --bin 'E:\Software\PostgreSQL18\bin'
& $py web/manage.py check
& $py web/manage.py makemigrations --check --dry-run
& $py web/scripts/test_product.py billing.tests billing.test_trial_requests billing.test_customer_directory --parallel 1 --keepdb
& $py web/scripts/test_product.py billing.test_trial_schedule operations.test_capacity_reservations.ReservationTests.test_owner_ends_trial_immediately_but_physical_slot_waits_for_worker operations.test_capacity_reservations.ReservationTests.test_expired_trial_stops_only_its_worker_and_waits_for_remote_confirmation operations.test_capacity_reservations.ReservationTests.test_offline_trial_release_claim_waits_for_a_concurrent_extension portal.test_browser.TemplateBrowserTests.test_billing_trial_extension_inline_is_owner_only_and_retry_safe portal.test_browser.TemplateBrowserTests.test_extension_request_owner_decision_and_direct_extension portal.test_browser.TemplateBrowserTests.test_extension_modal_motion_focus_scope_and_save portal.test_browser.TemplateBrowserTests.test_active_trial_queue_shorten_then_end portal.test_browser.TemplateBrowserTests.test_extension_modal_paid_deadline_and_ceiling portal.test_browser.TemplateBrowserTests.test_trial_server_picker_fits_dialog portal.test_browser.TemplateBrowserTests.test_trial_review_no_capacity_keeps_request_pending portal.test_browser.TemplateBrowserTests.test_trial_server_picker_searches_all_pages_and_submits_selection --parallel 1 --keepdb
& $py web/manage.py collectstatic --noinput
& $py web/scripts/local_postgres.py stop --bin 'E:\Software\PostgreSQL18\bin'
```

**Release.** Apply operations migration 0049 before starting the updated website and communications processes. Run `python manage.py migrate --noinput` followed by `python manage.py collectstatic --noinput` in the target environment. Reload web and communications code together before making edits. No new settings or Windows worker update. Only test delivery with an authorized test customer.

## P2 · Verified signup measurement

For the web release on Linux, check the deployment from `/opt/tradehum` with the commands below. Run collection and restart only during deployment. Preserve older static hashes for open browser tabs.

```bash
git rev-parse HEAD
sudo -u tradehum .venv/bin/python web/manage.py check
sudo -u tradehum .venv/bin/python web/manage.py migrate --check
.venv/bin/python web/manage.py collectstatic --noinput
systemctl restart tradehum_web
systemctl is-active tradehum_web nginx
curl -fsS -H 'DNT: 1' -o /dev/null -w '%{http_code}\n' https://tradehum.com/register/
curl -fsS -H 'DNT: 1' -o /dev/null -w '%{http_code}\n' https://tradehum.com/ad-measurement/registration/
```

Proceed only on the expected revision and successful checks. Expect active services, HTTP 200 and 204 respectively. These probes check availability and privacy. Use Events Manager to confirm receipt of a new consented, email-verified signup.

Open the P2 worktree in VS Code and select the web interpreter. The following PowerShell commands use the sibling interpreter and an isolated local PostgreSQL cluster on port 55438. If this checkout has its own interpreter, replace `..\trade_ai\web\.venv` with `web\.venv`. See [marketing checks](marketing_analytics.md#verify-in-vs-code) for setup and live verification.

```powershell
..\trade_ai\web\.venv\Scripts\python.exe web\manage.py check
..\trade_ai\web\.venv\Scripts\python.exe web\manage.py makemigrations --check --dry-run
..\trade_ai\web\.venv\Scripts\python.exe web\scripts\test_product.py marketing accounts portal.test_auth_design billing.test_nowpayments billing.test_payments billing.test_payment_providers billing.test_billing_navigation billing.test_trial_requests billing.test_customer_directory --keepdb --parallel 1
..\trade_ai\web\.venv\Scripts\python.exe web\manage.py collectstatic --noinput
```

Expect no check errors, no new migrations, an OK test result and a versioned `marketing/choice.js`. The browser tests intercept the vendor library and never send Meta a simulated conversion. To run just the consent and verified signup checks use `marketing.test_pixel` in place of the test labels. Local preview uses `python web/manage.py runserver 127.0.0.1:8000` with the selected interpreter. Keep the production Pixel ID out of local settings.

## P2 · Customer directory checks

Open the P2 worktree's web folder in VS Code and select the web virtual environment. Use your local test PostgreSQL configuration and a disposable test database. To serve the workspace locally run `python manage.py runserver 127.0.0.1:8000`. Sign in as the owner, open Customer management → Customers and check that the first registration is the newest. Try More filters → Signup source → Facebook together with Free trial → Pending approval. Apply filters, flip the name ordering, try page two when available and use Reset. Dates include both days in UTC.

```powershell
python manage.py test billing.test_customer_directory portal.test_tables portal.test_workspace portal.test_customer_workspaces portal.test_navigation_delivery accounts.test_verification_controls billing.test_billing_navigation billing.test_trial_requests team.test_access portal.test_browser.TemplateBrowserTests.test_customer_directory_filters portal.test_browser.TemplateBrowserTests.test_owner_personal_accounts_and_explicit_customer_workspace portal.test_browser.TemplateBrowserTests.test_directory_package_edit_and_customer_records_navigation portal.test_browser.TemplateBrowserTests.test_extension_modal_motion_focus_scope_and_save portal.test_browser.TemplateBrowserTests.test_extension_request_owner_decision_and_direct_extension portal.test_customer_verification_browser billing.test_commercial_browser.BillingBrowserTests.test_owner_and_customer_billing_journeys --settings=config.test_settings
```

The tests cover filtering, owner permissions, pagination, actions, registration and billing. Expect an OK summary. A missing Chromium executable means the web environment needs `python -m playwright install chromium`. A 400 for a hand-edited link indicates invalid filter or date input. Open /users/ to clear it. A missing picker or stale stylesheet on a deployed server calls for checking the release and collected static manifest.

## P2 · Free trial review

In the isolated P2 checkout open web in VS Code and select the web virtual environment. Use local PostgreSQL test settings and run

```powershell
python manage.py test portal.test_browser.TemplateBrowserTests.test_trial_server_picker_fits_dialog portal.test_browser.TemplateBrowserTests.test_trial_server_picker_searches_all_pages_and_submits_selection portal.test_browser.TemplateBrowserTests.test_owner_reviews_distribution_desktop_and_mobile billing.test_commercial_browser.BillingBrowserTests.test_owner_and_customer_billing_journeys billing.test_trial_requests portal.test_browser.TemplateBrowserTests.test_trial_review_no_capacity_keeps_request_pending portal.test_navigation_delivery --settings=config.test_settings
```

The first group checks Select2 geometry, server selection, first-available and split approval. The other tests cover capacity, access, billing and navigation. Expect 22 passing tests. To check the UI without deciding a live trial, open Customer management → Free trials → Review, inspect the slot count, open Assign server and close with ×. An unavailable server keeps approval disabled. If the old separate search box appears after deployment, verify the deployed template and collected static manifest, then reload the page.

## P2 · Live deployment checks completed

On Linux use `nginx -t` to validate configuration and `systemctl is-active tradehum_web nginx` to verify service state. From a terminal run `curl -sSI -H "DNT: 1" https://tradehum.com/login/` and check the HTTP status. A signed-out request to `/overview/` must redirect to sign-in. The site should return 404 for `/static/staticfiles.json`. Check a real versioned CSS URL from login with `curl -sSI -H "Accept-Encoding: gzip" URL` substituting the full URL. Expect gzip for larger files and immutable cache headers only on hashed files. Missing styles after a release warrant checking the manifest, static file permissions and Nginx include before changing the app.

## P2 · Dashboard delivery verification

Run `python manage.py test portal.test_navigation_delivery --settings=config.test_settings` for scope, ordering and static URL checks. When comparing renders, warm each route once and report the median of five more in a read-only database transaction. Measure network downloads separately.

In VS Code open the web directory in the P2 checkout. Use the web virtual environment and a dedicated local PostgreSQL test database. In the integrated terminal run

```powershell
python manage.py check
python manage.py collectstatic --noinput
python manage.py test portal.test_workspace portal.test_auth_design portal.test_customer_workspaces operations.test_account_access_status billing team marketing accounts --settings=config.test_settings
python manage.py test portal.test_navigation_delivery portal.test_browser.TemplateBrowserTests.test_navigation_feedback_respects_browser_controls --settings=config.test_settings
```

For the Linux public site, run collectstatic with the deployed web environment before restarting tradehum_web. Keep old hashes. Include `/opt/tradehum/deploy/linux/tradehum_static.conf` in the public TLS server only. Ensure Nginx can traverse to and read only the collected public assets. Enable HTTP/2 with the installed Nginx syntax. Leave the private worker gateway alone. Validate with `nginx -t` before reloading. Check a hashed script from the sign-in HTML for HTTP/2, gzip and immutable caching. Verify unversioned URLs revalidate and the manifest is unavailable. Compare owner Overview, Accounts, Packages, Customers, Team management and Marketing Analytics, then check customer Profile and sign-in. Never put a shared cache on authenticated HTML.

## Customer sign-in and Windows capacity checks · 24 December 2026

On a checkout containing this update, open the repository in VS Code, select the web virtual environment, then open PowerShell at the repository root. Use a local development database and a separate test database. Keep existing web/.env private. No new environment values are required.

~~~powershell
Set-Location web
$env:DJANGO_SETTINGS_MODULE = 'config.test_settings'
$env:PYTHONPATH = (Resolve-Path ..\src).Path
$env:WEB_TEST_DB_NAME = 'test_signin_' + [guid]::NewGuid().ToString('N')
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test accounts team marketing portal.test_workspace portal.test_customer_verification_browser portal.test_mfa_recovery_browser portal.test_auth_design portal.test_browser.TemplateBrowserTests.test_identity_signup_verify_and_password_recovery portal.test_browser.TemplateBrowserTests.test_expired_session_and_owner_mfa
.\.venv\Scripts\python.exe manage.py test operations.test_capacity_reservations billing.test_trial_requests billing.test_background billing.test_package_discounts billing.test_payments
~~~

The first command checks Django configuration. The first test group covers authentication, email delivery, permissions, attribution and browser flows. The second exercises reservations, trials, jobs and billing. Expect OK from each group. The temporary path exposes the project Python modules. The generated name reserves a distinct disposable PostgreSQL database. These tests need local PostgreSQL and Playwright Chromium. Test email stays in memory.

For an installed development copy, close the test terminal and use normal development settings. Apply the accounts migration before restarting web, communications, beat and capacity. Collect static assets for a static-server installation. Registration should open Check your inbox promptly. Confirming a new account opens Packages unless there is a saved destination. In Profile → Security, 2FA and backup codes, try cancelling, then pair an app and save backup codes. When the communications worker is unavailable, email delivery can take longer because the web request sends the message directly.

## P2 · 23 December 2026 · Test the conditional gold close

**Local PC.** Open `trade_ai` in VS Code, select `venv\Scripts\python.exe`, then use a PowerShell terminal. The temporary Python path loads the project and its simulated trading fixtures. This check covers the exact text, a price above entry, a qualifying price, expiry, duplicate delivery, a second SELL group and both simulated account modes.

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -B -m unittest -q test_p2_message_replay test_p2_fallback_demo test_p2_fallback_route
```

Expect 39 tests and OK. Import errors usually mean the wrong folder, interpreter or path. The two larger Python commands below now run 328 and 380 tests. The isolated web command runs 56 tests, including two browser tests. No real MT5, payment, email or model calls are needed. All three suites passed. The 39 focused tests also passed from the extracted Windows package. The 10 installer tests passed using mock task scheduling and disposable folders.

```powershell
$env:TRADEHUM_TEST_WORKER_RELEASE=(Resolve-Path -LiteralPath 'data\product_platform\windows-release-19-entry22\92bff6f0b967d6c67e2212563626bf1573e9a4b8b0ff7c2970fe9070eb5ffd84.zip').Path
$env:PYTHONPATH='deploy\windows'
.\venv\Scripts\python.exe -B -m unittest -q test_worker_payload test_worker_setup test_worker_update test_worker_archive
```

**Live server.** Update complete for Linux and the enrolled Windows VPS. The file name above is the verified SHA-256. The host-specific update kit for `9a2d571` was used once and is outside Git. Do not repeat installation or resend an old signal. Check [Windows hosting](https://tradehum.com/controllers/hosting/) for the running release and [Accounts](https://tradehum.com/accounts/) for fresh status and reports. Compare the next new conditional exit in Signal history with actual broker deals. Waiting for a price does not establish a fill. The local PC worker is a separate rollout.

**Payment + email.** No changes or setup.

## P2 · 22 December 2026 · Historical Windows update

**No further restart or installation is needed.** The VPS reported the published cbc1002 digest at 18:10:45 UTC. Both demos resumed listening and reporting. For the next live check, compare a new management instruction with the broker record for each account. See the [handoff](current_project_handoff.md).

### Historical installation record for this VPS only

The cbc1002 kit replaced fd4b5ec and 7ae24f6. The initial attempt timed out after staging while the demos were busy. The operator used the separate `TradeHum-Resume-cbc1002.txt` to restart the staged task during a supervised pause. These steps are retained for audit only.

1. Copy `TradeHum-Update-cbc1002.zip` from the directory above `trade_ai` to the Windows VPS Desktop without extracting it. The outer ZIP hash is `bca13ff4898b263e49d7ee2ff9dd339efaeb98cea61d99e087c343fd4a5e2ffc`.
2. Paste the complete matching `TradeHum-Update-cbc1002.txt` into Windows PowerShell as Administrator on that VPS. Leave MT5 running. At **READY FOR RESTART**, leave PowerShell open and notify the operator. The script waits up to 20 minutes. An identity or hash mismatch means stop and verify the task, archives and assignments. A timeout leaves the release staged.
3. The operator verifies both assigned demos, current reports and position protection, confirms no commands in flight and coordinates a supervised drain via the existing account controls. Never re-pair, kill terminals or delete their history. Check the new live release before restoring the previous running states. The payload digest is `42f7c4a213dd15157476e1c8d9ab2fa5100beb2b9b5b4efbb9b1a13eb3d6fd86`. Agent 1.9 by itself is inconclusive.
4. Confirm both leases, fresh broker reports and protective levels. Check the next naturally arriving instruction in Signal history against broker evidence. A proposal, a receipt or a running process alone cannot establish that the broker acted.

### Local test without orders

Open `trade_ai` in VS Code and select `venv\Scripts\python.exe`. In a new PowerShell terminal the temporary import path makes the project and test fixtures available to Python. No environment file changes are needed. For the quick check run only the replay module.

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -B -m unittest -v test_p2_message_replay
```

Expect 14 tests and OK. They use a temporary journal and fake MT5. For the wider checks use a fresh terminal. The first suite covers parsing, reply ownership and controller behavior. The second covers native checks, retries, recovery and execution fixtures.

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -B -m unittest -q test_p2_message_replay test_p2_account_messages test_p2_fallback_demo test_p2_fallback_route test_p2_trade_group_mode test_p2_provisional test_p2_workflow test_p2_entry_exits test_p2_dec11_signal_repairs test_p2_reviewed_eight_days test_p2_price_target_sequences test_p2_context_entry test_p2_management test_p2_weekly_workflow test_p2_group_capacity_deleted test_p2_management_precision test_p2_exit_conditions test_p2_remaining_workflow test_p2_workflow_binding
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
.\venv\Scripts\python.exe -B -m unittest -q test_p2_management_execution test_p2_management_unsent_stream test_p2_management_unsent test_p2_management_retry test_p2_management_without_entry_proof test_p2_management_audit test_p2_amendment_latency test_p2_entry_stop_recovery test_p2_linked_entries test_p2_account_controller test_p2_compound_exit_sequence test_p2_workflow_execution test_p2_workflow_activation test_p2_december_management test_p2_ordinal_targets test_p2_partial_manual test_p2_product_fix_parity test_p2_native_groups test_p2_native_broker test_p2_controller_stream test_p2_three_groups test_p2_first_signal
```

Expect 320 and 380 tests with OK. In a separate terminal, when the [disposable PostgreSQL cluster](product_platform_commands.md) is running, verify API routing, per-account fallback decisions and delivery with the web interpreter. The runner creates a unique test database with external services disabled.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_fallback_api operations.test_fallback_service operations.test_live_signals portal.test_browser.TemplateBrowserTests.test_readable_activity_and_signal_history_for_customer_and_owner portal.test_browser.TemplateBrowserTests.test_signal_history_filters_and_shows_account_evidence_across_screen_sizes --parallel 1 -v 1
```

Expect 54 tests with OK, including two headless browser tests. They require the project's Playwright Chromium installation. If the cluster is unavailable, check the local test cluster on port 55438. Do not point the tests at the application database. To repeat the 10 installer checks from the isolated worktree, use the Windows test block below with this updated first line.

```powershell
$env:TRADEHUM_TEST_WORKER_RELEASE=(Resolve-Path -LiteralPath '..\trade_ai\data\product_platform\windows-release-19-cbc1002\42f7c4a213dd15157476e1c8d9ab2fa5100beb2b9b5b4efbb9b1a13eb3d6fd86.zip').Path
```

## Website · 23 December 2026 · Meta measurement

See [Marketing Analytics](marketing_analytics.md#verify-in-vs-code) for the web checks, consent flow, isolated browser suite and activation requirements. For a website-only release from /opt/tradehum run `.venv/bin/python web/manage.py collectstatic --noinput` and `systemctl restart tradehum_web` after verifying the revision and migration state.

## Historical procedure · 7ae24f6 · Superseded, do not install

For this specific Windows VPS, copy the previously verified `TradeHum-Update-7ae24f6.zip` from the parent directory of `trade_ai` to the VPS desktop without unpacking it. Paste the contents of the matching `TradeHum-Update-7ae24f6.txt` into Administrator PowerShell there. These private artifacts are outside Git. The supplied ZIP has SHA-256 `9516decb63c1996a16d81d5f4e6c60fedf80dd146973efd08d8cedd9379ed2bf`. The script verifies the two expected demo directories, old task and release, stages a separate generation and waits up to 20 minutes for the account processes to exit. Leave the window open at READY FOR RESTART. Coordinate a brief supervised pause only after readiness, with no commands in flight. Use the existing owner runtime controls and verify the new digest and both original demos before marking the rollout complete. Do not use the empty-server installer, re-pair the host or clear history. A timed-out wait leaves the update staged.

To repeat the Windows tests from the separate worktree, point the temporary release variable at the exact published archive. The staging tests use a disposable scheduler fixture.

```powershell
$env:TRADEHUM_TEST_WORKER_RELEASE=(Resolve-Path -LiteralPath '..\trade_ai\data\product_platform\windows-release-19-7ae24f6\dec2bd0a69589336d505d2151b00b6f5d5babb5d9a34eebe4a44cec2873cc9fd.zip').Path
$env:PYTHONPATH='deploy\windows'
..\trade_ai\venv\Scripts\python.exe -B -m unittest -v test_worker_payload test_worker_setup test_worker_update test_worker_archive
```

In VS Code open the isolated `tradehum-reentry-fix` folder and select the sibling `trade_ai\venv\Scripts\python.exe` interpreter. PowerShell uses the working tree source and fake broker fixtures for this session. These tests do not require account access or environment file changes.

```powershell
$env:PYTHONPATH='src;tests'
..\trade_ai\venv\Scripts\python.exe -B -m unittest -v test_p2_context_entry test_p2_trade_group_mode.GroupExecutionTests.test_three_leg_close_reply_after_older_reentry_parent_removed
..\trade_ai\venv\Scripts\python.exe -B -m unittest -q test_p2_context_entry test_p2_management test_p2_workflow_binding test_p2_workflow_execution test_p2_group_capacity_deleted test_p2_provisional test_p2_controller_stream test_p2_trade_group_mode test_p2_account_controller test_p2_account_messages test_p2_linked_entries test_p2_ordinal_targets test_p2_management_without_entry_proof test_p2_explicit_entry_stop
```

The focused run should end with 13 tests and `OK`. The second command covers the full incident regression selection, including those 13. A failure on a new buy or its details with `P2_REENTRY_COMPLETE_CONTRACT_REQUIRED` reproduces the history fault. That error remains valid for a fresh re-entry with an incomplete contract. After an approved worker rollout, check Accounts → Signal history for a fresh details update and a confirmed close, then match the closed tickets under Trades & reports. Never replay the missed command.

## P2 · Marketing Analytics

To verify the deployed version, [sign in](https://tradehum.com/login/) as the owner and open [Customer management → Marketing Analytics](https://tradehum.com/workspace/marketing/). An empty report is expected before the first measured visit. The filters show UTC dates. From a Linux administrator terminal, these read-only checks verify the release, applied migration, assets and anonymous redirect. Expect `[X] 0001_initial`, HTTP 200 for the CSS and HTTP 302 to login. The redirect alone does not verify an authenticated report.

```bash
cd /opt/tradehum
git log -1 --oneline
sudo -u tradehum .venv/bin/python -B web/manage.py showmigrations marketing
curl -sS -o /dev/null -w '%{http_code}\n' https://tradehum.com/static/marketing/dashboard.css
curl -sS -o /dev/null -w '%{http_code} %{redirect_url}\n' https://tradehum.com/workspace/marketing/
```

See [tracking links, permissions, setup, checks and spend CLI](marketing_analytics.md). The website now needs the marketing app and migration 0001. Recreate the local web containers to mount the app. The campaign report and spend form are under Customer management. Ad budgets and Telegram alerts stay separate.

After a Telegram edit, compare each website URL in the [public channel](https://t.me/s/TradeHumOfficial) with `TELEGRAM_LINKS` in `web/marketing/tracking.py`. The public view can lag behind Desktop. Use `docker compose config --quiet` to check local Compose without displaying private environment settings.

## P2 · Telegram welcome post

In VS Code open `trade_ai` and use the `web\.venv` interpreter. From the repository root, use `docker compose up -d web nginx` for the usual local workspace. Sign in as the primary owner and open **Connections & delivery → [Telegram channel](http://127.0.0.1:8000/controllers/telegram-channel/)**. Read the preview and follow the original post link to compare it. The preview is a fixed copy of the approved text. Later changes to the pin do not automatically change this text.

With no bot configured, **Open draft in Telegram** opens the public channel with the text prepared for a Telegram user who can post there. Check the destination before sending. This manual workflow has no TradeHum delivery receipt. See [Telegram draft links](https://core.telegram.org/api/links#public-username-links).

### Direct posting on the Linux web server

1. Create a separate channel bot using [BotFather](https://t.me/BotFather). Give it only the **Post Messages** permission in @TradeHumOfficial. Leave the private alert bot and signal collector alone.
2. Set `WEB_TELEGRAM_CHANNEL_BOT_TOKEN` privately in the web service environment. Keep it empty in development. During the normal web release run `.venv/bin/python web/manage.py collectstatic --noinput` in `/opt/tradehum` with the service environment loaded and restart the web service. No migration or Windows worker change is needed.
3. Open [Telegram channel](https://tradehum.com/controllers/telegram-channel/) in the owner workspace. Choose **Repost welcome message** and check the public destination. **Cancel** leaves the channel alone. **Publish now** sends one public message without sound using [sendMessage](https://core.telegram.org/bots/api#sendmessage). Follow **View post** and verify the original pin remains.
4. Check the last request before retrying. Telegram can accept a post even if the response is lost. No automatic retry runs. A refreshed page and a minute between requests protect against duplicate submissions.

The equivalent command uses the same primary owner check, revision, cooldown and audit. From `/opt/tradehum` in the web service environment, replace the two placeholders below. Run the preview first. Only the second command publishes publicly.

```sh
.venv/bin/python web/manage.py repost_telegram_welcome --owner-id <primary-owner-id>
.venv/bin/python web/manage.py repost_telegram_welcome --owner-id <primary-owner-id> --publish-revision <revision-from-preview>
```

### Local verification

Use the [isolated test cluster](#customer-emails-before-advertising) and its loopback port. In a fresh PowerShell terminal at the repo root, these temporary settings point to that cluster and the installed Chromium test browser. The Django check validates configuration. The tests use simulated responses and cover the owner page, mobile layout, confirmation, CLI, failure handling and private alert isolation.

```powershell
$env:TRADEHUM_TEST_CLUSTER_PORT='45438'
$env:PLAYWRIGHT_BROWSERS_PATH='C:\Users\ajayg\AppData\Local\ms-playwright'
.\web\.venv\Scripts\python.exe -B web/manage.py check --settings=config.test_settings
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_telegram_channel operations.test_notifications portal.test_browser.TemplateBrowserTests.test_telegram_welcome_draft_on_mobile portal.test_browser.TemplateBrowserTests.test_telegram_welcome_review portal.test_browser.TemplateBrowserTests.test_owner_can_configure_capacity_alerts_on_desktop_and_mobile --parallel 2 -v 1
```

Expect a clean check and an OK test result. Stop the isolated cluster only if you started it for this run. The regular application database, real trading, billing and live channel are outside these tests.

## P3 local experiment

Open [P3.cmd](../P3.cmd) or run `.\venv\Scripts\python.exe -m p3 report`
from trade_ai. [Local controls, CLI equivalents and tests](p3_demo.md).
During recording use `.\venv\Scripts\python.exe -m p3 check --lots 0.05`
to check the smaller size without ordering. For 0.20 use
`.\venv\Scripts\python.exe -m p3 check --lots 0.20`. Use
`.\venv\Scripts\python.exe -m p3 reconcile` to check fills without submitting.
Every demo pair requires its own confirmation. The recorder never trades.

## Private Telegram alerts

### Local PC

Open `trade_ai` in VS Code and select `web\.venv\Scripts\python.exe`. With Docker Desktop running, use `docker compose up -d web nginx` at the repository root for the owner UI. Open [Notification settings](http://127.0.0.1:8000/controllers/notifications/) under **Connections & delivery**. For a local delivery test use a separate test bot and only your own private IDs. A test reaches everyone saved for the selected method.

To run the automated tests, start the isolated PostgreSQL cluster as described in [Customer emails before advertising](#customer-emails-before-advertising). In a new PowerShell session, the port points the test runner to the loopback database. These tests use simulated Telegram responses and captured mail. If running inside a sandbox with a different browser cache, set `$env:PLAYWRIGHT_BROWSERS_PATH='C:\Users\ajayg\AppData\Local\ms-playwright'` for the installed project browser on this PC.

```powershell
$env:TRADEHUM_TEST_CLUSTER_PORT='45438'
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_notifications operations.test_capacity_reservations operations.test_group_placement billing.test_trial_requests billing.test_background portal.test_browser.TemplateBrowserTests.test_owner_can_configure_capacity_alerts_on_desktop_and_mobile --parallel 3 -v 1
Remove-Item Env:TRADEHUM_TEST_CLUSTER_PORT
```

Expect `OK` for private recipient validation, retries, removals, migration, owner permissions, customer mail and desktop/mobile settings. With the isolated test database environment loaded, `.\web\.venv\Scripts\python.exe -B web/manage.py makemigrations operations --check --dry-run --settings=config.test_settings` checks model and migration agreement without writing files. Expect “No changes detected”. Stop only the test cluster started for this run. If Playwright cannot launch Chromium, install the matching browser for the selected interpreter.

### Live server

1. Deploy the same release to all Linux web and alert processes. Pause old alert consumers before migrating. In the configured service environment, run `cd /opt/tradehum`, then `.venv/bin/python web/manage.py migrate --noinput`. Operations migration 0048 keeps a valid private ID, binds eligible queued deliveries to it and disables invalid or shared destinations. Reload the web and billing/notification processes together. No Windows change is needed.
2. Keep the existing `WEB_CAPACITY_TELEGRAM_BOT_TOKEN` in the private service environment. Reload the web and alert processes if it changes. Each trusted recipient must open the bot privately and press **Start**. [Telegram bot introduction](https://core.telegram.org/bots#how-do-bots-work)
3. As owner, open **Connections & delivery → [Notification settings](https://tradehum.com/controllers/notifications/)**. Check the bot token status. Enter the verified numeric Telegram user IDs, one per line, up to 20. Review the IDs carefully because trial alerts can include customer emails. Group and channel IDs, duplicates and usernames are rejected.
4. Turn on **Send Telegram alerts** and choose **Save settings**. Saving can queue open hosting shortages for newly added recipients. Removing a recipient stops unsent alerts. Messages in flight or already accepted cannot be recalled.
5. **Send Telegram test** sends one fixed private message to each saved recipient. Check that the acceptance count matches the list, then confirm receipt separately. For partial failures check the indicated recipient positions, IDs, blocked bot status and whether each person pressed Start. Refresh and review before retrying a stale revision.

The equivalent owner CLI commands below run from `/opt/tradehum`. Substitute the active owner username, current revision from `show`, and verified private IDs. The output includes private destinations. The save example replaces the entire list and retains owner email. Repeat `--recipient` for every extra email and `--chat` for every Telegram user. Omitted recipients are removed and omitted methods disabled. Add `--confirm-removal` only after checking the full list. Use the new revision for tests. The final two commands contact real recipients.

```bash
.venv/bin/python web/manage.py product_notification_settings show --owner OWNER
.venv/bin/python web/manage.py product_notification_settings save --owner OWNER --revision REVISION --enable-email --recipient EMAIL --enable-telegram --chat PRIVATE_ID_1 --chat PRIVATE_ID_2
.venv/bin/python web/manage.py product_notification_settings telegram --owner OWNER --revision NEW_REVISION
.venv/bin/python web/manage.py product_notification_settings email --owner OWNER --revision NEW_REVISION
```

### Payment + email

Only hosting, distribution and free-trial owner alerts use this list. Customer receipts, approval and setup emails and payment handling have separate delivery rules. The public Telegram channel has no role here.

## Customer help and tutorial publishing

### Local PC

Open the repository folder `trade_ai` in VS Code and select `web\.venv\Scripts\python.exe` for the test runner. The media lives outside Git. Open `..\TradeHum-Media\Preview.html` in a browser. The ten MP4s, matching JPGs, English SRTs, YouTube titles and descriptions, and Telegram drafts use matching numbers. Keep the three media folders next to the preview. `..\TradeHum-Studio` holds the offline production tools and demo captures.

For regression checks use the disposable database instructions in [Customer emails before advertising](#customer-emails-before-advertising). Set the temporary port to match the isolated test cluster. This run used the following commands at the repository root.

```powershell
$env:TRADEHUM_TEST_CLUSTER_PORT='45438'
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py portal.test_help_center portal.test_home billing.test_public_pages billing.test_website_policies portal.test_workspace portal.test_customer_workspaces billing.test_trial_requests billing.test_commercial_browser --parallel 3 -v 1
Remove-Item Env:TRADEHUM_TEST_CLUSTER_PORT
```

Expect `OK`. The browser tests use local fixtures for search, navigation, posting links and loading an embedded player. A missing Chromium executable means the test interpreter needs its Playwright browser installed. Stop only the test cluster started for this run.

To preview the app in the configured development stack, run `docker compose up -d web nginx` in `trade_ai`. Compose runs migrations before the web service and reads static files from source. If web was already running, use `docker compose restart web` to pick up the new URLs. Open [Help Center](http://127.0.0.1:8000/help/guides/) and search for “invoice”. The signed-in [owner editor](http://127.0.0.1:8000/workspace/tutorials/) accepts public channel handles and individual YouTube links. A customer must see access denied there.

### Live server

Deploy via the normal Linux release process. From `/opt/tradehum`, with the configured service environment, run `.venv/bin/python web/manage.py migrate --noinput` to create the publication table and `.venv/bin/python web/manage.py collectstatic --noinput` for search and player assets. Reload the web service. An undefined publication table means migration 0041 has not run. No Windows change is needed.

1. Confirm that `/help/guides/` and a written lesson open while signed out. Check the current public support address under **Website pages**.
2. Follow the local `Upload-guide.md`. Upload matching MP4s, thumbnails and optional subtitle files to the TradeHum channel, with embedding allowed.
3. Sign in as owner. In **Website pages → Help Center videos and Telegram channel** paste links at `/workspace/tutorials/` and publish. A stale form must be reloaded. Saving a blank field removes that link.
4. Check the right lesson plays while signed out. If YouTube blocks embedding, check video visibility and embedding permissions. Review the Telegram drafts after the site links are live.

### Payment + email

No billing configuration, real payments or outgoing messages are needed. Billing screenshots use examples. Check current terms and the approval and waitlist email rollout before promotion.

## Customer emails before advertising

### Local PC

In VS Code open `trade_ai`, select `web\.venv\Scripts\python.exe` and open PowerShell at the repository root. Use the existing isolated development cluster only. No production credentials or real payments are needed. If that cluster already runs on 55438, skip the alternate port and start/stop commands. This run used 45438 because Windows refused port 55438. The temporary environment variable applies only to the test runner in this shell.

```powershell
& 'E:\Software\PostgreSQL18\bin\pg_ctl.exe' -D 'data\product_platform\postgres' status
# Only when this specific test cluster is stopped and port 45438 is free
& 'E:\Software\PostgreSQL18\bin\pg_ctl.exe' -D 'data\product_platform\postgres' -l 'data\product_platform\postgres.log' -o '-h 127.0.0.1 -p 45438' -w -t 240 start
$env:TRADEHUM_TEST_CLUSTER_PORT='45438'
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_trial_requests operations.test_capacity_reservations operations.test_notifications accounts.test_customer_email_flow accounts.test_identity operations.test_group_placement operations.test_fleet_scale billing.test_background billing.test_nowpayments accounts.test_mail_check accounts.test_verification_controls billing.test_billing_delivery billing.test_commercial portal.test_queue_badges --parallel 3 -v 1
Remove-Item Env:TRADEHUM_TEST_CLUSTER_PORT
# Stop only the test cluster you started for this run
.\web\.venv\Scripts\python.exe -B web/scripts/local_postgres.py stop --bin E:\Software\PostgreSQL18\bin
```

Expect `OK` and destruction of the isolated databases. The suite exercises signup, trial decisions, verified payment fixtures, placement, mail retries, owner queues and concurrency. It uses captured mail and requires the project test browser. For local UI checks with Docker running, use `docker compose up` in `web` and [local sign-in](http://127.0.0.1:8000/login/).

### Live server

1. Deploy the reviewed web code and templates through the usual release process. Reload the running web, capacity and communications processes together. Check [Billing processing](https://tradehum.com/billing/processing/) for successful capacity and notification jobs. No new environment variable, schema change, static asset or Windows worker installation is required.
2. Sign in as owner at [TradeHum](https://tradehum.com/login/). Under **Connections & delivery** open [Email connection check](https://tradehum.com/controllers/email-check/) and select **Check email connection**. Expect “The email connection is working.” The equivalent command in the configured service environment is `/opt/tradehum/.venv/bin/python /opt/tradehum/web/manage.py product_email_check`. Locally use `.\web\.venv\Scripts\python.exe -B web/manage.py product_email_check`. A pass means SMTP authentication worked and zero messages were sent. Check the sender, TLS and credentials for failures.

### Payment + email

Use two inboxes you control. Rehearse the capacity shortage on an isolated staging fleet with sandbox billing. Leave active customer machines and live payment settings alone.

1. [Register](https://tradehum.com/register/) with the trial inbox. Check the verification email and verify the address. Signup alone should reserve zero slots.
2. In [Packages](https://tradehum.com/billing/offers/) request a free trial. Confirm the pending email arrives. In [Free trials](https://tradehum.com/users/free-trials/) check **Pending**. Check [Capacity alerts & reservations](https://tradehum.com/controllers/capacity/) for zero trial reservations. The clock has not started.
3. In **Free trials** choose **Review** then **Approve & auto-assign** when there is room. Check the **Active** filter, the allocation and the inbox for the start, expiry and Add account link. A failed approval leaves the request pending.
4. On staging, sign up with the second inbox and settle a sandbox package that cannot yet fit. Leave the account form unopened. Expect one waiting email. Find the subscriber in **Servers & waiting customers**. Follow the [Connection guide](https://tradehum.com/controllers/hosting/guide/) on that environment to bring sufficient new capacity online. Check the subscriber’s own reserved count. A partially available package must keep waiting.
5. Confirm one access email arrives and opens Add account after sign-in. If details were submitted earlier, check **Account setup requests** and the separate connection result instead. On the owner capacity page see **Hosting requests** for mail status. Queued means processing is outstanding. Accepted by mail server means the provider accepted the handoff. Verify the inbox and spam folder before advertising. Never blindly retry an unconfirmed send.

## P1 R2 source audit

**Local PC** · [Rules and results](p1_source_audit.md). Already run.
VS Code PowerShell at trade_ai with the existing venv activated. No MT5,
configuration changes, account switching, download, P2/P3 commands or
new ID required. To check the local published report and view results:

```powershell
python -m trading_app.services.source_audit inspect
```

Expect `R2_DEVELOPMENT_ONLY_NO_PROMOTION verified controls 908 TP1 5 share 60`.
Example: V05_retest 133 signals, 126 fills, first 37/53/36 (TP1/SL/unknown),
81 paired, −144.32/−14.34 USD. A dash means no comparison. Net 2/3 = same
entries fully resolved for both groups. V24_break and channel_touch/wait
are **not** source instructions. [All settings on identical entries](p1_source_audit.md#same-entries-across-all-target-settings)
can differ from this CLI, which pairs only within the selected distance.

Optional views. `--tp1` takes 4, 5, 6; `--percent` takes 60, 70. Side/period
breakdowns are only available at the default 5/60. No data is rewritten.

```powershell
python -m trading_app.services.source_audit inspect --tp1 4 --percent 60
python -m trading_app.services.source_audit inspect --tp1 4 --percent 70
python -m trading_app.services.source_audit inspect --tp1 5 --percent 70
python -m trading_app.services.source_audit inspect --tp1 6 --percent 60
python -m trading_app.services.source_audit inspect --tp1 6 --percent 70
python -m trading_app.services.source_audit inspect --side LONG
python -m trading_app.services.source_audit inspect --side SHORT
python -m trading_app.services.source_audit inspect --side early
python -m trading_app.services.source_audit inspect --side later
```

Optional tests: first command is the focused subset of the second.
Regression total = 323 + 29, not 26 + 323 + 29.

```powershell
python -m unittest tests.test_source_audit -v
python -m unittest tests.test_public_gold tests.test_s05_channels tests.test_s01_extension tests.test_s01_evidence tests.test_s01_comparison tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_strategy_shapes tests.test_s05_structure tests.test_s05_stops tests.test_playbook_screen tests.test_source_retest tests.test_sweep_retest tests.test_s05_trend tests.test_source_audit
python -m unittest discover -s tests -p test_decision_episode_tick_outcomes.py
python -m pip check
```

For reproducibility **only where R2 is absent** and the exact local R1,
R1b, R1c, verified charts, daily reference and quote cache exist:
`python -m trading_app.services.source_audit run` builds all plans once.
Do **not** run again here. Output: `data/research/xauusd/source_retest/gold-r2-01`.
A missing or changed parent must stop inspection. Preserve originals;
check the working folder and local archives instead of deleting results.
These private artifacts are not included in a Git clone.

**Live server** · None. **Payment + email** · None.

## P1 S05.3 breakout versus trend

**Local PC** · [Results](p1_s05_trend.md#results). Already run.
VS Code, root trade_ai, select the existing venv interpreter in the
status bar. Activated PowerShell. No MT5, .env, P2 or P3 steps.
To verify saved evidence and recompute the comparison (no network):

```powershell
python -m trading_app.services.s05_trend inspect
```

Expect `S05.3 PARK_INSUFFICIENT_COVERAGE` and pooled counts
`416 407 271 246 118 130 -4.88`. Park is a research decision, not an
installation failure. The rates describe first moves, not profitable trades.

Optional local checks (13 focused; 297 broader including those 13):

```powershell
python -m unittest tests.test_s05_trend -v
python -m unittest tests.test_public_gold tests.test_s05_channels tests.test_s01_extension tests.test_s01_evidence tests.test_s01_comparison tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_strategy_shapes tests.test_s05_structure tests.test_s05_stops tests.test_playbook_screen tests.test_source_retest tests.test_sweep_retest tests.test_s05_trend
python -m pip check
```

Only for a fresh authorized local research setup missing this study:
`python -m trading_app.services.s05_trend fetch` downloads/verifies
72 public monthly pairs for 2010–15 only. With the verified archive
and **no existing output**, `python -m trading_app.services.s05_trend run`
creates `data\research\xauusd\s05_trend\gold-s05-3-01` once.
Already exists → inspect. Catalog, integrity or capacity error → stop;
check original files and dates, don't replace the series or delete evidence.
Setup import error → check VS Code's selected interpreter and editable install.

**Live server** · No steps. **Payment + email** · No steps.

## P1 R1c swing retest

**Local PC only** · [Meaning and results](p1_sweep_retest.md#findings).
Already built. From the VS Code trade_ai root, existing venv activated;
no MT5, new login, .env change or broker switch. To see the results:

```powershell
python -m trading_app.services.sweep_retest inspect
```

Expect `R1C_DEVELOPMENT_ONLY_NO_PROMOTION reproduced: 328` and side
tables. V21_swing = earlier H1 peak/trough. V21_high = old repeated
control. V05_retest = M15 range, M5 sweep and later rejection.
`joint` counts groups finished under both target plans; net2/net3 are
simulated USD for these groups, not all signals. Unknowns are not zeros.
The last section pairs the same opportunities across different rules.
`insufficient` is a research result, not a failed command.

Optional sensitivity and regression checks:

```powershell
python -m trading_app.services.sweep_retest inspect --tp1 4 --percent 70
python -m unittest tests.test_sweep_retest -v
python -m unittest discover -s tests -p test_decision_episode_tick_outcomes.py
python -m pip check
```

TP1 accepts 4, 5 or 6; percent 60 or 70. Matched clocks and stress
only for primary 5/60. Expect 12 and 29 tests OK and no broken requirements.
Broader offline regression used for this change (284 including the 12):

```powershell
python -m unittest tests.test_public_gold tests.test_s05_channels tests.test_s01_extension tests.test_s01_evidence tests.test_s01_comparison tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_strategy_shapes tests.test_s05_structure tests.test_s05_stops tests.test_playbook_screen tests.test_source_retest tests.test_sweep_retest
```

Only for a missing R1c artifact on a PC with the original verified
gold-r1-01, quotes-01 and matching development sources:
`python -m trading_app.services.sweep_retest run`. Do not repeat on
this PC. Output: `data\research\xauusd\source_retest\gold-r1c-01`.
Already exists → inspect; missing or different sources → restore original
local inputs; reconciliation error → stop and check artifacts. Never
delete prior evidence or collect new data as a replacement.

**Live server** · No steps. **Payment + email** · No steps.

## P1 R1 source retest

**Local PC only** · [Rule and results ledger](p1_source_retest.md) ·
[file map](project_file_map.md#p1-r1-source-retest). VS Code, repository root
`trade_ai`, existing activated venv. No MT5, .env edits, login or broker switch.

**Use R1b for the other rules**, [R1c for V21 and V01](#p1-r1c-swing-retest).
Skip the first-pass M5 controls. Already run; nothing
needs collecting. The second command shows how missing trades affect
the totals and prints the H4 context of each V18 entry.

```powershell
python -m trading_app.services.source_frames inspect
python -m trading_app.services.source_frames risk
```

Default 5-unit TP1, 60% of the lot, two **and** three legs. Read-only:
verifies saved files and rebuilds the summaries. Expect
`R1B_REPLACES_M5_DEVELOPMENT_ONLY_NO_PROMOTION`, 2092 paths and 79 S05 cases.
`risk` also checks the original development M1 inputs, only for 5/60.
It assumes the last provable stop plus one tick of adverse slippage on
unknown legs, NOT that those stops actually fired. First three result
columns after fills are TP1, initial stop and unknown first events.
`matched2` compares old fixed and chart stops using two legs; `joint`
compares two and three legs with the chart stop. The two denominators
can differ. Cash columns are simulated USD totals, not a balance.
A dash means no comparable settlement. Don't add the rows.

Optional: inspect another precomputed scenario and run synthetic tests:

```powershell
python -m trading_app.services.source_frames inspect --tp1 4 --percent 70
python -m unittest tests.test_source_retest -v
```

`--tp1`: 4, 5, 6. `--percent`: 60, 70. Use the full JSON for all
settings, earlier/later and side breakdowns, pending decisions and runners:

```powershell
$r = Get-Content -Raw 'data\research\xauusd\source_retest\gold-r1b-01\report.json' | ConvertFrom-Json
$r.results.V18_inside.profiles.'5_60' | ConvertTo-Json -Depth 8
$r.results.V18_inside.all_settings | ConvertTo-Json -Depth 5
$r.results.S01_D.profiles.'5_60' | ConvertTo-Json -Depth 8
$r.results.S01_D.primary_by_group | ConvertTo-Json -Depth 8
$r.results.PIN.resolutions
$r.flags
```

JSON money values are **cents**. Example: `2_5_60` = two targets, TP1 at
5 price units, close 60% there. `all_settings` uses only groups resolved
at every setting; `profiles` uses the comparable pairs for each setting.

Optional wider P1 regressions (the tick suite needs discovery for its
sibling test helper):

```powershell
python -m unittest tests.test_public_gold tests.test_s05_channels tests.test_s01_extension tests.test_s01_evidence tests.test_s01_comparison tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_strategy_shapes tests.test_s05_structure tests.test_s05_stops tests.test_playbook_screen tests.test_source_retest
python -m unittest discover -s tests -p test_decision_episode_tick_outcomes.py
python -m pip check
```

**Build reference only**, not another required step. On a machine with
the exact approved local P1 archives and **no** R1 result,
`python -m trading_app.services.source_retest run` builds the ignored
`quotes-01` cache if absent, runs all settings and writes `gold-r1-01`
once. Only after that, if R1b is absent, `python -m trading_app.services.source_frames run`
builds the corrected study once. It requires the same R1 report and path
hashes. Old controls only: `python -m trading_app.services.source_retest inspect`.
Cache preparation alone: `python -m trading_app.decision_episodes.source_quotes`.
An existing result means use inspect; missing or different hashes mean
stop and check the input version. Do not delete, rename or replace data,
point to P2, or use a new ID to bypass the guard.

**Live server** · No commands. **Payment + email** · No commands.

## P1 entry research

**Local PC** · [Evidence and proposed comparisons](p1_entry_research.md)
· [map](project_file_map.md#p1-entry-research). Research only. No new CLI,
configuration, data download or run required. In VS Code, open the note
with Markdown preview (Ctrl+Shift+V). If you want to inspect the prior
results, the existing read-only [S05.2 structure](#p1-s052-structure)
and [S05.2a stops](#p1-s052a-stops) commands below apply to their saved
artifacts only. They do **not** run S05.3, S06 or S07a.

**Live server** · Nothing to deploy. **Payment + email** · No action.

## P1 S05.2a stops

**Local PC** · [Design and results](p1_s05_stops.md) ·
[file map](project_file_map.md#p1-s052a-stops). Open `trade_ai` in VS Code,
existing venv interpreter selected and activated. No MT5 login, service,
configuration, extra dependencies or P2 action.

```powershell
python -m trading_app.services.s05_stops inspect
```

Read-only check of saved pairs and summary. Expect
`DEVELOPMENT_COMPARISON_ONLY 77 original clocks, 79 rule cases`.
Two decisions belong to more than one rule. TP1, SL and unknown are
first events among all structural fills. USD columns use **only** pairs
with both outcomes settled. Wider counts filled cases with more than
5.00 stop distance. A dash means no comparable cash outcome.

For the breakout detail including mean R (result divided by initial risk):

```powershell
$stops = Get-Content 'data\research\xauusd\s05_stops\gold-s05-2a-01\report.json' -Raw | ConvertFrom-Json
$stops.by_rule.break_now | ConvertTo-Json -Depth 5
```

Optional tests: 12 new cases first. The next two commands include these
12 in 251 total targeted tests. Small artificial chart counts are fixtures.

```powershell
python -m unittest tests.test_s05_stops -v
python -m unittest tests.test_public_gold tests.test_s05_channels tests.test_s01_extension tests.test_s01_evidence tests.test_s01_comparison tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_strategy_shapes tests.test_s05_structure tests.test_s05_stops
python -m unittest discover -s tests -p test_decision_episode_chart.py
python -m pip check
```

**Fresh output only, not a step to repeat on this PC.** Requires the
original, exact S05.2 native archive as well as the bound development
charts and quotes. No arbitrary ID. Decode is offline and takes minutes.

```powershell
python -m trading_app.services.s05_stops run
```

Existing output: use inspect. Changed source, clocks or fixed outcomes:
stop; do not substitute a regenerated reference or bypass the hash check.
Do not start an MT5 terminal or use P2 to repair missing inputs.

**Live server** · No commands. **Payment + email** · None.

## P1 S05.2 structure

**Local PC** · [Protocol, worked examples and results](p1_s05_structure.md)
· [files](project_file_map.md#p1-s052-structure). Already completed.
Use VS Code in `trade_ai`, existing venv selected and activated. No
terminal login, P2 action, install, new ID or configuration change.

```powershell
python -m trading_app.services.s05_structure inspect
```

Checks both saved studies and rebuilds summaries from their event files.
Expect 77 unique native decisions (57 settled, 17 unresolved, 3 no fill);
sweep 169/352 STOP, four other entry rules INSUFFICIENT. Research
decisions are not command errors. To check the immediate breakout control
(the `retest` row compares against it), run this optional read-only block:

```powershell
$study = 'data\research\xauusd\s05_structure\gold-s05-2-01'
$charts = Get-Content "$study\charts\report.json" -Raw | ConvertFrom-Json
$retest = $charts.results.public.retest
"Breakout close: $(($retest.paired + $retest.control) / 2) favorable of $($retest.paired)"
$native = Get-Content "$study\native\report.json" -Raw | ConvertFrom-Json
$native.results.by_rule.break_now | ConvertTo-Json -Depth 5
```

Expect 391/722 favorable first; 14 native decisions, 10 TP1, 11 settled.
The control score is favorable minus adverse on the paired sample.
`settled_only_cents` excludes unresolved groups; not portfolio returns.

Tests: first line runs the new 22 alone. The next two together cover 239
including those 22. Discovery is needed for the chart fixture imports.

```powershell
python -m unittest tests.test_s05_structure -v
python -m unittest tests.test_public_gold tests.test_s05_channels tests.test_s01_extension tests.test_s01_evidence tests.test_s01_comparison tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_strategy_shapes tests.test_s05_structure
python -m unittest discover -s tests -p test_decision_episode_chart.py
python -m pip check
```

**Reproduction only; do not repeat on this PC.** Write-once offline
studies require the original P1 development protocol and local inputs.
Charts need the verified 120 public months and prior ICMarkets M1;
native needs the specific ICMarkets April–July 2026 M1 and 64 tick
chunks, not an account. No new data download. The quote replay takes
several minutes. One completed part cannot overwrite the other.

```powershell
python -m trading_app.services.s05_structure charts
python -m trading_app.services.s05_structure native
```

Existing output: use inspect. Missing inputs: restore the original
authorized P1 snapshot. Do not substitute a P2 feed. Changed hash or
reconciliation error: stop, preserve originals, investigate.

**Live server** · No commands. **Payment + email** · Unchanged.

## P1 S05 channels

**Local PC · 4.3A + Batch 2** · [Results and worked example](p1_s05_channels.md)
· [files](project_file_map.md#p1-s05-channels). Already run here.
Open `trade_ai` in VS Code with the existing venv interpreter and
activated PowerShell. No new installation, manual ID, MT5, broker,
background task, P2 action or `.env` change. **Nothing must be rerun.**
To verify the saved result and display it offline:

```powershell
python -m trading_app.services.s05_channels inspect
```

Expect `STOP_NO_STABLE_IMPROVEMENT`, external 1,759 / 1,934 paired,
168 confirmations, touch 49.6%, wait 51.2%, scores −13 vs 4. STOP
is the study's conclusion, not a software failure. Wait skips count
as zero, not wins. ICMarkets 28 confirmations are separate. The command
checks file hashes and rebuilds the summary from saved contacts. To
recheck all source months separately:

```powershell
python -m trading_app.services.public_gold_history inspect
```

Expect paired 5,260,320; stale 1,718,098; crossed 0; kept 3,542,222.
This reads all 240 compressed files. No downloading on either inspect.

**Optional verification.** First command runs the 32 new tests only;
the next two together cover all 217 tested cases, including those 32.
Use discovery for chart tests so sibling fixture imports work. A tiny
synthetic run with 200 minutes and zero contacts during tests is normal.

```powershell
python -m unittest tests.test_public_gold tests.test_s05_channels -v
python -m unittest tests.test_public_gold tests.test_s05_channels tests.test_s01_extension tests.test_s01_evidence tests.test_s01_comparison tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_strategy_shapes
python -m unittest discover -s tests -p test_decision_episode_chart.py
python -m pip check
```

**Fresh data workspace only, not a step to repeat on this PC.**
The first command downloads missing public months (network, ≥2 GB free
reserve) and verifies completed pairs on resume. The second also needs
the existing protocol-bound ICMarkets development M1 source, not a
terminal. A code-only clone lacks those local inputs. It never replaces
the existing `gold-s05-01` directory.

```powershell
python -m trading_app.services.public_gold_history fetch
python -m trading_app.services.s05_channels run
```

If interrupted during fetch, resume the same command when the connection
and disk allow it. Respect provider rate limits. Missing private inputs:
restore the original local research snapshot, do not substitute P2 data.
Existing output: use `inspect`. Hash mismatch or inconsistent summary:
stop and investigate, never delete results or bypass checks. Paths:
`data/raw/public/xauusd/dukascopy-m1-2016-2025-01` and
`data/research/xauusd/s05_channels/gold-s05-01` (ignored by Git).

**Live server** · No commands. **Payment + email** · No action.

## P1 S01 extension

**Local PC · 4.3** · [Protocol and results](p1_s01_extension.md) ·
[functions](project_file_map.md#p1-s01-extension). Open `trade_ai`
in VS Code, select the existing venv interpreter and use activated
PowerShell. No settings changes, login, collector or broker commands.
**Nothing to start.** View the saved sample counts and present status:

```powershell
python -m trading_app.services.s01_extension inspect
```

Expect D 343 / 349, repeated 76 / 91, `Count gate: PASS`, then
`PARK_S01 | missing separate quotes | no extension P&L`. This checks
the saved manifest and report hashes and whether the fixed request is
present, not the integrity of an unadmitted future export. Screen report:
`data\research\xauusd\s01_extension\icmarkets-xauusd-s01-extension-01\screen\report.json`.
Results and quote archives are ignored by Git.

Optional: reproduce the duplicate-day import check (not a trade replay)
and run the 32 new tests. Look for 1,379 matched candles, 35 required
minutes, no failed minutes and `OK`. No order in any command below.

```powershell
python -m trading_app.services.s01_extension verify-day
python -m unittest tests.test_s01_extension -v
```

Optional related regression checks (146 + 29) and dependencies:

```powershell
python -m unittest tests.test_s01_evidence tests.test_s01_comparison tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_sweep_outcomes tests.test_strategy_shapes
python -m unittest discover -s tests -p test_decision_episode_tick_outcomes.py
python -m pip check
```

**Reference only · not additional steps today.** The count was already
published with `python -m trading_app.services.s01_extension screen`.
On a new checkout only, that command requires the original P1 protocol,
shapes-02 and pinned M1 datasets. Each stage is write-once; if it exists
use `inspect`, not a new ID. No extension export is currently available.

A separate authorized source must supply the native daily `request.json`,
`chunks/YYYY-MM-DD/manifest.json` and `ticks.jsonl.gz` layout under
`data\raw\mt5\xauusd\tick_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-s01-20240101-20251228-01`.
The existing P1 `mt5_tick_history_collect` format, ICMarkets-Demo Standard,
2024-01-01 through 2025-12-28 inclusive, seasonal audit
`icmarkets-xauusd-standard-tick-time-01`, is required. No renaming a
different source. Do **not** point collection at P2, change MT5 accounts
or edit the shared .env. Do not run these two commands until authorized
history exists. Check the first finishes with 518 admitted dates before
the second. Each reads the full archive and can take considerable time.

```powershell
python -m trading_app.services.s01_extension admit
python -m trading_app.services.s01_extension replay
```

Missing export, missing dates, a mismatched feed or confirmation,
changed receipt, or missing admission manifest = stop. Do not bypass
with another folder or replace the frozen inputs. A successful replay
prints settled/fills, simulated USD, D minus B and research decisions.
JSON amounts are cents. No result authorizes trading.

**Live server** · No commands. **Payment + email** · Unchanged.

## P1 S01 evidence

**Local PC · 4.2.** [Study and interpretation](p1_s01_evidence.md) ·
[Code](project_file_map.md#p1-s01-evidence). Open `trade_ai` in VS Code,
choose the existing venv interpreter and use activated PowerShell.
No MT5 session, .env change, collection or new ID needed. To verify
and view the saved result without reading ticks again:

```powershell
python -m trading_app.services.s01_evidence inspect
```

`PARK_S01` is a research stop, not an installation failure. Expect the
4.1 D reference (49/85, +571.10) followed by the 4.2 diagnostic (52/85,
+579.92, 33 unknown). Optional: view the interrupted D groups,
the five with partial profit and the diagnostic comparisons. Amounts
in JSON are USD cents, not dollars. The two shell variables are shortcuts.

```powershell
$audit = 'data\research\xauusd\s01_evidence\icmarkets-xauusd-s01-evidence-01'
$r = Get-Content -Raw -LiteralPath "$audit\report.json" | ConvertFrom-Json
$r.unresolved_d | Format-Table decision,side,reason,gap_ms,first,protected,diagnostic_status
$r.unresolved_d | Where-Object { $_.first -eq 'TARGET' } | Format-List
$r.overall.canonical.arms.D
$r.overall.diagnostic.arms.D
$r.overall.canonical.d_minus | ConvertTo-Json -Depth 4
$r.inventory
```

Optional verification using synthetic data (27 new, 119 related, 29 tick
tests) and installed requirements:

```powershell
python -m unittest tests.test_s01_evidence -v
python -m unittest tests.test_s01_comparison tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_sweep_outcomes tests.test_strategy_shapes
python -m unittest discover -s tests -p test_decision_episode_tick_outcomes.py
python -m pip check
```

Reproduction **only** with all matching pinned development sources and
no existing audit: `python -m trading_app.services.s01_evidence run`.
This decodes millions of quotes using two local reader processes; they
end once the command finishes. Do not rerun against an existing output.
Use `inspect` for "audit exists". For missing files, checksum errors or
replay mismatches, stop and verify the archive and code versions; don't
delete anything, discard cases or change the timing rules.

**Live server / payment + email:** nothing to run.

## P1 S01 comparison

**Local PC · 4.1 completed.** [Results and interpretation](p1_s01.md)
· [Functions and impact](project_file_map.md#p1-s01-comparison).
From the VS Code project root `trade_ai` in activated PowerShell, use
the existing venv. **Already run. Only inspect if you want to view it.**
No MT5, login, .env edits, new ID, downloads or installation.

```powershell
python -m trading_app.services.s01_comparison inspect
```

Success: `Count gate: PASS`, then `NO_ADVANCEMENT`. D has 49 completed
of 85 simulated fills, +571.10 on the completed groups. PASS means
enough starting signals, not evidence to trade. Inspect verifies the
saved artifacts and recomputes comparisons without price archives.

Optional, to see D's exact failure reasons and breakouts by period:

```powershell
$s01 = 'data\research\xauusd\s01_comparison\icmarkets-xauusd-s01-01'
$r = Get-Content -LiteralPath "$s01\report.json" -Raw | ConvertFrom-Json
$r.verdict.D.checks | ConvertTo-Json -Depth 5
$r.counts.periods | ConvertTo-Json -Depth 6
$r.samples.all.total.D
```

These two variables are only shortcuts in the current PowerShell session.
Money in JSON is in cents; the CLI converts to dollars. Recheck signal
counts without reading labels (requires bound local archive), run the
18 focused tests, then the related 101 + 29 tests and dependency check:

```powershell
python -m trading_app.services.s01_comparison count
python -m unittest tests.test_s01_comparison -v
python -m unittest tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_sweep_outcomes tests.test_strategy_shapes
python -m unittest discover -s tests -p test_decision_episode_tick_outcomes.py
python -m pip check
```

**Reproduction only on a workspace without the result** and with all
pinned development sources: `python -m trading_app.services.s01_comparison run`.
Do not rerun it here. "Study exists" protects the original. A hash,
path or join error means missing, changed or mismatched evidence: stop
and inspect the source; never remove files or relax the check. A Windows
test fixture rename denial is a filesystem issue; rerun the affected
test command with a writable temporary directory.

**Live server / payment + email:** no action.

## P1 entry coverage

**Local PC · 3.3b completed.** [Results](p1_entry_coverage.md) ·
[Files](project_file_map.md#p1-entry-coverage). In VS Code open `trade_ai`
with the existing activated venv. No MT5, account change, .env edit,
installation, collection or rebuild needed. To verify saved results:

```powershell
python -m trading_app.services.entry_coverage inspect
```

Expected: `PARK_INSUFFICIENT_EVIDENCE` is the research decision, not
an installation error. Original 1 vs diagnostic 7 informative pairs;
176 older blocks, 113 candidate returns. 647 old known TP1 races after
overlap. A missing file/hash error means the saved audit is absent or
different. Do not overwrite evidence or reinterpret it as a loss.

Optional: list the 80 candidate UTC dates or view every missing window.

```powershell
$audit = 'data\research\xauusd\entry_coverage\icmarkets-xauusd-entry-coverage-01'
(Get-Content -Raw -LiteralPath "$audit\report.json" | ConvertFrom-Json).older.candidate_dates
(Get-Content -Raw -LiteralPath "$audit\evidence.json" | ConvertFrom-Json).uncovered | Format-Table block_utc,side,minute_screen
```

The variable points to the audit folder in this terminal. Windows are
for inventory only; they are not data requests or a training sample.

Optional focused tests (101 + 29 and dependency checks):

```powershell
python -m unittest tests.test_entry_coverage tests.test_entry_timing tests.test_trade_groups tests.test_sweep_outcomes tests.test_strategy_shapes
python -m unittest discover -s tests -p test_decision_episode_tick_outcomes.py
python -m pip check
```

Reproduction only with the pinned sources, prior studies and **no existing
audit**: `python -m trading_app.services.entry_coverage run`. Already done.
It refuses overwrite. **Live server / payment + email:** no action.

## P1 entry timing

**Local PC · 3.3a** · [Results, limitations and first paired example](p1_entry_timing.md).
In VS Code open `trade_ai`, select the existing venv and use activated
PowerShell. No MT5, settings change, download or P2 process needed.
**Already run on this PC.** Optional verification of saved 02 only:

```powershell
python -m trading_app.services.entry_timing inspect
Invoke-Item 'data\research\xauusd\entry_timing\icmarkets-xauusd-block-timing-02\both_triggered.png'
```

Expect 24 parents, 3 paired (including two no-returns), 1 both settled,
21 unknown. Money fields are USD **cents**, times are UTC milliseconds,
positive worse-entry points mean a less favorable fill for B. Missing
artifacts or hash mismatches are evidence problems, not strategy losses.
Use only 02 charts: the first build used end-of-evidence as the plot cutoff.

Optional offline tests (the tick suite imports a sibling via discovery):

```powershell
python -m unittest tests.test_entry_timing tests.test_trade_groups tests.test_sweep_outcomes tests.test_strategy_shapes
python -m unittest discover -s tests -p test_decision_episode_tick_outcomes.py
python -m pip check
```

Reproduction only on a workspace with the pinned historical inputs and no
02 output: `python -m trading_app.services.entry_timing run`. Uses the existing
`reports` extra for charts. Refuses overwrite. Do not delete a study or
rename it to force a rerun. The older trade group CLI below is separate.

**Live server / payment + email** · No action. Leave P2 running as-is.

## P1 trade group labels

**Local PC, research only** · [Plan and results](p1_trade_groups.md) ·
[Code map](project_file_map.md#p1-trade-group-labels). Open `trade_ai` in VS Code,
select the existing `venv\Scripts\python.exe` and use the activated PowerShell
terminal. No .env, account, terminal, worker, install or server change.
This is not a broker, Telegram or owner-dashboard command.

**Run this to check the saved results** (no training or price replay):

```powershell
python -m trading_app.services.trade_group_labels inspect --inert-ties
```

It checks the original 01 study and compares all known labels to 02.
Expected: 40,117,559 quotes, 1,046 candidates, 996 entries per alternative
and 50 without entries. `two` = 0.06/0.04; `three` = 0.06/0.02/0.02.
`tp1_first_known` counts only the observed TP1 vs original stop races;
`SETTLED` counts groups with a known final result. Never add these
alternatives together. `UNRESOLVED` is not a loss.

Optional: original strict reference alone, tests and dependency check:

```powershell
python -m trading_app.services.trade_group_labels inspect
python -m unittest discover -s tests -p "test_trade_groups.py" -v
python -m unittest discover -s tests -p "test_decision_episode_tick_outcomes.py"
python -m unittest discover -s tests -p "test_strategy_shapes.py"
python -m unittest discover -s tests -p "test_simulator*.py"
python -m unittest discover -s tests -p "test_mt5_history*.py"
python -m pip check
```

Expected: 27 / 29 / 19 / 24 / 8 tests `OK`. Negative fixtures deliberately
print refusal messages. Look at the suite result. No broken requirements.

**Build reference only — already executed; do not repeat here.** To rebuild
on a clean research machine, first restore the exact protocol, shapes-02,
M1 and tick sources. In order, once each:

```powershell
python -m trading_app.services.trade_group_labels run
python -m trading_app.services.trade_group_labels run --inert-ties
```

Look under `data\normalized\mt5\xauusd\trade_group_labels\` for
`icmarkets-xauusd-groups-01` and `icmarkets-xauusd-groups-02`.
Each has `manifest.json`, `report.json`, `paths.jsonl` and `labels.jsonl`.
An existing study is protected: inspect it instead of rebuilding. A missing
file means an input or the local study is absent. A changed hash, label or
reference is a failed consistency check: stop and verify the original files,
do not edit manifests, remove studies or change source periods.

## P1 O2 repeated levels

Local PC · [design and results](p1_rejection_outcomes.md). Already trained,
scored and inspected on this PC. Open `trade_ai` in VS Code using the existing
`venv\Scripts\python.exe` interpreter and activated PowerShell terminal.
No new downloads, .env changes, broker login or server action.

```powershell
python -m trading_app.services.rejection_outcomes inspect
```

Expected: `O2 STOP`, 1,058 spaced, 980 usable, 78 missing, 87 weeks;
PLUS 50.31% hits, Brier .25728. STOP means the comparison finished but the
candidate failed. This verifies checksums and recalculates the primary
scores without fitting. Optional detail:

```powershell
$o2 = "data\research\xauusd\rejection_outcomes\icmarkets-xauusd-o2-01"
$r = Get-Content -Raw "$o2\report.json" | ConvertFrom-Json
$r.O2.overall.plus.calibration
$r.O2.improvement | ConvertTo-Json -Depth 4
$r.O2.groups.third | ConvertTo-Json -Depth 5
$r.flags
```

`$o2` is the ignored local folder, `$r` the report. Also contains
`predictions.npz` (validation rows, inputs, answers and predictions, no
deployable weights) and `manifest.json` (source, code and output hashes).

Optional offline tests:

```powershell
python -m unittest discover -s tests -p test_rejection_outcomes.py -v
python -m unittest discover -s tests -p test_sweep_outcomes.py
python -m unittest discover -s tests -p "test_strategy*.py"
python -m unittest discover -s tests -p test_market_prediction_dataset.py
python -m unittest discover -s tests -p test_decision_episode_chart.py
python -m pip check
```

Expect OK (13, 17, 32, 36 and 24 tests respectively) and no broken requirements.
Build reference only: `python -m trading_app.services.rejection_outcomes run`
was run once here. Do **not** repeat. “Study exists” protects the saved
result. Missing file: check the repo root and original local artifacts.
Hash, timing, parity or role errors: stop and check the inputs; do not bypass
the checks, replace files or use another dataset under the same ID.

## P1 O1 and O1b

Local PC · [development results and rules](p1_sweep_outcomes.md).
Open `trade_ai` in VS Code and use the existing activated venv in PowerShell
(interpreter `venv\Scripts\python.exe`). **Already run. No new data, login,
settings, training or server action needed.** Optional read-only summary:

```powershell
python -m trading_app.services.sweep_outcomes inspect
```

Expected: O1 STOP, 539 usable; O1b INSUFFICIENT_CAPACITY, three LONG and
two SHORT complete. These are research decisions, not command failures.
For more detail:

```powershell
$study = "data\research\xauusd\sweep_outcomes\icmarkets-xauusd-o1-01"
$r = Get-Content -Raw "$study\report.json" | ConvertFrom-Json
$r.O1.overall.plus.calibration
$r.O1.groups | ConvertTo-Json -Depth 6
$r.O1.improvement | ConvertTo-Json -Depth 4
$r.O1b | ConvertTo-Json -Depth 4
$r.flags
```

`$study` is the local results folder, `$r` the parsed report. Also saved:
manifest with hashes, predictions.npz (one row per later event, no model
weights) and daily_audit.json (daily exclusions and stage timestamps).
They are local and ignored by Git. The code alone does not include these files.

Optional tests (synthetic, no operator intervention):

```powershell
python -m unittest discover -s tests -p test_sweep_outcomes.py -v
python -m unittest discover -s tests -p "test_strategy*.py"
python -m unittest discover -s tests -p test_market_prediction_dataset.py
python -m unittest discover -s tests -p test_decision_episode_chart.py
python -m unittest discover -s tests -p test_session_bar_derivation.py
python -m pip check
```

Expect OK for each suite and no broken requirements. The **one-time build,
already completed here**, was `python -m trading_app.services.sweep_outcomes run`.
Do not rerun on this PC. “Study exists” prevents overwriting. Missing files
mean check the project root and original local archives. A hash, replay,
timestamp, price or role mismatch means stop and verify provenance, not
edit the pinned values. No .env changes. No effect on P2 or any terminal.

## P1 blind chart review

**Paused for independent recognition only.** No action required for the
[completed price experiment](p1_sweep_outcomes.md). The
[design review](p1_blind_review.md) was not a submission. Do not put the
AI notes in returns. The following steps remain optional for a later pair
of independent reviewers, not a request for the owner to label charts.

Local PC · VS Code, `trade_ai` root, existing Python venv active. Already built.
No .env changes, broker login or running server. [Method](p1_blind_review.md).

```powershell
python -m trading_app.services.strategy_blind status
$study = "data\research\xauusd\strategy_blind\icmarkets-xauusd-blind-shapes-01"
Invoke-Item $study
```

The first command verifies files and reports progress. The variable is just
the folder path for this terminal. Initially expect WAITING_FOR_INDEPENDENT_REVIEWS,
144 FIT + 72 later charts, 0 / 2 final responses. The second command using
the path opens Explorer. Do not show the folder or private.json to reviewers.

1. Give only `review-A.html` to one authorized reader and only `review-B.html`
   to another. Each opens their own file in Chrome/Edge. If you are A, use
   `Invoke-Item "$study\review-A.html"`. Do not open B as well.
2. Rate all four patterns per chart using only the displayed candles. Save
   a draft before closing; resume in the same file. Use **First unfinished**
   to fill omissions. After all 216, enter an anonymous alias, attest and
   select **Download final review**. Nothing is sent automatically.
3. Place the final `review-A.json` and `review-B.json` (not drafts) in
   `$study\returns`. Use the exact filenames, no browser-added suffixes.
   Different people, distinct aliases, no shared answers. Preserve originals.
4. Run status again. **Only if READY_TO_SCORE**, run the following once:

```powershell
python -m trading_app.services.strategy_blind score
python -m trading_app.services.strategy_blind status --json
```

Read `assessment\report.json`; labels in `assessment\labels.json` only for
passing families. RECOGNITION_PILOT_ONLY is not trading approval.
STOP_UNRELIABLE_OR_SPARSE means no family qualified. Incomplete returns or
a wrong binding stop the command; verify the correct original files. A changed
hash means stop, not edit or replace evidence. Existing assessments are immutable.

Optional verification (expect OK):

```powershell
python -m unittest discover -s tests -p "test_strategy_blind.py" -v
python -m unittest discover -s tests -p "test_strategy_shapes.py"
python -m unittest discover -s tests -p "test_decision_episode*.py"
python -m unittest discover -s tests -p "test_playbook_screen.py"
```

Reproduction only, when the exact Phase 1 v2 archive exists but no study
folder exists: `python -m trading_app.services.strategy_blind build`.

## P1 strategy shapes

Local PC · [Phase 1 findings and definitions](p1_strategy_shapes.md). In VS Code open
`trade_ai` and select the existing venv interpreter. With that venv active, run
from the repo root in PowerShell. No MT5, account switch or .env edit. Already
built and verified; these read-only checks are optional.

```powershell
python -m trading_app.services.strategy_shapes inspect
Invoke-Item "data\research\xauusd\strategy_shape_review\icmarkets-xauusd-batch1-shapes-02\examples.png"
python -m unittest discover -s tests -p "test_strategy_shapes.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py"
python -m unittest discover -s tests -p "test_playbook_screen.py"
```

Expect `DEVELOPMENT_INPUTS_ONLY_NEEDS_INDEPENDENT_LABELS`, 199353 checkpoints,
11482 different confirmation times and 399 with multiple tags. Add `--json` to
`inspect` for coverage, stage and split counts. The image shows 12 past-only
examples, not subsequent prices. Tests cover the new shape logic/export and
two earlier suites respectively; expect OK. The chart test needs the optional
`reports` extra or is skipped. Missing files: check root and local archives;
hash, timing or count mismatch: stop and verify the pinned copy.

**Reproduction only, not a repeat step:** only on a workspace with the original
verified development archive and protocol but no output. Both commands create
immutable local folders with built-in ID `icmarkets-xauusd-batch1-shapes-02`.
The first writes under `data\features\xauusd\strategy_shapes`; the second needs
Matplotlib and writes the PNG and its index. If already present, use inspect,
not a new ID. No ongoing process.

```powershell
python -m trading_app.services.strategy_shapes build
python -m trading_app.services.strategy_shapes charts
```

## P1 local playbook screen

VS Code PowerShell, trade_ai root, existing venv active. No MT5 login or environment changes. Already run; reruns optional and read-only.

```powershell
python -m unittest discover -s tests -p "test_playbook_screen.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py"
python -m trading_app.services.playbook_screen
python -m trading_app.services.playbook_screen --video
```

Expect OK for the two test groups. The first study checks two PDF rules with/without activity; the second checks only the video sequence. Append `--json` to either study for period, side, regime and example levels. No files created by the screen. Both expect 87,377 development checkpoints. STOP_VARIANT and INSUFFICIENT are research decisions, not software failures. Missing protocol/data means check the workspace and existing archive; hash mismatch means stop and verify provenance, never substitute sealed data. See [results](p1_playbook_screen.md).

## 18 December · Public link previews

**Production check** · Run `curl -fsS https://tradehum.com/ | grep -E 'og:image|twitter:card'` on Linux to see the absolute image URL and card type. Run `curl -fsS https://tradehum.com/static/portal/public/tradehum-share.jpg | sha256sum` to compare the published image with the release. The initial JPEG digest is `9cc91a76fb8e36ce62e78f58ef0d944258e3cf01960dd5abbb1948f62ee747fb`. Use the [OpenGraph preview](https://www.opengraph.xyz/url/https%3A%2F%2Ftradehum.com%2F) to inspect the rendered card. The server's direct GitHub SSH pull failed during this rollout. Verify with `git ls-remote origin refs/heads/main` from the production checkout before relying on unattended pulls.

In VS Code open `trade_ai`, select `web\.venv\Scripts\python.exe` and run these commands from the project root in PowerShell. The first rebuilds the 1200 × 630 JPEG offline using Playwright Chromium. Skip it unless the logo or artwork changes. The second checks public page metadata, image discovery, query removal and existing catalogue behaviour in the isolated test database.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/render_share_card.py
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py portal.test_home.HomeTests billing.test_public_pages.PublicPageTests --parallel 1 -v 1
```

Open `web/portal/static/portal/public/tradehum-share.jpg` to check the logo. Deploy with normal static collection and web service restart. Inspect the source of [the homepage](https://tradehum.com/) for one HTTPS `og:image` and open that URL signed out. Expect a JPEG and HTTP 200. If the image returns 404 check static collection. If the old preview persists, request a fresh scrape on the sharing platform.

## 18 December · Recognising a paid subscription

**Local PC** · Open `trade_ai` in VS Code and select `web\.venv\Scripts\python.exe` under **Python › Select Interpreter**. Keep `web/.env` on sandbox. From the project root in a PowerShell terminal, use `docker compose up -d web nginx` for the local preview. Sign in as a test customer, select a package and leave [Packages](http://127.0.0.1:8000/billing/offers/) and [Subscription](http://127.0.0.1:8000/billing/) open. Use the sandbox tester controls for an eligible unpaid invoice. Check the selected card while waiting, then look for a disabled **Current package**, the package name, access dates and receipt. Compare the receipt amount with the renewal price. No live funds or environment changes are needed for the automated checks.

With the local test PostgreSQL cluster and Playwright Chromium available, run the following from that same folder.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_billing_navigation billing.test_prepaid_cycles billing.test_payment_providers billing.test_background billing.test_upgrades --parallel 1 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_nowpayments billing.test_commercial_browser --parallel 1 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_crypto_browser --parallel 1 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_crypto_browser.CryptoBrowserTests.test_changed_first_package_updates_open_tabs_after_confirmation billing.test_billing_navigation billing.test_prepaid_cycles --parallel 1 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py undefined --parallel 1 -v 1
```

The first checks access, prepaid switches, payment adapters, jobs and upgrades. The second checks receipt validation, privacy and commercial browser journeys. The third covers checkout, results and open tabs. The fourth repeats the package transition with navigation and prepaid tests. The last checks that refreshing an open tab preserves the hosted return and rechecks the mobile, desktop and multi-tab flows. Expect `OK` from each disposable test database. Browser captures go to `data/product_platform/browser/package-status/`.

**Live server** · After authorised deployment publish the updated static files and restart the web service and the billing process that runs `changes`. No schema migration or new secrets. In an existing payment use **View payment status → Check payment status** if the dashboard lags. If the invoice is paid but a tab still shows another state, check the deployed `payment_watch.js`, the signed-in session and the invoice progress request. Compare the same invoice across [Packages](https://tradehum.com/billing/offers/) and [Subscription](https://tradehum.com/billing/).

**Payment + email** · An expired transfer attempt can coexist with a later payment on one invoice. Never send another payment just to refresh the display. If no signed reference arrived, check provider notification delivery and the invoice reference before reviewing the receipt. In billing job output, `receipts_checked` counts rechecks and `receipts_deferred` identifies verification errors. Neither proves settlement. Email settings are unchanged.

## Standalone checkout and receipts

The local sandbox checkout shows **View invoice** on narrow screens. Expand it for the full summary or use **Print invoice** directly. For a package change compare the remaining charge less the credit with the total due. **Back to invoice** opens the detailed calculation. The checkout button stays disabled until you select a method. A minimum error preserves your choice only while the method remains available.

From `trade_ai`, run these checks in PowerShell with the local product test cluster available. They cover mobile and desktop checkout plus upgrade calculations, commercial journeys including the sandbox upgrade, then server validation, customer access and provider behavior. Each uses a separate temporary database.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_crypto_browser billing.test_upgrades --parallel 1 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_commercial_browser.BillingBrowserTests.test_upgrade_checkout_and_receipt_layout billing.test_commercial_browser.BillingBrowserTests.test_gateway_independent_daily_bills_and_payment_restoration billing.test_commercial_browser.BillingBrowserTests.test_trial_offer_selection_and_sales_inbox billing.test_commercial_browser.BillingBrowserTests.test_public_package_handoff_and_preview billing.test_commercial_browser.BillingBrowserTests.test_prepaid_downgrade_in_browser_before_and_after_boundary --parallel 1 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_billing_navigation billing.test_nowpayments billing.test_payment_providers billing.test_customer_access_pilot.CustomerAccessPilotTests --parallel 1 -v 1
```

The test captures are under `data/product_platform/browser/monthly-upgrade` and `data/product_platform/browser/payment-document`. The browser checks require all four marks to load and the whole button to fit at 320 × 568. A disabled button after selection suggests a stale or missing `payment_checkout.js`. Publish the static `payment-marks` directory with the updated stylesheet and script.

**Local PC** · In VS Code open `trade_ai`, select `web\.venv\Scripts\python.exe`, and open a PowerShell terminal at the project root. The first command runs the focused browser check with a disposable database. It writes desktop and phone captures for checkout, failure, pending and success to `data/product_platform/browser/payment-document/`. The second checks providers, invoice access, payment states and navigation. The third covers package changes, renewals, upgrades and customer journeys. These tests use simulated provider responses.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_crypto_browser.CryptoBrowserTests.test_standalone_discounted_checkout_and_return_states --parallel 1 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_nowpayments billing.test_billing_navigation billing.test_crypto_browser billing.test_payment_providers --parallel 1 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_commercial_browser --parallel 1 -v 1
```

Expect `OK` and the temporary database to be destroyed. The Solo example shows USD 12.00 less a 50% discount, then USD 6.00 due. A verified fixture changes the same open result page to **Payment successful** and **Amount paid**. The pending page checks every ten seconds while visible. A pending result alone does not confirm a transfer.

For a manual local preview with the existing sandbox setup, run `docker compose up -d web nginx` in the project root. Sign in as a test customer, open [Packages](http://127.0.0.1:8000/billing/offers/) and choose a package. Check the invoice and payment method before proceeding. **Back to packages** returns to the catalogue. **Print invoice** hides the payment and navigation controls. Leave the local provider on sandbox.

**Live server** · Deploy the web revision and publish the static assets together. If the old layout persists, check that the web service runs the same commit as the templates and that the static server serves the updated billing CSS and result JavaScript. No new environment variables or migrations are required.

**Payment + email** · A return link alone never marks an invoice paid. If a transfer remains pending, check the provider receipt and notification history before retrying. A real settlement is a separate acceptance test.

## NOWPayments production review

Sign in as the owner and open [Plans & billing → NOWPayments settings](https://tradehum.com/billing/nowpayments/). The page reads merchant settings once. **Check connection** repeats the read without creating an invoice, charging a customer or sending an email. Confirm **PRODUCTION**, **API key verified**, and the four expected USD methods. A missing quote means a minimum could not be retrieved. Check it again before pricing a test. Check the webhook address against the merchant dashboard. A configured secret alone cannot confirm delivery. The latest accepted notification and latest verified credit are separate historical records and may belong to different payments.

Keep local `web/.env` on sandbox with sandbox credentials only. Keep production credentials in the Linux web environment, never in a commented block on the development PC. If the merchant check fails, check the configured environment, key and provider connectivity. No key value is displayed. The optional equivalent on Linux uses the owner's login name.

```bash
cd /opt/tradehum/web
sudo -u tradehum /opt/tradehum/.venv/bin/python -B manage.py product_billing_operations --owner YOUR_OWNER_USERNAME nowpayments-status
```

Expect `api_verified` to be true, `error` empty, and a positive `minimum_usd` for each enabled method. For the real test, start a fresh USD checkout above the current minimum on the chosen network. Match the invoice, amount and network to the provider receipt and verify one paid period after a signed notification. An old simulated payment cannot verify the production connection.

The December 17 production deployment uses `https://tradehum.com/payments/nowpayments/ipn/` under Settings → Payments → Instant payment notifications with three retries five minutes apart. Verify the merchant list separately from the USD checkout selector. On the Linux VPS, these read-only checks print the currency codes and current minimums without creating invoices or revealing credentials.

```bash
cd /opt/tradehum/web
sudo -u tradehum /opt/tradehum/.venv/bin/python -B manage.py shell -v 0 <<'PY'
from billing.nowpayments import configuration, merchant_currencies, enabled_networks, minimum_payment
env, origin = configuration()
assert (env, origin) == ('production', 'https://tradehum.com')
selected = merchant_currencies(env)
methods = enabled_networks('USD', environment=env)
assert selected == set(methods) == {'btc', 'usdtbsc', 'usdttrc20', 'usdterc20'}
for method in methods:
    print(method, 'USD minimum', minimum_payment(method, 'USD', env))
PY
```

Expect four results. In Stablecoins the green **USDT BSC** tile is USDT BEP20. The yellow **BNB BSC** tile in Popular Coins enables another asset. Leave it off. A missing or unexpected currency warrants a check of the merchant dashboard and deployment before a payment.

In the [production dashboard](https://account.nowpayments.io/coins-settings) or [sandbox dashboard](https://account-sandbox.nowpayments.io/coins-settings), use **Settings → Coins**. Each dashboard controls its own merchant account. TradeHum supports native Bitcoin on USD invoices and USDT on TRON, Ethereum and BNB Smart Chain. Turn off other currencies in the merchant dashboard if you want them excluded from all hosted payment pages. Check other integrations sharing the store first. No currency flags or restart are needed for dashboard changes after deploying this version.

Run the isolated billing checks from the project root in PowerShell. Expect `OK`.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py billing.test_nowpayments billing.test_payment_providers billing.test_billing_delivery billing.test_crypto_browser billing.test_customer_access_pilot billing.test_customer_access_cycle billing.test_billing_navigation --parallel 1 -v 1
```

Before switching, check the merchant custody destination and coin list, any outstanding sandbox checkouts and simulated periods. Validate live minimums for each USD payment method with the production key in an isolated process. Keep the running service in sandbox until the owner is ready. The per-invoice IPN address is `https://tradehum.com/payments/nowpayments/ipn/`. A GET returning 405 checks routing only. Verify a signed POST and independently fetched receipt before counting a payment as successful.

## Gateway connection and public page checks

For a [missed trade](postgresql_gateway_incident.md#confirmed-trading-impact), match the same message and revision across accounts. Compare UTC publication, lease renewals and session changes with the decision code, grant responses, entry deals and subsequent broker snapshots for each leg. Count skips separately from fills even if both deliveries show `done`. Use read-only checks and never replay an old entry for diagnosis.

The [PostgreSQL gateway incident](postgresql_gateway_incident.md) remains open for sustained production verification. Record the workload, duration and observed results alongside these checks.

From the project root in PowerShell, run these suites with the local disposable PostgreSQL cluster. The first checks the database budget in three 100-call bursts, signed gateway operations, leases and web health on database failure. The second exercises signed-in account and queue pages. Expect `OK` from each.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py worker_gateway accounts.tests accounts.test_web_login operations.test_gateway_tls --parallel 2 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py portal.test_customer_workspaces portal.test_queue_badges --parallel 1 -v 1
```

In the Linux console, check real pages as well as the database probe. The operator queries show open sessions without revealing any signed payloads. A database failure should return HTTP 503 on the health endpoint. A successful probe does not verify trading.

```bash
for path in / /pricing/ /login/ /api/v1/health/
do
    curl --max-time 10 -sS -o /dev/null -w "$path %{http_code}\n" "https://tradehum.com$path"
done
sudo -u postgres psql -X -d product_platform -c "SELECT application_name, state, count(*), max(now() - state_change) AS oldest FROM pg_stat_activity WHERE usename='tradehum' GROUP BY 1,2 ORDER BY 1,2"
systemctl is-active tradehum_worker_gateway tradehum_gateway_leases tradehum_web tradehum_signal_collector
```

Expect HTTP 200 on all four URLs. With one signal gateway and two lease processes, `tradehum_gateway` should use at most 24 concurrent sessions. Recalculate that budget before increasing the process count. Check the owner and customer workspaces, timestamps of broker reports and current lease state after any restart.

## Verify remote account deletion

Run these checks in PowerShell from the repository root. The first command runs the account, cleanup, host transfer, credential, browser, billing and reporting regressions in disposable PostgreSQL databases. The second checks the merged development Compose configuration.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_manifest_cleanup operations.test_remote_hosts operations.test_terminal_cleanup operations.test_terminal_profile trading.test_account_lifecycle operations.test_credential_rollover operations.test_host_transfer operations.test_account_configuration billing.test_customer_access_pilot reporting.test_outcomes --parallel 2 -v 1
docker compose config --quiet
```

For the Windows process test on the development PC, open the repository in VS Code and choose the web virtual environment. In a fresh PowerShell terminal use the verified blank MT5 reference below. `SIGNALDESK_TEST_MT5_BASE` selects a reference executable for this shell. The test copies it, runs the isolated copy without a login and checks that a locked file delays slot release until a new host process finishes cleanup. Expect one passing test and no skip.

```powershell
$env:SIGNALDESK_TEST_MT5_BASE='E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe'
if ((Get-AuthenticodeSignature -LiteralPath $env:SIGNALDESK_TEST_MT5_BASE).Status -ne 'Valid') {throw 'Unverified template'}
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_terminal_cleanup.TerminalCleanupTests.test_running_disposable_mt5 --parallel 1 -v 1
Remove-Item Env:\SIGNALDESK_TEST_MT5_BASE
```

To load the new shared volume on a development stack, run `docker compose up -d --build` in a maintenance window. This can recreate the local gateway. Expect the web, gateway and capacity services to share `account-exports`. The Linux VPS uses the existing filesystem directly.

On a native Linux deployment, apply operations migration 0047 before restarting the web and capacity services. From `/opt/tradehum/web` inspect the outstanding work without printing account details.

```bash
sudo -u tradehum /opt/tradehum/.venv/bin/python manage.py shell -v 0 -c "from operations.models import AccountDeletion, AccountManifestCleanup, TerminalCleanup; print('registrations',AccountDeletion.objects.count(),'exports',AccountManifestCleanup.objects.count(),'terminals',TerminalCleanup.objects.count())"
```

Confirm all three counts reach zero when the system is idle. An offline worker can leave a terminal pending. A file issue retries automatically. An ownership issue requires checking the directory, exact UUID filename and embedded account binding before allowing removal. Avoid manual slot release or bulk deletion. For local development, rebuild the Compose services when the Windows host can reconnect so the gateway, web and capacity worker use the shared export volume.

Compare the original account and slot IDs with Windows hosting → Windows terminal slots, Windows terminal limits and the current process report. To request a fresh inventory on this Linux VPS from `/opt/tradehum/web`, run `/opt/tradehum/.venv/bin/python manage.py product_host_setup check-worker --owner ajay --name eu-win-01`. This requests a new snapshot and records an audit event. Wait for the response timestamp to advance. Cross-check the worker's terminal directories, configs, workspaces, locks and protected MT5 profiles where readable. Check the Linux `ACCOUNT_RUNTIME_ROOT/configs` directory separately using filenames only. A released slot does not guarantee that all exported Linux files have gone.

## Four-demo production check

In the owner panel compare Accounts with Windows hosting → Windows terminal slots. Under Trading operations → Account report collection, compare coverage twice and inspect each Account worker status → Open trading controls for the active lease, fresh heartbeat and recorded recovery events. Read the message below the recovery heading to distinguish a gateway wait from an MT5 wait. Leave the controls untouched during observation.

### 17 December · Gateway renewals

**Existing Linux VPS** · Already installed. To check without interrupting accounts, run the following in the Linux shell. Expect three active services. Investigate repeated slow requests by scope and UTC time. A machine sync retry and a trading account waiting for the gateway have different meanings. An application log with only successful responses can miss clients that disconnected before the response.

```bash
systemctl is-active tradehum_worker_gateway tradehum_gateway_leases nginx
journalctl --utc -u tradehum_worker_gateway -u tradehum_gateway_leases --since "15 minutes ago" --no-pager -o cat | grep -F 'Slow gateway request' || true
```

**New Linux gateway only** · After installing the primary gateway, its environment and its private Nginx listener, install the extra service and route file once as root. The main service should already be active on loopback port 8001. Check port 8002 is unused before installation. No per-account or per-Windows-machine steps are needed here.

```bash
cd /opt/tradehum
ss -ltn 'sport = :8002'
install -m 0644 deploy/linux/tradehum_gateway_leases.service /etc/systemd/system/tradehum_gateway_leases.service
systemctl daemon-reload
systemctl enable --now tradehum_gateway_leases
systemctl is-active tradehum_gateway_leases
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8002/
install -m 0644 deploy/linux/tradehum_gateway_routes.conf /etc/nginx/conf.d/00-tradehum-gateway-routes.conf
nano /etc/nginx/conf.d/tradehum-worker.conf
```

Expect `active` and HTTP 404 at the unregistered root URL. If startup failed, stop before changing the proxy and inspect the new service journal. In the private listener only, replace `proxy_pass http://127.0.0.1:8001;` with `proxy_pass http://$tradehum_gateway_backend;`. Preserve TLS, access limits, headers and logging. Save in nano with Ctrl+O, Enter and Ctrl+X. Run `nginx -t && systemctl reload nginx`. Verify the owner checks above. The normal maintenance command `systemctl restart tradehum_worker_gateway` restarts both units. Schedule restarts when accounts are idle. To roll back routing, restore the original proxy line and successfully test and reload Nginx before running `systemctl disable --now tradehum_gateway_leases`.

**Local regression** · In VS Code open `trade_ai`, select the interpreter under `web\.venv` and run in PowerShell. The first suite checks the launchers, service relationship and routing. The second runs gateway and account tests against disposable local PostgreSQL. Both should finish with `OK`. If the disposable cluster cannot start, check local PostgreSQL binaries and loopback access.

```powershell
.\web\.venv\Scripts\python.exe -B -m unittest deploy.linux.test_service_units -v
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py worker_gateway operations.test_gateway_tls operations.test_runtime_lease operations.test_runtime_controls operations.test_credential_rollover operations.test_native_authorization operations.test_live_signals operations.test_remote_hosts operations.test_signal_inbox operations.test_activity_clock --parallel 1 -v 1
```

## Signal interpreter timeout regression

In VS Code open `trade_ai`, select the web virtual environment and run these in PowerShell. The first command tests cancellation, validation and typed errors with synthetic HTTP responses. The second runs the broader suite against the disposable local PostgreSQL cluster, including the first group. Expect 9 and 77 tests respectively, both reporting `OK`.

```powershell
Push-Location web
.\.venv\Scripts\python.exe -B -m unittest operations.test_fallback_api -v
Pop-Location
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_fallback_api operations.test_fallback_service operations.test_live_signals operations.test_interpretation operations.test_signal_inbox operations.test_activity_clock --parallel 1 -v 1
```

For a production smoke test, the following Linux command uses the interpreter service account and its existing private settings. It makes **one billable API request** with synthetic text. It neither reads channel messages nor connects to MT5. A pass reports elapsed seconds and agreement with the worker validator. A timeout is a failed request. Never replay a historical message into live delivery.

```bash
cd /opt/tradehum/web
systemd-run --quiet --wait --pipe --collect --uid=tradehum --gid=tradehum -p EnvironmentFile=/etc/tradehum/interpreter.env -p WorkingDirectory=/opt/tradehum/web /opt/tradehum/.venv/bin/python -B manage.py product_signal_fallback --check-api
```

## Verify a running worker without starting automation

On Linux open `/opt/tradehum/web` in the owner administrator session. Replace the uppercase identifiers with the enrolled host and the approved configuration for the one intended demo. The first command requests a fresh process inventory. Check the returned time under Windows hosting. The second checks broker state without changing Algo Trading. It records the result and can retire a stale process record after successful reconciliation. Run it on a stopped demo only.

```bash
cd /opt/tradehum/web
sudo -u tradehum -- /opt/tradehum/.venv/bin/python manage.py product_host_setup check-worker --owner OWNER --name HOST
sudo -u tradehum -- /opt/tradehum/.venv/bin/python manage.py product_account_configuration reconcile --owner OWNER --account DEMO_UUID --configuration APPROVED_UUID
```

In Account configuration the equivalent is **Check recovery — no orders**. Read the result code even if the process exited normally. `ACCOUNT_RECONCILED_START_SEPARATELY` means the check passed and automation is still stopped. `P2_DEMO_TERMINAL_ALGO_TRADING_OFF` identifies the terminal switch. The separate owner action **Prepare MT5 and verify trading access** can restart MT5 and enable that switch. It does not start the signal listener. Do not use **Activate trading** for a read-only check.

For the isolated regression tests, use PowerShell in the repository root with the local test database running. These cover eligibility, entry permissions, message routing, enrollment, recovery and status reporting.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_account_access_status operations.test_entry_control operations.test_live_signals operations.test_terminal_activation operations.test_enrollment operations.test_activity_clock operations.test_account_auto_recovery portal.test_recovery_feedback --parallel 1 -v 1
```

After the owner prepares a demo, repeat the no-order reconciliation and compare at least two successive broker captures. For the isolated authorization, runtime control, delivery and browser checks, run the following from the repository root in PowerShell. Expect 44 tests and `OK`. This suite does not connect to a broker.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_native_authorization operations.test_runtime_controls operations.test_live_signals portal.test_browser.TemplateBrowserTests.test_resume_visibility_tracks_activation_demo_real portal.test_browser.TemplateBrowserTests.test_interrupted_activation_checks_status_without_reposting --parallel 1 -v 1
```

## Full MT5 update handoff

From the repository root, run the isolated local database tests and then the disposable Windows installer checks using the approved build.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_terminal_liveupdate operations.test_terminal_update_recovery operations.test_terminal_profile operations.test_startup_handoff operations.test_terminal_activation operations.test_remote_hosts operations.test_worker_release operations.test_account_configuration operations.test_runtime_controls reporting.test_broker_import reporting.test_collection reporting.test_fleet_collection --parallel 1 -v 1
$env:TRADEHUM_TEST_WORKER_RELEASE=(Resolve-Path 'data\product_platform\windows-release-19\8d5bceadaff98b382d79e68cc0fb2e75a8a8b710a1160d2686ec1b6dd90b1251.zip').Path
.\web\.venv\Scripts\python.exe -B -m unittest discover -s deploy/windows -p 'test_worker*.py' -v
```

Expect OK for 192 tests and 10 installer tests. In Windows hosting verify the running release and recent heartbeat. In Accounts check a new MT5 login, at least two advancing broker reports, and a separate activation result. A stalled updater can only be recovered after five minutes of inactivity evidence and a scheduled check. An existing archive for the same build requires review. Preserve the MT5 journal, prior repair folders and staged download for maintenance. Do not disable updates or close unrelated terminals.

## Activation response checks

Open the repository in VS Code with the web virtual environment selected. With the isolated test database running, use PowerShell.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py portal.test_recovery_feedback portal.test_browser.TemplateBrowserTests.test_interrupted_activation_checks_status_without_reposting portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real portal.test_browser.TemplateBrowserTests.test_resume_visibility_tracks_activation_demo_real portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders --parallel 1 -v 1
node --check web/portal/static/portal/account_setup.js
```

Expect 13 tests and OK, then a successful syntax check. In Accounts and the account detail view, interrupted activation must follow the status feed and never repeat the POST. Check fresh login and reporting times before retrying.

On native Linux install `deploy/linux/tradehum_mt5_checks.conf` as `/etc/nginx/snippets/tradehum_mt5_checks.conf`. Inside the TradeHum HTTPS server block include `include /etc/nginx/snippets/tradehum_mt5_checks.conf;` once. The upstream must match the web service on 127.0.0.1 port 8000. Validate with `nginx -t && systemctl reload nginx`. A 504 indicates the proxy did not receive a timely response. Check the latest reconciliation and broker snapshot before deciding whether to retry.

## Worker 1.8 acceptance checks

In the owner workspace open Windows hosting and request a current worker check. Compare its running version, digest and open terminals with the latest login and report times for each account. A report timestamp must advance after recovery. Check MT5 account and Expert Advisor permissions separately from the controller state. Only run activation checks during authorized maintenance. They may restart MT5 and change its settings.

Run the following local regression groups from the repository root with the isolated test database available.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_terminal_activation operations.test_terminal_liveupdate operations.test_runtime_controls operations.test_recovery_evidence operations.test_account_configuration operations.test_native_authorization operations.test_live_signals reporting.test_broker_import reporting.test_collection reporting.test_fleet_collection portal.test_recovery_feedback --parallel 1 -v 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_remote_hosts operations.test_worker_release --parallel 1 -v 1
```

The first group covers recovery, activation controls and reporting. The second covers remote login scheduling, report import and worker delivery. Expect `OK` for each. On Linux, `cd /opt/tradehum/web` and run `sudo -u tradehum /opt/tradehum/.venv/bin/python manage.py product_signal_collector --check` to check collector prerequisites. The response `prepared` needs a recent collector heartbeat as separate evidence of operation. Only a received message confirms delivery.

## General Windows worker release

**New servers** use the normal installation command generated in Windows hosting after the owner publishes the release once. Use a fresh command for the current release. Each new host needs its own pairing approval. Never run a previous host's repair or update script on a new machine.

**Existing servers** keep their running code until an update is installed and the scheduled task restarts. The automatic update command is restricted to paused, empty machines. For an occupied machine use its own reviewed update kit during maintenance with automation stopped. Verify the reported digest and version, then check a fresh login, broker snapshot and no-order restart on each affected terminal. A selected release or a heartbeat alone cannot establish account readiness.

**Release maintainer only** · Open the repository in VS Code on Windows and select the Python 3.13 interpreter under `web\.venv`. Supply the existing approved files in the directories below or replace the example paths. The approved template folder needs the terminal, its broker directory under `config`, MetaEditor64.exe and metatester64.exe. If the two companion files are stored elsewhere, add `--components` with an approved installation directory containing a byte-identical terminal. The builder verifies MetaQuotes signatures and requires both companion builds to match each other. Rebuild only for code or approved template changes.

```powershell
.\web\.venv\Scripts\python.exe -B deploy\windows\publish.py --terminal C:\ApprovedMT5\terminal64.exe --wheels C:\ApprovedWheels --output data\product_platform\worker-release
$release = (Get-Content -Raw data\product_platform\worker-release\current.sha256).Trim()
$env:TRADEHUM_TEST_WORKER_RELEASE = "data\product_platform\worker-release\$release.zip"
.\web\.venv\Scripts\python.exe -B -m unittest discover -s deploy/windows -p 'test_worker*.py' -v
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_terminal_liveupdate operations.test_terminal_update_recovery --parallel 1 -v 1
```

The temporary environment variable selects the private archive for this PowerShell session. Verify that the two-host test actually ran and both suites end in `OK`. It exercises only disposable directories. Missing or changed files, a mismatched template or an untrusted version must stop publication or startup. Check installer integrity and the account's MT5 journal before any manual repair.

The wider regression run uses a local test database and a reviewed reference terminal. Set `SIGNALDESK_TEST_MT5_BASE` to the local reference executable to include the disposable Windows process test. The test never logs in to the broker.

```powershell
$env:SIGNALDESK_TEST_MT5_BASE = 'C:\ApprovedMT5\terminal64.exe'
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_terminal_cleanup.TerminalCleanupTests.test_running_disposable_mt5 operations.test_terminal_liveupdate operations.test_terminal_update_recovery operations.test_terminal_desktop operations.test_terminal_profile operations.test_startup_handoff operations.test_terminal_activation operations.test_worker_release operations.test_remote_hosts operations.test_terminal_cleanup operations.test_enrollment operations.test_account_configuration operations.test_runtime_controls operations.test_recovery_evidence operations.test_native_authorization operations.test_live_signals portal.test_recovery_feedback --parallel 1 -v 1
```

## MT5 support files and worker staging

The staged message means the scheduled task points to the new version for its next start. Let the update command finish. If it also restarts the task, verify the running release in Windows hosting and request a fresh worker check. A full Windows reboot is unnecessary. Check the agent version and digest separately from the account logins and broker reports.

For repeated LiveUpdate handoffs on one stopped private terminal, inspect its journal and confirm which support builds MT5 requested. This maintenance tool is for a reviewed prior interrupted update, a second stalled updater and a healthy reference installation on the same host. Confirm automation is stopped, the account has no exposure, both installations use the same terminal and the reference has the signed MetaEditor and MetaTester files. Use the folder names under the TradeHum terminals directory as the IDs. Never supply a broker login. Run in Administrator Windows PowerShell from the repository root, replacing the values in angle brackets.

```powershell
$repair = @{ TargetId='<affected folder ID>'; SourceId='<healthy folder ID>'; RequiredBuild=6230 }
.\deploy\windows\Repair-MT5Components.ps1 @repair
.\deploy\windows\Repair-MT5Components.ps1 @repair -Apply
```

The build number above is the minimum reported by the affected VPS journal. For other cases use the number in their journal. The first command inspects. Run the second only after a successful inspection. It copies missing signed support files, rejects differing files and renames the earlier interrupted cache to `liveupdate.reviewed`. The current updater remains subject to the worker's ownership, age, process, journal and idle checks. A review failure requires inspection. Do not erase the archive or force a new attempt. Require fresh successful logins, advancing reports, a successful [no-order check](#worker-17-checks) and another fresh report before treating the account as ready.

For local tests open the repository root in VS Code. Use the web interpreter and set the temporary variable to an existing folder containing genuine signed MT5, MetaEditor and MetaTester executables, with both support builds equal and at least 6230. The tests copy the three binaries into temporary directories. No MT5 session starts. The scheduler test simulates Windows Task Scheduler.

```powershell
$env:TRADEHUM_TEST_MT5_COMPONENTS = '<local MT5 installation folder>'
.\web\.venv\Scripts\python.exe -B -m unittest discover -s deploy/windows -p test_mt5_components.py -v
.\web\.venv\Scripts\python.exe -B -m unittest discover -s deploy/windows -p test_worker_update.py -v
```

Expect three tests and OK for each command. A skipped signed component test leaves the copy and preservation checks unverified.

## Worker 1.7 checks

In VS Code open the repository root and run these PowerShell commands on Windows. The template variable is for the disposable cleanup test. Choose a clean local template if the path differs. These use the isolated project test database and local Python interpreters. The native command includes the source and test directories for this shell only.

```powershell
$env:SIGNALDESK_TEST_MT5_BASE=(Resolve-Path -LiteralPath 'data\product_platform\terminal_provisioning\templates\075f1818-de61-4d7a-b348-8c439f9449c3\terminal64.exe').Path
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_terminal_liveupdate operations.test_terminal_update_recovery operations.test_terminal_desktop operations.test_terminal_profile operations.test_startup_handoff operations.test_terminal_activation operations.test_worker_release operations.test_remote_hosts operations.test_terminal_cleanup operations.test_enrollment operations.test_account_configuration operations.test_runtime_controls operations.test_recovery_evidence operations.test_native_authorization operations.test_live_signals portal.test_recovery_feedback --parallel 1 -v 1
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -B -m unittest test_p2_account_terminal_startup test_p2_paired_worker
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py reporting --parallel 1 -v 1
```

Look for OK on all three suites. The terminal activation tests deliberately submit malformed success records and log rejected fixtures. The last command tests reporting against disposable PostgreSQL. A connection timeout at startup means the suite did not run. Check local cluster access before retrying. Review any traceback, failure or unexpected skip. Test results do not confirm the deployed build.

On the paired server use its own update kit. Confirm a new signed agent 1.7 response with the [host checks](#worker-16-checks). Verify advancing broker capture times for each account. An initial stalled update requires at least five minutes of evidence and a subsequent automatic login check. Do not delete caches, repeatedly restart MT5, or use another server's update kit.

For an approved owner demo with automation off, no exposure and no running jobs, the following commands test the terminal separately from starting automation. In Linux substitute the owner username, demo UUID and approved configuration UUID. Review the returned status even when the command exits successfully.

```sh
cd /opt/tradehum/web
source /opt/tradehum/.venv/bin/activate
python manage.py product_account_configuration list --owner OWNER --account DEMO_UUID
python manage.py product_account_configuration activate-terminal --owner OWNER --account DEMO_UUID --configuration APPROVED_UUID
```

This can restart the private terminal and prepare its algorithm permissions. Require `ACCOUNT_RECONCILED_START_SEPARATELY`, zero orders sent and fresh position and pending-order counts. A blocked result is a failed check. Confirm a subsequent report separately.

## Worker 1.6 checks

In VS Code open the repository root and use PowerShell. The web interpreter runs the isolated Django test suite. The optional MT5 case must point to a known clean disposable template. Substitute the local template path as needed. The final command uses the native interpreter with the source and test directories on the current shell's Python path.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_terminal_liveupdate operations.test_terminal_update_recovery operations.test_terminal_desktop operations.test_terminal_profile operations.test_startup_handoff operations.test_terminal_activation operations.test_worker_release operations.test_remote_hosts operations.test_terminal_cleanup operations.test_enrollment --parallel 1 -v 1
$env:SIGNALDESK_TEST_MT5_BASE=(Resolve-Path -LiteralPath 'data\product_platform\terminal_provisioning\templates\075f1818-de61-4d7a-b348-8c439f9449c3\terminal64.exe').Path
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py operations.test_terminal_cleanup.TerminalCleanupTests.test_running_disposable_mt5 --parallel 1 -v 1
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -B -m unittest test_p2_account_terminal_startup test_p2_paired_worker
```

Expect OK on all runs. The first run skips the disposable terminal test if the template variable is unset. Run on a Windows desktop that can create hidden test windows. No broker credentials are necessary.

After applying the update kit to the enrolled server, verify its signed response from Linux. Replace OWNER and HOST with the owner username and registered machine name.

```sh
cd /opt/tradehum/web
source /opt/tradehum/.venv/bin/activate
python manage.py product_host_setup check-worker --owner OWNER --name HOST
python manage.py product_readiness --trading --owner OWNER
```

Confirm agent 1.6, the expected release hash, open terminal paths and advancing report timestamps. A persistent `PORTABLE_START_NOT_CONFIRMED` needs a journal and process path check. Do not repeatedly restart the worker, delete the roaming profile or terminate all terminals. Confirm a fresh no-order recovery result separately before treating the account as ready.

## 17 December · Phase 3 · Broker report freshness

On Linux run `python manage.py product_readiness --trading --owner OWNER` from the web directory with the virtual environment active. Replace OWNER with the owner username. `broker_reports_overdue` counts scheduled reports more than 150 seconds past their due time, allowing for a full login check. A zero count does not cover accounts without a schedule. Verify the last successful import and covered dates separately. The owner evidence page preserves the last collection result alongside any overdue warning.

To reproduce in VS Code use PowerShell at the repository root. The web interpreter uses the isolated Windows test cluster. For Linux use the local Compose web service with the disposable database below. Look for OK and database teardown. The Linux suite skips the Windows image lookup.

```powershell
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py reporting.test_collection reporting.test_controller_import operations.test_backup --parallel 1
.\web\.venv\Scripts\python.exe -B web/scripts/test_product.py reporting.test_terminal_discovery --parallel 1 -v 2
$testDb = 'WEB_TEST_DB_NAME=test_tradehum_paired_' + [guid]::NewGuid().ToString('N')
docker compose exec -T -e $testDb -e DJANGO_SETTINGS_MODULE=config.test_settings -e WEB_IDENTITY_EMAIL_ENABLED=0 -e WEB_BILLING_EMAIL_ENABLED=0 -e WEB_NOWPAYMENTS_ENABLED=0 -e WEB_SIGNAL_FALLBACK_MODE=off -e WEB_NATIVE_GRANTS_ENABLED=0 -e WEB_LIVE_SIGNALS_ENABLED=0 -e WEB_WORKER_GATEWAY_ENABLED=0 -e OPENAI_API_KEY= -e EXN_API_KEY= -e EXN_PRIVATE_KEY= web python -B web/manage.py test reporting operations.test_backup operations.test_activity_clock --noinput -v 1
```

## 17 December · Paired activation and runtime status

Start with the [1.5 upgrade and verification steps](paired_worker_recovery.md). From the Linux web directory with the project environment active, `python manage.py product_readiness --trading --owner OWNER` reports the current collector prerequisites, runtime counts and payment environment without creating credentials, starting accounts or submitting orders. Substitute the active owner username. Rerun after a worker upgrade and after demo activation. A healthy website or verified login alone is insufficient.

## 17 December · Phase 3 · Transfer trading settings

**Local PC** — Open the repository folder in VS Code, choose the repository's `venv\Scripts\python.exe`, and use PowerShell at its root. The usual Docker Compose web container must be running. This one-time operator tool reads the same reviewed broker settings as the owner panel and the five P2 fields in the local root `.env`. A local check never connects to the VPS.

```powershell
venv\Scripts\python.exe -B deploy/transfer_trading.py local
```

**Live server** — First deploy the same revision to Linux, connect via verified shared PuTTY, and pair the Windows worker. Check the worker name and approved broker template in [Terminal provisioning](https://tradehum.com/controllers/provisioning/). Use the destination owner username, Linux hostname from `hostname -s`, VPS host, and independently verified SSH host key. The SSH key here is the public PuTTY server fingerprint. Keep private values out of command arguments. Use the deployment reference outside the repository for site-specific values.

```powershell
$destination = @('--target','<Linux-host>','--machine','<Linux-hostname>','--host-key','SHA256:<verified-fingerprint>','--worker','<worker-name>','--owner','<owner-username>','--broker','Exness')
venv\Scripts\python.exe -B deploy/transfer_trading.py check @destination
venv\Scripts\python.exe -B deploy/transfer_trading.py apply @destination
```

Both remote actions transfer the reviewed rules, private channel mapping and five Telegram settings in memory through SSH. Use them only for an authorized destination. The first is read-only. The second performs its own preflight, applies missing settings once and compares again. Expect the final check to report zero new policies and no new Telegram file. Review runtime differences individually. A conflict, existing automation during a change, or a different destination owner requires review. Existing values are never silently replaced. The command preserves broker and server scope, targets the approved local gateway, and deliberately excludes active session files, execution consent, trades and account bindings. There is no need to repeat this on a normal code update.

In the owner panel use [Telegram connection](https://tradehum.com/controllers/telegram/) to sign in privately on the new host. Check the collector's prerequisites as described below. Account activation, route creation, publisher approval and live execution remain separate. A successful transfer alone cannot establish signal delivery.

**Payment + email** — The transfer requires sandbox NOWPayments, leaves the web environment untouched and sends no notifications.

**Offline verification** — The operator and systemd tests run with `venv\Scripts\python.exe -B -m unittest deploy.test_transfer_trading deploy.linux.test_service_units`. Run the integration tests below with the development database role that can create an isolated test database. Look for `OK` and destruction of the test database.

```powershell
$testDb = 'WEB_TEST_DB_NAME=test_tradehum_transfer_' + [guid]::NewGuid().ToString('N')
docker compose exec -T -e $testDb -e DJANGO_SETTINGS_MODULE=config.test_settings -e WEB_IDENTITY_EMAIL_ENABLED=0 -e WEB_BILLING_EMAIL_ENABLED=0 -e WEB_NOWPAYMENTS_ENABLED=0 -e WEB_SIGNAL_FALLBACK_MODE=off -e WEB_NATIVE_GRANTS_ENABLED=0 -e WEB_LIVE_SIGNALS_ENABLED=0 -e WEB_WORKER_GATEWAY_ENABLED=0 web python -B web/manage.py test operations.test_trading_transfer operations.test_linux_collector operations.test_account_configuration operations.test_worker_release --noinput -v 1
```

The Windows regression run used the following selection. The fallback tests use simulated broker fixtures. The Windows product tests need the local test cluster described below and use the web interpreter. Keep that cluster separate from Docker.

```powershell
venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_p2_fallback*.py'
web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_configuration operations.test_remote_hosts operations.test_fallback_service operations.test_fallback_api operations.test_worker_release operations.test_host_transfer portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real portal.test_browser.TemplateBrowserTests.test_owner_telegram_login_through_panel --parallel 3 -v 1
```

After deployment check the site in PuTTY. Each service should report `active` for this installation. Look for HTTP 200. A collector waiting for Telegram login needs a separate private sign-in. Once signed in, an installation without approved account routes should report `waiting_for_routes`.

```bash
cd /opt/tradehum/web
source /opt/tradehum/.venv/bin/activate
python manage.py check --deploy
python manage.py migrate --check
python manage.py product_signal_collector --check
systemctl is-active tradehum_web tradehum_worker_gateway tradehum_signal_collector tradehum_signal_interpreter
curl -sS --max-time 8 -o /dev/null -w 'health %{http_code}\n' https://tradehum.com/api/v1/health/
```

## 16 December · Phase 3 · Linux signal delivery

**Local PC** — Open the repository in VS Code, select `web\.venv\Scripts\python.exe` and use PowerShell at the repository root. The Linux tests use the existing Compose project. Start the isolated local PostgreSQL test cluster only if it is stopped. Stop only the instance you started. These checks have no live trading or Telegram dependency.

```powershell
web\.venv\Scripts\python.exe -B -m unittest deploy.linux.test_service_units
docker compose exec -T web python -B web/manage.py test operations.test_linux_collector --noinput -v 1
web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin E:\Software\PostgreSQL18\bin
web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_configuration operations.test_remote_hosts operations.test_worker_release operations.test_host_transfer portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real portal.test_browser.TemplateBrowserTests.test_owner_telegram_login_through_panel --parallel 3 -v 1
web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin E:\Software\PostgreSQL18\bin
```

**Live server** — Read-only checks on the Linux host in PuTTY. A running service can be waiting for configuration.

```bash
cd /opt/tradehum/web
source ../.venv/bin/activate
python manage.py check --deploy
python manage.py product_signal_collector --check
systemctl is-active tradehum_web tradehum_worker_gateway tradehum_signal_collector
```

The collector checks for the five approved Telegram fields, then the separate sign-in under **Connections & delivery → Telegram connection**, then authorized account routes, then the owner's **Prepare publisher transport** action. Use the owner page to sign in privately. A missing broker policy is managed under **Windows hosting → Terminal provisioning**. Do not insert account routes manually. The equivalent publisher command is `python manage.py product_publisher_setup --owner <owner-username>` and its output contains private route IDs. The prepared state only confirms prerequisites. Confirm the collector receives and delivers approved messages separately. See [Linux deployment](linux_central_phase1.md).

**Payment + email** — No changes. Keep NOWPayments in sandbox.

## 16 December · Phase 3 · Owner Telegram connection

**Local PC** — From the repository root in PowerShell, use the running local web container and the project's existing isolated PostgreSQL test cluster. These checks use fixtures. The browser test simulates Telegram responses. Expect 3 and 52 tests respectively with `OK`.

```powershell
docker compose exec -T web python -B web/manage.py test operations.test_linux_collector --noinput -v 2
web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin E:\Software\PostgreSQL18\bin
web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_owner_telegram_login_through_panel operations.test_account_configuration operations.test_fallback_service operations.test_fallback_api --parallel 1 -v 1
web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin E:\Software\PostgreSQL18\bin
```

**Live server** — The [owner Telegram connection page](https://tradehum.com/controllers/telegram/) uses the active Linux interpreter for sign-in. The root `.env` supplies the five P2 fields on Windows. On Linux the sign-in child accepts only those five collector settings from the process or the dedicated collector file. A disconnected result is expected before a separate Telegram sign-in. A publisher additionally requires approved routes. From the web directory with the virtual environment active, `python manage.py product_publisher_setup --owner ajay` is the publisher preparation action and can issue a scoped key. It is not a status check.

**Payment + email** — Leave NOWPayments in sandbox. Neither suite requires live payment or email keys.

## 16 December · Phase 3 · Automatic Windows process status

In VS Code, open `trade_ai`, select `web\.venv\Scripts\python.exe` and open PowerShell at the repository root. The temporary test database name below separates these checks from the application database. Use local PostgreSQL with the project's test dependencies and Chromium installed.

```powershell
node --check web/portal/static/portal/terminal_status.js
node --check web/portal/static/portal/worker_check.js
$env:WEB_TEST_DB_NAME='test_th_process_monitor'
.\web\.venv\Scripts\python.exe -B web/manage.py test portal.test_process_monitor portal.test_browser.TemplateBrowserTests.test_process_status_refreshes_without_a_click_or_navigation portal.test_hosting_guide operations.test_remote_hosts portal.test_browser.TemplateBrowserTests.test_worker_check_reports_in_place_and_handles_expiry portal.test_browser.TemplateBrowserTests.test_update_command_and_new_agent_are_confirmed_in_place portal.test_browser.TemplateBrowserTests.test_windows_host_setup_browser_and_unchanged_limits operations.test_host_setup operations.test_capacity_reservations.ReservationTests.test_drain_blocks_new_work_and_preserves_existing_use_and_bookings operations.test_worker_release portal.test_browser.TemplateBrowserTests.test_cleanup_hold_and_automatic_release_on_terminal_limits portal.test_browser.TemplateBrowserTests.test_owner_can_find_transfer_destinations_on_desktop_and_mobile reporting.test_terminal_discovery --keepdb --noinput --verbosity=1
git diff --check
```

Node checks both scripts for syntax errors. Django runs owner permissions, shared checks, host enrollment, terminal discovery, cleanup, filtering, paging and Chromium journeys using test accounts and simulated worker replies. Expect `OK`. Git checks whitespace. No broker credentials or live trading are required.

For local UI inspection with an already configured Docker stack, run `docker compose up -d` from the same folder. In the owner workspace open **Windows hosting → Servers & waiting customers → server name**. Leave **Terminals on this server** visible. Also check **Windows hosting → Windows terminal slots**. Keep unsaved search text in the field. A paired, online worker with assigned terminals should supply new process times automatically without navigation, typically every 30–45 seconds. Hidden pages pause polling. **Unknown** indicates an unavailable or incomplete sample. Check heartbeat freshness and worker enrollment if it persists. The manual check is optional.

After publishing the web code and static assets on Linux, verify at least two automatic updates against the Windows process list and fresh account reports. Keep the terminal limit at ten, concurrency at one and trading disabled. No worker update, pairing command, configuration change or database migration is needed for this UI change.

## 16 December · Phases 3 and 8.6g · Verify remote check limits and freshness

**Current server** · The Linux gateway enforces the concurrent login limit from `b65a241` and includes retry priority from `43073cc`. These entries supersede the original observations on overlap below. Keep the Windows worker paired at version 1.4. Leave the ten owner demos and their trading switches unchanged. No worker command, database migration or reinstallation is needed for these scheduling changes.

1. Sign in as the owner. Open **Windows hosting → Windows terminal limits**. Confirm **10/10** in use, **1** concurrent check, no cleanup and a recent heartbeat. In **Account setup requests**, check that all ten are connected. Under **Accounts**, confirm verified demo logins and automation off between rechecks.
2. In **Trades & reports**, check each account and the combined view over at least two complete rechecks per account. A new successful snapshot must follow each recheck. Reconcile funding separately from trading results. Check that report age remains below 120 seconds and no fresh position or order appears. A brief in-progress state should resolve. A repeated delay or failed check means hold the batch and review event times before increasing capacity.
3. Compare host login start and finish events with the actual successful snapshot receipts. Count in-flight login leases, excluding expired leases. Measure report age from the previous broker observation through the next receipt. A stale report can occur even if the HTTP request itself was fast. Review Windows Task Manager for sustained CPU pressure and memory growth during the same period.

**Isolated regression run** · In VS Code open `trade_ai`, select `web\.venv\Scripts\python.exe` and open a PowerShell terminal at the repository root. This machine has the existing isolated PostgreSQL cluster on loopback port 55438. Check its status first. Start only if stopped and stop only if you started it for the run. The test runner uses disposable databases.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py status --bin E:\Software\PostgreSQL18\bin
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin E:\Software\PostgreSQL18\bin
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_remote_hosts operations.test_enrollment operations.test_existing_enrollment operations.test_host_setup operations.test_fleet operations.test_host_transfer operations.test_account_auto_recovery operations.test_managed_host_recovery worker_gateway reporting --parallel 3
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin E:\Software\PostgreSQL18\bin
```

Expect `OK` after 421 tests at this revision. A connection error means first check the local cluster status. If a second concurrent claim returns `VERIFY` with a one-check host, the host limit is broken. If login checks never resume, inspect the retry and report deferral deadlines.

## 16 December · Phase 3 · Batch of four additional owner demos

1. **This batch is full at 10/10.** Leave automation off, skip account creation and check the status in **Windows hosting → Windows terminal limits**. Keep the existing worker paired. Earlier versions allowed overlapping login checks. Follow the updated checks above.
2. For a future repeat with free slots, use [Accounts](https://tradehum.com/accounts/) and select **Add account → Exness → Demo** for each demo. Use a distinct login, its exact server and trading password. Count pending and assigned demos toward the ten-account target. Save each once.
3. Expect ten verified logins and fresh reports for each. Pause if checks repeatedly fail, CPU stays high or report ages exceed two minutes. Stop further submissions first. Reducing the ceiling does not remove running terminals. To reduce actual load, identify the test accounts to retire, verify cleanup and then lower the ceiling within the supported occupancy range.

Optional read-only host check in the production Linux environment, from `/opt/tradehum/web` with the project virtual environment active, is `python manage.py product_host_setup list --owner ajay`. Check the live occupancy in the dashboard before changing anything.

## 16 December · Phase 3 · Add a seventh demo on the existing Windows host

1. In the owner workspace, open **Windows hosting → Windows terminal limits**. Confirm the paired host accepts bookings, with **6/7 in use**, one free, no reservations and no cleanup. Keep concurrent checks at one. If the counts differ, check assignments before adding another account. No new pairing, installation, restart or manual resize is needed.
2. Under [Accounts](https://tradehum.com/accounts/) choose **Add account → Exness → Demo**. Enter a distinct seventh demo's login, exact MT5 server and trading password privately. Save once and leave automation off on all seven accounts.
3. Expect **Demo login verified** and **7/7 in use**. Open that demo's **Reports**, check the account selection and confirm its funding entry if funded. If setup stalls, keep the account intact for diagnosis and pause further additions.
4. Before raising capacity, check for seven distinct terminal processes, matching assignments, two scheduled login rechecks and fresh reports after each. Reconcile reporting and check gateway errors. Monitor CPU recovery between peaks and verify reporting through a longer run. Pause if CPU stays high or reports fall behind.

## 16 December · Phase 3 · Add the sixth demo on the existing Windows host

1. From the production owner workspace, open **Windows hosting → Windows terminal limits**. The existing paired server should be accepting assignments with **5/6 in use**, one free, no reservations and no pending cleanup. Check for assignment changes if these numbers differ. Leave the setting for concurrent login checks at one. No worker installation, pairing, restart or manual limit change is needed.
2. In [Accounts](https://tradehum.com/accounts/), choose **Add account**, Exness and Demo. Supply a distinct sixth demo, its exact MT5 server and its trading password privately. Save once. Leave automation off on all accounts.
3. Expect **Demo login verified**, one new funding entry under that demo's **Reports** if it was funded, and **6/6 in use**. Preserve any failed setup for diagnosis. Pause further additions if verification stalls or reporting fails to advance.
4. Before testing a higher limit, verify six distinct processes, two scheduled login checks and fresh reports per demo. Check CPU peaks and how quickly utilization drops between checks, report intervals, coverage and gateway errors. The five-demo run showed brief CPU bursts. Leave the ceiling unchanged if checks fall behind or utilization stays high.

## 16 December · Phase 3 · Fifth demo on the existing Windows host

1. In the production owner workspace, open **Windows hosting → Windows terminal limits**. At the last check the paired host was accepting assignments with **4/5 in use**, one free, no reservations and no cleanup. If that has changed, check the existing assignments first. Leave concurrent checks at one. Skip installation, pairing, restarts and resizing.
2. Open [Accounts](https://tradehum.com/accounts/) → **Add account**. Choose Exness and Demo, enter one new demo login, its exact MT5 server and its trading password privately, then save once. Leave automation off on every account.
3. Check that the fifth demo reaches **Demo login verified**. Check **Reports** for the correct account and its funding activity. Expect **5/5 in use** after assignment. If a check fails, keep the original entry for diagnostics and pause further additions.
4. Before any higher limit, match five distinct terminals in a fresh signed health check, verify two scheduled rechecks and fresh reports after them for every demo, and repeat coverage, load and resource checks. A login badge alone does not verify reporting.

## 16 December · Phase 3 · Fourth demo ready for the owner

After reconnecting, the three existing owner demos passed the overnight login and accounting checks. With 3/4 still in use and one available, open **Accounts → Add account** and add a single distinct Exness MT5 demo. Keep automation off. The fourth-demo checklist below covers placement and verification. Skip installation, pairing and resizing. Check current availability again if time has elapsed.

## 16 December · Phase 3 · Reconnect from the main Windows PC

Open **Windows hosting → Server access** (`/controllers/hosting/access/`) in the owner workspace. Reconnecting to a paired server does not require a new installation or pairing command.

1. On your own PC press **Win + R**, type `powershell`, then press **Enter**. Use **Copy command** under **Open the Linux console**. Paste and run the whole command once, enter the root password only at the private prompt, and run `hostname`. Leave the verified session open.
2. Open a second ordinary PowerShell window as the same Windows user. Run the guide's sharing check. A zero exit code means the shared session is usable. Close only the second window. A PuTTY window alone is sufficient for manual work but might not provide sharing.
3. On the main PC use **Win + R** again. Run the Windows command from the guide, select **More choices → Use a different account** if necessary, and sign in using the VPS Administrator account. Verify any certificate warning against a previously trusted thumbprint. Check `hostname` on the remote desktop.
4. On Linux run `systemctl is-active tradehum_web tradehum_worker_gateway`. Expect two active services. In the owner panel confirm the worker heartbeat, assignments, free slots and fresh account reports. Recheck the three existing demos before continuing with the fourth below.
5. When finished, close Remote Desktop with **Disconnect**. Leave the VPS user signed in. When shared work has finished, run `exit` in the Linux console.

**One-time guide settings per deployment** · The optional six `WEB_GUIDE_` values in `web/.env.example` are display references. Set them in the ignored `web/.env` locally or `/etc/tradehum/web.env` on Linux. Copy just those six lines from the local file when the machines match. Use numeric IPv4 addresses, hostnames, the Plink SHA256 host key fingerprint and the 40 hexadecimal characters shown under the RDP certificate's Thumbprint field. Never put passwords, private keys or worker commands in those fields. If a reference changes, verify it independently before replacing it. Deploy the code and collect static files, then restart the web service for settings changes. No migration or worker upgrade is needed. Missing or malformed references leave manual directions in place for the affected server.

## 16 December · Phase 3 and 8.6g · Fourth owner demo on the paired server

The Windows server is paired and runs worker 1.4. The production terminal limit was raised to four with one concurrent check. Skip pairing, installation, restart and resize if the conditions below still hold.

1. **Owner on TradeHum** · Open [Windows terminal limits](https://tradehum.com/controllers/hosts/). Check for **3/4 in use**, one available, no reservation or cleanup, and a recent heartbeat. If capacity is unavailable, review [Account setup requests](https://tradehum.com/controllers/hosting/requests/) and the latest worker response first.
2. **Owner on TradeHum** · In [Accounts](https://tradehum.com/accounts/) select **Add account** once. Enter a fourth distinct Exness MT5 **demo** login, the exact demo server and the password in the form. Leave **Activate trading** off. Keep the existing three demos.
3. **Check placement** · Expect **4/4 in use**, four distinct active slots on the existing host, and four cards marked **Demo login verified** with automation off. Open each **Reports** link. Check the selected label and balance history. A funding entry is a cash flow. An empty Trades filter is expected when there are no trades.
4. **Verify sustained collection** · Check fresh snapshots after two scheduled login rechecks per demo. Compare totals, timestamps and gaps. Sample Windows CPU and memory during checks. If verification stalls, inspect the failed check and newest report before retrying. Hold at four until these checks pass. Preserve all four accounts unless the owner designates one for removal.

Optional operator checks on Linux follow. Substitute the actual owner username, worker name, TradeHum account UUID and two UTC timestamps within the captured history. Run the last two commands for each demo.

```sh
cd /opt/tradehum/web
source /opt/tradehum/.venv/bin/activate
python manage.py product_host_setup list --owner OWNER
python manage.py product_host_setup check-worker --owner OWNER --name HOST_NAME
python manage.py product_enrollment status --user OWNER --account ACCOUNT_UUID
python manage.py product_report_audit --account ACCOUNT_UUID --start START_ISO --end END_ISO
```

Look for an up-to-date worker response matching the approved template, successful login checks, and `COVERED_ACCOUNTING_MATCHED` with zero coverage gaps. The enrollment event `CREDENTIALS_ENROLLED` records initial setup and is expected once on a new account. Count failed checks using failure fields and actual error codes.

## 16 December · Phase 3 and 8.6g · Third demo on an already paired host

**Current state** · Worker 1.4 and the two-demo recovery check passed. The limit is already three. Skip the installation, update and resize commands for this test.

1. Open [Windows terminal limits](https://tradehum.com/controllers/hosts/). Expect **2/3 in use**, one available and no cleanup. If the host is offline or already full, check [Account setup requests](https://tradehum.com/controllers/hosting/requests/) before adding another demo.
2. Under the owner login open [Accounts](https://tradehum.com/accounts/) → **Add account**. Use a different Exness MT5 demo with its own login and assigned demo server. Enter its password only in TradeHum. Save once. Keep **Activate trading** off.
3. Verify automatic placement on the existing server and **3/3 in use**. Confirm all three cards reach **Demo login verified**. Use each **Reports** link to verify the filter and broker rows. Check repeated captures, daily coverage and two scheduled rechecks per demo. For a recovery test confirm fresh observation and reporting timestamps after restart.
4. Reserve cleanup testing for a demo specifically designated for deletion. Confirm its process and managed files disappear, the slot returns and the other reports continue. Do not delete either baseline demo.

Optional Linux equivalents from `/opt/tradehum/web` follow. Replace OWNER, HOST_NAME and ACCOUNT_UUID with the operator, paired host name and TradeHum account UUID. Replace the dates with ISO timestamps including UTC offset inside the collected interval.

```sh
cd /opt/tradehum/web
source /opt/tradehum/.venv/bin/activate
python manage.py product_host_setup list --owner OWNER
python manage.py product_host_setup check-worker --owner OWNER --name HOST_NAME
python manage.py product_enrollment status --user OWNER --account ACCOUNT_UUID
python manage.py product_report_audit --account ACCOUNT_UUID --start START_ISO --end END_ISO
```

A worker check queues a signed response. Verify it in Windows hosting. Expect `COVERED_ACCOUNTING_MATCHED` and no gaps for the audited period. A cash flow is separate from a trade.

## 16 December · Phase 3 and 8.6g · Check reporting after a Windows worker update

1. Sign in as the owner. Open [Windows hosting → Account setup requests](https://tradehum.com/controllers/hosting/requests/) and check both saved demos. Keep trading off. For a paired host use the matching **update**, without repeating first-time pairing. Leave the two existing accounts and their passwords in place.
2. For this read-only two-demo test use only the new handoff files. Copy `TradeHum-Worker-1.4.zip` onto the enrolled Windows server desktop. Keep the original name and leave it zipped. Open **Windows PowerShell → Run as administrator → Yes** on that VPS. Paste the complete contents of `TradeHum-Update-Worker-1.4.txt` once and press Enter. This checks the host, package digest and running task, stages the release for the enrolled machine and restarts that task. An error or rollback means stop and inspect the result before proceeding. Never use this machine-specific command for another server.
3. Request a fresh worker check under Windows hosting. Expect **Agent 1.4**, the approved build, the running release matching the published release and **two** distinct open terminals. Check [Accounts](https://tradehum.com/accounts/) for both login results. If a retry was already scheduled, allow the displayed retry time to pass. Keep the same credentials unless the broker actually rejects them.
4. For each demo, open **Reports**. Confirm a new timestamp after restart, followed by another independent observation and advancing coverage through the next periodic login check. Flat positions or no new deals can be valid. A stale timestamp with an open terminal needs investigation. A worker heartbeat alone is insufficient. Verify unique deal IDs, continuous windows, cash flows and net totals. Keep capacity at two until both pass.
5. Developer verification from the repository root in VS Code, with the disposable project PostgreSQL cluster running on port 55438 and the project Python environments installed. The first run checks worker and host behavior. The second adds reporting, lifecycle, gateway and selected browser tests. The shell variable points to the signed credential-free MT5 test template. Only run this second command with that file present.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_remote_hosts operations.test_worker_release operations.test_terminal_desktop --parallel 1 -v 1
$env:SIGNALDESK_TEST_MT5_BASE = (Resolve-Path 'data/product_platform/capacity-test/build/runtime/base/terminal64.exe').Path
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_remote_hosts operations.test_provisioning portal.test_local_tunnel worker_gateway reporting portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete portal.test_browser.TemplateBrowserTests.test_delete_confirmation_and_validation_use_translucent_scarlet portal.test_browser.TemplateBrowserTests.test_remote_lookup_failure_and_success_refresh_without_activation portal.test_browser.TemplateBrowserTests.test_remote_registration_follows_login_and_partner_until_closed portal.test_browser.TemplateBrowserTests.test_owner_retry_can_be_paused_edited_resumed_and_removed operations.test_terminal_desktop operations.test_existing_enrollment operations.test_terminal_activation operations.test_terminal_cleanup operations.test_terminal_profile operations.test_terminal_update_recovery operations.test_host_transfer operations.test_worker_release --parallel 1 -v 1
```

Expect `OK` and disposal of the isolated test database. These tests cannot confirm a broker session on the VPS.

## 16 December · Phase 3 and 8.6g · Retry controls and paired reporting

### Check an existing account

1. Open **Accounts → Review connection** for the demo with a scheduled retry. **Stop automatic checks** prevents new checks. A check already in progress may finish on Windows, but Linux rejects its late result. Pausing retains the reservation and stops neither the shared Windows agent nor another account.
2. Use **Resume verification** to keep the existing credentials. If you actually need to correct the saved password, open **Update MT5 credentials**, confirm the full numeric login and save the new trading password. This replaces TradeHum's saved credential and resumes verification. It does not change the password at the broker.
3. For an account you intend to remove, choose **Delete account**, enter the exact displayed account name and select **Permanently delete account**. Login verification is not required. Watch the account disappear and confirm Windows acknowledges cleanup before counting the slot as free. Leave the two test demos intact for the next acceptance check.

On the Linux host in `/opt/tradehum/web` use the TradeHum virtual environment. The UUID is the TradeHum account identifier from the connection URL. Use the authorized operator username. Choose just the action you need.

```sh
cd /opt/tradehum/web
source /opt/tradehum/.venv/bin/activate
python manage.py product_enrollment status --user OWNER --account ACCOUNT_UUID
python manage.py product_enrollment pause-verification --user OWNER --account ACCOUNT_UUID
python manage.py product_enrollment resume-verification --user OWNER --account ACCOUNT_UUID
python manage.py product_enrollment enroll --user OWNER --account ACCOUNT_UUID
```

Pausing returns `VERIFICATION_PAUSED`. Resuming returns `REMOTE_VERIFICATION_PENDING`. The enroll action prompts privately. An ineligible or already verified account rejects the pause. These actions never request an order.

### Update the already paired read-only demo host

1. Confirm that only the two designated demo accounts are assigned, trading is off, and no deployment, deletion, transfer or active trading session is underway. Use the existing pairing. Do not generate a new enrollment code.
2. Copy the **host-specific** verified update kit to that Windows VPS desktop. The kit and its checksum must correspond to the approved release. The one-off update block supplied with the kit checks the VPS name, administrator rights, archive digest, host identifier and staged generation before restarting the existing task. It cannot be reused for a different host.
3. On that VPS open Windows PowerShell as Administrator. Paste the entire supplied update block once. The ordinary `Update-Worker.ps1` stage alone takes effect on the next worker start. The supplied block also restarts **TradeHum Remote Worker** for this read-only two-demo test. Do not use the empty-host activation switch here.
4. In **Windows hosting**, request a fresh worker check. Confirm agent 1.3, running release matching the published digest and two distinct open account terminals. A running scheduled task by itself cannot prove which generation passed its startup check. An old reported version or rollback means the update has not been verified.
5. Confirm both **Demo login verified** badges, advancing read-only observations and per-account report snapshots with advancing coverage. A recent heartbeat by itself does not establish reporting. If checks were paused, resume only the pending demo. If startup fails again, record the new result and inspect the assigned journal. Keep capacity at two. Do not infer the safe terminal limit from queue tests.

### Reproduce the local regression checks

Open `trade_ai` in VS Code, select `web\.venv\Scripts\python.exe` and open PowerShell in the repository root. Use the existing isolated test database configuration. These commands do not require changes to production settings. The optional terminal cleanup test needs the existing credential-free capacity-test base.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin 'E:\Software\PostgreSQL18\bin'
$env:SIGNALDESK_TEST_MT5_BASE = (Resolve-Path 'data/product_platform/capacity-test/build/runtime/base/terminal64.exe').Path
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_remote_hosts operations.test_provisioning portal.test_local_tunnel worker_gateway reporting portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete portal.test_browser.TemplateBrowserTests.test_delete_confirmation_and_validation_use_translucent_scarlet portal.test_browser.TemplateBrowserTests.test_remote_lookup_failure_and_success_refresh_without_activation portal.test_browser.TemplateBrowserTests.test_remote_registration_follows_login_and_partner_until_closed portal.test_browser.TemplateBrowserTests.test_owner_retry_can_be_paused_edited_resumed_and_removed operations.test_terminal_desktop operations.test_existing_enrollment operations.test_terminal_activation operations.test_terminal_cleanup operations.test_terminal_profile operations.test_terminal_update_recovery operations.test_host_transfer operations.test_worker_release --parallel 1 -v 1
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting.test_broker_import reporting.test_history_clock --parallel 1 -v 1
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_remote_hosts operations.test_enrollment --parallel 1 -v 1
```

The temporary environment variable points at the test executable for the process cleanup check. Expect Django to print `OK` and destroy the temporary database. The first run covers Chromium, Windows desktops, cleanup, the gateway and reporting. The focused runs cover command fixtures, the new CLI and account isolation. Stop the local cluster only if you started it and nobody else needs it.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin 'E:\Software\PostgreSQL18\bin'
```

## 15 December · Phase 3 and 8.6g Windows VPS capacity check

### Standalone Windows test

1. On the main PC open `trade_ai` in VS Code. Use a Python 3.13 x64 installation with Tcl/Tk. Select `venv\Scripts\python.exe`. No change to `.env` is needed. The test uses the existing local release under `data/product_platform/windows-releases`.
2. For an existing kit skip the build and go to step 4. For a new kit start with an empty `data/product_platform/capacity-test` directory. Preserve earlier results separately. In a PowerShell terminal at the repository root run the following commands. The first tests the safety limits. The second builds the private ZIP. The last commands check the MT5 publisher and run a local two-terminal smoke test.

```powershell
.\venv\Scripts\python.exe -m unittest deploy.windows.test_capacity_check -v
.\venv\Scripts\python.exe -I -S deploy\windows\build_capacity_check.py
$p = 'data\product_platform\capacity-test\build\runtime'
$signature = Get-AuthenticodeSignature -LiteralPath "$p\base\terminal64.exe"
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'CN=MetaQuotes Ltd\.') { throw 'MT5 signature verification failed' }
& "$p\python.exe" -I -u "$p\capacity_check.py" --smoke
```

3. Expect `OK`, rows for 1 and 2 terminals and explicit removal confirmation. The build checks the release digest and the terminal digest. Do not continue on any error. The files include internal test code and a vendor binary. Keep them on your own machines.
4. On the main PC copy `data\product_platform\capacity-test\transfer\TradeHum VPS Check.zip` through Remote Desktop onto a dedicated empty Windows test server. Leave the clipboard alone until the copy finishes. Do this before any customer accounts are assigned.
5. On the Windows VPS right-click the ZIP and choose **Extract All → Extract**. Open the extracted folder, double-click **Start capacity check.cmd**, then click **Start capacity check** once. Leave MT5 login prompts untouched. Stay signed in. To finish early use **Stop and clean up** and wait for the test to exit. No global Python installation, owner login, broker password or gateway configuration is needed for this test.
6. Inspect `runtime\Results-<date>-<time>\summary.txt`, `starts.csv`, `bursts.csv` and `samples.csv`. Retain the results before removing the kit. If it stopped unexpectedly inspect `issue.txt` and `errors.log`. Check that all temporary MT5 processes and their scoped folders were removed before rerunning. Never clear shared MetaQuotes data.

For the already extracted first version on the test VPS, open **Desktop → TradeHum VPS Check → runtime → Detailed test → Start detailed test.cmd** and click **Start capacity check**. This folder contains the updated script and launcher. The original top-level launcher on that machine still runs the first version. A fresh build from the updated source uses the detailed test by default. Both write to distinct timestamped folders under `runtime`.

The detailed test stages are 1, 3, 4, 5, 6, 7, 8, 10, 12, 14 and 16 real portable terminals with no login. The host baseline lasts 20 seconds. Each stage gets a 20-second warmup and 12-second idle window before 24 bursts approximately 2.5 seconds apart. Each terminal has a parallel test process using the account message handler with a simulated broker and fresh state. Each burst measures the slowest process reaching its second simulated send. The measurement starts immediately before dispatch to those processes. MT5 network time, market history, gateway delivery and broker responses are outside this interval.

In the detailed `samples.csv`, `mt5_pct` and `worker_pct` use elapsed CPU time for only the terminals and synthetic account processes started by this run. Both are percentages of total host CPU capacity. The residual `other_pct` includes the OS, harness and all other work. Counters are sampled sequentially so small rounding differences are expected. Compare only matching phases. The 15 December first run recorded whole-server CPU only.

The tool stops the ramp on process failure, sustained CPU above 90% for eight samples, free RAM below the larger of 2 GiB and 20%, or less than 8 GiB free disk. Stage limits are p95 CPU above 80%, free RAM below 25%, or a burst above 3 seconds. These are protective limits for the experiment. Do not use the last row as the production slot limit.

### Deployment checks after the standalone run

**16 December, Dhaka time** · The gateway and release are installed. EU Windows 01 passed the first connected check and has one additional slot for the [second connected demo](#second-connected-demo). Skip installation and pairing for this host. Never run initial publication again to fix a missing heartbeat. The standalone Windows measurement kit is independent of pairing.

1. Open [Windows servers](https://tradehum.com/controllers/hosting/#servers) as owner. Select the machine name. If already enrolled, check its heartbeat and choose **Check worker connection**. For an existing offline installation check the scheduled task and the restricted gateway route before considering reinstallation.
2. For the registered but unenrolled VPS, open [Worker pairing](https://tradehum.com/controllers/hosts/pairing/#remote-workers) on the main PC. Use **Get setup command → Copy command**. Inside that VPS run the complete command once in administrator Windows PowerShell. Enter its current code under the correct server and choose **Approve Windows worker** within ten minutes.
3. Check for a new authenticated heartbeat and the running release. On the first server verify the approved MetaQuotes signature, executable hash and size against the reviewed archive. See [operator commands](remote_windows_phase2.md) for the initial template approval. Require a fresh **Worker responded** result, **Matches approved template** and **Up to date**. Keep admission paused until the test queue is isolated. Pairing requires no customer, broker login or payment.
4. For another VPS, restrict both the Linux firewall and the worker Nginx listener to include that server's verified source IP before pairing. Use a new machine identifier. Retain the existing gateway key and never copy worker state between servers.

For a read-only verification in PuTTY on Linux, use the root prompt and run these commands. The first displays the deployed revision and the installed services. The two checks run under the existing service account, using the confirmed production settings link and a read-only database session. They must exit successfully. The last command shows the application queue consumers and counts.

```bash
cd /opt/tradehum/web
git rev-parse --short HEAD
systemctl list-unit-files 'tradehum*' --no-pager
systemctl list-units --type=service --state=running 'tradehum*' --no-pager
systemctl is-active tradehum_worker_gateway
curl -q --noproxy '*' --resolve tradehum.com:18445:127.0.0.1 -fsS -o /dev/null -w 'Installer HTTP %{http_code}\n' https://tradehum.com:18445/setup/windows/
runuser -u tradehum -- env PGOPTIONS='-c default_transaction_read_only=on' /opt/tradehum/.venv/bin/python -B manage.py migrate --check && echo 'Migrations current'
runuser -u tradehum -- env PGOPTIONS='-c default_transaction_read_only=on' /opt/tradehum/.venv/bin/python -B manage.py check --deploy
rabbitmqctl -q list_queues -p tradehum name consumers messages_ready messages_unacknowledged
```

The first server needs a trusted HTTPS gateway and a reviewed terminal pin for login verification. Automation has its own policy gate. There is no previously approved server to copy from on an empty deployment. Check these independently of the public health page. Keep the gateway restricted to the intended host. Do not enable live signals or trading permissions for this check.

### First connected demo

1. On the main PC sign in as the owner at [Accounts](https://tradehum.com/accounts/). If the intended demo exists, open **View connection** and skip creation. Otherwise select **Add account → Demo**, give it a label and confirm **Exness**. Enter the exact demo MT5 server, numeric login and trading password privately. Click **Connect account** once. No package, customer profile or pairing is required. Leave **Activate trading** untouched.
2. In [Windows hosting](https://tradehum.com/controllers/hosting/#servers) open **EU Windows 01** and select **Check worker connection**. Require a fresh reply, matching template and up-to-date release. A slot can read **1/1** before login succeeds. Require **Demo login verified**, a matching installed account, a fresh **Open** observation and advancing account observation times. Investigate stale checks before increasing capacity.
3. For the equivalent optional diagnostics in PuTTY at the production Linux root prompt, run the following. The second management command requests a new check. Its request ID only confirms submission. Wait for the reply on the server page. The last command prints status counts without account identities.

```bash
cd /opt/tradehum/web
source /opt/tradehum/.venv/bin/activate
python manage.py product_host_setup list --owner ajay
python manage.py product_host_setup check-worker --owner ajay --name eu-win-01
python manage.py shell -c "from operations.host_setup import machines_with_counts, machine_counts; print(machine_counts(machines_with_counts().get(name='eu-win-01')))"
```

### Second connected demo

1. Keep the existing owner demo. At the start of this stage **EU Windows 01** has two slots, one concurrent check, one installed account and no waiting customers. Confirm the counts at [Windows terminal limits](https://tradehum.com/controllers/hosts/). If two accounts are already present, skip registration. If the counts differ, inspect the existing assignments first.
2. Under [Accounts](https://tradehum.com/accounts/) choose **Add account → Demo** for one distinct Exness demo. Use its own server, numeric login and trading password. Click **Connect account** once. Leave automation off. No additional installation or pairing is needed.
3. Repeat the checks above. Verify **2/2** in use, zero reserved, zero cleanup, both logins verified and two independent observations that advance over several cycles. A short automatic recheck can change the login label while the terminal remains open. Watch for stale observations or failures. On the Windows VPS right-click the taskbar, open **Task Manager → Details** and check the `terminal64.exe` processes under LOCAL SERVICE. Use **Performance** for CPU, memory and disk spot checks.
4. Under the production Linux root prompt the following optional diagnostic counts verified demos, fresh read-only workers and broker report rows separately. It prints no identifiers or credentials. A verified login can coexist with absent report history.

```bash
cd /opt/tradehum/web
source /opt/tradehum/.venv/bin/activate
python manage.py shell -c "from datetime import timedelta; from django.utils import timezone; from operations.models import AccountWorker, BrokerEnrollment; from reporting.models import BrokerSnapshot, CollectionProgress; from trading.models import TradingAccount; demos=TradingAccount.objects.filter(owner__username='ajay',environment='demo',accountworker__slot__host__name='eu-win-01'); print('Demos',demos.count(),'verified',BrokerEnrollment.objects.filter(account__in=demos,enabled=True,verified_at__isnull=False,code='DEMO_LOGIN_VERIFIED').count(),'fresh',AccountWorker.objects.filter(account__in=demos,code='READ_ONLY_READY',last_success_at__gte=timezone.now()-timedelta(seconds=90)).count(),'report cursors',CollectionProgress.objects.filter(account__in=demos).count(),'snapshots',BrokerSnapshot.objects.filter(account__in=demos).count())"
```

The current Linux fleet collector expects a local terminal. It cannot collect from a remote Windows path. Keep broker reporting open until the remote capture and import path is tested. Do not increase the limit from memory estimates alone. Preserve the original account during cleanup tests.

### Separate customer and scaling tests

Use an eligible owner demo for connection testing. Paid customer packages require a real Exness account and the normal affiliation check. Demo-only testing cannot certify that paid flow. Use the [server overview](https://tradehum.com/controllers/hosting/) and [setup queue](https://tradehum.com/controllers/hosting/requests/) to confirm the destination for each test. Do not resume public assignments just to make a test pass.

Use the production owner panel's **Windows hosting → Servers & waiting customers** and the [hosting guide](../web/portal/templates/portal/hosting_guide.html). A production worker needs its own HTTPS gateway, matching release, operator approval and test-only accounts with execution disabled. Confirm the correct deployment and an isolated queue before admitting work.

1. Run the waiting-customer scenario in an isolated environment with notifications contained. With no accepting server, submit one eligible paid test account and verify exactly one waiting request. For a new machine complete registration and pairing above. An existing healthy worker needs no second install.
2. On the server page use **Check worker connection**. Verify a fresh response, approved template and correct host. Resume assignments only when all eligible work is approved for this test. Check the waiting request moves once, the account maps to that host and MT5 verifies the intended login. Leave execution off.
3. Repeat with the server already online. Verify the count, the account-specific terminal and housekeeping after a test account is removed. Confirm released or re-reserved capacity and absence of the matching portable and roaming folders. Preserve unrelated installations.
4. For sizing, repeat a sustained trial under representative quotes with separate authorized demo logins. Record host CPU and RAM, commit, disk latency, history growth, missed heartbeats, queue delays, the slowest end-to-end simulated dispatch and recovery. Validate one additional stage of headroom. A disconnected or short test cannot approve a production limit.

### Local allocation regression

For the existing test cluster on this main PC, first check its status in a PowerShell terminal at the repository root. If it is stopped, use the second command. Skip startup when it is already running. Do not initialize an existing cluster.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py status --bin 'E:\Software\PostgreSQL18\bin'
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin 'E:\Software\PostgreSQL18\bin'
```

Use the isolated PostgreSQL cluster described below. The explicit port selects the development cluster. The signed binary comes from the test kit above. This suite covers queue contention, grouping, automatic allocation, worker setup and cleanup without contacting the deployed database.

```powershell
$env:TRADEHUM_TEST_CLUSTER_PORT='55438'
$env:SIGNALDESK_TEST_MT5_BASE = (Resolve-Path 'data/product_platform/capacity-test/build/runtime/base/terminal64.exe').Path
$signature = Get-AuthenticodeSignature -LiteralPath $env:SIGNALDESK_TEST_MT5_BASE
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'CN=MetaQuotes Ltd\.') { throw 'MT5 signature verification failed' }
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_fleet_scale operations.test_fleet operations.test_group_placement operations.test_capacity_reservations operations.test_provisioning operations.test_host_setup operations.test_enrollment operations.test_remote_hosts operations.test_host_transfer operations.test_worker_release operations.test_terminal_profile operations.test_terminal_cleanup operations.test_managed_host_recovery worker_gateway --parallel 1 -v 1
```

Run the native message path and the disposable Windows bootstrap, update and Linux service file checks from the same folder. The temporary import paths make the test fixtures available to this invocation alone.

```powershell
.\venv\Scripts\python.exe -I -S -c "import sys,unittest;sys.path[0:0]=['src','tests'];unittest.main(module=None,argv=['unittest','test_p2_account_messages','test_p2_account_controller','test_p2_account_adapter'])"
.\web\.venv\Scripts\python.exe -c "import sys,unittest; sys.path.insert(0, 'deploy/windows');unittest.main(module=None,argv=['unittest','-v','test_worker_archive','test_worker_setup','test_worker_update','deploy.linux.test_service_units'])"
```

The December 15 repeat used the following discovery commands to include the capacity tests alongside all installer tests. Expect 2 Linux unit tests and 19 Windows tests. A PowerShell authorization error during a restricted run means the script failed to start. Keep the execution policy intact. After the tests, only if you started the isolated cluster and no one else is using it, restore its original stopped state with the final command.

```powershell
.\venv\Scripts\python.exe -B -m unittest deploy.linux.test_service_units -v
.\venv\Scripts\python.exe -B -m unittest discover -s deploy\windows -p 'test_*.py' -v
& 'E:\Software\PostgreSQL18\bin\pg_ctl.exe' -D (Resolve-Path 'data\product_platform\postgres').Path -m smart -w -t 12 stop
```

## 15 December · Verify Windows terminal removal

The existing **Accounts → Delete account** action includes the matching MT5 roaming data when Windows removes a private installation. No extra cleanup command is needed. Avoid using a real account as a test. Use [Windows hosting → Servers & waiting customers](http://127.0.0.1:8000/controllers/hosting/#servers) to open the assigned machine and review **Awaiting cleanup**. The slot becomes reusable after the host confirms removal. An existing reservation can then take it.

For an enrolled, empty Windows server, pause new assignments and open **Worker software → Get update command → Copy command**. Run it once on that server in administrator PowerShell. Check **Up to date** and a fresh **Check worker connection** reply before resuming assignments. An occupied server needs separate maintenance. A new server takes the release offered by its own gateway. Each gateway needs the updated archive. A native local host loads the updated source on its next start.

For a filesystem-only test on Windows, open the repository in VS Code, select `web\.venv\Scripts\python.exe` and use a PowerShell terminal at the repository root. These tests create temporary folders and cover locked files, junctions, retries and ownership. Expect `OK`.

```powershell
Push-Location web
.\.venv\Scripts\python.exe -m unittest operations.test_terminal_profile
Pop-Location
```

The expanded test uses the isolated development PostgreSQL cluster on port 55438, Chromium and an account-free copy of a signed MT5 executable. If the existing test cluster is stopped on this main PC, start it first with `.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin E:\Software\PostgreSQL18\bin`. The environment variable below selects the local test executable for this PowerShell session. The runner creates its own test database. No customer login is needed.

```powershell
$env:SIGNALDESK_TEST_MT5_BASE = 'E:/Software/MetaTrader5 Apps/MT5 Base/terminal64.exe'
$signature = Get-AuthenticodeSignature -LiteralPath $env:SIGNALDESK_TEST_MT5_BASE
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'CN=MetaQuotes Ltd\.') { throw 'MT5 signature verification failed' }
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_profile operations.test_terminal_cleanup operations.test_remote_hosts operations.test_host_transfer operations.test_worker_release operations.test_provisioning operations.test_host_setup operations.test_enrollment billing.test_customer_access_pilot.CustomerAccessPilotTests portal.test_browser.TemplateBrowserTests.test_cleanup_hold_and_automatic_release_on_terminal_limits portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete portal.test_browser.TemplateBrowserTests.test_queued_deletion_never_reloads_or_posts_twice --parallel 1 -v 1
```

Expect `OK` without skips for the full Windows check. The disposable terminal must create the expected roaming profile. A second host process must remove it and the installation after a forced file lock clears. If the database startup command times out after a shutdown, check readiness with `& E:\Software\PostgreSQL18\bin\pg_isready.exe -h 127.0.0.1 -p 55438 -d postgres -U platform_bootstrap` before retrying. If you started the cluster just for these checks, stop it when idle with `.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin E:\Software\PostgreSQL18\bin`.

## 14 December · Check a delayed Add account result

Open the `trade_ai` repository in VS Code. On the main PC select `web\.venv\Scripts\python.exe` for Django. Open **Terminal → New Terminal** in PowerShell at the repository root. With the local Docker project running, open [Accounts](http://127.0.0.1:8000/accounts/) and reload once to pick up the updated assets. An existing verified customer does not need to submit credentials again.

For a new authorized registration, leave **Add an account** open after **Connect account**. The first remote check can be queued or retrying. When MT5 accepts the login, the result and card should display the same verified label. Exness verification can finish later. A disabled trading permission stays visible and does not undo a successful login. A rejection still requires attention. If verification stays pending, check **View connection** for progress.

### Isolated checks

Use the project's test PostgreSQL cluster on port 55438 and the installed Chromium test browser. The focused checks use a test customer and simulated broker responses. They do not place orders. The second command runs all product apps against disposable databases.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_local_tunnel operations.test_account_access_status portal.test_browser.TemplateBrowserTests.test_remote_registration_follows_login_and_partner_until_closed portal.test_browser.TemplateBrowserTests.test_registration_recovers_saved_account_after_lost_response portal.test_browser.TemplateBrowserTests.test_registration_modal_explains_missing_partner_on_submit portal.test_browser.TemplateBrowserTests.test_verified_account_with_restriction_rechecks_without_activation portal.test_browser.TemplateBrowserTests.test_setup_to_listening_without_reloading_accounts portal.test_browser.TemplateBrowserTests.test_partner_admission_and_retry_are_distinct_from_login_proof portal.test_browser.TemplateBrowserTests.test_customer_connection_and_details_follow_login_without_reload --keepdb -v 2
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --parallel 4 -v 2
```

These are the two serial retests from the 14–15 December runs. They keep the original timing limits. The first includes the sidebar label and badge checks. The second covers checkout, reporting, the simulated fleet, signal wake-up and account status.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_access_expiry_and_payment_cards_desktop_tablet_mobile portal.test_browser.TemplateBrowserTests.test_sidebar_reveals_current_submenu_without_scrolling_the_page portal.test_queue_badges --keepdb -v 2
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_connection_guide_owner_lookup_and_mobile_navigation portal.test_browser.TemplateBrowserTests.test_resource_sample_owner_navigation_and_mobile_tablet_layout billing.test_crypto_browser.CryptoBrowserTests.test_customer_checkout_and_owner_processing_at_three_widths operations.test_fleet.FleetConcurrencyTests.test_100_200_300_customers_two_accounts_each billing.test_commercial_browser.BillingBrowserTests.test_fee_example_animates_in_both_directions billing.test_commercial_browser.BillingBrowserTests.test_prepaid_downgrade_in_browser_before_and_after_boundary portal.test_outcomes_browser.OutcomeBrowserTests.test_populated_owner_customer_outcomes_filters_pages_and_responsive_layout worker_gateway.test_live_signals.LiveSignalGatewayTests.test_committed_receipt_wakes_waiter_then_still_requires_a_signed_claim operations.test_fleet.FleetTests.test_disabled_stale_and_future_hosts_do_not_accept_new_accounts portal.test_browser.TemplateBrowserTests.test_remote_registration_follows_login_and_partner_until_closed portal.test_browser.TemplateBrowserTests.test_returning_to_account_recovers_from_temporary_status_failure --keepdb -v 2
```

Use the native interpreter for the trading engine. `PYTHONPATH` adds the local engine, tests and support scripts for this PowerShell session. Close the terminal afterwards to discard it.

```powershell
$env:PYTHONPATH = 'src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest discover -s tests
.\web\.venv\Scripts\python.exe -m unittest discover -s web/scripts -p test_product_task_hidden.py
.\web\.venv\Scripts\python.exe -m unittest discover -s deploy/windows
.\web\.venv\Scripts\python.exe -m unittest discover -s deploy/linux
.\web\.venv\Scripts\python.exe -m pip check
```

In another PowerShell terminal at the same root with Docker Desktop running, use the isolated Linux checks. The project name keeps the test container separate from the local site.

```powershell
docker compose -p registration-checks -f deploy/compose.yaml --profile checks run --rm --build --no-deps tests
.\web\.venv\Scripts\python.exe -u deploy/phase1/celery_acceptance.py
docker run --rm --network none tradehum-celery:acceptance python -m pip check
```

The Celery acceptance runner creates a disposable database, RabbitMQ instance and slow SMTP server. Expect `PASS` for the job, outage and isolation checks. Run timing checks without competing builds. The final command checks the resulting image without network access.

For the optional Windows cleanup check, use a known clean terminal template without saved logins. The path below is the local test machine’s base. Run in a fresh PowerShell terminal and close it after the test. The test starts a temporary copy and requires no customer credentials.

```powershell
$env:SIGNALDESK_TEST_MT5_BASE = 'E:/Software/MetaTrader5 Apps/MT5 Base/terminal64.exe'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_cleanup.TerminalCleanupTests.test_running_disposable_mt5 --parallel 1
```

Look for `OK` in each test runner and review skips. An unavailable test database or missing test browser means the affected checks still need to run. See the [handoff](current_project_handoff.md) for this run’s results.

## 14 December · Connection guide and trading permission checks

For a quick guide check, open [Connection guide](http://127.0.0.1:8000/controllers/hosting/guide/) as owner. Scroll from Customer setup to Windows server and Final checks. The orange section and highlighted step should follow your position. In PowerShell at the repository root run `web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_hosting_guide portal.test_browser.TemplateBrowserTests.test_connection_guide_owner_lookup_and_mobile_navigation --keepdb` to check access, routing and responsive layout.

Open the repository folder `trade_ai` in VS Code. Use **Terminal → New Terminal → PowerShell**. Check the local Linux stack with `docker compose ps`. If stopped, start Docker Desktop and run `docker compose up -d`, then check again. The site runs inside Docker. Leave the running worker in place.

Sign in as owner on the Main PC. Open [Windows hosting → Connection guide](http://127.0.0.1:8000/controllers/hosting/guide/). Start at the first unfinished step. To inspect an existing machine, [look up PC2 directly](http://127.0.0.1:8000/controllers/hosting/guide/?machine=pc2#server-check) or enter another machine ID. This displays a snapshot. Choose **Open server details → Check worker connection** for a fresh process check. A healthy assigned machine needs no new installer. A brand-new one needs steps 5 and 6. Step 7 covers lost connectivity and step 8 covers paused assignments.

Stop at step 9 for the connection test. The account setup request, MT5 login, partner check, account trading permission, Expert Advisor permission and activation are separate results. On a restricted account open **Accounts → Review MT5 permissions**. Read the two flags and the verification time. After the restriction is resolved, **Check permissions again** requests a read-only check. A manual login alone is insufficient evidence of permission to trade. Avoid activating a real account for this test. Step 10 is for an explicitly disposable local sandbox tester only.

### Automated checks

For tests select `web\.venv\Scripts\python.exe` in VS Code. With the isolated product PostgreSQL test cluster running, use these two commands one at a time from the same repository root. The first checks the owner guide, access, enrollment, worker health, navigation, status updates and activation feedback. The second checks paid-package choices, restrictions and automatic retries. Browser cases use local fixtures. Each run should finish with `OK`.

```powershell
web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_hosting_guide portal.test_browser.TemplateBrowserTests.test_connection_guide_owner_lookup_and_mobile_navigation portal.test_browser.TemplateBrowserTests.test_verified_account_with_restriction_rechecks_without_activation portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders portal.test_browser.TemplateBrowserTests.test_customer_connection_and_details_follow_login_without_reload portal.test_browser.TemplateBrowserTests.test_owner_hosting_shortcuts_on_desktop_and_mobile portal.test_browser.TemplateBrowserTests.test_worker_check_reports_in_place_and_handles_expiry operations.test_account_access_status operations.test_enrollment.EnrollmentTests portal.test_recovery_feedback operations.test_remote_hosts portal.test_browser.TemplateBrowserTests.test_stale_activate_click_defers_to_the_next_permission_result portal.test_browser.TemplateBrowserTests.test_update_command_and_new_agent_are_confirmed_in_place --keepdb
web\.venv\Scripts\python.exe web/scripts/test_product.py undefined --keepdb
```

## 14 December · PC2 repeatable customer test

The steps below describe a repeat test with an **empty** PC2. They do not describe its current state. Check the Connection guide first. For a waiting-list test, start with the main machine full, PC2 empty and paused, and no other eligible servers. Leave PC2 paused through step 5. For the second test, start with PC2 empty, connected and accepting assignments.

1. On Main PC open Docker Desktop. Open the `trade_ai` folder in VS Code. Use **Terminal → New Terminal → PowerShell** and run the following. If services are running, leave them running. If stopped, use `docker compose up -d`, wait for healthy services and run the status check again. The first command selects the project directory. The second checks the Linux stack.

```powershell
Set-Location -LiteralPath 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
docker compose ps
```

2. On Main PC in the normal browser [sign in as owner](http://127.0.0.1:8000/login/) with the usual authenticator. Open [Windows hosting → Windows terminal limits](http://127.0.0.1:8000/controllers/hosts/). Confirm 3/3 on Main PC, 0/1 on PC2, no reservations and no cleanup. In [Servers & waiting customers](http://127.0.0.1:8000/controllers/hosting/#servers), click PC2. A **Resume new assignments** button means paused. Leave it alone for now.
3. In a Main PC private window open the configured HTTPS development site at `/register/` (the origin in `WEB_IDENTITY_PUBLIC_URL` in `web/.env`). Use this same origin throughout the customer session, enter the name, country, email and password twice, choose **Create an account**, open the email link in this same private window and confirm. Sign in if asked. Choose **Packages** in the sidebar, select Solo, pick an enabled sandbox network and open checkout. Leave the payment page without sending funds.
4. In the owner window open [Customer management → Customer access](http://127.0.0.1:8000/billing/customer-access/). Under **Sandbox subscription testers**, select the exact registered email and choose **Add tester**. Find its Solo invoice under **Sandbox subscription controls**. Click **Simulate full payment** once. Confirm test settlement.
5. In the customer window choose **Accounts** in the sidebar, click **Add account**, select **Real**, enter the label, Exness, the exact MT5 server, full numeric login and MT5 trading password. Use the eye to check the password privately. Choose **Connect account** once. Check **View connection** for **Waiting for setup**, the Exness affiliation match, saved details and pending login. The one-account allowance is now used. Confirm [Account setup requests](http://127.0.0.1:8000/controllers/hosting/requests/) contains the customer.
6. For this paired PC2, keep the PC on and connected to the LAN. No installation or file copy is necessary. For a brand-new Windows machine use the installation instructions below at this point. On Main PC choose PC2 → **Check worker connection**. Verify a fresh response, matching template and current release. With the existing PC2, click **Resume new assignments** once.
7. Watch the request and customer view. The broker check starts automatically. Confirm **Real MT5 login verified**, **Exness partner verified**, PC2 at 1/1 and no open request. Keep automation off. For a new rejected first login, compare the server and login against the broker. If correct, save the replacement details once. An unused private installation can now be rebuilt in place. A previously verified or imported installation stays protected.
8. To repeat from a new customer, close the private window. In Main PC PowerShell at the same project root, replace `tester@example.invalid` with the exact sandbox tester email. This local-only command permanently removes one simulated tester, including its unactivated trading account, private terminal, sandbox billing records and unshared partner claim. Omit `--delete` for preview.

```powershell
docker compose exec -T web python web/manage.py reset_sandbox_customer tester@example.invalid --delete
```

Keep PowerShell open until **Test customer removed**. Windows may take several minutes to release a terminal. If the command times out after ten minutes the worker continues trying. Check its connection and repeat the command only for the same test profile. Confirm PC2 is 0/1, zero reserved, zero cleanup, one available. A customer deleting only a trading account keeps their subscription and may receive another reservation.
9. Leave assignments enabled. Register again in a new private window, verify the email, create a Solo sandbox checkout and add the new registration as a tester. Simulate full payment again. With the other machine full, PC2 should show 0/1 used and one reserved before adding the trading account. Add the account again. Expect automatic assignment to PC2, 1/1 used, zero reserved and both verification results. Keep automation off. Repeat the reset command if another clean run is needed.

### New Windows installation only

On Main PC choose [Windows hosting → Register a Windows machine](http://127.0.0.1:8000/controllers/hosts/register/). Enter a unique identifier, a display name, one terminal slot and one concurrent check for this test. Click **Register machine**. Go to [Worker pairing](http://127.0.0.1:8000/controllers/hosts/pairing/) → **Get setup command → Copy command**. On the fresh Windows server open **Windows PowerShell → Run as administrator → Yes**, paste the complete single line and press Enter once. It installs the required all-users Python if absent. Keep the window open. Enter its code under the matching server on Main PC and click **Approve Windows worker** within ten minutes. Wait for the installer and first authenticated heartbeat. This local project inherits approved compatible settings from its reference host. Check the new machine's release and template. If assignments are already enabled, allocation can start immediately. An enrolled PC uses its existing pairing and rejects a second initial installation.

### Reproduce the regression checks

Use the Main PC VS Code terminal at the repository root with the existing isolated PostgreSQL test cluster on port 55438. Select `web\.venv\Scripts\python.exe` for the Windows tests. The opt-in test uses a disposable copy of a signed MT5 template. It opens no broker account. The cluster is separate from the local app.

```powershell
$base = Get-ChildItem -LiteralPath 'data\product_platform\terminal_provisioning\templates' -Recurse -Filter terminal64.exe | Sort-Object FullName | Select-Object -First 1
if (-not $base -or (Get-AuthenticodeSignature -LiteralPath $base.FullName).Status -ne 'Valid') { throw 'Valid signed template required' }
$env:SIGNALDESK_TEST_MT5_BASE = $base.FullName
web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_remote_hosts operations.test_terminal_cleanup operations.test_setup_status operations.test_host_setup operations.test_group_placement operations.test_gateway_tls operations.test_existing_enrollment operations.test_enrollment operations.test_capacity_reservations operations.test_account_onboarding operations.test_worker_release trading.test_admission billing.test_customer_access_pilot portal.test_browser.TemplateBrowserTests.test_live_connection_check_preserves_unsaved_login portal.test_browser.TemplateBrowserTests.test_partner_admission_and_retry_are_distinct_from_login_proof portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure portal.test_browser.TemplateBrowserTests.test_secure_demo_enrollment_customer_and_owner_flow portal.test_browser.TemplateBrowserTests.test_registration_modal_explains_missing_partner_on_submit portal.test_browser.TemplateBrowserTests.test_customer_connection_and_details_follow_login_without_reload portal.test_browser.TemplateBrowserTests.test_remote_lookup_failure_and_success_refresh_without_activation portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page portal.test_browser.TemplateBrowserTests.test_windows_host_setup_browser_and_unchanged_limits portal.test_browser.TemplateBrowserTests.test_update_command_and_new_agent_are_confirmed_in_place portal.test_browser.TemplateBrowserTests.test_remote_worker_invitation_and_revocation_stay_in_machine_form portal.test_browser.TemplateBrowserTests.test_identity_signup_verify_and_password_recovery --keepdb
```

The suite exercises remote verification and cleanup, admission, reservations, sandbox payments, registration, connection updates and browser controls. Check for **OK** and check any reported skips separately.

## 14 December · PC2 sign-in check

For an assigned account with **MT5 login rejected**, keep its existing PC2 installation. In the [Exness Personal Area](https://get.exness.help/hc/en-us/articles/360012578619-Trading-account-login-and-server-details), open Trading → Account and compare the exact MT5 account and server. If they match, try a fresh sign-in with the trading password in a separate MT5 app. Leave the managed terminal alone. A saved session does not test a password.

If successful, open TradeHum → Accounts → View connection → Update MT5 credentials. Enter that same full login and trading password and select **Save replacement credentials** once. If only TradeHum fails, inspect the account-specific PC2 journal for the corresponding attempt before further changes. Never share passwords or full logs. If the server differs, this form cannot change it. Keep automation off.

## 14 December · PC2 connection check

This is the procedure for an empty PC2. The local update and assignment have since completed. Use the sign-in check above for the occupied PC2. Keep the existing pairing. Do not clear the gateway, delete the scheduled task, reset Python or run a lab installer.

1. **Main PC**. Start Docker Desktop if stopped. In VS Code, open the `trade_ai` folder and a PowerShell terminal. Only if the stack is stopped, run `docker compose up -d`. Check `docker compose ps`. Open [owner sign-in](http://127.0.0.1:8000/login/) and sign in with the existing owner and authenticator.
2. Open [Windows hosting → Servers & waiting customers](http://127.0.0.1:8000/controllers/hosting/#servers) → PC2. Confirm zero in use, reserved and awaiting cleanup. The button **Resume new assignments** means the server is paused. If it is already running the published build, skip to step 5.
3. Under **Worker software** choose **Get update command → Copy command**. The command is private and expires after ten minutes. Only the paused, empty, enrolled machine can start this update. Obtain a fresh command if it expires. The command carries temporary download access, never an enrollment invitation.
4. **PC2**. Use the same LAN, or a connection that can reach the Main PC gateway. Open Start → Windows PowerShell → Run as administrator → Yes. Paste the entire single line, press Enter once and let it finish. It downloads the installer, verifies both hashes, checks this machine as Local Service, then restarts just the empty TradeHum task. It reuses the existing Python, pairing and terminal template. A successful task start alone does not prove the new code is running.
5. **Main PC**. Keep the server page visible. It watches for the release and requests a fresh worker check. If you returned to the page later, click **Check worker connection**. Wait for **Worker responded**, a new timestamp, agent **1.2**, Python **3.13.x**, **Matches approved template** and **Up to date**. If the version differs, the check expires or the template mismatches, leave assignments paused. Never use an older successful response to approve this release.
6. **Main PC**. For immediately available capacity click **Resume new assignments** now. For the waiting-customer test, leave PC2 paused through step 8. This tests the queue only when every other compatible machine is full. Check [terminal limits](http://127.0.0.1:8000/controllers/hosts/). A paused empty PC2 has one unused slot and zero bookable slots.
7. **Customer in a private browser on Main PC**. Open [registration](http://127.0.0.1:8000/register/), complete the form, verify the email and sign in. Open [Packages](http://127.0.0.1:8000/billing/offers/), select Solo and create a sandbox checkout. Do not transfer funds. In the normal owner window open [Customer management → Customer access](http://127.0.0.1:8000/billing/customer-access/). Under **Sandbox subscription testers**, select the exact registered customer and click **Add tester**. Under **Sandbox subscription controls**, verify the customer's unpaid sandbox invoice and click **Simulate full payment**. Confirm that the test invoice settled.
8. **Customer**. Under [Accounts](http://127.0.0.1:8000/accounts/) choose **Add account → Real**. Enter the account label, Exness, the exact MT5 server from Exness, the MT5 login and trading password. Click **Connect account** once. An unlisted login is rejected before it can occupy a slot. An admitted account can wait for capacity. If testing that path, confirm the waiting request in [Account setup requests](http://127.0.0.1:8000/controllers/hosting/requests/), then resume new assignments on PC2. Do not resubmit.
9. **Main PC**. Check assignment to PC2, the broker result and the customer connection screen. A matching report is distinct from proof of the MT5 login. Expect a retry notice for an incomplete connection, and a verified login only after the broker confirms it. Check the final partner decision separately. Keep trading off during this test. No customer account needs an interactive Windows desktop.

## 14 December · PC2 reinstallation

**Only for a genuinely new Windows machine.** In [Register a Windows machine](http://127.0.0.1:8000/controllers/hosts/register/) use a unique identifier, display name, measured terminal limit and concurrency. For an isolated single-slot test use one for both limits. Click **Register machine**. In [Worker pairing](http://127.0.0.1:8000/controllers/hosts/pairing/) click **Get setup command → Copy command**. Run the single line once in administrator Windows PowerShell on that machine. Setup looks up all-users Python 3.13 x64 and installs the signed, pinned Python 3.13.17 x64 installer if absent. Approve the code on the owner page for that precise machine within ten minutes. Wait for enrollment and the first heartbeat. Verify the template and current release as in step 5. A fresh production gateway needs its own reachable HTTPS origin, release and reviewed broker template.

### Optional operator equivalents

Run on Main PC from `trade_ai` in PowerShell. The first command is for an existing paused empty server. The second is for a new machine. Copy only the generated line to the destination. On Linux use the same Django subcommand from the active application environment and use that installation’s owner username.

```powershell
docker compose exec -T web python web/manage.py product_host_setup update-command --owner platformowner --name pc2 | Set-Clipboard
docker compose exec -T web python web/manage.py product_host_setup setup-command --owner platformowner | Set-Clipboard
docker compose exec -T web python web/manage.py product_host_setup check-worker --owner platformowner --name pc2
docker compose exec -T web python web/manage.py product_host_setup drain --owner platformowner --name pc2
docker compose exec -T web python web/manage.py product_host_setup resume-admission --owner platformowner --name pc2
```

### Local regression commands

The 177-test extended run included a successful real disposable terminal cleanup. Its only error was a browser timeout waiting for the navigation after sign-in. The test now uses the navigation timeout for that click. All four targeted browser checks passed on rerun. Nine Windows installer tests passed. The live LAN setup and full worker download matched their expected hashes. A clean isolated terminal completed broker directory search without credentials. No live login, production rollout or customer trade was tested.

Run from `trade_ai`. The first command uses the isolated PostgreSQL cluster and Chromium to test admission, retry, placement, cleanup and the owner UI. For disposable MT5 process acceptance, set `SIGNALDESK_TEST_MT5_BASE` in that terminal to a clean, signed, account-free `terminal64.exe` template before running. The second uses disposable directories and a simulated Task Scheduler. The last checks verify JavaScript syntax and container settings.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_remote_hosts operations.test_capacity_reservations operations.test_group_placement operations.test_account_access_status trading.test_partner_verification operations.test_worker_release portal.test_browser.TemplateBrowserTests.test_partner_admission_and_retry_are_distinct_from_login_proof portal.test_browser.TemplateBrowserTests.test_worker_check_reports_in_place_and_handles_expiry portal.test_browser.TemplateBrowserTests.test_remote_lookup_failure_and_success_refresh_without_activation portal.test_browser.TemplateBrowserTests.test_live_connection_check_preserves_unsaved_login portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page operations.test_terminal_cleanup portal.test_browser.TemplateBrowserTests.test_remote_worker_invitation_and_revocation_stay_in_machine_form portal.test_browser.TemplateBrowserTests.test_registration_modal_explains_missing_partner_on_submit portal.test_browser.TemplateBrowserTests.test_customer_connection_and_details_follow_login_without_reload portal.test_browser.TemplateBrowserTests.test_update_command_and_new_agent_are_confirmed_in_place portal.test_browser.TemplateBrowserTests.test_setup_centre_navigation_and_responsive_account_steps portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete portal.test_browser.TemplateBrowserTests.test_owner_hosting_shortcuts_on_desktop_and_mobile portal.test_browser.TemplateBrowserTests.test_windows_host_setup_browser_and_unchanged_limits portal.test_browser.TemplateBrowserTests.test_add_account_waits_for_form_without_empty_dialog portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders --keepdb --parallel 1 -v 2
.\web\.venv\Scripts\python.exe -m unittest discover -s deploy/windows -p 'test*.py' -v
node --check web/portal/static/portal/worker_check.js
node --check web/portal/static/portal/remote_host.js
node --check web/portal/static/portal/account_setup.js
docker compose exec -T web python web/manage.py check
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_setup_centre_navigation_and_responsive_account_steps portal.test_browser.TemplateBrowserTests.test_update_command_and_new_agent_are_confirmed_in_place portal.test_browser.TemplateBrowserTests.test_worker_check_reports_in_place_and_handles_expiry portal.test_browser.TemplateBrowserTests.test_partner_admission_and_retry_are_distinct_from_login_proof --keepdb --parallel 1 -v 1
```

## 14 December · Add account dialog

Open [Accounts](http://127.0.0.1:8000/accounts/) and click **Add account**. With a slow connection the spinner stays on the link until the dialog has content. Press Escape to cancel a pending request. If the request fails, use **Open registration page** or close and retry.

From the `trade_ai` directory in VS Code PowerShell, the following focused Chromium tests hold the request open, exercise error recovery and check registration and capacity with isolated test accounts. Expect three passes and `OK`.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_add_account_waits_for_form_without_empty_dialog portal.test_browser.TemplateBrowserTests.test_empty_accounts_first_registration_and_filter_reset portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure --keepdb --parallel 1 -v 2
```

## 14 December · Checkout and owner queues

Open the `trade_ai` repository in VS Code. In PowerShell, start the local services with `docker compose up` if needed. In another terminal, check `docker compose exec web python web/manage.py migrate --check`. An unapplied migration requires `docker compose exec web python web/manage.py migrate` before testing. Use [Customer access](http://127.0.0.1:8000/billing/customer-access/) and the [sandbox walkthrough](billing_customer_access_pilot.md#run-the-pilot). Only a registered customer can be enrolled. A new signup with the same email needs a new selection.

For automated checks from `trade_ai` with the local test cluster available, run the following in PowerShell.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_customer_access_pilot billing.test_nowpayments billing.test_crypto_browser portal.test_queue_badges --parallel 1 -v 2
```

The billing checks use simulated provider responses and isolated accounts. The browser checks exercise checkout, pending counts, responsive navigation and owner-only simulation. Expect `OK`. On the owner panel, pending trials and customers waiting after an account request show up in the sidebar. Counts refresh every 30 seconds while the tab is visible. Signup and payment shortages alone do not count as account requests.

The optional owner CLI equivalent of **Add tester** runs the same registered-customer check. Replace `registered@example.test` with the chosen profile's email before running this in local PowerShell. To remove that membership, change `add=True` to `add=False`. This changes only tester enrollment. It cannot pay a bill by itself.

```powershell
docker compose exec web python web/manage.py shell -c "from django.contrib.auth import get_user_model; from billing.customer_access import set_membership; set_membership(get_user_model().objects.get(username='ajay'), 'sandbox', 'registered@example.test', add=True)"
```

From the same local PowerShell terminal, the optional owner CLI equivalent of **Simulate full payment** is `docker compose exec web python web/manage.py product_billing_operations --owner ajay simulate-sandbox --invoice INVOICE_UUID --confirmed`. Replace `INVOICE_UUID` with one unpaid sandbox invoice ID from the panel. This applies test access, can start eligible accounts and cannot take money. Use an isolated profile. Expect `test_settled` and zero cash. For a blocked request check current tester status, verification, payment evidence, holds and the sandbox configuration.

## 13 December · Windows account interruptions

Open [Accounts](http://127.0.0.1:8000/accounts/) on the main PC. Check **Listening for signals** on each active account. A verified login alone says nothing about the current connection. Use **Windows hosting → Trading service recovery** for a specific incident. A brief recovery immediately after a planned service reload is expected. Keep gateway failures separate from expired sessions and failed MT5 observations.

In VS Code select the repository folder `trade_ai`. Select `web\.venv\Scripts\python.exe` for Django. Run the following in PowerShell at the repository root. The native tests use the separate MT5 environment and simulated broker data. The temporary import path includes their test fixtures. The Windows subprocess runs below normal priority. The last line checks the exit status without exiting your VS Code terminal.

```powershell
$env:PYTHONPATH='tests;src;web/scripts'
.\venv\Scripts\python.exe -c "import subprocess,sys;sys.exit(subprocess.call([sys.executable,'-m','unittest',*sys.argv[1:]],creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS))" test_p2_diagnostics test_product_task_hidden test_p2_account_authorization_client test_p2_account_runtime test_p2_account_modes test_p2_account_messages test_p2_account_close_all test_p2_account_emergency
$testResult=$LASTEXITCODE
Remove-Item Env:PYTHONPATH
if ($testResult -ne 0) { throw 'Native tests failed' }
```

The application tests use the isolated PostgreSQL test cluster on port 55438. They cover Windows checks, reporting, authorization, expiry, remote setup, recovery and two owner/customer browser scenarios. The launcher also lowers test priority on Windows. Run separately from the native tests for ordinary development. Expect `OK` from each suite. Never point tests at a running account database.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting.test_terminal_discovery reporting.test_broker_import reporting.test_history_clock `
  operations.test_fleet operations.test_remote_hosts operations.test_managed_host_recovery operations.test_host_reload `
  operations.test_worker_release operations.test_enrollment operations.test_account_supervisor operations.test_account_auto_recovery operations.test_entry_access operations.test_runtime_lease `
  worker_gateway.test_runtime_lease operations.test_native_authorization operations.test_activity_clock operations.test_account_messages `
  portal.test_browser.TemplateBrowserTests.test_setup_to_listening_without_reloading_accounts `
  portal.test_browser.TemplateBrowserTests.test_customer_connection_and_details_follow_login_without_reload --parallel 1 --keepdb -v 1
```

During the local acceptance run, the same native command also ran with just `test_p2_account_runtime test_p2_account_messages` alongside the application suite. The replay verified renewal in the same session after four failed checks, expiry after a 31-second pause and no duplicate submissions. Never induce a real network outage or CPU overload on an active trading machine.

Run the reporting and lease tests against the same disposable cluster. The large history test measures SQL query count while refreshing 330 attempts and 165 signal summaries. The overlap test checks 48 broker deals and rejects a changed amount. Both require fewer than 36 queries on the repeat capture. The second PostgreSQL connection must be able to lock the trading account immediately during projection. A changed account must reject all staged evidence. Expect the Django runner to finish with `OK`. A lock wait can delay renewals even when the gateway is reachable. Compare the recovery time with the local reporting task. `CAUGHT_UP` and `VERIFIED` mean coverage and attribution succeeded.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting operations.test_runtime_lease worker_gateway.test_runtime_lease --parallel 1 --keepdb -v 1
Get-Content .\data\product_platform\reporting-task-hidden.log -Tail 4 | ForEach-Object { ($_ | ConvertFrom-Json).result | Select-Object status,attribution_status,covered_until }
```

Check only the scheduling and heartbeat evidence for the local Windows installation. These commands do not start or stop anything. Priority 4 is the configured task setting. Check the age and account epoch before interpreting old status files. A recent `last_slow_phase` records only the last step taking two seconds or more. It is not evidence that a request was executed.

```powershell
Get-ScheduledTask -TaskName 'SignalDesk-ManagedHost-*','TradeAI-ReadOnly-Fleet-local-pc','TradeAI-Product-Reporting' | Select-Object TaskName,State,@{Name='Priority';Expression={$_.Settings.Priority}}
Get-Content .\data\product_platform\account_runtime\workspaces\*\runtime.json | ConvertFrom-Json | Where-Object { $_.state -eq 'RUNNING' } | Select-Object epoch,heartbeat_at,last_slow_phase
```

## 13 December · Live account status checks

On the main PC, open `trade_ai` in VS Code. Start the local project with `docker compose up` if it is stopped. When the site is already running, open [Accounts](http://127.0.0.1:8000/accounts/) once to load the new assets. No configuration change, database migration or account restart is needed. Keep any existing trading settings unchanged. Use a test account to check the following behavior.

1. Open Accounts, select the account name, then choose **View connection**. A pending login should change to the same verified result across all three screens. Returning to a hidden tab requests a fresh update. A login check alone cannot confirm readiness for signals.
2. During an authorized activation, keep Accounts open. The status should progress to **Listening for signals** only when confirmed. Connection or permission problems should show a reason instead. A temporary status failure triggers another check. The connection form preserves unsaved edits.
3. For an isolated replay, use PowerShell in `trade_ai` with the test PostgreSQL cluster on 55438. The runner uses `web\.venv` and disposable accounts. The browser fixtures simulate broker and signal evidence without sending trades.

```powershell
node --check web/portal/static/portal/account_setup.js
node --check web/portal/static/portal/account_removal.js
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_live_connection_check_preserves_unsaved_login `
  portal.test_browser.TemplateBrowserTests.test_returning_to_account_recovers_from_temporary_status_failure `
  billing.test_commercial_browser.BillingBrowserTests.test_after_payment_card_explains_broker_restriction_until_permission_changes `
  portal.test_browser.TemplateBrowserTests.test_setup_to_listening_without_reloading_accounts `
  portal.test_browser.TemplateBrowserTests.test_customer_connection_and_details_follow_login_without_reload `
  portal.test_browser.TemplateBrowserTests.test_remote_lookup_failure_and_success_refresh_without_activation `
  portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders `
  portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real `
  portal.test_browser.TemplateBrowserTests.test_customer_resumes_from_card_without_configuration_or_reload `
  portal.test_browser.TemplateBrowserTests.test_secure_demo_enrollment_customer_and_owner_flow `
  portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page `
  portal.test_browser.TemplateBrowserTests.test_account_credential_browser_never_displays_secret_or_starts_worker `
  portal.test_browser.TemplateBrowserTests.test_empty_accounts_first_registration_and_filter_reset `
  portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure `
  portal.test_browser.TemplateBrowserTests.test_registration_recovers_saved_account_after_lost_response `
  portal.test_browser.TemplateBrowserTests.test_resume_visibility_tracks_activation_demo_real `
  portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete `
  portal.test_browser.TemplateBrowserTests.test_owner_personal_accounts_and_explicit_customer_workspace `
  portal.test_browser.TemplateBrowserTests.test_owner_account_has_no_permission_countdown_on_load_or_poll `
  portal.test_browser.TemplateBrowserTests.test_account_card_readable_recovery_status_desktop_tablet_mobile `
  portal.test_browser.TemplateBrowserTests.test_failed_recovery_card_explains_action_for_owner_and_customer `
  portal.test_browser.TemplateBrowserTests.test_saved_wrong_type_registration_can_be_corrected_from_card `
  operations.test_account_messages `
  operations.test_account_access_status `
  operations.test_activity_clock `
  operations.test_enrollment `
  operations.test_remote_hosts `
  operations.test_capacity_reservations `
  billing.test_account_choices `
  portal.test_local_tunnel `
  operations.test_terminal_cleanup --parallel 1 --keepdb -v 1
```

To repeat only the cleanup and readiness checks after the wording and connection changes, run these from the same folder.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_cleanup --parallel 1 --keepdb -v 1
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_access_status billing.test_account_choices portal.test_browser.TemplateBrowserTests.test_setup_to_listening_without_reloading_accounts portal.test_browser.TemplateBrowserTests.test_customer_connection_and_details_follow_login_without_reload portal.test_browser.TemplateBrowserTests.test_secure_demo_enrollment_customer_and_owner_flow portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page --parallel 1 --keepdb -v 1
```

The Node checks exit silently on success. The Django runner should report `OK`. Its separate Windows terminal removal test is opt-in. A connection error on port 55438 means the test cluster is unavailable to the runner. Never point the test runner at the application database.

## 13 December · Start the main site or the Docker lab

Start Docker Desktop in Linux container mode and leave Windows PostgreSQL running. On the main PC open the `trade_ai` folder in VS Code. Use **Terminal → New Terminal → PowerShell**. The one-time setup below is already installed on this PC. If the previous lab is attached in this terminal, press **Ctrl+C** once and wait for the prompt. Start the main project from either `trade_ai` or `trade_ai\web`.

```powershell
Set-Location 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai\web'
docker compose up
```

Leave that terminal open. For detached startup use `docker compose up -d --wait --wait-timeout 160` instead. Wait for migrations to exit with code 0. Open [login](http://127.0.0.1:8000/login/) or [health](http://127.0.0.1:8000/api/v1/health/). The [main owner panel](http://127.0.0.1:8000/controllers/hosting/) uses the existing Windows PostgreSQL database `product_platform`. Nginx forwards port 8000 to Linux Uvicorn. The Linux HTTPS gateway serves the worker installer on the configured LAN address at port 18445 on this PC. **Ctrl+C** stops the foreground stack. Use `docker compose down` for detached startup. Stopping the stack disconnects remote workers. Windows PostgreSQL, the local MT5 supervisor and its private loopback connection on 8443 have separate lifetimes.

There is no separate Django startup step. In a second PowerShell terminal in `trade_ai\web`, check the services, broker, Django configuration, logs and seven job families.

```powershell
docker compose ps -a
docker compose exec -T rabbitmq rabbitmq-diagnostics -q ping
docker compose logs --tail 25 web nginx gateway
docker compose exec -T web python web/manage.py check
docker compose exec -T web python web/manage.py product_billing_operations --owner ajay jobs status
```

Expect healthy web, nginx, gateway and rabbitmq containers, four Celery workers and one Beat process. Look for recent `polled_at` and `succeeded_at` times. Explicit scheduler choices persist. See [Celery operations](celery_operations.md). If startup fails, check `docker compose logs --tail 50 migrate rabbitmq celery-beat` and verify Windows PostgreSQL is running. If port 8000 is busy, stop the earlier development server in its original terminal. Web Python edits reload automatically. After worker code changes run `docker compose restart celery-beat celery-capacity celery-communications celery-finance celery-reporting`. After dependency changes run `docker compose build migrate`, then `docker compose up`.

**One-time Windows setup for an existing main development checkout.** Select `web\.venv\Scripts\python.exe` as the VS Code interpreter. With the development `web\.env`, PostgreSQL, existing certificates, worker release and Windows supervisor ready, run these commands from `trade_ai`. The script reuses the private broker credentials, generates an ignored override with read-only worker status mounts and preserves the current LAN selection. Keep both generated files local.

```powershell
.\web\.venv\Scripts\python.exe deploy/local/setup.py
docker compose build migrate
```

On first setup the gateway defaults to loopback port 18446. This PC already uses `--publish-lan`. To migrate a previously configured Windows LAN gateway, first stop Compose and verify the configured private address and existing certificate. In **Administrator PowerShell**, open Task Scheduler with `taskschd.msc`, disable and end only **TradeHum Main LAN Worker Gateway**. Run `.\web\.venv\Scripts\python.exe deploy/local/setup.py --publish-lan` from `trade_ai` and start Compose. Check **Windows hosting → Gateway certificate** and the gateway log. For rollback, stop Compose, run setup with `--loopback`, then enable and run that original task before restarting Compose. Never let both listeners claim 18445.

**Optional deployment lab only.** From `trade_ai\web` use `docker compose -f ..\compose.lab.yaml up` or `docker compose -f ..\compose.lab.yaml stop`. This targets the [old lab](http://127.0.0.1:18080/login/), its separate `tradehum_phase1_local` database and port 18444. PC2 paired to the main project uses 18445.

**Developer verification.** From `trade_ai`, run `.\web\.venv\Scripts\python.exe deploy/local/acceptance.py` with the existing local lab role and the shared image built. It creates a disposable database and broker, runs foreground Compose from `web` on temporary ports, checks Linux Uvicorn, HTTP, CSS, TLS, installer download and seven job completions, then tears down that test project. Run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_group_placement operations.test_capacity_reservations operations.test_gateway_tls operations.test_terminal_cleanup billing.test_account_choices billing.test_background --parallel 1 -v 1` against the disposable PostgreSQL cluster on 55438. Use one test process and avoid load testing while MT5 is active.

## 13 December · MT5 recovery checks

On the main PC open [Accounts](http://127.0.0.1:8000/accounts/) after signing in. **Waiting for MT5** means the account requires a fresh broker check. **Waiting for gateway** indicates a failed gateway request. During recovery the worker must confirm the assigned terminal and existing trade effects. Only **Listening for signals** confirms listener readiness. A pending recovery needs no second activation. If it stays blocked, inspect **View connection** and **Windows hosting → Trading service recovery** before attempting to resume.

Run from the repository root in a new VS Code PowerShell terminal. The temporary Python import path includes the native source and fixtures. Remove it before the Django run. These suites use simulated broker responses and an isolated PostgreSQL test database.

```powershell
$env:PYTHONPATH='tests;src'
.\venv\Scripts\python.exe -m unittest test_p2_account_authorization_client test_p2_account_runtime test_p2_account_modes test_p2_account_messages test_p2_account_close_all test_p2_account_emergency
Remove-Item Env:PYTHONPATH
.\web\.venv\Scripts\python.exe web/scripts/test_product.py worker_gateway.test_runtime_lease operations.test_runtime_lease operations.test_fleet operations.test_account_supervisor operations.test_account_auto_recovery operations.test_entry_access operations.test_native_authorization operations.test_activity_clock operations.test_account_messages --parallel 1 -v 1
```

Expect `OK` from each suite. The native tests cover the signed client, idle wait, duplicate prevention and expiry. The Django tests check HTTP refusals, lease rollback, independent observations, stop requests and mandatory reconciliation. To check the Linux services separately use `docker compose ps -a` and `docker compose exec -T web python web/manage.py check`. A healthy website alone cannot prove broker connectivity.

## 13 December · Assign all accounts together

### Local PC · FIX-4.1 and FIX-4.2

Open the repository folder `trade_ai` in VS Code. Choose **Python → Select Interpreter → web\.venv\Scripts\python.exe** for local scripts. Run the PowerShell commands below from that folder. These commands target the main project on port 8000 using the web virtual environment and local PostgreSQL. The separate Docker lab on 18080 has its own state. Never copy the local .env to a live server.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py showmigrations operations
```

Look for `[X] 0044_fleet_registration_order`. The local project database on this PC already has it. On a different development copy, run `.\web\.venv\Scripts\python.exe web/manage.py migrate` once before loading the new code. If the local site is stopped, run `.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000` and leave that terminal open. An old worker or a stale heartbeat can keep a server ineligible even when the raw slot counter is positive.

1. [Sign in locally](http://127.0.0.1:8000/login/) as an owner. Visit [Windows hosting → Servers & waiting customers](http://127.0.0.1:8000/controllers/hosting/#servers). Read the registration number under each server. The first eligible number with enough free slots gets a new package. A reconnect or a rename leaves that number intact.
2. In an isolated test workspace use a paid two-slot test subscription. With one free slot on each of two servers, expect zero new reservations. Open [Customers waiting for hosting](http://127.0.0.1:8000/controllers/hosting/#waiting-customers). Filter by email and choose **Review allocation** on that specific row. Check email, package, request number, server names and slot quantities. **Keep pending** changes nothing. If a single host becomes eligible, the capacity job places the package there automatically. Insufficient combined capacity leaves it pending.
3. To authorize a split, choose **Allocate across multiple servers** on a current proposal. Check the confirmation and the [capacity history](http://127.0.0.1:8000/controllers/capacity/). A conflict means the request or layout changed, or billing is being updated. Return to the list and reopen the request. Never replay a stale confirmation. The decision only covers this allowance. The Windows worker installs and verifies each submitted account separately. No order or trading activation follows from the reservation.
4. In [Free trials](http://127.0.0.1:8000/users/free-trials/) choose **Review** for a specific pending request. Use automatic FIFO, select a whole eligible server, or review the available split if no single server fits. Use **More servers** for any remaining rows, then **Approve across multiple servers**. A successful decision starts the trial. Without approval it stays pending.
5. In [Accounts → Add account](http://127.0.0.1:8000/accounts/new/), an owner has no package. The system checks existing placements plus one account. If another server is needed, review its name and explicitly check the approval box for that single registration. Close the form to wait. Reopen it after capacity changes. If one destination could hold the whole group but an existing installation would have to move, inspect the source in Windows hosting and follow the separate controlled transfer procedure. No approval here can force-move a running installation.

### Main PC before the physical PC2 test

On the **main PC**, open **Windows PowerShell**. The first two commands check when the existing main-project gateway task last started and whether it accepts connections. Run the third on **PC2** as well. A successful connection prints `True`.

```powershell
Get-ScheduledTask -TaskName 'TradeHum Main LAN Worker Gateway' | Select-Object TaskName, State
Get-ScheduledTaskInfo -TaskName 'TradeHum Main LAN Worker Gateway' | Select-Object LastRunTime, LastTaskResult
Test-NetConnection 192.168.1.102 -Port 18445 -InformationLevel Quiet
```

After the 13 December reboot the LAN gateway was already listening again. If the gateway is running from before a later code update, schedule a maintenance window so restarting it will not interrupt working terminals. In **Task Scheduler → Task Scheduler Library**, select **TradeHum Main LAN Worker Gateway**, use **End** once, wait for the listener to stop, then choose **Run**. If the port stays open, investigate the existing listener instead of starting a second gateway. Recheck the port and [server heartbeat](http://127.0.0.1:8000/controllers/hosting/#servers). The main site's web server on port 8000 starts separately using the command above.

Follow the [PC2 update and cleanup procedure](#13-december--a-deleted-account-still-holds-a-windows-slot) before the allocation test. Wait for a fresh PC2 heartbeat and confirmation that its cleanup hold has cleared. If either check fails, keep the request pending. Never mark cleanup complete by hand just to create space. A new two-slot package with two free slots on the first machine should stay together there. To exercise distribution in an isolated test, arrange one eligible slot on each server. Confirm that both remain free until the owner approves.

### Optional operator commands

The panel is the normal route. From the same local VS Code PowerShell terminal, replace OWNER with the active owner username, NOTICE with the waiting package request number and TRIAL with the trial request number. Use only the matching preview's token in place of TOKEN. The two approval commands change reservations. Review the customer and each server first. These commands use the main project settings. On the Linux server, from the activated environment in `/opt/tradehum/web`, replace `.\web\.venv\Scripts\python.exe web/manage.py` with `python manage.py`.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup list --owner OWNER
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup review-placement --owner OWNER --notice NOTICE
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup allocate-across-servers --owner OWNER --notice NOTICE --approval TOKEN
.\web\.venv\Scripts\python.exe web/manage.py product_trial_review review-placement --owner OWNER --request TRIAL
.\web\.venv\Scripts\python.exe web/manage.py product_trial_review approve --owner OWNER --request TRIAL --approval TOKEN
```

Review is read-only. A split token binds the current proposal to a particular request. A waiting or transfer response has no usable token. For ordinary trial approval omit `--approval TOKEN` and optionally specify `--server SERVER_UUID`. No command above submits broker passwords, starts a terminal or closes a trade.

### Automated verification on the main PC · FIX-5

Use the existing isolated product test cluster. The temporary PowerShell variable selects the test PostgreSQL port only in this terminal. The runner disables live signals, payments and the external interpreter. The focused command tests placement, lifecycle, explicit approval, concurrency, transfers and browser behavior. The second uses fresh databases for all product apps.

```powershell
$env:TRADEHUM_TEST_CLUSTER_PORT='55438'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_group_placement billing.test_trial_requests operations.test_capacity_reservations operations.test_fleet_scale operations.test_host_setup operations.test_host_transfer trading.tests.CapacityTests portal.test_browser.TemplateBrowserTests.test_owner_reviews_distribution_desktop_and_mobile portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure portal.test_browser.TemplateBrowserTests.test_registration_recovers_saved_account_after_lost_response --parallel 1 --keepdb -v 1
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --parallel 4 -v 2
```

Expect the test runner to end with **OK**. Check any skips explicitly. A missing bootstrap password requires the isolated cluster setup. If the existing development cluster is stopped after a reboot, follow the [test cluster instructions](product_platform_commands.md) and wait for PostgreSQL recovery before testing. Never point the runner at the project or production database.

To check the selector on its own or reproduce the Customer access test, use the same test port and PowerShell terminal. The first command compares placement against an exhaustive reference. The second opens Chromium at desktop and mobile widths and uses the searchable customer picker.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_group_placement.LayoutTests --parallel 1 -v 2
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_customer_access_pilot.CustomerAccessPilotBrowserTests --parallel 1 -v 2
```

### Live server · Deployment Phases 3–5

PC2 remains a separate physical acceptance step. Before rollout, back up PostgreSQL and check the migration on a staging copy. Run migrations before restarting the web and Celery services. Refresh collected static assets. Check registration numbers and legacy assignments. Hosts with no creation evidence use deterministic name order after hosts with evidence. Exercise the two-machine scenarios with test accounts before authorizing live use.

### Payment + email · P1–P3

Payment can succeed while placement waits. Approved splits queue one owner event with email and configured Telegram deliveries. A customer waiting to enter credentials may receive the existing ready email. A submitted login follows verification and its own result notification. Test real inboxes and Telegram separately. Server names belong only in the owner workspace and its configured alerts.

## 13 December · A deleted account still holds a Windows slot

1. On the main PC sign in to the [local owner panel](http://127.0.0.1:8000/controllers/hosts/). Open **Windows hosting → Windows terminal limits**. The fraction counts slots in use. Reservations and cleanup holds appear separately. A one-slot host can show **0 / 1 in use**, **0 reserved**, **1 awaiting cleanup** and **0 available** at the same time.
2. Click **awaiting cleanup** on the machine, then **View affected terminals**. The inventory filter keeps the machine and supports searches by the deleted account’s label. A slot held for cleanup cannot be used for another account. Check the machine’s connection, release and cleanup status. A heartbeat alone does not verify the installed code.
3. For the local PC2 test, open [PC2 worker software](http://127.0.0.1:8000/controllers/hosting/servers/0be2445d-2a32-491f-9f35-7447826e0e74/#worker-software) on the main PC. If the worker cannot claim a deletion and has an older or unreported release, use **Download worker update**. The owner command below exports the same host-specific package. Run it in the VS Code PowerShell terminal at the trade_ai repository root only when another copy is needed. The absolute output path must be unused because manage.py changes directory to web.

~~~powershell
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup update-kit --owner platformowner --name pc2 --output "$PWD\TradeHum-Worker-Update.zip"
~~~

4. Transfer only the ZIP to PC2. Save it under Downloads as **TradeHum-Worker-Update.zip**. Check the source and use file **Properties → Unblock → Apply** if Windows marks this trusted file as blocked. Choose **Extract All** and keep the default folder. On PC2 open **Windows PowerShell → Run as administrator**. Run this one line in the same Windows profile.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "$env:USERPROFILE\Downloads\TradeHum-Worker-Update\Update-Worker.ps1"
~~~

5. After **Release staged** or **This version is already selected for the next worker start**, restart PC2 when safe. A restart interrupts other work on that machine. Keep the existing enrollment. On the main PC confirm the release is up to date with a fresh heartbeat. Open [PC2 terminal limits](http://127.0.0.1:8000/controllers/hosts/?machine=pc2). Once the worker confirms removal, the cleanup entry disappears. The available count increases unless another booking takes the slot or the machine is unavailable. A rollback, an unclaimed job or a file error requires investigation. Never force an acknowledgement or delete the slot directly.

### Cleanup regression tests

Open trade_ai in VS Code, choose `web\.venv\Scripts\python.exe` and use its PowerShell terminal. Use the dedicated test cluster and a trusted, unconfigured MT5 base only. The variable enables the Windows disposable process test for this session. Omit the assignment to skip that optional acceptance test on machines without the fixture.

~~~powershell
$env:SIGNALDESK_TEST_MT5_BASE = 'E:/Software/MetaTrader5 Apps/MT5 Base/terminal64.exe'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_remote_hosts operations.test_terminal_cleanup operations.test_host_setup operations.test_worker_release operations.test_capacity_reservations operations.test_host_transfer portal.test_browser.TemplateBrowserTests.test_windows_host_setup_browser_and_unchanged_limits portal.test_browser.TemplateBrowserTests.test_owner_hosting_shortcuts_on_desktop_and_mobile portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete portal.test_browser.TemplateBrowserTests.test_cleanup_hold_and_automatic_release_on_terminal_limits --parallel 1 --keepdb -v 1
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_host_setup operations.test_capacity_reservations.ReservationTests.test_drain_blocks_new_work_and_preserves_existing_use_and_bookings portal.test_browser.TemplateBrowserTests.test_cleanup_hold_and_automatic_release_on_terminal_limits operations.test_remote_hosts.RemoteHostTests.test_deleted_remote_account_holds_only_cleanup_until_worker_cycle_confirms --parallel 1 --keepdb -v 1
~~~

The first command exercises deletion, worker updates, capacity, transfers and browser flows. The shorter run covers the owner-only status response, second-page isolation, parked capacity, the worker cycle and the browser. Expect **OK**. PC2 still needs a separate on-machine acceptance check.

## 12 December · Windows worker broker lookup

1. On the main PC, sign in to the local owner panel. In **Windows hosting → Servers & waiting customers**, open the assigned machine. Under **Worker software**, download **TradeHum-Worker-Update.zip** for that machine. The existing [owner command](#11-december--enrolled-worker-updates-and-smaller-packages) exports the same kit. Never use a kit issued for another host.
2. Transfer only that ZIP to the target PC. Verify the source. On Windows, open its **Properties** and use **Unblock** only if the trusted download is marked as blocked. Select **Extract All**. In the extracted folder containing `Update-Worker.ps1`, copy the folder path from the address bar. Open **Windows PowerShell → Run as administrator** on the target PC and run these two commands individually, substituting that path.

~~~powershell
Set-Location -LiteralPath 'C:\path\to\extracted\folder'
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\Update-Worker.ps1
~~~

3. Wait for **Release staged** or **This version is already selected for the next worker start**. Restart only the worker PC once it is safe to interrupt all its accounts. The update reuses its existing enrollment. If staging fails, check the exact error before restarting.
4. On the main PC, reopen the same server. Confirm the heartbeat is current and **Running release** equals **Published release**. A rollback indicates startup failed. **Unreported** means the running version has not been confirmed. See [Accounts](http://127.0.0.1:8000/accounts/) and check **View connection**. A due remote retry runs on the worker’s next available polling cycle. A directory failure does not establish that a password is incorrect. A verified login and **Automation is off** are the expected result for a previously inactive owner account. Do not activate trading as a verification test.

### Local verification commands

Open the `trade_ai` repository in VS Code. Select `web\.venv\Scripts\python.exe` as interpreter. Use PowerShell in that repository with the isolated product PostgreSQL cluster running. The temporary variable below enables one disposable Windows terminal test on a copy of the approved binary. Omit it on machines without an approved copy and expect that test to be skipped. No broker password is needed.

~~~powershell
$env:SIGNALDESK_TEST_MT5_BASE = 'E:/Software/MetaTrader5 Apps/MT5 Base/terminal64.exe'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_remote_hosts `
  operations.test_enrollment `
  operations.test_account_access_status `
  operations.test_account_onboarding `
  billing.test_account_choices `
  operations.test_terminal_activation `
  operations.test_worker_release `
  trading.test_partner_verification `
  operations.test_provisioning `
  operations.test_terminal_cleanup `
  operations.test_host_transfer `
  portal.test_local_tunnel `
  portal.test_browser.TemplateBrowserTests.test_remote_lookup_failure_and_success_refresh_without_activation `
  portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real `
  portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page `
  portal.test_browser.TemplateBrowserTests.test_account_card_readable_recovery_status_desktop_tablet_mobile `
  portal.test_browser.TemplateBrowserTests.test_account_credential_browser_never_displays_secret_or_starts_worker `
  portal.test_browser.TemplateBrowserTests.test_failed_recovery_card_explains_action_for_owner_and_customer `
  portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete `
  portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure `
  portal.test_browser.TemplateBrowserTests.test_registration_recovers_saved_account_after_lost_response `
  --parallel 1 --keepdb -v 1
Remove-Item Env:SIGNALDESK_TEST_MT5_BASE
web\.venv\Scripts\python.exe -m unittest discover -s deploy/windows -p 'test_worker*.py' -v
node --check web/portal/static/portal/account_setup.js
git diff --check
~~~

Expect the Django verification, release, registration, cleanup and Chromium tests and the separate PowerShell update tests to report **OK**. The last two commands should exit successfully without errors. These checks cannot confirm the broker login on a physical remote machine.

## 12 December · Find a page

Sign in at [Windows terminal limits](http://127.0.0.1:8000/controllers/hosts/) and choose **Find a page** in the top bar. Scroll the list, search for `terminal`, and use the arrow keys and Enter to open a result. Esc closes the dialog. Search and close controls should remain visible. If the old white panel appears, refresh the page and check the port. The Docker lab on 18080 uses its own image.

From the `trade_ai` directory in VS Code PowerShell, run the two focused Chromium checks against the local PostgreSQL test database.

```powershell
web\.venv\Scripts\python.exe web/manage.py test portal.test_browser.TemplateBrowserTests.test_page_finder_layout_and_keyboard_navigation portal.test_browser.TemplateBrowserTests.test_page_finder_customer_destinations_and_appearance --settings=config.test_settings --keepdb --noinput
```

Expect two passing tests and screenshots in `data/product_platform/browser/`. The separate `test_owner_sidebar_scrollbar_on_windows_hosting` check also captures the Windows scrollbar at 884 × 744.

For the broader navigation regression run, paste the whole block in PowerShell from the same directory. It includes both focused tests. The last two commands check JavaScript syntax and Git whitespace.

```powershell
web\.venv\Scripts\python.exe web/manage.py test `
  portal.test_browser.TemplateBrowserTests.test_shared_tradehum_navigation_brand_and_type `
  portal.test_browser.TemplateBrowserTests.test_page_finder_layout_and_keyboard_navigation `
  portal.test_browser.TemplateBrowserTests.test_page_finder_customer_destinations_and_appearance `
  portal.test_browser.TemplateBrowserTests.test_owner_sidebar_scrollbar_on_windows_hosting `
  portal.test_browser.TemplateBrowserTests.test_owner_dialog_and_actions_animate_without_a_motion_setting `
  portal.test_browser.TemplateBrowserTests.test_directory_package_edit_and_customer_records_navigation `
  portal.test_browser.TemplateBrowserTests.test_shared_navigation_on_operational_panels `
  portal.test_browser.TemplateBrowserTests.test_customer_navigation_mobile_tablet_desktop `
  portal.test_browser.TemplateBrowserTests.test_owner_hosting_shortcuts_on_desktop_and_mobile `
  --settings=config.test_settings --keepdb --noinput
node --check web/portal/static/portal/page_finder.js
git diff --check
```

## 12 December · Confirmed account deletion

In **Accounts → Delete account**, type the name in the highlighted box exactly. Confirm only for an account you intend to remove. TradeHum disables account actions and withdraws automation access. It never signs in to the broker to delete a registration. Open positions and pending orders stay at the broker, and TradeHum stops managing them. Bills and profile obligations remain.

**Deletion in progress** is safe to leave. The account's own Windows machine must confirm private file removal before its physical slot can be reused. If a machine is offline, bring its updated agent online. Windows file locks retry automatically. An ownership warning means the installation path requires review. Never remove another user's installation to clear this warning. The Accounts page shows the result without repeated navigation. A rejected login from an older build did not queue deletion. Repeat the confirmation on the updated page.

In VS Code open the `trade_ai` root, select `web\.venv\Scripts\python.exe` and open PowerShell. On the local development database, apply the two operations migrations and run Django if it is not already running.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open [Accounts](http://127.0.0.1:8000/accounts/). The first authorized confirmation returns HTTP 202 for JavaScript. Subsequent requests read small batches of status from `/accounts/removals/`. Check that only one POST is made, other cards still work, and no document navigation occurs. Account deleted means all tracked slots are clear. The owner CLI accepts the same label and performs its first cleanup pass immediately. A parked account does not use an extra slot for deletion.

For a later authorized live release, apply both migrations before restarting web, worker gateway and capacity processes. Run `python manage.py collectstatic --noinput` from `/opt/tradehum/web` with `/opt/tradehum/.venv` active. Update the Windows agent separately. A running Celery capacity worker and scheduler are required when capacity uses Celery. Verify with a disposable remote account and a second unaffected account.

### Optional owner commands

Use **Windows hosting → Windows terminal limits → Edit terminal limit** to check how many slots are occupied or reserved. The minimum also covers concurrent checks. A lower limit cannot evict existing users. A parked registration keeps its files without occupying an active slot.

For operator equivalents, work from `trade_ai/web` with the web virtual environment active. Replace each placeholder. The first command lists hosts. The second changes one limit. The final command permanently removes a single confirmed registration. It can report a queued retry or pending Windows cleanup. Follow the result on [Accounts](http://127.0.0.1:8000/accounts/). Do not run the last two commands as routine verification.

```powershell
python manage.py product_host_setup list --owner OWNER_USERNAME
python manage.py product_host_setup resize --owner OWNER_USERNAME --name MACHINE_ID --previous OLD_LIMIT --capacity NEW_LIMIT
python manage.py product_account_delete --owner OWNER_USERNAME --account ACCOUNT_UUID --confirm-label "EXACT ACCOUNT NAME"
```

### Tests from the repository root

Use the isolated project PostgreSQL cluster on 55438, Playwright Chromium and a trusted unsigned-in MT5 base for the following regression runs. Replace the example path with that base executable. The environment variable is scoped to this PowerShell session. Never point the disposable terminal test at a customer installation. The host test skips without the variable.

```powershell
node --check web/portal/static/portal/account_setup.js
node --check web/portal/static/portal/account_removal.js
$env:SIGNALDESK_TEST_MT5_BASE = 'FULL_PATH_TO_APPROVED_BASE\terminal64.exe'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_cleanup operations.test_remote_hosts operations.test_host_transfer operations.test_account_supervisor operations.test_host_setup operations.test_capacity_reservations operations.test_enrollment operations.test_worker_release trading.test_account_lifecycle billing.test_background portal.test_browser.TemplateBrowserTests.test_delete_confirmation_and_validation_use_translucent_scarlet portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete portal.test_browser.TemplateBrowserTests.test_account_actions_have_distinct_visible_targets_at_each_width --parallel 1 -v 1
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_cleanup operations.test_remote_hosts operations.test_host_transfer operations.test_account_supervisor operations.test_controls operations.test_worker_release billing.test_background trading.test_account_lifecycle portal.test_browser.TemplateBrowserTests.test_queued_deletion_never_reloads_or_posts_twice portal.test_browser.TemplateBrowserTests.test_delete_confirmation_and_validation_use_translucent_scarlet portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete --parallel 1 -v 1
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor.AccountSupervisorTests.test_deletion_stops_only_the_currently_owned_worker_handle operations.test_terminal_cleanup.TerminalCleanupTests.test_parked_deletion_on_fully_booked_machine_locks_actions_and_leaves_reservations portal.test_browser.TemplateBrowserTests.test_queued_deletion_never_reloads_or_posts_twice --parallel 1 -v 1
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_cleanup operations.test_remote_hosts operations.test_host_transfer operations.test_account_supervisor operations.test_controls operations.test_native_authorization trading.test_account_lifecycle portal.test_browser.TemplateBrowserTests.test_queued_deletion_never_reloads_or_posts_twice portal.test_browser.TemplateBrowserTests.test_delete_confirmation_and_validation_use_translucent_scarlet portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete --parallel 1 -v 1
```

Expect `OK` with no skips on the Windows verification machine. The first run covers capacity, enrollment, hosting and the account lifecycle. The second includes observer controls, imported worker data, local locked-file retry and remote cleanup. The short run checks supervisor shutdown, parked reservations and a delayed capacity job in two browser tabs. It calls the Celery job handler on the test database without a production message broker. The last run covers the final supervisor correction and includes native authorization checks.

## 12 December · Empty Accounts layout

Run in VS Code PowerShell at the repository root with the web virtual environment, Playwright Chromium and isolated test PostgreSQL available.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_workspace portal.test_customer_workspaces portal.test_tables portal.test_browser.TemplateBrowserTests.test_empty_accounts_first_registration_and_filter_reset portal.test_browser.TemplateBrowserTests.test_empty_personal_customer_directory portal.test_browser.TemplateBrowserTests.test_packages_sidebar_icon_and_empty_customer_accounts portal.test_browser.TemplateBrowserTests.test_broker_catalogue_owner_edit_and_customer_search portal.test_browser.TemplateBrowserTests.test_owner_personal_accounts_and_explicit_customer_workspace portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure --parallel 1 -v 1
```

Expect `OK` for the owner and customer directories, first registration with simulated broker verification, filtered results, paging, broker tools and workspace permissions. Check the owner screenshots in `data/product_platform/browser/accounts-empty/`. A connection failure on port 55438 means the test cluster needs checking. Keep tests off the production database.

## 12 December · Automatic Celery startup

Run from the repository root in VS Code PowerShell with the isolated product PostgreSQL cluster available. The acceptance test also needs Docker Desktop and the Phase 1 local database bootstrap.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_background billing.test_maintenance tests.test_media_storage --parallel 1
.\web\.venv\Scripts\python.exe -m unittest discover -s deploy/linux -p test_service_units.py
.\web\.venv\Scripts\python.exe -u deploy/phase1/celery_acceptance.py
```

Expect two OK summaries and the fresh migration PASS line, followed by recovery and load checks. See [Celery operations](celery_operations.md) for setup and existing installations.

## 12 December · Private media permissions

From the VS Code PowerShell terminal at the `trade_ai` repository root run the multipart storage tests and the service unit checks.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py tests.test_media_storage --verbosity 2
.\web\.venv\Scripts\python.exe -m unittest discover -s deploy/linux
```

Expect three storage tests and two service tests to pass. No extra environment variable is required. The Linux Compose checks below also run the storage tests.

During a fresh Ubuntu installation, after the `tradehum` account and writable `/opt/tradehum/data` parent exist, run as root.

```bash
install -d -o tradehum -g tradehum -m 0700 /opt/tradehum/data/media
sudo -u tradehum test -w /opt/tradehum/data/media && echo "Media directory writable"
```

If the message is missing, check the directory owner and parent permissions with `namei -l /opt/tradehum/data/media`. Keep media private and separate from `web/staticfiles`. Never serve the media tree directly in Nginx. Include it in private persistent backups when retaining files.

## 12 December · Django 6.1.4 checks

Open the `trade_ai` repository in VS Code on the main PC. Choose `web\.venv\Scripts\python.exe` under **Python → Select Interpreter**. In a PowerShell terminal at the repository root run the following commands. Install dependencies in a fresh environment or with the local web processes stopped. The native Windows trading environment is separate.

```powershell
.\web\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
.\web\.venv\Scripts\python.exe -m pip check
.\web\.venv\Scripts\python.exe -m django --version
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py makemigrations --check --dry-run
.\web\.venv\Scripts\python.exe web/manage.py migrate --plan
```

The lock installs Django 6.1.4. Check for `No broken requirements found`, no system issues and no model changes. Review any pending migrations before applying them. Keep the same `WEB_EMAIL_*` and `WEB_FROM_EMAIL` values in the private `web/.env`. A missing setting or an unreachable PostgreSQL server needs configuration before the checks can complete.

After [initializing the isolated test cluster](product_platform_commands.md), run the web suite including browser and SMTP checks. The runner creates temporary test databases. The separate native suite uses the repository's other interpreter. The temporary Python search path lets it import source modules, fixtures and Windows launchers.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --parallel 4
$env:PYTHONPATH = 'src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest discover -s tests
Remove-Item Env:PYTHONPATH
.\web\.venv\Scripts\python.exe -m unittest discover -s web/scripts -p test_product_task_hidden.py
.\web\.venv\Scripts\python.exe -m unittest discover -s deploy/windows
.\web\.venv\Scripts\python.exe -m unittest discover -s deploy/linux
```

With Docker Desktop running and the Phase 1 PostgreSQL test setup available, exercise the Linux image, Chromium and real RabbitMQ queues on local test data.

```powershell
docker compose -f deploy/compose.yaml --profile checks run --rm --build --no-deps tests
.\web\.venv\Scripts\python.exe -u deploy/phase1/celery_acceptance.py
docker run --rm --network none tradehum-celery:acceptance python -m pip check
```

The Windows suite skips the Linux collector and the opt-in terminal test. The Linux suite covers the collector. To run the Windows cleanup test separately, use a clean MT5 template with no customer profile. The variable points to the source for the disposable copy. It only applies to this terminal session.

```powershell
$env:SIGNALDESK_TEST_MT5_BASE = 'E:/Software/MetaTrader5 Apps/MT5 Base/terminal64.exe'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_cleanup.TerminalCleanupTests.test_running_disposable_mt5 --parallel 1
Remove-Item Env:SIGNALDESK_TEST_MT5_BASE
```

Expect `OK` for each test runner and `PASS` for broker recovery and isolation checks. Run the timing tests without competing builds. Review any skips for OS-specific requirements. Rebuild services from the updated lock and refresh collected static assets when rolling out. Keep the exact pin through deployment and repeat these checks before considering 6.2 LTS.

## 12 December · Background workers

Open **Plans & billing → Billing processing → Background jobs** to see each queue's last contact, request a pass or change schedulers. The [Celery operations guide](celery_operations.md) contains the native service names, PowerShell Docker commands, matching owner CLI commands and group rollback. From the repository root on the main PC, run `.\web\.venv\Scripts\python.exe -u deploy/phase1/celery_acceptance.py` to exercise disposable RabbitMQ, PostgreSQL, SMTP timeout and worker recovery.

## Free trial review and December signal verification

On the main PC open the TradeHum project in VS Code. Sign in as an owner and open **Customer management → Free trials**. Select **Review**, then **Approve & auto-assign** or choose a server. The confirmation names the host and reserved allowance. If capacity changes during review the popup explains the outcome and the request stays pending. The customer sees the pending notice on **Subscription**.

Run these from the `trade_ai` directory in PowerShell. The test runner uses disposable PostgreSQL and mail fixtures. The CLI example changes one specified request and accepts an optional `--server UUID`.

~~~powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_trial_requests operations.test_fallback_service operations.test_fallback_api --keepdb
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_dec11_signal_repairs.py -v
.\web\.venv\Scripts\python.exe web/manage.py product_trial_review approve --owner OWNER_USERNAME --request REQUEST_ID
~~~

Run the full Django suite with `web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --parallel 4` using the web interpreter. For the full native suite set `$env:PYTHONPATH = 'src;web/scripts'` in that PowerShell session, then run `.\venv\Scripts\python.exe -m unittest discover -s tests -q`. The import path includes the demo acceptance helpers. Successful runs end with `OK`. Install the two new migrations with `web/manage.py migrate` before loading the updated central application. Existing notification and worker configuration supplies all settings.

## 11 December · Moving a private terminal

Run these commands on the central project from the directory containing the web folder. Replace the uppercase placeholders with actual identifiers. The transfer command requests a pause in management for the selected account. The Windows host handles the file and broker checks.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup drain --owner OWNER --name SOURCE
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup transfer --owner OWNER --name DESTINATION --account ACCOUNT_UUID
```

Use the owner transfer detail for progress. Before completion, the operator can request rollback with `product_host_setup rollback-transfer --owner OWNER --move TRANSFER_UUID`. Restore admission on the source when appropriate with `product_host_setup resume-admission --owner OWNER --name SOURCE`. Run the local transfer regressions with `.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_host_transfer operations.test_capacity_reservations operations.test_fleet_scale --parallel 1`. On native Linux use the project Python executable in place of the Windows venv executable.

## 11 December · Enrolled worker updates and smaller packages

On the main PC, open the trade_ai repository in VS Code and use its PowerShell terminal. In the owner panel open **Windows hosting → Servers & waiting customers**, select the enrolled Windows server and open **Worker software → Download worker update**. The owner CLI exports the same kit. Substitute the actual owner username, registered host name and an unused output file.

~~~powershell
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup update-kit --owner OWNER --name SERVER --output .\TradeHum-Worker-Update.zip
~~~

On the intended Windows worker PC, extract the kit from the trusted owner panel into its own folder. Open Windows PowerShell **as administrator** in that folder. Run the following command.

~~~powershell
.\Update-Worker.ps1
~~~

A successful stage selects the release for the next worker startup. Schedule the restart when the host can be interrupted. Check **Running release**, timestamp and heartbeat in the main owner panel afterward. A rollback indicates the new worker failed its startup check. Unreported means the gateway has not received version evidence. The owner can leave the running task alone while staging an update.

For a pending reduction open **Subscription → Subscription settings → Change or resume package → Accounts to keep**. Select preferred accounts and save the page. The owner CLI can set the complete list for a change. Repeat the account argument for each retained account.

~~~powershell
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner OWNER retain-accounts --subscription SUBSCRIPTION_UUID --change CHANGE_NUMBER --account ACCOUNT_UUID
~~~

On the main PC these checks use disposable fixtures. The database runner uses the isolated test cluster on port 55438. The Windows test stages an archive in a temporary folder and substitutes a disposable scheduler action.

~~~powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_prepaid_cycles operations.test_capacity_reservations operations.test_worker_release operations.test_remote_hosts --parallel 1
.\web\.venv\Scripts\python.exe -m unittest discover -s deploy/windows -p "test_worker*.py" -v
~~~

## 10 December · Fleet checks

Open the trade_ai folder in VS Code. On the main PC use PowerShell and the web virtual environment. Replace OWNER with your owner username. The first command reports enrollment and capacity. The second requests a point-in-time check. Open the server in Windows hosting to see the result and timestamp.

~~~powershell
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup list --owner OWNER
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup check-worker --owner OWNER --name pc2
~~~

The admission commands are drain and resume-admission with the same owner and machine arguments. Use retry-setup with --owner OWNER --account ACCOUNT_UUID for an eligible waiting request.

Run the product suite against the project's disposable PostgreSQL cluster. The temporary PYTHONPATH supplies the repository's native test helpers. A successful suite exits with code zero.

~~~powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --parallel 1
$env:PYTHONPATH = 'src;tests;web/scripts;web'
.\venv\Scripts\python.exe -m unittest discover -s tests
~~~

A waiting request may reflect a full fleet, stale heartbeat or paused machine. Inspect its reservation, server admission and broker response before retrying. See [Windows fleet implementation and verification](windows_fleet_fix_register.md).

## December 9 | Windows fleet capacity audit

Use the [fleet implementation plan](windows_fleet_fix_register.md#implementation-plan) for scenario pass conditions. The commands below inspect PC2 and do not exercise waiting-account installation.

For main-project PC2 verification, see [Live server and PC2 acceptance](windows_fleet_fix_register.md#live-server-and-pc2-acceptance) for the owner panel paths and the two read-only Windows PowerShell commands.

## December 7 | Close here around entry

The [December 8 signal regression commands](signal_audit_20261207_08.md#december-8-repair) exercise December wording, group ownership and fallback delivery.

From `trade_ai` in PowerShell, run `$env:PYTHONPATH='src;tests'` then `.\venv\Scripts\python.exe -m unittest test_p2_entry_exits test_p2_fallback_route test_p2_trade_group_mode` to exercise the local interpretation, price-gated exit and three-leg worker path using the simulated broker.

## December 7 | Verified MT5 terminal updates

Set `WEB_MT5_AUTO_UPDATE_ACCOUNTS` in the central service environment to the comma-separated UUIDs whose managed terminals may use a newer verified release. Empty keeps byte-exact approval. A literal `*` selects every account. Restart the affected service to load a configuration change. An already blocked account requires its regular Resume trading action after the setting is loaded. A worker entering recovery on a subsequent update verifies the installed release automatically and still reconciles with the broker before starting.

## December 7 | Phase 3 LAN gateway address

On PC2 run `Test-NetConnection 192.168.1.102 -Port 18444`, then use the owner-generated Windows installation command and a host invitation for the HTTPS release download. See the [LAN test runbook](lan_worker_phase3.md).

## December 7 | Channel management and flat-account recovery

Run `.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_december_management.py` from trade_ai for simulated close, stop, cancellation and reversal cases. For the connected demo test use the single-account three-target acceptance command below. The [incident follow-up](signal_loss_review_20261203_04.md#december-7-fixes-and-verification) records the actual result.

## December 7 | Local gateway renewal

The [local TLS runbook](product_platform_commands.md#local-gateway-certificate-renewal) gives the certificate status command and the isolated renewal test commands.

## December 7 | Fallback replay

The [fallback runbook](openai_signal_fallback_plan.md#december-7--open-session-routing-and-measured-cost) includes offline replay, regression commands and the explicit paid replay option.

## December 5 | P1 chart-concept research commands

Use the existing activated venv, repository root. No MT5 connection or `.env`
change. [Concept screen commands](p1_chart_concept_screen.md#commands-vs-code-powershell-repo-root-existing-venv-activated)
include focused tests, saved-result inspection and the reproducible generation
command. The ID `icmarkets-xauusd-concept-screen-20261205-02` names a research
output folder, not a broker account. Never overwrite an interrupted experiment.

## December 5 | Remote Windows worker

The [remote Windows worker runbook](remote_windows_phase2.md) includes local HTTPS startup, packaging, Windows boot-task installation, owner enrollment, revocation and acceptance commands.

## December 4 | Signal and worker audit

Run the reviewed sequences with `venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_price_target_sequences.py` from the repository root with `PYTHONPATH=src;tests`. Run `operations.test_live_signals` and `operations.test_native_authorization` on the isolated Django test database. See the [December 4 audit](signal_audit_20261204.md).

## December 3 | Repeatable entry and close checks

From trade_ai in PowerShell, set `$env:PYTHONPATH='src;tests'` so Python loads the application and its fixtures. Run `venv\Scripts\python.exe -m unittest discover -q -s tests -p 'test_p2_*.py'` for the P2 suite. Run `venv\Scripts\python.exe tests/benchmark_p2_entry_latency.py` for the fresh/89/500 closed-allocation benchmark. It reports five observations per size, median, sample p95, worst and number taking at least three seconds, using simulated MT5. Use `--legs 3` for the three-target short call. Add `--open-group` for a complete BUY signal while another simulated group remains open. The full customer signal path also includes collection, HTTPS, account claims and broker latency.

For the authorized connected demo only, run `web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --entry-stop-only --three-targets --source-demo <owner-demo-account-uuid>`. The current harness uses a dedicated signed HTTPS publisher and an isolated stream. It pauses and restores the selected demo worker. A flat-account preflight failure means the test did not submit orders. Inspect result.json and pair every native_started_at with the signal captured_at.

## December 3 | OPEN EXTRA GOLD BUYS and the 3767 follow-up

In trade_ai set $env:PYTHONPATH='src;tests' then run venv\Scripts\python.exe -m unittest -q test_p2_trade_group_mode test_p2_snapshot_race test_p2_entry_linking. Expect OK. The cases cover the independent EXTRA expiry followed by BUY 3767, duplicate delivery, linked add-on isolation and concurrent changes to MT5 exposure.

## December 3 | Missed OPEN GOLD BUYS at 19:35 Dhaka

From trade_ai set $env:PYTHONPATH='src;tests' in PowerShell. Run venv\Scripts\python.exe -m unittest -q test_p2_trade_group_mode test_p2_entry_linking test_p2_entry_dependencies test_p2_snapshot_race. These use a simulated MT5 bridge and verify proof of no send, fresh contract entry, duplicate delivery, close dependencies and snapshot consistency.
For a new incident compare the gateway receipt with worker_received_at, handling_started_at, the provisional preview time, entry_preparation_ms and the engine's entry_started_at. Check native grants and native attempts separately.

## December 3 | Global two- or three-trade signal groups

From the trade_ai folder, open Trade controls at /controllers/close-all/ as the owner, choose the group size and click Save group size. The equivalent audited command is:

    web\.venv\Scripts\python.exe web\manage.py product_trade_group_size 3 --owner platformowner

Use 2 as the argument to select the existing two-order rule for future groups. Test the allocation and management rules without a broker:

    venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_trade_group_mode.py

Six tests cover direct signals, provisional targets, validated amendments, concurrent submissions and break-even protection. For authorized connected demo acceptance, use the active, flat owner demo's ID:

    web\.venv\Scripts\python.exe web\scripts\demo_pair_acceptance.py --run-demo --existing-terminals --entry-stop-only --three-targets --source-demo <demo-uuid>

This last command places demo orders. It requires the isolated acceptance PostgreSQL service, a running source demo with its own allocated slot and a market accepting the order. Start with the demo running so the script can protect its slot during the pause. Check the acceptance result and confirm the source worker returned to listening.

## December 3 | Missed short call and fresh 3679 signal

From trade_ai in PowerShell with PYTHONPATH set to src;tests, run `venv/Scripts/python.exe -m unittest test_p2_account_adapter test_p2_product_fix_parity test_p2_product_pending_sequences test_p2_entry_linking` for the December 3 short-call and fresh-details regression.

## Check product pair dispatch on Windows

From the trade_ai directory, run the isolated MT5 adapter and message-path tests in PowerShell.

```powershell
$env:PYTHONPATH='src;tests'
venv/Scripts/python.exe -m unittest test_p2_account_adapter test_p2_product_pending_sequences test_p2_product_lost_pending
```

After a managed host reload, each enabled worker's `controller.json` should have a fresh heartbeat and `entry_dispatch = PAIRED_MARKET_AND_LIMIT`. For a natural signal, compare the two `native_started_at` and `native_returned_at` fields and match each result to its broker order and protection.

## Linux deployment rehearsal

From `trade_ai`, run `.\web\.venv\Scripts\python.exe deploy/phase1/bootstrap.py`, then `docker compose -f deploy/compose.yaml up -d --build`. Open [the isolated panel](http://127.0.0.1:18080/login/). The [Phase 1 runbook](linux_central_phase1.md) includes commands for the recreation check, regression suite and shutdown.

## Channel interpretation

Windows hosting → Reload trading services applies mode changes to the gateway, interpreter and workers. The managed host starts the interpreter automatically. The provider check below submits only synthetic text and requires agreement with the worker validator.

Run `.\web\.venv\Scripts\python.exe web/manage.py product_signal_fallback --check-api` for a synthetic provider check. The [observer runbook](openai_signal_fallback_plan.md) includes launch, shutdown, modes and automated acceptance commands.

## Test the Exness notice during checkout

`.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_crypto_browser.CryptoBrowserTests.test_customer_checkout_and_owner_processing_at_three_widths --parallel 1` exercises the modal, guide, skip, network choice and mocked provider handoff in Chromium.

## Shorter package cards · November 30

Use the existing card-copy command for future description edits, or paste an active description from docs/packages-copy.html into the package editor. Run the package discount and card description tests listed below to check the four-column desktop layout and single-column mobile layout.

## Check the v4 discount-card integration

From the trade_ai root run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_package_discounts billing.test_card_descriptions --parallel 1`. Compare the output on /pricing/ and /billing/offers/ against the preview.html in the owner-supplied tradehum-package-cards-v4 folder.

## View and verify festival package cards

Open `/`, `/pricing/` or `/billing/offers/`. A published offer appears through its final UTC discount day. From the project root, run the following against the isolated PostgreSQL instance for the pricing, copy, checkout action and browser regressions.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_package_discounts billing.test_card_descriptions billing.test_commercial_browser --parallel 1
```

## Verify customer signup and email sign-in

From the project root, apply the login-code table with `.\web\.venv\Scripts\python.exe web/manage.py migrate`. In `web/.env`, set the optional `WEB_IDENTITY_PUBLIC_URL` to the customer-facing HTTPS origin for verification and password-reset links. An empty value uses `WEB_PUBLIC_URL`. Restart the web server after changing the origin.

`.\web\.venv\Scripts\python.exe web/manage.py product_email_check` checks SMTP authentication without sending mail. For isolated coverage of signup, the rendered email, the browser challenge, password reset and checkout handoff, run:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts portal.test_customer_verification_browser portal.test_home portal.test_auth_design portal.test_browser.TemplateBrowserTests.test_identity_signup_verify_and_password_recovery billing.test_nowpayments --parallel 1
```

## Verify owner trading permission

Open **Accounts** in the owner workspace to inspect the owner's own accounts. Open **Customers → View accounts** to inspect a customer's expiry warnings. For isolated regression checks from the trade_ai directory:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations worker_gateway portal.test_browser.TemplateBrowserTests.test_access_expiry_and_payment_cards_desktop_tablet_mobile --parallel 1
```

This exercises short-lived worker credentials, owner renewal, customer expiry, revocation, host recovery and the rendered customer cards using fixture accounts. The managed gateway and supervisor load Python changes on restart. Operations → Reload trading services briefly interrupts active listeners.

## Checkout return and account allowance verification

From the trade_ai directory in PowerShell, run the isolated Django and Chromium checks:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_nowpayments billing.test_crypto_browser portal.test_customer_workspaces --parallel 1
```

The checks follow the hosted checkout handoff, verify invoice ownership after sign-in, and render payment states and account counts using fixture customers and payment receipts.

## Monthly renewal verification

From `trade_ai`, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_maintenance billing.test_prepaid_cycles billing.test_upgrades billing.test_customer_access_pilot billing.test_crypto_browser --parallel 1`. This uses the disposable database and a local browser to check invoice timing, package selection, payment states and sandbox access. A passing run ends with `OK`.

## Owner package removal

Deploy with `web/manage.py migrate billing` using the web interpreter. From trade_ai, repeat the isolated checks with `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_commercial billing.test_admin_lists portal.test_browser.TemplateBrowserTests.test_owner_package_controls_and_profit_signup_form billing.test_public_pages --keepdb`. The owner action is under Plans & payments → Plans → Delete.

## Billing acceptance · November 27

See the [billing release commands](billing_acceptance_20261127.md#repeat-the-local-checks) for the eight-label product suite and native tests. A parallel product run without `--keepdb` creates its own uniquely named test database and worker clones.

## Monthly upgrades and renewal reminders

Apply the billing migrations through 0030 using `.\web\.venv\Scripts\python.exe web/manage.py migrate billing`. The data migration reconciles qualifying historical manual receipts. Run `billing.test_legacy_upgrade_terms` with the product test runner when changing the attribution rule.

Customers can open **Packages** to select a higher tier and review the invoice, or **Subscription → Renew package** for their existing allowance. The expiry reminder appears ten days before the paid boundary. A paid downgrade displays its scheduled start. An untouched pending change can be cancelled from **Change package → Cancel change and renew current package**.

From `trade_ai`, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_upgrades billing.test_prepaid_cycles billing.test_commercial_browser.BillingBrowserTests.test_upgrade_checkout_and_receipt_layout --keepdb` against the isolated test database. On deployment, apply billing migration 0029 before exposing the new code and run `manage.py migrate --check`. On the owner CLI, `manage.py product_billing_operations --owner OWNER keep-and-renew --subscription SUBSCRIPTION_ID --change CHANGE_ID` withdraws an untouched change and returns the renewal invoice. The existing change-package and prepare-change commands use the same pricing and settlement services as the panel.

## Check a disputed Add account result

From `trade_ai`, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_local_tunnel portal.test_browser.TemplateBrowserTests.test_registration_recovers_saved_account_after_lost_response --keepdb`. The browser creates disposable accounts, interrupts their registration replies and verifies the saved result without a second submission.

For an additive migration, apply it against the target database **before** serving code that reads the new columns. If a development web server reloads code from a shared directory, pause web traffic during the change. Run `.\web\.venv\Scripts\python.exe web/manage.py migrate --check` before reopening access. A nonzero exit indicates pending migrations.

## Test the USDT checkout

Package card publishing is available in **Plans & payments**. For the equivalent owner command use `.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner OWNER_USERNAME card-copy --target PACKAGE_UUID --html-file .\card.html`. Replace the target with `trial` or `enterprise` for the two catalogue-wide cards. The input is UTF-8 HTML. An empty file restores the standard features. Run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_card_descriptions --keepdb` for the owner create/edit and public/panel rendering regressions.

Run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_commercial_browser.BillingBrowserTests.test_package_editor_pricing_model_opens_one_picker --keepdb` to check that the Pricing model field opens a single menu on desktop and mobile viewports and retains the selected value.

Run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_customer_access_pilot billing.test_customer_access_cycle --keepdb` from the TradeHum repository to check the owner picker, list permissions and sandbox subscription lifecycle against the isolated PostgreSQL cluster.

For the [registered customer pilot](billing_customer_access_pilot.md), run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_customer_access_pilot accounts.test_identity --keepdb` from `trade_ai`. This uses isolated PostgreSQL and synthetic customers. On deployment apply billing migrations through 0040 with `.\web\.venv\Scripts\python.exe web/manage.py migrate` before serving the new page.

From `trade_ai`, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_nowpayments billing.test_account_choices --keepdb` for the gateway and post-payment account tests. The signed notification test checks expired and paid access, the customer-facing receipt and duplicate delivery with a simulated provider. The [handoff](current_project_handoff.md) records the separate external ngrok run.

From the repository root, run `.\web\.venv\Scripts\python.exe web/scripts/audit_change_impact.py` to list the file and line of every direct Python call to the audited rules. Append function names to narrow the list or inspect another rule. Cross-check templates, asynchronous workers and external callbacks using the [change map](trading_billing_audit_20261126.md).

From `trade_ai`, run `.\web\.venv\Scripts\python.exe web/manage.py migrate billing 0026` to add the manual quote balance. For the full product suite use `.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --keepdb`.

For the root Python suite, include the acceptance helper modules on the import path for that PowerShell session.

```powershell
$env:PYTHONPATH='src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest discover -s tests -q
```

From `trade_ai/web`, run `.\.venv\Scripts\python.exe scripts/test_product.py billing operations.test_entry_access --keepdb` to exercise invoice, payment, account-access and browser regressions in the test cluster. After applying billing migration 0025, an untouched future renewal cancelled before its period should appear under Subscription → Invoices → Withdrawn with zero remaining. The original issue amount remains in history.

From `trade_ai/web`, run `.\.venv\Scripts\python.exe manage.py migrate` to apply invoice pricing snapshots, then `.\.venv\Scripts\python.exe scripts/test_product.py billing accounts.test_identity --keepdb` for isolated billing, checkout browser and identity regression coverage. In the local panel, open Subscription → Pay now to see the billing period, quantity, unit price and payment deadline. A sandbox checkout must identify itself before a provider redirect. Its receipts grant zero credit.

Use `WEB_NOWPAYMENTS_PUBLIC_URL=https://your-tunnel.ngrok-free.dev` for a dedicated HTTPS callback and return origin, or leave it blank to use `WEB_PUBLIC_URL`. A change to either origin requires reloading the Django web process.

From `trade_ai` run `.\web\.venv\Scripts\python.exe web/manage.py test billing.test_nowpayments billing.test_payment_providers billing.test_crypto_browser billing.test_billing_delivery`. Success ends in OK. For a configured sandbox checkout the owner command is `.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner crypto-checkout --invoice INVOICE_UUID --network usdtbsc`. Use an unpaid test invoice. Select the same network in Settings → Coins in NOWPayments. See the [gateway plan](product_nowpayments_billing_20261114.md).

## Check the Trades & reports navigation

From `trade_ai`, run the following command to check the horizontal and wrapped button spacing and clearance above the report panel. An OK result covers all three report types at four widths.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_report_navigation_spacing --keepdb
```

## Checkbox label alignment

From the `trade_ai` directory, run the local Chromium tests below. They compare the vertical centre of each box to the first visible word of its associated caption. Differences over two CSS pixels or text overlapping the box fail the check. The inventory exercises the populated screens at desktop, tablet and phone sizes. The focused tests also exercise the Lot rules form and the host-reload confirmation dialog.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_shared_checkbox_appearance_and_interaction portal.test_browser.TemplateBrowserTests.test_owner_service_reload_confirmation_and_feedback_without_navigation portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit --keepdb
```

## Lot-rule button layout

Run from the `trade_ai` directory. The customer journey checks that every Remove label fits inside its button and table cell from 320 to 1440 pixels. The inventory checks visible button labels across the public, customer and owner screens for words that split between lines.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit --keepdb
```

## Verify checkbox styling and behaviour

From the `trade_ai` directory, run the Chromium interaction test against the disposable local test database.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_shared_checkbox_appearance_and_interaction --keepdb
```

An OK result covers label clicks, keyboard toggling and focus, disabled and partially selected states, Windows forced colours and the existing switch widgets. Desktop and phone previews are saved in `data/product_platform/browser/checkboxes/`.

## Local panel design review

Run from the `trade_ai` directory in PowerShell. The first command renders the page inventory in Chromium and exercises the authenticated backup-code flow using test accounts. The second checks the billing, deletion and login feedback layouts.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit portal.test_mfa_recovery_browser --keepdb
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_billing_task_header_and_confirmation_alignment portal.test_browser.TemplateBrowserTests.test_delete_confirmation_and_validation_use_translucent_scarlet portal.test_browser.TemplateBrowserTests.test_signin_error_tint_in_light_and_dark portal.test_browser.TemplateBrowserTests.test_access_expiry_and_payment_cards_desktop_tablet_mobile --keepdb
```

An OK result means the assertions passed. Open `data/product_platform/browser/full-ui-audit/index.html` for full-page screenshots. The separate `mfa_recovery` directory contains the authenticated challenge and recovery previews. Inventory failures include the affected role, URL and viewport when available.

## Publish or verify the Exness partner guide

From the trade_ai directory, seed any missing website pages. The command preserves owner edits.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py seed_website_policies
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_website_policies trading.test_partner_verification portal.test_browser.TemplateBrowserTests.test_registration_modal_explains_missing_partner_on_submit portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page --keepdb
```

Open /exness-partner/ on the website or /workspace/policies/exness-partner/ as the owner.

## November 24 — public website redesign

Run the website with `.\web\.venv\Scripts\python.exe web/manage.py runserver`. Open `/`, `/pricing/`, `/login/` or `/register/`. The moon/sun button carries the public theme between pages. The homepage uses `portal/public/hero-chart-study.jpg`. The account-access illustration uses `portal/public/hero.jpg`.

To verify the public signup, verification, sign-in and recovery screens on the isolated test database, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_auth_design portal.test_customer_verification_browser portal.test_mfa_recovery_browser --keepdb`.

Tests (start the isolated 55438 cluster first with the documented `local_postgres.py start` command):

`.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_home billing.test_public_pages billing.test_commercial_browser portal.test_browser`

They check published packages and terms, direct card selection through sign-in, the signed-in header, fee calculator, theme switch, skip link and reduced-motion view.

November 18 — [TP1 closure race repair and verification commands](product_tp1_closure_race_20261118.md#normal-controls-and-reproducible-tests): panel Accounts → Resume trading uses the existing scoped reconciliation service, with no Windows restart or missed-entry replay. Focused entry-stop, entry-linking and open-recovery unittest commands are documented there. No new environment variables.

November 18 — Closed-pair SL-to-entry reporting: [regression commands, actual demo proof and scoped reload](product_closed_entry_stop_link_20261118.md). Normal navigation remains Accounts → Signal history / Reports. Demo reload already completed; no command needs repeating. No .env changes.

November 17 — Entry-stop fallback repair: regression commands and the existing owner service-reload command are in [the repair report](product_entry_stop_fallback_20261117.md). No new environment variables. Normal customer use is Accounts → Signal history; operator commands remain owner-only.

November 17 — [MT5 update-recovery repair: panel steps and regression commands](product_mt5_update_recovery_20261117.md). Both affected accounts are already recovered; no repeat reload is needed. Normal checks: Accounts → status / Signal history. Existing owner Operations → Reload trading services loads future fixes without rebooting Windows. No new environment variables.

November 17 — Supersedes the PC-restart instruction: owner panel now provides Operations → Reload trading services with scoped Windows task/Python-tree checks, confirmation and inline feedback. Account recovery is a prominent red alert; progress/listening have distinct states. 25 isolated tests and the harmless Windows task reload/preservation test passed. No operational trading reload, orders, risk or ML changes; owner executes next. [Panel steps and results](product_panel_service_reload_20261117.md). No new environment variables.

November 17 — Recovery warnings now explain stopped trading, the Resume trading action and conditional success. Resume acknowledgement survives the immediate status poll. 15 isolated tests passed, plus the expanded progress/failure browser regression. No trading reload/resume, orders, risk or ML changes. Owner steps and tests: [recovery UI repair](product_recovery_message_ui_20261117.md). No new environment variables.

## November 16 — zero-margin and recovery repair (existing 8.6c / 8.6e–f / 8.8c)

Normal UI remains **Accounts → account → Signal history / Trading controls**. **Resume trading** can start listening for new signals after recovery; it is not a no-orders test action. Trading services were not reloaded for this repair.

From `trade_ai`, these verification commands use synthetic brokers / the isolated test database:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_zero_margin_recovery.py
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_account_auto_recovery operations.test_recovery_evidence portal.test_activity_copy --keepdb
```

[Full results and safe operational limits](product_zero_margin_recovery_20261116.md). No new `.env` variables.

## November 16 — bill navigation and renewal fallback

Normal UI: Customer **Subscription → Pay now**; notices/header/account cards link to the same bill. Owner **Customers → Billing & payments → Review bill → Record verified payment**. A due monthly subscription without a bill offers **Prepare renewal bill**; no terminal command required.

Optional owner equivalent (creates an unpaid bill only):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner prepare-renewal --subscription SUBSCRIPTION_UUID
```

Isolated regression (no operational orders/payments):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing operations.test_entry_access operations.test_native_authorization operations.test_runtime_lease operations.test_account_access_status portal.test_browser.TemplateBrowserTests.test_access_expiry_and_payment_cards_desktop_tablet_mobile --keepdb
```

[billing-access implementation and test report](product_billing_access_completion_20261116.md). No new environment variables or migrations. Existing startup commands below remain unchanged.

## November 16 — account expiry and payment notices (existing 8.2b–c / 8.4f / 8.6e–f / 8.8c)

Account cards now distinguish expired app permission, expired trial/subscription, overdue payment, payment review and inactive customer access, with readable UTC deadlines and role-appropriate actions. Explicit **Renew permission & resume** preserves the exact approved risk policy and queues reconciliation; it cannot renew revoked permission or bypass billing. Existing automatic-renewal opt-ins remain unchanged (both saved broker presets currently have renewal off). No operational account activation, orders, payment mutation, worker restart, risk or ML changes.

128 final combined isolated tests passed (earlier focused follow-ups overlap), including Chromium owner/customer Demo/Real at desktop/tablet/mobile sizes and inline recovery-error feedback. [Implementation, verification, UI steps, commands and remaining categories](product_account_expiry_ui_20261116.md). Actual demo permission recovery/trial restoration remain explicit operator actions, not claimed complete by UI tests. No migration or new environment variables.

## November 15 - crypto provider portability (existing 8.4b-d/g, 8.8a,c)

NOWPayments remains selected; Cryptomus is a future candidate awaiting confirmation; Whop is deferred. Shared crypto checkout/settlement now uses provider adapters. Existing checkouts retain their provider/environment, external IDs are scoped by both, old receipts keep working after new-checkout routing changes, and cross-provider callbacks are rejected. Only NOWPayments is implemented. Optional new `WEB_CRYPTO_PROVIDER=nowpayments` is documented in `web/.env.example`; no actual `.env` change required.

Full isolated billing suite: 135 passed; final 7 focused provider/backfill tests passed (overlap). Django checks clean. Billing migration 0016 applied after a 104-table database backup. Trading processes, risk settings and ML unchanged; no external payment was sent. [Implementation, tests, commands and remaining categories](product_crypto_provider_portability_20261115.md). Local provider-separation code is complete; provider credentials/domain and external acceptance remain. Cryptomus implementation is not claimed complete.

Provider regression: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_payment_providers --keepdb`. Existing payment panel and CLI commands remain unchanged; full migration/acceptance instructions are in the guide above.

## November 14 — NOWPayments and local billing completion

Owner priority: **NOWPayments now; Whop/cards deferred**. Existing phases 8.3b–g / 8.4b–d,f,g / 8.5d–e / 8.2b–c / 8.8a,c. Implemented crypto checkout and independently verified callbacks, duplicate/timeout handling, daily billing catch-up, statement corrections, refund evidence, package changes/lifetime rejoining, billing scheduler and email controls, and explicit paid-account activation. Trading processes, risk settings and ML unchanged. See [implementation, screens, commands and configuration](product_nowpayments_billing_20261114.md).

Final isolated regression: **211 tests passed in 116.653 seconds**, including PostgreSQL concurrency and Chromium desktop/tablet/mobile flows. Django checks and migration consistency passed. Billing migrations 0011-0015 were applied after a database backup. The separate windowless Windows task `SignalDesk-Product-Billing` is installed/enabled and verified with LastTaskResult 0; no orders, payment transfers or emails were sent in actual acceptance. External NOWPayments testing is blocked by missing merchant keys and public HTTPS origin; Whop is deferred. This entry supersedes older billing “planning only” or “Whop first” statuses below, not historical test evidence.

New commands: `billing_tick`, `billing_worker`, and `product_billing_operations --owner platformowner --help`. Full examples and UI equivalents are in the guide above. No trading start command was executed.

## November 14 — billing screens and optional operator equivalents

Normal UI: `/packages/settings/` for owner trial/profit settings; `/users/` → **Billing & payments** → **Record payment**; `/billing/` for customer invoices and **Prepare payment invoice**; `/subscribe/` to choose a trial/package. Profit billing page → completed UTC day → **Calculate daily profit** → day detail. Receipt history → **Correct this receipt** voids only an unpaid partial receipt. No worker start/order is implied.

[Exact commands and screen guide](product_billing_core_20261114.md). CLI: `web/manage.py product_billing --owner platformowner` followed by `policy`, `publish-package`, `prepare-invoice`, `customer-rate`, `calculate-day`, `payment`, `void-partial-receipt`, or `cancel`; use `--help` for required arguments. Examples are not a batch to execute. Existing project start commands remain unchanged.

Tests: ` .\web\.venv\Scripts\python.exe web/scripts/test_product.py billing accounts.test_identity trading.tests portal.test_workspace operations.test_entry_access operations.test_runtime_controls operations.test_native_authorization --keepdb` uses isolated PostgreSQL and synthetic accounts. The implementation guide includes broader Chromium navigation and schema-check commands. No new .env settings or scheduled billing task installed.

## November 13 — billing requirements approved for planning, not implemented

[Trial, monthly, profit-sharing and manual-payment plan](product_billing_profit_sharing_plan.md). No new executable command or environment variable in this planning-only update. Future billing operations must be available through admin/customer screens; optional owner CLI equivalents will be documented when implemented. Existing run/trading commands are unchanged.

November 13 — [Real-account activation recovery repair](product_real_activation_recovery_20261113.md) documents isolated regression commands and the existing read-only reconciliation equivalent. Normal operation: refresh Accounts, then Activate trading only when intended; no new startup command or .env variable.

November 13 — [Verification feedback and controls repair](product_verification_feedback_20261113.md): isolated test commands for demo/real verification feedback and activation/recovery controls. Refresh the panel to load versioned assets; no new runtime command or environment variable.

November 12 — [Conditional-sizing verification](product_channel_sizing_check_20261112.md) records conditional-sizing tests and account-scoped read-only preview commands. The preview now includes actual balance/equity and current per-allocation lots; it is not a broker-order test. No new startup command or environment variable.

## Customer verification — Phase 8.1, November 12

Normal UI: owner **Customers → customer row → Send verification email / Resend verification email**. Last sent/failed timestamps and verified state are visible. Sending is asynchronous and never activates the user. The customer opens the email, confirms their password, then signs in and completes MFA.

Optional owner CLI from the project folder (CUSTOMER-UUID is the product customer's public ID):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_customer_verification --owner platformowner --customer CUSTOMER-UUID
.\web\.venv\Scripts\python.exe web/manage.py product_customer_verification --owner platformowner --customer CUSTOMER-UUID --send
.\web\.venv\Scripts\python.exe web/manage.py product_email_check
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts portal.test_customer_verification_browser portal.test_auth_design portal.test_mfa_recovery_browser billing
```

First command reads verification status. --send uses the same guarded service and cooldown as the owner button; it sends only the verification email. Email check sends no email. Tests use isolated PostgreSQL 55438 and in-memory email; they do not place trades. No new environment variables. Google App Password instructions already exist beside WEB_EMAIL_PASSWORD in web/.env.example. Changing web/.env requires a fresh web-server process; do not restart trading services for an email change.

## Conditional channel sizing — November 12

Normal use: **Accounts -> account -> Lot rules**, checkbox above the sizing fields, **? How this works**, confirmation then **Save rules**. Disable automation and wait for its worker to exit before changing lots. Reset defaults also disables the option. This turn did not restart the shared gateway/account workers: load the tested code before enabling it operationally. No new environment variables.

From the repository root in PowerShell:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_channel_sizing.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_context_entry.py -v
.\web\.venv\Scripts\python.exe web/scripts/test_product.py trading.test_account_lifecycle operations.test_credential_rollover portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete --keepdb
.\web\.venv\Scripts\python.exe web/scripts/check_channel_sizing_evidence.py
```

First two commands use fake brokers. Product tests use disposable PostgreSQL on 55438 and test Chromium. Evidence check reads already-running **demo** terminals only, never starts them, changes settings or sends orders; a hypothetical multiplier is not a trade. It may be scoped with `--account PRODUCT-ACCOUNT-UUID`.

Deployment migration (already applied locally):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate trading --noinput
```

Owner-only optional CLI equivalent; use the account UUID from its panel URL and the current revision returned by status. `channel-on` / `channel-off` preserve the existing equity rows; `reset-defaults` also resets those rows. Changes require stopped automation and explicit confirmation. These commands do not restart workers:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_lots status --owner platformowner --account ACCOUNT-UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_lots channel-on --owner platformowner --account ACCOUNT-UUID --revision CURRENT-REVISION --confirm
.\web\.venv\Scripts\python.exe web/manage.py product_account_lots channel-off --owner platformowner --account ACCOUNT-UUID --revision CURRENT-REVISION --confirm
.\web\.venv\Scripts\python.exe web/manage.py product_account_lots reset-defaults --owner platformowner --account ACCOUNT-UUID --revision CURRENT-REVISION --confirm
```

Current runtime reload / actual multiplied-order acceptance remains to be done. Existing startup/status commands below remain unchanged. No live-money orders were sent.

November 12 audit/capacity follow-through — [Full results and exact commands](product_audit_capacity_followthrough_20261112.md). Normal UI: Accounts → status / Signal history / Reports; Operations → Local resource measurements. Regressions: `.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_*audit.py'` (53 / OK), `.\venv\Scripts\python.exe -m unittest tests.test_p2_day_report` (11 / OK), `.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_resources operations.test_resource_observation` (21 / OK). Existing bounded measurement: `product_resource_observation observe --owner platformowner --seconds 300 --interval 15` through web/manage.py. No new startup command, env variable or service reload.

November 12 journal/sequence follow-through — [Results and exact regression commands](product_midnight_recovery_followthrough_20261112.md). Normal UI: Accounts → status / Signal history / Reports. No new operator setup or restart required. Product regression: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_auto_recovery operations.test_account_supervisor operations.test_terminal_activation operations.test_terminal_update_recovery` (71 / OK, isolated PostgreSQL 55438). Native regression: `.\venv\Scripts\python.exe -m unittest tests.test_p2_account_terminal_startup tests.test_p2_account_terminal_mode` (16 / OK, synthetic broker actions for demo/live modes). No new .env variables.

November 12 recovery verification — [Automatic terminal-loss results and exact regression commands](product_automatic_terminal_recovery_20261112.md). Normal UI remains Accounts → account status / Signal history, with Resume trading available when operator recovery is needed. All three actual tests recovered without pressing it. No new startup command or .env setting is needed. Regression: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_auto_recovery operations.test_account_supervisor operations.test_terminal_activation operations.test_terminal_update_recovery` (67 / OK). Start the isolated test database first if stopped using the existing documented `local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"` command; keep tests on 55438, never the product database.

November 12 operator update — [Recovery, coverage and tested commands](product_fleet_update_recovery_20261112.md). Normal UI: Accounts → account → status / Signal history; Resume trading starts reconciliation for an already-activated account. Operations → Local resource measurements discloses the bounded dispatch sample. Existing `product_terminal_resources dispatch --owner platformowner` remains read-only. `product_report_collect --account ACCOUNT_UUID --terminal-path TERMINAL_PATH --days 1` now automatically uses portable mode for that account's managed installation; no new operator flag or .env setting is required. Standalone internal `web/reporting/mt5_source.py` also accepts `--portable`; use the product collector for normal account-scoped imports. Do not delete ledgers, halts or update-recovery markers. Existing start/stop commands below remain applicable.

November 12, 01:05 Dhaka — **8.6c.3c / 8.6e–f / 8.8c: stale later-detail preview fixed, tested and loaded.** [Full results, commands and exact remaining work](product_normal_channel_20261112.md). 122 checks passed, including simulated real-account mode. Actual retained channel evidence: two OPEN groups per account (12 allocations total), six confirmed SL-to-entry updates; one customer margin rejection retained, one IC Markets stale-preview defect repaired. All three workers Listening after sequential reload; six positions/protection, risk/lot rules and native entry-attempt keys unchanged. 8.5e report refresh still leaves 21 older Exness rows/four pairs evidence-limited. 8.6g observation completed 60/60 samples with three terminals; no large-fleet capacity claim. No new .env variables or migrations; ML untouched. **Local left:** 8.8c natural follow-through, 2.1–2.2 historical evidence limits, 8.5e missing proof, 8.6g representative capacity. **Live server:** 8.7c–f / 8.8d–e. **Payment + email:** 8.4d/g / 8.3g after host/domain. Existing phases only; older dated notes below are historical.

November 12 — **Readable activity/recovery verification:** normal navigation is Accounts → Signal history; Activity / Activity & incidents → expand event → Open account. Resume trading remains on the account card. [Exact 96-test product command, 13-test terminal command, UI steps and actual reload evidence](product_activity_recovery_20261112.md). No new startup command, environment variable or migration. Existing commands remain valid.

November 12 — **Simple account recovery:** Accounts → Resume trading on the affected activated account. No terminal command is needed. Disabled accounts use Activate trading. Progress updates on the same card. Operator equivalent: `.\web\.venv\Scripts\python.exe web/manage.py product_account_automation resume --user USERNAME --account ACCOUNT_UUID --request-id REQUEST_UUID`. Reuse the UUID after an uncertain response. This can resume trading; it is not a read-only diagnostic. [Tests, steps and limitations](product_account_resume_20261112.md).

November 12 — **Startup recovery repaired.** [Panel navigation, four exact test commands and host-check semantics](product_startup_recovery_20261112.md). All three activated demo accounts recovered with explicit approval; no risk changes. Normal use: Accounts → account status/Signal history; Customers → View accounts for customer scope. No new environment variables.

November 11 — **Owner recovery UI:** use Trading controls → Check recovery → Check recovery — no orders → Back to trading controls. Progress and readable results now appear without a full reload. [Exact isolated regression command, results and limitations](product_recovery_ui_20261111.md). No new production commands or environment variables.

November 11, 02:56 Dhaka — **Historical audit and loaded management/reporting repairs.** [Findings, actual broker results, tests and remaining evidence limits](product_historical_audit_20261111.md). Reviewed 1,643 legacy messages/2,322 revisions on nine dates plus three-account publisher/delivery evidence. Missing entry proof no longer prevents authorized existing-position management. Actual owner demo test: 4 expected = 4 actual entries, zero duplicates; all closed (Exness +$0.15, IC -$0.10); unfavorable-price SL-to-entry correctly blocked without stopping subsequent closes. All three workers Listening, customer positions/protection preserved, risk/lot rules unchanged. 216 runtime regressions, 8 focused management checks, 11 audit checks, 190 reporting/lifecycle/browser checks and 32 follow-up checks passed (overlapping). 183 test-deal rows identified; 13 verified partial pairs corrected; 21 older unknown-origin rows and four older pairs remain evidence-limited. Fifteen-minute observation: 60/60 samples, three terminals, peak 301 MiB terminal RSS; no large-fleet capacity claim. Migration reporting.0010 applied; no new .env variables; ML untouched. Existing phases 2.1–2.2 / 8.5e / 8.6c,e,f,g / 8.8c; no new phases. Earlier snapshots below are historical.

November 11, 02:11:35 Dhaka — **8.6e–f / 8.8c actual network-outage acceptance verified.** [Results, limitations and commands](product_network_outage_20261111.md). Real per-terminal four-minute Windows Firewall blocks: Exness 242.3 seconds observed offline, original pending tickets retained after automatic recovery, subsequent pair and exact cancellations passed. Independent history across both attempts: 6 expected = 6 actual pending orders, zero duplicates/fills. IC Markets 242.2 seconds observed offline; installed worker recovered automatically without restart commands; read-only follow-up confirmed zero new attempts/deals and unchanged flat exposure. Initial test-monitor failures are documented; persistent IPC observation and stable post-recovery quote checks were repaired. 18 focused tests passed. All three workers Listening; customer positions/protection and process preserved; risk/lot rules and ML unchanged; all temporary firewall rules/tasks removed. No new environment variables or migrations. Historical audit and sustained capacity remain; no new phases.

Developer network tests and normal panel operations are documented in [the network acceptance report](product_network_outage_20261111.md#operator-commands). The tests require explicit demo scope and Windows administrator approval; there is no new everyday command.

November 11 — [IC Markets partial-reduction results and commands](product_icmarkets_partial_reduction_20261111.md#operator-use-and-test-commands). New developer-only acceptance: `web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --partial-reduction --acceptance-broker "IC Markets"`. Sends bounded demo trades; participating original worker must first be stopped/flat. Verify broker history, register closed-test evidence and reconcile before restoring normal execution. Daily controls remain Accounts → status / Signal history / Reports. No new environment variables.

November 11 funded follow-up — **8.6e–f / 8.8c pending-response acceptance completed on both brokers.** IC Markets equity USD 238.25; unchanged tiers selected 0.02 per allocation. Actual four pending placements with hidden replies, worker restart retaining original tickets, wrong/old-target cancellation isolation and final cancellation passed. Independent history: 4 expected = 4 actual, zero duplicates/fills, USD 0 test P/L. Both Exness workers continued unchanged. [Detailed results and existing commands](product_pending_response_recovery_20261111.md#ic-markets-funded-follow-up--november-11-2026). No risk, ML, environment or runtime-code changes. Earlier funding-blocked entries below are historical.

November 11 — [pending response recovery commands and results](product_pending_response_recovery_20261111.md#panel-use-and-equivalent-commands). Normal use: Accounts → status / Signal history / Reports. Developer-only acceptance adds `--lost-pending-responses`, optionally `--acceptance-broker Exness` or `--acceptance-broker "IC Markets"`; enrolled source accounts must be stopped/flat. This sends demo pending orders, never changes risk settings. IC Markets actual acceptance is waiting for sufficient demo equity. No new environment variables.

November 11, 00:08:57 Dhaka — **8.6e–f / 8.8c**: [lost-response and extended-outage results](product_lost_response_recovery_20261110.md). Repaired exact-history recovery when a market entry fills but its native reply is lost. Actual demo tests withheld entry, SL/TP and close replies on both brokers; broker-history audit proved 8 Exness and 6 IC Markets entries, all closed, zero duplicates. Test net USD -28.34. Separate 180-second native-read outages recovered both workers without peer interruption or orders. These are injected bridge outages, not physical internet outages. All three regular workers restored to Listening; two genuine customer positions/protection preserved. Risk/lot policy unchanged; ML untouched; no new environment variables or migrations. Actual network outage, pending-placement uncertainty, historical audit and sustained capacity remain as detailed in the report. Earlier status snapshots below are historical.

Normal use: Accounts → status / Signal history / Reports. [Regression and opt-in demo-test commands](product_lost_response_recovery_20261110.md#commands-and-use). No new daily command.

Final check November 10, 23:44:31 Dhaka: all three demo workers are Listening for signals with the tested fixes loaded; publisher alive. Broker check at 23:43 showed all accounts flat with zero pending orders. Risk-policy hashes and per-account lot overrides/revisions match the pre-test snapshot. Entry-attempt counts stayed 24 Exness, 16 IC Markets, 32 customer: no duplicate entries. No new environment variables or migrations. ML unchanged.

November 10, late continuation — existing **8.6e-f / 8.8c / 8.5e**: [partial manual reductions and actual broker results](product_partial_manual_reduction_20261110.md). Verified closing history now proves the remaining volume without rewriting the original request; subsequent management, retries, conditional closes and reservations use that remainder. Actual Exness demo 0.03 -> 0.02 passed, restart did not duplicate the entry, then natural TP1 completion exposed and verified a second repair: multiple closing deals now preserve the final broker-TP trigger. TP2 SL moved automatically to exact entry 4017.748; TP remained 4000. Intentional manual-test realized net USD -0.01. 14 focused scenarios, 141+113+62 broader regression executions, 23 reporting tests and 3 sizing predicates passed (overlapping suites). IC Markets positions at 0.01 cannot be partially reduced while retaining a broker-sized remainder; unchanged lot rules were not increased for testing. Risk/lot settings and ML unchanged; no new environment variables. Earlier runtime snapshots below are historical.

Operator/developer commands for the bounded demo-only reduction test and isolated regression suites are in the linked report. Normal use stays in Accounts -> status / Signal history / Reports; no new daily command.

November 10, 22:24 Dhaka — existing 8.6e–f / 8.8c: [broker disconnect and SL-to-entry acceptance](product_broker_disconnect_entry_stop_20261110.md). Repaired persistent terminal/account-info recovery; exact identity still required, unknown execution effects still blocked. Actual Exness and IC Markets terminal disconnect/automatic reconnect passed without duplicate orders or peer interruption. Resting-order worker recovery passed. Follow-up SELL pair proved TP1 close, SL exactly at entry (IC 4027.10; Exness 4026.898), then TP2 close. 222 automated tests passed. All three original workers restored to Listening for signals; publisher alive; risk hashes and lot overrides/revisions unchanged. Demo functional-test net -26.59 USD. No new environment variables or migrations. ML untouched. Longer actual internet/broker-server outage and uncertain native-response acceptance, partial manual reductions, historical audits and sustained capacity remain. Earlier runtime observations below are historical.

Normal controls: [Accounts](http://127.0.0.1:8000/accounts/) → each account's status, Signal history and Reports. Customer accounts use the explicit customer/fleet view. [Exact regression and opt-in demo-test commands](product_broker_disconnect_entry_stop_20261110.md#panel-and-operator-reference) include `--terminal-recovery --setup-only` (no order instructions) and `--entry-stop-only --entry-stop-side SELL` (one bounded demo pair per broker). These are developer acceptance tools, not startup commands; source workers must be stopped/flat and verified test evidence reconciled before restoration.

Final November 10 check, 18:02:13 Dhaka: the tested fix is loaded into a new managed host; all three original workers are Listening for signals, publisher alive, all accounts flat. Saved risk hashes and lot overrides/revisions are unchanged.

November 10 continuation: [extended outage repair and test results](product_extended_recovery_20261110.md). The three-minute isolated gateway test reproduced a restart-budget defect, then passed on both Exness and IC Markets after repair. Known gateway outages now wait 60 seconds between read-only recovery attempts without consuming the crash budget; uncertain broker effects still block. No test orders were sent. Risk/lot rules and ML unchanged; no new environment variables.

Normal controls remain in [Accounts](http://127.0.0.1:8000/accounts/). [No-order recovery tests and commands](product_extended_recovery_20261110.md#panel-use-and-optional-operator-commands) include the explicit `--setup-only --gateway-outage-seconds 180` acceptance mode. This is not a normal startup command; stop only the participating flat source workers first, then reconcile and restore afterward. Customer processes are separate from the isolated test.

November 10, 16:26:42 Dhaka: [manual trading, cashflow and natural-fill recovery](product_cashflow_natural_acceptance_20261110.md). All three account workers are Listening for signals with the tested cashflow fix loaded; final broker checks found no open positions or pending orders. Risk/lot settings unchanged. Actual natural fills and 30-second isolated gateway recovery passed on both brokers; favorable-price SL-to-entry remains unproven. No new environment variables. Earlier runtime observations below are historical.

Normal operation remains through [Accounts](http://127.0.0.1:8000/accounts/): status, Signal history, Reports and existing activation controls. [Regression and opt-in demo acceptance commands](product_cashflow_natural_acceptance_20261110.md#optional-operator-verification-commands) are documented separately; the natural-fill script sends demo orders and is not a startup command. It requires the participating owner workers stopped and accounts flat, with verified test evidence import and read-only reconciliation before restoring original workers.

November 10, 15:44 Dhaka: [ordinal targeting and actual pending replacement](product_ordinal_replacement_20261110.md). All three workers are Listening for signals with tested code loaded. Exness and IC Markets pending replacement, old-reference isolation and final cancellation passed; no filled trades or realized P&L in this test. Risk/lot settings and ML unchanged. No new environment variables.

November 10, 15:08 Dhaka: [actual broker results and recovered workers](product_recovery_pending_acceptance_20261110.md). Both Exness halts were reconciled; all three workers are Listening for signals with tested code loaded. Both brokers passed pending placement/cancellation, independent worker recovery and subsequent market-pair TP1/TP2 closes. Break-even was not demonstrated in that run. All accounts were flat; risk/lot rules unchanged. No new environment variables. Earlier dated runtime observations below are historical.

## November 10 — pending/targeting and recovery verification

Use the panel for normal operation. [Exact test commands and account-scoped recovery equivalents](product_pending_target_recovery_20261110.md#panel-operation-and-optional-commands). Existing saved halts require a passed reconciliation before a separate Start; restarting alone does not clear them. The tested code has not been loaded into existing workers. No new environment variables.

## November 10 — loaded recovery and reporting corrections

[Current panel steps, reporting-only commands, migration and exact test commands](product_reload_reporting_20261110.md#tests-and-normal-use). All three workers reloaded and listening; do not restart merely to view corrected reports. Reporting migrations0008/0009 are applied locally. Tests: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting portal.test_outcomes_browser --keepdb`. The existing account-scoped `product_report_collect` inherits the approved broker clock; no new .env values. [Normal project start reference](product_project_start_commands.md).

November 10 / pending recovery continuation: [exact regression, opt-in demo sequence, evidence and limitations](product_pending_acceptance_20261110.md). Normal operation remains Accounts / Signal history / Operations. New operator-only demo acceptance: `.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe' --pending-sequence`. This can place demo orders; requires selected source accounts flat and source workers stopped. Do not run against the currently active accounts. It verifies pending placement/cancel/recovery and attempts break-even only with a favorable fresh quote; inspect NOT_CONFIRMED outcomes separately. Not a normal start command. No new .env variables/migrations. Current workers were left running; native cancellation fix requires the next coordinated reload.

November 10 / 8.6c.3c, 8.6e–f, 8.8c: [shared trading-fix verification, exact test/migration commands and broker results](product_integration_fixes_20261110.md). Normal controls remain **Accounts → Activate automation / View connection / Signal history** and **Operations**. All three workers were restored after the explicitly approved reload; no user restart is needed. New `--full-sequence` acceptance flag is order-enabled demo testing, not a normal start command. It requires flat selected owner accounts with their workers stopped and uses an isolated gateway/database. Never run that acceptance command alongside those same accounts’ active workers.

Operator schema update on another deployment: `.\web\.venv\Scripts\python.exe web/manage.py migrate worker_gateway --noinput` before starting upgraded services (already applied here). No new environment variables. Tests and scoped exact-run cleanup/evidence commands are documented in the linked record; normal customer operations require no commands.

November 10 / existing Phase 8.6g: **Operations -> Local resource measurements -> Start observation** now records bounded CPU/RAM windows with progress, coverage, gaps and stop controls, without trading actions. [Panel steps, equivalent commands and test results](product_resource_observation_20261110.md). No new environment variables.

Optional bounded operator equivalent: `.\web\.venv\Scripts\python.exe web/manage.py product_resource_observation observe --owner platformowner --seconds 300 --interval 15`. Use `status` or `stop` with `--owner platformowner --run RUN_UUID`; Ctrl+C stops this observation only. Focused tests and additive migration command are in the linked guide.

November 9–10 / 8.5e: normal report navigation is **Trades & reports → TP1 / TP2 outcomes / Signal outcomes**; viewing, filtering and CSV exports require no trading command. [Outcome report guide](product_execution_outcomes_20261109.md). Optional operator schema check: `.\web\.venv\Scripts\python.exe web/manage.py migrate reporting` (already applied locally). Isolated regression: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting portal trading`; focused: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting.test_outcomes portal.test_outcomes_browser`. Run sequentially. Existing product_report_attribute now also rebuilds projections from the account-bound ledger. No new env variables or trading command changes.

November 9 continuation: [MFA recovery, test commands and results](product_local_repairs_20261109.md). Normal flow is Profile → Security and backup codes; lost device → email/password → Use a backup code → replacement enrollment. Optional console generation: `.\web\.venv\Scripts\python.exe web/manage.py product_mfa_codes --username platformowner` (private prompts). Isolated full product tests: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py`. Run product test commands sequentially. Existing trading commands and risk settings unchanged; no new env variables.

November 9 workspace repairs: Accounts shows personal accounts; Customers → View accounts selects customer reports/CSV. Maintenance Add user now requires email. Current plan, screen steps and full test command: [product_broker_onboarding_20261109.md](product_broker_onboarding_20261109.md). No trading command changes or new environment variables.

Broker-name onboarding commands (November 9): see [product_broker_onboarding_20261109.md](product_broker_onboarding_20261109.md). Normal setup is Accounts → Add / manage brokers (admin only), then Add account with broker selection and user-entered server/login/password. product_brokers now accepts broker names only, not --server/--environment. No new .env variables.

November 9 audit commands and results: [product_full_audit_20261109.md](product_full_audit_20261109.md#7-reproducible-test-commands). Run the isolated product suite with `.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests`. It uses test PostgreSQL55438; never point it at the operational database. This audit did not change any start/stop/restart command and did not operate trading.

Product sign-in: email + password at `/login/` or `/admin/`, then separate MFA
verification for both customers and owners. First-use setup is in the browser.
UI and verification tests: [product_signin_design.md](product_signin_design.md).
Internal owner CLI arguments remain `platformowner`; account passwords are unchanged.
Email-login verification and instructions: [product_email_login.md](product_email_login.md).

Current product8.6f/8.6g commands: [closure-only workers and recovery](product_emergency_recovery.md),
[resource screen and CLI](product_terminal_resources.md). Website:
`.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000`.
Read-only samples: `product_terminal_resources sample --owner platformowner --request-id REQUEST_UUID`;
history: `product_terminal_resources status --owner platformowner` (via web/manage.py).
`product_account_runtime close_only` can close manual+bot demo exposure under an
existing owner Close all request; it is not a status check or ordinary trading start.
No new environment variables or scheduler. Older demo/ML commands below unchanged.

Product8.6e/8.6f commands: [Owner Close all](product_close_all.md) and
[bounded gateway-loss recovery](product_automatic_recovery.md). Read-only status:
`.\web\.venv\Scripts\python.exe web/manage.py product_close_all status --owner platformowner`.
Closure request and supervisor commands can act on approved demo accounts; do not
use them as status checks. Legacy demo commands and ML instructions are unchanged.

Customer provenance after capture import: `.\web\.venv\Scripts\python.exe web/manage.py product_report_attribute --product-account --owner platformowner --account ACCOUNT_UUID --file "PRIVATE_BROKER_CAPTURE.json"`. Current phase checklist: [product_remaining_work.md](product_remaining_work.md).

Product-only November4 addition: [Account configuration and read-only recovery commands](product_account_configuration.md). Includes stage/prepare/approve/export/reconcile/revoke; no ML commands changed.

# Project command reference

Planned owner approval and manual or automatic placement commands will share the authorization and allocation service specified in [FIX-2.5–2.6](windows_fleet_fix_register.md#free-trial-requests-and-owner-approval).

For the December 10–11 retrospective, compare channel history, worker acknowledgements and broker stop levels using the evidence sources in the audit. [Signal audit](signal_audit_20261210_11.md)

## November 4 product account workers and controls

Current website, owner status/start/stop/restart, host supervisor and collector
commands: [product_account_runtime.md](product_account_runtime.md).
The website alone: `.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000`.
Owner status: `.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID`.
Runtime intent commands may be consumed by a configured execution supervisor;
they are distinct from read-only observer controls. No supervisor/trading process
was started here. The new guide labels prerequisites and effects of each command.

<!-- live-message-transport-20261103-start -->
## November 3 continuation — authenticated live receipt transport

Continued Local PC8.6c.3b after db68688: separate PostgreSQL live receipt/routes/
claims/acknowledgements, immutable channel binding, route audit, scoped HMAC/TLS
publisher/consumer endpoints, account MessageClient and processing bridge to
AccountSession. Imports/replay queues cannot become live orders. Receipt times
are preserved; a lost processing acknowledgement cannot duplicate a native send.
Owner submission-recovery screen exposes queue counts with matching read-only
product_live_signals status command. Collector registration creates no key/process.

Tests:421 full product tests passed291.290s;45 root account component tests passed
41.294s. Final41 focused security/concurrency/fan-out/browser tests passed33.320s.
63-table website backup restored and verified. Additive operations0011/0012 and
worker_gateway0002 migrations applied to product5432. Actual checks: both live
transport/native grant flags False;0 live routes,0 receipts,0 execution approvals.
No installed MT5/Telegram connection, demo restart, risk setting change, real orders,
actual .env edit, SMTP send or ML work. Only web/.env.example adds a disabled flag.

Details, file purposes, test/run instructions and expected failure meanings:
[product_live_message_transport.md](product_live_message_transport.md).
Next Local PC8.6c.3b/8.4f: real collector/worker launcher wiring and explicit policy
activation;8.6d.2/e/f actual lifecycle/close-all/recovery controls;8.5e attribution;
8.6c.3c/8.8c real multi-account acceptance;8.6g measured terminal capacity.
The300-account synthetic fan-out check is not measured MT5 host capacity.
Live server8.7c–f/8.8d–e awaits hosting/domain. Payment + email8.4d/g Whop/crypto
await setup;8.1/8.7 email delivery remains unverified. MetaApi/Android deferred;
ML separate. Later MFA/managed-terminal acceptance does not block next coding.
<!-- live-message-transport-20261103-end -->

<!-- account-controller-20261103-start -->
## November 3 continuation — account controller and exclusive session

Local PC8.6c.3b: AccountController now reuses the Telegram OPEN/EXTRA/details/close/
SL/TP workflow with AccountNativeBroker and fresh product grants. Added approved
AccountFeatures digest binding and AccountSession account/terminal OS locks, private
paths and serialized receipts. Legacy owner settings/risk formulas remain unchanged.
Fixed legacy-consent and missing preview-context integration failures found by tests.
No product live feed/launcher or activation was enabled; no installed MT5, demo
controller, risk settings, broker orders, actual .env or ML work was touched.

Tests:236 selected trading regressions passed136.849s; expanded14 controller tests
passed22.331s;45 product authorization/gateway/browser tests passed25.590s.
Final40 component tests passed23.861s. Suites overlap. Tests use injected broker effects;
existing product5432 data was not changed. No claim of real-broker acceptance.

Implementation, files, exact test/run commands, expected errors and remaining work:
[product_account_controller.md](product_account_controller.md).
Next Local PC8.6c.3b/8.4f: authenticated live receipts/fan-out, worker launch and
explicit policy activation; then8.6d.2/e/f actual lifecycle/close-all/recovery,
8.5e attribution,8.6c.3c/8.8c real acceptance and8.6g measured capacity.
Live server8.7c–f/8.8d–e awaits hosting/domain. Payment + email8.4d/g Whop/crypto
await setup;8.1/8.7 mail delivery remains unverified. MFA/new managed-terminal
acceptance is still needed later, but does not block the next coding step.
Do not stop merely to request another implementation instruction.
<!-- account-controller-20261103-end -->

<!-- account-adapter-20261103-start -->
## November 3 continuation — account adapter, send authorization and HMAC transport

Local PC8.6c.3b/8.4f: implemented the Exness/ICMarkets AccountNativeBroker with
private account ledgers, terminal/fingerprint/policy binding, fresh request-bound
grants and operation serialization. Product bootstrap accepts verified balances;
legacy owner-demo $100 bootstrap, saved settings/digests and risk formulas remain.
Native injected tests cover entry pairs, pending cancel/restart, TP1 close → entry
SL → TP2 update/close, lost acknowledgements, partial/rejected/unprotected fills,
account isolation and revocation between allocations. No MT5 initialized or orders.

Continued into shared entry/management prerequisites, explicit durable approval
bindings and grant/denial audit, owner status screen/CLI, and a separately disabled
HMAC/TLS native-grant endpoint plus root-venv GrantClient. Credentials bind worker
and account; no caller-selected identity/clock, reused nonce, wrong scope or stale
lease can authorize. Native TLS required even locally; no automatic grant retry.
Subscription expiry blocks entries without itself preventing owned-trade protection.
No real approval/keys were created. Actual DB counts:0 approvals,0 grant events.

Tests:180 trading regression tests passed102.082s; final15 adapter tests passed
4.603s including wrong-target management;4 grant-client tests passed0.010s.
Final409 product tests passed248.287s, followed by46 focused grant, prerequisite
and browser tests passed25.691s after preserving sanitized denial reasons.
Counts overlap and must not be summed. Browser390/768/1440px included.
A pre-existing test blanket-rejecting valid fresh edits was corrected to match
existing delivery chronology; runtime edit behavior was not changed.
61-table product backup and disposable restore passed; migration0010 applied to
product5432. Schema/system checks passed. Test DB55438 restarted after PC shutdown;
no trading process/task, root .env, risk configuration, Telegram session or ML
changed. web/.env.example adds only disabled WEB_NATIVE_GRANTS_ENABLED=0.

Guide:docs/product_account_adapter.md. Next remains account worker/coordinator
wiring: live arrival → interpretation → exact policy approval → native intent →
fill/management mapping, followed by8.6d.2/e lifecycle/close-all controls and
8.6c.3c/8.8c real multi-account acceptance. The private authorization transport is
implemented/tested but not connected to a running customer execution worker.
Do not label8.6c.3b or full8.4f complete. MFA phone enrollment, fresh managed
terminal login and Gmail delivery remain external local acceptance; hosting/
payments remain deferred. These dependencies do not block further local coding.
<!-- account-adapter-20261103-end -->


<!-- submission-recovery-20261103-start -->
## November 3 continuation — per-allocation submission recovery foundation

Continued Local PC8.6c.3b after committing the interpreter as377dbfe. Added
account/source/allocation-scoped rehearsal intents, request and semantic-effect
deduplication, exact-ticket management references, atomic attempts, worker/epoch
fencing, bounded definitive-no-send retries, expiry without account blockage,
unknown-outcome preservation and exact-evidence simulated reconciliation.
One account's uncertainty does not block another account. Root read-only screen
and product_order_intents status CLI expose transition history. Actual broker
execution remains deliberately disconnected and fails closed in this contract;
rehearsal records do not certify fills or change customer P/L.
Validation: full390 product tests passed in276.101s; final21 focused tests
passed in12.848s after semantic-effect and partial-pair recovery hardening.
Includes PostgreSQL concurrency and Chromium390/768/1440px.59-table backup and
disposable restore passed; additive migration0009 applied to product5432.
No real intent records, signals, routes, orders or credentials were created.
No risk, legacy demo controller, Telegram session, native MT5 or ML changed.
Code: web/operations/order_intents.py, models.py, migration0009,
management/commands/product_order_intents.py, test_order_intents.py, portal
order_intents view/template/route and browser test.
Guide: docs/product_submission_recovery.md. Still left: actual account execution
adapter/policy/approval/ticket binding,8.4f send-time checks,8.6d.2/e controls and
real8.6c.3c/8.8c acceptance. These code/integration items remain distinct from
external MFA-phone, fresh-login, SMTP, hosting and payment acceptance blockers.
<!-- submission-recovery-20261103-end -->


<!-- interpretation-20261103-start -->
## November 3 — account interpretation and email readiness

Implemented the language-context subset of Local PC 8.6c.3b: account/stream
checkpoints and results commit atomically, reuse the existing interpreter in a
bounded broker-free root-venv subprocess, preserve reply/revision evidence,
fence competing workers, back off failures, and process waiting accounts fairly.
Owner screen/CLI support binding, step, tick, status and retry. No Telegram
session, execution adapter, filled-ticket binding or order sending is attached.
Import receipt time is not original Telegram receipt time; historical links are
review proposals. 8.6c.3b overall remains incomplete, not trading-ready.

Earlier prerequisites checked rather than skipped: actual platformowner MFA is
NOT_ENROLLED; real fresh managed-terminal login acceptance has no prepared
credential enrollment. New root_mfa --status exposes no secret. Email config has
a 16-character password with no formatting spaces, but SMTP authentication
connection closes (SMTPServerDisconnected). Zero emails sent. Added owner SMTP
check page/CLI and Gmail App Password instructions in web/.env.example.
No root .env, IC/Exness presets, risk settings, demo controller or ML touched.

Validation: 382 full product tests passed in 257.940s; final focused18 passed in
5.301s. Real Chromium navigation passed390/768/1440px after fixing email-page
overflow. SMTP greeting/TLS/secure EHLO passed250/220/250; environment-file
password matches loaded settings, but authentication still disconnects. Zero
emails/orders.55-table backup and temporary restore passed; additive operations
0007/0008 applied on product5432. No real routes/messages were seeded.
Details: docs/product_account_interpretation.md.
Next: the execution side of 8.6c.3b, then real per-send8.4f, trading controls and
multi-account demo acceptance; see categorized Local PC/Live server/Payment +
email checklist there. Do not treat an interpreted idea as a broker fill.
<!-- interpretation-20261103-end -->


<!-- signal-inbox-20261103-start -->
## November3 message inbox continuation

New bounded manage.py command: product_signal_inbox route/import/replay/status.
Owner screen: /controllers/message-inbox/. Exact commands and replay JSON schema
in product_message_inbox.md. No Telegram connection, broker send or new background
task. Route disable affects future replay delivery only. Test via
web/scripts/test_product.py operations.test_signal_inbox plus the matching
portal browser journey. New migration0006 applied after50-table backup/restore.
<!-- signal-inbox-20261103-end -->

<!-- enrollment-20261103-start -->
## November3 product continuation commands

See product_secure_enrollment.md and product_multi_account_reporting.md for
screen/CLI usage. New manage.py commands: product_enrollment enroll/status/connect,
product_onboarding tick/run, product_entry_access, product_fleet_reports tick/run/status.
product_reporting_task.ps1 Install now supports -HostName local-pc for all bound
accounts. Existing task is fleet mode, windowless, last result0. No trading commands
were run. Full test: .\web\.venv\Scripts\python.exe web/scripts/test_product.py (351passed).
Hidden launcher: .\web\.venv\Scripts\python.exe web/scripts/test_product_task_hidden.py (4passed).
<!-- enrollment-20261103-end -->

<!-- terminal-preparation-20261103-start -->
November3 Phase8.4e.1: owner screen `/controllers/provisioning/` and matching
`product_provision template/prepare/tick/status` commands. Exact commands, expected
outputs and tests: [product_terminal_preparation.md](product_terminal_preparation.md).
Copies only a pinned executable, reserves a disabled slot; no login, trading,
new scheduled task or risk-setting changes. Existing website and observer
commands remain in product_platform_commands.md and windows_mt5_fleet_commands.md.
<!-- terminal-preparation-20261103-end -->

November3 real two-demo observation verified. Replacement-terminal command:
`.\web\.venv\Scripts\python.exe web/manage.py product_fleet_relocate --owner platformowner --account ACCOUNT_UUID --terminal-path "NEW_TERMINAL64_PATH"`.
Same operation is on the owner account operations screen. It verifies identity
before rebinding; no orders or login changes. Current installed paths/status are
in windows_mt5_fleet_commands.md; legacy demo guide now uses the verified new
Exness executable path. Tests: test_product.py operations.test_controls
operations.test_fleet plus the two owner browser journeys (42 passed).


November3 owner screen/CLI parity: see
[product_account_operations.md](product_account_operations.md) for all commands
and their meanings. In the owner Controllers page choose Status, controls & server
commands. `product_account_control status --owner platformowner --account UUID`
reads account observation; start/stop/resume/restart/recheck act only on its
observer. Prefix with `.\web\.venv\Scripts\python.exe web/manage.py` from repo root.
Trading controls are not connected yet. Tests:
`.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_controls operations.test_fleet reporting.test_collection`.


November 2 windowless launcher update: existing product tasks now use pythonw.
No reinstall is needed on this PC. Inspect each with
`Get-ScheduledTaskInfo -TaskName 'TradeAI-ReadOnly-Fleet-local-pc'` or
`Get-ScheduledTaskInfo -TaskName 'TradeAI-Product-Reporting'`.
Run launcher tests from the VS Code repository terminal using the product Python:
`.\web\.venv\Scripts\python.exe -m unittest discover -s web/scripts -p test_product_task_hidden.py`.
Success is three passing tests. Task result 0 indicates successful command exit;
reporting result 1 currently requires separate configuration diagnosis.
New UTF-8 logs are in `data/product_platform/*-hidden.log`.


## November 2 — console-flash diagnostic status checks

In a VS Code PowerShell terminal at the repository root (no Python interpreter
or environment activation needed), inspect the existing tasks without running
their collectors:

```powershell
.\web\scripts\product_reporting_task.ps1 -Action Status
.\web\scripts\product_fleet_task.ps1 -Action Status -HostName local-pc
```

These show state, previous result and next scheduled run. LastTaskResult 0
indicates successful process exit, not fresh broker data; 1 indicates failure.
If Windows denies access, inspect the same tasks in Task Scheduler. At 21:22–21:24
Dhaka on November 2, both minute-based PowerShell launchers correlated with new
Windows console processes; reporting result was 1 and fleet result was 0.
Read-only task metadata/process inspection was performed; these wrapper commands
were not run in this investigation. No task was disabled or reconfigured.

<!-- product-reporting-final-20261102-start -->
Product reporting now runs in its own Windows task; see docs/product_platform_commands.md for status/disable/re-enable, bounded ticks, attribution, audit and isolated tests. Demo start/status/stop/resume instructions rewritten clearly in docs/p2_project_start_commands.md with exact venv Python (no activation). Controller remains stopped, last verified READY_TO_START after no-order resume. No risk settings or ML changes.
<!-- product-reporting-final-20261102-end -->

<!-- whop-plan-20261102-start -->
Whop is the preferred planned payment provider; merchant approval and integration are pending. No Whop commands or environment variables are implemented yet. Existing website/test commands remain in docs/product_platform_commands.md. See docs/product_whop_payment_plan.md for subphases and testing. No restart or configuration edit is needed for this plan change.
<!-- whop-plan-20261102-end -->

<!-- product-controller-reports-20261102-start -->
New one-shot product command (repository root): `.\web\.venv\Scripts\python.exe web/manage.py product_controller_collect --owner platformowner`. Imports saved local controller evidence without MT5 or controller calls. View http://localhost:8000/controllers/ or /incidents/ as owner. Full start/stop/test commands and failures: docs/product_platform_commands.md. Actual import/replay/source-preservation evidence: docs/product_controller_reporting_20261102.md.
Final product regression: 239 tests passed in 164.608 seconds, including 14 browser journeys.
<!-- product-controller-reports-20261102-end -->

<!-- product-broker-reports-20261102-start -->
New product-only reporting commands: `web/manage.py product_report_collect` captures then imports; `product_report_import` replays a saved private JSON; standalone `venv/Scripts/python.exe web/reporting/mt5_source.py` captures without Django. Exact owner/account paths and examples in docs/product_platform_commands.md. One-shot read-only, no controller/order actions; same capture is idempotent. Full test helper remains web/scripts/test_product.py (222passed). Owner login exists; root_mfa enrollment is performed privately by owner.
<!-- product-broker-reports-20261102-end -->


<!-- native-android-roadmap-20261102-start -->
Native Android direction supersedes Capacitor/npm native-sync commands. No Android project or run command exists yet. Website command remains web/manage.py runserver via web/.venv (localhost8000); current runbook docs/product_platform_commands.md. Phase/status detail is docs/p2_product_platform_plan.md section10. No commands executed against trading in this planning update.
<!-- native-android-roadmap-20261102-end -->


<!-- product-django-final-20261102-start -->
## Django product commands — 2026-11-02

Use docs/product_platform_commands.md as the current website runbook; old React/Vite commands are retired. From repository root: `.\web\.venv\Scripts\python.exe web/manage.py runserver` then http://localhost:8000/. Ctrl+C stops only this website; same command restarts it. PostgreSQL website port5432. Tests: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py` against isolated55438 test cluster (start/stop details in runbook);196passed. HMAC FastAPI is optional/disabled/simulated-only, setup in docs/product_worker_security.md. Do not use these commands to control demo trading.
<!-- product-django-final-20261102-end -->


<!-- django-pages-20261101-start -->
Django customer/owner template migration passed43 tests, including11 browser journeys with no Vite server. All previous real product workflows are available: accounts, reports/CSV, trials/extensions, manual Binance/USDT receipts, MFA/recovery and incident/command history. Deleted tracked React source and obsolete Vite-only tests after parity. Application PostgreSQL5432 schema check passed; settings untouched. Next: HMAC private FastAPI contract, cumulative acceptance and new command guide. Trading/risk/ML untouched. Files: web/portal/forms.py, views.py, templates and test_workspace.py/test_browser.py. Run website with web/manage.py runserver; no npm.
<!-- django-pages-20261101-end -->

<!-- django-migration-20261101-start -->
Django-template replacement is authorized. Phase8.2a homepage, published pricing, navigation and identity forms are implemented; five isolated PostgreSQL/unit/browser checks passed, including390/768/1440 widths. Phone screenshot inspected. Existing React remains temporarily until all screens have parity. User configuration5432 is preserved; test_product.py uses isolated55438/test_product_templates without editing web/.env. Next: customer and owner template screens, then internal HMAC interface. No trading/risk/ML changes.
Commands: product database start as documented, then `.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8018 --noreload`; homepage at http://localhost:8018/. Test: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_home`. New files: web/portal views/urls/templates/static/test_home.py and web/scripts/test_product.py. Schema/data unchanged.
<!-- django-migration-20261101-end -->

<!-- product-payments-20261101-start -->
## Manual Binance Pay / USDT checkpoint (November 1)

Phase 8.4 now includes owner-verified Binance Pay and USDT wallet payments: immutable receiving routes and expiring quotes, customer reference claims, root receipt review, atomic invoice settlement and duplicate-receipt protection. Native USDT packages are supported; old USD terms stay unchanged and require an explicit USDT quote. TEC20 is interpreted as TRC20. Six network presets are available, but none is activated without owner-confirmed receiving details.

The local checkpoint includes 167 tests (150 backend/integration and 17 browser journeys), five frontend tests, production build and Android asset sync. Final rerun details are in docs/product_platform_acceptance_20261101.md. A fresh isolated backup/restore matched 31 tables and 31 migrations. Phone customer/owner payment screenshots were inspected after fixing a long selector overflow. Synthetic tests are not real Binance payment or wallet-scan acceptance.

See docs/product_manual_payments.md for setup, review and limitations; docs/product_platform_commands.md for start/stop/test commands. No real routes/payments, automatic chain verification, provider credentials or production deployment were configured. Broker worker enforcement remains disconnected. Demo trading, risk settings and ML were untouched. Next: owner receiving-details/QR/receipt acceptance, SMTP delivery and production worker/deployment integration; automated card/provider integration is deferred to the later business setup.

Payment regression: `.\web\.venv\Scripts\python.exe web/manage.py test billing.test_payments tests.test_browser_workspace.WorkspaceBrowserTests.test_manual_usdt_invoice_quote_reference_and_owner_receipt_review --noinput`. Expect 20 tests and OK. Start isolated product PostgreSQL first; do not use the trading environment.
<!-- product-payments-20261101-end -->

<!-- product-final-20261101-start -->
## Final Phase 8 local checkpoint (November 1)

Final local product checkpoint: 147 tests passed in 198.762 seconds (131 backend/integration + 16 Chromium journeys); five frontend tests, build, dependency checks and Capacitor asset sync passed. Fresh backup/restore matched 28 tables and 29 migrations. Renewal command completed with zero due records/payments/orders. Fixed admin referrer/CSRF regression found by full browser coverage, then reran all tests. Full Phase 8 release remains incomplete: real payment, mail, broker workers, hosting/alerts and native acceptance are open. Demo trading, risk settings and ML were untouched.

Current phase statuses/results: docs/product_platform_acceptance_20261101.md and docs/p2_product_platform_plan.md. All product start/stop/owner/MFA/test/backup/renewal commands: docs/product_platform_commands.md. Product code lives only under web/ and frontend/; web/config/settings.py preserves Django admin CSRF-compatible same-origin referrers, while the frontend suppresses token-page referrers. Next dependent implementation: verified payment adapter after merchant country/currency/provider selection; mail and hosting setup remain external gates. No actual owner was enrolled, no email sent, and no paid resource or broker connection was activated.
Product web/frontend servers and its isolated PostgreSQL cluster are left stopped after tests. Use product_platform_commands.md to start them; this does not concern the demo controller.
<!-- product-final-20261101-end -->


<!-- product-renewals-20261101-start -->
## Product renewal maintenance (November 1)

Added bounded, repeatable billing_tick renewal processing, with subscription locks and payment-period rechecks. Fixed delayed invoice creation retroactively consuming grace days that were never available. All 41 billing/backend/browser checks passed, including concurrent jobs, late payment accounting and customer invoice display. Five frontend tests, production build and Android asset sync also passed. No payment, message or order is sent; no scheduler was installed. Browser identity pages now explicitly suppress referrers.

Files: web/billing/maintenance.py, management/commands/billing_tick.py, test_maintenance.py; services.py grace chronology. Commands: docs/product_platform_commands.md. Next: final cumulative local acceptance; payment/provider and production integration remain open.
<!-- product-renewals-20261101-end -->


<!-- product-identity-20261101-start -->
## Product identity checkpoint (November 1)

Customer registration, email verification/resend and password recovery now work locally with CSRF, expiry, single-use tokens, throttling and fixed-origin links. Verification requires the registration password; reset invalidates old sessions. Neither flow grants a subscription or trading access. Sixteen backend tests and one complete Chromium registration/recovery journey passed (17 total). Real email delivery remains disabled pending SMTP setup and delivery acceptance. Demo trading, risk settings and ML were not changed.

Files: web/accounts/identity.py, test_identity.py, migration0003; frontend/src/IdentityFlow.tsx. Commands and SMTP setup: docs/product_platform_commands.md. Next: bounded invoice maintenance and cumulative product acceptance.
<!-- product-identity-20261101-end -->


<!-- product-mfa-20261101-start -->
## November 1: owner MFA hardening verified

Encrypted owner TOTP, replay prevention, persistent throttling, version-bound
sessions and audited local reset are implemented in web/accounts/mfa.py and
admin_throttle.py. Both web login and Django admin require owner MFA by default;
production cannot disable it. No real owner authenticator has been enrolled.
121 cumulative tests passed, including 14 browser journeys; build and five
frontend tests passed. Fresh restore matched 28 tables and 28 migration records.
See product_platform_commands.md for createsuperuser/root_mfa setup and recovery.
Keep WEB_MFA_ENCRYPTION_KEY private/stable. New identity files, migrations and
root_mfa command are separate from trading. Customer email verification/recovery
and all real payment/worker/native/deployment gates remain open.
Demo trading, risk settings and ML remain untouched.
<!-- product-mfa-20261101-end -->


<!-- product-acceptance-20261101-start -->
## November 1: local product acceptance checkpoint

107 PostgreSQL-backed tests passed (94 backend/integration + 13 browser journeys),
plus five frontend tests, production build, npm audit (zero), pip check, migration
drift check and Capacitor asset sync. Actual local restore verified 26 tables and
27 migrations. Readiness correctly remains false. Full report:
product_platform_acceptance_20261101.md; commands: product_platform_commands.md.
Implemented foundations across 8.1-8.7 and a local 8.8 checkpoint. Real payments,
identity hardening, broker workers/acceptance, native devices and production
hosting/security remain open. No demo controller, risk, ledger or ML changes.
New files include web/tests/test_product_acceptance.py and the acceptance report;
frontend test screenshots/traces are synthetic and ignored.
<!-- product-acceptance-20261101-end -->


<!-- product-recovery-20261101-start -->
## November 1: Phase 8.7 local recovery drill verified

Implemented web/operations/backup.py, readiness.py and product_backup /
product_readiness management commands; frontend ReleaseReadiness owner page.
Actual local restore drill matched 26 table counts and 27 migration records;
only its disposable restore database was removed. Nine targeted tests passed,
including root browser navigation. Frontend build and five unit tests passed.
Private signed backup remains ignored under data/product_platform/backups.
No production deployment/off-site backup claim. Payments, native testing, identity
security and actual execution integration remain blockers. See product_platform_
progress.md and product_platform_commands.md for exact evidence and commands.
Demo trading, risk settings and ML remain untouched.
<!-- product-recovery-20261101-end -->


<!-- product-operations-20261101-start -->
## November 1: Phase 8.6 operation contracts tested in isolation

web/operations implements durable root simulation batches, per-account leases,
fencing epochs, dispatch/acknowledgement history and uncertain-result handling.
Fake close-all covers manual/bot positions plus pending orders. No actual adapter,
public command submission or existing-controller connection is enabled.
14 operation tests passed; owner-history browser check passed after narrowing a
locator to one expanded account. Frontend build and five unit tests passed.
See product_platform_progress.md, product_platform_api.md and commands.md.
Next: independent product DB backup/restore and readiness diagnostics (8.7).
Demo trading, risk settings and ML remain untouched.
<!-- product-operations-20261101-end -->


<!-- product-reports-20261101-start -->
## November 1: Phase 8.5 reports and diagnostics

web/reporting provides typed immutable service records, deduplicated ingestion,
private filtered totals/CSV and chronological controller observations. Frontend
ReportingWorkspace shows accounting records and marks stale state unknown.
81 PostgreSQL-backed tests passed, including ten browser journeys; frontend build
and five unit tests passed. All evidence was synthetic, in the isolated product
DB. No broker/ledger ingestion, production reconciliation or operations enabled.
See product_platform_api.md, product_platform_commands.md and progress.md for
contracts, commands and limits. Next: Phase 8.6 fake-adapter command/lease contracts.
Demo trading, risk settings and ML remain untouched.
<!-- product-reports-20261101-end -->


<!-- product-capacity-20261101-start -->
## November 1: Phase 8.4 account capacity verified

Draft account registration now checks own active entitlement and subscription
slots, serializes concurrent requests and deduplicates request/account identity.
No credentials/raw account numbers are stored; broker connection is still absent.
Implemented in web/trading/services.py and frontend/src/AccountSetup.tsx.
Full regression: 63 tests passed, including nine browser journeys; frontend build,
five unit tests and npm audit passed. Read product_platform_progress.md and
product_platform_commands.md for evidence and commands. Real payments and worker
entitlement integration remain open. Next independent step: Phase 8.5 reports and
incidents, using synthetic ingestion only. Demo, risk settings and ML untouched.
<!-- product-capacity-20261101-end -->


<!-- product-layout-20261101-start -->
## November 1: Phase 8.2 web layout refinements verified

Completed phone trade-filter sheet (focus/Escape/return handling) and tablet
account list/detail panes in frontend/src/TradeFilters.tsx and AccountDetail.tsx.
Build and7Chromium workspace journeys passed, including360/390/768/1024/1440px,
no horizontal overflow, real billing/root workflows and customer isolation.
Overview screenshots saved under frontend/test-results (fictional data, ignored).
Remaining8.2 gate: actual native execution/auth/back/keyboard/device checks;
Android SDK/JDK and macOS/iOS tooling are unavailable. Next independent step8.4
account-slot/entitlement enforcement; external payments remain unconfigured.
No demo trading, risk or ML changes. Commands remain in product_platform_commands.md.
<!-- product-layout-20261101-end -->

<!-- product-billing-20261101-start -->
## November 1: Phase 8.3 billing core and browser workflows

Implemented web/billing(models, calendar dates, transactional services, tenant API,
root-only admin); frontend/BillingWorkspace and RootCustomers. Versioned prices,
trials, grace intervals, exact calendar renewals, remaining-service late payment,
owner approvals/direct extensions with retry protection and audit records.
Final combined suite52tests passed, including8Chromium journeys; frontend build
and5unit tests passed. No external payments, invoice scheduler, trading/ML or risk
changes. Root MFA/email/reset remain release blockers; no production-ready claim.
Evidence/commands/contracts: docs/product_platform_progress.md,
product_platform_commands.md, product_platform_api.md. manage.py now scopes test
execution to web/ to avoid repository test discovery. Framework admin is root-only.
Next finish8.2 web layout refinements, then independent8.4 account-capacity tests;
payment-provider integration and native-device acceptance remain blocked.
<!-- product-billing-20261101-end -->

<!-- product-ui-20261101-start -->
## November 1: Phase 8.2 responsive web shell

Implemented frontend/ React/TypeScript/Vite/Tailwind customer/root views, mobile
bottom navigation/tablet rail/desktop sidebar, real session + scoped metadata,
explicit fictional previews, account details/trade filters/pricing calculator.
5unit tests and4Chromium journeys across5widths passed; integrated browser verified
navigation and5slots=$200. Fixed tablet accessible labels. Build and dependency
audit(0findings) passed. Android scaffold/sync passed, but no SDK/JDK/emulator:
native checks, native auth and remaining adaptive layout refinements stay open.
Phase8.2 PARTIAL. Independent8.3 billing can proceed. No trading/risk/ML changes.
Commands/evidence: docs/product_platform_commands.md and product_platform_progress.md.
New files: frontend/src(App/UI, domain fixtures/calculation/tests, API client, CSS),
frontend/capacitor.config.ts, package lock; web/tests/test_browser_workspace.py.
<!-- product-ui-20261101-end -->

<!-- product-foundation-20261101-start -->
## November 1: Phase 8.1 local foundation

Implemented isolated `web/` Django/PostgreSQL app with custom `accounts.User`,
session/CSRF/login throttle and tenant-scoped read-only account API. No broker or
ML imports, controller operations or risk changes. Separate web/.env/environment;
existing ICMarkets/Exness root presets unchanged. 12 PostgreSQL tests and1 actual
Chromium login/navigation/denial test passed; migrations/checks passed. First
browser attempt preceded browser installation completion; rerun passed.
Details/status: `docs/product_platform_progress.md`. Exact setup/start/stop/test:
`docs/product_platform_commands.md`. Files: web/config (settings/URLs), accounts
(identity/API), trading (metadata only), scripts/local_postgres.py (isolated DB),
web/tests (browser journeys). Next8.2 responsive React UI. Root MFA, signup/reset,
payments and execution are not implemented or production-ready.
<!-- product-foundation-20261101-end -->

<!-- product-mobile-20261101-start -->
## November 1: app-style responsive UI and Capacitor plan

Updated `docs/p2_product_platform_plan.md` sections 2, 9–11 for the owner's
phone/tablet app requirement. Shared React/TypeScript/Vite frontend with Tailwind
supersedes the earlier Django-template/HTMX customer UI proposal; Django API,
custom `User` and PostgreSQL remain. Defined navy/teal/light color tokens, phone
bottom navigation, tablet rail/list-detail, desktop sidebar, accessibility,
safe areas, offline/stale states and native lifecycle/security checks.

Next: Phase 8.1 backend/API foundation, then 8.2 adaptive UI and early Capacitor
fixture smoke test; 8.8 browser plus native acceptance, Phase 9 distribution.
The existing HTML concept remains a desktop-oriented reference, not verified
mobile/native UI. No new runtime files, runnable commands, dependencies or tests
were added; no controller, trading, risk or ML changes. Documentation consistency
checks only. Proposed `frontend/` paths are listed in the product plan, not created.
<!-- product-mobile-20261101-end -->

<!-- product-decisions-20261101-start -->
## November 1: confirmed billing and stop-all decisions

Owner confirmed: post-suspension payment resumes unused service time. Fifteen
remaining days resumed Dec1 08:00 end Dec16 08:00. Payment during active grace
keeps the existing calendar anchor. No repeated trial or double grant from
payment retries. The product plan proposes the resumed expiry as the subsequent
renewal anchor and labels that follow-on detail as a planning default.

Root STOP ALL TRADES closes all open positions across connected accounts,
including manual positions in the displayed emergency scope; cancel pending
entries and block new entries until root re-enables them. Routine signal
management still does not touch manual trades. Show broker-confirmed completion
or explicit partial/failure states. Customer cannot invoke the control.
Subscription expiry is separate and does not automatically invoke liquidation.

Updated docs/p2_product_platform_plan.md and its static UI button. This is a
specification update only: no actual closes, orders, risk changes, runtime edits,
controller operations or billing implementation. Previous pending-question text
is historical and superseded here. Next implementation remains Phase8.1.
<!-- product-decisions-20261101-end -->

<!-- product-platform-20261101-start -->
## November 1: product-platform plan and UI concept

Read docs/p2_product_platform_plan.md. Open docs/ui/p2_product_dashboard_concept.html
in a browser manually to review the fictional customer and root designs. This
file has no payment/broker connections. Integrated browser navigation was blocked
by file-URL policy in the planning session; rendering/navigation is unverified.
No Django/manage.py commands exist yet: Phase8.1 must supply actual PostgreSQL,
migration, run and test instructions. Existing P2 CLI/start commands are unchanged.
Do not run speculative Django migrations or change the trading environment based
on this plan. No packages, services, accounts or risk settings were changed.
<!-- product-platform-20261101-end -->

## October 30: S2 start/status commands — CPU cap prevented real training

VS Code project root, existing activated venv (`venv\Scripts\python.exe` selected).
No `.env`,broker/account or P2 operation required. Dependencies already installed.

**Run now: inspect why the attempted experiment stopped, without training:**

```powershell
python -m trading_app.services.market_prediction_sequence_research status --research "data\research\xauusd\sequence_forecasts\icmarkets-xauusd-sequence-forecast-20261030-01"
```

ExpectedINCOMPLETE_NO_SELECTION; projected9448.43s >7200s, budget_feasiblefalse;
realneuralruns/epochs/estimatorfits0, development_target_payloads_openedfalse,
running_lock_presentfalse. This is NOT a prediction rejection. No report.json yet.

**Tests already passed here; safe to repeat:**

```powershell
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Expected185/26/152=363pass,pipcheckclean. Onlynew18:
`python -m unittest discover -s tests -p "test_market_prediction_sequence_research.py" -v`.
Optional synthetic CPU benchmark (not gold training):
`python -m trading_app.services.market_prediction_sequence_research smoke`.

**Start command NOW IMPLEMENTED, but ALREADY ATTEMPTED; do not rerun this ID:**

```powershell
python -m trading_app.services.market_prediction_sequence_research run --research-id icmarkets-xauusd-sequence-forecast-20261030-01
```

ID means outputfolder, not broker/account. A repeat refuses `incomplete run
preserved` rather than reset its frozen budget. Proposed next action is explicit
budget-only2->3hour amendment/newID, otherwise fasterapprovedcompute. No amendment
applied here. Exact new run command will follow authorization, not an instruction
to invent an ID now. `inspect --research ...` is for completed reports; use status
for this one. Full explanation/install reference in `p1_sequence_forecast_training.md`.

## October 30: P1 S1 complete — inspect ordered-candle inputs, not training

VS Code project root; select `venv\Scripts\python.exe`. With your venv already
activated use `python` below. No `.env`, MT5/account, Telegram/P2 or install action.

**Run now to inspect the dataset already built here:**

```powershell
python -m trading_app.services.market_prediction_sequences inspect --dataset "data\features\xauusd\candle_sequences\icmarkets-xauusd-candle-sequences-20261030-01" --verify-shards
```

Expected:`SEQUENCE_INPUTS_BUILT_NOT_TRAINED checkpoints=199353 rows_dropped=0`.
M5 full199258/partial95;H1 full190275/partial564/unavailable8514. Training,
target-access,orders,P2 flagsFalse. This verifies data readiness, not prediction.

**Optional verification, all already executed successfully here:**

```powershell
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
python -m trading_app.services.market_prediction_sequences preflight
git status --short
```

Expected167/26/152tests=345pass;pip has no broken requirements. Preflight is
metadata-only: `TORCH_NOT_INSTALLED` is expected at S1, not a failure. No package
changes were made. Git may show unrelated shared work; do not clean/stage it.
For just the31new tests use pattern `test_market_prediction_sequences.py`.

**Historical build command, ALREADY RUN; do not rerun with this ID:**

```powershell
python -m trading_app.services.market_prediction_sequences build --dataset-id icmarkets-xauusd-candle-sequences-20261030-01
```

The supplied ID is the output folder name, not an account number. Existing-ID
errors protect this artifact; inspect instead. Source/hash/contract errors mean
stop and inspect provenance, not overwrite. `--help` lists source/audit overrides.
No training command is implemented for S2 yet: the next delivery builds and runs
the fixed linear/TCN comparison. Full explanations in
`p1_sequence_forecast_experiment.md`. No two-hour manual data collection required.

## October 30: P1 C3 completed — inspect the comparison, do not retrain

VS Code project root, existing activated venv, selected `venv\Scripts\python.exe`.
No installation, `.env` edit, MT5/account operation or P2 command needed.

Run this now to see the completed result (no model fitting):

```powershell
python -m trading_app.services.market_prediction_context_research inspect --research "data\research\xauusd\market_prediction_context\icmarkets-xauusd-context-forecast-20261030-01"
```

Expected: primary60comparison; WITHOUT endpoint MAE5.9916, WITH5.9853, ZERO5.9820;
accuracy51.94%/51.80%;90fits; `CONTEXT_HYPOTHESIS_CLOSED_NO_SUPPORTED_MODEL`,
`nominee=None`; final-test/orders/P2 false. This is a completed negative experiment,
not a setup failure. Inspect reads the saved comparison, not new market data.

Optional local regression/dependency checks (already run here):

```powershell
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Expected136+26+152=314distinct P1 tests `OK`; no broken requirements. Git status
can show preserved unrelated shared work: do not clean/reset it. No full/P2 suite
claim. Test math/provenance passing does not make the model predictive.

Recorded build command, ALREADY EXECUTED; not another task for the owner:

```powershell
python -m trading_app.services.market_prediction_context_research run --research-id icmarkets-xauusd-context-forecast-20261030-01
```

This ID names the output directory, not a broker account. An identical completed
request verifies/returns the result without fitting. Interrupted unchanged work
can resume; a changed frozen request fails safely. Do not generate new IDs to
evade that protection or search for a passing result. See
`p1_context_forecast_comparison.md` for all flags, methodology and common errors.
Current plan has closed C3; there is no new collection/training command to run.

## October 30: P1 C2 context dataset completed — inspect now

VS Code repository root, existing activated venv. No installation, environment
edit, MT5 login, collector control or P2 commands are needed. Build already ran.

```powershell
python -m trading_app.services.market_prediction_context inspect --dataset "data\features\xauusd\observed_context\icmarkets-xauusd-observed-context-20261030-01" --verify-shards
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m pip check
git status --short
```

Expected:199,353checkpoints,34additional columns; H1/M30 EMA60 availability
95.37%/97.86%. This is NOT accuracy. Tests112+152+26=290pass, pipcheck clean.
New-tests-only alternative: `python -m unittest discover -s tests -p "test_market_prediction_context.py" -v` (30).
Original features/labels unchanged; training=False, targets/test/orders=False.

Already executed build (do NOT repeat same ID):
`python -m trading_app.services.market_prediction_context build --dataset-id icmarkets-xauusd-observed-context-20261030-01`.
IDs name artifact folders; use inspect when the ID already exists. Full semantics,
files/functions/failure messages: [C2 guide](p1_observed_context_dataset.md).
No C3 training command yet; the paired comparison is the next implementation.

## Eight-day Telegram audit (offline, October 29)

[Findings, limits and commands](p2_eight_day_message_audit.md). Use the existing
VS Code venv interpreter. These commands do not connect to MT5/Telegram or control
trading; status only reads saved state. Reports remain local/private.

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_message_evidence_audit --snapshot-dir data/p2/reports/eight_day_audit --dates 2026-10-20 2026-10-21 2026-10-22 2026-10-23 2026-10-26 2026-10-27 2026-10-28 2026-10-29
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_reviewed_eight_days.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_message_evidence_audit.py -v
.\venv\Scripts\python.exe tests/replay_p2_eight_day_smoke.py --snapshot-dir data/p2/reports/eight_day_audit
```

The first command rebuilds from frozen evidence; the next two verify exact targeting
and evidence categorization; the last checks full retained daily text sequences
with synthetic quotes/fake accounts, not historical profitability. Existing
[start/status/stop/recovery commands](p2_project_start_commands.md) are unchanged.
The new code needs an owner-authorized restart; do not restart a running controller
as part of an audit. Risk settings and broker presets remain unchanged.

<!-- eight-day-audit-update-end -->

## October 29: P1 context audit completed — inspect, no rerun required

Existing activated venv, repository root in VS Code; no MT5, configuration change,
PYTHONPATH or new installation. No P2 controller commands are part of this work.

```powershell
python -m trading_app.services.chart_context_audit inspect --audit "data\research\xauusd\chart_context_audit\icmarkets-xauusd-chart-context-20261029-01"
python -m unittest discover -s tests -p "test_chart_context_audit.py" -v
python -m unittest discover -s tests -p "test_market_prediction*.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Inspection verifies saved hashes and prints199,353rows,154/969missing columns;
H1/M30 maximum contiguous lengths22/45; no targets/training/orders. Tests26+82+152
passed; dependency check clean. This is input diagnosis, not improved accuracy.
The immutable build has ALREADY run:
`python -m trading_app.services.chart_context_audit run --audit-id icmarkets-xauusd-chart-context-20261029-01`.
Do not repeat it with the same ID; use inspect. Full explanation, failure messages
and bounded C2 next step: [P1 chart context audit](p1_chart_context_audit.md).
Prior experiment commands remain historical references, not a request to retrain.

## October 29: execution pause, TP warnings and edited NEW messages

This supersedes the earlier unresolved TP-only incident note below. Use
[p2_project_start_commands.md](p2_project_start_commands.md) for start/status/stop/resume.
No new runtime flag or environment variable is required. `EXECUTION_PAUSED` records
messages with orders disabled; stop normally, then use read-only `resume` before
restarting. Never start a second controller. A TP-only `protection_warnings` entry
by itself is not a halt; original and observed targets remain visible.

Focused offline checks (project venv selected in VS Code):
```powershell
python -m unittest discover -s tests -p "test_p2_execution_isolation.py" -v
python -m unittest discover -s tests -p "test_p2_controller_stream.py" -v
python -m unittest discover -s tests -p "test_p2_pending_sequences.py" -v
```
Each must end `OK`; they test injected failures, complete message streams and pending
order lifecycles respectively. [Coverage and limits](p2_execution_isolation.md).
Validation: 559 distinct tests passed across the broad regression and targeted reruns;
latest-outcome manifest: data/p2/reports/execution_isolation_test_results.json.
The broad run initially had one temp-log-path test assertion failure; the corrected
recorder/boundary rerun passed 59/59. Final delivery suite 183/183, acceptance suite
57/57. Full-stream fake MT5/Telegram tests are not native order-execution trials.
Operator command: read-only p2_demo_run resume PASSED at 2026-10-29 15:31:29 UTC
(21:31:29 Dhaka). Saved halt cleared, two open positions preserved, zero pending,
zero orders sent; trading left stopped. Balance 503.27 USD, equity 493.25 USD are
that snapshot only. Owner may use normal run then status; no second resume needed
unless another halt occurs.

<!-- execution-isolation-update-end -->

## October 29 evening: protection mismatch remains unresolved

`python -m trading_app.services.p2_demo_run status` reports the new saved
P2_DEMO_POSITION_PROTECTION_MISMATCH halt. Read-only native inspection confirmed
an unexplained TP-only change. No resume/start was run for this incident. Existing
start/recovery syntax is unchanged; do not delete the halt or overwrite broker TP
merely to make startup pass. See current_project_handoff.md for evidence.


## October 29 saved-halt recovery verified

Operator-equivalent read-only `python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`
passed at 09:45:53 Dhaka. Zero orders sent; trading remains stopped. The owner can
now use the normal run command, then status in another terminal; see
[p2_project_start_commands.md](p2_project_start_commands.md). No command syntax changed.


## October 29: rejected management retry checks

No retry setup or risk-policy migration is required. See [repair/test commands](p2_management_retry.md)
and [start, status, stop and saved-halt recovery](p2_project_start_commands.md).
Run `python -m unittest discover -s tests -p test_p2_management_retry.py -v` for the
focused fake-broker regression, and the same command with `test_p2_controller_stream.py`
for consecutive/overlapping controller sequences. Expected result: OK.
No trading commands were run for this repair.


## October 25: P1 recency revision — complete, inspect only now

VS Code repository root, existing venv activated/interpreter selected. No MT5
login, account switch, package installation or .env edit. Training already done:

```powershell
python -m trading_app.services.market_prediction_recency inspect --research "data\research\xauusd\market_prediction_recency\icmarkets-xauusd-price-forecast-recency-20261025-01"
python -m unittest discover -s tests -p "test_market_prediction_recency.py" -v
python -m unittest discover -s tests -p "test_market_prediction_research.py" -v
python -m unittest discover -s tests -p "test_market_prediction_dataset.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Expected completed_fits=180, nominee=None and
BOUNDED_FORECAST_FAMILY_CLOSED_NO_SUPPORTED_MODEL; final-test/order/P2 flags false.
That is a completed negative comparison, not a setup failure. Tests21+25+36+152
pass (234); dependencies clean. Unrelated Git changes remain intentionally.
Archive of command already run by Codex, NOT required again:
`python -u -m trading_app.services.market_prediction_recency run --research-id icmarkets-xauusd-price-forecast-recency-20261025-01`.
Same completed ID only verifies/returns; do not create a new ID for another trial.
The revision allowance is consumed. No automatic next training or live-forecast
command is authorized. All details/errors/results: `p1_market_prediction_recency.md`.
Missing report/hash mismatch requires investigating evidence, not deleting it.

## October 25: P1 forecasting experiment — trained and inspected

From the repository root in VS Code, with existing venv activated and its Python
interpreter selected. No MT5 login, .env edit or installation required.
Training is COMPLETE; run inspect now, not another training experiment:

```powershell
python -m trading_app.services.market_prediction_research inspect --research "data\research\xauusd\market_prediction\icmarkets-xauusd-price-forecast-research-20261025-01"
python -m unittest discover -s tests -p "test_market_prediction_research.py" -v
python -m unittest discover -s tests -p "test_market_prediction_dataset.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Expected:216 completed fits,15,823 primary rows, nominee=None,
NO_CONFIGURATION_PASSES_DECLARED_PRIMARY_FORECAST_CRITERIA; all final-test/order/
P2 flags false. This is a valid completed negative experiment, not a setup error.
Tests25+36+152 pass; pip check clean. Existing unrelated Git changes are expected.
No live forecast/order command is introduced. All P1 current run/test commands,
result meanings and errors: `p1_market_prediction_research.md`.

Archive of command already run by Codex (NOT required again):
`python -u -m trading_app.services.market_prediction_research run --research-id icmarkets-xauusd-price-forecast-research-20261025-01`.
Same completed ID verifies/returns results without refitting; do not invent a
new ID to repeat trials. `Get-Content "data\research\xauusd\market_prediction\icmarkets-xauusd-price-forecast-research-20261025-01\state.json"`
shows last checkpoint, not a live heartbeat. Next Phase2.5 revision is documented
but not implemented; no command for it yet. Reserved/P2 outcomes stay closed.

## October 25: P1 prediction-only dataset

Active venv commands, no MT5 or .env change:

```powershell
python -m trading_app.services.market_prediction_dataset inspect --dataset "data\features\xauusd\market_prediction\icmarkets-xauusd-price-forecast-dev-20261025-01" --verify-shards --examples
python -m unittest discover -s tests -p "test_market_prediction_dataset.py" -v
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Creation command, only if its output does not exist:
`python -m trading_app.services.market_prediction_dataset build --dataset-id icmarkets-xauusd-price-forecast-dev-20261025-01`.
This artifact has already been built and verified (199,353 checkpoints).
ID means the named local output folder. Do not rerun a completed build; inspect.
Details/results: `p1_market_prediction_dataset.md`. Active phases:
`p1_market_prediction_plan.md`. No forecasting model is trained by these commands.

## October 24: Windows ML collector commands (supersedes Codex schedule)

The Codex schedule is deleted. The installed Windows task runs the project's
collector every 15 minutes and at login, with no AI usage or open terminal needed.
Keep Windows signed in, the PC awake and MT5 connected. In the project venv:

```powershell
python -m trading_app.services.p2_exit_holdout_task status
python -m trading_app.services.p2_exit_holdout_task run
python -m trading_app.services.p2_exit_holdout_task disable
python -m trading_app.services.p2_exit_holdout_task enable
python -m trading_app.services.p2_exit_holdout_task remove
```

`run` triggers research collection, not demo trading. Disable prevents future
starts; a currently running bounded collector may finish. `remove` unregisters
only this project's task and preserves data. To reinstall, use `install`.
Result 0 means the scheduled command succeeded; inspect collector state/counts
because WAITING_FOR_MT5 is a successful skip. Commands and tests:
[p2_exit_holdout_auto.md](p2_exit_holdout_auto.md).

## October 24: automatic ML collection controls

A 15-minute Codex chat schedule is now configured. Keep Codex and the PC running.
No daily manual collection is needed while the schedule can execute and MT5 is
connected. See [p2_exit_holdout_auto.md](p2_exit_holdout_auto.md).

```powershell
python -m trading_app.services.p2_exit_holdout_auto status
python -m trading_app.services.p2_exit_holdout_auto disable
python -m trading_app.services.p2_exit_holdout_auto enable
python -m trading_app.services.p2_exit_holdout status
python -m unittest discover -s tests -p "test_p2_exit_holdout*.py"
```

Disable stops future collection ticks, not trading or any already-running bounded
collection. If the Codex schedule was paused, resume it in Scheduled as well as
enabling the local flag. A BLOCKED result needs inspection; no automatic resume,
halt clearance, risk changes or model evaluation is performed.

## October 24: Phase 4.2 collection readiness and failure diagnostics

See [p2_exit_holdout_operations.md](p2_exit_holdout_operations.md) for the complete
run/test sequence. In the activated project terminal:

```powershell
python -m trading_app.services.p2_exit_holdout status
python -m trading_app.services.p2_exit_holdout collect --batches 24 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m unittest discover -s tests -p "test_p2_exit_holdout*.py"
```

`operations.state` distinguishes READY_TO_COLLECT (not broker-verified),
BLOCKED_BY_DEMO_HEALTH, WAITING_FOR_CLOSED_PAGE, BUDGET_REACHED and finished work.
`operations.last_attempt` retains failures even before a worker/page exists.
Actual October 24 attempt is blocked by the saved demo failure. Collection never
clears halts, starts trading or evaluates labels. The original cursor is preserved.
Restore MT5 and use the read-only recovery instructions in
[p2_project_start_commands.md](p2_project_start_commands.md) before retrying.
No automatic collector/scheduler was installed. Evaluation remains unavailable
before November 7 06:00 Dhaka and completion of the fixed collection.

## October 23: THREE groups supersedes unlimited count

`python -m trading_app.services.p2_group_capacity --max-groups 3` saves the approved
three-group limit for NEXT_SESSION; already run. No restart/order occurs.
`python -m trading_app.services.p2_demo_run status` should show max_active_groups=3
and COUNT_LIMITED after the owner's next restart. Other risk settings unchanged.
`python -m unittest discover -s tests -p test_p2_three_groups.py -v` verifies the cap,
fourth rejection, slot release, partials, EXTRA and staging; success is OK.
68 combined offline tests passed. Full start/stop/recovery: p2_project_start_commands.md.


## October 23: stage group-count removal, verify after owner restart

`python -m trading_app.services.p2_group_capacity` stages the authorized count-only
policy without stopping/starting or sending orders. Already run successfully here.
`python -m trading_app.services.p2_demo_run status` reads runtime status; after the
next owner restart expect max_active_groups=null and EQUITY_AND_RISK_ONLY. An old
running process keeps max2 until then. Do not start a second controller.
`python -m unittest discover -s tests -p test_p2_group_capacity_deleted.py -v`
runs the focused synthetic controller/native tests; success is OK. Combined suite:
315 passed, plus the separate staging-isolation test. See
p2_project_start_commands.md for stop/resume/start and
p2_group_capacity_deleted_linking.md for the change and practical limits.


Partial-group verification: `python -m unittest discover -s tests -p "test_p2_partial_admission.py" -v`.
Success is OK; synthetic accounts only. No new settings command. A normal
owner-controlled restart loads the updated code; existing runtime is unchanged.
See [p2_project_start_commands.md](p2_project_start_commands.md). Group capacity
rejections remain enforced and should not be confused with parser failure.


Slippage continuation verification: `python -m unittest discover -s tests -p
"test_p2_slippage_continuation.py" -v` (run as one line). Success: OK. No MT5
connection or real orders. Updated code needs an owner-controlled normal restart;
see [p2_project_start_commands.md](p2_project_start_commands.md). No new settings
migration command is needed. Do not backfill a previously skipped second allocation.


Latest read-only incident check: a healthy `p2_demo_run status` heartbeat does not
prove two allocations filled or all management instructions were applied. Inspect
the saved message decision and native evidence for partial-fill/management errors.
No startup, stop or risk-setting command changed in this investigation.


## Manual trades alongside P2 automation

With the controller stopped and owner authorization, run
`python -m trading_app.services.p2_manual_trades` once. This saves account-bound
observation-only support without changing risk settings or sending orders.
Then use `p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`
after a saved halt, wait for P2_DEMO_RESTART_CHECK_PASSED, and start manually using
the full instructions in [p2_project_start_commands.md](p2_project_start_commands.md).
Manual trades remain outside channel management; their exposure counts.

Tests: `python -m unittest discover -s tests -p "test_p2_manual_exposure.py" -v`.
Success is OK. Covers entry/EXTRA/details/closes/SL, pending/recovery, funding,
manual history, policy locking and first-fill/second-fill exposure changes.


## Recover while bot-owned trades remain open

`p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`
now accepts fully verified owned open/pending trades without closing them. It
sends no orders and does not start automation. Only after RESTART_CHECK_PASSED,
use the normal run command. RECOVERY_UNOWNED_EXPOSURE means positions/orders
outside the bot ledger need resolution; do not delete journals or repeat startup.
See [p2_project_start_commands.md](p2_project_start_commands.md).

Test: `python -m unittest discover -s tests -p "test_p2_open_recovery.py" -v`
uses fake adapters; success is OK. Details: [p2_open_position_recovery.md](p2_open_position_recovery.md).


## Stale-quote recovery verification

In a separate VS Code terminal using the venv interpreter:

```powershell
python -m unittest discover -s tests -p "test_p2_stale_preflight.py" -v
python -m unittest discover -s tests -p "test_p2_quote_retry.py" -v
python -m unittest discover -s tests -p "test_p2_pending_sequences.py" -v
python -m trading_app.services.p2_demo_run status
```

Tests use fake external adapters and temporary ledgers; success is OK. Status is
read-only. Existing processes do not load the repair until deliberately restarted.
See [p2_stale_quote_retry.md](p2_stale_quote_retry.md) for results and boundaries;
[p2_project_start_commands.md](p2_project_start_commands.md) remains the short
start/stop/recovery guide. No command or risk configuration migration is needed.


## October 23: explicit EXTRA independent-entry repair (Phase 2.3b/c/f)

Standalone OPEN EXTRA BUY/SELL can proceed through ordinary independent-group
admission when the latest previous signal did not open. Valid parents retain
ADDON lineage. Later details and management remain bound to the new allocations;
unknown explicit replies, ownership/approval faults and hedge-without-parent
cases do not inherit this fallback. Risk settings and running controller unchanged.
See [p2_extra_independent_entry.md](p2_extra_independent_entry.md) for behaviour,
regressions, commands and operator-controlled activation. The old process must
be deliberately restarted later to load this code; no restart was performed.
Ten-day acceptance and the Phase 3/4 research/holdout plan remain unchanged.

Verification: 243 passing regression tests plus a private 16-message sequence
replay with simulated external adapters. No real/demo broker orders were sent.


## October 23: Phase 4.2 reserved holdout tools

Use the venv in a second VS Code terminal; demo controller stays running.

```powershell
python -m trading_app.services.p2_exit_holdout register
python -m trading_app.services.p2_exit_holdout status
Start-Process ".\data\p2\reports\exit_holdout\index.html"
# After Oct 24 06:00 Dhaka, finite resumable read-only acquisition:
python -m trading_app.services.p2_exit_holdout collect --batches 24 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Only after Nov 7 06:00 Dhaka and completed acquisition:
python -m trading_app.services.p2_exit_holdout evaluate
python -m unittest discover -s tests -p "test_p2_exit_holdout.py"
```

Registration already succeeded; no future data exists yet. No scheduler installed.
Repeat bounded collect calls to advance the checkpoint; no controller restart.
Early evaluation is blocked without consuming the one look. 23 new /153 combined
research tests passed. Full commands/failure handling/results: [p2_exit_holdout.md](p2_exit_holdout.md).
Daily trading lifecycle remains [p2_project_start_commands.md](p2_project_start_commands.md).

## October 23: Phase4.1 offline bounded training

Use a second VS Code terminal with the venv active; no demo restart is needed.

```powershell
python -m trading_app.services.p2_exit_training run
python -m trading_app.services.p2_exit_training status
Start-Process ".\data\p2\reports\exit_training\index.html"
python -m unittest discover -s tests -p "test_p2_exit_training.py"
```

Run consumes each fixed slot at most once; repeat uses cache. Status never fits.
Success: BOUNDED_TRAINING_COMPLETE,12attempts/12completed,orders_sent0,execution
ineligible. This is training completion, not a profitable-model verdict.
18newtests/99research tests passed; full regression command and failure handling:
[p2_exit_training.md](p2_exit_training.md). Daily start/status/stop/recovery remains
in [p2_project_start_commands.md](p2_project_start_commands.md). No new env values.

## October 23: offline exit experiment v2 (Phase 3.2)

In a second VS Code PowerShell terminal, activate the existing venv. Leave the
running demo controller alone. These commands do not train models or send orders:

```powershell
python -m trading_app.services.p2_exit_experiment register
python -m trading_app.services.p2_exit_experiment status
Start-Process ".\data\p2\reports\exit_experiment\index.html"
python -m unittest discover -s tests -p "test_p2_exit_experiment.py"
```

Registration is idempotent; status verifies hashes and refreshes the report. Success:
EXPERIMENT_PROTOCOL_FROZEN, ready_for_bounded_training=true, training_fits=0.
17 new tests /81 combined research tests passed; no new environment variables.
Full regression command, observed results and Phase4 next steps:
[p2_exit_experiment.md](p2_exit_experiment.md). Daily trading operations remain in
[p2_project_start_commands.md](p2_project_start_commands.md); no restart needed.

## Quick start/stop instructions

Use [p2_project_start_commands.md](p2_project_start_commands.md) for the concise
VS Code/PowerShell guide: setup, one continuous controller, status in a second
terminal, graceful stop, normal restart, saved-halt recovery and flat-account
shutdown. This is the primary daily command reference; longer historical notes
below remain implementation history. Commands were checked against the CLI;
no trading commands were executed and no runtime/settings changes were made.


## October 23: balance/history snapshot race repair (Phase 2.3 reliability)

The native adapter now retries an inconsistent full read-only account snapshot
up to three times and compares balance plus structural position/pending state
before returning. This covers TP/SL/break-even closures and pending fills between
reads; it never retries order submission. Persistent discrepancies, uncertain
execution and account identity faults remain blocked. Local numeric mismatch
records are saved in ignored native.snapshot-check.json; diagnostic write failure
does not halt a recovered read. Signed risk settings and broker presets are unchanged.

Implementation, tests, file responsibilities and exact owner-controlled recovery/
restart commands: [p2_balance_snapshot_recovery.md](p2_balance_snapshot_recovery.md).
No trading was started/stopped/restarted and no actual orders or ledger recovery
were performed. Existing saved halts are not automatically removed. A running
process needs an owner-controlled reload. Ten-day Phase 2.1-2.2 acceptance remains;
Phase 3.2 ML protocol work is still next, with MetaApi after the agreed observation
period and separate migration tests. This repair does not reset collected days.


Validation completed: 14/14 snapshot-race tests, 16/16 full controller-stream
checks, 104/104 related broker/accounting/pending/recovery/report-tooling checks,
and 202/202 fixed acceptance cases (workflow-acceptance-13). Final-source saved
week replay: 780 messages, 160/160 reviewed expectations passed, 620 unlabelled,
zero halts. The replay uses synthetic quotes/fills and is not profit evidence.
Startup acceptance/source-digest validation passed. All orders were simulated.
Operational acceptance and real runtime observation remain pending.


## October 22: executable-quote refresh and contextual re-entry repair (Phase 2.3b/c/f)

New market entries validate the refreshed executable quote against the original
channel entry bounds (existing 2-unit limit), protection, sizing and funding.
The 0.10 intermediate-quote movement rejection no longer blocks these requests;
the signed broker execution/slippage tolerance remains unchanged. Persisted
submitted prices distinguish pre-send movement from actual fill slippage.
Proven-unsent quote refreshes use the existing receipt/publication deadline,
not a three-attempt cutoff; uncertain sends are never repeated. Exact ENTER AGAIN
uses a unique recent complete source and its own trade identity, with reply-bound
management and duplicate protection. Missing, changed, old or wrong-channel
context is blocked explicitly. No risk setting, approval, ledger migration or
.env broker preset change is needed. No trading was stopped, started or restarted.

See [p2_entry_refresh.md](p2_entry_refresh.md) for implementation, tests, limitations
and exact owner-controlled reload/status/recovery commands. The running process
must be deliberately reloaded by its owner to use this code; old skipped messages
are not replayed. Private incident wording and reports remain under ignored data/p2.

This is Phase 2.3b/c/f maintenance. Phase 2.1-2.2 ten-trading-day acceptance remains.
Phase 3.2 ML experiment protocol and later bounded Phase 4 fitting remain next;
no predictive model is enabled. MetaApi follows the ten-day run with separate
migration validation. Do not label the complete product or all possible failures
as verified by these regression tests.


Final-source acceptance: 187/187 matrix cases passed (workflow-acceptance-12),
780-message week replay passed all 160 reviewed expectations with zero halts.
The startup acceptance/source-digest check passed. Operational acceptance remains
pending; this is not an assertion that the owner-run process has loaded the fix.


## October 22: explicit entry-stop repair (Phase 2.3b/c/f)

An explicit move-SL-to-entry command following a TP1 claim now protects the linked
still-open allocations without inventing a TP1-closed prerequisite. An actual
close-TP1-then-protect command still requires confirmed closure first. Missing
reply references and rejected newer entries cannot retarget an older open trade;
frozen operations now retain the precise source_reason diagnostic.

See [p2_explicit_entry_stop.md](p2_explicit_entry_stop.md) for behavior, source/test
files, verification results, private replay command and owner-controlled reload
instructions. Risk policy, sizing, approvals and broker presets are unchanged.
No trading stop/start/restart or real orders were performed. The existing running
process is not claimed to have loaded this repair; a deliberate owner reload is
needed. No old instruction is replayed on open positions.

Phase 2.1-2.2 ten-day operational acceptance remains; next research is Phase 3.2's
frozen ML protocol, then bounded Phase 4 fits. MetaApi stays after the ten-day run
with separate migration validation. This repair is not an ML implementation.

Verification:225 distinct selected tests passed across the main run and focused
rerun. The 165-message saved-day fake replay had zero halts and five repaired
explicit entry-stop messages with confirmed amendments. Two source-reference
blocks were retained deliberately; see the focused document for their causes.

## October 22: approved equity90 / cap32 stop policy (Phase 2.3c/f)

The owner approved `EQUITY90_SL32_V1`: keep provider SL when projected loss
across the signal's two allocations is at most 90% of current equity; otherwise
cap loss-side distance to 32 price units. No skip at30. Existing equity lot tiers,
two-group limit, provisional SL20/TP1 5/TP2 10, and funding/ownership checks stay.
This explicitly supersedes older SL20/skip30 instructions for the migrated demo
configuration. It is not an ML policy or proof of profitability.

Numeric SL and later-details amendments use the same policy. Unchanged SL/TP
instructions complete without native sends. A rejected invalid-price signal now
blocks an unscoped close from falling back to an older trade. Exact behavior,
files, test commands, one-time configuration and daily start/status/stop/recovery:
[p2_equity_stop_policy.md](p2_equity_stop_policy.md).

The owner authorized stopping, applying settings without orders, and leaving
stopped. Do not restart trading on their behalf. Private deployment evidence and
channel text stay local. Phase2.1-2.2 ten-day acceptance remains; next ML work is
Phase3.2's frozen protocol, then bounded Phase4 fits. MetaApi follows the ten-day
acceptance with separate migration tests. No .env or broker presets changed.

Validation and activation completed:229 focused regression tests passed;
source-matched acceptance170/170 passed (overlaps with focused tests, not an
additional170 unique tests). Saved-week replay processed780 messages with0halts;
160/160 reviewed expectations passed,620 remain unlabelled. All test orders were
fake. Approved no-order migration returned P2_SETTINGS_APPLIED. Exactly one
Settings field changed:the stop-policy marker. Signed approval/concurrency
bindings match; sizing and maxgroups are unchanged. Controller left STOPPED,
orders disabled, no saved halt, and read-only broker inspection found no open
positions/pending orders at that check. No restart or actual orders performed.


## October 22: deployment sequence updated; no new command

Finish the existing ten active demo trading days before MetaApi integration.
Migration then has separate adapter/failure tests and an initial 2-3 active-day
coverage window. No MetaApi CLI exists yet; existing commands are unchanged.
Message-linking/entry-stop repairs wait for the owner to request implementation.
No trading, recovery, settings migration or tests ran in this planning turn.
See `docs/p2_delivery_roadmap.md` for the controlling sequence and ML status.


## October 21: approved conditional-close deadline implemented (Phase 2.3f)

Supersedes the earlier pending-decision notice below. The owner approved waiting
up to five minutes after publication for an accepted conditional close. Binding
now stores each operation's immutable deadline using the existing 300-second
signal window. Initial processing validation remains 10 seconds; immediate closes
and SL/TP amendments retain their short deadlines. Duplicates do not extend time,
old frozen plans are not revived, and restart/source-change cancellation remains.
No risk setting, .env broker preset, approval, actual position or halt was changed.
No trading was started or restarted.

141 distinct selected tests passed across the main run and focused reruns.
Final private full-day replay: 165 messages, 22 simulated allocations, 30 management
requests, zero halts andzero actual orders. The early entry-or-better close now
completed. The unchanged group cap still rejects entries; some later instructions
have no owned target. These are workflow tests, not a profit/readiness guarantee.
The earlier replay inherited a 10-second fixture window and is superseded by the
final replay using 300 seconds. See `docs/p2_management_precision_fix.md` for
scope, verification details, limitations, file roles and exact no-order commands.
Private artifacts stay local: `data/p2/reports/conditional_exit_day_final/`.
Next: owner-authorized reconciliation/restart, then operational evidence for
Phases 2.1-2.2. Phase 3 ML remains separate; this turn adds no predictive model.


## October 21: management precision repair (Phase 2.3f)

Native price representation is normalized to the broker tick grid only within
binary floating-point residue; genuine off-grid channel prices remain rejected.
TP1 runner protection, native confirmation and management binding now share that
representation. Typed preflight proof keeps an unsent validation rejection from
terminating later management; uncertain sends still halt without resubmission.
331 distinct tests pass across the main run and focused reruns, including9 new
precision regressions. Full saved-day replay:165 messages,
24 fake allocations,32 fake management requests,zero halts; no real orders.
Around-entry recognition works, but its current10-second conditional lifetime
expired before a later price return. Extension to the existing5-minute signal
window is awaiting the owner's answer; no settings changed. Runtime repair is
not a claim of completed ten-day operational acceptance or resolution of every
blocked message. No controller restart, recovery, trade or risk-setting change.
Private audit/account/message artifacts remain local and excluded from commits.
Details and commands: [p2_management_precision_fix.md](p2_management_precision_fix.md).
Read-only status: `python -m trading_app.services.p2_demo_run status`.
Focused tests: `python -m unittest discover -s tests -p test_p2_management_precision.py -v`.


## October 21: actual-trade/message audit — new operational blocker

Read-only broker snapshot23:14 Dhaka: two TP2 SELL allocations remain open,
both SLs not at entry. Ten closed allocations today:5wins/2losses/3flat;
realized-$16.76. Pair17610 lost-$54.24 after17611 AROUND ENTRY was blocked by
old grammar7. Price opportunities at actual entry existed later; fills hypothetical.
At18:15:25 auto-runner protection crashed with P2_MANAGEMENT_PRICE_STEP:
4139.4890000000005 was rejected against0.001 tick step. Confirmed stack and
Decimal reproduction. No controller process; fresh history165messages includes
128after live journal stopped, including explicit TP2close17624 at18:25:50.
Phase2.3f operational blocker reopened; fix normalization/unsent-error continuity
before claiming readiness. Existing39f628f changes were not loaded by this run.
No code/risk changes, orders, recovery or restart in this audit.
See [p2_trade_message_audit_20261021.md](p2_trade_message_audit_20261021.md).
Report: data/p2/reports/trade_message_audit_20261021/index.html.
View: `Start-Process ".\data\p2\reports\trade_message_audit_20261021\index.html"`.


## P2 October21: workflow and pending regression commands

Open the repository in VS Code and select venv/Scripts/python.exe. All following
tests use fake APIs; no trading restart or settings migration is needed:
```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p test_p2_remaining_workflow.py -v
python -m unittest discover -s tests -p test_p2_pending_sequences.py -v
python -m unittest discover -s tests -p test_p2_quote_retry.py -v
python tests/replay_p2_week_sequence.py --fast-storage --pending --diagnostics
Start-Process ".\data\p2\reports\quote_retry_week_pending_diagnostic\index.html"
python -m trading_app.services.p2_demo_run status
```
Tests must print OK; replay must finish780messages with halted=false. Check
individual skips too. Final evidence:252distinct tests,zero replay halts.
The replay requires the private saved source/tick files. Status is read-only.
Reload/restart requires owner approval; no start/resume command was run.
[Findings and remaining cases](p2_remaining_workflow_fixes.md).


## October 21: saved-week controller testing (Phase 2.3f)

Completed 780 saved VIP messages from October 12-16 with 1,228,458 loaded broker
ticks: 114 simulated allocations, 94 message-time management requests, zero
halted message rows. The 35-message October 20 incident completed normally and
with four injected final no-send rejections: 8 allocations/no halt in both.
Five harness tests passed; fixed nested quote reads replaying older test ticks.
Continuity is demonstrated, NOT complete instruction acceptance: 91 reviewed
management messages partial/blocked; 10 missing/ambiguous parents; one OPEN
unfilled after quote checks. Pending activation is excluded. Bulk monitoring
is event-driven; receipts/fills assumed. No real P&L or ML conclusion.
No real orders, controller start/stop/restart, risk or .env changes this task.
Retry repair deab2bf still needs owner-approved process reload. Next execution
work: inspect unresolved references/conditions against trade state and test
pending-enabled sequences. 2.1-2.2 ten-day acceptance remains; research next is
3.2 fixed protocol, then conditional Phase 4 model comparison.

Changed test helpers: tests/replay_p2_channel_sequence.py (chronology/monitoring),
tests/replay_p2_week_sequence.py (saved sources, native rejection injection),
tests/test_p2_saved_sequence_replay.py (five regressions). No runtime code changed.
Commands (VS Code terminal with venv/Scripts/python.exe):
```powershell
python -m unittest discover -s tests -p test_p2_saved_sequence_replay.py -v
python tests/replay_p2_week_sequence.py --fast-storage
python tests/replay_p2_week_sequence.py --incident
python tests/replay_p2_week_sequence.py --incident --inject-no-send
Start-Process ".\data\p2\reports\quote_retry_week\index.html"
```
Private source data must be present. Fast-storage omits healthy no-op polls and
fsync only inside temporary fixtures; normal incident runs retain both.
Detailed results, unresolved cases, file purposes and failure meanings:
[p2_saved_week_execution_test.md](p2_saved_week_execution_test.md).


## October 21: first-order quote retry repaired (Phase 2.3e/f)

Fixed the 01:43 Dhaka OPEN/late-details incident: a proven-unsent first order now
uses the existing three-attempt quote-refresh bound instead of abandoning the
pair immediately. Both unused reservations can be atomically rebound; original
sizing, deadlines, targets/lineage and risk limits remain enforced. Normal retry
ineligibility skips without a halt; ambiguous sends still stop, never blindly
resend. Explicit flat-account recovery handles an interrupted unsent refresh.
Controller decisions now expose the actual skip reason instead of SETTLED alone.
240 distinct automated tests passed (13 new; fake transport/native boundaries).
Incident wording/prices, consecutive/overlapping OPEN/EXTRA/details, SL/TP updates,
closes, duplicate delivery, exhaustion, uncertain acknowledgements and recovery
were exercised. No real orders, restart, stop, recovery command or risk/.env
changes were performed. The running controller has NOT loaded this fix; ask the
owner before stopping/restarting it. Do not replay the old missed signal.
Modified functions: Engine.execute, NativeGroups.refresh_unsent,
recover_halt, DemoController.execute_entry; new tests/test_p2_quote_retry.py.
Test: python -m unittest discover -s tests -p test_p2_quote_retry.py -v
Read-only status: python -m trading_app.services.p2_demo_run status
Details, exact operator commands and limitations: [p2_first_quote_retry.md](p2_first_quote_retry.md).
Next: owner-approved reload and observation. 2.1-2.2 ten-day acceptance remains;
research next stays Phase 3.2 fixed protocol/later untouched evaluation, then
conditional Phase 4 model fitting. No claim that every future signal will fill.


## October 21: Phase 3.2 extension completed - READY_FOR_PROTOCOL

Built a separate, bounded broker-data extension for October 14 at 00:10 through
October 20 at 00:10 Dhaka (exclusive end). Its read-only worker, API allowlist,
checkpoints and passive demo-health guard do not modify trading behavior.
Actually queried all 1,728 intervals: 1,060,600 ticks, 5,691 distinct candles,
15,772,975 compressed bytes; 42 new broker-only setups, 293 decision rows,
284 resolved and nine censored gross proxy labels. These are not account profits.
All six exploratory sample floors pass. Training pre/post-TP1 counts remain
30/17 and validation 11/6. Development evaluation now has 41/30 resolved setups;
post-TP1 rose from five to 30. Original hashes, boundaries and exclusions were
preserved. This inspected extension is not an untouched model test.
82 distinct tests passed: 80-test regression plus final 18-test suite containing
two additional tests; overlap counted once. Initial sandbox fixture access failed;
actual offline test runs passed outside the sandbox. No model fits or research orders.
The demo remained healthy at 01:42 Dhaka, with one open position, enabled orders,
no last_error and unchanged settings digest. No demo start/stop/recovery, risk or
.env changes. Both broker alternatives and unrelated P1 work/next step preserved.
This completes the bounded Phase 3.2 extension. NEXT: finish Phase 3.2's fixed
model/cost/evaluation protocol and later untouched interval, then Phase 4 fitting
(maximum two families/12 fits). No automatic extra data extension. Operational
2.1-2.2 acceptance and conditional Phases 5-9 remain separate.
New functions: p2/exit_extension.py register, inspect, BudgetSource, collect,
build and merge_capacity; services/p2_exit_extension.py CLI, ReadOnlyMT5 and
passive demo_health. Protocol and 18 focused tests are new.
Full phase table, results and exact research/demo commands:
[p2_exit_extension.md](p2_exit_extension.md).
Report: data/p2/reports/exit_extension/index.html.
Saved-data commands: python -m trading_app.services.p2_exit_extension status
and python -m trading_app.services.p2_exit_extension build.
The bounded collection uses collect --batches 144 with the documented terminal
path. Existing demo commands are unchanged; do not start a second controller.


## October 20: EXTRA/latest-details linking repaired and verified

Implemented causal same-channel entry anchors (entry_context.latest), latest
owned-original selection for unscoped EXTRA, and latest-short-call detail binding
in provisional.parent/detail_target. Explicit replies/detail aliases win. A
rejected newer call never redirects details to an older trade; closed targets
never reopen. Existing two-group/lot/SL policy and settings stay unchanged.

491 distinct tests passed (489 broad,16 final focused; overlaps counted once).
Full35-message real-text/broker-tick replay:8 simulated allocations,0halts;17522
now resolves but reaches the existing group cap,17525 is CALL_NOT_EXECUTED.
Separate capacity-available9-message replay:4 allocations,2 EXTRA amendments,
0halts. No actual orders or controller start. Saved status remains historical
STOPPED/READY_TO_START. Phase2.3b/c/f linking repair;2.1-2.2 acceptance remains.
Next: owner-started operational observation; Phase3 research stays separate.
Unknown/conflicting/stale ambiguous references still cannot authorize guessing.
Functions, commands, exact limitations and results:
[p2_extra_detail_linking.md](p2_extra_detail_linking.md).
Report:data/p2/reports/entry_linking/index.html.


## October 20: supervised receive-loop verification and stale-close repair

474 distinct execution tests passed, including14 new scenarios through the
production supervisor, recorder receive loop, controller, workflow, engine and
native adapter, with simulated Telegram/MT5 APIs. Found/fixed a stale dependency:
an unsent pre-fill close no longer blocks new entry after a later full close of
the same allocations is verified in broker history. Partial/unrelated closes
still block. Ten-cycle/40-allocation lifecycle also passed. No actual orders,
controller start, risk/settings changes or additional recovery in this turn.
Read-only status retained the earlier STOPPED/READY_TO_START snapshot.

Remaining: ambiguous EXTRA-parent/details links; queued pre-fill closes are not
retroactive; uncertain sends and disk failures still stop execution. Existing
two-group cap unchanged. Phase2.3c/e/f maintenance;2.1-2.2 operational acceptance
and separate Phase3 research remain. Test functions, commands and evidence:
[p2_controller_stream_verification.md](p2_controller_stream_verification.md).
Report:data/p2/reports/controller_stream/index.html.


## October 20: real message bursts and actual DEMO broker test

Fixed bounded message variants and proven-before-send quote changes after a first
fill. Replayed 35 saved VIP messages against 17,664 broker ticks: eight simulated
allocations, no halt; capacity and ambiguous EXTRA/details skips remain explicit.
251 distinct automated tests passed. Actual separately tagged DEMO smoke test:
two 0.02-lot entries, two SL/TP amendments and two closes confirmed; balance
398.92 to398.20 USD (-0.72), no positions afterward. Read-only resume PASSED at
21:03Dhaka; continuous controller LEFT STOPPED. Settings unchanged; no migration
or repeat recovery needed. These are historical snapshots, not current status.

Phase2.3b/c/e/f maintenance;2.1-2.2 operational acceptance remains. Next execution
work: EXTRA/details association when several groups exist, with wrong-target
regressions. Phase3.2 bounded research extension stays separate. Exact commands,
changed functions, inspected artifacts, remaining skips and test limitations:
[p2_burst_sequence_verification.md](p2_burst_sequence_verification.md).


## October 20: second-allocation quote-refresh halt fixed

The 20:12 Dhaka OPEN GOLD SELLS filled allocation 1, then SL20 recalculation
changed allocation 2's reservation contract and raised P2_GROUP_REQUEST_CHANGED.
Fixed NativeGroups.refresh_unsent / NativeBroker.prepare_pair to rebind only a
verified never-attempted second leg under locks; sent requests and settings stay
unchanged. New moving-quote reproduction failed before the repair; 207 regression
tests passed afterward. Real read-only inspection and resume passed at20:42Dhaka:
21 historical attempts, zero open/pending, equity398.92, no orders sent. Latest
first allocation closed for-39.63; this is not today's total. Halt cleared;
controller LEFT STOPPED/READY_TO_START. Resume already run; owner can start ONE
controller with the standard run command. Do not repeat migrations.

Phase2.3e/f repair;2.1-2.2 operational acceptance and the separate3.2 bounded
research extension remain. Cause, exact commands, changed functions and test
coverage: [p2_group_quote_refresh_fix.md](p2_group_quote_refresh_fix.md).

## October 20: saved-data tied-quote study (Phase 3.2)

Already executed:312 decisions,281 resolved labels;63 relevant tests passed.
Optional repeat from the existing VS Code venv:

```powershell
python -m trading_app.services.p2_exit_ties
Start-Process ".\data\p2\reports\exit_ties\index.html"
python -m unittest discover -s tests -p test_p2_exit_ties.py -v
```

NOT_READY is the successful audit result: post-TP1 evaluation has5 independent
setups against10 required. No MT5/controller/orders/fitting. Binding errors need
inspection, not deletion of evidence. Full regression commands, results, phase
status and unchanged demo operating commands: [p2_exit_ties.md](p2_exit_ties.md).

## October 20: execution reliability regression checks

Already verified1,512 distinct P2 tests passing, including five new mixed
lifecycle/fault tests. Optional repeats from the existing VS Code venv:

```powershell
python -m unittest discover -s tests -p test_p2_reliability_sequences.py -v
python -m unittest discover -s tests -p "test_p2*.py" -v
python -m trading_app.services.p2_demo_run status
```

The first two commands use fake execution; success ends with OK. The third only
reads controller status. No trading start/stop/resume was performed in this task.
Use normal system temporary storage; if overriding it, use data/reliability_test_temp
outside data/p2 so injected diagnostic logs stay isolated. Full executed result,
limits and phase status: [p2_reliability_verification.md](p2_reliability_verification.md).
Demo operating commands remain p2_demo_operator_guide.md; do not start twice.

## October 20: offline exit activity / quality report (Phase 3.2)

From the existing VS Code venv terminal:

```powershell
python -m trading_app.services.p2_exit_activity
Start-Process ".\data\p2\reports\exit_activity\index.html"
python -m unittest discover -s tests -p test_p2_exit_activity.py -v
python -m unittest discover -s tests -p test_p2_exit_capacity.py -v
python -m unittest discover -s tests -p test_p2_prospective_dataset.py -v
```

Already run: report NOT_READY, 31 tests passed. Optional repeats; no MT5 or orders.
NOT_READY is a completed audit with insufficient independent resolved setups,
not a command failure. Frozen-source/binding errors need inspection, not evidence
deletion. Full results, start/status/stop/recovery commands and phase table:
[p2_exit_activity.md](p2_exit_activity.md). Demo startup settings are unchanged;
no migration or second controller is needed for this offline research.

## October 20: SL20/skip30 policy and expired-limit source repair

Owner confirmed: keep SL distances up to20, cap greater-than20/below30 to20,
and skip30 or more. New signed policy SL20_SKIP30_V1 replaces the old USD50
cap through the existing stopped/flat migration; equity tiers remain unchanged.
Market plans use executable quotes, LIMIT plans their limit price, later details
actual fills. TP targets remain unchanged. Oversized later details preserve the
already-open trade's protection. No automatic replay of today's rejected signals.

Phase2.3b/c/e/f: repaired verified expired/cancelled LIMIT source binding and
implemented/tested the distance policy. Three historical expired allocations in
two groups had no retained source; they must not block unrelated new messages.
Unknown history still blocks. 2.1-2.2 operational acceptance remains, and Phase3
causal dataset/protocol work remains separate. P1 is unchanged.

See [p2_stop_distance_policy.md](p2_stop_distance_policy.md) for exact boundaries,
changed files, commands and the final executed verification/activation result.
No .env changes. Do not mistake compiled code for the policy loaded by a running
process. Owner explicitly authorized stopping, migrating, then leaving stopped.

ACTUALLY RUN:166 regression tests passed;161/161 acceptance cases;780-message
replay160/160 reviewed,620unlabelled,0halts. Counts overlap; no profitability proof.
Owner-authorized stop and no-order migration completed18:36Dhaka:SL20_SKIP30_V1
and EQUITY_TIERS_V1 are now SAVED/APPLIED. Broker checkedUSD438.55 equity,0open,
0pending.20 historical requests unchanged; signed bindings verified. No halt
present, no orders sent, controller LEFT STOPPED. Account report refreshed.
Owner can run p2_demo_run run with the documented terminal path; do not repeat
migration. Status fields from the last stopped run remain historical until start.

## October 20: explicit provisional hedges (Phase 2.3b/e/f)

The retained October12 sequence contained an explicit SELL hedge while keeping
BUY positions open. Two implementation gaps are repaired: the opposite HOLD no
longer conflicts with the new hedge direction, and a directional OPEN + HEDGE
message can enter using the approved provisional protection before details arrive.
It requires a unique owned opposite original group (or an exact applicable reply).
Later details/TP1/TP2 closes stay bound to the hedge; original exposure is retained.
HOLD cancels its older unsent conditional close, but not an uncertain/failed send.
No direction is inferred from a hedge announcement alone. Sizing, group capacity,
funding and risk policy are unchanged; no production migration/start/stop/orders.

Next remaining2.3 work: reviewed two-week sequence coverage and demonstrated gaps;
this fixes a specific native execution case, not universal language coverage.
2.1-2.2 actual operational acceptance remains separate. Phase3 data/protocol work
can proceed alongside it;4 bounded ML,5shadow,6model demo,7hosting/API,8multi-user,
9real-money release remain as recorded. Phase1 implementation is complete.
See p2_provisional_entries.md for behavior, executed tests and limits, and
p2_demo_operator_guide.md for start/status/stop/recovery commands.

Offline checks: `python -m unittest discover -s tests -p test_p2_provisional.py -v`; `python -m unittest discover -s tests -p test_p2_linked_entries.py -v`; `python -m trading_app.services.p2_workflow_acceptance`. A loaded controller now reports provisional_hedge_policy=EXPLICIT_HEDGE_V1 when linked management is enabled. No new CLI option or .env key.

ACTUALLY RUN:122 affected regression tests passed; workflow-acceptance-9
153/153 passed; saved-week780messages,160/160 reviewed expectations,620unlabelled,
0halt rows. Source-bound acceptance gate and diff checks passed. Counts overlap;
no actual orders/profitability result. Fingerprint:
6cfda4aacbc79c73a62ba249299859e8ddda952ec33ac9317e796082b4a94f26.
Status inspected12:09:15UTC:CONNECTED_IDLE,heartbeat0.6s,no error,0positions/
0pending,legacy0.02/USD50,no hedge-policy field. Historical snapshot; owner restart
is needed to load this code, and equity migration remains separate. No production
start/stop/resume/configure command was run. Logs: data/p2/hedge_*.log (ignored).


## October 20: reviewed short-call wording repaired (Phase 2.3a/b/f)

Inspected the saved October12-16 source and surrounding messages for32 rejected
rows containing action terms. Four explicit opening instructions were missed:
NOW OPEN GOLD SELLS, Open again gold sells, and OPEN calls preceded by the exact
reviewed lead-ins Anyways / New scalp. Grammar channel-workflow-6 now supports
these variants (both directions). Unknown conditions/negations remain whole-message
rejections. AGAIN means a new independent idea, not an implicit close or hedge;
existing two-group and broker checks still apply. Nine malformed/invalid contracts
and19 commentary/retrospective/unsupported claims remain non-executable.

The latest private expectation manifest is
`data/p2/reports/week_workflow_expectations_short_calls_20261020.json`:160 reviewed
messages,620 unlabelled out of780. This targeted review is NOT complete two-week
coverage. No source message bodies were added to Git. Tests verify short call ->
same-position details -> TP1 close/runner protection -> TP2 close, duplicate
receipts, next opposite entry, AGAIN while a group remains open, and capacity.

No trading start/stop, orders, configuration migration, risk, .env or P1 changes.
Saved status inspected11:52:36UTC:CONNECTED_IDLE,heartbeat age0.2s,no error,
0positions/0pending,old grammar5 and legacy0.02/USD50 settings. This is a snapshot.
The running process must be restarted by the owner to load grammar6; the approved
equity policy separately requires the stopped/flat migration in p2_equity_sizing.md.
Do not run a second controller. Operational commands: p2_demo_operator_guide.md.

Implemented now:2.3a interpretation repair,2.3b existing detail/reply linkage used,
2.3f regression coverage. Existing2.3c/d/e protection/management/concurrency remain.
Remaining2.3:available two-week reviewed sequence coverage and demonstrated gaps;
no claim of universal comprehension or full Phase2 completion.2.1-2.2 actual
10-active-day acceptance remains separate. Phase3.1/3.2 causal-data capacity and
protocol work can continue alongside observation; Phase4 bounded experiments,
5model shadow,6model demo,7hosting/API,8multi-user,9real-money release remain.
Phase1 pending-entry implementation is complete. No new ML fits or profit result.

ACTUALLY RUN:87 affected regression tests passed; final workflow-acceptance-8
143/143 passed; saved-week replay780messages,160/160 reviewed expectations,
620unlabelled,0halt rows. Matching source digest
`d8800a0f9ee86459a18bb5f06520591401a19f441d440bb248f3bef05a9d59c4`.
Source-bound acceptance gate and git diff --check passed. Counts overlap.
Week fake execution sent6 entry calls/4 management calls; many rows were blocked
by fixture capacity/risk. This is not a simulation of every signal's P&L or proof
that all780 messages were understood. No actual orders were sent.

Repeat offline replay: `python -m trading_app.services.p2_workflow_week_acceptance --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_short_calls_20261020.json`. Tests already passed; repeating is optional. Start/stop/recovery commands are consolidated at the top of p2_demo_operator_guide.md.


## October 20: owner equity tiers and provider-stop update (implementation; migration not applied)

Implemented the approved inclusive equity tiers: per TP allocation0.01 below100;
0.02 from100;0.03 from600;0.04 from800;0.05 from1000;0.06 from1500;
0.08 from2000;0.10 from3000;0.12 from5000;0.15 from6000;0.18 from8000;
0.25 from10000USD. Two equal allocations per signal. Freeze selection for both
legs; future signals can downgrade; existing positions/history are unchanged.
New signed policy removes fixed USD50 stop cap and historical starting-equity
margin ceiling, retaining current broker funding/risk calculations, volume,
ownership, stop/freeze, freshness and two-group constraints. DOUBLE messages do
not multiply the tier. Owner explicitly chose temporary SL20/TP1 5/TP2 10 price
units for short OPEN calls; later details replace those same positions' levels.

Corrected blanket provisional-stop widening veto: validate the frozen detail
batch against all current/reserved/pending exposure and broker funding, repeat
after native preflight, and serialize amendment submission with entry admission.
Legacy signed settings still enforce their USD50 cap until migration. New
configure-approved EQUITY_TIERS_V1 path requires stopped/flat reconciliation,
preserves historical requests/halt and has signed crash rollback. No production
migration, resume, start/stop, real orders, .env edits, ML or P1 work occurred.
Observed saved controller heartbeat at11:23:15UTC was fresh, legacy0.02/USD50,
no error,0positions/0pending. This is a snapshot, not a guarantee of current state.

ACTUALLY RUN:197 affected regression tests; final139/139 fixed acceptance
cases;780 saved-week messages,128/128 reviewed expectations,652unlabelled,
0halts. Matching final source digests. New race/full dynamic sequence tests
passed; counts overlap. No measured profit or real-order conclusion.

Commands, changed functions, exact results and limitations:
[p2_equity_sizing.md](p2_equity_sizing.md). New offline command:
`python -m trading_app.services.p2_equity_sizing --equity 600`.
Full operator instructions: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).

Phase2.3c/e/f sizing/protection slice implemented; full2.3 completion is NOT
claimed. Next remains full available two-week reviewed message expectations and
repairs for demonstrated interpretation/linking gaps. Current saved-week replay
has128 labelled expectations, not universal coverage of780messages or two weeks.
2.1-2.2 actual10-active-day operational review is separate; Phase3 data/protocol
work can run alongside it. No LLM is required for the known deterministic scope.
P1 dirty work and its latest recorded next step remain untouched.


## October 20: Phase 2.3 short-call provisional entries implemented

Owner requested immediate OPEN GOLD BUY/SELL, later detail amendments, and EXTRA
entries; no trading start or risk changes. Implemented PROVISIONAL_ENTRY_1 before
the full-envelope startup gate. Frozen provisional SL budget is approved total
risk / allowed groups less existing buffers; TP1/TP2 distances1R/2R. Approved
0.02 per target, two groups and USD50 cap unchanged. Later details bind to the
same owned group, exact replies first or unique non-intervened context; no second
entry or entry-distance test on an amendment. EXTRA requires an owned parent and
normal aggregate reservations. Stop widening remains rejected. Missing details
retain server protection; no invented timeout exit. Aliases preserve later close/
SL/TP replies. Durable source contract, detail mapping, per-leg native results,
duplicate/restart protection; uncertain sends still require reconciliation.

Code: demo/provisional.py (envelope,handle,detail_target,amend_details,restore_context),
controller routing/proof/status,engine provenance,workflow context/binding and
management_execution atomic SLTP amendment. Tests:test_p2_provisional.py. Fixed
acceptance matrix now126 cases/version6. Exact scope/commands/limits:
[p2_provisional_entries.md](p2_provisional_entries.md).

ACTUALLY RUN:178 affected regression tests passed; final21 provisional tests pass
(including two additional full-sequence/0.02 sizing cases);126/126 fixed offline
acceptance checks passed. Counts overlap. No actual orders, no profitability or
ML conclusion. Saved15:55Dhaka status CONNECTED_IDLE,no error,0 open/pending;
old process has no provisional_entry_policy field. Owner must stop/restart once
when ready to load changes. No agent start/stop/resume/settings/.env/P1 change.

Phases: this extends2.3a–f;2.1–2.2 operational observation must exercise it.
Next demo check is fresh short call -> protected fills -> linked details ->
management/EXTRA reconciliation.3 data quality/bounded4 ML remain separate;
5–6 conditional;7hosting/API,8multi-user,9real-money remain pending. Existing
current observation window/history is not reset by this implementation.

Final after context-read optimisation:56/56 focused tests pass;126/126 matrix
passes. Retained Oct12–16 replay:780 messages,128/128 reviewed expectations pass,
652 unlabelled,0 halted rows,4 fake entry calls and1 fake management call. Both
acceptance reports match source digest94dacdd6ec19b9ff94815541cea8f37226fd8d7b31ddf74cd4891e622afe7d00.
Many fake sequence entries remain capacity-blocked because the replay has no
market path/automatic TP hits; this is not a trading performance comparison.
The first slow replay was interrupted by the agent; a completed replay replaced
it after caching ledger snapshots once per context reconstruction. The initial
sandbox test invocation had temp-directory permission errors; tests were rerun
using an ignored workspace temporary directory. No broker actions were taken.

## October 20: completed ML source window and capacity report

ALREADY RUN:bounded p2_prospective_market catch-up, p2_prospective_dataset and
`python -m trading_app.services.p2_exit_capacity`. Source is WINDOW_QUERIED;
do not repeat collection/re-register. View `data/p2/reports/exit_capacity/index.html`.
Optional report refresh:`python -m trading_app.services.p2_exit_capacity` (offline).
Tests:`python -m unittest discover -s tests -p test_p2_exit_capacity.py` and
`python -m unittest discover -s tests -p test_p2_prospective_dataset.py`.
Demo/reporting commands unchanged. [Results and next step](p2_exit_capacity.md).

## October 20: current-release observation commands

ALREADY RUN: `python -m trading_app.services.p2_demo_acceptance --begin-window`.
Start is fixed at14:57:33Dhaka October20; repeating does not reset it. No orders.
Refresh: `python -m trading_app.services.p2_demo_acceptance --current`.
Continuous reporter: `python -m trading_app.services.p2_demo_acceptance --current --watch`.
Open `data/p2/reports/acceptance_current/index.html`. If an old reporter is running,
Ctrl+C only that reporter before starting this one. Do not restart trading or run
a second controller. The old command without --current still reports the legacy
policy window. [Full instructions/tests](p2_current_observation_window.md).

## October 20: observe demo operation without another controller

Run `python -m trading_app.services.p2_demo_acceptance` for a saved-file refresh,
or `python -m trading_app.services.p2_demo_acceptance --watch` in another terminal
for minute-by-minute samples. Open `data/p2/reports/acceptance_dynamic/index.html`.
Ctrl+C stops this reporter only; the browser alone does not collect samples.
The owner controller was already running: do not start a second one or resume it.
READY_FOR_SIGNAL_VALIDATION means first eligible receipt may validate and execute;
it does not claim orders_enabled=true. Overall acceptance can still fail on legacy
issues. Details/tests: [p2_observation_readiness_20261020.md](p2_observation_readiness_20261020.md).

## October 19: first-signal startup commands corrected

Use [p2_demo_operator_guide.md](p2_demo_operator_guide.md). After saved-fault `resume`
returns P2_DEMO_RESTART_CHECK_PASSED, start ONE `p2_demo_run run` with the terminal
path. The first eligible signal now validates AND can execute. No configuration
rerun or .env edits are required. `status`/`stop` run in a second terminal; stopping
leaves broker positions/pending orders intact. No trading started in this turn.

New regression: `python -m unittest discover -s tests -p "test_p2_first_signal.py"`.
Fixed matrix: `python -m trading_app.services.p2_workflow_acceptance`.
These tests are offline, use fake brokers and send no real orders. Full commands,
results and phase status: [p2_first_signal_completion_20261019.md](p2_first_signal_completion_20261019.md).

## October 19: current approved demo start commands

Sizing/concurrency configuration was already applied and read-only recovery verified.
Do not rerun the old 0.01-lot adoption digest. Use the updated single
[p2_demo_operator_guide.md](p2_demo_operator_guide.md): existing venv activation,
`p2_demo_run resume` then ONE continuous `p2_demo_run run` with the MT5 terminal
path, `status`/`stop` in another terminal. Resume/start have NOT been run here.
New `p2_demo_workflow configure-approved --lots-per-allocation 0.02 --max-groups 2`
is a one-time saved-settings migration, not a daily trading start. Expected
P2_SETTINGS_APPLIED (already observed); status displays its saved result.
No .env edits or install. Test commands/expected 110-case acceptance and report
commands are in the guide. Do not confuse passed read-only inspection with a
running controller; first fresh signal supplies new no-order rehearsal proof.

## October 19: concurrent workflow implemented through 2.3f; activation pending

**Code/offline acceptance for the supported concurrent workflow is complete.
NOT YET ACTIVATED on the owner's account: the proposed two-group policy awaits
approval. No trading started, orders sent, original halt cleared or risk/size changed.**

2.3e now links explicit hedge/add-on context to a uniquely owned original parent,
retains that parent and persists both allocations' lineage/reservations. A bounded
prepare/adopt command preserves old journals and publishes a signed policy last.
2.3f: 86/86 fixed acceptance checks passed; all780 saved October12–16 messages
received fake execution decisions without halt/duplicate side effects;128/128
reviewed expectations passed,652 unlabelled. This is engineering evidence, not
market replay/profitability or guaranteed channel comprehension. The weekly harness
used invented quotes/receipts; it opened two fake pairs, with54 risk-limit skips.
408 affected regression tests passed; final linked14 and activation9 tests passed
(overlapping counts). No ML/P1 changes or new strategy conclusion.

Read-only MT5 preparation passed12:55:29UTC (18:55:29Dhaka): equity/balance438.55,
0positions/0pending,20tracked attempts. Original journals/halt unchanged; four
partial historical pairs settled only in copies. Existing management/pending policies
present. Proposed activation: max2groups,0.01lot per allocation,existing USD50
aggregate risk unchanged,one explicit child per original. Owner approval pending.

NEXT: owner approves/adopts the concrete policy, then current resume reconciliation
and one continuous demo start by the owner. Phase2.1–2.2 actual observation follows;
no further abstract build phase is inserted. Full results, limits, phase table and
file/function explanations: [p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md).
Clear single operating guide: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
Earlier notices below are historical and superseded where inconsistent.

Read-only proposal already run (no need to repeat now):
```powershell
python -m trading_app.services.p2_demo_workflow prepare --max-groups 2 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_workflow status
```
The operator guide gives the exact one-time adoption, resume, single start,
status, stop, full shutdown and restart commands. Adoption/start have NOT run.


## October 19: independent concurrent groups implemented, NOT activated

**NOT READY FOR THE FULL INTENDED DEMO WORKFLOW. Keep the controller stopped.**
Phase2.3e now supports independent concurrent market and LIMIT groups through the
real engine/native adapter, with account-wide reservations and existing risk cap.
2.3b–d management is tested across groups: older/newer replies, SL/TP changes,
runner protection and explicit baskets. Unknown/foreign exposure blocks entry.
Capacity rejection does not halt existing management; duplicates/restart do not
resend. Default remains one group; no owner settings/approvals/journals changed.

ACTUALLY RUN:345 affected fake-broker tests passed; the final new concurrency suite
passed18 tests (overlapping, not additive). No real broker/Telegram access, orders,
resume/start/stop, halt clearing, .env changes, ML fits or P1 work this turn.
NEXT2.3e: explicit hedge/add-on parent linkage/execution and safe signed-policy
adoption/migration. Then2.3f full overlapping-week acceptance;2.1–2.2 actual
operation only after readiness and explicit start authorization. No generic report
or further ML experiment substitutes for those remaining execution requirements.
Files/functions, exact commands, evidence and full subphase status:
[p2_concurrent_groups_20261019.md](p2_concurrent_groups_20261019.md).

Already run; optional repeat (no MT5/Telegram, expect18 tests OK):
```powershell
python -m unittest discover -s tests -p "test_p2_concurrent_groups.py"
```
No concurrency activation command is available yet; do not edit signed policy or
reservation files. Existing start/stop commands do not enable the full new workflow.


## October 19, 17:55 Dhaka: actual recovery inspection PASSED

After the owner opened MT5, the bounded read-only check passed outside the sandbox
(the sandboxed attempt timed out). Broker snapshot: balance/equity USD438.55,
0 positions, 0 pending orders, 20 tracked attempts. Four historical partial pairs
were retired ONLY in temporary copies. Original journals unchanged, saved halt
still present, zero orders. `recovery-status` and the saved JSON were inspected;
no scratch directories remained. This is timestamped evidence, not live monitoring.

Phase 2.1–2.2 broker inspection is complete; production resume/start and observed
operational acceptance remain. Next, after explicit restart authorization: fresh
`p2_demo_run resume`, then a separate run only after recovery passes. No risk,
size, approval or .env changes. Earlier notes saying MT5 was unavailable describe
initial state, superseded by this check. Details/commands/phases:
[p2_recovery_inspection_20261019.md](p2_recovery_inspection_20261019.md).


## October 19: non-mutating recovery inspection implemented

Phase 2.1–2.2 now includes `p2_demo_account recovery-check` / `recovery-status`.
The existing recovery checks run on temporary ledger/approval copies; original
halts and journals remain unchanged. Native submission is forbidden. This is a
point-in-time diagnostic, not restart authorization. The existing `resume` can
still clear a halt after its own successful reconciliation.

ACTUALLY RUN: 79 affected fake-broker regression tests passed; new inspection
suite passed 12 tests including timeout cleanup (overlapping, not additive).
Saved controller status was inspected: October16 FAILED/HALTED, not current facts.
No MT5 process visible; real recovery-check awaits the owner's connected terminal.
No trading start, orders, halt clearing, risk/approval/.env change, ML fits or P1 work.
NEXT remains 2.1–2.2: actual read-only broker check, then observed operation after
explicit restart authorization. Full commands, failures, files and phase table:
[p2_recovery_inspection_20261019.md](p2_recovery_inspection_20261019.md).

With MT5 on the approved demo and the controller stopped:
```powershell
python -m trading_app.services.p2_demo_account recovery-check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_account recovery-status
```
These commands do not clear a halt or start trading. PASSED is diagnostic only;
BLOCKED includes a safe error code. Original start/stop/resume commands below retain
their effects. Complete instructions and the already-run test commands are in the
implementation record above.


## October 19: supported workflow acceptance checkpoint complete

Phase 2.3f now has a repeatable 46-case offline acceptance matrix: 46 passed.
Three new combined sequences expose 17 expected/actual steps across correction,
SL/TP amendment, early close, waiting, restart and duplicate handling. Three
unsupported-instruction guard cases are explicitly distinguished from implemented
features. The focused acceptance/report suite also passed 15 tests (four new);
these overlap the matrix and are not 61 distinct tests.

No trading behavior, risk, size, approval or .env changes; no MT5/Telegram access,
orders, start/stop, halt reset, ML fit or P1 changes. Saved broker discrepancy is
still unreconciled; current exposure unknown. Weekly replay was not rerun.
NEXT: read-only broker reconciliation, then observed 2.1–2.2 operational acceptance
following an explicit start instruction. Offline completion is not broker acceptance.
Commands, changed functions, limits and full phase/subphase status:
[p2_sequence_acceptance_20261019.md](p2_sequence_acceptance_20261019.md).

Offline command (already run; optional repeat):
```powershell
python -m trading_app.services.p2_workflow_acceptance
python -m unittest discover -s tests -p "test_p2_acceptance*.py"
Start-Process ".\data\p2\reports\workflow_acceptance\index.html"
```
Expected: 46/46 matrix PASS and 15 acceptance/report tests OK. No native connection.
The operator guide retains complete start/status/stop/recovery commands.


## October 19: actual-entry exits — latest replay expectations

Select venv\Scripts\python.exe in VS Code. No .env/install changes.
Already run; repeating is optional, no broker connection or real orders:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_entry_exits.py"
.\venv\Scripts\python.exe -m trading_app.services.p2_workflow_replay --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_entry_exit_20261019.json
```

Expected 18 tests OK; replay 780 messages, 128 reviewed passes, zero failures/orders.
Affected aggregate: 361 tests passed. USE THIS NEW expectation manifest: five
explicit AT-entry conditions changed from the old generic entry-exit classification;
the old labels/source were preserved. Tests do not require private source files.
Optional report/status (not trading):

```powershell
Start-Process ".\data\p2\reports\workflow_replay\index.html"
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run status
```

Full start/stop/flat shutdown/recovery: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
No trading/recovery command run; saved broker fault remains unreconciled.
Results/limits: [p2_entry_exits_20261019.md](p2_entry_exits_20261019.md).

## October 19 follow-up: corrected-entry tests and replay

No .env/install changes. Select venv\Scripts\python.exe in VS Code.
Already run (the final26 tests also passed in the343-test affected aggregate):

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_corrected_entries.py"
.\venv\Scripts\python.exe -m trading_app.services.p2_workflow_replay --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_20261018.json
```

Expected26 tests OK; replay780 posts,128 reviewed passes,0 failures,1 historical
review-only correction,0 orders. Repeating is optional; these do not connect brokers.
Optional report/saved status (not trading):

```powershell
Start-Process ".\data\p2\reports\workflow_replay\index.html"
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run status
```

Start/stop/complete shutdown/recovery: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
No execution/recovery command run here; the saved broker fault remains unreconciled.
Details and failure meanings: [p2_corrected_entries_20261019.md](p2_corrected_entries_20261019.md).

## October 19: conditional-exit offline verification (already run)

Select venv\Scripts\python.exe in VS Code. At the repository root:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_exit_conditions.py"
.\venv\Scripts\python.exe -m trading_app.services.p2_workflow_replay --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_20261018.json
```

These already passed: 21 new tests; replay780 posts/128 reviewed passes/0 failures,
one REVIEW-ONLY correction proposal. The larger affected aggregate passed317 tests.
Repeating is optional; no broker/session conflict. Replay requires the private local
source/labels; tests do not. New optional report/status commands:

```powershell
Start-Process ".\data\p2\reports\workflow_replay\index.html"
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run status
```

No trading/recovery command was run. See [p2_demo_operator_guide.md](p2_demo_operator_guide.md)
for start/stop/recovery; the saved missing-stop fault still needs reconciliation.
No .env changes or installs. Details: [p2_conditional_exits_20261019.md](p2_conditional_exits_20261019.md).

## October 18 management repairs — offline commands already run

No .env or installation change. Full details: p2_weekly_sequence_repairs_20261018.md.
These commands do not connect MT5/Telegram or send orders:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_weekly_workflow.py"
.\venv\Scripts\python.exe -m trading_app.services.p2_workflow_replay --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_20261018.json
Start-Process ".\data\p2\reports\workflow_replay\index.html"
```

17 new tests pass; full affected 296-test suite passed. Replay:780 posts, 128 reviewed
checks passed, 0 orders. Requires existing retained private source/labels; no need
to rerun. Interpretation does not prove actual broker fills or complete coverage.
No trading/recovery command run. Operating guide remains p2_demo_operator_guide.md.

## October 18 VIP weekly review — already generated, no trading

Open the full October12–16 review:

```powershell
Start-Process ".\data\p2\reports\week_workflow_20261012_16\index.html"
```

Optional local offline regeneration, ALREADY RUN:

```powershell
.\venv\Scripts\python.exe .\data\p2\analyze_week_workflow_20261018.py
```

This ignored one-off helper needs the saved private export; it does not connect
MT5, start the controller or change trades. See p2_weekly_workflow_review_20261018.md.

## October 15 P2 update — one restart to load signal-risk-4

No new .env keys or installation. Stop the old trading process with Ctrl+C and
wait for its prompt. Run the existing `p2_demo_run run --terminal-path` command
once; full copyable commands are in `docs/p2_demo_operator_guide.md` and
`docs/p2_loss_gate_removal_20261015.md`. Verify version signal-risk-4 and
cumulative_loss_gate REMOVED_BY_OWNER using `p2_demo_run status`. Use `resume`
only for an actual saved halt. No trading/recovery command was run by the agent.
Offline regression: `python -m unittest discover -s tests -p "test_p2_loss_gate_removal.py"`
passed 4 tests. They verify entry/recovery after historical losses without erasure.

## Current P2 recovery/start instructions — 9 October 2026

Use `docs/p2_demo_operator_guide.md` for start, status, stop and restart.
For the existing saved halt: `python -m trading_app.services.p2_demo_run resume
--terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"` (one line), then
only after `P2_DEMO_RESTART_CHECK_PASSED` run the normal `run` command with the
same terminal path. Confirm `controller_version: resilient-execution-3` in status.
No trading/recovery commands were run during this repair. The 387-test affected
suite was run and passed. Focused reproducible test commands and their coverage
are in `docs/p2_shutdown_repairs_20261009.md`. No .env edits required.

## Message rejection fix — 8 October 2026

Phase2.3a/b/c message/execution integration repair and2.1/2.2 status visibility:
parser gold-explicit-1.4.2 accepts the reviewed disclaimer with/without its final
period (including known size suffixes); unknown clauses and incomplete fields
remain rejected. demo/delivery.py permits only live first-observed EDIT snapshots
with valid publication/edit/receipt chronology and publication during this session.
Prior versions, duplicate deliveries, backfill and stale messages stay blocked;
source kind/times are preserved. Existing original-publication age, risk, quote,
account approval and durable signal-key idempotence remain enforced. Supported
close/SL/TP management can use that same first-edit path and causal edit context.
Controller message-delivery-2 reports per-run message outcomes, exact parse reason
and latest message decision; account HTML displays them and running code version.

Verification:261 focused offline tests passed (parser/controller/engine/rehearsal,
fake native/pending/management,workflow binding/execution,report,controlled cases,
acceptance sequences/matrix). First focused run found one obsolete blanket-edit
expectation; subsequent run exposed stale fake quote, corrected in fixture. Broad
P2 discovery was interrupted before results; no full-P2-suite pass claimed.
Actual six retained live initial signal snapshots from Oct8 now parse and pass
first-delivery gates in offline chronology replay (4NEW,2firstEDIT). No historical
orders sent, no claim all six would pass risk/fill checks. Saved private artifact:
data/p2/reports/parser_fix_replay_20261008.json. Earlier today controller was
connected but rejected messages; runtime connection alone was not trading success.

No real broker/order/start/stop/recovery command run for this fix. Owner must stop
old foreground controller, wait for prompt, then start ONE controller and check
controller_version=message-delivery-2 / parser_version=gold-explicit-1.4.2.
No new consent, .env changes, LLM/API installation, sizing or risk changes.
Both ICMarkets and Exness example blocks preserved. Detailed restart/test commands
and changed functions:docs/p2_message_delivery_fix_20261008.md; daily guide:
docs/p2_demo_operator_guide.md. Next: observed fresh-signal and management acceptance
under existing2.1/2.2. Phase3 prospective data and later ML plan remain unchanged;
this repair is not ML delivery or a declaration of operational acceptance.

## Clear demo start/stop/restart guide — 8 October 2026

Rewrote docs/p2_demo_operator_guide.md as the current operator manual: terminal
setup,one continuous trading start command,status interpretation,graceful stop,
full no-exposure shutdown using deliberate MT5 close/cancel actions,normal restart,
read-only resume after faults,reports and separate optional research collection.
Old development notices no longer obscure operating steps; history remains here.
Explicit:stop does not close positions/cancel pending orders;resume does not start
trading;start only after recovery PASSED;never run duplicate controllers or delete
ledgers to clear faults. Full guide includes copyable PowerShell commands.
Documentation-only:checked CLI/run_control implementation,no runtime changes,
no status/start/stop/recovery/close/cancel commands run,no tests rerun. P1,settings,
.env and saved approvals unchanged. Development plan and next step unchanged.

## Actual prospective broker data verified — 8 October 2026

Phase3.2 actual read-only acquisition/assembly now run successfully after owner
opened MT5. Saved1291 pages,796425ticks,4598 assembled M1bars,12230946bytes;
370empty pages include closures. Actual ticks Oct5 04:01:30.476–Oct8 11:44:58.904
Asia/Dhaka. Checkpoint Oct8 11:45; original Oct4–14 registration unchanged.
Relative alignment2756/2756 minutes matched atzero offset; absoluteUTC unverified.
35independent setups:20with decisions,14none,1pending;59decision points,
18resolved comparisons across8setups,41censored. PRE48rows/12resolved/6setups;
POST11rows/6resolved/5setups(overlap). Hindsight gross labels,not dollars/winrate.
No deployable ML conclusion,new fits,orders or demo policy changes.
CLI fixes: safe saved cause/checkpoint/recovery printed on failure;constructor
failure persisted;collect --batches supports bounded catch-up without watch sleeps.
19collector tests pass (6new). Sandbox temp-directory/MT5 access failed; fake tests
and actual read-only collection succeeded outside sandbox. Not a requirement for
owner administrator rights. All output hashes,59IDs and chronology inspected.
ALREADY RUN: collect --pages12 --batches120 --hours0.166667 (exact syntax in guide),
p2_prospective_dataset and p2_prospective_market status. State caught-up
WAITING_FOR_CLOSED_PAGE,error null. This task left no background collector running.
NEW owner ongoing action:existing watch --hours8 in separate terminal;registered
window ends Oct14 00:10 Dhaka. No re-registration/re-download of saved pages needed.
Full results,all commands,functions,failure meanings and phase/subphase table:
[p2_prospective_verification_20261008.md](p2_prospective_verification_20261008.md).
Changed:services/p2_prospective_market.py failure_code/failure_summary/worker/main;
tests/test_p2_prospective_market.py. Saved report:data/p2/reports/prospective_dataset/
index.html;inspection_20261008.json;source under data/p2/market/prospective_exit_v1/.
No .env/dependency/risk/sizing/approval/P1 changes. Both broker blocks preserved.
NEXT existing3.2:continue registered window,refresh/review resolved coverage at end,
not another prep module or model search on8setups. 2.1/2.2 operational demo evidence
continues independently;4.1/4.2 old bounded experiment done;5–9 conditional/pending.

## Prospective exit dataset assembler — 7 October 2026

Phase3.2 assembler implemented: committed page-prefix snapshots,earliest candle
versions without retroactive warmup gap repair,registered-window-only causal
setups,fixed120-minute reservations,relative alignment gate,full-horizon maturity,
existing pre/post-TP1 close/HOLD labels with cross-page censoring. Decisions and
outcomes separate; actual retrieval timestamps preserved; no live-receipt claim.
Immutable content-addressed snapshots append with source growth; old snapshots
preserved. No new splits/training/ML promotion or changes to frozen exit rules.
ACTUALLY RUN: python -m trading_app.services.p2_prospective_dataset
Real source status REGISTERED,zero pages/ticks; report WAITING_FOR_SOURCE_DATA,
zero decisions/labels/orders/fits. Report/cache/output hashes verified. This is
not a new financial result; previous four-fit conclusion unchanged.
56 tests passed:12 new assembler+18 dynamic exit+13 collector+13 market features.
Separate synthetic27 pages/8100ticks produced27 decisions (7pre,20post),27resolved;
alignment stubbed only in this synthetic integration fixture,not broker evidence.
No fake data joined real source. No MT5/Telegram calls,controller restart/orders,
.env/risk/sizing/approval changes. P1 work and recorded next step preserved.
Report:data/p2/reports/prospective_dataset/index.html; immutable snapshots beneath.
Functions/files: p2/prospective_dataset.py load_pages/select_registered/assemble/
build/render;services/p2_prospective_dataset.py;test_p2_prospective_dataset.py;
docs/p2_prospective_dataset_protocol.json. Exact commands,tests,failures and full
phase/subphase table: [p2_prospective_dataset.md](p2_prospective_dataset.md).
ALREADY RUN saved status: python -m trading_app.services.p2_prospective_market status
NEW owner action (not run here): existing read-only collector watch --hours8 with
MT5 connected; see guide for exact syntax. No re-registration required.
NEXT Phase3.2 actual-source verification: collect then assemble,inspect alignment/
coverage/resolved episode counts. No further generic prep module before real data.
2.1/2.2 operational acceptance remains;4.1/4.2 old bounded experiment complete;
5–9 conditional/pending. Collection/assembler code complete; real evidence pending.

## Prospective exit market collector — 4 October 2026

Phase3.2 prospective acquisition implemented: fixed future ten-calendar-day window,
closed5-minute tick+M1 pages,180-minute bar warmup,hash/checkpoint verification,
resume,retry,coverage flags,resource caps and bounded read-only watch process.
Reuses BrokerHistory/BarSource; no Telegram/P1 joins or trading functions.
Actual local registration: October4 00:10 to October14 00:10 Asia/Dhaka,
2026 (UTC Oct3 18:10 to Oct13 18:10,end exclusive). Real status REGISTERED,
zero pages/ticks: no MT5 connection or actual collection started this turn.
20 unique tests passed (13 new collector +7 bar source);13 rerun after worker
error handling change. Synthetic save/outage/resume verified3 pages/900 ticks
and archive hashes; synthetic evidence is separate, not broker/training data.
No new research fits or orders; prior four-fit result unchanged. No .env/risk/
sizing/approval changes, controller restart or current-health claim. P1 preserved.
ALREADY RUN: python -m trading_app.services.p2_prospective_market register
and python -m trading_app.services.p2_prospective_market status
NEW owner command, separate terminal, read-only NOT demo trading:
python -m trading_app.services.p2_prospective_market watch --hours 8 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
Ctrl+C stops only collector;restart same command resumes. One watch owner only.
Registration is idempotent,does not slide dates. Eight-hour default watch/24h max;
ends at fixed window/budget. PC/MT5/internet required;no auto-start/background task.
Source/receipt times separate;retrieval not invented live receipt;empty/gappy paths
are unknown. Complete page is not complete exit episode or training readiness.
Files: p2/prospective_market.py register/inspect/collect/compact;
services/p2_prospective_market.py bounded worker/watch;test_p2_prospective_market.py.
Runtime:data/p2/market/prospective_exit_v1/plan.json,manifest.json,pageNPZs.
Full explanation,commands,test results,failures and phase table:
[p2_prospective_market.md](p2_prospective_market.md).
NEXT development3.2: prospective exit assembler using registered archive and frozen
setup/feature/label rules,alignment and cross-page validation,causal decision/label
separation. Can build offline while data accumulates. Operational2.1/2.2 observed
demo acceptance remains;4.1/4.2 prior bounded run complete;5–9 conditional/pending.
No ML promotion or repeat tuning on the old12 evaluation setups.

## Bounded dynamic-exit ML experiment — 3 October 2026

Phase3.1/3.2 saved-data reconciliation and first Phase4.1/4.2 dynamic-exit
experiment completed: four actual fits, Ridge and depth-two tree per pre/post-TP1
stage. Independent broker-only 855 decisions/317 setups; no VIP or P1 joins.
Training uses known labels only, equal episode weights and train-only scaling;
validation selects Ridge beforeTP1/tree afterTP1. Sequential first-close replay
avoids repeated-row profit counting. All policies share resolved comparison sets.
Evaluation12/71 setups usable (59 unknown): selected mean gross advantage vs HOLD
+0.5536 ATR per original allocation; close-first baseline+0.5444. Selected better7,
worse2, tied3 versus HOLD; these are NOT profitable/losing trade counts. No dollars,
net account result or deployable ML edge established. Previously inspected history.
Fixed four-fit experiment closed without promotion or further parameter search.
31 tests passed (13 new +18 dataset). Build actually run;855 unique predictions,
1902 episode-policy records and hashes inspected; repeat cache verified, no new fits.
No MT5/Telegram calls, trading start/stop/orders, .env/risk/sizing/approval changes.
Both broker .env.example blocks and unrelated P1 changes/next step preserved.
ALREADY RUN: python -m trading_app.services.p2_exit_baselines
Report:data/p2/reports/exit_baselines/index.html. Repeats use verified cache.
Tests: python -m unittest discover -s tests -p test_p2_exit_baselines.py -q
and python -m unittest discover -s tests -p test_p2_dynamic_exit_dataset.py -q
Files/functions: p2/exit_baselines.py validate/weights/metrics/fit_candidates/replay/
build/render; services/p2_exit_baselines.py; test_p2_exit_baselines.py;
docs/p2_exit_baseline_protocol.json. Full explanation, limitations, commands,
failures and all phase/subphase statuses: [p2_exit_baselines.md](p2_exit_baselines.md).
NEXT operational2.1/2.2: observed provider-management demo reconciliation with
existing reports. Next development3.2 prospective component: bounded independent
broker-only exit-decision/quote coverage using existing collectors; no new tuning
on the same12 evaluation setups. 5.1/5.2 not activated;6–9 pending/conditional.
No need to restart a running controller for this isolated research implementation.

## Offline workflow acceptance matrix — 3 October 2026

Phase2.3f finite offline package implemented and run:33/33 fixed scenarios pass,
including3 new full message-entry-management-restart sequences;8/8 report tests
also pass (41 unique checks this turn). Two UNSUPPORTED cases verify rejection,
not implementation: explicit simultaneous hedge and future-price continuation.
One repeatable report command, isolated fake-broker worker, blocked native clients/
network, source fingerprint and failure/skip/stale-success protection. Saved JSON
inspected against current source. OFFLINE_ACCEPTANCE_PASSED; actual orders0;
operational_acceptance=PENDING. Existing513-signal financial results unchanged.
ALREADY RUN: python -m trading_app.services.p2_workflow_acceptance
Report:data/p2/reports/workflow_acceptance/index.html. Optional integrity tests:
python -m unittest discover -s tests -p test_p2_acceptance_matrix.py -q
Files/functions: p2/demo/acceptance_matrix.py (fixed cases/summary/render),
services/p2_workflow_acceptance.py (isolated runner/fingerprint/report),
tests/test_p2_acceptance_sequences.py and test_p2_acceptance_matrix.py.
Full results, commands, failure meanings and phase/subphase accounting:
[p2_workflow_acceptance.md](p2_workflow_acceptance.md).
No production execution changes, broker/Telegram connection, controller restart,
orders, .env, sizing/risk/approval changes or model training. P1 preserved.
NEXT operational2.1/2.2: observed dynamic-demo reconciliation with existing reports;
33 fake cases do not replace10 active-market-date/target10 completed-pair evidence.
Next development3.1/3.2: reconcile causal dynamic-exit dataset/readiness from eligible
saved data while observation accumulates. Phase4 remains bounded/conditional;
5–9 pending. Supported-policy offline package complete; no broad claim that all
channel workflows are supported. Current runtime health was not inspected.

## Native group admission connected — 3 October 2026

Phase2.3e: native_groups.py now joins verified native/engine ownership evidence,
calculates monetary risk/margin through broker APIs and reserves both allocations
before a native send intent. Single-pair limit and signed settings preserved.
Controller reconciliation/status exposes group_reservations. Accounting errors
block entry readiness without independently disabling valid close/SL management.
Price refresh between allocations preserved; protected contract fields stay bound.
Read-only resume can retire reservation-backed NOT_SENT allocations, never an
unknown persisted native attempt. It reconciles groups before clearing the halt.
Legacy exposure without a group store remains on existing ownership/management
checks; the next admitted new pair creates the store. No migration/start performed.
209 unique targeted tests passed (14 new adapter tests); relevant recovery suites
rerun after final changes. Includes pending/replacement/continuous/recovery cases,
pre-send disk failure, partial pairs, repricing and close/runner protection.
No actual MT5/Telegram connection, orders, downloads, controller restart, model fit,
.env or size/risk/approval edits. Historical results unchanged. P1 preserved.
ALREADY RUN: python -m unittest discover -s tests -p test_p2_native_groups.py -q
Full ten-module test command, functions/files, start/status/stop/report commands,
failures and phase accounting: [p2_native_group_admission.md](p2_native_group_admission.md).
Code: p2/demo/native_groups.py; hooks in native_broker.py/controller.py; reservation
state support in group_reservations.py; read-only recovery in engine.py/run_control.py.
NEXT existing2.3f: complete approved-policy sequence/fault acceptance matrix with
explicit unsupported hedge/conditional cases.2.1/2.2 observed dynamic acceptance
still pending;3.1/3.2 preserved;4 bounded ML and5–9 remain pending/conditional.
Simultaneous hedge/add-on execution remains disabled. Next operator controller
start loads this code; do not start a duplicate process. No current health claim.

## Durable group reservations — 3 October 2026

Phase2.3e: durable original/hedge/add-on reservation component implemented, with
account/settings/request binding, two-allocation atomic reservation, gross risk/
margin/equity gates, UNKNOWN retention and verified per-leg release. Single-group
default; explicit synthetic two-group experiment only. No controller wiring or
extra demo execution enabled. Stop tightening retains original risk until closure.
20 new tests +14 management regression tests passed. Native fake integration:
TP1 close + runner SL to entry, ledger reload, TP2 lost acknowledgement and verified
history recovery without resend. Selftest eight invented steps PASS, no orders.
ALREADY RUN: python -m trading_app.services.p2_group_reservations_selftest
Report:data/p2/reports/group_reservations/index.html (SYNTHETIC ONLY).
Tests: python -m unittest discover -s tests -p test_p2_group_reservations.py -q
and test_p2_workflow_execution.py via the same unittest command.
Functions/files: p2/demo/group_reservations.py (reserve/reconcile/exposure),
services/p2_group_reservations_selftest.py, tests/test_p2_group_reservations.py.
Full results, limitations, commands and phase accounting:
[p2_group_reservations.md](p2_group_reservations.md).
No MT5/Telegram connection, actual orders, controller start/stop, training, .env,
size/risk/approval changes. Historical study results unchanged. P1 work preserved.
NEXT existing2.3e: native evidence/admission adapter with broker-calculated risk/
margin, then2.3f full controller sequences. Production must validate normalized
proofs; this component is not a complete broker adapter or an order authorization.
2.1/2.2 observed dynamic acceptance remains;3.1/3.2 preserved;4 bounded ML pending;
5–9 pending/conditional. Extra exposure remains disabled.

## Controlled overlap scenario comparison — 3 October 2026

Phase2.3e research slice implemented: five rules at10/60/120s across all513 VIP
signals /4,008 messages /19,218,796 saved ticks, June26–September24 UTC (90days).
New service p2_controlled_scenarios, two controlled portfolio policies, shared gross
risk reservations and report. 26 tests passed (12 new,14 existing). All15 runs have
one decision per signal and peak reserve <=$50. No ML, downloads, broker connection,
orders, controller restart, .env, sizing, approvals or demo-policy changes.
Losing-only replacement net: $390.06/$365.62/$257.20; opposite replacement:
$375.84/$293.61/$291.89. Hedge/add-on gains are small/inconsistent; only1–3 extras
per run under shared cap. These are capital-unconstrained FIXED-exit comparisons,
not funded returns or tests of the new contextual close/SL workflow.28–35 accepted
paths/run retain coverage uncertainty; no conservative automatic-promotion candidate.
ALREADY RUN: python -m trading_app.services.p2_controlled_scenarios
Report:data/p2/reports/controlled_scenarios/index.html; no need to rerun unchanged.
Tests: python -m unittest discover -s tests -p test_p2_controlled_scenarios.py -q
Full changed functions, results, exact run/status/stop/report commands, failures and
phase/subphase accounting: [p2_controlled_scenarios.md](p2_controlled_scenarios.md).
Protocol: [p2_controlled_scenarios_protocol.md](p2_controlled_scenarios_protocol.md).
NEXT remains planned2.3e: durable original/hedge/add-on reservations and integrated
fake-broker replay of close/SL updates, partial failures and recovery; do not enable
extra execution from historical ranking.2.3f full sequence acceptance and2.1/2.2
observed dynamic acceptance remain.3.1/3.2 preserved;4 bounded ML still pending;
5–9 conditional/pending. P1 latest state and all unrelated edits preserved.

## Expanded direct management connected — 3 October 2026

Phase2.3c/d implementation: controller now routes supported expanded close/SL/TP
instructions through owned-allocation binding and frozen per-target actions.
Unambiguous numeric SL corrections use the new receipt; TP1 runner protection
requires actual verified TP/bot closure. Existing native approval, risk, quote,
geometry and no-widening checks remain. Explicit hedges are blocked pending2.3e;
conditional future-price continuations remain context-only, not enabled.
142 targeted tests passed, including14 new end-to-end fake-broker cases. Fault
checks cover partial close/crash, lost acknowledgement, no duplicate sends and
frozen ticket changes. Actual saved audit regenerated:122 interpreted receipts,
1 historical journal-confirmed action,0 corroborated by current saved evidence;
this is manual-review availability, NOT acceptance or a new trading outcome.
No MT5/Telegram connection, controller restart, actual orders, model fit, .env,
size/risk/approval changes. Both broker blocks and unrelated P1 work preserved.
Functions, files, exact commands and full phase accounting:
[p2_context_execution.md](p2_context_execution.md).
ALREADY RUN: `python -m trading_app.services.p2_management_audit`; report:
data/p2/reports/management_audit/index.html (now includes per-allocation outcomes).
Existing approved management policy uses new code on NEXT controller process;
no duplicate controller and no automatic restart by agent. Status exposes
management_workflow_version=CONTEXT_MANAGEMENT_1 when enabled. Existing halt
reconciliation instructions still apply. See p2_demo_operator_guide.md.
NEXT planned2.3e: hedge/add-on groups and aggregate risk policy before activation;
then2.3f full sequence acceptance and2.1/2.2 observed demo acceptance. Conditional
price triggers remain an explicit acceptance gap. Phase3 preserved; bounded
Phase4 ML follows operational repair; Phases5–9 pending/conditional. P1 unchanged.

## Owned-allocation binding implemented — 3 October 2026

Phase 2.3b: read-only ownership adapter, per-allocation selector and durable frozen
instruction targets implemented in p2/demo/workflow_binding.py. workflow.py now
retains edit time. New p2_workflow_binding_selftest command/report and 21 tests.
Full functions, commands, limitations and phase/subphase accounting:
[p2_workflow_binding.md](p2_workflow_binding.md).
Validation actually run: 72 targeted tests passed (21 new + 25 workflow + 26
management execution); six invented report examples passed; saved 227-message
replay still matches 227 reviewed expectations, including unresolved cases.
No real account inspection, MT5/Telegram connection, orders, ML or trading restart.
The adapter is NOT wired into the controller yet. Bound targets require fresh
execution preflight; no changed size/risk/approval/.env settings or broker blocks.
Command ALREADY RUN: `python -m trading_app.services.p2_workflow_binding_selftest`.
Report: data/p2/reports/workflow_binding/index.html (SYNTHETIC ONLY, not P/L).
NEXT within plan: 2.3c/d expanded controller close/amend integration, per-target
outcomes and restart reconciliation; then 2.3e hedge/add-on portfolio limits,
2.3f integrated sequence acceptance and 2.1/2.2 observed operational acceptance.
Phase3 preserved; bounded Phase4 ML deferred behind these repairs; Phases5–9
pending/conditional. P1 and unrelated changes preserved. Existing demo command
continues the narrower policy; no current running/account state was inspected.

## Contextual workflow replay implemented — 2 October 2026

Revised Phase 2.3a/b offline slice implemented: typed intent grammar, durable
channel-idea ledger, explicit replies/side baskets, hedge context, conditions and
later corrections. New files: p2/signals/workflow.py, services/p2_workflow_replay.py,
tests/test_p2_workflow.py. Full functions, commands and phase accounting:
[p2_context_workflow.md](p2_context_workflow.md).
Actual saved Oct1–2 replay: 227 messages / 32 complete ideas; 227 reviewed expected
checks pass, including unresolved cases. 28 operations need unambiguous trade
context; 10 side/basket operations need actual owned-position evidence. No broker
links, orders, new downloads or model fits. 99 targeted tests passed (25 new).
Known-case replay is not unseen-language accuracy, live acceptance or profit proof.
Source edit chronology is preserved; receipt times are not invented.
Command ALREADY RUN (no need to repeat):
`python -m trading_app.services.p2_workflow_replay --input data/p2/reports/message_review_20261002.json --expectations data/p2/reports/workflow_expected_20261002.json`
Report: data/p2/reports/workflow_replay/index.html. Private exports stay ignored.
No controller integration/restart, risk/size/approval/.env change; both broker
blocks preserved. Existing demo command still runs the narrower existing policy.
NEXT within plan: finish 2.3b actual owned-allocation binding/frozen baskets, then
2.3c/d guarded close/amend integration and reconciliation. 2.3e hedge/add-on risk,
2.3f execution sequence acceptance, 2.1/2.2 observed operation remain pending.
Phase3 preserved, Phase4 bounded ML deferred; Phases5–9 pending/conditional.
P1 and all unrelated dirty work preserved. See linked document for exact tests,
limitations, retention/deletion handling and start/status/stop instructions.

## VIP workflow review and revised next implementation - 2 October 2026

Reviewed all227 accessible text/caption posts for Oct1-2 through18:18:30 Dhaka
(retrieved18:20:43;3pages reached start boundary):160 yesterday,67 today. Three
non-text media bodies not inspected.32 complete signals,17 recognised management,
16 claims,162 other/unsupported; not an accuracy score or162 missed commands.
Actual sequences require side/basket management, reply-specific closes, conditional
multi-message instructions, later corrections and explicit simultaneous hedges.
Existing one-pair/opposite-replacement semantics cannot reproduce this workflow.
Owner approved stop; confirmedSTOPPED18:20:10, no positions/pending at that snapshot.
No trades/settings/runtime changes, ML or restart by agent. Remains stopped.
Full findings, finite deliverables and commands:
[p2_channel_workflow_review_20261002.md](p2_channel_workflow_review_20261002.md).
Private all-message report:data/p2/reports/channel_workflow_review/index.html.
NEXT:2.3a/b typed context/intent ledger and reviewed full-sequence replay;then2.3c/d
management execution, new2.3e hedge/basket risk and2.3f sequence acceptance before
2.1/2.2 operational completion. Existing Phase3 preserved;Phase4 research deferred
behind these operational gaps. Phases5-9 pending;P1 preserved. Constrained language
model interpretation is an evaluation candidate, not activated/trained/assumed
accurate; explicit commands never wait for predictive ML. Existing limits unchanged.

## Filled pending-order history repair - 1 October 2026, 00:54 Dhaka

Latest failure was P2_DEMO_RECONCILIATION_REQUIRED at September30 17:09:39 Dhaka,
after owner had restarted at15:08:56. Distinct from the identical-edit repair.
Two BUY LIMIT4181 orders filled; Exness history changed magic/SL/TP/expiry to0 and
type_time toGTC. Old verification incorrectly required resting-order fields after
fill. Exact opening deals retained strategy magic26091801 and confirmed ownership.
Those two trades later hit broker TP4185/4195: +$4/+14, actual read-only deal evidence.

Implemented pending.verify_filled_limit_order and state-specific native limit_evidence:
filled headers permit observed cleared metadata only; exact order/deal/position,
side, volume and live SL/TP validation remain. Resting and canceled orders retain
strict original contract checks. Added five broker-shaped regression tests including
no-deal/wrong-magic/missing-live-stop/changed-contract rejection.134 targeted tests
passed in17.398s. Before repair the real-shaped fill test failed reconciliation.

Actually ran read-only resume after repair: P2_DEMO_RESTART_CHECK_PASSED at
2026-09-30T18:54:06Z;12attempts reconciled, balance/equity449.08, zero open/pending,
halt cleared,0orders sent. Controller not started. Existing approvals/risk/P1 work
preserved. No .env change. Run only the regular p2_demo_run run command; recovery
already done. Full instructions: p2_pending_expiry_recovery.md (latest notice).
This is Phase1.2 pending-lifecycle repair; dynamic acceptance2.1-2.2 remains pending,
Phase4 research next unchanged. Tests do not establish error-free broker operation.

## TP2 follow-up - 30 September 2026, 14:59 Dhaka

Inspected actual saved VIP TP2 close receipt at 14:56:03.945 Dhaka. Wording was
understood as CLOSE allocation 2, but decision P2_MANAGEMENT_PRE_SESSION_OR_REVISED
blocked it because an identical EDIT arrived 32 microseconds later. Controller
status still showed started_at 08:31:35 UTC: the existing process had not loaded
repair 11a5441. This is the same revision-guard defect, not language ambiguity.
At the 08:59:33 UTC snapshot one runner was open, SL at entry4201.969, TP4186.
No close or restart was issued by the agent; no claim about subsequent exposure.
Added a specific TP2-after-confirmed-TP1 fake regression with NEW+identical EDIT
and repeat delivery: all26 management execution tests passed in7.464s. Earlier
100-test repair result remains separate. No additional runtime change needed.
Owner must restart once to load11a5441; restart does not replay the old TP2 close.
That existing position requires an explicit owner decision/manual close if an
immediate exit is wanted. Do not silently reroute stale messages into orders.
Phase2 dynamic operational acceptance remains pending. Research plan unchanged.

## Missed TP1 instruction repaired — 30 September 2026

Actual live close-TP1 receipt at 14:42:19 Dhaka parsed correctly but was blocked by
an identical-content EDIT arriving in the same batch. Separate 14:42:36 "Move SL
back to entry" wording was unsupported. Repaired management-only revision check
and wording; changed content/link/removal still blocks, EDIT alone never executes.
The broker later closed TP1 at 14:51:01 for +$4.97 and the existing controller
confirmed runner SL moved to actual entry 4201.969, TP2 4186; one runner remained
at inspection. Agent sent no orders and did not stop/start the running controller.
Restart once to load code; old instructions are not replayed or redirected to TP2.
Full evidence, functions, test command and start/status/report instructions:
[Management receipt repair](p2_management_receipt_fix_20260930.md).
100 targeted offline tests passed in 15.823s, including five new tests.
This is Phase2.3b/c repair;2.1–2.2 dynamic acceptance remains pending. Phase4 research
next step unchanged. No .env/sizing/risk changes; unrelated P1 work preserved.

## Restart recovery passed — 30 September 2026, 13:36 Dhaka

Agent actually ran read-only `p2_demo_run resume` with the existing terminal path.
Result: P2_DEMO_RESTART_CHECK_PASSED, saved halt cleared, zero open positions and
pending orders; balance/equity $404 at 07:36:12 UTC. Six tracked attempts reconciled,
two partial pairs recovered; existing loss budget preserved. No orders sent.
This supersedes the previous blocked snapshot; it does not establish permanent
Windows clock health. Owner starts the controller separately.

Previously requested dynamic management was not activated locally. Agent ran
`python -m trading_app.services.p2_demo_run adopt-management` and received
P2_MANAGEMENT_POLICY_SAVED (zero orders, existing sizing/risk unchanged).
No need to repeat either successful command. From the activated VS Code terminal:
`python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Use another terminal for `python -m trading_app.services.p2_demo_run status`.
No controller started by agent. No runtime code changes or tests; operational
recovery and policy-saving commands verified. Phase4 bounded exit research remains
next; dynamic operational acceptance still requires observed demo operation.

## Restart blocker changed — 30 September 2026, 13:02 Dhaka

After terminal restart, actual read-only recovery connected to MT5 but returned
P2_DEMO_SOURCE_TIME_FUTURE at quote_guard.py:38. Three read-only quote probes showed
broker timestamps0.504–0.680seconds ahead; two Cloudflare clock probes showed the
PC1.073/1.073seconds behind (third probe failed). Windows Time is STOPPED.
Start-Service W32Time failed for lack of Windows administrator rights, not Codex
approval rejection. Owner asked to run in Administrator PowerShell:
`Set-Service W32Time -StartupType Automatic`, `Start-Service W32Time`, then
`w32tm /resync /rediscover`. Await result, verify clock and retry read-only resume.
Do not weaken quote clock checks or claim recovery/current account health. No
orders, controller start, code/risk change or tests. Saved halt remains. Phase4
bounded research stays next after resolving this operational blocker.

## Restart diagnosis — 30 September 2026, 12:51 Dhaka

Owner's12:44 startup log points to p2_demo_run.py's existing durable-halt check;
no new order submission occurred. Agent actually ran read-only `p2_demo_run resume`
with the saved MT5 terminal path, inside and outside the sandbox: both returned
P2_MT5_CONNECTION_FAILED at quote_capture.py:62. Windows reports terminal64.exe
running/responding at the expected path, but this does not prove API connectivity.
Halt remains; no current exposure/balance conclusion, no recovery success, no
controller start or orders. Asked owner to restart MT5 and confirm the Exness demo
connection before one more read-only recovery. See data/p2/reports/demo_restart.json.
No code/settings/plan change or tests needed. Phase4 bounded exit experiment remains
the saved development next step; this operational blocker takes priority meanwhile.

## Dynamic exit dataset — 30 September 2026 (latest)

Phase3.1/3.2 protocol/builder completed and run:855 rows,258 resolved gross proxy
labels,597 unknown,from2708 audited independent broker setups.47 tests passed.
Guide/results/commands/function map/full phase table:
[p2_dynamic_exit_dataset.md](p2_dynamic_exit_dataset.md).
Next4.1/4.2 bounded baseline/ML comparison; no trading or training was run here.
No .env or P1 changes. An existing demo does not need restarting for this change.

## Dynamic management audit — 29 September 2026 (latest)

Phase2.1/2.2 saved instruction/action/lifecycle report and optional 60-second
watcher implemented;88 targeted tests passed. Actual report:119 supported receipts,
zero dynamic actions, policy not adopted; operational acceptance remains.
Commands/functions/results/full phase table: [p2_management_audit.md](p2_management_audit.md).
One-shot audit and account report were run; no trading/recovery/activation/ML/.env
change. Next implementation:3.1/3.2 causal exit decision/outcome dataset. P1 preserved.

## Dynamic channel management — 29 September 2026 (latest)

2.3b/c/d are implemented with 243 passing targeted tests; actual dynamic demo
acceptance remains. No orders/start/recovery or policy activation were run.
Use [p2_management_execution.md](p2_management_execution.md) for the exact current
commands, functions, fresh 222-message review, halt diagnosis and full phase table.
`adopt-management` is the one-time local policy save for the next run; `resume`
must pass for the existing halt before starting ONE trading controller.
Next: operational 2.1/2.2 lifecycle review and causal exit data under 3.1/3.2.
No .env/P1/sizing/risk changes. Historical instructions below remain historical.

## Management interpretation/linking slice completed — 29 September 2026

Revised approved direction: first allocation closes at TP1 or applicable early
TP1-close instruction; after confirmed close move runner SL to actual entry.
Runner closes at TP2/stop/applicable close and follows validated amendments.
This supersedes keeping the original SL after TP1; 0.08 lot was an example,
not sizing approval. Costs deferred; no sizing/risk/.env/P1 change.

Implemented Phase2 management extension 2.3a (reviewed full-message grammar) and
2.3b linking core (exact reply or unique validated account/trade context).
These are newly named subdivisions, not previously completed unnamed packages.
`signals/management.py`: interpret, TradeContext, link. New offline service:
`services/p2_management_review.py`. Existing parser/controller behavior unchanged;
no broker execution integration, arbitrary language model or predictive ML.

Actually run: 17 new management tests +29 existing parser tests passed. Replayed
90 saved observations:12 management,10 initial signals,1 claim-only,67 other or
unsupported. All six previously identified management forms interpreted. Three
direct original-signal references; zero validated broker-position links because
historical messages do not supply active-position evidence. Saved JSON checked
for six scopes, compound close dependency, exact TP2 reply and no executable rows.
No new Telegram/MT5 connection, training, orders, controller start/stop/recovery.
Later execution halt remains to investigate; earlier recovery is not current health.

Already run: `python -m trading_app.services.p2_management_review`.
Report: data/p2/reports/management_review/index.html (JSON beside it).
Full function map, exact tests/start/status/report/stop commands, limits and all
phase/subphase states: [p2_management_interpretation.md](p2_management_interpretation.md).
No .env keys/dependencies added; ICMarkets and commented Exness blocks preserved.

Next: finish2.3b live context/audit integration,2.3c guarded persistent close/SL/TP
execution and2.3d confirmed TP1-to-runner transition. Historical/ambiguous/edited
instructions are not executable; uncertain broker actions must not be resent.
Then expanded Phase3 causal exit data and Phase4 bounded pre/post-TP1 baseline/ML
comparison. Explicit applicable provider closes never await predictive approval.
Old market-direction experiment deferred, not rewritten; phases5–9 conditional
and pending. P1 Phase1.4 assembly/context/whole-episode admission remains preserved.

## Channel management / early-exit ML review — 29 September 2026

Reviewed 90 available messages for 28 September and early 29 September Dhaka.
Confirmed early-close, partial-close, stop and target-management instructions.
Live message 14693 arrived in ~2.54 seconds but was skipped as
NOT_PARSED_INITIAL_SIGNAL. Current controller does not execute CLOSE/SL/TP
updates even when parsed. Six reviewed forms are unparsed. Proposed priority:
message interpretation + validated position/allocation linkage + deterministic
management execution, followed by separately evaluated pre-TP1 and post-TP1 ML.
User-reported two profits / $100 avoided loss are not verified; returned price
sequences do not show both examined ideas hitting original SL before TP1.
No runtime/lot changes, model training, orders, start/stop or recovery this turn.
Preserve earlier frozen ML experiment; this is a separately proposed expansion.
Full evidence, limitations, plan and file map:
[p2_dynamic_exit_message_review_20260929.md](p2_dynamic_exit_message_review_20260929.md).
Private reviewed files: data/p2/reports/message_review_20260928.json and
 early_exit_price_review_20260928.json. Next: management-event handling and replay
tests, then causal exit data and shadow comparisons. Existing runtime commands
unchanged; historical management messages must never be replayed into live orders.


## Owner-requested demo position closed — 28 September 2026

The owner explicitly requested closing the remaining open trade. Verified the
configured Exness demo account and its HMAC ledger binding, then sent one FOK
position-close request for the sole XAUUSDm SELL position, 0.01 lot. Broker
retcode 10009; closing deal 3531682202, original position 3899639926, close price
4136.502, reported closing profit $10.08, zero closing commission/swap/fee.
Broker history confirmed the exit and a subsequent query returned zero open
positions. No controller start/stop, risk-setting change, ledger reset or order
retry. This is a point-in-time exposure check, not a guarantee the controller
cannot open a later trade. No runtime code changes or tests in this operation.


## Pending expiry-rounding fix and recovery completed — 28 September 2026

A new pending order was incorrectly UNKNOWN because the broker floored expiry
from 17:03:58 to 17:03:00 Dhaka. Fixed exact-or-minute-floor validation while
preserving all other checks. Four regression tests reproduce the issue; 141
focused tests passed. Actual resume passed at 14:40:19 UTC, zero orders sent,
zero positions/pending, four tracked attempts. Status is READY_TO_START / STOPPED;
owner may start the controller normally. No controller started; no missed signals
replayed. Research priorities unchanged. Full cause, files, tests and commands:
[p2_pending_expiry_recovery.md](p2_pending_expiry_recovery.md).


## Account movement restart fix completed — 28 September 2026

Supersedes the earlier diagnosis-only notice. Added broker-evidenced, account-bound
cashflow/external-deal reconciliation in `p2/demo/account_movements.py`, used by
`NativeBroker.snapshot`; explicit read-only `recover_halt` admits new movements.
Sidecar `data/p2/demo/owner_demo/native.movements.json` preserves original ledger,
approvals and anchors. Deposits never reset gross losses; external negative deals
count. Unknown/controller-owned/changed/missing evidence still blocks. No automatic
recovery/order restart. Halt output now includes the saved cause and recovery step.

Actually run: 137 focused tests passed (12 new) across movements, native broker,
broker recovery, pending, controller, continuous and replacement tests. Real
read-only resume PASSED at 2026-09-28 04:25:32 UTC, with $390.46 balance/equity,
+$341.16 external cashflow, -$9.54 outside trading result, -$41.16 controller net,
$54.10 gross loss budget used, zero positions/pending/orders sent. Then status
returned READY_TO_START / STOPPED / last_error null. No controller started.

Owner can now run the original single start command; do NOT repeat recovery
unless a new fault requires it. VS Code existing venv, no .env changes:
`python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Check with `python -m trading_app.services.p2_demo_run status` in another terminal.
Detailed functions, tests, actual results, start/recovery/stop instructions:
[p2_account_movement_recovery.md](p2_account_movement_recovery.md).

Operational Phase 2 repair; research next remains Phase 4.1/4.2 bounded ML.
No P1, strategy, risk/lot, ICMarkets/Exness configuration or profitability change.

## Demo startup balance mismatch diagnosed — 28 September 2026

Owner's run command blocked on a durable halt. Actually ran local status and a
read-only MT5 demo account/history inspection; no orders, resume, controller
start/stop, halt clearing or settings edits. Fault is
P2_DEMO_UNRECONCILED_BALANCE_CHANGE at NativeBroker.snapshot, not a command typo.
Saved ledger starts at $100 and has three CLOSED attempts totaling -$41.16.
MT5 currently reports $390.46 balance/equity. Broker history outside this ledger
contains a +$341.16 balance adjustment and an additional trade result of -$9.54:
100 - 41.16 + 341.16 - 9.54 = 390.46. Do not infer who placed that trade.
Private, account-number-free inspection: data/p2/reports/restart_balance_inspection.json.

Cause: snapshot requires starting balance + controller-owned realized results to
match current balance within $0.02; it does not account for these external events.
Repeated run/resume cannot resolve that unsupported accounting by itself. Do not
delete/reset ledger or loss anchors. Runtime correction remains to implement:
account-bound, uniquely identified broker cashflow/external-deal reconciliation,
with explicit loss-budget treatment and tests; explain the real saved cause at
startup. No correction or test run claimed this diagnosis turn. No ML/P1 change;
Phase4.1/4.2 research remains queued behind this operational issue.

## Independent market setup/outcome dataset built — 27 September 2026

Phase 3.2 component completed: 2,708 broker-only breakout setups from saved
353,448 Exness M1 bars; fixed 120-minute reservations, chronological 60/20/20
partitions, recursive-feature interval purging and embargo. These are independent
of Telegram signals, not statistically independent samples. 2,654 valid
15-minute price targets: train 1,577, validation 532, historical evaluation 545.
Ten setups boundary-purged and 44 missing-minute targets censored. Price movement
is not net trading profit; inspected history is not an untouched final holdout.

Tick reconstruction has 66 fully resolved pairs and only 21 usable gross TP1
runner comparisons; no resolved tick pairs in the training partition. Net runner
labels remain null. Missing/ambiguous paths are unknown, not assumed losses.
This does not establish VIP profitability or train a TP1/TP2 exit selector.

Actually completed: 46 focused market tests passed (16 new); offline build;
saved artifact inspection reproducing 7,895 price labels, 40 tick-leg calculations,
all feature rows and reserved/split intervals. Zero fits/orders/live connections.
No controller start/stop, .env, demo policy or P1 changes. Runtime data stays local.

New protocol: `docs/p2_market_outcomes_protocol.json`. Implementation:
`src/trading_app/p2/market_outcomes.py` (`select_setups`, `partition`, `price_labels`,
`tick_path`, `TickStore`, `build`, `render`), service `p2_market_outcomes.py`, and
`tests/test_p2_market_outcomes.py`. Full results, function map, phase table,
failure meanings and commands: [p2_market_outcomes.md](p2_market_outcomes.md).

Already run (no need to repeat):
`python -m trading_app.services.p2_market_outcomes` and
`python -m unittest discover -s tests -p 'test_p2_market*.py' -q`.
Open `data/p2/reports/market_outcomes/index.html`; JSONL, binding, report and
inspection are beside it. Do not regenerate upstream sources or delete bindings
to evade a mismatch. ICMarkets and commented Exness example settings unchanged.

Next is Phase 4.1/4.2 bounded two-family exploratory 15-minute price-continuation
training/evaluation against baselines, not another generic readiness package.
Six candidate fits plus one selected refit, absolute cap 12; no automatic demo
promotion. TP1 runner learning still needs suitable tick/forward and cost labels.
Phase 2 prospective demo/acceptance proceeds independently; phases 5–9 remain
conditional/unstarted. Old closed protocols remain closed; no automatic P1 join.
P1's latest M1/tick outcome work and recorded Phase 1.4 assembly/context/whole-
episode chronological admission next step are preserved, not rerun.

## P1 Phase1.3 tick outcome component — 27 September 2026

Implemented the recorded next step: quote-supported two-sided paths, geometry,
waiting and stop-bounded supervision. M1 labels/features/protocol untouched.
29 new tests and152 related P1 tests passed; pip check passed; clean import has
no MT5/P2/config. Full build and separate hash inspection completed:40,117,559
quotes/64 chunks,17,207 tick-range checkpoints,34,414 two-sided path records,
2,776 hourly side seeds and7,081 surviving supervision snapshots.16 gzip shards,
about20.55MiB.40 independent raw-quote numeric/timing checks passed.
Complete paths per side:2m4,901;5m2,625;60m435;240m33. These are COVERAGE, not wins.
The report combines unsafe gap/quote/timestamp-order causes; first-day diagnostic
found287 gaps>5s and8 conflicting-timestamp rows (not a full-archive breakdown).
Waiting triggers: LONG pullback9,177/continuation9,259; SHORT9,207/9,236.
Long tick paths are sparse; retain broad199,353 M1 checkpoints rather than
requiring tick completeness for every learning row. No model/P&L conclusion.

Guide, commands and file/function map: [p1_tick_outcome_component.md](p1_tick_outcome_component.md).
Output ID: icmarkets-xauusd-tick-outcomes-v1-20260927-01.
Build finished; use inspect, do NOT rerun this ID. Tick gaps and conflicting equal-time quotes
remain censored, not losses. TICK_VERIFIED is quote support, not guaranteed fills.
No models/orders/terminal connection, sealed outcomes or P2 runtime access.
Phase1.3 M1/tick component builds are complete for bound evidence. Next coding
delivery is Phase1.4 assembly/context/whole-episode chronological admission.
Phases2–6 remain; no research plan detour. All our build processes ended.

## P1 Phase1.3 M1 outcome component — 27 September 2026

Implemented separate price-only and two-sided M1-proxy labels, stop/zone geometry,
waiting probes (established-open paths or explicit intrabar censor), and hourly
hard-stop-bounded supervision. Frozen graph protocol/features/setups unchanged.
38 new tests and123 related P1 tests passed; pip check passed. No MT5/P2/config
import in a clean CLI import. Full historical build completed:999,527 M1 bars,
199,353 broad checkpoints,398,706 side-path rows,31,920 hourly side seeds and
1,639,924 surviving supervision snapshots. All175 monthly gzip shards verified;
14 independent source-candle checks passed. Artifact approximately601MiB:
data/normalized/mt5/xauusd/decision_episode_outcomes/
icmarkets-xauusd-m1-outcomes-v1-20260927-01. Use inspect, do NOT rebuild this ID.
5m proxy complete198,544 per side;240m163,144. Missing/ambiguous labels are
censored, not losses. Waiting is mostly intrabar-censored, motivating the tick
tier without invalidating the price-only labels. All our build processes ended.

Guide, file/function map, commands and precise limitations:
[p1_m1_outcome_component.md](p1_m1_outcome_component.md).
New CLI: services.decision_episode_outcome_dataset (build/inspect).
Phase1.3 is PARTIAL: M1 code implemented; tick-verified outcomes still next within
the SAME phase. Phase1.4 assembly/fold admission and Phases2–6 remain. No model
trained or approved; no predictive/profitability conclusion. No automatic P2
data join, .env change, account switch or execution/runtime change.

Price-only targets do not require commission data. Investigating other accessible
MT5 histories is a supporting workstream, not a new prerequisite or permission
to modify P2's terminal; no additional broker source acquired in this delivery.

## Independent market features built — 27 September 2026

Phase3.1/3.2 actual build:353,448 year-span Exness M1 rows,15 causal inputs,
337,731 complete rows,274 gap resets. Not independent trades or labeled examples.
Calendar-selected8 tick pages:2,247/2,247 comparable BID OHLC minutes matched
zero relative offset across8 dates in June–September. Earlier months/absolute UTC
and complete market sessions remain unverified; raw epochs are not shifted.

Actually run:30 focused market tests passed (13 new). Offline build and saved
feature/report files inspected; hash,353448x15 shape, RSI bounds, availability
+60s and independent first300-row reproduction passed. Full trading suite not
rerun. Zero models/orders, no MT5/Telegram calls, settings/.env or P1 changes.

New protocol `docs/p2_market_features_protocol.json`; implementation
`src/trading_app/p2/market_features.py`; CLI `services/p2_market_features.py`.
Already run: `python -m trading_app.services.p2_market_features`; optional rebuild.
Report: `data/p2/reports/market_features/index.html`; features/binding/JSON beside it.
Guide, commands, function map, results and phase table:
[p2_market_features.md](p2_market_features.md).

Next research implementation: Phase3.2 explicitly versioned independent setup/
outcome dataset, using tick-covered periods for intrabar labels. No guessed
SL/TP ordering from M1-only dates, VIP/P1 join or reused inspected final holdout.
Phase2 Monday demo unchanged;4–9 remain conditional/unstarted. No new profitability
or model-readiness claim; P1 next step preserved.

## Exness year-span M1 acquisition succeeded — 27 September 2026

After owner restored MT5, actually ran the read-only market-bar collector with
--retry-failed. Saved353,448 M1 bars /6,921,694bytes. API epoch timestamps interpreted
as UTC span2025-09-26 00:00 to2026-09-25 20:57; broker clock alignment remains
unverified.312 distinct source dates, not certified market sessions. Reopened
bars.npz, verified SHA256 and reproduced manifest quality:0 invalid OHLC rows,
0 duplicate/regressing timestamps,0 outside request,274 gaps over1minute.
Gaps may include closures; no completeness claim. Inspection saved beside manifest.

Files: `data/p2/market/exness_m1_extension_v1/{bars.npz,manifest.json,inspection.json}`.
No new tests/code this turn; prior7 collector tests passed. No orders/models,
controller start/stop, .env or P1 changes. Data stays ignored, not pushed.
Do not rerun collection: existing successful archive is protected. Command actually
run: `python -m trading_app.services.p2_market_bar_extension --retry-failed --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.

This extends independent market-feature history; it does not supply old VIP
signals or tick-level exit ordering. Earlier CLOSED_NOT_READY referred to older
known sources under the frozen experiment, not impossibility of more history.
Next Phase3: verify broker timestamp/session alignment and usable coverage, then
bind an explicitly revised exploratory feature protocol; do not relabel old
inspected periods untouched test or merge P1 sealed outcomes. Phase2 Monday demo
continues separately; no new training readiness/profitability conclusion.

## Additional market-data request / P1 indicators — 27 September 2026

Owner authorized more data for eventual ML and asked what P1 already tested.
P1 EMA20/60, SMA20/60, RSI14 and causal divergence exist in the real historical
chart component; this does not establish ML benefit. MACD is explicitly deferred;
no options/gamma/GEX/chain implementation or evaluation found in searched code/docs.
No P1 training, dataset/sealed-outcome access or next-step change.

Added independent Exness M1 calendar collector with guarded demo identity,
receipt provenance, quality/hash output and original-window failed retry. Seven
tests passed. Actual initial and outside-sandbox retry both failed MT5 connection;
zero new bars/models/orders. Single Dukascopy probe returned HTTP429, not retried.
Owner asked to connect MT5. No paid API, Telegram training join or .env change.

Full evidence, file/function map and exact retry command:
[p2_additional_market_data.md](p2_additional_market_data.md). New service:
`python -m trading_app.services.p2_market_bar_extension --retry-failed --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Manifest: `data/p2/market/exness_m1_extension_v1/manifest.json`; window fixed
2025-09-26 to2026-09-26 UTC exclusive. Phase3 acquisition pending connection;
old frozen experiments remain unchanged. Phase2 demo collection remains next
operational work; no controller start/stop or settings change was made.

## Runner-exit source attempt closed NOT_READY — 26 September 2026

Phase3.1 saved-source audit implemented and run. All1,460 independent broker
archive hashes matched (189,915,953bytes;21,214,949 declared rows reconciled).
Returned June19–September22 envelope96days yields at most20 test calendar days;
VIP June26–September24 requested envelope91days yields at most19. Frozen requirement
is30 actual test market dates. No suitable known source; no outcome replay,
feature/label extraction, model fits, date changes, downloads or trading changes.

40 focused TP-exit tests passed, including11 new source-audit cases. Full P2 suite
not rerun. Hash integrity is not tick-value/cost validation. Saved audit/report JSON
inspected; protocol unchanged. P1 work, .env broker blocks and demo preserved.
Command already run: `python -m trading_app.services.p2_tp_exit_preparation --audit-data`.
Existing page: `data/p2/reports/tp_exit_preparation/index.html`; new evidence:
`source_audit.json` beside it. Functions/commands/results/full phases:
[p2_tp_exit_source_audit.md](p2_tp_exit_source_audit.md).

Phase3 current-source attempt is CLOSED_NOT_READY;3.2 dataset and4–6 ML remain
unstarted/conditional. Do not add more readiness packages or repeat this archive
without changed evidence. Next is Phase2.1/2.2 Monday demo collection/review under
existing settings and acceptance criteria. Phase7 hosting is independent of ML
success;8 multi-user and9 live release remain later. P1 next step unchanged.

## Runner-exit ML preparation registered — 26 September 2026

Phase 3.1/3.2 bounded preparation: one frozen TP1-runner CLOSE-versus-HOLD
experiment, seven causal inputs, chronological 60/20/20 splits with purge/embargo,
fixed baselines, sample/cost/promotion criteria and at most two families / 12 fits.
New protocol and chronology helpers implemented; audited features/labels and
independent dataset audit are NOT complete. Existing hold/replace v1/v2 unchanged.

Actually run: 26 preparation tests passed; offline readiness command and saved
JSON inspected. PROTOCOL_REGISTERED / NOT_READY: 18 metadata files, complete
bounded inventory, zero verified training datasets, no dataset binding or fits.
No trading changes, broker/Telegram connection, new outcome replay, controller
start/stop or .env changes. Full P2 suite not rerun for this isolated service.

Guide, commands, function map, full phase/subphase table and remaining work:
[p2_tp_exit_preparation.md](p2_tp_exit_preparation.md). New command:
`python -m trading_app.services.p2_tp_exit_preparation`; saved page:
`data/p2/reports/tp_exit_preparation/index.html`. Already run; optional to repeat.
Protocol: `docs/p2_tp_exit_ml_protocol.json`; helpers: `p2/tp_exit_preparation.py`;
CLI: `services/p2_tp_exit_preparation.py` under `src/trading_app/`.

Monday demo remains TP1/TP2 with the TP1-only observer. Immediate next Phase2.1/2.2
collection/review needs no new feature or ML readiness. Phase3 research next needs
eligible source + untouched window binding, then audited causal episodes; stop
this attempt if unavailable. Phase4-9 unstarted/conditional; Phase7 can follow
Phase2 independently of ML. P1 and its recorded next step remain unchanged.

## Daily exit review uses the existing commands - 26 September 2026

The same page now includes automatic Bangladesh-date outcomes, matched comparison
and missing-evidence totals. No new watcher or .env configuration.
See [p2_live_exit_comparison.md](p2_live_exit_comparison.md) for one normal start,
status, stop and recovery. Already run: report refresh and35 targeted tests.

```powershell
# Read-only manual refresh; controller already refreshes it automatically:
python -m trading_app.services.p2_exit_comparison
Start-Process '.\data\p2\reports\exit_comparison\index.html'
# Tests already passed; repeat only if wanted:
python -m unittest discover -s tests -p 'test_p2_exit_*.py' -q
```

Expected now:SCHEDULED/NO_MATCHED_RESULTS until Monday prospective data arrives.
STALE_STATUS means an old saved heartbeat, not verified active monitoring.
No new order/trading result was produced by these commands.

## One demo start plus automatic TP1 comparison - 26 September 2026

See [p2_live_exit_comparison.md](p2_live_exit_comparison.md) for complete procedure,
limits, tests and phase status. No new .env keys, approval or second controller.
If old code is running, Ctrl+C and wait for its prompt before the next normal start.
Connect approved Exness demo/Algo Trading in MT5. VS Code interpreter: existing
`venv\Scripts\python.exe`.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

From Monday28 September new VIP confirmed pairs are tracked: actual split TP1/TP2
versus TP1-only simulation, no extra orders. Keep PC awake/MT5/internet available.
In a second activated terminal (read-only status/report):

```powershell
python -m trading_app.services.p2_demo_run status
Start-Process '.\data\p2\reports\exit_comparison\index.html'
# Optional manual refresh; normally auto-refreshed by the controller every~15s:
python -m trading_app.services.p2_exit_comparison
# Stop, or Ctrl+C in the trading terminal:
python -m trading_app.services.p2_demo_run stop
```

Check fresh advancing heartbeat and exit_comparison_state MONITORING (SCHEDULED
before Monday). The page alone does not collect. Stop leaves native orders and
server protection in place. Restarts mark unfinished simulations UNKNOWN rather
than invent downtime prices. Detailed existing account/acceptance/recovery commands
are in the guide. Codex has NOT started/stopped demo or placed an order this turn.
Already run: report refresh ->SCHEDULED/0signals;24 targeted comparison tests and
880 full P2 tests passed. No need to repeat those tests or any policy adoption.

## TP1-only evidence rechecked - 26 September 2026

Owner requested a TP1-only comparison. Existing `both_tp1` study already closes
all 0.02 lots at TP1; no TP2 runner. Rechecked four detailed 10s ledgers against
summary counts/P&L and verified both TP1-only allocations share target/exit.
Cancelled/unfilled pending reservations are excluded from executed counts.
32 targeted tests passed (17 TP-exit + 15 timeline); no full replay or live changes.
With capped SL and losing-only opposite replacement at10s: split296 entered,
244W/52L,+$390.063; TP1-only325 entered,281W/44L,+$280.914. TP1-only wins more
frequently but nets less in all six matched stop/delay comparisons (10/60/120s,
original/capped). Funding/lifetime-risk gates excluded; zero commission/swap
assumptions. Not a current account-profit forecast or a new native outcome.

Focused report, limits, code-purpose references and exact commands:
[p2_tp1_only_comparison.md](p2_tp1_only_comparison.md). Open the existing full report
with `Start-Process '.\data\p2\reports\vip_timeline\index.html'`; choose
`cap/fixed/both_tp1/opposite_if_losing`. No need to rerun or restart demo.
No runtime/.env/approval changes; P1 preserved. Phase2.1/2.2 comparison evidence;
next remains actual demo verification, no acceptance PASS or ML readiness change.

## Current demo start and replacement policy — 25 September 2026

`LOSING_OPPOSITE_V1` EXECUTE was already saved for next run. Do not repeat adoption.
Full commands, optional modes, tests and failure meanings:
[p2_replacement_demo.md](p2_replacement_demo.md).

In VS Code select `venv\Scripts\python.exe`. If an old controller is running,
Ctrl+C and wait for its prompt before starting ONE controller:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

It runs continuously until stopped or a blocking fault; may send approved DEMO
close/open orders. No separate pending/replacement controller is needed.
In a second terminal after activation:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
python -m trading_app.services.p2_demo_acceptance
Start-Process '.\data\p2\reports\acceptance\index.html'
# Optional report refresh loop; Ctrl+C stops the watcher only.
python -m trading_app.services.p2_demo_acceptance --watch
# Stop the trading controller, or Ctrl+C in its terminal:
python -m trading_app.services.p2_demo_run stop
```

Check an advancing fresh heartbeat and `replacement_mode: EXECUTE`; a stale saved
status is not proof it is running. Stopping leaves server SL/TP and pending orders.
Use `resume` only for a saved fault and verified flat read-only recovery, as the
guide explains. No `.env` edits. Existing native settings/caps remain.

Already run: adoption (no connection/order), report refresh, CLI help,
`python -m unittest discover -s tests -p 'test_p2_replacement.py' -q` (27 passed),
`python -m unittest discover -s tests -p 'test_p2*.py' -q` (856 passed).
No new native trade or historical profitability calculation was run.

## VIP joint timeline report — 25 September 2026

Already calculated: `python -m trading_app.services.p2_vip_timeline` (513 signals,
144 comparisons, zero orders/training). Open now, no rerun needed:
`Start-Process '.\data\p2\reports\vip_timeline\index.html'`.
Detailed private report publishes under recorder lock; if a controller owns it,
view the existing report rather than start another controller or delete locks.
No .env/install/demo restart. Tests actually passed: `python -m unittest discover
-s tests -p 'test_p2_vip_*.py' -q` (70), `test_p2_tp_exit.py` (17),
`test_p2_day_audit.py` (15):102 total. See [p2_vip_timeline_analysis.md](p2_vip_timeline_analysis.md)
for exact copyable commands, report controls, results, caveats and phase status.

## TP1/TP2 full-cohort report — 25 September 2026

Already run: `python -m trading_app.services.p2_tp_exit` (30 comparisons, no orders).
View: `Start-Process '.\data\p2\reports\tp_exit\index.html'`.
Already passed: `python -m unittest discover -s tests -p 'test_p2_tp_exit.py' -q`
(17 tests) and `python -m unittest discover -s tests -p 'test_p2_vip_*.py' -q` (55).
Offline; can coexist with demo. No .env/install/restart. COMPLETE plus ML NOT_READY
is the expected measured result, not a failed command. Full demo/report commands,
limitations and phases: [p2_tp_exit_analysis.md](p2_tp_exit_analysis.md).

## VIP funded report — 25 September 2026

Already run (90 cases, no orders): `python -m trading_app.services.p2_vip_funded`.
Open without rerun: `Start-Process '.\data\p2\reports\vip_funded\index.html'`.
Already passed 55 tests: `python -m unittest discover -s tests -p 'test_p2_vip_*.py' -q`.
Offline report can run alongside demo; no .env/install/restart required. Do not
start a second controller. Full start/status/stop/watcher commands and failure
meanings: [p2_vip_funded_analysis.md](p2_vip_funded_analysis.md).

## Complete VIP analysis — 25 September 2026

`python -m trading_app.services.p2_vip_complete` regenerates the full-cohort offline
comparison from existing local data, without connecting, placing orders or stopping
the controller. Already run; no need to repeat to view its report:
`Start-Process '.\data\p2\reports\vip_complete\index.html'`.
17 targeted tests passed: `python -m unittest discover -s tests -p 'test_p2_vip_opportunities.py' -q`
and `python -m unittest discover -s tests -p 'test_p2_vip_complete_report.py' -q`.
Active source lock skips private row publication; aggregate summary still works.
No .env/dependency/start-command changes. Do not launch another demo instance.
Full instructions/results: [p2_vip_complete_analysis.md](p2_vip_complete_analysis.md).

## VIP stop cap and 90-day comparison — 24 September 2026

Owner approved CAP_BELOW_500_V1 and authorized controller stop. Implemented and
saved the signed account-bound policy; next normal run loads it. Below $500 equity,
clip an over-$50 pair-risk SL toward entry, tick-safe, freeze for both legs; at
$500+ keep provider SL and existing caps. No lot-tier activation, risk-budget reset,
existing-position modification or live overlap change. Current lots 0.01 + 0.01.
Controller STOPPED at 14:22:51 UTC, flat then; owner restarts, not a second instance.

Completed requested 90-day VIP backfill (June 26–September 24): 4,008 observations,
513 parsed signal snapshots; reused broker archive plus recent quotes, 19,218,796
bid/ask ticks. Hypothetical $100 portfolio with persistent $100 loss budget:
original SL 3 pairs / -$82.178; capped SL 8 pairs / -$57.474 (5 profitable, 3 losing).
Two/three-pair and opposite-market alternatives all tie capped one-pair; no actual
overlap survives shared risk/funding checks. Capped gross losses $95.995 leave only
$4.005 budget, explaining many later rejections. Not profitable or an all-signals
execution claim. Quote gaps, edited snapshots, current specs and zero-cost scenario
limit evidence. No ML/order submissions. Retain one-pair execution.

Full P2 regression 758 passed; final targeted study/history/account report checks
7/2/6 passed. New guide docs/p2_vip_stop_overlap.md contains commands, code purpose,
results and limits. data/p2/reports/vip_study/index.html has all decisions/leg outcomes;
source mutation invalidates detailed reports. No .env changes; both broker blocks
preserved. Next: capped VIP demo observation, then requested equity LOT schedule;
nine phases unchanged, P1 next preserved. Do not repeat completed history download.

## VIP sizing-note patch and future tiers — 24 September 2026

USE DOUBLE LOTSIZE is now recognized for VIP; current order size remains 0.01+0.01.
No .env edits. Future equity tiers are documented, NOT activated:
p2_equity_sizing_plan.md. Saved controller STOPPED; normal VIP run command applies.
59 tests ALREADY passed with `python -m unittest discover -s tests -p "FILE" -q`,
for test_p2_vip_provider.py (9), test_p2_parser.py (29), test_p2_demo_controller.py (21).
No orders/broker calls/start/stop were performed. No repeat onboarding needed.

## VIP/free comparison report — 24 September 2026

Comparison generated and inspected already; open without rerunning analysis:

```powershell
Start-Process ".\data\p2\reports\provider_comparison\index.html"
```

Optional repeat while recorder/demo is STOPPED (do not interrupt trading just
for this report). Same frozen VIP onboarding signal window, not rolling history:

```powershell
# Reuse saved quotes, no broker connection:
python -m trading_app.services.p2_provider_comparison
# Optional refresh of quote outcome coverage; read-only MT5, no orders:
python -m trading_app.services.p2_provider_comparison --download --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Assistant already ran both; no need to repeat. Source changes remove the managed
report to respect deletion/retention; regenerating requires unchanged/available
source and retained date range. An active process lock refuses publication.
Tests already run: test_p2_provider_comparison.py(8),test_p2_day_audit.py(15),
test_p2_pending_study.py(16), via `python -m unittest discover -s tests -p "FILE" -q`.
No .env changes. Details/results/limits: p2_provider_comparison.md.

## Start VIP demo — 24 September 2026

VIP-only .env is ALREADY configured; discovery/history/parsing/account inspection
and734 offline P2 tests ALREADY ran. Do not rerun onboarding or change secrets.
Controller was STOPPED; owner can start one instance in VS Code:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Second activated terminal for status/reporting:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_acceptance
Start-Process ".\data\p2\reports\acceptance\index.html"
python -m trading_app.services.p2_demo_acceptance --watch
```

If an older REPORT watcher runs, stop that watcher before these report commands.
Ctrl+C in DEMO terminal stops trading controller; in REPORT terminal stops only
reporting. Alternative stop: `python -m trading_app.services.p2_demo_run stop`.
No repeat resume/approval needed absent a new halt. Do not start a separate recorder
beside demo. Existing signed PENDING_V1/account proof remain; no new rehearsal
imposed solely by this switch. Optional offline tests(afterwards):
`python -m unittest discover -s tests -p "test_p2_vip_provider.py" -q`.
Full instructions/limits: p2_vip_switch.md. Historical VIP samples cannot trade.

## Detailed acceptance health history — 24 September 2026

One-shot report already generated; tests already run. Start the reporter below in
a SEPARATE activated VS Code terminal to record future health once per minute.
Stop any older REPORT watcher first (Ctrl+C in its terminal). One watcher only.
This does not start/stop the demo or connect to MT5/Telegram.

```powershell
.\venv\Scripts\Activate.ps1
Start-Process ".\data\p2\reports\acceptance\index.html"
python -m trading_app.services.p2_demo_acceptance --watch
```

Ctrl+C here stops reporting only. No assistant watcher was left running.
Optional one-shot/test commands (already run; stop watcher before one-shot):

```powershell
python -m trading_app.services.p2_demo_acceptance
python -m unittest discover -s tests -p "test_p2_health_timeline.py" -q
python -m unittest discover -s tests -p "test_p2_demo_acceptance.py" -q
```

8 new health tests and28 acceptance tests passed. No .env edits.
Trading start/status/stop remain in p2_demo_operator_guide.md. This reporter change
needs no demo restart, but the prior repair's restart remains due for the08:27 UTC
session observed still running. No second controller. See p2_health_history.md.

## MT5 monitoring recovery update — 24 September 2026

Owner's resume already PASSED; do not repeat it for this cleared halt.
Controller was running at08:30:04 UTC. Because it started during edits, stop it
once with Ctrl+C in its trading terminal, WAIT for the prompt to return, then
run the normal command below. Do not start another simultaneous controller.
Open this repository in VS Code using venv\Scripts\python.exe.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Second terminal: read-only health check
python -m trading_app.services.p2_demo_run status
# Only when you want to stop (alternative to Ctrl+C)
python -m trading_app.services.p2_demo_run stop
# Optional account report refresh/open
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
# Offline tests already run by assistant; rerun optional
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Final regression717 passed in35.300s. No .env edits. During a missing MT5 account
response, WAITING_FOR_MT5 / orders_enabled:false is a running collector with
entries paused, broker_retry_in_seconds shows retry timing. Healthy recovery
requires full reconciliation. HALTED remains a separate fault requiring inspection.
See p2_demo_operator_guide.md. Assistant did not start/stop/recover the controller.

## Saved restart halt diagnosed — 24 September 2026

Read-only status/log inspection: controller FAILED/HALTED since 23 September
20:55:41 UTC (24 September 02:55:41 Dhaka), P2_MT5_IDENTITY_MISMATCH from
quote_capture.py check_identity(), called during native reconciliation. Repeated
run commands hit this same persistent halt; no evidence each is a new fault.
Current implementation conflates account_info() unavailable with identity mismatch;
logs cannot establish whether the account/server changed or account info was absent.
No broker connection, resume, halt clearing or controller startup was performed.
Owner recovery: verify original approved Exness USD demo is connected in MT5,
then `python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Only after READY_TO_START use the usual run command. Resume reconciles saved
attempts and requires a flat account; it sends no orders and never starts trading.
No code change/tests in this diagnostic task. No VIP migration or settings change.
P1 next unchanged; Phase 2 remains observation/reconciliation after safe recovery.

## P2 signal decision timeline — 24 September 2026

Runbook: [p2_signal_decision_timeline.md](p2_signal_decision_timeline.md).
Already regenerated page; open `data/p2/reports/acceptance/index.html`.
Separate report terminal: `python -m trading_app.services.p2_demo_acceptance --watch`.
If its older watcher is running, Ctrl+C in that REPORT terminal and restart only
that watcher. No demo restart or second controller. No watcher left by this task.
Already run: `python -m trading_app.services.p2_demo_acceptance`;
`python -m unittest discover -s tests -p "test_p2_demo_acceptance.py" -q` (28 passed).
Current demo start/status/stop commands unchanged: [p2_demo_acceptance.md](p2_demo_acceptance.md).
No .env edits or dependencies. Times on the new table are Asia/Dhaka; raw JSON keeps offsets.

## P2 causal inputs v2 — 24 September 2026

Runbook: [p2_causal_inputs.md](p2_causal_inputs.md). Already built and inspected;
no need to rerun build or tests. Optional offline inspection in the existing venv:

```powershell
python -m trading_app.services.p2_causal_inputs inspect
```

Already run: `python -m trading_app.services.p2_causal_inputs build` and
`python -m unittest discover -s tests -p "test_p2_causal_inputs.py" -q` (15 passed).
Expected: NOT_READY with train/validation candidate bounds 248/91 below 300/100;
this is a completed assessment, not a demo-controller error. Zero labels/fits/orders.
Outputs: `data/p2/research/hold_replace_v2/`; no .env edits or dependencies.
Do not repeat history download or restart demo. All demo/report commands remain
in [p2_demo_acceptance.md](p2_demo_acceptance.md). Next is operational Phase 2,
not automatic ML tuning or another dataset expansion.

## P2 independent history — 23 September 2026

Full runbook: [p2_independent_history.md](p2_independent_history.md).
ALREADY RUN: the one `p2_independent_history download --terminal-path ...` job.
Do not repeat download; it is deliberately blocked after this attempt.
Safe optional offline inspection in the existing activated venv:

```powershell
python -m trading_app.services.p2_independent_history inspect
python -m trading_app.services.p2_ml_preparation
```

Already verified 1,460 page hashes and 21,214,949 rows. Frozen training split empty;
NOT_READY is the measured research result, not a demo failure. Tests actually run:
`python -m unittest discover -s tests -p "test_p2_independent_history.py" -q` (15),
`python -m unittest discover -s tests -p "test_p2_ml_preparation.py" -q` (14).
Earlier related `test_p2_*history.py` run passed 53 overlapping tests.
No .env/install/restart needed. All demo/report commands remain in
[p2_demo_acceptance.md](p2_demo_acceptance.md); leave a running controller alone.

## P2 offline ML preparation — 23 September 2026

Already run successfully; optional reproduction in the existing activated venv:

```powershell
python -m trading_app.services.p2_ml_preparation
python -m unittest discover -s tests -p "test_p2_ml_preparation.py" -q
```

Expected: NOT_READY with explicit missing evidence, exit 0. Actual tests: 12 passed.
Outputs: `data/p2/reports/ml_preparation/{protocol.json,report.json}`. This registers
the frozen experiment and scans metadata only; no downloads, training or orders.
No .env edits/dependencies and no need to rerun now or restart demo. Full research
runbook: [p2_ml_preparation.md](p2_ml_preparation.md). All trading/report commands
remain in [p2_demo_acceptance.md](p2_demo_acceptance.md); do not start two controllers.

## P2 acceptance page — 23 September 2026

Full commands: [p2_demo_acceptance.md](p2_demo_acceptance.md). Existing venv is active.
Keep the running DEMO terminal unchanged. In a separate activated terminal:

```powershell
# ALREADY BUILT this turn. Open the page, then keep its independent watcher running.
Start-Process ".\data\p2\reports\acceptance\index.html"
python -m trading_app.services.p2_demo_acceptance --watch
```

Ctrl+C in the watcher stops reporting ONLY. No MT5/Telegram connection or orders.
Optional one-time refresh (already run): `python -m trading_app.services.p2_demo_acceptance`.
ALREADY RUN: `python -m unittest discover -s tests -p "test_p2_demo_acceptance.py" -q` (21 passed).
Your existing demo start is unchanged and only needed if stopped:
`python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Status: `python -m trading_app.services.p2_demo_run status`; stop: Ctrl+C in DEMO
terminal or `python -m trading_app.services.p2_demo_run stop`. Do not start two demos.
No .env edits/install, policy reset or controller restart needed for this report.

## P1 setup component — active venv, use python — 22 September 2026

Owner already activated `venv`; no reactivation or interpreter prefix needed.
Open a separate VS Code PowerShell terminal from P2, at this repository root.
No `.env`, account or MT5 changes. After the build recorded in
`docs/p1_setup_component.md`, inspect (repeatable) and test:

```powershell
python -m trading_app.services.decision_episode_setup_dataset inspect --dataset "data\features\xauusd\decision_episode_setups\icmarkets-xauusd-decision-setups-v1-20260922-01" --verify-shards
python -m trading_app.services.decision_episode_setup_dataset inspect --dataset "data\features\xauusd\decision_episode_setups\icmarkets-xauusd-decision-setups-v1-20260922-01" --examples
python -m unittest discover -s tests -p "test_decision_episode*.py" -v
python -m pip check
git status --short
```

Expected: SETUP_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE,
invariant_failures=0, shard_hashes_verified=True with verification option;
targets/model_ready/training/orders/mt5/p2=False.85 related tests passed.
Build already completed:999527 bars/313826 frame snapshots/7531824 setup states,
103346 overlapping trigger transitions. Saved report and hashes inspected.
Do not rerun the creation command below with that existing ID.
Family counts are overlapping setup transitions, NOT trades or profitability.
Examples are first chronological occurrences, not outcome-selected winners.

Creation command for record only; an existing ID must be INSPECTED, not rebuilt:

```powershell
python -m trading_app.services.decision_episode_setup_dataset build --protocol "data\research_protocols\xauusd\decision_episode_build\icmarkets-xauusd-decision-episode-build-v1-20260922-01" --dataset-id icmarkets-xauusd-decision-setups-v1-20260922-01
```

The literal ID names the output folder; it is not an account identifier or secret.
Full explanation, actual counts and limitations: `docs/p1_setup_component.md`.
Older sections' explicit venv path is still valid but not needed in activated venv.

## P1 chart component: inspect the completed build — 22 September 2026

Open this root in VS Code; select `venv\Scripts\python.exe`. Use a separate terminal
without interrupting P2. No `.env` edit, MT5 account switch or new install needed.
The real build ALREADY ran. Run only inspection/tests now:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.decision_episode_chart_dataset inspect --dataset "data\features\xauusd\decision_episode_chart\icmarkets-xauusd-decision-chart-v1-20260922-01" --verify-shards
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_decision_episode*.py" -v
.\venv\Scripts\python.exe -m pip check
git status --short
```

Expected: bars999527/checkpoints199353/hourly15960; invariant_failures0;
shard_hashes_verified=True; status CHART_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE.
targets/model_ready/training/orders/mt5/p2=False.51 related tests passed in this
task. Partial status is intentional: this component does not yet include setups
or future path labels and is NOT a model-ready dataset.

Do NOT rerun this already-completed creation command with the same ID; retained
here only as an exact record of what created the output:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.decision_episode_chart_dataset build --protocol "data\research_protocols\xauusd\decision_episode_build\icmarkets-xauusd-decision-episode-build-v1-20260922-01" --dataset-id icmarkets-xauusd-decision-chart-v1-20260922-01
```

ID is simply the output-folder name, not a broker/account/API value. Inspect is
repeatable; build refuses overwrite. Full teaching/failures/function map:
`docs/p1_chart_component.md`; finite remaining phases:`docs/p1_delivery_roadmap.md`.
Keep existing dirty work. No runtime data or secrets belong in a Git commit.

## P1 protocol: inspect now; lock already completed — 22 September 2026

Use a separate VS Code terminal at this repo root; interpreter
`venv\Scripts\python.exe`. Do not interrupt P2's running terminal or change MT5.
No `.env` changes needed. The lock has already run; inspect it with:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.lock_decision_episode_build_protocol inspect --protocol "data\research_protocols\xauusd\decision_episode_build\icmarkets-xauusd-decision-episode-build-v1-20260922-01"
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_decision_episode_build_protocol.py" -v
```

Expect DEVELOPMENT_BUILD_PROTOCOL_LOCKED,20 folds, LONG/SHORT, all external-action
flags false;16 tests ending OK. Already ran27 related tests plus pip check.
The completed lock command and troubleshooting are in
`docs/p1_decision_episode_build_protocol.md`; do not rerun the immutable ID.
Next P1 is the development dataset builder, not another lock or collection command.
The P2 restart instructions below belong to that earlier P2 repair; they are not
an instruction to restart P2 for this P1 task.

## Quote-refresh repair restart — 22 September 2026

See [p2_quote_refresh_repair.md](p2_quote_refresh_repair.md). To load the repaired
code: Ctrl+C in the existing demo terminal, wait for the prompt, then run ONCE:
`python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
The saved PENDING_V1 policy persists; do not launch a second controller.
Another terminal: `python -m trading_app.services.p2_demo_run status`.
Already run: `python -m unittest discover -s tests -p "test_p2_*.py" -q` (636 passed).
Focused optional reproduction: `python -m unittest discover -s tests -p "test_p2_quote_refresh.py" -q`.
No .env edits, approval reset, ledger deletion or historical trade replay required.

## Native pending demo commands — 22 September 2026

Full runbook and already-run checks: [p2_native_pending.md](p2_native_pending.md).
- First adoption/start: `python -m trading_app.services.p2_demo_run run --pending-policy PENDING_V1 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
- Later starts use the normal run command; signed pending policy persists.
- `python -m trading_app.services.p2_demo_run status` now shows pending policy/count.
- `python -m trading_app.services.p2_demo_run stop` stops entries; broker pending
  orders can still activate until cancellation/server expiry. Positions retain SL/TP.
- ALREADY RUN: `python -m trading_app.services.p2_pending_check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`: no sends, both broker checks passed.
- ALREADY RUN: `python -m unittest discover -s tests -p "test_p2_pending_native.py" -q` (31 passed) and full P2 suite (624 passed before final focused additions).
- Owner controls restarts; never run a duplicate controller or standalone Telegram
  recorder alongside it. No .env edits/install needed. Reporter stays separate.

## Pending replay commands — 22 September 2026

See [p2_pending_entry_plan.md](p2_pending_entry_plan.md) for full commands/results.
Assistant already ran replay and597 P2 tests; repeats are optional, no .env edits.

```powershell
python -m trading_app.services.p2_pending_study --date 2026-09-21
python -m unittest discover -s tests -p "test_p2_pending_study.py" -v
```

To view the new section, Ctrl+C ONLY in the reporting terminal, then run
`python -m trading_app.services.p2_day_report --date 2026-09-21 --saved-only`
and open http://127.0.0.1:8766/. Do not restart the demo controller for this.
Use the ordinary date-free reporting command instead for automatic current-day
updates. Run one reporter at a time; no pending orders are enabled by either mode.

## Automatic report commands — 21 September 2026

See [p2_automatic_report.md](p2_automatic_report.md). No .env/install change.
Start in a SECOND terminal, alongside the existing demo controller:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_day_report --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Open http://127.0.0.1:8766/ in the browser.
# Ctrl+C here stops reporting only; demo trading is a separate process.
```

Defaults:5-minute analysis rebuild,30-second page refresh, current Bangladesh date.
Use `--date 2026-09-21` for a fixed day; `--saved-only` is offline and cannot fetch
new prices. Tests: `python -m unittest discover -s tests -p "test_p2_day*.py" -v`.
Assistant already ran a temporary HTTP check and one real read-only price refresh;
no repeat verification needed. Owner starts continuous reporting when desired.

## Daily audit commands — 21 September 2026

See [p2_daily_audit.md](p2_daily_audit.md) for the findings, assumptions and full
run/status/stop/report commands. Assistant already downloaded today's ticks and
built the report; no repeat download is needed. No .env or installation change.

```powershell
# Open the already-generated visual audit.
Start-Process ".\data\p2\reports\day_audit\index.html"
# Optional offline regeneration from saved ticks (no native connection).
python -m trading_app.services.p2_day_audit --date 2026-09-21
# Optional read-only tick refresh; do not run a second Telegram recorder.
python -m trading_app.services.p2_day_audit --date 2026-09-21 --collect --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Offline regressions, no orders.
python -m unittest discover -s tests -p "test_p2_day_audit.py" -v
```

Report publication refuses an occupied recorder lock rather than stopping the
controller. Audit generation never enables trading. Existing approved demo startup
remains in [p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Fill-confirmation repair commands — 21 September 2026

Assistant ALREADY ran read-only resume successfully and rebuilt the report.
Balance79.53, recorded loss20.47; controller STOPPED. No repeat resume needed for
this recovered halt. Owner controls startup; no .env or approval change.

```powershell
# VS Code, existing venv interpreter, project-root PowerShell:
.\venv\Scripts\Activate.ps1
# OWNER starts continuous demo execution; keep this terminal open.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In another terminal: read status or request stop.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
# Open report already refreshed by recovery:
Start-Process ".\data\p2\reports\account\index.html"
# Optional verification, already run by assistant:
python -m unittest discover -s tests -p "test_p2_fill_confirmation.py" -q
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Retained rehearsal is valid; no new rehearsal was imposed by this repair.
Fresh connected DEMO_EXECUTION/eligible quote enables qualifying signals.
If halted again, inspect the saved cause. Resume does not start collection or
send orders; open/uncertain exposures still block recovery. Never delete state.

## Monday startup halt recovered — 21 September 2026

Owner's run command refused P2_DEMO_HALTED. Inspected prior status/error history:
last session failed at2026-09-18 20:06:07 UTC with P2_MT5_IDENTITY_MISMATCH.
The check combines missing account_info and invalid demo/server/currency fields;
old evidence does not establish an account switch versus unavailable information.
Read-only resume actually passed2026-09-20 21:03:19 UTC (Monday03:03 Dhaka):
approved account/consent matched, zero attempts, open/pending positions and loss.
Existing halt cleared through recovery checks; no files manually deleted.
ONE continuous background run started21:03:52 UTC. Status21:04:27 UTC
confirmed CONNECTED_IDLE, heartbeat0.5s, no error, zero attempts; STALE_QUOTE
and fresh rehearsal pending keep orders disabled. No runtime code/settings or
.env changes; no software tests rerun for this operational recovery. Saved status
and actual native reconciliation were checked. Historical trades not replayed.
Use status before starting another instance. Future P2_DEMO_HALTED requires the
checked resume command first; it does not mean the run command is unsupported.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Recovery/logging update — 18 September 2026

Already run by assistant: full P2 tests (546 passed), targeted saved-message
parse, read-only resume, and ONE continuous background start at17:06:31 UTC.
Do not start a second instance or repeat resume while it is running. No .env edit.

```powershell
# Safe status check; does not submit orders.
python -m trading_app.services.p2_demo_run status
# Inspect content-free incident history, if any incidents have occurred.
Get-ChildItem .\data\p2\logs\errors-*.jsonl | ForEach-Object { Get-Content -LiteralPath $_.FullName }
# Only when you want to stop the background controller:
python -m trading_app.services.p2_demo_run stop
# Offline regression (already run):
python -m unittest discover -s tests -p "test_p2*.py" -q
```

CONNECTED_IDLE/RECORDING with fresh heartbeat indicates connected collection.
DISCONNECTED/RATE_LIMITED with retry_in_seconds indicates recovery, not ready
for entry. FAILED/STALE_PROCESS needs investigation. Empty error-file listing
means no incident logged by the new code, not proof the old session had none.
Normal foreground start after stopping/reconciliation remains in the operator guide.

## Windows status-write recovery — 18 September 2026

Assistant ALREADY ran checked resume and restarted ONE continuous background
worker at16:50:09 UTC. Do not run a duplicate. Current checks/stop:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
```

Tests already passed: `python -m unittest discover -s tests -p "test_p2_atomic_replace.py" -q`
(four including real Win32 lock) and `python -m unittest discover -s tests -p "test_p2*.py" -q`
(539). No .env edits. Recovered missed posts remain historical and cannot trade.

## Running background demo after startup investigation — 18 September 2026

Assistant ALREADY started one continuous background session at14:17:03 UTC.
Do not repeat run while its heartbeat is fresh. Use:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
```

Stop is for when the owner wants it stopped. Ctrl+C in another terminal has no
effect on this background process. Normal foreground run remains in the operator
guide. Read-only recovery and short diagnostic run already passed; do not repeat
unless a later failure requires it. Twenty controller tests passed. No .env edit.

## Opposite-signal review — 18 September 2026

Saved analysis already run; open without recalculating:

```powershell
Start-Process .\data\p2\reports\opposite_signals\index.html
# Already passed: two report-privacy tests, no trading calls.
python -m unittest discover -s tests -p "test_p2_opposite_report_privacy.py" -q
```

[Results and limits](p2_opposite_signal_review.md). No reversal enabled, no .env
changes. Existing continuous demo start/status/stop commands remain unchanged.
The report is invalidated when retained source data changes.

## Continuous demo commands — 18 September 2026

[Current operator guide](p2_demo_operator_guide.md) supersedes older one-hour and
persistent-stop instructions below. Existing venv; no .env change.

```powershell
# Start until stopped; can place approved demo orders. NOT started by assistant.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Use another terminal:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
# Only when a previous fault/interruption left a halt; read-only, does not start.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_account_report
Start-Process .\data\p2\reports\account\index.html
```

Resume ALREADY passed for the old Ctrl+C halt; no need to repeat for that halt.
Status now STOPPED/READY_TO_START. Optional --seconds requests bounded operation.
Tests already run: full test_p2*.py (531), final test_p2_demo_continuous.py (16).

## Demo start/stop instructions — 18 September 2026

See [P2 demo operator guide](p2_demo_operator_guide.md) for current start, status,
report and stop commands, plus weekend/Monday procedure. Runs still have a
one-hour maximum; stop/Ctrl+C creates a persistent halt requiring inspection.
Continuous operation is not implemented. The guide does not start any process.

## Entry-distance comparison — 18 September 2026

Already executed; no need to repeat the saved-data calculation:

```powershell
python -m trading_app.services.p2_entry_delay --run-id 20260916T180356Z-56750116 --entry-grid --delay 60
```

View its saved result without another replay:

```powershell
Start-Process .\data\p2\reports\entry_distance\index.html
```

Already passed: `python -m unittest discover -s tests -p "test_p2_entry*.py" -q`
(21 tests). No .env edits; use existing venv. Six caps share the same 60-second
scenario, original SL and retained sources. Does not change demo policy or place
orders. See [results, assumptions and failures](p2_entry_distance_comparison.md).

## Delayed-entry correction commands — 18 September 2026

Offline `python -m trading_app.services.p2_entry_delay --run-id
20260916T180356Z-56750116` ALREADY run (one line). It reused retained sources and
saved Exness prices; do not redownload/re-freeze. Page:
`data/p2/reports/entry_delay/index.html`. Timing migration ALREADY run through
`p2_demo_run revise-delivery` with old exact digest and publication allowance300.
Do not repeat the old-digest command. Current saved policy: 300s publication,
10s processing. No .env edit or restarted controller. Status/report remain safe.
[Full instructions, evidence and limitations](p2_entry_delay_correction.md).

## Approved demo controller — 18 September 2026

New `python -m trading_app.services.p2_demo_run approve|run|status|stop`.
Approval ALREADY saved; no repeat needed. Connected 60s check completed and one-hour
run ALREADY started 08:20:11 UTC, expiry 09:20:11 UTC. Do not launch another writer.
`status` and `p2_account_report` are safe while it runs. `stop` blocks new orders,
does not close positions, and persists until reviewed. Subsequent `run --seconds
3600 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"` may send DEMO orders
after the fresh rehearsal; this is no longer a read-only collection command.
No .env edits. [Exact commands, expected results and failures](p2_demo_controller.md).

## Native demo account inspection - 18 September 2026

`python -m trading_app.services.p2_demo_account inspect --terminal-path
"C:\Program Files\MetaTrader 5\terminal64.exe"` (one command line) is read-only;
`status` reads its saved result. Both real attempts failed connection; retry after
MT5 restart. No activation/send command exists. Page rebuild already run; tests
475 full + final 21 native passed. [Exact commands and limits](p2_native_demo.md).
Owner chooses $100 and .01+.01 lots; risk/loss limits still unapproved. No .env edit.

## Local owner report page - 18 September 2026

`python -m trading_app.services.p2_account_report` builds a saved HTML overview;
ALREADY run. Open `data/p2/reports/account/index.html` in your browser. Rebuild and
reload after a session; it is not a live monitor or an activation screen. No .env
edits or server needed. Four new tests passed. [Guide](p2_account_report.md).

## Fresh-signal demo shadow commands - 18 September 2026

New `python -m trading_app.services.p2_demo_shadow run --seconds 60` and `status`.
Use the explicit terminal path shown in [p2_demo_shadow.md](p2_demo_shadow.md).
Optional one-hour session runs instead of other Telegram/quote writers. No .env
changes or orders; proposal/preflight need not be repeated. See that guide for
commands already run, inspected real results, failures and test limits.

## Demo-core proposal and read-only preflight — 17 September 2026

New p2_demo proposal/preflight commands; neither sends orders. Proposal ALREADY
saved; real preflight failed twice with MT5 connection failure. Retry after
Exness demo MT5 is connected. 432 tests ALREADY passed. Exact commands, draft
values, failures and remaining activation work: [p2_demo_core.md](p2_demo_core.md).
No .env edit or executable demo order command yet.

## Fixed Exness stop study — 17 September 2026

New p2_stop_study freeze/collect/report commands. The 139-signal selection and
655-batch collection ALREADY ran; do not duplicate them. Open the existing
local timing report or rebuild offline. Exact commands, resume conditions,
failures and actual results: [p2_stop_study.md](p2_stop_study.md).
No .env change; 417 P2 tests passed. Demo order execution is still pending.

## Working Exness history retrieval — 16 September 2026

p2_exness_check now defaults to count-limited requests and supports --history-days.
June/August/September probes, saved-data verification and 406 tests ALREADY ran;
no need to repeat. Exact commands and limits: [p2_exness_history.md](p2_exness_history.md).
Existing live capture commands remain in p2_exness_setup.md. Older p2_history is
still ICMarkets-only pending Stage 2 integration. No .env edits or orders.

## Exness read-only commands — 16 September 2026

Exness discovery (--skip-history), 60-second paired capture and saved readiness
ALREADY ran successfully. Full history probe timed out after 60 seconds; no history
coverage established. 399 P2 tests passed. No collector remains running. Exact
PowerShell commands, expected output and pending rotation: [p2_exness_setup.md](p2_exness_setup.md).
P2 broker overrides preserve .env/P1. Legacy history/cost tools remain ICMarkets-only;
no demo order command exists yet.

## Exness plan transition — 16 September 2026

[p2_plan.md](p2_plan.md) defines the three-stage path to the first demo order.
Exness commands will be documented when stage 1 implements and verifies support.
Existing ICMarkets capture examples below remain ICMarkets-only: replacing the
server argument does not add Exness support. Do not change .env to force those
commands past validation. No demo execution command exists yet. This update ran
only document edits/checks; no new broker command or tests. Both broker config
blocks in .env.example remain unchanged.

## P2 saved-window readiness — 15 September 2026

New: `python -m trading_app.services.p2_capture readiness --run-id latest`.
Reverifies a saved capture, reports clocks/ages/connection observations, writes
`data/p2/reports/quote_readiness.json`; no broker connection. Check its run ID and
UTC times: a failed new capture can leave latest pointing to an old run. Already
ran against 20260914T215142Z-32d9901d (stale); 389 tests passed. Two current live
capture attempts failed MT5 initialization. Exact retry/status/test commands and
stop-on-bad-quotes change: [p2_capture_loop.md](p2_capture_loop.md).

## P2 rotating capture commands — 15 September 2026

New `p2_capture_loop record`, `status` and `resume` commands. Six-second real smoke,
status and 384 P2 tests ALREADY ran; no need to repeat that completed smoke. It
returned stale quotes, so check fresh MT5 prices before a new short trial. The
longer eight-hour command has NOT run. Exact PowerShell setup, short/long commands,
stop/resume behavior, expected output and failures: [p2_capture_loop.md](p2_capture_loop.md).
No .env edits. Existing command sections below remain available.

## P2 shadow entry integration — 15 September 2026

Receipt-market integration: local scenario check and 378 P2 tests ALREADY ran. Scenario remains incomplete; no collection started. Exact current test/check commands and future capture/build/check commands: [p2_shadow_market_entry.md](p2_shadow_market_entry.md). No .env changes.


## Latest P2 market-entry commands (15 September 2026)

Offline four-policy comparison, cap-2 chart build/check and 369 tests ALREADY ran.
No downloads or MT5 call; no need to repeat to view. Exact comparison/build and
failure explanations: [p2_market_entry.md](p2_market_entry.md).

```powershell
.\venv\Scripts\Activate.ps1
Start-Process .\data\p2\reports\signal_paths\index.html
# Optional repeat of successful offline validation:
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T150809Z-2ce3bb73
# Optional repeat of passing tests:
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Current chart scenario 4 is market-on-availability with cap 2.00; no money section.
Saved scenarios 1/2 remain strict-zone/touch-market, 3 is market cap 1.00. Stop
other P2 writers before replay/report commands. No .env/example edits required.


## Latest September 9 commands (13 September 2026)

Agent ALREADY downloaded six signals' windows in two batches, resumed A, replayed
both entry rules, built/checked both reports and ran 359 passing tests. Do not
redownload to view. All exact commands: [p2_september09_evidence.md](p2_september09_evidence.md).
Current chart report is A; history latest is B. Use explicit IDs.

```powershell
.\venv\Scripts\Activate.ps1
Start-Process .\data\p2\reports\signal_paths\index.html
# Optional repeat of the passing offline check:
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T150809Z-2ce3bb73
# Optional repeat of the passing software tests:
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Stop other P2 writers first. This report's unknown totals are expected findings,
not command failures. The guide explains switching to the sixth signal's report;
there is one managed report folder, so rebuilding a batch replaces its charts.
No .env edits required. Older viewing commands below refer to previous reports.


## Latest P2 dated cohort commands (13 September 2026)

Date-selected September 10 download/resume, both-policy replay, money/chart build,
offline check and 354 tests ALREADY ran. Do not repeat downloads to view results.
Exact commands and explanations: [p2_date_cohort.md](p2_date_cohort.md).

```powershell
.\venv\Scripts\Activate.ps1
Start-Process .\data\p2\reports\signal_paths\index.html
# Optional repeat of the successful offline report verification:
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T135915Z-df01da8f
# Optional repeat of the passing software suite:
python -m unittest discover -s tests -p "test_p2*.py" -q
```

`--publication-date-utc YYYY-MM-DD` on new history collect selects source UTC day
before skip/count. Resume with --run-id inherits its saved date. Stop other P2
writers before these commands; no .env/example edits required. Earlier commands
below are historical; the single managed chart output now contains this new run.


## Latest real five-signal evaluation (13 September 2026)

Agent ALREADY downloaded five newer signals' historical price windows, resumed
the same run after fixing the batch ceiling, ran both entry policies, built the
charts/money report and independently checked it. 346 P2 tests passed. Full exact
commands and chronology: [p2_expanded_signal_evidence.md](p2_expanded_signal_evidence.md).
No install or .env edits. View NOW without rerunning the collection:

```powershell
.\venv\Scripts\Activate.ps1
Start-Process .\data\p2\reports\signal_paths\index.html
# Optional offline verification (already passed):
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T131639Z-63269a25
# Optional tests (already passed):
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Stop active P2 writers before checks/replay/download. This report contains five
additional historical TP1/TP2 completions under touch-market, not actual orders.
Do not rerun the initial collect command merely to view; the saved run is complete.

## Latest P2 multi-capture commands (13 September 2026)

Agent ALREADY ran these against saved data and passed 341 P2 tests. No new
collection was run. Full future collection sequence, settings and failures:
[p2_capture_series.md](p2_capture_series.md). Existing venv; no .env edits/install.

```powershell
python -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id 20260909T173019Z-78f0b0f6 --run-id 20260912T035949Z-4426957a
python -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id 20260909T173019Z-78f0b0f6 --run-id 20260912T035949Z-4426957a
python -m unittest discover -s tests -p "test_p2*.py" -q
# View now without rebuilding:
Start-Process .\data\p2\reports\live_shadow\index.html
```

For future runs repeat --run-id in chronological order (max 24), with identical
captured settings. An old manual --assumptions file cannot override a series.
Stop all writers before building/checking. One latest managed report replaces
the preceding single/series report; raw captures remain intact. The saved example
has no eligible live signal and stale prices; it is not a trading result.

## Latest P2 pre-capture scenario commands (12 September 2026)

Full runnable sequence, field explanations, expected outputs and failures:
[p2_scenario.md](p2_scenario.md). Existing venv; no .env edits or reinstall.
Agent ALREADY ran draft, incomplete check, existing real report build/check and
326 passing P2 tests. Do not rerun draft: the file exists and refuses overwrite.

```powershell
.\venv\Scripts\Activate.ps1
# Owner: edit data/p2/market/shadow_scenario.json in VS Code, then check.
python -m trading_app.services.p2_scenario check
# NEW example only after P2_SCENARIO_READY and fresh broker quotes:
python -m trading_app.services.p2_capture record --seconds 1800 --interval 0.25 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server --scenario data/p2/market/shadow_scenario.json
# Status can run concurrently; the remaining commands wait until collection stops.
python -m trading_app.services.p2_capture status
python -m trading_app.services.p2_capture inspect --run-id latest
python -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id latest
python -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id latest
Start-Process .\data\p2\reports\live_shadow\index.html
python -m unittest discover -s tests -p "test_p2*.py" -q
```

The new capture has NOT been run. Current saved draft intentionally has nine null
settings; check returns P2_SCENARIO_INCOMPLETE (exit 2). No missing charge/risk is
inferred as zero. Stop standalone Telegram recording before paired capture. Use
an explicit capture ID instead of latest if a later capture replaces the pointer.

## Latest P2 live-capture report commands (12 September 2026)

Existing VS Code repo/interpreter venv\Scripts\python.exe. No install or .env edits.
Agent ALREADY ran the 30-second paired capture, build/check and 312 passing tests:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_capture record --seconds 30 --interval 0.25 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
python -m trading_app.services.p2_live_report build --provider fxtradingvision --run-id 20260912T035949Z-4426957a
python -m trading_app.services.p2_live_report check --provider fxtradingvision --run-id 20260912T035949Z-4426957a
python -m unittest discover -s tests -p "test_p2*.py"
```

Do not repeat merely to view. Owner viewing command NOW:

```powershell
Start-Process .\data\p2\reports\live_shadow\index.html
```

Actual report: build OK/check VERIFIED, but CAPTURE_NOT_REPLAY_READY (stale quotes),
zero selected live signals/outcomes. This is not a losing strategy result. New
backfill observations invalidated the prior derived historical chart as designed.
For a new capture use its returned run ID; both report commands are offline and
must run after the recorder stops (shared writer locks). No background monitoring.
Future --assumptions path must reference a complete explicit scenario under
 data/p2/market, with matching measured facts/window and UNVERIFIED_SCENARIO basis.
No default risk/timing choices. Full safe template workflow: [p2_live_report.md](p2_live_report.md).
TP1 0.01 plus TP2 0.01 means 0.02 lots TOTAL per signal; report shows all three.

## Latest P2 signal-money report commands (12 September 2026)

Use existing venv\Scripts\python.exe in this VS Code repository. No .env edits
or installs. --lots is EACH of two allocations; 0.01 below is a reporting scenario,
not an approved trade size. Agent already ran build, offline check and 302 passing tests.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_signal_report build --provider fxtradingvision --run-id 20260910T103112Z-598a3155 --scenario-index 4 --lots 0.01 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260910T103112Z-598a3155
python -m unittest discover -s tests -p "test_p2*.py"
Start-Process .\data\p2\reports\signal_paths\index.html
```

Build needs the connected ICMarkets USD demo terminal; check is offline. Both
share writer locks with other P2 collectors/history/reports: one writer at a time.
Do not repeat a build just to view; Start-Process is the owner viewing command.
No order or trade-history calls. Expected P2_SIGNAL_REPORT_OK / VALID, saved report
verified. Five-case totals at this lot size: gross $43; Raw commission-only $42.30;
actual account net remains unknown. Fees are published scenarios, not measured.
Optional --risk-budget-usd is a combined diagnostic input, no default approval.
Without --lots a build replaces the report with chronology only. Check rejects
--lots; it verifies saved amounts without connecting to MT5. Full teaching guide,
actual results and error explanations: [p2_replay_money.md](p2_replay_money.md).

## Latest P2 broker feasibility commands (11 September 2026)

Use existing venv\Scripts\python.exe. No install or .env edits required. Agent
already ran the following hypothetical probe/check and 293 passing P2 tests;
there is no need to rerun to view the saved result. This example is not a signal.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_broker_feasibility probe --side BUY --entry 3000 --sl 2990 --tp1 3005 --tp2 3010 --lots 0.01 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_broker_feasibility check
python -m unittest discover -s tests -p "test_p2*.py"
Get-Content .\data\p2\broker_feasibility\latest.json
```

Get-Content is the owner viewing command. Probe needs the existing connected
ICMarkets USD demo terminal; check is offline. --lots is PER allocation (two
allocations). --risk-budget-usd is optional and never silently defaults. Expected
P2_FEASIBILITY_SAVED / P2_FEASIBILITY_VERIFIED, saved_report_verified=true.
Reported structural validity is not trade approval. No order/deal-history calls.
Shares the existing quote writer lock with P2 capture/history/reports; do not run
concurrently. Full limitations, changed files and failures: p2_broker_feasibility.md.
Owner's uncertain Raw recollection and configured STANDARD are not confirmations;
both published tariff scenarios are shown. Both example broker blocks preserved.
Next attach this calculator to source-bound replay/shadow and remaining risk inputs.

## Latest P2 account cost evidence commands (10 September 2026)

Same VS Code folder, existing venv interpreter. No .env or install changes.
Agent already ran both 7-day and 31-day collection; no need to repeat the download.
Latest snapshot is the 31-day result (zero deals; fees unknown). 282 P2 tests pass.

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_account_costs collect --days 31 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_account_costs check
Get-Content .\data\p2\account_costs\latest.json
```

Tests and collect/check already ran successfully; Get-Content is for owner viewing.
Collection needs the connected ICMarkets demo terminal; check is offline. Expected
P2_COST_EVIDENCE_OK / P2_COST_EVIDENCE_VALID and saved_report_verified=true.
The explicit terminal/server matches prior P2 history commands and avoids changing
shared P1 .env settings. No orders. One P2 quote/history writer at a time; common
quote lock also excludes account-cost collect/check. Snapshots replace only on
success; a failed new attempt leaves the old collected_at intact.
Full functions, actual timestamps, failure explanations and limits:
[p2_account_costs.md](p2_account_costs.md). Next broker lot/risk feasibility; no
assumed fees presented as actual costs. Both .env.example broker blocks unchanged.

## Latest P2 automatic signal-path report commands (10 September 2026)

Same VS Code folder/interpreter, venv\Scripts\python.exe. Activate with
`.\venv\Scripts\Activate.ps1`. Agent already ran successfully; no need to repeat:

```powershell
python -m pip install -e ".[reports]"
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_signal_report build --provider fxtradingvision --run-id 20260910T103112Z-598a3155 --scenario-index 4
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260910T103112Z-598a3155
```

Tests 267/OK; build P2_SIGNAL_REPORT_OK; check P2_SIGNAL_REPORT_VALID; both
saved_report_verified=true. Existing five cases all BOTH_TARGETS_COMPLETED;
unknown net/account USD. No new collection, orders or ML. To view now:

```powershell
Get-Content .\data\p2\reports\signal_paths\report.json
Start-Process .\data\p2\reports\signal_paths\index.html
```

The last command is for the owner to open the local HTML report. No server or
.env change. Build/check are offline but hold writer locks for source maintenance;
do not run with other P2 writers. Static views do not monitor automatically.
Managed output invalidates on source/lifecycle changes; older manually generated
snapshots remain outside this set. Full files/functions, commands, failures and
limits: [p2_signal_report.md](p2_signal_report.md).

## Six-month research proposal (10 September 2026)

The separate [p1_p2_six_month_research_plan.md](p1_p2_six_month_research_plan.md)
records the proposed program. It adds no commands, installation or .env edits;
no six-month collector, training job or automation has been started. Current
P2 next: BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT. Existing commands below remain.

## P2 visual chronology snapshot (10 September 2026)

Agent generated and visually checked the five-case chart and timestamp table from
verified saved prices. No new collection or tests. No .env/venv/project dependency
changes: plotting packages are isolated in the ignored report folder.

```powershell
Get-Content .\data\p2\reports\visual_review\timeline.md
```

Open data/p2/reports/visual_review/five_signal_price_paths.png in VS Code. Optional
rerender of the SAME private snapshot (already run; not a fresh source check):

```powershell
.\venv\Scripts\python.exe .\data\p2\reports\visual_review\render_charts.py
```

This is not an automated reporting service. Snapshots require source retention/
deletion handling; keep private and never use for ML. Full findings, terms sources,
next implementation and renderer details: [p2_chronology_review.md](p2_chronology_review.md).

## Latest P2 extended-history commands (10 September 2026)

Same VS Code folder/interpreter: venv\Scripts\python.exe. Activate with
`.\venv\Scripts\Activate.ps1`. No .env/install changes. Agent already ran:

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_history collect --provider fxtradingvision --extend-from 20260910T090820Z-4beb0519 --after-seconds 18000 --max-new-pages 300 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
```

Child 20260910T103112Z-598a3155 was resumed four times with `--run-id` instead of
`--extend-from`, same terminal/server/page budget. All 1525 pages are complete;
no need to repeat downloads/tests (251 OK). `P2_HISTORY_PARTIAL` is a checkpoint;
completion prints P2_HISTORY_REVIEW_OK and saved_review_verified=true. Original
175 pages remain byte-identical. Exact resume/replay commands and actual results:
[p2_extended_history.md](p2_extended_history.md).

```powershell
python -m trading_app.services.p2_sensitivity --provider fxtradingvision --run-id 20260910T103112Z-598a3155 --spread-scenario archive --latencies "1" --slippages "0,0.1" --costs "unknown" --entry-policy both
Get-Content .\data\p2\reports\sensitivity_summary.json
```

The replay above was also already run and saved-file verified: touch-market
completes TP1/TP2 for all five at 0/0.10 slippage; net unknown. No need to rerun.
The replay is offline; its declared latency/slippage are experiments, not measured
account settings. P2_SENSITIVITY_OK + saved_replay_verified=true indicates software
success, not profitability. One P2 writer at a time. Report reads/tests are safe
concurrently. The history `latest` pointer now names this extended child.

## Latest P2 chronological batch and sensitivity commands (10 September 2026)

Open the same repo in VS Code; select venv\Scripts\python.exe and activate with
`.\venv\Scripts\Activate.ps1`. No .env/example changes or installation. Agent
already ran all commands below successfully; no need to repeat downloads/tests:

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_history collect --provider fxtradingvision --run-id 20260910T090820Z-4beb0519 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_sensitivity --provider fxtradingvision --run-id 20260910T090820Z-4beb0519 --spread-scenario archive --latencies "1,5" --slippages "0,0.1" --costs "unknown,0.1"
```

The history run resumed the saved next-five selection (skip=3, 300s before/1800s
following publication). All 175 pages completed after the owner opened MT5.
Tests: 241 OK. Comparison: P2_SENSITIVITY_OK, saved_replay_verified=true. Four
unresolved paths/one no-entry at zero slippage; positive slippage rejected by
single-price entry policy. No verified net performance. All clients stopped.
These are experimental assumptions, not measured costs. Read the saved report:

```powershell
Get-Content .\data\p2\reports\sensitivity_summary.json
```

Offline comparison can be rerun without MT5. One P2 writer at a time; do not run
recording/history/parsing/replays together. Read-only reports/tests can coexist.
Full commands (including the original three-signal comparison), files/functions,
findings, cost units and failures: [p2_sensitivity.md](p2_sensitivity.md).
Older `latest` commands below resolve to this new batch now; use explicit older
run IDs to reproduce earlier evidence. The new batch has no reference binding.

## Latest P2 managed historical replay commands (10 September 2026)

Use the same VS Code repo and venv\Scripts\python.exe; activate with
`.\venv\Scripts\Activate.ps1`. No installation or .env changes. Agent already ran:

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_historical_replay --provider fxtradingvision --run-id latest --spread-scenario both --latency-seconds 1 --slippage-price-units 0
```

No need to repeat for verification. Tests 233/OK; real report
P2_HISTORICAL_REPLAY_OK, saved_replay_verified=true. Final repeat writes no duplicate
snapshot. It is offline and verifies existing history automatically. Actual two
entered signals reach both targets in both declared scenarios; third has no entry.
No fee supplied, so net remains unknown. These CLI choices are experimental, not
measured costs/latency or approved risk settings. Read the saved report:

```powershell
Get-Content .\data\p2\reports\historical_replay_summary.json
```

Optional --round-trip-cost-price-units requires the correct declared per-unit fee;
see p2_historical_replay.md for units/limits before supplying it. No .env fee keys.
Stop all P2 writers first; history and managed replay own both locks. Report reads
and fake tests are safe concurrently. No new collection was run this turn. Full
files/functions, all related acquisition/replay commands, expected results and
failures: [p2_historical_replay.md](p2_historical_replay.md).

## Latest P2 broker-history commands (10 September 2026)

Use the existing venv in VS Code; no .env/install changes. Agent already ran these:

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_history collect --provider fxtradingvision --signals 3 --before-seconds 300 --after-seconds 1800 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
python -m trading_app.services.p2_history reference --provider fxtradingvision --run-id latest --reference-capture-run 20260909T173019Z-78f0b0f6 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_history inspect --provider fxtradingvision --run-id latest
```

No need to repeat the completed download/tests. Tests 210/OK. Real success:
P2_HISTORY_REVIEW_OK, saved_review_verified=true. Inspect is offline and repeat
writes no new snapshot. Three signals/105 pages/74,383 rows; all now have context,
two initial entry/TP observations, one unresolved entry. Reference timing/midpoint
matches but historical/live bid/ask differs by 0.05 each side; no P&L/calibration.

```powershell
Get-Content .\data\p2\reports\history_summary.json
```

If interrupted ONLY, resume with `collect --provider fxtradingvision --run-id latest`
and the same terminal/server flags. Saved manifest supplies windows/clock mode.
Without --run-id, collect creates a new run. Do not run with other P2 writers.
Full commands, status read, supported limits, failure explanations and all remaining
P2 collector/replay references: [p2_history.md](p2_history.md).

## Latest P2 context commands (10 September 2026)

Select the existing venv\Scripts\python.exe in VS Code and activate with
`.\venv\Scripts\Activate.ps1`. No install or .env changes. Agent already ran:

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_context_selftest
python -m trading_app.services.p2_context --provider fxtradingvision --run-id latest --lookback-seconds 300
```

No need to repeat these completed checks. Tests: 190 OK; selftest:
P2_CONTEXT_SYNTHETIC_OK; real report: P2_CONTEXT_REPORT_OK,
saved_context_verified=true, 30 signals with no matching pre-signal quotes;
22 have linked TP1 claims and 22 TP2 claims, not price-verified hits. Repeat wrote
no new snapshot. A 300-second lookback is a demonstration window, not a risk or
order timeout. To view saved results:

```powershell
Get-Content .\data\p2\reports\context_summary.json
Get-Content .\data\p2\reports\context_selftest.json
```

Context holds both quote and Telegram writer locks: stop paired/Telegram
collection, parser/lifecycle/replay/maintenance first. It can replace/preserve
derived caches as documented; a later lifecycle/replay run can remove context,
which this command rebuilds. No new capture was run this turn. All current P2
collection/replay commands, functions and failures: [p2_context.md](p2_context.md).
Older sections below describe prior verified operations.

9 September owner refinement: pre-signal market-context and separated outcome
explanations are now planned in p2_plan.md. No new runtime command or .env change
exists for that refinement yet; the paired-capture commands below remain current.
No ML or new collection was run during this documentation update.

## Latest P2 paired collection commands (9 September 2026)

Open this same folder in VS Code; select venv\Scripts\python.exe. In PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

No .env changes or install needed. Both broker example blocks preserved. MT5 must
be open and connected to the ICMarkets demo account; credentials stay inside MT5.
Agent already ran these successfully; **no need to repeat them now**:

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_capture_selftest
python -m trading_app.services.p2_capture record --seconds 60 --interval 0.25 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
python -m trading_app.services.p2_capture status
python -m trading_app.services.p2_capture inspect --run-id latest
python -m trading_app.services.p2_shadow_replay --provider fxtradingvision
```

Tests: 171 pass. Selftest: P2_CAPTURE_SYNTHETIC_OK, 4 samples/3 distinct/1 duplicate,
identical saved rebuild. Real capture: P2_QUOTES_CAPTURED, 230 samples/173 distinct,
57 duplicates, no issues. State STOPPED is normal after one minute. Capture creates
a new run each invocation, so repeat it only to collect another interval. Status
can run in a second terminal. Inspect rebuilds/validates the saved run after stop.
Replay refreshes parsing/lifecycle and audits source freshness; without explicit
quotes and a completed scenario it has no price outcomes. Actual audit excludes
30 historical signals. No commissioning/risk assumptions were invented.

Read aggregate results any time:

```powershell
Get-Content .\data\p2\reports\capture_summary.json
Get-Content .\data\p2\reports\capture_selftest.json
```

Do not run another paired/Telegram history/live/parser/lifecycle/replay/maintenance
writer concurrently. The paired command owns process.lock and quotes.lock until
both collectors close. Inspect also needs quotes.lock; status/tests/report reads
are safe alongside collection. Ctrl+C stops both. No ongoing monitoring remains.
No need to repeat the owner's Windows Time repair: agent verified about 4ms NTP
offset and then clean quote timing. Earlier invalid runs remain invalid.

Full options, quote-only diagnostics, exact files/functions, supported partial
scenario fields and troubleshooting: [p2_quote_capture.md](p2_quote_capture.md).
Previous command sections below remain available but their results are historical.

## Latest P2 price replay commands (9 September 2026)

Open the same repo in VS Code; select venv\Scripts\python.exe. Activate with
`.\venv\Scripts\Activate.ps1`. No install or .env changes. Both broker example
blocks remain intact. Full supported input format, all current P2 commands,
failures and limitations: [p2_shadow_replay.md](p2_shadow_replay.md).

Already run by the agent; no need to repeat now:

```powershell
python -m unittest discover -s tests -p "test_p2_*.py" -q
python -m trading_app.services.p2_shadow_selftest
python -m trading_app.services.p2_shadow_replay --provider fxtradingvision
python -m trading_app.services.p2_recorder status
```

151 tests passed in 3.548s. Synthetic P2_SHADOW_SYNTHETIC_OK: invented net 27.460,
persistence/repeat/purge verified. Real P2_SHADOW_REPLAY_OK: 12 historical signals
excluded, no quote inputs/P&L, saved_replay_verified=true; repeat writes false.
Status STOPPED. Agent independently inspected the actual journal and saved reports.
The replay command refreshes parses/lifecycle itself; no separate parser run needed.

Optional inspection:

```powershell
Get-Content .\data\p2\reports\shadow_replay_summary.json
Get-Content .\data\p2\reports\shadow_selftest.json
```

Optional future Telegram collection (choose one, not run in this implementation):

```powershell
python -m trading_app.services.p2_recorder history --pages 1
python -m trading_app.services.p2_recorder record --history-pages 0 --seconds 60
python -m trading_app.services.p2_recorder record --history-pages 0
```

History advances the older cursor. Timed record stops automatically; untimed record
needs Ctrl+C. History-pages 0 still performs recent recovery. Stop collection before
shadow replay; all journal writers share the existing lock, returning
P2_ALREADY_RUNNING on conflict. Status/tests/report reads can run alongside recording.
No active chat or background process collects automatically. Telegram alone cannot
supply bid/ask evidence.

Future price-input command, only after the matching real inputs exist (not needed
now and not run against real price data):

```powershell
python -m trading_app.services.p2_shadow_replay --provider fxtradingvision --quotes data/p2/market/quotes.jsonl --assumptions data/p2/market/replay_assumptions.json
```

Both explicit inputs are required together; no risk/cost/freshness defaults.
The file-loading CLI was tested with invented temporary data. Next implementation
is paired read-only quote capture and measured scenario evidence. No MT5/order
command is required for this implemented offline step.

## Current P2 lifecycle commands (9 September 2026)

Use VS Code's existing venv\Scripts\python.exe and `.\venv\Scripts\Activate.ps1`
at repository root. No install or .env changes. Full command/inspection/conflict
guide: [p2_lifecycle.md](p2_lifecycle.md).

**Already run successfully by the agent; no need to repeat now:**

```powershell
python -m unittest discover -s tests -p "test_p2_*.py" -q
python -m trading_app.services.p2_lifecycle_selftest
python -m trading_app.services.p2_lifecycle --provider fxtradingvision
```

Tests: 110 passed. Synthetic smoke: P2_LIFECYCLE_SYNTHETIC_OK. Real replay:
P2_LIFECYCLE_OK, 12 signals and 9 linked updates. It refreshes parsing itself,
enforces retention, saves/reopens/verifies actual data and writes a summary.
P2_SAVED_LIFECYCLE_VERIFIED confirms 200 source/event checks plus 12 signal links.
Repeat gives snapshot_written=false and parse_results_written=0.

**Optional owner inspection (saved files already inspected by the agent):**

```powershell
Get-Content .\data\p2\reports\lifecycle_summary.json
Get-Content .\data\p2\reports\lifecycle_selftest.json
python -m trading_app.services.p2_recorder status
```

Real summary is aggregate-only; selftest contains invented example states/events.
Run lifecycle again after future collection, once the collector is stopped with
Ctrl+C. It shares the writer lock with recorder/parse/login/maintenance, returning
P2_ALREADY_RUNNING on conflict. Status/tests/file reads are safe alongside recording.
The default view is as of the last retained first receipt, not current wall clock.
Optional aware --as-of is documented in p2_lifecycle.md. No collector remains active.

Latest 8 September correction: agent already ran the P2 unittest suite (83 pass),
p2_parser_selftest (16 expected outcomes), and p2_parse --provider fxtradingvision
twice using the existing venv. Version 1.1.0 now parses 12 distinct saved signals;
one matching-format SELL has an invalid SL and is rejected. Repeat writes zero.
Agent reviewed representative actual bodies at the owner's request and matched
three saved outputs against them. Commands/configuration and shared-lock conflict
rules are unchanged. No need to repeat tests/collection/login now. Optional
`Get-Content .\data\p2\reports\parser_summary.json` shows the new saved counts.
The earlier zero-parse result below describes version 1.0.0, not current behavior.

8 September later inspection: agent ran an ad hoc local Python diagnostic under
WriterLock over saved bodies, emitting only marker/header counts. It found 13
supported headers below line one and none on line one (161 text-bearing revisions
out of 200). No new CLI command was added and the owner need not rerun collection
or setup. The script did not print bodies or execute message instructions. The
parser code/tests are unchanged; this diagnoses its strict first-line requirement.

## Latest P2 parser commands (8 September 2026)

Open this repository in VS Code, select venv\Scripts\python.exe and activate
with `.\venv\Scripts\Activate.ps1`. No new install or .env edits required.
See [p2_parser.md](p2_parser.md) for all current P2 commands and failure guidance.

**Already run by the agent; no need to repeat now:**

```powershell
python -m unittest discover -s tests -p "test_p2_*.py" -q
python -m trading_app.services.p2_parser_selftest
python -m trading_app.services.p2_parse --provider fxtradingvision
```

Agent used the explicit venv interpreter. Tests: 80 passed (1.322s). Selftest:
P2_PARSER_SYNTHETIC_OK, 16 invented fixtures plus durable replay/purge checks.
Real P2_PARSE_OK: 200 examined, zero accepted; 60 unsupported formats, 39 media,
101 no supported pattern. Repeat wrote zero. A successful pass does not establish
provider-format accuracy or trading value. Actual source hashes/links checked.

**Optional owner inspection, no network or mutation:**

```powershell
Get-Content .\data\p2\reports\parser_summary.json
Get-Content .\data\p2\reports\parser_selftest.json
```

First report is real-data counts only; second contains invented examples/results.
Both were inspected by the agent. After future collection, Ctrl+C then rerun
p2_parse to process retained revisions. Parser/history/record/login/maintain/purge
share one lock; overlapping writers return P2_ALREADY_RUNNING. Status and tests
can run alongside collection. Parser enforces retention and updates derived fields
and a summary, without advancing history cursors. Recorder is stopped.

## Latest P2 commands actually run (8 September 2026)

These supersede the pending-login guidance below; setup need not be repeated.
Agent ran from the existing repository:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder status
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder record --history-pages 0 --seconds 60
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_*.py" -q
```

Status verified the owner's saved 100 revisions and then the active heartbeat.
Timed collection ended STOPPED with 200 historical revisions, 600 duplicates
deduplicated, no errors/reconnects; no new live event arrived. --history-pages 0
still performs bounded recent-head recovery (two pages), preserving the older
history checkpoint. 55 offline tests passed in 1.278s. Separate local locked
Journal replay verified persisted counts/checkpoint and timestamp metadata.
No .env edits are required for these commands; the configured date records an
asserted review date and grants no permission. No background process remains.

Optional future foreground collection (NOT left running by the agent):

```powershell
python -m trading_app.services.p2_recorder record --history-pages 0
```

Keep that terminal open; Ctrl+C stops it. Another terminal can run status.
CONNECTED_IDLE with a fresh heartbeat means connected but waiting; STOPPED
after a timed run is expected. An inactive chat does not collect or expire data.

8 September operator evidence: `python -m trading_app.services.p2_recorder channels
--limit 100` succeeded in the owner's venv and displayed FXTradingVision. Login
discovery need not be repeated. Copy its selected numeric ID into the local
P2_CHANNELS mapping under `fxtradingvision`. Remaining recording settings are
unconfirmed; history/record have not been observed running. Share only status/error
summaries subsequently, not the full account's channel list or private content.

## Immediate P2 login (8 September 2026)

In VS Code select the existing `venv\Scripts\python.exe`. Edit only the owner's
ignored `.env`: fill P2_API_ID/P2_API_HASH; leave the other three P2 fields blank.
Then run in the repository's PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_recorder login
python -m trading_app.services.p2_recorder channels --limit 100
```

Expected `P2_LOGIN_OK`, then local channel metadata. Find the owner's selected
FXTradingVision target without posting private IDs/titles here. These commands
are owner actions, not agent-run authentication. No history/record command yet.
Login/discovery no longer require retention or a review date. Recording still does.
55 offline tests passed using `.\venv\Scripts\python.exe -m unittest discover
-s tests -p "test_p2_*.py" -q`; credential-only login and recording separation verified.

## P2 recorder: commands available now (7 September 2026)

Full setup, exact `.env` edits, Windows privacy instructions, outputs and recovery:
`docs/p2_recorder.md`. Open the existing folder in VS Code, select
`venv\Scripts\python.exe`, then use its PowerShell terminal. No new environment.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_recorder_selftest
python -m unittest discover -s tests -p "test_p2_*.py" -v
python -m trading_app.services.p2_recorder status
python -m pip check
```

Already run: recorder selftest OK; 51 P2 tests passed without skips; status
NOT_STARTED; dependency check clean. The selftest uses synthetic temporary files,
not Telegram. Existing scaffold selftest also passed. Compilation and diff/ignore
checks passed. No P1 data/research command was rerun.

Telethon 1.44.0 is already installed. If setup is missing, run once:

```powershell
python -m pip install --no-cache-dir -e ".[p2]"
```

Supported blank keys in `.env.example`: P2_API_ID, P2_API_HASH, P2_CHANNELS,
P2_RETENTION_DAYS, P2_TERMS_REVIEWED_ON. Fill only the owner's ignored `.env`.
Preserve existing ICMarkets/Exness settings; no MT5 process is needed.

Owner-only real commands, implemented **but not run against Telegram**:

```powershell
python -m trading_app.services.p2_recorder login
python -m trading_app.services.p2_recorder channels --limit 100
```

After privately putting one discovered numeric ID/provider mapping in `.env`:

```powershell
python -m trading_app.services.p2_recorder history --pages 1
python -m trading_app.services.p2_recorder record --history-pages 0 --seconds 60
python -m trading_app.services.p2_recorder status
```

Next operator step is that local one-channel smoke. For continued collection,
`history --pages 10` resumes older history and `record --history-pages 0` runs
until Ctrl+C. After long downtime, `history --restart-head --pages 10` explicitly
rescans recent history, then continue without `--restart-head`. These are bounded
snapshots, never proof of complete old edits/deletions or fresh trade instructions.
`status` runs in a second terminal and distinguishes idle/reconnecting/stale.
`purge-provider --provider gold_provider_1` removes local content and blocks that
alias; `maintain` enforces local retention. Stop recording before privacy commands.
See the runbook before using destructive local purge. Neither needs MT5.

Without activation replace `python` with `.\venv\Scripts\python.exe`.
No PYTHONPATH, VPS, scheduled task, trading, parser or Telegram ML is enabled.

## Historical P2 scaffold commands (6 September 2026; superseded above)

Use the existing repo root and VS Code interpreter `venv\Scripts\python.exe`.
Complete P2 continuation instructions are in `docs/p2_handoff.md`; the copyable
new-chat prompt is `docs/p2_start_prompt.md`. No new environment/settings needed.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_selftest
python -m unittest discover -s tests -p "test_p2_*.py" -v
python -m pip check
git status --short
```

If editable installation is missing, run `python -m pip install -e .` once.
Without activation, use `.\venv\Scripts\python.exe` in place of `python`.
Expect P2_SCAFFOLD_OK, four synthetic events, three retained revisions and one
filtered event, all connection/order/training flags false; seven tests end in OK.
No real Telegram login, history, collect, export or status command exists yet.
Do not run older P1 commands below just to start P2; they remain historical/P1
reference. P2's next implementation is the read-only local recorder.

This document lists the commands currently used to set up, test, and run the
project from VS Code PowerShell on Windows.

Read `docs/current_project_handoff.md` first for the complete continuation
state, safety limits, completed work, generated datasets, and exact next action.

Current research direction: follow `docs/xauusd_research_plan.md`. The
duration-aware v3 target geometry and coverage gates passed on 17 July 2026;
the next implementation is a frozen side-specific entry/continuation model
dataset contract. The narrow five-hour mean-reversion prospective experiment
is retired as a promotion gate.
The two-year M1 collection, multi-timeframe derivation, native H4/D1 audit,
session-aligned H4/D1 derivation, multi-horizon path-label build, compact
past-only M1 feature build, first-barrier label build, and purged chronological
model-ready dataset are complete. No further market-data collection command is
currently required. The first regularized logistic model is implemented,
trained, inspected, and rejected for poor predictive quality and negative
after-cost label utility. HOLDOUT remains unopened.

Assumptions:

- VS Code is opened at the project root.
- The virtual environment is named `venv`.
- Commands are run in PowerShell.
- The project is installed in editable mode.
- The current real-data scope is read-only XAUUSD MT5 demo data collection.

## Activate the virtual environment

```powershell
.\venv\Scripts\Activate.ps1
```

Expected prompt shape:

```text
(venv) PS E:\Work and Projects\...\trade_ai>
```

Meaning: PowerShell is using the local project virtual environment.

## Audit broker-native H4 and D1 boundaries

Before running this command, log the MT5 desktop terminal into the ICMarkets
demo account and keep the active ICMarkets block in `.env`.

```powershell
python -m trading_app.services.mt5_native_bar_audit --source "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-m1-two-year-01" --from-date 2026-06-22 --to-date 2026-06-26 --audit-id icmarkets-native-h4-d1-20260622-26-01
```

This is a short historical read, not a timed recorder. It should normally take
seconds or a few minutes, not hours. It requests native H4 and D1 bars, compares
their OHLC values with the hash-verified M1 source, and records their actual UTC
opening times and contributing M1 counts.

Success ends with output shaped like:

```text
timeframe  native  compared  ohlc_match  m1_min  m1_max  utc_starts  state
H4         ...     ...       .../...     ...     ...     ...         OK
D1         ...     ...       .../...     ...     ...     ...         OK
wrote native bar audit data\research\xauusd\native_bar_audits\icmarkets-native-h4-d1-20260622-26-01.json
```

`REVIEW` means at least one native OHLC value differs from aggregation of the
available M1 rows; inspect the saved per-bar records before deriving session
bars. `BLOCKED` means no bar could be compared. An existing audit ID is never
overwritten; use a new ID only for a genuinely different audit request.

## Derive session-aligned H4 and D1 bars

This offline derivation has already been completed in the current workspace:

```powershell
python -m trading_app.services.session_bar_derivation --source "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-m1-two-year-01" --native-audit "data\research\xauusd\native_bar_audits\icmarkets-native-h4-d1-20260622-26-01.json" --derivation-id icmarkets-xauusd-session-h4-d1-two-year-01 --maximum-missing-trading-minutes 5
```

Do not rerun that exact command here: its immutable derivation ID already
exists. The inspected result is 3,063 accepted/26 rejected H4 bars and 489
accepted/27 rejected D1 bars. Rejected bars are not repaired or included.

Output:

```text
data\normalized\mt5\xauusd\session_bar_history\icmarkets-xauusd-session-h4-d1-two-year-01
```

## Build multi-horizon M1 path labels

This offline build has already completed in the current workspace and took
about six minutes on the local machine:

```powershell
python -m trading_app.services.path_label_dataset --source "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-m1-two-year-01" --dataset-id icmarkets-xauusd-path-labels-two-year-01 --horizons "2,5,10,15,30,60,240,1440" --slippage-points-per-side 1 --commission-per-lot-per-side 3.50
```

Do not rerun it with the same immutable ID. It created 706,798 checkpoint rows
per horizon in eight gzip-compressed JSONL files. All eight hashes passed.

```text
data\normalized\mt5\xauusd\path_labels\icmarkets-xauusd-path-labels-two-year-01
```

These are bar-based screening labels, not tick-confirmed execution outcomes.
They include observed spread, one-point slippage per side, commission, MFE,
MAE, after-cost return, action class, and explicit censor reasons.

## Build compact past-only M1 checkpoint features

This offline command has already completed in the current workspace. It reads
the same immutable two-year M1 source and writes model-input feature rows. It
does not connect to MT5, train a model, generate predictions, or place trades.

```powershell
python -m trading_app.services.feature_dataset --source "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-m1-two-year-01" --dataset-id icmarkets-xauusd-m1-features-two-year-01 --windows "5,15,60,240"
```

Do not rerun that exact command here: its immutable dataset ID already exists.
Use a new `--dataset-id` only if the source or feature definition genuinely
changes.

Success output has this shape:

```text
rows  ok  degraded  first  last  compressed_bytes
----  --  --------  -----  ----  ----------------
...   ... ...       ...    ...   ...
wrote feature dataset data\features\xauusd\m1_checkpoint_features\icmarkets-xauusd-m1-features-two-year-01
```

Meaning:

- `rows`: number of completed M1 checkpoints written;
- `ok`: rows where every configured rolling feature was available;
- `degraded`: rows where at least one rolling window lacked enough contiguous
  past M1 history, commonly near dataset start or after market/rollover gaps;
- `first` / `last`: checkpoint times, not future-label times;
- `compressed_bytes`: size of the gzip-compressed JSONL feature file.

The inspected result is:

```text
rows=706799 ok=579871 degraded=126928 compressed_bytes=182669288
first=2024-06-30T22:01:00+00:00 last=2026-06-30T00:00:00+00:00
sha256=f4c0367970a414612aabade59848bf55a9172ab07698ab204d0509044d2d0c31
```

Most degraded rows come from the 240-minute lookback after normal gaps,
rollovers, weekends, or dataset edges. The code records missing feature reasons
instead of filling fake values.

The output folder contains:

```text
request.json
manifest.json
features.jsonl.gz
```

Current feature families:

- completed-bar price/candle shape;
- rolling returns over 5, 15, 60, and 240 minutes;
- distance from rolling average, high, and low;
- rolling range/volatility proxy;
- rolling spread and tick-volume averages;
- UTC and ICMarkets local time/session fields.

Important limitation: these are M1-bar features only. They do not yet include
news, macro, tick microstructure, trained-model normalization, or H4/D1 session
features.

## Build first-barrier stop/target labels

This offline command has already completed in the current workspace. It reads
the immutable two-year M1 source and asks, for each predeclared volatility-based
candidate geometry, whether the stop or target was touched first.

```powershell
python -m trading_app.services.barrier_label_dataset --source "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-m1-two-year-01" --dataset-id icmarkets-xauusd-barrier-labels-two-year-01 --slippage-points-per-side 1 --commission-per-lot-per-side 3.50
```

Do not rerun that exact command here: its immutable dataset ID already exists.
Use a new `--dataset-id` only if the source, cost assumption, or candidate
barrier definition genuinely changes.

Success output:

```text
rows     complete  past_missing  entry_missing  future_gap  market_closed  end_data
----     --------  ------------  -------------  ----------  -------------  --------
1413596  1216395   38953         1063           124883      32064          238
wrote barrier-label dataset data\normalized\mt5\xauusd\barrier_labels\icmarkets-xauusd-barrier-labels-two-year-01
```

Manifest result:

```text
rows=1413596
complete=1216395
data_invalid=197201
good_long=420012
good_short=421638
no_edge=374435
ambiguous=310
sha256=99202232f900184528d61920385825b69975992f411d31367966a30ae47a96e1
```

The output folder contains:

```text
request.json
manifest.json
barrier_labels.jsonl.gz
```

Important meanings:

- `PAST_WINDOW_MISSING`: not enough contiguous past M1 history to define the
  volatility-based stop/target geometry;
- `ENTRY_MISSING`: the next M1 bar after the checkpoint is missing;
- `FUTURE_DATA_GAP` / `MARKET_CLOSED` / `END_OF_DATA`: the future path cannot be
  trusted for that candidate;
- `AMBIGUOUS_SAME_BAR`: one M1 candle touched both stop and target, so tick data
  is needed later to know which came first.

This remains a bar-based screening label. It does not prove executable trading
performance and does not train a model.

## Build the purged chronological model-ready dataset

Run this once. It does not connect to MT5 and does not train a model:

```powershell
python -m trading_app.services.model_dataset --features "data\features\xauusd\m1_checkpoint_features\icmarkets-xauusd-m1-features-two-year-01" --labels "data\normalized\mt5\xauusd\barrier_labels\icmarkets-xauusd-barrier-labels-two-year-01" --dataset-id icmarkets-xauusd-model-ready-two-year-01
```

`icmarkets-xauusd-model-ready-two-year-01` is the new output dataset ID. It is
not an MT5 account ID, broker ID, or credential. Do not rerun the command with
that same ID after it succeeds because research datasets are immutable.

The builder verifies both input hashes and confirms that features and labels
came from the same M1 source. It joins rows by checkpoint time, keeps only
complete features and trustworthy labels, removes ambiguous labels, and writes
four chronological files:

```text
train.jsonl.gz
validation.jsonl.gz
test.jsonl.gz
holdout.jsonl.gz
```

Rows whose maximum future-label window reaches the next split are purged. This
prevents an earlier split from using outcomes that occurred in a later split.
Success output has this shape:

```text
split       rows
----------  ----
TRAIN       ...
VALIDATION  ...
TEST        ...
HOLDOUT     ...
wrote model-ready dataset data\features\xauusd\model_ready\icmarkets-xauusd-model-ready-two-year-01
```

Every split should have a positive row count. Inspect the complete provenance,
quality-filter counts, boundaries, hashes, and class counts with:

```powershell
Get-Content "data\features\xauusd\model_ready\icmarkets-xauusd-model-ready-two-year-01\manifest.json"
```

Common safe failures:

- `already exists`: the command already succeeded; do not overwrite it;
- `hash mismatch`: an input file changed and must not be trusted;
- `provenance differ`: features and labels were built from different M1 data;
- `checkpoint mismatch`: feature and label timestamps cannot be joined safely.

## Train the first regularized logistic baseline

Install the optional local ML dependency first:

```powershell
python -m pip install -e ".[ml]"
```

This command has already completed successfully. Keep it as a reproducibility
record, but do not rerun the immutable research ID. It reads TRAIN, uses
VALIDATION for model/threshold selection, evaluates the selected model once on
TEST, and deliberately does not open HOLDOUT:

```powershell
python -m trading_app.services.logistic_baseline_research --dataset "data\features\xauusd\model_ready\icmarkets-xauusd-model-ready-two-year-01" --research-id icmarkets-xauusd-logistic-baseline-01
```

`icmarkets-xauusd-logistic-baseline-01` is an immutable local research-artifact
name, not a broker or account ID. The command may take several minutes because
it makes deterministic passes over 609,600 training rows for three L2 settings.
It does not connect to MT5 or place orders.

Actual output:

```text
selected logistic baseline
l2=0.01 threshold=0.55
validation rows=148059 macro_f1=0.159415621356 trade_coverage=0.018127908469 label_utility_mean_ticks_per_row=-1.355952694534
test rows=148592 macro_f1=0.203217545498 trade_coverage=0.119683428448 label_utility_mean_ticks_per_row=-2.135007268224
holdout opened=False evaluated=False
wrote logistic research artifact data\models\xauusd\logistic\icmarkets-xauusd-logistic-baseline-01
```

Conclusion: implementation/training safety passed, but the model failed
predictive-quality, stability, and utility gates. Validation accuracy was
28.85%; test accuracy was 28.78%; the selected model produced no confident
GOOD_SHORT predictions; and NO_TRADE beat it with zero utility. Preserve the
artifact as the rejected first baseline. Do not tune against TEST or open
HOLDOUT.

Inspect the complete audit report and artifact hashes:

```powershell
Get-Content "data\models\xauusd\logistic\icmarkets-xauusd-logistic-baseline-01\report.json"
Get-Content "data\models\xauusd\logistic\icmarkets-xauusd-logistic-baseline-01\manifest.json"
```

The output folder contains `model.npz`, `request.json`, `report.json`, and
`manifest.json`. Reported label utility already reflects label cost assumptions
but is not portfolio P&L: candidate rows overlap and execution is still based on
M1 bars. Tick-level, non-overlapping simulation comes later.

Before fitting, the logistic reader excludes any row where either the long or
short `net_price_ticks` is unknown. This covers one-sided M1 ambiguity: even if
the historical best action is known, the classifier could predict the opposite
side, so every possible predicted action must have measurable utility. The
report records these exclusions as `excluded_unsafe_utility_rows` rather than
inventing a result.

Safe failures:

- `No module named numpy`: run the editable `.[ml]` installation command;
- `already exists`: that research ID already completed and will not be
  overwritten;
- `split ... hash mismatch`: a model-ready input changed and must not be used;
- `training split is missing action classes`: the classifier cannot safely fit
  the declared three-action problem.

## Run the fixed-barrier geometry and continuation audit

The audit was completed and inspected on 2 July 2026. The command is retained
for reproducibility, but do not rerun it with the same immutable diagnostic ID.
It trained no model, connected to no terminal, opened no HOLDOUT file, and
submitted no orders:

```powershell
python -m trading_app.services.geometry_continuation_audit --model-dataset "data\features\xauusd\model_ready\icmarkets-xauusd-model-ready-two-year-01" --path-labels "data\normalized\mt5\xauusd\path_labels\icmarkets-xauusd-path-labels-two-year-01" --barrier-labels "data\normalized\mt5\xauusd\barrier_labels\icmarkets-xauusd-barrier-labels-two-year-01" --diagnostic-id icmarkets-xauusd-geometry-continuation-01
```

The command verifies all opened hashes and source provenance, defines
volatility groups using TRAIN only, joins development rows to 60/240/1,440
minute path labels, and removes any horizon reaching HOLDOUT.

Success output has this shape:

```text
audited development rows=... holdout_opened=False
candidate=... median_cost_to_target=... long_continue_240m=... short_continue_240m=...
wrote geometry/continuation audit data\research\xauusd\geometry_continuation\icmarkets-xauusd-geometry-continuation-01
```

Inspect:

```powershell
Get-Content "data\research\xauusd\geometry_continuation\icmarkets-xauusd-geometry-continuation-01\report.json"
Get-Content "data\research\xauusd\geometry_continuation\icmarkets-xauusd-geometry-continuation-01\manifest.json"
```

Verified result: 906,988 development rows, `holdout_opened=False`, median
cost/target ratios of 0.0946 and 0.0661, median stop/current-M1-range ratios of
about 1.09 and 1.12, and 240-minute post-target continuation rates of roughly
95.9-97.3%. The fixed targets frequently cut favourable movement short, while
the tested stops are close to normal one-minute movement. These are diagnostic
measurements, not a profitable strategy or an executable exit rule.

Important interpretation:

- `estimated_cost_to_target_ratio` near or above 1 means estimated round-trip
  cost consumes most or all of the target distance;
- `stop_to_current_m1_range_ratio` near or below 1 means the stop is comparable
  to ordinary one-minute movement;
- `continued_after_target_rate` counts only cases where the later MFE timestamp
  occurred after the target event;
- `additional_mfe_ticks` measures favourable movement beyond the fixed target;
- all results remain overlapping M1-bar diagnostics, not portfolio P&L or
  tick-confirmed execution.

Safe failures:

- `already exists`: preserve the existing immutable report;
- `hash mismatch`: an input artifact changed and must not be trusted;
- `source provenance differs`: path and barrier labels do not share the same M1
  source;
- permission denied under Codex: run the command in your VS Code PowerShell or
  approve Codex's read/write request for generated `data/` artifacts.

## Lock and inspect the position-lifecycle protocol

This command was completed on 2 July 2026. Keep it for reproducibility, but do
not rerun it with the same immutable protocol ID:

```powershell
python -m trading_app.services.lock_position_lifecycle_protocol --geometry-audit "data\research\xauusd\geometry_continuation\icmarkets-xauusd-geometry-continuation-01" --protocol-id icmarkets-xauusd-position-lifecycle-01
```

Successful output was:

```text
locked position-lifecycle protocol entries=60m decisions=5m max_hold=240m holdout_opened=False
labels=HOLD_BETTER,CLOSE_BETTER,INDIFFERENT,CENSORED ml_training=False orders=False
wrote position-lifecycle protocol data\research_protocols\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-01
```

Inspect the exact locked rules and their file hash:

```powershell
Get-Content "data\research_protocols\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-01\protocol.json"
Get-Content "data\research_protocols\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-01\manifest.json"
```

This command does not build lifecycle rows or train a model. It freezes the
rules that the next dataset builder must obey. `already exists` means the lock
worked previously and must not be overwritten. `hash mismatch` means a source
artifact or locked protocol changed and must be investigated.

## Build and inspect the position-lifecycle dataset

This command was completed on 2 July 2026. Do not rerun it with the same
immutable dataset ID:

```powershell
python -m trading_app.services.position_lifecycle_dataset --protocol "data\research_protocols\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-01" --dataset-id icmarkets-xauusd-position-lifecycle-two-year-01
```

Verified summary:

```text
lifecycle rows=336583 train=227471 validation=57350 test=51762 holdout_opened=False
ml_training=False orders=False
wrote position-lifecycle dataset data\features\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-two-year-01
```

Inspect the immutable manifest and class/censor report:

```powershell
Get-Content "data\features\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-two-year-01\manifest.json"
Get-Content "data\features\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-two-year-01\quality_report.json"
```

The output rows are hypothetical repeated position states, not 336,583 trades.
`CROSSES_MAXIMUM_HOLD` is expected for long labels attached to late states.
`DATA_GAP` means a market closure or missing contiguous minute prevented a safe
comparison. `already exists` protects the immutable artifact. Any source/hash
mismatch means stop and investigate rather than rebuilding over changed data.

## Train and inspect the price-only lifecycle logistic baseline

This command was completed on 2 July 2026. The value after `--research-id` is
the immutable model/research ID. Do not rerun it with the same ID:

```powershell
python -m trading_app.services.lifecycle_logistic_research --dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-two-year-01" --research-id icmarkets-xauusd-lifecycle-logistic-01
```

Verified terminal summary:

```text
horizon=5m  validation incremental=+1.194019386163  test=-5.14861950376
horizon=15m validation incremental=+2.404873544906 test=-15.804353921333
horizon=60m validation incremental=+1.368489361702 test=-9.941572824136
holdout opened=False evaluated=False
wrote lifecycle logistic artifact data\models\xauusd\lifecycle_logistic\icmarkets-xauusd-lifecycle-logistic-01
```

Inspect the report, exact request, and artifact hashes:

```powershell
Get-Content "data\models\xauusd\lifecycle_logistic\icmarkets-xauusd-lifecycle-logistic-01\report.json"
Get-Content "data\models\xauusd\lifecycle_logistic\icmarkets-xauusd-lifecycle-logistic-01\request.json"
Get-Content "data\models\xauusd\lifecycle_logistic\icmarkets-xauusd-lifecycle-logistic-01\manifest.json"
```

Interpretation: incremental ticks compare the learned HOLD/CLOSE decision with
deterministic closing at each state. Positive VALIDATION and negative TEST means
the model did not generalize and is rejected. It is not accuracy for trades and
not portfolio P&L. `already exists` means the immutable artifact is protected.

## Collect the official free FRED dollar/yield snapshot

This command was completed on 3 July 2026. Do not rerun this exact immutable
collection ID:

```powershell
python -m trading_app.services.fred_macro_collect --from-date 2024-06-30 --to-date 2026-06-29 --collection-id fred-xauusd-context-20260703-01
```

Verified output:

```text
wrote FRED macro snapshot data\raw\macro\fred\fred-xauusd-context-20260703-01 series=4 availability=retrieval_time_conservative
```

It downloaded 498 observations per series for `DTWEXBGS`, `DGS2`, `DGS10`, and
`DFII10` from official FRED graph CSV. It used no API key, paid API, MT5, model,
or order function. Inspect the immutable metadata with:

```powershell
Get-Content "data\raw\macro\fred\fred-xauusd-context-20260703-01\quality_report.json"
Get-Content "data\raw\macro\fred\fred-xauusd-context-20260703-01\manifest.json"
```

`already exists` means the ID is protected. To take a later snapshot, use a new
ID containing its actual retrieval date/time; never delete or overwrite the old
snapshot.

## Run the real macro as-of leakage audit now

Run this exact command once:

```powershell
python -m trading_app.services.macro_asof_audit --macro-snapshot "data\raw\macro\fred\fred-xauusd-context-20260703-01" --lifecycle-dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-two-year-01" --audit-id icmarkets-xauusd-fred-asof-20260703-01
```

Expected conservative result:

```text
macro as-of availability audit
TRAIN ... all_series_strict_coverage=0.000000
VALIDATION ... all_series_strict_coverage=0.000000
TEST ... all_series_strict_coverage=0.000000
safe_for_retraining=False holdout_opened=False
wrote macro as-of audit data\research\xauusd\macro_asof_audits\icmarkets-xauusd-fred-asof-20260703-01.json
```

Zero historical coverage is correct: the latest-vintage values were retrieved
on 3 July 2026 and cannot be pretended available in older lifecycle rows. Share
the terminal output after running it. `already exists` means it ran previously;
inspect the saved JSON instead:

```powershell
Get-Content "data\research\xauusd\macro_asof_audits\icmarkets-xauusd-fred-asof-20260703-01.json"
```

The artifact above was created by the Codex sandbox Windows account and is not
readable by the owner account. Do not change its ACL. Use the vintage-aware
replacement below.

## Collect the historical FRED/ALFRED vintages now

Confirm `.env` contains the real key and `.env.example` contains an empty
placeholder only:

```env
TRADE_AI_FRED_API_KEY=
```

Run this exact command from the owner's VS Code PowerShell terminal:

```powershell
python -m trading_app.services.fred_vintage_collect --from-date 2024-06-01 --to-date 2026-06-29 --realtime-through 2026-07-01 --collection-id fred-xauusd-vintages-20260703-01
```

June 1 supplies a warm-up observation before the XAUUSD development period.
July 1 is the latest conservatively completed FRED real-time date while it is
still July 2 UTC. The key is used in memory but is not written to the artifact.

Success ends with:

```text
wrote FRED vintage snapshot data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01 series=4 availability=fred_realtime_next_day api_key_persisted=False
```

Then inspect counts, revisions, and hashes:

```powershell
Get-Content "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01\quality_report.json"
Get-Content "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01\manifest.json"
```

Run the real leakage-safe coverage audit:

```powershell
python -m trading_app.services.macro_asof_audit --macro-snapshot "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01" --lifecycle-dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-two-year-01" --audit-id icmarkets-xauusd-fred-vintage-asof-20260703-01
```

Expected shape:

```text
macro as-of availability audit
TRAIN checkpoints=... all_series_strict_coverage=...
VALIDATION checkpoints=... all_series_strict_coverage=...
TEST checkpoints=... all_series_strict_coverage=...
safe_for_retraining=... holdout_opened=False
wrote macro as-of audit data\research\xauusd\macro_asof_audits\icmarkets-xauusd-fred-vintage-asof-20260703-01.json
```

Do not infer success from coverage alone. Share the terminal output and inspect:

```powershell
Get-Content "data\research\xauusd\macro_asof_audits\icmarkets-xauusd-fred-vintage-asof-20260703-01.json"
```

Common safe failures:

- `TRADE_AI_FRED_API_KEY is required`: add the real key to ignored `.env`;
- `fred_api_key must be...`: the local value is not exactly 32 lowercase
  alphanumeric characters;
- `real-time end must be before the retrieval date`: use a date at least one
  full UTC day earlier;
- `already exists`: inspect the immutable artifact or choose a genuinely new
  ID; never overwrite it;
- `FRED HTTP/network error`: no partial artifact is promoted; retry later;
- `hash mismatch`: stop and investigate the changed input.

## Build the point-in-time macro feature dataset

This command was completed and inspected on 3 July 2026. Do not rerun the same
immutable dataset ID:

```powershell
python -m trading_app.services.macro_feature_dataset --macro-snapshot "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01" --lifecycle-dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-two-year-01" --asof-audit "data\research\xauusd\macro_asof_audits\icmarkets-xauusd-fred-vintage-asof-20260703-01.json" --dataset-id icmarkets-xauusd-macro-context-two-year-01
```

Verified output:

```text
wrote macro feature dataset data\features\xauusd\macro_context\icmarkets-xauusd-macro-context-two-year-01 train=61607 validation=15068 test=14892 features=18 holdout_opened=False ml_training=False
```

Inspect the immutable output:

```powershell
Get-Content "data\features\xauusd\macro_context\icmarkets-xauusd-macro-context-two-year-01\quality_report.json"
Get-Content "data\features\xauusd\macro_context\icmarkets-xauusd-macro-context-two-year-01\manifest.json"
```

Success means all 91,567 checkpoints were written, no
`rows_skipped_insufficient_history` appears, all three split hashes exist, and
`holdout_file_opened`, `ml_training_performed`, and `orders_enabled` are false.
This command builds model inputs only; it does not establish predictive or
trading improvement.

## Train the paired price-plus-macro lifecycle logistic baseline

This command was completed and inspected on 3 July 2026. Do not rerun its
immutable research ID:

```powershell
python -m trading_app.services.lifecycle_macro_logistic_research --dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-position-lifecycle-two-year-01" --macro-features "data\features\xauusd\macro_context\icmarkets-xauusd-macro-context-two-year-01" --price-only-artifact "data\models\xauusd\lifecycle_logistic\icmarkets-xauusd-lifecycle-logistic-01" --research-id icmarkets-xauusd-lifecycle-macro-logistic-01
```

Verified output:

```text
horizon=5m  test_macro=-7.579108943595  test_price_only=-5.14861950376  test_delta=-2.430489439835
horizon=15m test_macro=-0.102559480894  test_price_only=-15.804353921333 test_delta=15.701794440439
horizon=60m test_macro=-6.98416917302   test_price_only=-9.941572824136  test_delta=2.957403651116
improved_all=False positive_all=False holdout_opened=False automatic_promotion=False
```

Inspect the paired report and hashes:

```powershell
Get-Content "data\models\xauusd\lifecycle_macro_logistic\icmarkets-xauusd-lifecycle-macro-logistic-01\report.json"
Get-Content "data\models\xauusd\lifecycle_macro_logistic\icmarkets-xauusd-lifecycle-macro-logistic-01\request.json"
Get-Content "data\models\xauusd\lifecycle_macro_logistic\icmarkets-xauusd-lifecycle-macro-logistic-01\manifest.json"
```

The model is rejected because every aggregate TEST utility remains below zero.
Positive deltas at 15/60 minutes mean macro context contains useful information,
not that the resulting linear policy is safe or profitable.

## Exness read-only preflight and availability

With the Exness block active in `.env`, these commands were completed on 3 July
2026. They are retained for audit and should not be rerun with the same IDs.

```powershell
python -m trading_app.services.mt5_recorder --once --run-id exness-preflight-20260703
```

```text
wrote data\raw\mt5\xauusd\2026-07-03.jsonl run_id=exness-preflight-20260703 spread_price=0.240 spread_points=240
```

```powershell
python -m trading_app.services.mt5_bar_history probe --from-date 2021-07-03 --to-date 2026-07-02 --chunk-days 31 --probe-id exness-xauusdm-m1-five-year-availability-01
```

Verified probe summary:

```text
bars=999523 available=34 unavailable=25 failed=0
first=2023-09-01T20:17:00+00:00 last=2026-07-02T23:59:00+00:00
```

## Exness full M1 collection and native audit

Completed immutable collection:

```powershell
python -m trading_app.services.mt5_bar_history collect --from-date 2023-09-01 --to-date 2026-07-02 --chunk-days 31 --dataset-id exness-xauusdm-m1-full-01
```

Verified summary: `written=34`, `failed=0`, `bars=999523`.

Completed native-boundary audit:

```powershell
python -m trading_app.services.mt5_native_bar_audit --source "data\raw\mt5\xauusd\bar_history\exness-exness-demo-xauusdm\exness-xauusdm-m1-full-01" --from-date 2026-06-22 --to-date 2026-06-26 --audit-id exness-xauusdm-native-h4-d1-20260622-26-01 --timeframes H4,D1
```

Verified result: H4 `30/30` and D1 `5/5` OHLC matches, UTC H4 starts at
`00/04/08/12/16/20`, D1 at `00:00`.

The derived-bar quality command does not accept a raw collection root. Its
safe `source_dataset_root` error is expected and is not a raw-data failure.

## Exness past-only feature dataset

This command was completed and inspected. Do not reuse its immutable ID:

```powershell
python -m trading_app.services.feature_dataset --source "data\raw\mt5\xauusd\bar_history\exness-exness-demo-xauusdm\exness-xauusdm-m1-full-01" --dataset-id exness-xauusdm-m1-features-full-01
```

Verified result:

```text
rows=999523 ok=816423 degraded=183100
first=2023-09-01T20:18:00+00:00 last=2026-07-03T00:00:00+00:00
wrote feature dataset data\features\xauusd\m1_checkpoint_features\exness-xauusdm-m1-features-full-01
```

Inspect without rebuilding:

```powershell
Get-Content "data\features\xauusd\m1_checkpoint_features\exness-xauusdm-m1-features-full-01\request.json"
Get-Content "data\features\xauusd\m1_checkpoint_features\exness-xauusdm-m1-features-full-01\manifest.json"
```

Do not run Exness path/barrier labels yet. First record the exact account
pricing type and commission per lot per side; those costs affect every label.

If activation is blocked by PowerShell execution policy, stop and inspect the
error before changing system settings.

## Check Python version

```powershell
python --version
```

Expected:

```text
Python 3.12...
```

Python 3.12 or newer is expected by `pyproject.toml`.

## Upgrade packaging tools

```powershell
python -m pip install --upgrade pip setuptools wheel
```

Meaning: updates the tools needed for package installation.

## Install the project in editable mode

Basic editable install:

```powershell
python -m pip install -e .
```

Editable install with MT5 support:

```powershell
python -m pip install -e ".[mt5]"
```

Use the MT5 version when running the real read-only MT5 recorder.

Expected success includes text like:

```text
Successfully installed trade-ai-0.1.0
```

Meaning: Python can import the local `trading_app` package without setting
`PYTHONPATH` manually.

## Run all tests

```powershell
python -m unittest discover -s tests -v
```

Expected success:

```text
Ran 128 tests in ...
OK
```

Meaning: the current configuration, read-only collection, storage, simulator,
fixed-baseline research, protocol, and prospective guardrail tests passed.

These tests do not prove the trading system works. They only prove the current
code behaves as expected under fake, mocked, and deterministic offline test
conditions.

## Run compile check

```powershell
python -m compileall -q src tests
```

Expected success: no output.

Meaning: Python can parse/compile the source and test files.

## Run the config check

```powershell
python -c "from trading_app.config import load_settings; s=load_settings(); print(s.mode.value, s.canonical_symbol, s.account_type)"
```

Expected default output:

```text
COLLECTION XAUUSD demo
```

Meaning: `.env` / environment configuration loads and the project is in safe
collection/demo mode for XAUUSD.

## Create or edit `.env`

Open `.env` in Notepad:

```powershell
notepad .env
```

Or edit `.env` directly inside VS Code.

Do not commit `.env`.

Do not put these in `.env`:

- broker account number;
- broker login password;
- investor password;
- API tokens;
- paid data credentials.

## `.env` for ICMarkets Demo

Use this before collecting an ICMarkets Demo row:

```env
TRADE_AI_MODE=COLLECTION
TRADE_AI_CANONICAL_SYMBOL=XAUUSD
TRADE_AI_BROKER_SYMBOL=XAUUSD
TRADE_AI_BROKER_NAME=ICMarkets
TRADE_AI_BROKER_SERVER=ICMarkets-Demo
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=3
TRADE_AI_ACCOUNT_TYPE=demo
TRADE_AI_DATA_DIR=data
TRADE_AI_LOG_DIR=logs
TRADE_AI_ALLOW_REAL_MT5=true
TRADE_AI_MT5_TERMINAL_PATH=
TRADE_AI_MT5_MAX_TICK_AGE_SECONDS=300
```

If the ICMarkets symbol shown in MT5 Market Watch is not exactly `XAUUSD`,
change only:

```env
TRADE_AI_BROKER_SYMBOL=...
```

## `.env` for Exness Demo

Use this before collecting an Exness Demo row:

```env
TRADE_AI_MODE=COLLECTION
TRADE_AI_CANONICAL_SYMBOL=XAUUSD
TRADE_AI_BROKER_SYMBOL=XAUUSDm
TRADE_AI_BROKER_NAME=Exness
TRADE_AI_BROKER_SERVER=Exness-Demo
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=0
TRADE_AI_ACCOUNT_TYPE=demo
TRADE_AI_DATA_DIR=data
TRADE_AI_LOG_DIR=logs
TRADE_AI_ALLOW_REAL_MT5=true
TRADE_AI_MT5_TERMINAL_PATH=
TRADE_AI_MT5_MAX_TICK_AGE_SECONDS=300
```

If the Exness symbol shown in MT5 Market Watch is not exactly `XAUUSD`, change
only:

```env
TRADE_AI_BROKER_SYMBOL=...
```

Examples might include broker-specific suffixes such as `XAUUSDm`, but always
use the exact symbol visible in your MT5 Market Watch.

## Run one read-only XAUUSD MT5 collection

First:

1. Open the MT5 desktop app.
2. Log in to the intended demo account.
3. Confirm XAUUSD is visible and updating in Market Watch.
4. Confirm `.env` labels match the broker you are logged into.

Then run:

```powershell
python -m trading_app.services.mt5_recorder --once
```

Optional explicit run ID:

```powershell
python -m trading_app.services.mt5_recorder --once --run-id icmarkets-xauusd-manual-check
```

Expected success:

```text
wrote data\raw\mt5\xauusd\YYYY-MM-DD.jsonl run_id=... spread_price=... spread_points=...
```

Meaning: the recorder appended one XAUUSD bid/ask observation to the JSONL file.

Important: the MT5 desktop app controls which broker account data is read.
`.env` controls how the saved row is labeled and where it is saved.

## Run a controlled read-only XAUUSD MT5 collection loop

First:

1. Open the MT5 desktop app.
2. Log in to the intended demo account.
3. Confirm XAUUSD is visible and updating in Market Watch.
4. Confirm `.env` labels match the broker you are logged into.

Collect 5 successful samples, one every 10 seconds:

```powershell
python -m trading_app.services.mt5_recorder --loop --interval-seconds 10 --samples 5
```

For serious broker comparison, use an explicit run ID:

```powershell
python -m trading_app.services.mt5_recorder --loop --interval-seconds 10 --samples 5 --run-id icmarkets-xauusd-clean-test
```

Expected per-sample output:

```text
wrote data\raw\mt5\xauusd\YYYY-MM-DD.jsonl run_id=... spread_price=... spread_points=...
```

Expected final summary:

```text
loop summary run_id=... attempts=5 written=5 failures=0 stopped_by_user=False last_output_path=data\raw\mt5\xauusd\YYYY-MM-DD.jsonl
```

Run until you press Ctrl+C:

```powershell
python -m trading_app.services.mt5_recorder --loop --interval-seconds 60
```

When stopped with Ctrl+C, the summary should include:

```text
stopped_by_user=True
```

Meaning: the loop stopped gracefully and closed the MT5 connection.

If a sample fails safely, the loop prints an error like:

```text
MT5 recorder loop sample failed safely: ...
```

and continues after the configured interval.

Safe loop failures are counted in:

```text
failures=...
```

## Inspect saved XAUUSD rows

For today:

```powershell
Get-Content data\raw\mt5\xauusd\2026-06-26.jsonl -Tail 5
```

Replace the date with the current collection date when needed.

Expected: JSON lines containing fields such as:

```json
"broker_name": "ICMarkets"
```

or:

```json
"broker_name": "Exness"
```

Also inspect:

```json
"collection_run_id": "..."
"collection_mode": "..."
"collection_started_at": "..."
"bid": "..."
"ask": "..."
"spread_price": "..."
"spread_points": "..."
"event_time": "..."
"received_at": "..."
"source_event_time": "..."
"source_timestamp_status": "..."
"source_time_offset_ms": ...
"source_time_raw": {...}
```

Timestamp field meanings:

- `collection_run_id`: explicit or auto-generated ID for one recorder command;
- `collection_mode`: `once` or `loop`;
- `collection_started_at`: UTC timestamp when that recorder command started;
- `received_at`: local UTC timestamp when the Python recorder received the tick;
- `source_event_time`: timestamp reported by MT5 from the raw `time_msc` or
  `time` field;
- `event_time`: timestamp the app trusts for this row;
- `source_timestamp_status=OK`: MT5 source time was usable;
- `source_timestamp_status=MISSING`: MT5 did not provide source time;
- `source_timestamp_status=FUTURE_ADJUSTED`: MT5 source time was ahead of local
  receive time, so the app saved the raw source time but used `received_at` as
  the trusted `event_time`;
- `source_time_offset_ms`: local receive time minus source event time. Negative
  values mean MT5 source time was ahead of local receive time;
- `source_time_raw`: raw MT5 timestamp fields saved for audit/debugging.

## Check Git status

```powershell
git status --short
```

Meaning:

- lines beginning with `M` are modified tracked files;
- lines beginning with `??` are new untracked files;
- `.env`, `venv/`, and `data/` should not appear.

If `data/` or `.env` appears in Git status, stop and check `.gitignore` before
committing.

## Important `.env` rule for broker switching

Keep only one active broker configuration at a time.

For example, do not leave two active `TRADE_AI_BROKER_SYMBOL` lines uncommented.
The dotenv loader will use the last value it reads, which can make the labels
and symbol confusing.

When recording ICMarkets, active lines should look like:

```env
TRADE_AI_BROKER_SYMBOL=XAUUSD
TRADE_AI_BROKER_NAME=ICMarkets
TRADE_AI_BROKER_SERVER=ICMarkets-Demo
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=3
```

When recording Exness, active lines should look like:

```env
TRADE_AI_BROKER_SYMBOL=XAUUSDm
TRADE_AI_BROKER_NAME=Exness
TRADE_AI_BROKER_SERVER=Exness-Demo
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=0
```

## Common setup errors

### `ModuleNotFoundError: No module named 'trading_app'`

Meaning: editable install did not run in the active venv, or VS Code is using
the wrong Python interpreter.

Fix:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
```

### `No module named MetaTrader5`

Meaning: the MT5 optional dependency is not installed in the active venv.

Fix:

```powershell
python -m pip install -e ".[mt5]"
```

### `MT5 initialize failed`

Meaning: the Python `MetaTrader5` package could not connect to the local MT5
desktop terminal.

Check:

- MT5 desktop app is installed;
- MT5 desktop app is open;
- you are logged in;
- `TRADE_AI_MT5_TERMINAL_PATH` is blank or points to the correct
  `terminal64.exe`.

### `MT5 account is not demo`

Meaning: MT5 reported a non-demo account.

Fix: log into a demo account in the MT5 desktop app.

### `MT5 symbol not found`

Meaning: the configured `TRADE_AI_BROKER_SYMBOL` is not available in MT5.

Fix:

- check the exact symbol name in MT5 Market Watch;
- update `TRADE_AI_BROKER_SYMBOL` in `.env`;
- run the recorder again.

### `latest tick ... is stale`

Meaning: MT5 returned a tick older than
`TRADE_AI_MT5_MAX_TICK_AGE_SECONDS`.

Common causes:

- MT5 is not connected;
- the account was just switched and quotes have not refreshed yet;
- XAUUSD is not visible/updating;
- market is closed or quiet;
- the broker symbol is wrong.

Do not treat stale data as valid collection data.

## Broker comparison workflow so far

### ICMarkets Demo

1. Log into ICMarkets Demo in MT5 desktop.
2. Set `.env` broker labels to ICMarkets.
3. Run:

```powershell
python -m trading_app.services.mt5_recorder --once
```

4. Inspect:

```powershell
Get-Content data\raw\mt5\xauusd\2026-06-26.jsonl -Tail 5
```

Confirm the row says:

```json
"broker_name": "ICMarkets"
```

### Exness Demo

1. Log into Exness Demo in MT5 desktop.
2. Set `.env` broker labels to Exness.
3. Run:

```powershell
python -m trading_app.services.mt5_recorder --once
```

4. Inspect:

```powershell
Get-Content data\raw\mt5\xauusd\2026-06-26.jsonl -Tail 5
```

Confirm the row says:

```json
"broker_name": "Exness"
```

## Run the broker spread scorecard report

Summarize all saved XAUUSD JSONL files:

```powershell
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd
```

Summarize all saved XAUUSD JSONL files, excluding old placeholder/unlabeled
setup rows:

```powershell
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd --exclude-unlabeled
```

Include symbol specification details:

```powershell
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd --exclude-unlabeled --details
```

Group broker scorecards by collection run:

```powershell
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd --exclude-unlabeled --details --by-run
```

Show only one collection run:

```powershell
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd --exclude-unlabeled --details --run-id icmarkets-xauusd-clean-01
```

Expected summary shape:

```text
broker     server          symbol   n  first  last  min   avg      p50  p90  p95  max   timestamp_status
---------  --------------  -------  -  -----  ----  ----  -------  ---  ---  ---  ----  ----------------
ICMarkets  ICMarkets-Demo  XAUUSD   8  ...    ...   0.16  0.18875  ...  ...  ...  0.2   ...
Exness     Exness-Demo     XAUUSDm  8  ...    ...   0.24  0.24     ...  ...  ...  0.24  ...
```

Meaning:

- `n`: number of saved observations for that broker/symbol group;
- `min`, `avg`, `p50`, `p90`, `p95`, `max`: spread in price units, not broker
  points;
- `timestamp_status`: counts of source timestamp quality statuses;
- lower spread values are cheaper in that collection window.

Important: this report reads saved JSONL only. It does not connect to MT5 and
does not place trades.

To summarize only one date file:

```powershell
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd\2026-06-26.jsonl --exclude-unlabeled --details
```

Summarize only a received-at time window:

```powershell
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd --exclude-unlabeled --details --from "2026-06-26T18:00:00+00:00" --to "2026-06-26T20:10:00+00:00"
```

Time filters must include a timezone offset such as `+00:00`.

## Run the MT5 data-quality report

Summarize data quality for saved XAUUSD rows:

```powershell
python -m trading_app.services.data_quality_report --input data\raw\mt5\xauusd --exclude-unlabeled --expected-interval-seconds 60
```

Summarize data quality for a specific received-at time window:

```powershell
python -m trading_app.services.data_quality_report --input data\raw\mt5\xauusd --exclude-unlabeled --expected-interval-seconds 60 --from "2026-06-26T18:00:00+00:00" --to "2026-06-26T20:10:00+00:00"
```

Group data quality by collection run:

```powershell
python -m trading_app.services.data_quality_report --input data\raw\mt5\xauusd --exclude-unlabeled --expected-interval-seconds 60 --by-run
```

Show data quality for one collection run:

```powershell
python -m trading_app.services.data_quality_report --input data\raw\mt5\xauusd --exclude-unlabeled --expected-interval-seconds 60 --run-id icmarkets-xauusd-clean-01
```

Expected output shape:

```text
broker     server          symbol   n   expected  missing_est  first  last  max_gap_s  avg_gap_s  gap_count  dupes  max_tick_age_ms  max_abs_src_offset_ms  spread_min  spread_max  timestamp_status
---------  --------------  -------  --  --------  -----------  -----  ----  ---------  ---------  ---------  -----  ---------------  ---------------------  ----------  ----------  ----------------
ICMarkets  ICMarkets-Demo  XAUUSD   48  48        0            ...    ...   60.004     60.002     0          0      0                ...                    0.15        0.21        ...
Exness     Exness-Demo     XAUUSDm  60  78        18           ...    ...   1154.906   78.56      1          0      833              ...                    0.24        0.24        ...
```

Meaning:

- `n`: actual saved observations in the selected data;
- `expected`: estimated number of samples if the selected period had no gaps;
- `missing_est`: estimated missing samples;
- `max_gap_s`: largest gap between two saved rows;
- `avg_gap_s`: average gap between saved rows;
- `gap_count`: number of gaps larger than `expected interval * 1.5`;
- `dupes`: duplicate `received_at` timestamps;
- `max_tick_age_ms`: largest trusted source-tick age;
- `max_abs_src_offset_ms`: largest absolute offset between MT5 source timestamp
  and local receive time;
- `spread_min` / `spread_max`: observed spread range in price units.

Important: if you run the data-quality report across all files, old setup/test
sessions can create large gap and missing-sample estimates. Use `--from` and
`--to` when you want to inspect one serious collection window.

## Clean sequential broker comparison with one MT5 terminal

Because one MT5 desktop terminal can only be logged into one account at a time,
collect ICMarkets and Exness sequentially. Use explicit run IDs so reports do
not mix setup rows, one-shot rows, and loop rows.

### ICMarkets clean run

1. Log into ICMarkets Demo in the MT5 desktop app.
2. Set `.env` active broker lines:

```env
TRADE_AI_BROKER_SYMBOL=XAUUSD
TRADE_AI_BROKER_NAME=ICMarkets
TRADE_AI_BROKER_SERVER=ICMarkets-Demo
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=3
```

3. Run:

```powershell
python -m trading_app.services.mt5_recorder --loop --interval-seconds 60 --samples 60 --run-id icmarkets-xauusd-clean-01
```

### Exness clean run

1. Log into Exness Demo in the MT5 desktop app.
2. Set `.env` active broker lines:

```env
TRADE_AI_BROKER_SYMBOL=XAUUSDm
TRADE_AI_BROKER_NAME=Exness
TRADE_AI_BROKER_SERVER=Exness-Demo
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=0
```

3. Run:

```powershell
python -m trading_app.services.mt5_recorder --loop --interval-seconds 60 --samples 60 --run-id exness-xauusdm-clean-01
```

### Compare clean runs

Show both runs grouped:

```powershell
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd --exclude-unlabeled --details --by-run
```

Show one run at a time:

```powershell
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd --exclude-unlabeled --details --run-id icmarkets-xauusd-clean-01
python -m trading_app.services.broker_scorecard_report --input data\raw\mt5\xauusd --exclude-unlabeled --details --run-id exness-xauusdm-clean-01
```

### Check clean-run quality

Show all runs grouped:

```powershell
python -m trading_app.services.data_quality_report --input data\raw\mt5\xauusd --exclude-unlabeled --expected-interval-seconds 60 --by-run
```

Show one run at a time:

```powershell
python -m trading_app.services.data_quality_report --input data\raw\mt5\xauusd --exclude-unlabeled --expected-interval-seconds 60 --run-id icmarkets-xauusd-clean-01
python -m trading_app.services.data_quality_report --input data\raw\mt5\xauusd --exclude-unlabeled --expected-interval-seconds 60 --run-id exness-xauusdm-clean-01
```

## Download the same historical XAUUSD window from both brokers

This collector downloads history already held by MT5. It does not wait for the
requested period to pass in real time. A one-hour request normally completes in
seconds, although MT5 may take longer while it fetches uncached broker history.

The window is start-inclusive and end-exclusive. Both times must include a
timezone and must be exact minute boundaries. One command is limited to 24 hours
to prevent an unexpectedly large tick download from exhausting local memory.

Use a new `--run-id` every time. Existing historical runs are immutable and the
command refuses to overwrite one.

### Download ICMarkets history

1. Log into ICMarkets Demo in MT5.
2. Activate the ICMarkets block in `.env`:

```env
TRADE_AI_BROKER_SYMBOL=XAUUSD
TRADE_AI_BROKER_NAME=ICMarkets
TRADE_AI_BROKER_SERVER=ICMarkets-Demo
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=3
```

3. Download one previously completed UTC hour:

```powershell
python -m trading_app.services.mt5_history_recorder --from "2026-06-29T09:00:00+00:00" --to "2026-06-29T10:00:00+00:00" --run-id icmarkets-history-20260629-0900-normalized
```

### Download Exness history for the exact same window

1. Log into Exness Demo in MT5.
2. Activate the Exness block in `.env`:

```env
TRADE_AI_BROKER_SYMBOL=XAUUSDm
TRADE_AI_BROKER_NAME=Exness
TRADE_AI_BROKER_SERVER=Exness-Demo
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=0
```

3. Request the same timestamps with a different run ID:

```powershell
python -m trading_app.services.mt5_history_recorder --from "2026-06-29T09:00:00+00:00" --to "2026-06-29T10:00:00+00:00" --run-id exness-history-20260629-0900-normalized
```

`TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS` converts each broker's historical
server-clock timestamps to canonical UTC. Real live observations measured
ICMarkets approximately three hours ahead of UTC and Exness approximately on
UTC. Do not compare old `*-history-20260629-1200` runs with each other: they
were collected before this normalization and represent different real hours.

Successful output has this shape:

```text
wrote historical run run_id=... ticks=... bars=60/60 missing_bars=0 spread_p50=... spread_p90=... spread_p99=... manifest=data\raw\mt5\xauusd\history\...\manifest.json
```

The files for each run are:

```text
ticks.jsonl
bars_m1.jsonl
manifest.json
```

The historical `retrieved_at` time is the download time. It is not the original
live arrival time, so historical rows cannot measure live feed latency or the
percentage of ticks that arrived stale. The existing live snapshot recorder is
the source for those measurements.

### Compare every saved historical run

```powershell
python -m trading_app.services.mt5_history_report --input data\raw\mt5\xauusd\history
```

The report shows configured clock offset, tick count, M1 bar coverage, missing
bars, largest inter-tick gap, bar gaps, and spread p50/p90/p99/maximum for each
broker run.

### Historical recorder errors

- `historical run already exists`: the run ID was already used; choose a new ID.
- `returned no ticks` or `returned no M1 bars`: the broker has no accessible
  history for that symbol/window, the market was closed, or MT5 has not loaded it.
- `must include a timezone offset`: add `+00:00` for UTC.
- `exact minute boundaries`: remove seconds/microseconds from the requested times.
- `limited to 24 hours`: split a larger period into separate daily runs.
- `symbol not found`: switch `.env` between `XAUUSD` and `XAUUSDm` as appropriate.

## Run one offline event-driven XAUUSD simulation

This command reads an existing normalized historical run. It does not connect
to MT5, does not inspect the currently logged-in account, and cannot place an
order. The input is an explicit hypothetical trade plan.

Use the selected ICMarkets normalized run:

```powershell
python -m trading_app.services.simulator_replay --input "data\raw\mt5\xauusd\history\icmarkets-icmarkets-demo-xauusd\icmarkets-history-20260629-0900-normalized" --simulation-id icmarkets-long-example-01 --signal-time "2026-06-29T09:05:00+00:00" --side long --volume 0.01 --stop-distance 1.00 --target-distance 2.00 --latency-ms 250 --slippage-points 1 --commission-per-lot-per-side 3.50 --max-quote-gap-seconds 5
```

Use a new `--simulation-id` for every run. Successful output has this shape:

```text
offline simulation id=... status=COMPLETED exit_reason=STOP entry=... exit=... net_pnl=... output=data\simulations\xauusd\....json
```

Argument meanings:

- `--signal-time`: historical UTC time when the hypothetical plan becomes known;
- `--side`: `long` or `short`;
- `--volume`: broker lots, validated against minimum, maximum, and volume step;
- `--stop-distance`: price distance from simulated entry to stop;
- `--target-distance`: price distance from simulated entry to target;
- `--latency-ms`: delay before the first eligible broker quote;
- `--slippage-points`: adverse slippage applied at both entry and exit;
- `--commission-per-lot-per-side`: commission for one lot on one side;
- `--max-quote-gap-seconds`: maximum trusted gap between consecutive quotes.

The example commission `3.50` is a declared research assumption, not a measured
ICMarkets account fact. Replace it after the account's actual commission is
measured. The CLI requires all cost assumptions so zero cost is never silently
assumed.

Simulator statuses:

- `COMPLETED`: target, stop, or end-of-data exit was simulated;
- `NO_FILL`: no quote existed after the latency-adjusted signal time;
- `CENSORED`: an excessive quote gap made the path untrustworthy; P&L is not
  invented across that gap.

Common errors:

- `legacy history run has no UTC normalization metadata`: use a `*-normalized`
  historical run;
- `volume_step`: choose a volume such as `0.01`, `0.02`, or another broker-valid
  increment;
- `stop_distance ... stops level`: the hypothetical stop is closer than broker
  rules permit;
- `not aligned to tick_size`: use price distances divisible by the broker tick
  size (`0.01` for the selected ICMarkets XAUUSD run);
- `simulation result already exists`: use a new simulation ID.

The JSON result is saved under:

```text
data\simulations\xauusd\<simulation-id>.json
```

This directory is ignored by Git.

## Run an offline batch and cost-stress report

The committed example contains five arbitrary accounting smoke-test plans. They
are not strategy signals and their profitability is not evidence of an edge.

```powershell
python -m trading_app.services.simulator_batch --input "data\raw\mt5\xauusd\history\icmarkets-icmarkets-demo-xauusd\icmarkets-history-20260629-0900-normalized" --plans "examples\xauusd_batch_plans.jsonl" --batch-id icmarkets-accounting-smoke-01 --slippage-points 1 --commission-per-lot-per-side 3.50 --max-quote-gap-seconds 5 --cost-multipliers "1,1.5,2"
```

Use a new `--batch-id` for each run. The report prints one row for each cost
scenario and saves the full plans/results under:

```text
data\simulations\xauusd\batches\<batch-id>.json
```

Reported metrics:

- completed, censored, and no-fill plan counts;
- wins, losses, and breakeven results;
- target, stop, and end-of-data exit counts in the JSON artifact;
- total net P&L and mean P&L per completed plan (`expectancy`);
- gross-profit divided by gross-loss (`profit_factor`);
- sequential result-curve maximum drawdown;
- average MFE and MAE in the JSON artifact.

The `1.5x` and `2x` scenarios multiply declared slippage and commission. The
historical bid/ask spread is already present in each quote and is not multiplied.

Important limitation: each plan is simulated independently. The current
drawdown is the cumulative result sequence ordered by signal time; it is not yet
a capital-aware portfolio simulation and does not resolve overlapping positions.

Example plan JSONL row:

```json
{"simulation_id":"plan-001","signal_time":"2026-06-29T09:05:00+00:00","side":"LONG","volume":"0.01","stop_distance":"1.00","target_distance":"2.00","latency_ms":250}
```

Common errors:

- `batch plan file does not exist`: check the `--plans` path;
- `simulation_id values must be unique`: every JSONL plan needs a unique ID;
- `batch simulation report already exists`: choose a new `--batch-id`;
- `CENSORED` results: the historical quote path exceeded the declared safe gap;
  these plans are excluded from expectancy and P&L rather than guessed.

## Generate and evaluate deterministic XAUUSD baselines

This command generates plans from completed M1 bars and evaluates them through
the same bid/ask simulator. It remains entirely offline and does not connect to
MT5.

```powershell
python -m trading_app.services.baseline_research --input "data\raw\mt5\xauusd\history\icmarkets-icmarkets-demo-xauusd\icmarkets-history-20260629-0900-normalized" --research-id icmarkets-baselines-01 --lookback-bars 5 --decision-interval-minutes 5 --volume 0.01 --stop-distance 1.00 --target-distance 2.00 --latency-ms 250 --slippage-points 1 --commission-per-lot-per-side 3.50 --max-quote-gap-seconds 5 --cost-multipliers "1,1.5,2"
```

Use a new `--research-id` if that ID already exists.

Baseline definitions:

- `NO_TRADE`: generates no plans and provides the zero-return reference;
- `TREND`: long when the completed bar closes above the prior lookback's average
  close; short when it closes below;
- `MEAN_REVERSION`: short above the prior lookback high and long below its low;
- `BREAKOUT`: long above the prior lookback high and short below its low.

Leakage and data-quality rules:

- a plan is timestamped only after the current M1 bar has completed;
- only earlier completed bars are used in the lookback;
- a lookback crossing a missing M1 bar is skipped;
- entry still occurs only on a later latency-eligible tick;
- excessive quote gaps still censor results.

The output compares every baseline at `1x`, `1.5x`, and `2x` declared costs.
The full report is saved under:

```text
data\simulations\xauusd\baselines\<research-id>.json
```

Important: one historical hour is an engineering smoke test, not enough data to
select or approve a strategy. These rules are fixed references against which
future models must improve after costs.

## Backfill the same ICMarkets UTC session across several trading days

This reads history already available through the logged-in ICMarkets demo
terminal. It does not wait for the dates to pass and normally finishes in
seconds or minutes.

Confirm the ICMarkets block is active in `.env`:

```env
TRADE_AI_BROKER_SYMBOL=XAUUSD
TRADE_AI_BROKER_NAME=ICMarkets
TRADE_AI_BROKER_SERVER=ICMarkets-Demo
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=3
```

Log into ICMarkets Demo in MT5, then run one command:

```powershell
python -m trading_app.services.mt5_history_backfill --from-date 2026-06-22 --to-date 2026-06-26 --session-start 09:00 --session-end 10:00 --run-prefix icmarkets-xauusd-0900utc
```

Each date receives an immutable run ID such as:

```text
icmarkets-xauusd-0900utc-20260622-0900-1000
```

Statuses:

- `WRITTEN`: ticks, M1 bars, quality summary, and manifest were saved;
- `SKIPPED_EXISTING`: that exact immutable run already exists;
- `SKIPPED_WEEKEND`: Saturday/Sunday was intentionally not requested;
- `FAILED`: MT5 had no accessible data or another safe read error occurred;
  later dates are still attempted.

Successful final output should resemble:

```text
backfill summary written=5 skipped_existing=0 skipped_weekend=0 failed=0
```

Then inspect all history runs:

```powershell
python -m trading_app.services.mt5_history_report --input data\raw\mt5\xauusd\history
```

The command is limited to 31 calendar days per invocation and same-day UTC
sessions. It never places orders.

## Evaluate fixed baselines across the five clean ICMarkets days

This command discovers only runs beginning with
`icmarkets-xauusd-0900utc`, verifies complete bars and compatible broker
specifications, orders them chronologically, and evaluates each fixed baseline
per day and in aggregate.

```powershell
python -m trading_app.services.multi_run_baseline_research --history-root "data\raw\mt5\xauusd\history" --run-prefix "icmarkets-xauusd-0900utc" --research-id icmarkets-multirun-baselines-01 --lookback-bars 5 --decision-interval-minutes 5 --volume 0.01 --stop-distance 1.00 --target-distance 2.00 --latency-ms 250 --slippage-points 1 --commission-per-lot-per-side 3.50 --max-quote-gap-seconds 5 --cost-multipliers "1,1.5,2"
```

Use a new `--research-id` if the report already exists.

The command prints:

1. every selected source run in chronological order;
2. aggregate baseline metrics at `1x`, `1.5x`, and `2x` costs;
3. base-cost metrics for each baseline on each day.

The immutable full report is written under:

```text
data\simulations\xauusd\multi_run_baselines\<research-id>.json
```

Safety rules:

- runs with missing M1 bars are rejected;
- legacy unnormalized runs are rejected by the replay loader;
- different broker/symbol specifications cannot be combined;
- overlapping historical windows are rejected;
- results stay in chronological day/signal order;
- quote gaps still censor affected plans rather than fabricating P&L.

This is a fixed-rule multi-day evaluation, not yet train/validation walk-forward
model fitting. Five one-hour sessions are still a small engineering dataset.

## Run the engineering walk-forward baseline selector

This uses an expanding chronological fold with:

- training: June 22–24;
- validation: June 25;
- test: June 26;
- baseline selection based only on training expectancy at `2x` costs;
- `NO_TRADE` as the conservative fallback when no active baseline has positive
  training expectancy.

```powershell
python -m trading_app.services.walk_forward_research --history-root "data\raw\mt5\xauusd\history" --run-prefix "icmarkets-xauusd-0900utc" --research-id icmarkets-walk-forward-01 --lookback-bars 5 --decision-interval-minutes 5 --volume 0.01 --stop-distance 1.00 --target-distance 2.00 --latency-ms 250 --slippage-points 1 --commission-per-lot-per-side 3.50 --max-quote-gap-seconds 5 --cost-multipliers "1,1.5,2" --minimum-training-runs 3 --validation-runs 1 --test-runs 1 --selection-cost-multiplier 2
```

Use a new `--research-id` if that report already exists.

Output columns:

- `selected`: baseline selected using training runs only;
- `train_exp` / `train_net`: selected baseline's training result at `2x` costs;
- `validation_exp` / `validation_net`: unchanged result on the next day;
- `test_exp` / `test_net`: unchanged result on the final day.

The immutable report is written under:

```text
data\simulations\xauusd\walk_forward\<research-id>.json
```

The report explicitly stores `untouched_final_holdout=false`. We have already
viewed these five days, so this validates the code's chronological separation
but is not a legitimate unseen final performance claim.

## Current step: probe ICMarkets native M1 history availability

This command reads native M1 bars only. It does not download ticks, derive
larger timeframes, train a model, connect to an order API, or place a trade.

Before running it:

1. Open the repository root in VS Code.
2. Select `venv\Scripts\python.exe` as the Python interpreter.
3. Log into the ICMarkets Demo account in the MT5 desktop terminal.
4. Keep the active ICMarkets block in `.env` and add/confirm:

   ```env
   TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=3
   TRADE_AI_MT5_HISTORY_OFFSET_MODE=ICMARKETS_US_DST
   ```

   The fixed `3` remains the current/fallback summer observation. The seasonal
   mode applies ICMarkets GMT+2 in standard time and GMT+3 during US daylight
   saving when normalizing multi-year history.

5. In MT5, check **Tools > Options > Charts > Max bars in chart**. MT5 can
   return only history available to the terminal under that setting. Use the
   highest practical value and restart MT5 if you change it.

Run the automated tests first:

```powershell
venv\Scripts\python.exe -m unittest discover -s tests -v
```

Then probe five years in 31-day requests:

```powershell
venv\Scripts\python.exe -m trading_app.services.mt5_bar_history probe --from-date 2021-06-30 --to-date 2026-06-29 --chunk-days 31 --probe-id icmarkets-xauusd-m1-five-year-availability-01
```

The command prints one line per requested calendar chunk. Important statuses:

- `AVAILABLE`: MT5 returned native M1 bars for that chunk;
- `UNAVAILABLE`: MT5 returned no bars for that chunk, commonly because older
  terminal history is unavailable;
- `FAILED`: an actual read, validation, configuration, or storage error occurred.

The final line resembles:

```text
bar history summary mode=probe bars=... estimated_jsonl_mb=... available=... unavailable=... failed=0 first=... last=... report=data\research\xauusd\bar_history_probes\icmarkets-xauusd-m1-five-year-availability-01.json
```

The estimate helps plan disk use; the probe does not save the market bars. The
immutable JSON report records every chunk, returned coverage, duplicates,
ordering problems, observed gaps, and earliest/latest available bars.

Common safe errors:

- `report already exists`: the probe ID is immutable; inspect the existing
  report or use a deliberate new ID;
- every chunk is `UNAVAILABLE`: verify ICMarkets login, symbol, chart-history
  setting, terminal history loading, and the seasonal history mode in `.env`;
- `ICMarkets bulk history requires ... ICMARKETS_US_DST`: add the required mode
  to your local `.env`; fixed `+3` alone would shift winter history by one hour;
- `to-date must be a completed UTC date before today`: the bulk collector does
  not accept a current or future partial day;
- `MT5 initialize failed`: open/login to the local demo terminal and confirm the
  optional MT5 package is installed;
- `FAILED` or `quality=BLOCKED`: stop and inspect the exact chunk error before
  collecting a training dataset.

Do not start the full collection until the probe report has been inspected.
Once approved, the planned two-year collection command is:

```powershell
venv\Scripts\python.exe -m trading_app.services.mt5_bar_history collect --from-date 2024-06-30 --to-date 2026-06-29 --chunk-days 31 --dataset-id icmarkets-xauusd-m1-two-year-01
```

Collection writes immutable chunk directories under:

```text
data\raw\mt5\xauusd\bar_history\<broker>\<dataset-id>\chunks\
```

Running the exact collection command again resumes safely: saved chunks are
hash-verified and reported as `SKIPPED_EXISTING`; missing/failed chunks are
requested again. Reusing the dataset ID with different dates or chunk size is
rejected.

The probe `icmarkets-xauusd-m1-five-year-availability-01` was inspected on 1
July 2026. It found 998,907 bars, zero failed chunks, and available history from
1 September 2023 through 29 June 2026. The one-million-bar MT5 chart limit is
enough for the approved two-year core dataset. The collection command above is
now approved.

## Derive complete UTC intraday timeframes after M1 collection

Run this only after the two-year collection ends with `failed=0` and no source
chunk has `quality=BLOCKED`:

```powershell
venv\Scripts\python.exe -m trading_app.services.bar_history_resample --input "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-m1-two-year-01" --derivation-id icmarkets-xauusd-intraday-two-year-01 --timeframes "M3,M5,M10,M15,M30,M45,H1,H4"
```

The command verifies every source JSONL hash and row count before reading it. It
creates UTC-epoch-aligned bars using the first open, maximum high, minimum low,
final close, summed volume, and maximum source spread points.

A larger bar is written only when every expected M1 minute is present. Missing
or rollover-crossing buckets are dropped and counted as `incomplete_buckets` and
`ignored_m1_bars`; prices are never invented.

Successful output resembles:

```text
bar-history resampling summary source_chunks=... written=... skipped_existing=0 complete_bars=... incomplete_buckets=... ignored_m1_bars=... output=data\normalized\mt5\xauusd\bar_history\icmarkets-xauusd-intraday-two-year-01
```

Running the same command again hash-verifies and safely skips existing derived
chunks. D1 is not generated yet: a correct daily completeness decision requires
broker session/holiday rules so normal rollover closure is not mistaken for
missing data.

## Audit the complete derived intraday dataset

```powershell
venv\Scripts\python.exe -m trading_app.services.bar_history_quality_report --input "data\normalized\mt5\xauusd\bar_history\icmarkets-xauusd-intraday-two-year-01"
```

This re-verifies every source and derived hash, then checks per-timeframe row
counts, UTC alignment, chronology, duplicates, complete-source counts, and
manifest counts. It writes `quality_report.json` beside the derived dataset.

The inspected two-year result is `state=OK`, with 24/24 source and derived
chunks, no duplicates, no ordering/alignment/source/manifest failures, and:

```text
M3   235313 bars  99.8138% complete buckets
M5   140981 bars  99.6234% complete buckets
M10   70230 bars  99.2426% complete buckets
M15   46650 bars  98.8829% complete buckets
M30   23063 bars  97.7577% complete buckets
M45   15029 bars  93.5105% complete buckets
H1    11269 bars  95.4676% complete buckets
H4     2543 bars  79.6430% complete buckets
```

The lower H4 completeness is expected from UTC H4 buckets crossing ICMarkets
daily rollover/weekend/holiday closures. This is evidence that session-aware
H4/D1 construction and native-bar comparison must come before those timeframes
are used as model inputs.

## Lock the prospective fixed-rule research protocol

> **Retired narrow experiment:** The commands in this section are retained only
> for audit/reproduction. The five one-hour development windows were an
> engineering smoke test, not enough to select a strategy. Do not collect July
> 1-6 specifically for this protocol and do not use its evaluator as a project
> gate. The active plan is `docs/xauusd_research_plan.md`.

No ML model has been trained. This command freezes the selected hand-written
mean-reversion rule and every assumption before collecting new unseen days.

```powershell
python -m trading_app.services.lock_research_protocol --walk-forward-report "data\simulations\xauusd\walk_forward\icmarkets-walk-forward-01.json" --protocol-id icmarkets-mean-reversion-prospective-01 --holdout-run-prefix icmarkets-xauusd-holdout-0900utc --minimum-holdout-runs 5
```

The locked protocol records:

- the five development run IDs and cutoff (`2026-06-26T10:00:00+00:00`);
- selected fixed rule (`MEAN_REVERSION`);
- exact lookback, cadence, volume, stop, target, latency, slippage, commission,
  quote-gap, and selection-cost assumptions;
- the positive training/validation results and negative test result;
- the future holdout prefix and minimum five unseen runs;
- `holdout_rule_changes_allowed=false`;
- `ml_training_allowed=false`;
- `demo_execution_allowed=false` and `live_trading_allowed=false`;
- SHA-256 hashes that detect changes to the source report or locked protocol.

The immutable protocol is written under:

```text
data\research_protocols\xauusd\<protocol-id>.json
```

Locking the rule does not promote it. It prevents changing the rule after seeing
future results. Future holdout failure means the rule remains rejected.

The baseline generator also skips a signal whose timestamp is at or beyond the
historical run's end, eliminating unobservable `10:00` right-edge plans.

## [Retired] Collect the locked prospective ICMarkets holdout

This documents the retired narrow experiment. It is not the current project
step and should not be run for strategy promotion. The command downloads
historical market data from the read-only ICMarkets demo terminal; it does not
place orders. The protocol supplies the fixed `09:00`-`10:00` UTC session, run
prefix, broker identity, and development cutoff.

The existing lock was created at `2026-06-30T06:38:49+00:00`. Therefore June 29
cannot count as prospective data. The first eligible session is June 30 from
09:00 to 10:00 UTC. In Dhaka that session ends at 16:00.

Before collecting:

1. Log into the ICMarkets Demo account in the MT5 desktop terminal.
2. Keep the ICMarkets block active in `.env`:

```env
TRADE_AI_CANONICAL_SYMBOL=XAUUSD
TRADE_AI_BROKER_SYMBOL=XAUUSD
TRADE_AI_BROKER_NAME=ICMarkets
TRADE_AI_BROKER_SERVER=ICMarkets-Demo
TRADE_AI_ACCOUNT_TYPE=demo
TRADE_AI_ALLOW_REAL_MT5=true
TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS=3
```

After 16:00 Dhaka time on June 30, run:

```powershell
venv\Scripts\python.exe -m trading_app.services.prospective_holdout_collect --protocol "data\research_protocols\xauusd\icmarkets-mean-reversion-prospective-01.json" --from-date 2026-06-30 --to-date 2026-06-30
```

Successful output ends like:

```text
holdout collection summary written=1 skipped_existing=0 skipped_weekend=0 failed=0
```

Check the saved manifest quality:

```powershell
venv\Scripts\python.exe -m trading_app.services.mt5_history_report --input "data\raw\mt5\xauusd\history"
```

The new holdout row must show `60/60` bars, `missing=0`, and a positive tick
count before that session can be evaluated.

Running the same command again is safe. The immutable run is not overwritten,
and the summary reports `written=0 skipped_existing=1`.

Five post-lock sessions are required: June 30, July 1, July 2, July 3, and July
6. After the July 6 session has ended, this single range command collects any
still-missing days, skips the weekend, and skips sessions already saved:

```powershell
venv\Scripts\python.exe -m trading_app.services.prospective_holdout_collect --protocol "data\research_protocols\xauusd\icmarkets-mean-reversion-prospective-01.json" --from-date 2026-06-30 --to-date 2026-07-06
```

Safety refusals:

- `must start after the protocol lock`: the requested session predates the
  immutable protocol and cannot be an unseen prospective observation;
- `session has not completed yet`: wait until after 10:00 UTC / 16:00 Dhaka;
- `local broker settings do not match`: activate the ICMarkets block in `.env`;
- `SKIPPED_EXISTING`: the date was already saved safely;
- `FAILED`: inspect the row's error; no order was attempted.

## [Retired] Evaluate the prospective holdout after all five sessions exist

Do not run this as a current project gate. It remains documented only so the
abandoned experiment is reproducible rather than hidden:

```powershell
venv\Scripts\python.exe -m trading_app.services.prospective_holdout_evaluate --protocol "data\research_protocols\xauusd\icmarkets-mean-reversion-prospective-01.json" --history-root "data\raw\mt5\xauusd\history" --evaluation-id icmarkets-prospective-holdout-01
```

The evaluator refuses to run before five complete matching sessions exist. It
checks the immutable protocol hash, source report hash, ICMarkets server and
XAUUSD symbol, run prefix, exact UTC session, post-lock timestamps, and complete
M1 bars. It then evaluates only the frozen `MEAN_REVERSION` rule at the frozen
`2x` cost assumption and writes:

```text
data\simulations\xauusd\prospective_holdout\<evaluation-id>.json
```

This remains offline research. It does not train ML, connect the simulator to
MT5, submit orders, or promote the rule automatically.

## Exness Standard labels and first comparable baseline

The active Exness symbol `XAUUSDm` identifies Standard pricing. Use zero
separate commission; observed spread is already present in the source bars.
These immutable IDs have already been built and must not be rerun unchanged.

```powershell
python -m trading_app.services.path_label_dataset --source "data\raw\mt5\xauusd\bar_history\exness-exness-demo-xauusdm\exness-xauusdm-m1-full-01" --dataset-id exness-xauusdm-path-labels-full-01 --horizons "2,5,10,15,30,60,240,1440" --slippage-points-per-side 1 --commission-per-lot-per-side 0

python -m trading_app.services.barrier_label_dataset --source "data\raw\mt5\xauusd\bar_history\exness-exness-demo-xauusdm\exness-xauusdm-m1-full-01" --dataset-id exness-xauusdm-barrier-labels-full-01 --slippage-points-per-side 1 --commission-per-lot-per-side 0

python -m trading_app.services.model_dataset --features "data\features\xauusd\m1_checkpoint_features\exness-xauusdm-m1-features-full-01" --labels "data\normalized\mt5\xauusd\barrier_labels\exness-xauusdm-barrier-labels-full-01" --dataset-id exness-xauusdm-model-ready-full-01

python -m trading_app.services.logistic_baseline_research --dataset "data\features\xauusd\model_ready\exness-xauusdm-model-ready-full-01" --research-id exness-xauusdm-logistic-baseline-01
```

Inspected results: 1,713,315 complete barrier rows; model splits 839,592 TRAIN,
217,280 VALIDATION, 211,098 TEST, and 143,312 HOLDOUT. The selected logistic
model made one losing validation trade, then changed to 1,451 TEST trades. It
is rejected as unstable despite positive TEST screening utility. HOLDOUT was
not opened and the utility is not an execution backtest or portfolio P&L.

Current verification commands:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -v
git status --short
```

## ICMarkets Standard cost-correction commands

Add this to the active ICMarkets block in local `.env`:

```env
TRADE_AI_BROKER_PRICING_TYPE=STANDARD
```

`TRADE_AI_ACCOUNT_TYPE=demo` still means virtual funds. The new setting means
Standard spread pricing; they describe different properties.

The following immutable IDs were successfully built on 3 July 2026. Do not
rerun them with the same IDs:

```powershell
python -m trading_app.services.path_label_dataset --source "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-m1-two-year-01" --dataset-id icmarkets-xauusd-standard-path-labels-two-year-01 --horizons "2,5,10,15,30,60,240,1440" --slippage-points-per-side 1 --commission-per-lot-per-side 0

python -m trading_app.services.barrier_label_dataset --source "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-m1-two-year-01" --dataset-id icmarkets-xauusd-standard-barrier-labels-two-year-01 --slippage-points-per-side 1 --commission-per-lot-per-side 0

python -m trading_app.services.model_dataset --features "data\features\xauusd\m1_checkpoint_features\icmarkets-xauusd-m1-features-two-year-01" --labels "data\normalized\mt5\xauusd\barrier_labels\icmarkets-xauusd-standard-barrier-labels-two-year-01" --dataset-id icmarkets-xauusd-standard-model-ready-two-year-01

python -m trading_app.services.logistic_baseline_research --dataset "data\features\xauusd\model_ready\icmarkets-xauusd-standard-model-ready-two-year-01" --research-id icmarkets-xauusd-standard-logistic-baseline-01

python -m trading_app.services.geometry_continuation_audit --model-dataset "data\features\xauusd\model_ready\icmarkets-xauusd-standard-model-ready-two-year-01" --path-labels "data\normalized\mt5\xauusd\path_labels\icmarkets-xauusd-standard-path-labels-two-year-01" --barrier-labels "data\normalized\mt5\xauusd\barrier_labels\icmarkets-xauusd-standard-barrier-labels-two-year-01" --diagnostic-id icmarkets-xauusd-standard-geometry-continuation-01

python -m trading_app.services.lock_position_lifecycle_protocol --geometry-audit "data\research\xauusd\geometry_continuation\icmarkets-xauusd-standard-geometry-continuation-01" --protocol-id icmarkets-xauusd-standard-position-lifecycle-01

python -m trading_app.services.position_lifecycle_dataset --protocol "data\research_protocols\xauusd\position_lifecycle\icmarkets-xauusd-standard-position-lifecycle-01" --dataset-id icmarkets-xauusd-standard-position-lifecycle-two-year-01

python -m trading_app.services.lifecycle_logistic_research --dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-standard-position-lifecycle-two-year-01" --research-id icmarkets-xauusd-standard-lifecycle-logistic-01
```

Current operator verification only:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -c "from trading_app.config import load_settings; s=load_settings(); print(s.broker_name, s.broker_symbol, s.account_type, s.broker_pricing_type.value)"
git status --short
```

Expected configuration output ends with `demo STANDARD`. If it ends with
`UNSPECIFIED`, add the pricing line to `.env`. Do not use the old ICMarkets
cost-aware artifact IDs for further research.

## Corrected macro and gradient-boosted lifecycle experiment

These commands have already completed successfully. Their IDs are immutable;
do not rerun them unchanged:

```powershell
python -m trading_app.services.macro_asof_audit --macro-snapshot "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01" --lifecycle-dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-standard-position-lifecycle-two-year-01" --audit-id icmarkets-xauusd-standard-fred-vintage-asof-20260703-01

python -m trading_app.services.macro_feature_dataset --macro-snapshot "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01" --lifecycle-dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-standard-position-lifecycle-two-year-01" --asof-audit "data\research\xauusd\macro_asof_audits\icmarkets-xauusd-standard-fred-vintage-asof-20260703-01.json" --dataset-id icmarkets-xauusd-standard-macro-context-two-year-01

python -m trading_app.services.lifecycle_macro_logistic_research --dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-standard-position-lifecycle-two-year-01" --macro-features "data\features\xauusd\macro_context\icmarkets-xauusd-standard-macro-context-two-year-01" --price-only-artifact "data\models\xauusd\lifecycle_logistic\icmarkets-xauusd-standard-lifecycle-logistic-01" --research-id icmarkets-xauusd-standard-lifecycle-macro-logistic-01

python -m trading_app.services.lifecycle_boosted_research --dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-standard-position-lifecycle-two-year-01" --macro-features "data\features\xauusd\macro_context\icmarkets-xauusd-standard-macro-context-two-year-01" --price-logistic-artifact "data\models\xauusd\lifecycle_logistic\icmarkets-xauusd-standard-lifecycle-logistic-01" --macro-logistic-artifact "data\models\xauusd\lifecycle_macro_logistic\icmarkets-xauusd-standard-lifecycle-macro-logistic-01" --research-id icmarkets-xauusd-standard-lifecycle-boosted-01
```

The tree result was `+0.0694`, `-7.0829`, and `-24.9267` TEST ticks per row at
5/15/60 minutes. It is rejected and HOLDOUT remains sealed.

## ICMarkets Standard tick availability and full M1 coverage

These commands are complete. Do not reuse the same immutable IDs.

```powershell
python -m trading_app.services.mt5_tick_history_probe --from-date 2021-07-03 --to-date 2026-07-02 --chunk-days 31 --samples-per-chunk 3 --sample-minutes 15 --sample-hour-utc 12 --probe-id icmarkets-xauusd-standard-ticks-five-year-availability-01

python -m trading_app.services.mt5_bar_history collect --from-date 2023-09-01 --to-date 2026-07-02 --chunk-days 31 --dataset-id icmarkets-xauusd-standard-m1-full-01
```

The tick probe samples only small windows and does not save bulk tick rows.
Inspected result:

```text
chunks=59 available=3 unavailable=56 failed=0
available_windows=9 sampled_ticks=65525
first=2026-04-06T12:00:00.055000+00:00
last=2026-07-02T12:14:59.908000+00:00
ticks_per_minute=485.37037 estimated_mb_per_23h=127.76
bulk_collection=False orders=False
```

The full Standard M1 collection wrote 34/34 `quality=OK` chunks with 999,527
bars and zero failures. Its request records `broker_pricing_type=STANDARD`.

Current commands for the owner:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m pip check
python -m unittest discover -s tests -v
python -c "from trading_app.config import load_settings; s=load_settings(); print(s.broker_name, s.broker_symbol, s.account_type, s.broker_pricing_type.value)"
git status --short
```

Expected configuration output is `ICMarkets XAUUSD demo STANDARD`. The two
collection commands above are historical records, not commands to rerun now.

## ICMarkets Standard compressed ticks and M1 fidelity

The full collection and final fidelity audit completed successfully. These IDs
are immutable and must not be rerun:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m trading_app.services.mt5_tick_history_collect --from-date 2026-04-06 --to-date 2026-07-02 --dataset-id icmarkets-xauusd-standard-ticks-20260406-20260702-01 --timestamp-audit "data\research\xauusd\tick_time_audits\icmarkets-xauusd-standard-tick-time-01.json"

python -m trading_app.services.tick_m1_fidelity_audit --ticks "data\raw\mt5\xauusd\tick_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-ticks-20260406-20260702-01" --m1 "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-m1-full-01" --barrier-labels "data\normalized\mt5\xauusd\barrier_labels\icmarkets-xauusd-standard-barrier-labels-two-year-01" --audit-id icmarkets-xauusd-standard-tick-m1-fidelity-02

# Current local verification; these are the commands to run now.
python -m unittest discover -s tests -v
python -m pip check
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\tick_m1_fidelity\icmarkets-xauusd-standard-tick-m1-fidelity-02\report.json'); r=json.loads(p.read_text()); print(r['minute_fidelity']['bid_ohlc_field_match_rate'], r['minute_fidelity']['ask_ohlc_field_match_rate'], r['ambiguous_label_resolution']['outcomes'])"
git status --short
```

Expected inspection output begins approximately `0.999994 0.347697` and ends
with `{'STOP_FIRST': 420, 'TARGET_FIRST': 277}`. Tests must end with `OK`.
Do not rerun the collection or audit commands above; they are recorded only so
the provenance of the immutable artifacts remains reproducible.

## Development-only tick correction dataset

This command completed successfully. Its immutable `-02` ID is the final
artifact; do not rerun it. The earlier `-01` is superseded.

```powershell
python -m trading_app.services.tick_correction_dataset --ticks "data\raw\mt5\xauusd\tick_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-ticks-20260406-20260702-01" --fidelity-report "data\research\xauusd\tick_m1_fidelity\icmarkets-xauusd-standard-tick-m1-fidelity-02\report.json" --barrier-labels "data\normalized\mt5\xauusd\barrier_labels\icmarkets-xauusd-standard-barrier-labels-two-year-01" --lifecycle-dataset "data\features\xauusd\position_lifecycle\icmarkets-xauusd-standard-position-lifecycle-two-year-01" --dataset-id icmarkets-xauusd-standard-tick-corrections-development-02
```

Commands to run now:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -c "import json, pathlib; p=pathlib.Path(r'data\normalized\mt5\xauusd\tick_corrections\icmarkets-xauusd-standard-tick-corrections-development-02\report.json'); r=json.loads(p.read_text()); print(r['barrier_comparison']['best_action_summary']); print(r['barrier_comparison']['utility_delta']); print(r['lifecycle_comparison']['action_summary_by_horizon'])"
git status --short
```

Expected report inspection starts with 22,884 unchanged, 251 changed, and 165
data-invalid barrier rows. Tests must end with `OK`. This command reads local
artifacts only; MT5 does not need to be open.

## Generation-two multi-fidelity protocol

This immutable protocol lock completed successfully. Do not rerun its ID:

```powershell
python -m trading_app.services.lock_multifidelity_protocol --m1 "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-m1-full-01" --ticks "data\raw\mt5\xauusd\tick_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-ticks-20260406-20260702-01" --fidelity-report "data\research\xauusd\tick_m1_fidelity\icmarkets-xauusd-standard-tick-m1-fidelity-02\report.json" --correction-dataset "data\normalized\mt5\xauusd\tick_corrections\icmarkets-xauusd-standard-tick-corrections-development-02" --retired-protocol "data\research_protocols\xauusd\position_lifecycle\icmarkets-xauusd-standard-position-lifecycle-01" --protocol-id icmarkets-xauusd-multifidelity-20260704-01 --prospective-holdout-start 2026-07-06T00:00:00+00:00
```

Commands to run now:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -c "from pathlib import Path; from trading_app.data_storage.multifidelity_protocols import load_multifidelity_protocol; p=load_multifidelity_protocol(Path(r'data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01')); print(p['generation'], p['chronology']['development_end_exclusive'], p['prospective_holdout']['start'], p['holdout_opened'])"
git status --short
```

Expected protocol output:

```text
2 2026-07-03T00:00:00+00:00 2026-07-06T00:00:00+00:00 False
```

MT5 does not need to be open for these verification commands.

## Generation-two April--July development dataset

This immutable build completed successfully. Do not reuse its dataset ID:

```powershell
python -m trading_app.services.generation2_development_dataset --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --dataset-id icmarkets-xauusd-generation2-development-20260702-01
```

Commands to run now:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -c "import json, pathlib; r=pathlib.Path(r'data\features\xauusd\generation2_development\icmarkets-xauusd-generation2-development-20260702-01'); m=json.loads((r/'manifest.json').read_text()); q=json.loads((r/'quality_report.json').read_text()); print({k:v['row_count'] for k,v in m['files'].items()}); print(q['feature_quality_counts']); print(m['holdout_opened'], m['ml_training_performed'], m['orders_enabled'])"
git status --short
```

Expected dataset summary:

```text
{'features': 17490, 'barrier_labels': 28109, 'lifecycle_labels': 45476}
{'DEGRADED': 3425, 'OK': 14065}
False False False
```

The generation-two command takes several minutes because it streams 40 million
ticks twice. It is already complete and should not be rerun with the same ID.
MT5 does not need to be open.

## Generation-two price-only lifecycle baseline

This model command completed successfully. Its research ID is immutable; do
not rerun the same command with the same ID:

```powershell
python -m trading_app.services.generation2_lifecycle_baseline --dataset "data\features\xauusd\generation2_development\icmarkets-xauusd-generation2-development-20260702-01" --research-id icmarkets-xauusd-generation2-lifecycle-logistic-01
```

Commands to run now:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -c "import json, pathlib; p=pathlib.Path(r'data\models\xauusd\generation2_lifecycle_logistic\icmarkets-xauusd-generation2-lifecycle-logistic-01\report.json'); r=json.loads(p.read_text()); print({f:{h:r['folds'][f][h]['validation']['incremental_utility_mean_ticks_per_noncensored_row'] for h in ('5','15','60')} for f in ('fold_1','fold_2')}); print(r['promotion_summary']); print(r['holdout'])"
git status --short
```

Expected utility output is approximately:

```text
{'fold_1': {'5': -1.0148, '15': -1.9821, '60': 2.3246},
 'fold_2': {'5': 0.0479, '15': 4.8542, '60': 12.0099}}
```

The promotion summary must say `PROMOTION_NOT_ALLOWED`, and the HOLDOUT object
must show `opened: False` and `evaluated: False`. MT5 does not need to be open.
The command trained offline models only; it did not place or simulate broker
orders. A different research ID is only for an intentionally new experiment,
not for rerunning until a more attractive result appears.

## Generation-two paired price-plus-macro lifecycle baseline

This paired command completed successfully. Its ID is immutable and must not
be rerun unchanged:

```powershell
python -m trading_app.services.generation2_macro_lifecycle_baseline --dataset "data\features\xauusd\generation2_development\icmarkets-xauusd-generation2-development-20260702-01" --macro-snapshot "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01" --price-only-artifact "data\models\xauusd\generation2_lifecycle_logistic\icmarkets-xauusd-generation2-lifecycle-logistic-01" --research-id icmarkets-xauusd-generation2-lifecycle-macro-logistic-01
```

Commands to run now:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -c "import json, pathlib; p=pathlib.Path(r'data\models\xauusd\generation2_lifecycle_macro_logistic\icmarkets-xauusd-generation2-lifecycle-macro-logistic-01\report.json'); r=json.loads(p.read_text()); print({f:{h:r['paired_price_only_comparison']['folds'][f][h]['macro_minus_price_ticks_per_row'] for h in ('5','15','60')} for f in ('fold_1','fold_2')}); print(r['promotion_summary']); print(r['macro_feature_build']['row_count'], r['holdout'])"
git status --short
```

Expected paired deltas are approximately:

```text
{'fold_1': {'5': 0.8976, '15': -6.7758, '60': 1.1474},
 'fold_2': {'5': -0.1917, '15': -0.1315, '60': 2.6641}}
```

The report must show 12,284 macro rows, `PROMOTION_NOT_ALLOWED`, and HOLDOUT
`opened: False`. MT5 and the FRED API are not contacted by these verification
commands; the experiment reads the existing local, hash-verified snapshot.

## Generation-two frozen 60-minute robustness audit

This audit completed successfully. Its ID is immutable and must not be rerun:

```powershell
python -m trading_app.services.generation2_lifecycle_robustness --dataset "data\features\xauusd\generation2_development\icmarkets-xauusd-generation2-development-20260702-01" --price-only-artifact "data\models\xauusd\generation2_lifecycle_logistic\icmarkets-xauusd-generation2-lifecycle-logistic-01" --macro-artifact "data\models\xauusd\generation2_lifecycle_macro_logistic\icmarkets-xauusd-generation2-lifecycle-macro-logistic-01" --macro-snapshot "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01" --audit-id icmarkets-xauusd-generation2-lifecycle-60m-robustness-01
```

Commands to run now:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\generation2_lifecycle_robustness\icmarkets-xauusd-generation2-lifecycle-60m-robustness-01\report.json'); r=json.loads(p.read_text()); print(r['selection']); print({k:(r[k]['mean_ticks_per_position'],r[k]['without_partial_july']['mean_ticks_per_position'],r[k]['positive_day_fraction']) for k in ('price_only','price_plus_macro','macro_minus_price')}); print(r['interpretation']); print(r['holdout_opened'],r['ml_training_performed'],r['orders_enabled'])"
git status --short
```

Expected core output:

```text
positions_scored=2155
price_only mean=-1.6543 without_july=-2.8301
price_plus_macro mean=-5.3244 without_july=-5.9733
status=ROBUSTNESS_GATE_FAILED
False False False
```

MT5 and FRED are not contacted. This command only verifies and summarizes the
already-created immutable report. The audit performed no ML training.

## Generation-two tick-accurate entry logistic baseline

This training command completed successfully. Its immutable ID must not be
reused:

```powershell
python -m trading_app.services.generation2_entry_baseline --dataset "data\features\xauusd\generation2_development\icmarkets-xauusd-generation2-development-20260702-01" --research-id icmarkets-xauusd-generation2-entry-logistic-01
```

Commands to run now:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -c "import json, pathlib; p=pathlib.Path(r'data\models\xauusd\generation2_entry_logistic\icmarkets-xauusd-generation2-entry-logistic-01\report.json'); r=json.loads(p.read_text()); print({f:{c:(r['folds'][f][c]['validation']['utility_mean_ticks_per_row'],r['folds'][f][c]['validation']['trade_coverage']) for c in r['candidate_ids']} for f in ('fold_1','fold_2')}); print(r['promotion_summary']); print(r['holdout'])"
git status --short
```

Expected utilities are approximately `-1.4920/-2.4312` for fold 1 and
`+0.4239/-0.0804` for fold 2, ordered by 60m then 240m candidate. The report
must say `PROMOTION_NOT_ALLOWED` and HOLDOUT `opened: False`. MT5 does not need
to be open.

## Generation-two fixed boosted entry comparison

This training command completed successfully. Its immutable ID must not be
reused:

```powershell
python -m trading_app.services.generation2_entry_boosted --dataset "data\features\xauusd\generation2_development\icmarkets-xauusd-generation2-development-20260702-01" --logistic-artifact "data\models\xauusd\generation2_entry_logistic\icmarkets-xauusd-generation2-entry-logistic-01" --research-id icmarkets-xauusd-generation2-entry-boosted-01
```

Commands to run now:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -c "import json, pathlib; p=pathlib.Path(r'data\models\xauusd\generation2_entry_boosted\icmarkets-xauusd-generation2-entry-boosted-01\report.json'); r=json.loads(p.read_text()); print({f:{c:(r['folds'][f][c]['validation']['utility_mean_ticks_per_row'],r['folds'][f][c]['tree_minus_logistic_ticks_per_row']) for c in r['candidate_ids']} for f in ('fold_1','fold_2')}); print(r['promotion_summary']); print(r['fixed_tree_configuration']); print(r['holdout'])"
git status --short
```

Expected tree utilities are approximately `+0.8231/-0.8038` for fold 1 and
`+0.3393/+0.0362` for fold 2, ordered by 60m then 240m. The report must say
`PROMOTION_NOT_ALLOWED` and HOLDOUT `opened: False`. MT5 does not need to be
open.

## Generation-two prospective outcome-sealed tick collection

Status can be checked now without opening MT5:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m trading_app.services.prospective_tick_collection status --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01"
```

Before any ticks are collected, expected output is:

```text
quality_ok_days=0 blocked_days=0 calendar_days=0 minimum_gate=False
outcomes_opened=False labels=False models_scored=False orders=False
```

Do not run the first collection command before 7 July 2026 at 06:00
Asia/Dhaka, when the complete 6 July UTC day is available. At or after that
time, log the MT5 desktop terminal into the ICMarkets Standard demo account,
confirm `.env` still selects `STANDARD`, then run:

```powershell
python -m trading_app.services.prospective_tick_collection collect --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --timestamp-audit "data\research\xauusd\tick_time_audits\icmarkets-xauusd-standard-tick-time-01.json" --from-date 2026-07-06 --to-date 2026-07-06
```

For later completed dates, change both dates. A completed range may also be
backfilled in one command. Never include the current UTC date. Rerunning an
already stored date safely reports `skipped_existing` after hash verification.

Current verification commands:

```powershell
python -m unittest discover -s tests -v
python -m pip check
python -m trading_app.services.prospective_tick_collection status --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01"
git status --short
```

The status output must always end with
`outcomes_opened=False labels=False models_scored=False orders=False`.

## Build development tick-microstructure features

This immutable build completed successfully on 4 July 2026. Do **not** rerun
the same dataset ID; a replacement build requires a new explicit ID.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m trading_app.services.generation2_tick_microstructure --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --generation2-dataset "data\features\xauusd\generation2_development\icmarkets-xauusd-generation2-development-20260702-01" --dataset-id icmarkets-xauusd-tick-microstructure-development-01
```

Completed output:

```text
tick microstructure rows=17490 features=60 quality={'DEGRADED': 1100, 'OK': 16390}
ticks=40117559 minutes=86226
holdout_opened=False labels_opened=False ml_training=False orders=False
wrote tick microstructure dataset data\features\xauusd\tick_microstructure\icmarkets-xauusd-tick-microstructure-development-01
```

Inspect the existing artifact without rebuilding it:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\features\xauusd\tick_microstructure\icmarkets-xauusd-tick-microstructure-development-01'); m=json.loads((p/'manifest.json').read_text()); q=json.loads((p/'quality_report.json').read_text()); print(m['dataset_id'], m['features']['row_count'], len(m['feature_names'])); print(q['quality_counts'], q['source_scan']['tick_count'], q['minute_bucket_count']); print(m['holdout_opened'], m['ml_training_performed'], m['orders_enabled'])"
```

Expected final booleans are `False False False`. Current source verification:

```powershell
python -m unittest discover -s tests -v
python -m pip check
git status --short
```

MT5 need not be open and `.env` needs no change. `FileExistsError` for this ID
means the immutable artifact already exists; inspect it instead of deleting or
overwriting it.

## Build the paired microstructure model-ready dataset

Run this now. It reads only existing local development artifacts; MT5 may stay
closed and `.env` does not need editing.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m trading_app.services.generation2_microstructure_model_dataset --generation2-dataset "data\features\xauusd\generation2_development\icmarkets-xauusd-generation2-development-20260702-01" --microstructure-dataset "data\features\xauusd\tick_microstructure\icmarkets-xauusd-tick-microstructure-development-01" --dataset-id icmarkets-xauusd-microstructure-model-ready-development-01
```

Success has this shape; exact row and candidate counts come from the real data:

```text
microstructure model rows=<positive number> m1_features=51 microstructure_features=60
rows_by_candidate={<candidate counts>}
development_labels_opened=True holdout_opened=False ml_training=False orders=False
wrote microstructure model dataset data\features\xauusd\microstructure_model_ready\icmarkets-xauusd-microstructure-model-ready-development-01
```

Inspect it without rebuilding:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\features\xauusd\microstructure_model_ready\icmarkets-xauusd-microstructure-model-ready-development-01'); m=json.loads((p/'manifest.json').read_text()); q=json.loads((p/'quality_report.json').read_text()); print(m['dataset_id'],m['rows']['row_count'],m['total_feature_count']); print(q['join_counts']); print(q['rows_by_candidate']); print(m['development_barrier_labels_opened'],m['holdout_opened'],m['ml_training_performed'],m['orders_enabled'])"
```

Expected final flags are `True False False False`: development labels were
read, but HOLDOUT, training, and orders remain disabled. Then run:

```powershell
python -m unittest discover -s tests -v
python -m pip check
git status --short
```

Common failures:

- `FileExistsError`: that immutable dataset ID exists; inspect it.
- `hash mismatch`: a source differs from its manifest; do not train.
- `different generation-two manifest/request`: artifacts came from different
  source snapshots; do not combine them.
- `no complete quality-OK model rows`: no safe overlap survived; inspect the
  quality reports rather than weakening filters.

## Run the paired microstructure expected-utility experiment

This experiment has already been run with the ID below. Do not rerun the same
ID; immutable artifacts intentionally reject overwrite attempts.

It answers one question: using the exact same rows and labels, does adding
tick-microstructure features improve expected executable net ticks compared
with M1 features alone?

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m trading_app.services.microstructure_expected_utility --dataset "data\features\xauusd\microstructure_model_ready\icmarkets-xauusd-microstructure-model-ready-development-01" --research-id icmarkets-xauusd-microstructure-expected-utility-01
```

Completed output:

```text
microstructure expected-utility paired experiment
fold_1 candidate=volatility_15m_stop1_target15_h60 rows=4669 m1_utility=-8.883915185265 micro_utility=-7.993788819876 micro_minus_m1=0.890126365389 m1_coverage=0.701863354037 micro_coverage=0.664596273292
fold_1 candidate=volatility_60m_stop1_target2_h240 rows=4648 m1_utility=2.384466437177 micro_utility=-5.753657487091 micro_minus_m1=-8.138123924268 m1_coverage=0.739672977625 micro_coverage=0.739672977625
fold_2 candidate=volatility_15m_stop1_target15_h60 rows=5143 m1_utility=-8.657203966556 micro_utility=-14.513124635427 micro_minus_m1=-5.855920668871 m1_coverage=0.706397044527 micro_coverage=0.717674509041
fold_2 candidate=volatility_60m_stop1_target2_h240 rows=5089 m1_utility=-12.370799764197 micro_utility=-18.001965022598 micro_minus_m1=-5.631165258401 m1_coverage=0.853998820986 micro_coverage=0.77225388092
promotion=PROMOTION_NOT_ALLOWED reason=MICROSTRUCTURE_DEVELOPMENT_GATE_FAILED
development_labels_opened=True holdout opened=False orders=False
wrote microstructure expected-utility artifact data\models\xauusd\microstructure_expected_utility\icmarkets-xauusd-microstructure-expected-utility-01
```

Interpretation:

- one fold/candidate improved slightly, but it was still negative;
- three paired comparisons got worse after adding microstructure;
- the gate failed, so this model cannot go to prospective HOLDOUT, shadow,
  demo trading, or live trading.

Inspect the saved report without training again:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\models\xauusd\microstructure_expected_utility\icmarkets-xauusd-microstructure-expected-utility-01\report.json'); r=json.loads(p.read_text()); print(r['promotion_summary']); print({f:{c:r['folds'][f][c]['micro_minus_m1_ticks_per_row'] for c in r['candidate_ids']} for f in ('fold_1','fold_2')}); print(r['holdout'], r['orders_enabled'])"
```

Expected status is `PROMOTION_NOT_ALLOWED`; expected final safety values are
`{'opened': False, 'evaluated': False}` and `False`.

Verification commands:

```powershell
python -m unittest discover -s tests -v
python -m pip check
git status --short
```

## Build and inspect the ICMarkets Standard research close-out

This report has already been built with the ID below. Do not rerun that same ID:
immutable output correctly refuses overwrite. MT5 may be closed and `.env`
needs no change.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m trading_app.services.research_decision_closeout --registry "examples\xauusd_icmarkets_standard_research_closeout.json" --report-id icmarkets-xauusd-standard-research-closeout-20260711-01
```

Completed output:

```text
research close-out branches=10 rejected=10 trained=9
final decision=NO_CURRENT_CANDIDATE_PROMOTED reason=ALL_INSPECTED_ICMARKETS_STANDARD_DEVELOPMENT_BRANCHES_FAILED_THEIR_PREDECLARED_GATE
holdout opened=False outcomes_opened=False orders=False
wrote research-decision report data\research\xauusd\research_decisions\icmarkets-xauusd-standard-research-closeout-20260711-01
```

Inspect the saved result without rebuilding it:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\research_decisions\icmarkets-xauusd-standard-research-closeout-20260711-01\report.json'); r=json.loads(p.read_text()); print(r['branch_count'],r['rejected_branch_count'],r['ml_trained_branch_count']); print(r['final_decision']); print(r['prospective_status']); print(r['safety'])"
```

Expected counts are `10 10 9`. Expected safety has verified artifacts `True`
and HOLDOUT/training-by-report/orders/shadow/demo/live all `False`.

## Current commands to run now (11 July 2026)

Select `venv\Scripts\python.exe` as the VS Code interpreter, open PowerShell in
the project root, and run:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -m trading_app.services.prospective_tick_collection status --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01"
```

The inspected status before the next collection is:

```text
quality_ok_days=1 blocked_days=0 calendar_days=1 minimum_gate=False
outcomes_opened=False labels=False models_scored=False orders=False
```

With MT5 logged into the same ICMarkets Standard demo account used by the
protocol, collect the four newly completed UTC trading days:

```powershell
python -m trading_app.services.prospective_tick_collection collect --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --timestamp-audit "data\research\xauusd\tick_time_audits\icmarkets-xauusd-standard-tick-time-01.json" --from-date 2026-07-07 --to-date 2026-07-10
python -m trading_app.services.prospective_tick_collection status --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01"
git status --short
```

Success means each completed date is written or safely skipped as already
existing, `blocked_days=0`, and outcomes/labels/models/orders stay `False`.
`minimum_gate=False` is expected until at least 20 quality trading days and 28
calendar days exist. That gate is necessary but does not automatically permit
opening outcomes.

## Build the multi-timeframe context dataset

This command builds the new M1/M5/M15/M30/H1/H4/D1 context layer from verified
ICMarkets Standard M1 broker history. It does not train a model, open HOLDOUT,
read prospective outcomes, or place trades. MT5 may be closed because it reads
already saved local M1 history.

Do not rerun the completed ID `icmarkets-xauusd-standard-mtf-context-20260711-02`.
Use a new explicit dataset ID only when intentionally creating a replacement.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m trading_app.services.multitimeframe_context_dataset --source "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-m1-full-01" --dataset-id icmarkets-xauusd-standard-mtf-context-20260711-02
```

Completed output:

```text
rows  ok  degraded  features  first  last  compressed_bytes
----  --  --------  --------  -----  ----  ----------------
999527  818149  181378    87        2023-09-05T19:11:00+00:00  2026-07-03T00:00:00+00:00  359052006
wrote multi-timeframe context dataset data\features\xauusd\multitimeframe_context\icmarkets-xauusd-standard-mtf-context-20260711-02
```

The earlier ID `icmarkets-xauusd-standard-mtf-context-20260711-01` is
superseded. It used an overly strict wall-clock-contiguous D1 rule and produced
all degraded rows. The corrected `...-02` dataset uses the last 1,440 active
M1 bars for D1 while keeping M5/M15/M30/H1/H4 strict.

Inspect the saved dataset without rebuilding:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\features\xauusd\multitimeframe_context\icmarkets-xauusd-standard-mtf-context-20260711-02'); m=json.loads((p/'manifest.json').read_text()); r=json.loads((p/'request.json').read_text()); print(m['dataset_id'], m['row_count'], len(m['feature_names'])); print(m['quality_counts']); print(r['holdout_opened'], r['ml_training_performed'], r['orders_enabled'])"
```

Expected final flags are `False False False`.

Current verification commands after this implementation:

```powershell
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Current verified test result: `Ran 188 tests ... OK`; `pip check` reported
`No broken requirements found`; `compileall` produced no errors.

## Inspect the completed multi-timeframe regime audit

The ID below has already been run. Do not rebuild the same immutable ID. MT5
may be closed because this reads saved local development artifacts.

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\multitimeframe_regimes\icmarkets-xauusd-standard-mtf-regimes-20260711-02\report.json'); r=json.loads(p.read_text()); print(r['interpretation']); print(r['repeatable_positive_trend_cells']); print(r['periods']['CONFIRMATION']['240']['trend_regime']['ALL_ALIGNED_LONG']['trend_reference_rate_by_minimum_net_ticks']); print(r['holdout_file_opened'], r['prospective_outcomes_opened'], r['ml_training_performed'], r['orders_enabled'])"
```

Expected status: `REPEATABLE_REGIME_REFERENCE_FOUND`. Expected repeatable cells:
240-minute `ALL_ALIGNED_LONG` and `HIGHER_ALIGNED_LONG`. Final flags must be
`False False False False`.

The completed build command was:

```powershell
python -m trading_app.services.multitimeframe_regime_audit --context "data\features\xauusd\multitimeframe_context\icmarkets-xauusd-standard-mtf-context-20260711-02" --path-labels "data\normalized\mt5\xauusd\path_labels\icmarkets-xauusd-standard-path-labels-two-year-01" --split-reference "data\features\xauusd\model_ready\icmarkets-xauusd-model-ready-two-year-01" --diagnostic-id icmarkets-xauusd-standard-mtf-regimes-20260711-02
```

Current verification commands:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Verified after this implementation: `Ran 190 tests ... OK`, `pip check`
reported `No broken requirements found`, and `compileall` returned no errors.

## Inspect the frozen 240-minute LONG protocol

The following protocol ID is already locked. Do not rerun the locking command
with this ID. MT5 may be closed.

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260711-02'); q=json.loads((p/'protocol.json').read_text()); m=json.loads((p/'manifest.json').read_text()); print(q['protocol_id'], q['candidate']['side'], q['candidate']['decision_interval_minutes']); print(q['candidate']['entry_rule']['required_trend_directions']); print(q['execution_assumptions']['max_quote_gap_seconds']); print(q['candidate']['protective_stop']['may_widen_after_entry']); print(q['one_time_acceptance_gate']); print(m['holdout_file_opened'], m['ml_training_performed'], m['orders_enabled'])"
```

Expected key output: `LONG 15`, all H1/H4/D1 directions equal `1`, stop widening
`False`, and final safety flags `False False False`.

The completed locking command was:

```powershell
python -m trading_app.services.lock_multitimeframe_candidate_protocol --regime-audit "data\research\xauusd\multitimeframe_regimes\icmarkets-xauusd-standard-mtf-regimes-20260711-02" --protocol-id icmarkets-xauusd-standard-mtf-long240-20260711-02
```

Current local verification:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Verified after locking the candidate: `Ran 194 tests ... OK`; `pip check`
reported `No broken requirements found`; `compileall` returned no errors.

## Verify the fake-tick candidate evaluator

This currently runs through automated fake ticks only. It does not require MT5
and does not open real HOLDOUT/prospective outcomes.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest tests.test_multitimeframe_candidate_evaluator -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Expected focused result:

```text
Ran 4 tests ...
OK
```

Expected complete result:

```text
Ran 198 tests ...
OK
No broken requirements found.
```

There is intentionally no real-evaluation command yet. Do not use the old
HOLDOUT or prospective directories as manual evaluator input.

## Inspect the completed real readiness audit

Do not rerun this immutable readiness ID. Inspect it with:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260711-01\report.json'); r=json.loads(p.read_text()); print(r['decision']); print(r['readiness_checks']); print(r['context_counts']); print(r['tick_scan']); print(r['outcome_files_opened'], r['holdout_file_opened'], r['prospective_outcomes_opened'], r['ml_training_performed'], r['orders_enabled'])"
```

Expected: `NOT_READY`, 403 eligible signals, 81 conservative windows, 14 safe
full-hold windows, 67 gap-blocked windows, and five final `False` flags.

Completed command:

```powershell
python -m trading_app.services.multitimeframe_candidate_readiness --protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260711-02" --tick-dataset "data\raw\mt5\xauusd\tick_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-ticks-20260406-20260702-01" --audit-id icmarkets-xauusd-standard-mtf-long240-readiness-20260711-01
```

Do not run a real P&L evaluator. Current verification:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest tests.test_multitimeframe_candidate_readiness -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Verified: 2 focused readiness tests and all 200 project tests passed.

## Inspect the completed quote-gap feasibility audit

The immutable audit artifact already exists. Do **not** rerun the audit with the
same ID. Inspect its operational timestamp-only results with:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\multitimeframe_quote_gaps\icmarkets-xauusd-standard-mtf-long240-gaps-20260712-01\report.json'); r=json.loads(p.read_text()); print(r['window_safety_by_threshold_seconds']); print(r['gap_class_counts']); print(r['window_blocking_class_counts']); print(r['safe_windows_by_subtype_and_threshold']); print(r['safe_windows_by_session_and_threshold']); print(r['interpretation'])"
```

Success means the command prints safety counts for `5`, `10`, `30`, `60`, and
`300`, gap classifications, and subtype/session summaries without a traceback.
This particular immutable artifact predates explicit provenance flags in both
its report and manifest, so do not query `price_values_used` or related keys
from it. The current writer requires those flags for newly created artifacts,
but the existing artifact must not be silently rewritten. `PermissionError` means Windows or the current
process cannot read the generated file; it does not mean the audit logic or
trading candidate failed.

Inspected operator output on 12 July 2026:

- safe under the frozen five-second rule: 14/81 windows;
- safe at ten seconds: 46/81;
- safe at thirty seconds: 63/81 including all gaps, or 76/81 after excluding
  scheduled closures;
- safe at sixty seconds: 63/81 including all gaps, or 77/81 after excluding
  scheduled closures;
- window-level dominant blockers: 63 intraday quiet, 11 scheduled rollover,
  4 unexplained outage, and 3 weekend closure.

Two earlier inspection commands printed all real result dictionaries and then
raised `KeyError: 'price_values_used'`: first from `report.json`, then from
`manifest.json`. The saved artifact contains that key in neither file. These
inspection-command errors did not invalidate or rerun the audit.

The completed creation command was:

```powershell
python -m trading_app.services.multitimeframe_quote_gap_audit --protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260711-02" --tick-dataset "data\raw\mt5\xauusd\tick_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-ticks-20260406-20260702-01" --audit-id icmarkets-xauusd-standard-mtf-long240-gaps-20260712-01
```

Use a new audit ID only when intentionally creating a new artifact from changed
inputs. For normal verification, run:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest tests.test_multitimeframe_quote_gap_audit -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Verified: 3 focused tests and all 203 project tests passed; dependency and
compilation checks passed.

## Inspect the execution-aware successor protocol

Validate the immutable `icmarkets-xauusd-standard-mtf-long240-20260712-03`
protocol and print its policy:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.multitimeframe_candidate_protocols import load_multitimeframe_candidate_protocol; q=load_multitimeframe_candidate_protocol(Path(r'data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03')); print(q['protocol_id'], q['supersedes_protocol_id']); print(q['execution_assumptions']['gap_policy']); print(q['one_time_acceptance_gate']['minimum_independent_positions']); print(q['holdout_file_opened'], q['prospective_outcomes_opened'], q['ml_training_performed'], q['orders_enabled'])"
```

Expected: `-03` supersedes `-02`, entry freshness is `5`, in-position maximum
unobserved time is `30`, the minimum is `100`, and the final values are false.

Completed lock command—do not rerun it with the same immutable ID:

```powershell
python -m trading_app.services.lock_multitimeframe_gap_policy --base-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260711-02" --gap-audit "data\research\xauusd\multitimeframe_quote_gaps\icmarkets-xauusd-standard-mtf-long240-gaps-20260712-01" --protocol-id icmarkets-xauusd-standard-mtf-long240-20260712-03
```

Verification commands:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest tests.test_multitimeframe_candidate_protocol tests.test_multitimeframe_candidate_evaluator -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Verified on 12 July 2026: 12 focused tests and all 207 tests passed; dependency
and compilation checks passed.

## Inspect schema-2 execution-aware readiness

The immutable audit already exists. Do not rerun it with the same ID. Inspect:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02\report.json'); r=json.loads(p.read_text()); print(r['decision'], r['readiness_passed']); print(r['context_counts']); print(r['tick_scan']); print(r['readiness_checks']); print(r['price_values_used'], r['outcome_files_opened'], r['holdout_file_opened'], r['prospective_outcomes_opened'], r['ml_training_performed'], r['orders_enabled'])"
```

Expected key output: `NOT_READY False`, 81 conservative windows, 63 safe,
13 scheduled-closure blocked, 5 untrusted-gap blocked, and six false safety
flags. This is better than the old 14 safe windows, but below the required 100.

Completed audit command—do not rerun this ID:

```powershell
python -m trading_app.services.multitimeframe_candidate_readiness --protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --tick-dataset "data\raw\mt5\xauusd\tick_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-ticks-20260406-20260702-01" --audit-id icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02
```

Current verification commands:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest tests.test_multitimeframe_candidate_readiness tests.test_multitimeframe_candidate_evaluator tests.test_multitimeframe_candidate_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Verified: 16 focused tests and all 209 project tests passed; `pip check` and
compilation passed.

## Prospective context and combined readiness progress

Completed context and progress commands—do not reuse these immutable IDs:

```powershell
python -m trading_app.services.prospective_multitimeframe_context --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --dataset-id icmarkets-xauusd-prospective-mtf-context-20260712-01
python -m trading_app.services.prospective_candidate_readiness --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --prospective-context "data\features\xauusd\prospective_multitimeframe_context\icmarkets-xauusd-prospective-mtf-context-20260712-01" --prospective-ticks "data\raw\mt5\xauusd\prospective_holdout_ticks\icmarkets-xauusd-multifidelity-20260704-01" --audit-id icmarkets-xauusd-standard-mtf-long240-progress-20260712-01
```

Inspect the completed result:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\prospective_candidate_readiness\icmarkets-xauusd-standard-mtf-long240-progress-20260712-01\report.json'); r=json.loads(p.read_text()); print(r['prospective_context_counts']); print(r['prospective_tick_scan']); print(r['combined_safe_windows'], r['minimum_required_windows'], r['remaining_safe_windows'], r['decision']); print(r['future_outcomes_opened'], r['pnl_calculated'], r['ml_training_performed'], r['orders_enabled'])"
```

Expected: 4 eligible signals, 1 non-overlapping window, 0 new safe windows,
combined `63 100 37`, and four false safety flags.

### Run now for completed 7-10 July days

Keep MT5 logged into ICMarkets **Standard demo**, then run:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.prospective_tick_collection collect --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --timestamp-audit "data\research\xauusd\tick_time_audits\icmarkets-xauusd-standard-tick-time-01.json" --from-date 2026-07-07 --to-date 2026-07-10
python -m trading_app.services.prospective_tick_collection status --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01"
python -m trading_app.services.prospective_multitimeframe_context --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --dataset-id icmarkets-xauusd-prospective-mtf-context-20260712-02
python -m trading_app.services.prospective_candidate_readiness --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --prospective-context "data\features\xauusd\prospective_multitimeframe_context\icmarkets-xauusd-prospective-mtf-context-20260712-02" --prospective-ticks "data\raw\mt5\xauusd\prospective_holdout_ticks\icmarkets-xauusd-multifidelity-20260704-01" --audit-id icmarkets-xauusd-standard-mtf-long240-progress-20260712-02
```

Verification:

```powershell
python -m unittest tests.test_prospective_multitimeframe_context tests.test_multitimeframe_candidate_readiness -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Verified: 8 focused tests and all 213 tests passed.

## Prospective readiness manager

Current status command:

```powershell
python -m trading_app.services.prospective_readiness_manager status --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02"
```

Current verified output:

```text
chunks=5 ticks=2464332 latest=2026-07-10 context_current=True progress_current=True
combined_safe=69 remaining=31 refresh_required=False
missing_completed_weekdays=[]
future_outcomes=False pnl=False training=False orders=False
```

There is nothing else to collect on 12 July. After 13 July UTC is complete,
keep MT5 logged into ICMarkets Standard demo and run:

```powershell
python -m trading_app.services.prospective_tick_collection collect --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --timestamp-audit "data\research\xauusd\tick_time_audits\icmarkets-xauusd-standard-tick-time-01.json" --from-date 2026-07-13 --to-date 2026-07-13
python -m trading_app.services.prospective_readiness_manager refresh --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02" --refresh-id icmarkets-xauusd-readiness-20260714-01
python -m trading_app.services.prospective_readiness_manager status --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02"
```

The refresh command automatically creates:

- context ID `icmarkets-xauusd-readiness-20260714-01-context`;
- progress ID `icmarkets-xauusd-readiness-20260714-01-progress`.

Use a new refresh ID after each new collection period. Verification:

```powershell
python -m unittest tests.test_prospective_readiness_manager tests.test_prospective_multitimeframe_context -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Verified: 7 focused tests and all 216 project tests passed.

## Synthetic-only shadow decision plumbing

Inspect current readiness first:

```powershell
python -m trading_app.services.prospective_readiness_manager status --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02"
```

Expected current result: synchronized `69/100`, 31 remaining, no missing day.

The completed synthetic self-test command was:

```powershell
python -m trading_app.services.shadow_candidate_selftest --protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --progress "data\research\xauusd\prospective_candidate_readiness\icmarkets-xauusd-standard-mtf-long240-progress-20260712-02" --run-id icmarkets-xauusd-shadow-plumbing-20260712-01
```

Do not reuse that immutable run ID. Inspect it with:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\simulations\xauusd\shadow_selftests\icmarkets-xauusd-shadow-plumbing-20260712-01'); r=json.loads((p/'report.json').read_text()); print(r); print((p/'decisions.jsonl').read_text())"
```

Expected: one `BLOCKED_READINESS_GATE`, two `NO_SIGNAL`, readiness `69/100`,
and false real-shadow/outcome/P&L/order flags.

The refresh IDs `icmarkets-xauusd-readiness-20260714-01` and `-02` were already
used over the current five-day data. After 13 July UTC is complete and
collected, use `icmarkets-xauusd-readiness-20260714-03`.

Verification:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest tests.test_shadow_candidate_selftest tests.test_prospective_readiness_manager -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Verified: 7 focused tests and all 220 project tests passed.

## Synthetic shadow position lifecycle self-test

This command uses the real locked rule and readiness count but only built-in
fake quotes. It cannot accept a real tick path and has no MT5/order gateway.

```powershell
python -m trading_app.services.shadow_position_selftest --protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --progress "data\research\xauusd\prospective_candidate_readiness\icmarkets-xauusd-standard-mtf-long240-progress-20260712-02" --run-id icmarkets-xauusd-shadow-position-smoke-20260714-01
```

Do not rerun that exact command: the run ID is an immutable output identity and
already exists. To repeat intentionally, change only the final run ID, for
example `icmarkets-xauusd-shadow-position-smoke-20260714-02`.

Successful output from the inspected `-01` run:

```text
synthetic_scenarios=6 events=16 states={'BLOCKED': 1, 'CENSORED': 2, 'CLOSED': 3}
real_readiness=69/100 real_shadow=False outcomes=False pnl=False orders=False
wrote synthetic shadow position self-test ...
```

Inspect the report and hash-chained events:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\simulations\xauusd\shadow_position_selftests\icmarkets-xauusd-shadow-position-smoke-20260714-01'); print(json.loads((p/'report.json').read_text())); print((p/'events.jsonl').read_text())"
```

Focused and full verification:

```powershell
python -m unittest tests.test_shadow_position_selftest tests.test_shadow_candidate_selftest tests.test_prospective_readiness_manager -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Common failures:

- `already exists`: that immutable run ID was already used; choose a new ID;
- `accepts synthetic ticks only`: real input was supplied to a fake-only tool;
- `requires a delivered synthetic LONG`: the fake decision did not pass the
  isolated test gates;
- `hash mismatch`: an event or artifact was edited/reordered after creation;
- `Permission denied`: close any editor/indexer holding the generated file and
  rerun from the project-root PowerShell terminal.

Verified for this implementation: 14 focused tests and all 227 project tests
passed; `pip check` reported `No broken requirements found`; compilation and
the no-order safety scan passed.

## Next prospective collection after 13 July UTC completes

In Dhaka, wait until after 06:00 on 14 July so the whole 13 July UTC day exists.
Then run exactly:

```powershell
python -m trading_app.services.prospective_tick_collection collect --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --timestamp-audit "data\research\xauusd\tick_time_audits\icmarkets-xauusd-standard-tick-time-01.json" --from-date 2026-07-13 --to-date 2026-07-13
python -m trading_app.services.prospective_readiness_manager refresh --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02" --refresh-id icmarkets-xauusd-readiness-20260714-03
python -m trading_app.services.prospective_readiness_manager status --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02"
```

Both `...20260714-01` and `...20260714-02` already exist over the five-day
collection, so `...20260714-03` is the next ID. Immutable IDs must never be
reused.

## Verified 13 July readiness refresh

The 13 July collection succeeded. Codex then resumed the incomplete `-03`
refresh. Current status command:

```powershell
python -m trading_app.services.prospective_readiness_manager status --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02"
```

Verified output:

```text
chunks=6 ticks=3070290 latest=2026-07-13 context_current=True progress_current=True
combined_safe=69 remaining=31 refresh_required=False
missing_completed_weekdays=[]
future_outcomes=False pnl=False training=False orders=False
```

The count did not increase because the newly added day produced no new frozen
LONG setup. It is not a negative P&L result; outcomes were not opened.

## Synthetic restart/recovery self-test

The inspected immutable run already exists, so do not reuse this exact run ID:

```powershell
python -m trading_app.services.shadow_position_recovery_selftest --protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --progress "data\research\xauusd\prospective_candidate_readiness\icmarkets-xauusd-readiness-20260714-03-progress" --run-id icmarkets-xauusd-shadow-recovery-smoke-20260714-01
```

Verified output:

```text
checkpoint=OPEN recovered=OPEN final=CENSORED events=3
actions=['APPLIED_ONCE', 'DUPLICATE_IGNORED', 'TERMINAL_STATE_IGNORED'] readiness=69/100
real_shadow=False outcomes=False pnl=False orders=False
```

To reproduce intentionally, use a new run ID ending in `-02`. Inspect `-01`:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\simulations\xauusd\shadow_recovery_selftests\icmarkets-xauusd-shadow-recovery-smoke-20260714-01'); print(json.loads((p/'report.json').read_text())); print((p/'events.jsonl').read_text()); print((p/'actions.jsonl').read_text())"
```

Verification commands:

```powershell
python -m unittest tests.test_shadow_position_recovery tests.test_shadow_position_selftest -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Common failures:

- `hash mismatch`: the saved event chain was edited or reordered;
- `accepts synthetic ticks only`: a real-data input role was attempted;
- `already exists`: the immutable recovery run ID was reused;
- `progress belongs to another candidate`: protocol/readiness identities differ;
- `context_current=False` after collection: run a new readiness refresh before
  treating the count as current.

Verified for this implementation: 12 focused tests and all 232 project tests
passed; `pip check` reported `No broken requirements found`; compilation and
the no-order safety scan passed.

## Next collection after 14 July UTC completes

After 06:00 Dhaka on 15 July, with ICMarkets Standard demo logged into MT5:

```powershell
python -m trading_app.services.prospective_tick_collection collect --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --timestamp-audit "data\research\xauusd\tick_time_audits\icmarkets-xauusd-standard-tick-time-01.json" --from-date 2026-07-14 --to-date 2026-07-14
python -m trading_app.services.prospective_readiness_manager refresh --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02" --refresh-id icmarkets-xauusd-readiness-20260715-01
python -m trading_app.services.prospective_readiness_manager status --multifidelity-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --candidate-protocol "data\research_protocols\xauusd\multitimeframe_candidates\icmarkets-xauusd-standard-mtf-long240-20260712-03" --baseline-readiness "data\research\xauusd\multitimeframe_readiness\icmarkets-xauusd-standard-mtf-long240-readiness-20260712-02"
```

The new day can add zero or more safe windows. Never change the frozen rule
because a particular day did or did not produce a signal.

## Synthetic two-sided LONG/SHORT arbiter

This self-test does not train a model or read market outcomes. It supplies two
fake side forecasts to the deterministic arbiter for seven scenarios.

The inspected `-01` artifact already exists; do not reuse its immutable ID:

```powershell
python -m trading_app.services.two_sided_decision_selftest --run-id icmarkets-xauusd-two-sided-arbiter-smoke-20260714-01
```

Verified output:

```text
synthetic_scenarios=7 actions={'LONG': 1, 'NO_TRADE': 5, 'SHORT': 1}
codes={'NO_TRADE_CONFLICT': 1, 'NO_TRADE_COST_OR_UNCERTAINTY': 1,
'NO_TRADE_EVIDENCE': 1, 'NO_TRADE_NO_EDGE': 1, 'NO_TRADE_QUALITY': 1,
'OPEN_LONG': 1, 'OPEN_SHORT': 1}
independent_sides=True mandatory_timeframe_alignment=False
real_forecasts=False training=False outcomes=False orders=False
```

The owner has now also created and verified `-02`; it reproduced the same seven
decisions. To reproduce again, use a new ID ending in `-03`. Inspect `-02`:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\simulations\xauusd\two_sided_decision_selftests\icmarkets-xauusd-two-sided-arbiter-smoke-20260714-02'); print(json.loads((p/'report.json').read_text())); print((p/'decisions.jsonl').read_text())"
```

Verification:

```powershell
python -m unittest tests.test_two_sided_decision -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Interpretation:

- `OPEN_LONG`: only the independent LONG utility passed or it clearly exceeded
  an independently eligible SHORT utility;
- `OPEN_SHORT`: the equivalent SHORT result;
- `NO_TRADE_CONFLICT`: both sides passed but were too close to choose safely;
- `NO_TRADE_COST_OR_UNCERTAINTY`: gross movement existed but costs/uncertainty
  removed the usable edge;
- `NO_TRADE_EVIDENCE`, `NO_TRADE_QUALITY`, and `NO_TRADE_NO_EDGE` are explicit
  abstention reasons.

The synthetic example gates are branch-test values, not approved market
thresholds. Real model training is the next development-only task.

Verified: seven focused tests and all 239 project tests passed; `pip check`
reported `No broken requirements found`; compilation passed; the no-order scan
returned no matches.

## Development-only two-sided forecast dataset

The real `-01` dataset already exists and is immutable. Do not rerun this exact
command with the same dataset ID. It is recorded here as the reproducible build
command; use a new ID only if the source contract or implementation changes:

```powershell
python -m trading_app.services.two_sided_forecast_dataset --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --multitimeframe-context "data\features\xauusd\multitimeframe_context\icmarkets-xauusd-standard-mtf-context-20260711-02" --dataset-id icmarkets-xauusd-two-sided-forecast-development-20260714-01
```

Verified output:

```text
two-sided forecast dataset rows=10867 censored=6623
holdout_opened=False ml_training=False pnl=False orders=False
wrote two-sided forecast dataset data\features\xauusd\two_sided_forecasts\icmarkets-xauusd-two-sided-forecast-development-20260714-01
```

Inspect the small quality and safety files without decompressing the row file:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\features\xauusd\two_sided_forecasts\icmarkets-xauusd-two-sided-forecast-development-20260714-01'); print(json.loads((p/'quality_report.json').read_text())); print(json.loads((p/'manifest.json').read_text()))"
```

Run the implementation checks:

```powershell
python -m unittest tests.test_two_sided_forecast_dataset -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Meaning of common failures:

- `already exists`: the immutable dataset ID was reused; do not delete or
  overwrite the existing research artifact;
- `active settings differ`: `.env` is not the locked ICMarkets Standard demo
  identity (`ICMarkets`, `ICMarkets-Demo`, `XAUUSD`, account type `demo`);
- `hash mismatch`: a bound protocol, context, or tick source changed and the
  build correctly refused it;
- `EXECUTABLE_PATH_MINUTE_MISSING`: a full future bid/ask path was unavailable,
  so the checkpoint was censored rather than interpolated;
- `Access is denied`: Windows ACLs on generated data are blocking this shell;
  run the command from the same user/VS Code session that created the files.

This command trains no model. The next command to be added will train and
chronologically validate separate simple LONG and SHORT development baselines.

## Two-sided linear ML baseline

The real `-01` artifact already exists and is immutable. Do not rerun this exact
ID. The command that produced it was:

```powershell
python -m trading_app.services.two_sided_linear_baseline --dataset "data\features\xauusd\two_sided_forecasts\icmarkets-xauusd-two-sided-forecast-development-20260714-01" --research-id icmarkets-xauusd-two-sided-linear-20260714-01
```

Verified output:

```text
selected horizon=240m policy={'minimum_expected_net_ticks': 50.0, 'minimum_positive_probability': 0.5, 'minimum_direction_margin_ticks': 0.0, 'uncertainty_mae_fraction': 0.25, 'minimum_evidence_rows': 50}
may selection utility=105.345582275061 coverage=0.860848419346 best_constant=49.506349635234
june-july2 confirmation utility=20.896770912789 coverage=0.70429697432 best_constant=205.142384947877
development_gate=PROMOTION_NOT_ALLOWED reason=TWO_SIDED_LINEAR_DEVELOPMENT_GATE_FAILED
prospective_outcomes=False pnl=False orders=False
```

Inspect the conclusion without printing the 324-attempt report:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\models\xauusd\two_sided_linear\icmarkets-xauusd-two-sided-linear-20260714-01'); r=json.loads((p/'report.json').read_text()); m=json.loads((p/'manifest.json').read_text()); print(r['selection']['selected_horizon_minutes'], r['selection']['selected_policy'], r['selection']['metrics'], r['selection']['references']); print(r['confirmation']); print(r['development_gate']); print(m['development_outcomes_opened'], m['holdout_opened'], m['prospective_outcomes_opened'], m['ml_training_performed'], m['pnl_calculated'], m['orders_enabled'])"
```

Run the relevant checks now:

```powershell
python -m unittest tests.test_two_sided_linear_baseline -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Common meanings:

- `already exists`: the immutable research ID was reused;
- `hash mismatch`: the source dataset or bound context changed;
- `PROMOTION_NOT_ALLOWED`: code completed, but research gates failed;
- `No module named ruff`: Ruff is an optional development dependency and is
  not installed by the base editable install; it is not required for runtime;
- positive utility plus a failed gate means a weaker reference or stability
  check beat the model; it does not mean the model is approved.

Do not rerun `-01` and do not open prospective outcomes. The next command will
be added only after the fixed nonlinear two-sided baseline is implemented.

Verified: four focused tests and all 248 project tests passed; `pip check`
reported `No broken requirements found`; compilation and the no-order scan
passed. Ruff was unavailable because the optional dev dependency is not
installed.

Verified for this implementation: five focused tests and all 244 project tests
passed; `pip check` reported `No broken requirements found`; compilation and the
no-order scan passed.

## Two-sided boosted ML comparison

The real `-01` artifact already exists and is immutable. Do not rerun this
command with the same research ID. It is the exact command that produced it:

```powershell
python -m trading_app.services.two_sided_boosted_baseline --dataset "data\features\xauusd\two_sided_forecasts\icmarkets-xauusd-two-sided-forecast-development-20260714-01" --linear-artifact "data\models\xauusd\two_sided_linear\icmarkets-xauusd-two-sided-linear-20260714-01" --research-id icmarkets-xauusd-two-sided-boosted-20260714-01
```

Verified output:

```text
selected horizon=240m policy={'minimum_expected_net_ticks': 0.0, 'minimum_positive_probability': 0.55, 'minimum_direction_margin_ticks': 0.0, 'uncertainty_mae_fraction': 0.0, 'minimum_evidence_rows': 50}
may selection utility=238.315860578222 coverage=0.69035395839 best_constant=49.506349635234
june-july2 confirmation utility=-103.378591406051 coverage=0.752097635393 best_constant=205.142384947877 linear=20.896770912789
development_gate=PROMOTION_NOT_ALLOWED reason=TWO_SIDED_BOOSTED_DEVELOPMENT_GATE_FAILED
prospective_outcomes=False pnl=False orders=False
```

Inspect only the concise result fields:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\models\xauusd\two_sided_boosted\icmarkets-xauusd-two-sided-boosted-20260714-01'); r=json.loads((p/'report.json').read_text()); print(r['selection']['metrics']); print(r['confirmation']['metrics']); print(r['development_gate']); print(r['linear_reference'])"
```

Run the implementation checks:

```powershell
python -m unittest discover -s tests -p "test_two_sided_boosted_baseline.py" -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means three focused tests and all 251 project tests report `OK`, pip
reports `No broken requirements found`, compilation prints nothing, and Git
lists only expected source/document changes. `already exists` means the
immutable research ID was reused. `hash mismatch` means a bound dataset or
linear artifact changed. `Access is denied` means the Windows shell cannot read
the generated artifact; use the same Windows/VS Code user that created it.

The negative research gate is a successful execution with a rejected model,
not a setup failure. Do not create a `-02` merely to rerun identical settings.

## Two-sided regime and feature stability audit

The real `-01` audit already exists and is immutable. Do not rerun this command
with the same audit ID. This is the exact command Codex ran:

```powershell
python -m trading_app.services.two_sided_stability_audit --dataset "data\features\xauusd\two_sided_forecasts\icmarkets-xauusd-two-sided-forecast-development-20260714-01" --linear-artifact "data\models\xauusd\two_sided_linear\icmarkets-xauusd-two-sided-linear-20260714-01" --boosted-artifact "data\models\xauusd\two_sided_boosted\icmarkets-xauusd-two-sided-boosted-20260714-01" --audit-id icmarkets-xauusd-two-sided-stability-20260714-01
```

Verified output:

```text
audited rows=10867 features=87 months={'2026-04': 3233, '2026-05': 3701, '2026-06': 3573, '2026-07': 360} reference=2026-04
month=2026-05 severe_feature_shifts=14 relationship_sign_flip_fraction=0.325670498084 median_relationship_correlation=0.259492409992
month=2026-06 severe_feature_shifts=20 relationship_sign_flip_fraction=0.593023255814 median_relationship_correlation=-0.161370395304
month=2026-07 severe_feature_shifts=34 relationship_sign_flip_fraction=0.377906976744 median_relationship_correlation=0.283006742052
status=DISTRIBUTION_AND_RELATIONSHIP_INSTABILITY_DETECTED next=AUDIT_ADDITIONAL_POINT_IN_TIME_INFORMATION_AND_TARGET_FORMULATION
training=False prospective_outcomes=False pnl=False orders=False
```

Inspect the concise saved conclusions:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\two_sided_stability\icmarkets-xauusd-two-sided-stability-20260714-01'); r=json.loads((p/'report.json').read_text()); print(r['comparison_summary']); print(r['outcomes_by_month_and_horizon']); print(r['interpretation']); print({k:r[k] for k in ('ml_training_performed','feature_selection_performed','candidate_selected','prospective_outcomes_opened','pnl_calculated','orders_enabled')})"
```

Run the implementation checks:

```powershell
python -m unittest discover -s tests -p "test_two_sided_stability_audit.py" -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means three focused tests and all 254 tests report `OK`, pip reports
`No broken requirements found`, and compilation prints nothing. A negative
stability status is a valid research result, not a setup error. `already exists`
means the immutable ID was reused; `hash mismatch` means a source artifact
changed; `Access is denied` means the Windows shell cannot read generated data.

## Two-sided target-formulation audit

The real `-01` audit already exists and is immutable. Do not rerun this command
with the same audit ID. This is the exact command Codex ran:

```powershell
python -m trading_app.services.two_sided_target_formulation_audit --dataset "data\features\xauusd\two_sided_forecasts\icmarkets-xauusd-two-sided-forecast-development-20260714-01" --stability-artifact "data\research\xauusd\two_sided_stability\icmarkets-xauusd-two-sided-stability-20260714-01" --audit-id icmarkets-xauusd-two-sided-target-formulation-20260714-01
```

Verified output:

```text
audited rows=10867 complete_months=['2026-04', '2026-05', '2026-06'] partial_months=['2026-07']
normalization_helped=2/6 high_giveback=6/6 stopped_then_positive=6/6
status=FIXED_HORIZON_CLOSE_LOSES_PATH_INFORMATION next=DESIGN_SEPARATE_ENTRY_OPPORTUNITY_AND_CONTINUATION_TARGETS
training=False target_selection=False prospective=False pnl=False orders=False
```

Inspect the saved concise result:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\two_sided_target_formulation\icmarkets-xauusd-two-sided-target-formulation-20260714-01'); r=json.loads((p/'report.json').read_text()); print(r['aggregate_diagnostics']); print(r['stability_by_horizon_and_side']); print(r['interpretation']); print({k:r[k] for k in ('ml_training_performed','target_selection_performed','target_approved','candidate_selected','prospective_outcomes_opened','pnl_calculated','orders_enabled')})"
```

Run the implementation checks:

```powershell
python -m unittest discover -s tests -p "test_two_sided_target_formulation_audit.py" -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means three focused tests and all 257 tests report `OK`, pip reports
`No broken requirements found`, and compilation prints nothing. The fixed-close
diagnosis is a valid research result, not a test failure. `already exists`
means the immutable ID was reused; `hash mismatch` means the bound dataset or
stability artifact changed; `Access is denied` is a Windows file-permission issue.

## Version-two dynamic target contract self-test

The real `-01` synthetic contract artifact already exists and is immutable. Do
not rerun this command with the same contract ID. This is the command Codex ran:

```powershell
python -m trading_app.services.dynamic_target_contract_selftest --contract-id icmarkets-xauusd-dynamic-target-contract-v2-20260714-01
```

Verified output:

```text
scenarios=4 hard_stops=1 fixed_negative_after_mfe=1
entry_continuation=True actions_unset=True hard_stop_recovery_ignored=True
status=SYNTHETIC_DYNAMIC_TARGET_CONTRACT_LOCKED
real_data=False training=False target_approved=False pnl=False orders=False
```

Inspect the locked contract and report:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research_protocols\xauusd\dynamic_targets\icmarkets-xauusd-dynamic-target-contract-v2-20260714-01'); print(json.loads((p/'contract.json').read_text())); print(json.loads((p/'report.json').read_text())); print(json.loads((p/'manifest.json').read_text()))"
```

Run the implementation checks:

```powershell
python -m unittest discover -s tests -p "test_dynamic_target_contract.py" -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means five focused tests and all 262 tests report `OK`, pip reports
`No broken requirements found`, and compilation prints nothing. `already
exists` means the immutable contract ID was reused. A missing-minute or crossed-
quote error means synthetic input validation correctly failed closed. This
self-test needs no MT5 login and does not read `.env` broker settings.

## Build and inspect real version-two dynamic targets

The completed immutable dataset ID is
`icmarkets-xauusd-dynamic-targets-v2-development-20260716-01`. Do not rerun the
producer with that ID. The command that produced it was:

```powershell
python -m trading_app.services.dynamic_target_development_dataset --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --multitimeframe-context "data\features\xauusd\multitimeframe_context\icmarkets-xauusd-standard-mtf-context-20260711-02" --target-contract "data\research_protocols\xauusd\dynamic_targets\icmarkets-xauusd-dynamic-target-contract-v2-20260714-01" --dataset-id icmarkets-xauusd-dynamic-targets-v2-development-20260716-01
```

Successful completed output was:

```text
dynamic targets features=14130 entries=43456 continuations=481294
holdout=False prospective=False training=False pnl=False shadow=False orders=False
wrote dynamic target development dataset data\features\xauusd\dynamic_targets_v2\icmarkets-xauusd-dynamic-targets-v2-development-20260716-01
```

Run the focused and complete tests:

```powershell
python -m unittest tests.test_dynamic_target_development_dataset -v
python -m unittest discover -s tests
python -m pip check
python -m compileall -q src tests
```

Inspect the existing artifact without regenerating it:

```powershell
python -c "import hashlib,json,pathlib; p=pathlib.Path(r'data\features\xauusd\dynamic_targets_v2\icmarkets-xauusd-dynamic-targets-v2-development-20260716-01'); m=json.loads((p/'manifest.json').read_text()); q=json.loads((p/'quality_report.json').read_text()); print({k:(v['row_count'],v['compressed_bytes']) for k,v in m['files'].items()}); print(q['build_counts']); print(q['entry_path_counts']); print(q['entry_fold_counts']); print(q['continuation_fold_counts']); print(q['interpretation']); print({k:q[k] for k in ('holdout_opened','prospective_outcomes_opened','ml_training_performed','risk_variant_selection_performed','target_approved_for_trading','pnl_calculated','shadow_mode_activated','orders_enabled')}); print('report_hash_ok',hashlib.sha256((p/'quality_report.json').read_bytes()).hexdigest()==m['quality_report_sha256'])"
```

Expected test endings are `Ran 5 tests ... OK` and `Ran 267 tests ... OK`.
`pip check` prints `No broken requirements found`; successful `compileall` is
silent. This build is offline, so MT5 does not need to be open.

## Run and inspect the dynamic-target quality audit

The controlling completed ID is
`icmarkets-xauusd-dynamic-target-quality-20260716-02`. Do not rerun the producer
with this ID. The earlier `-01` artifact is preserved but superseded because it
did not gate session-level missing-path concentration.

The command that produced the controlling audit was:

```powershell
python -m trading_app.services.dynamic_target_quality_audit --dynamic-dataset "data\features\xauusd\dynamic_targets_v2\icmarkets-xauusd-dynamic-targets-v2-development-20260716-01" --microstructure-dataset "data\features\xauusd\tick_microstructure\icmarkets-xauusd-tick-microstructure-development-01" --audit-id icmarkets-xauusd-dynamic-target-quality-20260716-02
```

Successful output begins with:

```text
status=RISK_PROBES_TOO_NARROW_AND_PATH_COVERAGE_SESSION_BIASED
```

It must also show:

```text
risk_probe_stop_rate_gate_passed=False
missing_path_gate_passed=False
microstructure_coverage_gate_passed=True
same_minute_ambiguity_gate_passed=True
training=False selection=False pnl=False shadow=False orders=False
```

Inspect the existing audit without regenerating it:

```powershell
python -c "import hashlib,json,pathlib; p=pathlib.Path(r'data\research\xauusd\dynamic_target_quality\icmarkets-xauusd-dynamic-target-quality-20260716-02'); m=json.loads((p/'manifest.json').read_text()); r=json.loads((p/'report.json').read_text()); print(r['integrity']); print(r['missing_path_bias']); print(r['microstructure_coverage']); print(r['entry_by_side_and_probe']); print(r['same_minute_probe_ambiguity']); print(r['diagnostic_gates']); print(r['interpretation']); print({k:r[k] for k in ('holdout_opened','prospective_outcomes_opened','ml_training_performed','risk_variant_selection_performed','target_approved_for_trading','pnl_calculated','shadow_mode_activated','orders_enabled')}); print('report_hash_ok',hashlib.sha256((p/'report.json').read_bytes()).hexdigest()==m['files']['report']['sha256'])"
```

Run verification:

```powershell
python -m unittest tests.test_dynamic_target_quality_audit -v
python -m unittest discover -s tests
python -m pip check
python -m compileall -q src tests
git status --short
```

Expected endings are `Ran 4 tests ... OK` and `Ran 271 tests ... OK`. This audit
is offline; MT5 does not need to be open.
## Duration-aware dynamic targets v3 (17 July 2026)

These three artifact-producing commands have already completed. Their IDs are
immutable; do not rerun them with the same IDs. Use new IDs only if the code or
declared protocol intentionally changes.

```powershell
python -m trading_app.services.lock_duration_aware_target_protocol --source-protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --source-quality-audit "data\research\xauusd\dynamic_target_quality\icmarkets-xauusd-dynamic-target-quality-20260716-02" --protocol-id icmarkets-xauusd-duration-aware-targets-v3-20260717-01

python -m trading_app.services.dynamic_target_development_dataset --protocol "data\research_protocols\xauusd\multifidelity\icmarkets-xauusd-multifidelity-20260704-01" --multitimeframe-context "data\features\xauusd\multitimeframe_context\icmarkets-xauusd-standard-mtf-context-20260711-02" --target-contract "data\research_protocols\xauusd\dynamic_targets\icmarkets-xauusd-dynamic-target-contract-v2-20260714-01" --duration-aware-protocol "data\research_protocols\xauusd\dynamic_targets\icmarkets-xauusd-duration-aware-targets-v3-20260717-01" --dataset-id icmarkets-xauusd-dynamic-targets-v3-development-20260717-01

python -m trading_app.services.dynamic_target_quality_audit --dynamic-dataset "data\features\xauusd\dynamic_targets_v3\icmarkets-xauusd-dynamic-targets-v3-development-20260717-01" --microstructure-dataset "data\features\xauusd\tick_microstructure\icmarkets-xauusd-tick-microstructure-development-01" --audit-id icmarkets-xauusd-dynamic-target-quality-v3-20260717-01
```

Run these verification commands now or after cloning/installing:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_duration_aware_targets tests.test_dynamic_target_development_dataset tests.test_dynamic_target_quality_audit -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Inspect the controlling result without rebuilding it:

```powershell
python -c "import json,pathlib; p=pathlib.Path(r'data\research\xauusd\dynamic_target_quality\icmarkets-xauusd-dynamic-target-quality-v3-20260717-01\report.json'); r=json.loads(p.read_text()); print(r['interpretation']); print(r['diagnostic_gates']); print(r['missing_path_bias']['overall']); print({k:v['hard_stop_rate'] for k,v in r['entry_by_side_and_probe'].items()})"
```

Success means the focused/full tests end in `OK`, `pip check` reports no broken
requirements, and the report status is `TARGET_QUALITY_SUPPORTS_BASELINE_DESIGN`.
The artifact commands require the ICMarkets Standard development configuration
already used by this project, but they do not connect to MT5. `.env.example`
needs no new variable for this offline stage.
## Dynamic model-ready dataset (17 July 2026)

These artifact commands completed successfully. Do not rerun them with the
same immutable IDs.

```powershell
python -m trading_app.services.lock_dynamic_model_contract --dynamic-target-dataset "data\features\xauusd\dynamic_targets_v3\icmarkets-xauusd-dynamic-targets-v3-development-20260717-01" --dynamic-target-quality-audit "data\research\xauusd\dynamic_target_quality\icmarkets-xauusd-dynamic-target-quality-v3-20260717-01" --microstructure-dataset "data\features\xauusd\tick_microstructure\icmarkets-xauusd-tick-microstructure-development-01" --contract-id icmarkets-xauusd-dynamic-model-dataset-contract-v1-20260717-01

python -m trading_app.services.dynamic_model_dataset --contract "data\research_protocols\xauusd\dynamic_models\icmarkets-xauusd-dynamic-model-dataset-contract-v1-20260717-01" --dataset-id icmarkets-xauusd-dynamic-model-ready-v1-20260717-01
```

Run these now to verify the current implementation without rebuilding data:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_dynamic_model_dataset tests.test_duration_aware_targets -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
```

Inspect the saved result:

```powershell
python -c "import json,pathlib; p=pathlib.Path(r'data\features\xauusd\dynamic_model_ready\icmarkets-xauusd-dynamic-model-ready-v1-20260717-01\quality_report.json'); r=json.loads(p.read_text()); print(r['interpretation']); print(r['file_row_counts']); print(r['build_counts']); print(r['rows_by_task_fold_role'])"
```

Finally inspect the working tree:

```powershell
git status --short
```

Success means focused/full tests end in `OK`, `pip check` reports no broken
requirements, and the saved status is
`DYNAMIC_MODEL_DATASET_READY_FOR_BASELINE_PROTOCOL`. No MT5 connection or new
`.env` setting is required because this is an offline transformation.

## Dynamic baseline-training protocol (17 July 2026)

This immutable artifact was created successfully. Do not rerun this exact
command with the same ID; `already exists` would be the intended safety result.

```powershell
python -m trading_app.services.lock_dynamic_baseline_protocol --model-dataset "data\features\xauusd\dynamic_model_ready\icmarkets-xauusd-dynamic-model-ready-v1-20260717-01" --protocol-id icmarkets-xauusd-dynamic-baseline-v1-20260717-01
```

Successful output:

```text
status=LOCKED_BEFORE_BASELINE_FIT
models entry_path=4 entry_stop=8 continuation_path=8
training=False test=False holdout=False prospective=False orders=False
wrote dynamic baseline protocol data\research_protocols\xauusd\dynamic_models\icmarkets-xauusd-dynamic-baseline-v1-20260717-01
```

Run these commands now to verify and inspect it:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_dynamic_baseline_protocol tests.test_dynamic_model_dataset -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
python -c "import json,pathlib; p=pathlib.Path(r'data\research_protocols\xauusd\dynamic_models\icmarkets-xauusd-dynamic-baseline-v1-20260717-01'); x=json.loads((p/'protocol.json').read_text()); m=json.loads((p/'manifest.json').read_text()); print(x['status']); print({k:len(v) for k,v in x['model_tasks'].items()}); print(x['interpretation']); print({k:m[k] for k in ('ml_training_performed','test_opened','holdout_opened','prospective_outcomes_opened','orders_enabled')})"
git status --short
```

Success means tests end in `OK`, `pip check` reports no broken requirements,
status is `LOCKED_BEFORE_BASELINE_FIT`, model counts are 4/8/8, and all five
printed safety flags are `False`. This is offline: MT5 need not be open and
`.env` requires no change. The model-fitting command is not implemented yet.

## Interrupted dynamic baseline run warning (17 July 2026)

The first real run was interrupted and wrote no final artifact. Do not assume
training completed. Before running it later, ask Codex to re-audit the runner
and confirm the command. The restart must begin from the start; there is no
resumable or valid partial result. MT5 and `.env` are not involved.

## Completed dynamic baseline research (17 July 2026)

The full command below has completed successfully. Do not rerun it with the
same immutable ID.

```powershell
python -m trading_app.services.dynamic_baseline_research --protocol "data\research_protocols\xauusd\dynamic_models\icmarkets-xauusd-dynamic-baseline-v1-20260717-01" --research-id icmarkets-xauusd-dynamic-baseline-research-v1-20260717-01
```

Final output:

```text
model groups passed=0 rejected=20 total=20
selected_test_candidate=NONE
status=NO_COHERENT_DYNAMIC_BASELINE_PASSED_VALIDATION
test=False holdout=False prospective=False pnl=False orders=False
wrote dynamic baseline research data\models\xauusd\dynamic_baseline\icmarkets-xauusd-dynamic-baseline-research-v1-20260717-01
```

Inspect the completed result without retraining:

```powershell
python -c "import json,pathlib; p=pathlib.Path(r'data\models\xauusd\dynamic_baseline\icmarkets-xauusd-dynamic-baseline-research-v1-20260717-01\report.json'); r=json.loads(p.read_text()); print(r['interpretation']); print(r['model_group_summary']); print(r['selected_test_candidate']); print(r['test_opened'],r['holdout_opened'],r['prospective_outcomes_opened'],r['pnl_calculated'],r['orders_enabled'])"
```

Verify the implementation:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_dynamic_baseline_protocol tests.test_dynamic_baseline_research -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 7 focused tests and 286 total tests end in `OK`, dependencies are
consistent, and inspection reports 0 passed / 20 rejected with every later-data
and execution flag `False`. MT5 need not be open and `.env` needs no change.

## Calibrated forecast-first path research (17 July 2026)

Both commands below completed successfully. Do not rerun either exact immutable
ID. No MT5 login, broker switch, or `.env` change is required.

Lock the protocol:

```powershell
python -m trading_app.services.lock_calibrated_path_forecast_protocol --dataset "data\features\xauusd\two_sided_forecasts\icmarkets-xauusd-two-sided-forecast-development-20260714-01" --protocol-id icmarkets-xauusd-calibrated-path-forecast-v1-20260717-01
```

Completed output:

```text
status=LOCKED_BEFORE_CALIBRATED_PATH_FIT
targets binary=2 regression=3 sides=2 horizons=3 folds=2
training=False test=False holdout=False prospective=False orders=False
wrote calibrated path protocol data\research_protocols\xauusd\path_forecasts\icmarkets-xauusd-calibrated-path-forecast-v1-20260717-01
```

Run the frozen offline experiment:

```powershell
python -m trading_app.services.calibrated_path_forecast_research --protocol "data\research_protocols\xauusd\path_forecasts\icmarkets-xauusd-calibrated-path-forecast-v1-20260717-01" --research-id icmarkets-xauusd-calibrated-path-forecast-research-v1-20260717-01
```

Completed final output:

```text
forecast groups passed=0 rejected=6 total=6
eligible_two_sided_horizons=[]
status=NO_COMPLETE_TWO_SIDED_CALIBRATED_PATH_FORECAST_PASSED
test=False holdout=False prospective=False pnl=False orders=False
wrote calibrated path forecast data\models\xauusd\calibrated_path_forecast\icmarkets-xauusd-calibrated-path-forecast-research-v1-20260717-01
```

Inspect the result without retraining:

```powershell
python -c "import json,pathlib; p=pathlib.Path(r'data\models\xauusd\calibrated_path_forecast\icmarkets-xauusd-calibrated-path-forecast-research-v1-20260717-01'); r=json.loads((p/'report.json').read_text()); print(r['model_group_summary']); print(r['eligible_two_sided_horizons']); print(r['interpretation']); print(r['test_opened'],r['holdout_opened'],r['prospective_outcomes_opened'],r['trade_plan_created'],r['pnl_calculated'],r['orders_enabled'])"
```

Verify the implementation:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_calibrated_path_forecast -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Successful foundation output is three focused tests and 289 total tests ending
in `OK`, `pip check` reporting no broken requirements, and compilation producing
no error. The model result itself is a valid rejection: 0/6 packages and no
eligible horizon. `already exists` from either completed command means the
immutable ID is protected; inspect it instead of changing or deleting it.

## Paired forecast-first microstructure experiment (17 July 2026)

The following build, lock, and research commands already completed. Do not
rerun them with the same immutable IDs. They are recorded for provenance.

```powershell
python -m trading_app.services.calibrated_path_forecast_dataset --forecast-dataset "data\features\xauusd\two_sided_forecasts\icmarkets-xauusd-two-sided-forecast-development-20260714-01" --microstructure-dataset "data\features\xauusd\tick_microstructure\icmarkets-xauusd-tick-microstructure-development-01" --dataset-id icmarkets-xauusd-calibrated-path-forecast-v2-paired-20260717-01

python -m trading_app.services.lock_calibrated_path_forecast_protocol --dataset "data\features\xauusd\calibrated_path_forecast_v2\icmarkets-xauusd-calibrated-path-forecast-v2-paired-20260717-01" --feature-set SOURCE_CONTEXT --protocol-id icmarkets-xauusd-calibrated-path-v2-paired-context-20260717-01

python -m trading_app.services.lock_calibrated_path_forecast_protocol --dataset "data\features\xauusd\calibrated_path_forecast_v2\icmarkets-xauusd-calibrated-path-forecast-v2-paired-20260717-01" --feature-set CONTEXT_PLUS_MICROSTRUCTURE --protocol-id icmarkets-xauusd-calibrated-path-v2-microstructure-20260717-01

python -m trading_app.services.calibrated_path_forecast_research --protocol "data\research_protocols\xauusd\path_forecasts\icmarkets-xauusd-calibrated-path-v2-paired-context-20260717-01" --research-id icmarkets-xauusd-calibrated-path-v2-paired-context-research-20260717-01

python -m trading_app.services.calibrated_path_forecast_research --protocol "data\research_protocols\xauusd\path_forecasts\icmarkets-xauusd-calibrated-path-v2-microstructure-20260717-01" --research-id icmarkets-xauusd-calibrated-path-v2-microstructure-research-20260717-01
```

Inspect the paired dataset without rebuilding it:

```powershell
python -c "import json,pathlib,hashlib; p=pathlib.Path(r'data\features\xauusd\calibrated_path_forecast_v2\icmarkets-xauusd-calibrated-path-forecast-v2-paired-20260717-01'); m=json.loads((p/'manifest.json').read_text()); q=json.loads((p/'quality_report.json').read_text()); h=lambda x:hashlib.sha256((p/x).read_bytes()).hexdigest(); print(m['files']['forecast_rows']['row_count'],len(m['context_feature_names']),len(m['microstructure_feature_names']),len(m['feature_names'])); print(q['build_counts'],q['interpretation']); print(h('request.json')==m['request_sha256'],h('quality_report.json')==m['quality_report_sha256'],h(m['files']['forecast_rows']['path'])==m['files']['forecast_rows']['sha256']); print(m['holdout_opened'],m['prospective_outcomes_opened'],m['ml_training_performed'],m['pnl_calculated'],m['orders_enabled'])"
```

Success means rows/features print as `10867 87 60 147`, all three hashes print
`True`, and all five safety flags print `False`.

Inspect the two final model statuses without retraining:

```powershell
python -c "import json,pathlib; b=pathlib.Path(r'data\models\xauusd\calibrated_path_forecast'); names=['icmarkets-xauusd-calibrated-path-v2-paired-context-research-20260717-01','icmarkets-xauusd-calibrated-path-v2-microstructure-research-20260717-01']; [(lambda r: print(n,r['information_set'],r['feature_count'],r['model_group_summary'],r['eligible_two_sided_horizons'],r['interpretation']['status'],r['test_opened'],r['holdout_opened'],r['prospective_outcomes_opened'],r['pnl_calculated'],r['orders_enabled']))(json.loads((b/n/'report.json').read_text())) for n in names]"
```

Both print 0 passed / 6 rejected, no eligible horizons, status
`NO_COMPLETE_TWO_SIDED_CALIBRATED_PATH_FORECAST_PASSED`, and five `False`
safety flags. The predictor counts are 86 for `CONTEXT_ONLY` and 146 for
`CONTEXT_PLUS_MICROSTRUCTURE`.

Run the current verification commands:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_calibrated_path_forecast_dataset tests.test_calibrated_path_forecast -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Successful output is six focused tests and 292 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback. These commands
are offline; MT5 need not be open and `.env` requires no change.

## Zero-paid event-information feasibility audit (17 July 2026)

The following immutable audit command completed successfully. Do not rerun it
with the same ID:

```powershell
python -m trading_app.services.event_data_feasibility_audit --audit-id icmarkets-xauusd-event-data-feasibility-20260717-01 --reviewed-on 2026-07-17 --macro-snapshot "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01"
```

Completed output:

```text
status=ZERO_PAID_EVENT_COLLECTION_FEASIBLE_WITH_LIMITS
historical_lockout=READY_FOR_RELEASE_SPECIFIC_ADAPTER_IMPLEMENTATION historical_actuals=PARTIAL_REQUIRES_RELEASE_SPECIFIC_ARCHIVE_PARSERS
historical_arrival=NOT_RECONSTRUCTABLE_PROSPECTIVE_ONLY consensus=BLOCKED_ZERO_PAID prospective=FEASIBLE_ZERO_PAID
network=False holdout=False prospective_outcomes=False training=False pnl=False orders=False
wrote event-data feasibility audit data\research\xauusd\event_data_feasibility\icmarkets-xauusd-event-data-feasibility-20260717-01
```

Inspect the existing result without rebuilding:

```powershell
python -c "import json,pathlib,hashlib; p=pathlib.Path(r'data\research\xauusd\event_data_feasibility\icmarkets-xauusd-event-data-feasibility-20260717-01'); m=json.loads((p/'manifest.json').read_text()); r=json.loads((p/'report.json').read_text()); h=lambda x:hashlib.sha256((p/x).read_bytes()).hexdigest(); print(r['interpretation']); print(r['source_summary']); print(r['field_availability_counts']); print(r['existing_macro_evidence']); print(r['feasibility']); print('hashes',all(h(v['path'])==v['sha256'] for v in m['files'].values())); print({k:r[k] for k in ('network_requests_performed','source_payloads_downloaded','holdout_opened','prospective_outcomes_opened','ml_training_performed','pnl_calculated','orders_enabled')})"
```

Successful inspection shows:

- five zero-paid authoritative sources;
- four historical schedule sources;
- 2,478 vintage macro observations;
- historical lockout ready for adapter implementation;
- historical exact arrival marked prospective-only;
- consensus blocked in zero-paid mode;
- both hashes `True`;
- all seven safety flags `False`.

Run the current verification commands:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_event_data_feasibility -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success is five focused tests and 297 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback. This audit is
offline: MT5 need not be open and `.env` requires no change.

The audit supports a synthetic/no-local-macro mode for tests or a fresh
workspace:

```powershell
python -m trading_app.services.event_data_feasibility_audit --audit-id YOUR-NEW-UNIQUE-ID --reviewed-on 2026-07-17 --without-macro-snapshot
```

Do not use that alternate command now; the real hash-verified artifact already
exists. A duplicate-ID error is the intended immutability protection.

## Fake-first normalized event pipeline (17 July 2026)

The synthetic self-test command below completed successfully. Do not rerun it
with the same immutable collection ID:

```powershell
python -m trading_app.services.event_pipeline_selftest --collection-id icmarkets-xauusd-event-pipeline-smoke-20260717-01
```

Completed output:

```text
raw_messages=2 normalized_releases=2 states={'RELEASED': 1, 'SCHEDULED': 1} consensus=0
real_provider=False holdout=False prospective_outcomes=False training=False pnl=False orders=False
wrote fake event pipeline data\selftests\xauusd\event_pipeline\icmarkets-xauusd-event-pipeline-smoke-20260717-01
```

Inspect the saved synthetic result without rerunning it:

```powershell
python -c "import json,pathlib,hashlib; p=pathlib.Path(r'data\selftests\xauusd\event_pipeline\icmarkets-xauusd-event-pipeline-smoke-20260717-01'); m=json.loads((p/'manifest.json').read_text()); q=json.loads((p/'quality_report.json').read_text()); raw=[json.loads(x) for x in (p/'raw_messages.jsonl').read_text().splitlines() if x]; ev=[json.loads(x) for x in (p/'macro_releases.jsonl').read_text().splitlines() if x]; h=lambda x:hashlib.sha256((p/x).read_bytes()).hexdigest(); print(q); print([(x['state'],x['system_received_at'],x['source_published_at'],x['actual_first_release'],x['consensus_as_known']) for x in ev]); print([json.loads(x['payload_text']).get('system_received_at') for x in raw]); print([x['system_received_at'] for x in ev]); print('hashes',all(h(v['path'])==v['sha256'] for v in m['files'].values())); print({k:m[k] for k in ('real_provider_connected','holdout_opened','prospective_outcomes_opened','ml_training_performed','pnl_calculated','orders_enabled')})"
```

Success means:

- two raw messages and two normalized records;
- one `SCHEDULED` and one `RELEASED` record;
- one actual value and zero consensus values;
- two-second publication-to-receive lag;
- hostile payload timestamps show 2099, while trusted normalized times remain
  in July 2026;
- every file hash is `True`;
- all six provider/outcome/training/trading flags are `False`.

Run current verification:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_event_pipeline tests.test_event_data_feasibility -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Successful output is nine focused tests and 301 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback. This is
synthetic and offline: MT5 need not be open and `.env` requires no change.

For a future synthetic rerun, use a genuinely new collection ID. Do not create
another one now merely to repeat the same evidence:

```powershell
python -m trading_app.services.event_pipeline_selftest --collection-id YOUR-NEW-UNIQUE-ID
```

## Official BLS release-schedule collection (17 July 2026)

MT5 can be closed. No `.env` value, broker login, account number, API key, or
paid service is used.

The following two immutable real batches already exist. Do not rerun these
exact IDs:

```powershell
python -m trading_app.services.bls_schedule_collect --collection-id bls-xauusd-schedule-20260717-01

python -m trading_app.services.bls_schedule_collect --collection-id bls-xauusd-schedule-20260717-02 --previous-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-01"
```

The first completed with 69 selected schedules from 313 calendar events. The
second reported all 69 unchanged.

Inspect the second batch without making a network request:

```powershell
python -c "import json,pathlib,hashlib; p=pathlib.Path(r'data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-02'); m=json.loads((p/'manifest.json').read_text()); q=json.loads((p/'quality_report.json').read_text()); raw=[json.loads(x) for x in (p/'raw_messages.jsonl').read_text().splitlines() if x]; ev=[json.loads(x) for x in (p/'macro_releases.jsonl').read_text().splitlines() if x]; h=lambda x:hashlib.sha256((p/x).read_bytes()).hexdigest(); print(q['collector_quality']['parser']); print(q['collector_quality']['schedule_comparison']['counts']); print(q['state_counts'],q['actual_value_count'],q['consensus_value_count']); print(raw[0]['payload_bytes'],raw[0]['retention'],raw[0]['payload_stored']); print('hashes',all(h(v['path'])==v['sha256'] for v in m['files'].values())); print({k:m[k] for k in ('real_provider_connected','holdout_opened','prospective_outcomes_opened','ml_training_performed','pnl_calculated','orders_enabled')})"
```

Successful output means:

- parser counts are 313 total, 69 selected, 244 ignored, and 0 duplicates;
- comparison counts are 69 unchanged and every change count is zero;
- states are 69 `SCHEDULED`, with zero actual and consensus values;
- retention is `METADATA_ONLY` and `payload_stored` is `False`;
- `hashes True`;
- real provider is `True`, while all outcome/training/P&L/order flags are
  `False`.

For a future schedule check, use a new immutable ID and compare with the latest
batch. Example only:

```powershell
python -m trading_app.services.bls_schedule_collect --collection-id bls-xauusd-schedule-YYYYMMDD-01 --previous-batch "data\raw\events\bls_schedule\LATEST-PRIOR-BATCH-ID"
```

Replace both placeholders. Reusing an existing collection ID intentionally
fails to protect the old observation.

Run verification:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_bls_schedule tests.test_event_pipeline -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success is ten focused tests and 307 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback.

Common failures:

- `macro release batch already exists`: the collection ID was reused; choose a
  new ID.
- `BLS calendar download failed`: BLS, DNS, TLS, firewall, or internet access
  was unavailable; no partial batch was written.
- `BLS response is not an ICS calendar`: the server returned an access/error
  page instead of the calendar; no batch was written.
- `conflicting duplicate UID`: one response contained ambiguous versions of
  the same event; collection stopped rather than guessing.
- `previous schedule batch is not entirely from BLS`: `--previous-batch`
  points to the wrong kind of artifact.

## BLS release-value contract self-test (17 July 2026)

This command is synthetic and already completed. Do not reuse its immutable
ID:

```powershell
python -m trading_app.services.bls_release_contract_selftest --collection-id icmarkets-xauusd-bls-release-contract-smoke-20260717-02
```

Completed output:

```text
families=3 contracts=12 first_release_values=12 complete=True
states={'RELEASED': 12} actuals=12 consensus=0 revisions=0
real_provider=False market_outcomes=False holdout=False prospective_outcomes=False training=False pnl=False orders=False
wrote BLS release contract self-test data\selftests\xauusd\bls_release_contract\icmarkets-xauusd-bls-release-contract-smoke-20260717-02
```

Inspect the saved result without rerunning:

```powershell
python -c "import json,pathlib; from trading_app.data_storage.macro_releases import load_macro_release_batch; p=pathlib.Path(r'data\selftests\xauusd\bls_release_contract\icmarkets-xauusd-bls-release-contract-smoke-20260717-02'); raw,ev,m=load_macro_release_batch(p); q=json.loads((p/'quality_report.json').read_text()); print(len(raw),len(ev),q['state_counts'],q['actual_value_count'],q['consensus_value_count']); print(q['collector_quality']); print([(x.measurement_id,x.actual_first_release,x.unit,x.seasonal_adjustment,x.release_version_kind) for x in ev]); print(m['real_provider_connected'],m['holdout_opened'],m['prospective_outcomes_opened'],m['ml_training_performed'],m['pnl_calculated'],m['orders_enabled'])"
```

Success means:

- `3 12 {'RELEASED': 12} 12 0`;
- three complete family parser results, each with a two-second arrival lag;
- 12 measurement IDs with explicit values, units, adjustment identities, and
  `FIRST_RELEASE_SNAPSHOT`;
- six final safety values are `False`.

Run current verification:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_bls_release_contract tests.test_bls_schedule tests.test_event_pipeline -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success is 17 focused tests and 314 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback.

For a future synthetic rerun only, choose a new ID:

```powershell
python -m trading_app.services.bls_release_contract_selftest --collection-id YOUR-NEW-UNIQUE-ID
```

The real prospective collector is documented in the following section. Do not
manually download an already-published page and label it first-release data;
only the bounded collector may create that claim.

Common failures:

- `first-release window`: the page arrived too late to claim release-time
  knowledge;
- `publication time does not match frozen schedule`: wrong page or schedule;
- `missing contract measurement`: one of the four required family values was
  not safely found, so no partial release was saved;
- `active scheduled event`: the source event was cancelled or already in the
  wrong lifecycle state;
- `measurement release metadata must be complete or absent`: a persisted row
  lost part of its unit/series/version provenance.

## Prospective BLS first-release collection (17 July 2026)

MT5 may be closed. No `.env` setting, broker login, API key, paid API, or
account number is used.

List the exact active future event IDs from the existing hash-verified real
schedule. This command does not contact a release page:

```powershell
python -m trading_app.services.prospective_bls_release_collect list --schedule-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-02" --limit 10
```

The verified listing starts with:

```text
2026-08-07T12:30:00+00:00 EMPLOYMENT_SITUATION BLS:93d74a64-1477-4579-b110-b4981fb17f32
2026-08-12T12:30:00+00:00 CPI                  BLS:a15b416d-318d-4e0e-a703-0651044bba29
2026-08-13T12:30:00+00:00 PPI                  BLS:f7d71d69-bfb8-4c58-a9a5-0cf5b8d1f0fd
listed=10 network_called=False outcomes=False training=False pnl=False orders=False
```

On 7 August, refresh the schedule before publication because BLS can change
release times. Run these two commands earlier that day:

```powershell
python -m trading_app.services.bls_schedule_collect --collection-id bls-xauusd-schedule-20260807-01 --previous-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-02"

python -m trading_app.services.prospective_bls_release_collect list --schedule-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260807-01" --limit 3
```

If that refreshed listing still shows the Employment Situation event below at
12:30 UTC, run the following command at 12:30 UTC, which is 18:30 in
Bangladesh. It may also start within the following five minutes, but starting
at the scheduled second gives the best arrival evidence:

```powershell
python -m trading_app.services.prospective_bls_release_collect collect --schedule-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260807-01" --event-id "BLS:93d74a64-1477-4579-b110-b4981fb17f32" --collection-id bls-xauusd-employment-20260807-01
```

Do not run that collection command before the scheduled time merely to test
it. An early call intentionally exits without contacting the release page.
If the refreshed listing shows another time or ID, use its exact displayed
values instead. If collection succeeds, do not reuse the collection ID.

Successful collection output has this shape:

```text
event_id=BLS:... family=EMPLOYMENT_SITUATION period=... attempts=... parser_retries=...
values=4 complete=True arrival_lag_seconds=...
real_provider=True payload_stored=False consensus=False outcomes=False holdout=False training=False pnl=False orders=False
wrote prospective BLS release batch data\raw\events\bls_releases\bls-xauusd-employment-20260807-01
```

Run current verification now:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_prospective_bls_release_collect tests.test_bls_release_contract tests.test_bls_schedule -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success is 18 focused tests and 319 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback.

Common failures:

- `has not reached its scheduled publication time`: the command was early;
  no release-page request or artifact was created.
- `first-release collection window has expired`: more than five minutes have
  passed; the page cannot honestly be called a first-release capture.
- `without a complete four-value release`: BLS kept serving an old, malformed,
  or partial page throughout the window; no partial artifact was written.
- `publication time does not match frozen schedule`: the endpoint still served
  another release or the official schedule changed; no values were saved.
- `macro release batch already exists`: that collection ID already succeeded;
  do not overwrite it.
- `Permission denied` while reading an existing generated batch: Windows file
  ACLs on that generated directory are blocking the current process. This is a
  local filesystem permission issue, not a parser or model failure.

## Federal Reserve FOMC schedule and statement metadata (19 July 2026)

MT5 may be closed. These commands need internet access but no `.env` setting,
API key, broker login, account number, or paid service.

The following real metadata-only collections already succeeded. Do not rerun
the same immutable IDs:

```powershell
python -m trading_app.services.fomc_event_collect schedule --collection-id fomc-xauusd-schedule-20260719-01

python -m trading_app.services.fomc_event_collect feed --collection-id fomc-xauusd-feed-20260719-01
```

Completed output:

```text
meetings=56 sep=28 notation_votes_ignored=1 statement_links=44
future_time=tentative_standard_1400_ET official_exact_future_time=False
real_provider=True payload_stored=False outcomes=False holdout=False training=False pnl=False orders=False

rss_items=15 statements=4 ignored=11 latest=2026-06-17T18:00:00+00:00
statement_text=False direction=False sentiment=False historical_local_arrival_reconstructed=False
real_provider=True payload_stored=False outcomes=False holdout=False training=False pnl=False orders=False
```

Inspect and hash-verify the existing artifacts without another network call:

```powershell
python -c "from datetime import UTC,datetime; from pathlib import Path; from trading_app.data_storage.macro_releases import load_macro_release_batch; s=Path(r'data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260719-01'); f=Path(r'data\raw\events\fomc_statement_feed\fomc-xauusd-feed-20260719-01'); sr,sv,sm=load_macro_release_batch(s); fr,fv,fm=load_macro_release_batch(f); future=[x for x in sv if x.scheduled_at>=datetime(2026,7,19,tzinfo=UTC)]; print('schedule',len(sr),len(sv),'feed',len(fr),len(fv)); print('next',[(x.event_id,x.scheduled_at.isoformat(),x.unit,x.period) for x in future[:6]]); print('feed_latest',[(x.event_id,x.source_published_at.isoformat(),x.system_received_at.isoformat()) for x in fv[-4:]]); print('flags',sm['real_provider_connected'],sm['ml_training_performed'],sm['pnl_calculated'],sm['orders_enabled'],fm['real_provider_connected'],fm['ml_training_performed'],fm['pnl_calculated'],fm['orders_enabled'])"
```

Important interpretation:

- the official calendar provides meeting dates, not an explicit confirmed
  future statement time;
- 2:00 p.m. Eastern is stored only as
  `TENTATIVE_STANDARD_1400_ET` for conservative event lockout planning;
- RSS `pubDate` values are official historical publication timestamps;
- the local receipt for those old items remains 19 July 2026 and is not
  reconstructed or backdated;
- no statement text, sentiment, direction, market outcome, model, or P&L was
  produced.

Run current verification:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest tests.test_fomc_event tests.test_prospective_bls_release_collect tests.test_bls_release_contract tests.test_bls_schedule -v
python -m unittest discover -s tests
python -m pip check
python -m compileall -q src tests
git status --short
```

Success is 24 focused tests and 325 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback.

For a later metadata refresh, use new IDs:

```powershell
python -m trading_app.services.fomc_event_collect schedule --collection-id YOUR-NEW-FOMC-SCHEDULE-ID

python -m trading_app.services.fomc_event_collect feed --collection-id YOUR-NEW-FOMC-FEED-ID
```

Replace both placeholders. Never reuse an existing ID.

Common failures:

- `Federal Reserve download failed`: internet, DNS, TLS, firewall, or the
  official site was unavailable; no partial batch was written.
- `contains no regular meetings`: the official calendar layout changed or an
  error page was returned.
- `unexpected Federal Reserve RSS channel`: the URL returned the wrong feed.
- `FOMC RSS publication cannot follow local receipt`: the provider timestamp
  would be in the future relative to the trusted local clock.
- `conflicting duplicate FOMC meeting`: two rows describe the same statement
  date differently; the adapter refuses to guess.
- `macro release batch already exists`: choose a new immutable collection ID.

## Bounded prospective FOMC statement collection (19 July 2026)

MT5 may be closed. No `.env` setting, broker login, account number, API key,
or paid service is used. The `status` command is network-free.

Run this now to hash-verify the existing schedule and pre-event RSS baseline:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.prospective_fomc_statement_collect status --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260719-01" --baseline-feed-batch "data\raw\events\fomc_statement_feed\fomc-xauusd-feed-20260719-01" --event-id "FED:FOMC:20260729:STATEMENT"
```

Successful current output:

```text
event_id=FED:FOMC:20260729:STATEMENT state=WAITING tentative_anchor_utc=2026-07-29T18:00:00+00:00
opens_utc=2026-07-29T17:55:00+00:00 closes_utc=2026-07-29T18:15:00+00:00
baseline_target_absent=True network_called=False statement_text=False direction=False sentiment=False
outcomes=False holdout=False training=False pnl=False orders=False
```

Do not run the `collect` command now. It intentionally fails without a network
call before 17:55 UTC on 29 July.

On 29 July, before 17:55 UTC (before 23:55 Bangladesh time), refresh both
inputs using new immutable IDs:

```powershell
python -m trading_app.services.fomc_event_collect schedule --collection-id fomc-xauusd-schedule-20260729-01

python -m trading_app.services.fomc_event_collect feed --collection-id fomc-xauusd-feed-pre-20260729-01

python -m trading_app.services.prospective_fomc_statement_collect status --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260729-01" --baseline-feed-batch "data\raw\events\fomc_statement_feed\fomc-xauusd-feed-pre-20260729-01" --event-id "FED:FOMC:20260729:STATEMENT"
```

The refreshed status must show `baseline_target_absent=True`. If the schedule
shows a changed event date or the status fails, do not guess or use the
collection command.

At or after 17:55 UTC on 29 July, which is 23:55 Bangladesh time, run exactly
one foreground collector:

```powershell
python -m trading_app.services.prospective_fomc_statement_collect collect --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260729-01" --baseline-feed-batch "data\raw\events\fomc_statement_feed\fomc-xauusd-feed-pre-20260729-01" --event-id "FED:FOMC:20260729:STATEMENT" --collection-id fomc-xauusd-statement-20260729-01
```

Leave that foreground command open until it succeeds or exits at 18:15 UTC
(00:15 Bangladesh time on 30 July). Do not start a second copy and do not
reuse the collection ID after success.

Successful collection output has this shape:

```text
event_id=FED:FOMC:20260729:STATEMENT attempts=... missing_retries=... parser_retries=...
provider_published=... local_arrival=... lag_seconds=...
real_provider=True payload_stored=False statement_text=False direction=False sentiment=False outcomes=False training=False pnl=False orders=False
wrote prospective FOMC statement batch data\raw\events\fomc_prospective_statements\fomc-xauusd-statement-20260729-01
```

Run current verification:

```powershell
python -m unittest tests.test_fomc_event tests.test_prospective_fomc_statement_collect -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success is 12 focused tests and 331 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback.

Common failures:

- `polling window has not opened`: the command is early; no RSS request or
  artifact was created.
- `polling window has expired`: the bounded window is over; the collector will
  not backdate a later response.
- `target FOMC statement already exists in the baseline feed`: the baseline
  was taken after publication and cannot prove a new prospective arrival.
- `baseline must be captured before the polling window opens`: refresh it
  earlier; do not move timestamps by hand.
- `without the exact official statement`: the official item did not appear
  before the deadline; no partial artifact was written.
- `macro release batch already exists`: the collection ID was already used and
  immutable data will not be overwritten.
- `Permission denied`: Windows ACLs block reading a generated artifact; this is
  a local file-permission issue, not a model or collector conclusion.

## Deterministic BLS/FOMC event-regime context (19 July 2026)

MT5 may be closed. These commands use existing local schedule artifacts and
make no network request. They require no `.env` changes, API key, broker login,
or paid service.

Activate the project environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Classify an ordinary timestamp before the FOMC lockout:

```powershell
python -m trading_app.services.event_regime_context --at "2026-07-29T17:20:00+00:00" --schedule-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-02" --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260719-01"
```

Expected: `regime=NORMAL blocks_new_entries=False`.

Classify the pre-event lockout:

```powershell
python -m trading_app.services.event_regime_context --at "2026-07-29T17:45:00+00:00" --schedule-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-02" --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260719-01"
```

Expected: `regime=PRE_EVENT_LOCKOUT blocks_new_entries=True`.

Classify the event window:

```powershell
python -m trading_app.services.event_regime_context --at "2026-07-29T18:05:00+00:00" --schedule-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-02" --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260719-01"
```

Expected: `regime=EVENT_WINDOW blocks_new_entries=True`.

Classify post-event stabilization:

```powershell
python -m trading_app.services.event_regime_context --at "2026-07-29T18:30:00+00:00" --schedule-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-02" --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260719-01"
```

Expected: `regime=POST_EVENT_STABILIZATION blocks_new_entries=True`.

Confirm the return to ordinary context:

```powershell
python -m trading_app.services.event_regime_context --at "2026-07-29T19:15:00+00:00" --schedule-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-02" --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260719-01"
```

Expected: `regime=NORMAL blocks_new_entries=False`.

Add `--json` to inspect policies, hashes, active events, next event, and all
closed safety flags:

```powershell
python -m trading_app.services.event_regime_context --at "2026-07-29T17:45:00+00:00" --schedule-batch "data\raw\events\bls_schedule\bls-xauusd-schedule-20260717-02" --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260719-01" --json
```

Run verification:

```powershell
python -m unittest tests.test_event_regime_context -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success is eight focused tests and 339 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback.

Common failures:

- `--at must include a UTC offset`: use a timestamp ending in `+00:00`;
- `schedule batch was not known at classification time`: the supplied schedule
  was collected later than the timestamp being classified and would leak
  future knowledge;
- `real-provider schedule batches`: a synthetic batch cannot authorize a real
  risk context;
- `released values cannot act as schedules`: a release-value/feed artifact was
  supplied instead of a schedule artifact;
- `unexpected unit`: the batch is not the expected BLS schedule or tentative
  FOMC schedule format;
- `Permission denied`: Windows ACLs block the generated artifact, not the
  classification logic.

## Reject-only event proposal gate (29 July 2026)

No `.env`, broker login, API key, MT5 terminal, paid service, or real schedule
is required for this synthetic gate self-test.

Activate the environment and run the concise self-test:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.event_proposal_gate_selftest
```

Expected summary:

```text
scenarios=7 normal_direction_preserved=2 event_direction_rejected=3 no_trade_escalated=0 direction_reversed=0
synthetic=True real_schedule=False prices=False outcomes=False training=False pnl=False mt5=False orders=False
```

Inspect all synthetic decisions:

```powershell
python -m trading_app.services.event_proposal_gate_selftest --json
```

Run focused and complete verification:

```powershell
python -m unittest tests.test_event_proposal_gate -v
python -m unittest tests.test_event_regime_context tests.test_event_proposal_gate -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success is eight focused gate tests, 16 combined regime/gate tests, and 347
total tests ending in `OK`; dependency output is
`No broken requirements found.`; compilation prints no traceback.

The important self-test cases are:

```text
NORMAL + LONG  -> LONG
NORMAL + SHORT -> SHORT
NORMAL + NO_TRADE -> NO_TRADE
PRE/EVENT/POST + LONG or SHORT -> NO_TRADE_EVENT_LOCKOUT
PRE/EVENT/POST + NO_TRADE -> NO_TRADE
```

Common failures:

- `proposal and event context must describe the same timestamp`: a stale event
  context was paired with a newer/older proposal;
- `event-risk context is internally inconsistent`: a non-normal context lost
  its active event explanation;
- `cannot escalate NO_TRADE`: code attempted to manufacture direction;
- `cannot reverse proposal direction`: code attempted LONG-to-SHORT or
  SHORT-to-LONG replacement.

## Required FOMC commands today, 29 July 2026

At the 16:25 Bangladesh-time check, today's refresh artifacts did not exist.
Run the following three commands now, before 23:55 Bangladesh time:

```powershell
python -m trading_app.services.fomc_event_collect schedule --collection-id fomc-xauusd-schedule-20260729-01

python -m trading_app.services.fomc_event_collect feed --collection-id fomc-xauusd-feed-pre-20260729-01

python -m trading_app.services.prospective_fomc_statement_collect status --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260729-01" --baseline-feed-batch "data\raw\events\fomc_statement_feed\fomc-xauusd-feed-pre-20260729-01" --event-id "FED:FOMC:20260729:STATEMENT"
```

The status must show:

```text
state=WAITING
baseline_target_absent=True
network_called=False
```

At 23:55 Bangladesh time on 29 July, run:

```powershell
python -m trading_app.services.prospective_fomc_statement_collect collect --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260729-01" --baseline-feed-batch "data\raw\events\fomc_statement_feed\fomc-xauusd-feed-pre-20260729-01" --event-id "FED:FOMC:20260729:STATEMENT" --collection-id fomc-xauusd-statement-20260729-01
```

Keep that foreground command open. It stops after success or by 00:15
Bangladesh time on 30 July. Do not run a second copy and do not reuse the
collection ID after success.

## 30 July: late FOMC outcome

Do not rerun the 29 July collector or invent a new collection ID for that same
event. The late feed already contained the statement and arrived after the
window closed. This optional status command confirms the safe refusal:

```powershell
python -m trading_app.services.prospective_fomc_statement_collect status --schedule-batch "data\raw\events\fomc_schedule\fomc-xauusd-schedule-20260729-01" --baseline-feed-batch "data\raw\events\fomc_statement_feed\fomc-xauusd-feed-pre-20260729-01" --event-id "FED:FOMC:20260729:STATEMENT"
```

Expected:

```text
prospective FOMC statement collection failed safely: target FOMC statement already exists in the baseline feed
```

This means the late feed cannot be labelled pre-event. It does not mean the
repository or feed artifact is damaged.

## Two-sided decision/event-gate adapter self-test (30 July 2026)

No `.env` change, broker login, MT5 terminal, API key, network, or market
collection is needed.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.two_sided_event_gate_selftest --run-id two-sided-event-gate-adapter-local-01
```

Expected:

```text
scenarios=6 normal_preserved=2 event_rejected=2 decision_changed=0 escalated=0 reversed=0
synthetic=True real_schedule=False prices=False outcomes=False training=False shadow=False pnl=False mt5=False orders=False
wrote immutable two-sided event-gate audit ...
```

The run ID names one immutable result. To run it again, use a new ID such as
`two-sided-event-gate-adapter-local-02`. Reusing an ID must fail instead of
overwriting evidence.

Run verification:

```powershell
python -m unittest tests.test_two_sided_event_gate_adapter -v
python -m unittest tests.test_two_sided_decision tests.test_event_proposal_gate tests.test_two_sided_event_gate_adapter -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means tests end in `OK`, pip reports
`No broken requirements found.`, and compilation prints no traceback.

Common failures:

- `already exists`: choose a new immutable run ID;
- `hash mismatch`: a stored audit file changed and cannot be trusted;
- `same timestamp`: the decision and event context describe different times;
- `directional decision and selected side do not match`: malformed upstream
  decision data was rejected;
- `Permission denied`: Windows ACLs blocked a generated artifact.

## Normal-market evidence inventory (30 July 2026)

This command is offline and read-only with respect to source research
artifacts. It needs no `.env` change, MT5 login, broker terminal, API key, or
network connection.

Activate the environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Run the reviewed eight-artifact catalog with a new immutable ID:

```powershell
python -m trading_app.services.normal_market_evidence_inventory --inventory-id icmarkets-xauusd-normal-market-evidence-local-01
```

Expected:

```text
artifacts=8 models=6 rejected=6 promoted=0 diagnostics=2
model_status=NO_MODEL_APPROVED_FOR_TRADING next=REGIME_ADAPTIVE_TWO_SIDED_FORECAST next_status=PROTOCOL_JUSTIFIED_NOT_YET_IMPLEMENTED
inventory_only=True source_hashes_verified=True outcomes=False test=False holdout=False prospective=False training=False pnl=False shadow=False mt5=False orders=False
wrote normal-market evidence inventory ...
```

The ID is immutable. For another run, change it to
`icmarkets-xauusd-normal-market-evidence-local-02`; do not delete or overwrite
the first result merely to reuse its ID.

Inspect the important conclusion:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\normal_market_evidence\icmarkets-xauusd-normal-market-evidence-local-01\report.json'); r=json.loads(p.read_text()); print(r['current_trading_model_status']); print(r['cross_artifact_conclusion']); print(r['next_experiment'])"
```

Run focused and complete verification:

```powershell
python -m unittest tests.test_normal_market_evidence_inventory -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means six focused tests and 359 total tests end in `OK`, pip reports
`No broken requirements found.`, and compilation prints no traceback.

Common failures:

- `already exists`: select a new immutable inventory ID;
- `artifact hash mismatch`: a source artifact changed after its manifest was
  written and the inventory refuses to trust it;
- `opened sealed capability`: an input opened TEST, holdout, prospective,
  P&L, shadow, or orders and is outside this development-only review;
- `unsupported normal-market artifact source`: the input needs a reviewed
  source-specific extractor before it can enter the inventory;
- `source does not match manifest`: provenance is inconsistent;
- `Permission denied`: Windows ACLs blocked generated artifact access.

## Lock regime-adaptive two-sided protocol (30 July 2026)

No `.env`, broker login, MT5, API key, or network is required.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.lock_regime_adaptive_protocol --protocol-id icmarkets-xauusd-regime-adaptive-local-01
```

Expected:

```text
status=LOCKED_BEFORE_REGIME_ADAPTIVE_DATASET_OR_FIT
folds=2 sides=2 tasks=3 horizons=60,240 partial_july=EXCLUDED
support=TRAIN_ONLY event_entry=NORMAL_ONLY unsupported=NO_TRADE drift_block=NO_TRADE
outcomes=False test=False holdout=False prospective=False training=False selection=False pnl=False shadow=False mt5=False orders=False
```

Use a new ID such as `icmarkets-xauusd-regime-adaptive-local-02` for a second
run; protocol IDs are immutable.

Inspect the rules:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research_protocols\xauusd\regime_adaptive\icmarkets-xauusd-regime-adaptive-local-01\protocol.json'); r=json.loads(p.read_text()); print(r['status']); print(r['chronology']); print(r['event_context']); print(r['regime_support']); print(r['target_contract']); print(r['rejection_gates']); print(r['ml_training_performed'], r['orders_enabled'])"
```

Verify:

```powershell
python -m unittest tests.test_regime_adaptive_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success is five focused and 364 total tests ending in `OK`,
`No broken requirements found.`, and no compilation traceback.

Common failures:

- `already exists`: use a new protocol ID;
- `another protocol family`: wrong evidence inventory;
- `source table hash mismatch`: a source dataset file changed;
- `does not cover frozen chronology`: required dates are unavailable;
- `missing support features`: regimes/drift cannot be calculated safely;
- `unsafe source flag`: later evidence or execution state was opened;
- `Permission denied`: Windows ACLs blocked generated files.

## Build and inspect the regime-adaptive dataset adapter (1 August 2026)

No `.env` change, MT5 login, broker terminal, API key, or network request is
needed. The real immutable artifact has already been written with ID
`icmarkets-xauusd-regime-adaptive-adapter-v1-20260801-01`; do not reuse that
ID.

Activate the project environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Inspect the completed real result:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\features\xauusd\regime_adaptive\icmarkets-xauusd-regime-adaptive-adapter-v1-20260801-01\quality_report.json'); r=json.loads(p.read_text()); print(r['interpretation']); print(r['source_feature_snapshot_rows'], r['checkpoint_annotation_rows'], r['usable_chronology_annotations'], r['model_row_eligible_annotations']); print(r['eligibility_reasons']); print({k:(v['supported_regimes'],v['eligible_rows']) for k,v in r['groups'].items()})"
```

Expected key result:

```text
source snapshots=14130
checkpoint annotations=56520
usable chronology annotations=36684
eligible annotations=0
status=BLOCKED_EVENT_CONTEXT_UNKNOWN_FOR_ALL_DEVELOPMENT_ROWS
```

To exercise the complete adapter again, use a new immutable ID:

```powershell
python -m trading_app.services.regime_adaptive_dataset --dataset-id icmarkets-xauusd-regime-adaptive-adapter-local-01
```

Expected conclusion:

```text
status=BLOCKED_EVENT_CONTEXT_UNKNOWN_FOR_ALL_DEVELOPMENT_ROWS
snapshots=14130 annotations=56520 usable_chronology=36684 eligible=0
event_context_unknown=36684 outcomes_opened=False training=False pnl=False mt5=False orders=False
next_action=REVIEW_HISTORICAL_EVENT_SCHEDULE_RECONSTRUCTION_PROTOCOL
```

Run verification:

```powershell
python -m unittest tests.test_regime_adaptive_dataset tests.test_regime_adaptive_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means nine focused tests and 368 total tests end in `OK`, pip reports
`No broken requirements found.`, and compilation prints no traceback.

Common failures:

- `already exists`: choose a new dataset ID; immutable evidence is not
  overwritten;
- `source ... changed after protocol lock` or `hash mismatch`: a locked input
  changed and must not be trusted silently;
- `empty schedule batch` or `mixes providers`: schedule provenance is invalid;
- `Permission denied`: Windows ACLs blocked a generated artifact;
- zero eligible rows with the documented status is the expected research
  conclusion, not a Python crash.

## Lock historical event-schedule reconstruction rules (1 August 2026)

No `.env`, MT5 login, broker terminal, API key, or network is needed. The real
protocol ID below already exists and must not be reused.

Activate the environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Inspect the completed real protocol:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research_protocols\xauusd\historical_event_schedule\icmarkets-xauusd-historical-event-schedule-v1-20260801-01\protocol.json'); r=json.loads(p.read_text()); print(r['status']); print(r['blocked_counts']); print(r['source_readiness']); print(r['research_modes']); print(r['coverage_rules']); print(r['interpretation']); print(r['network_called'], r['historical_payloads_downloaded'], r['ml_training_performed'], r['orders_enabled'])"
```

Expected key result:

```text
LOCKED_BEFORE_HISTORICAL_SCHEDULE_DOWNLOAD_OR_ADAPTER_RERUN
{'usable_chronology_annotations': 36684, 'event_context_unknown_annotations': 36684}
FEDERAL_RESERVE_OFFICIAL=STRICT_EVIDENCE_SOURCE_IDENTIFIED_READY_FOR_ADAPTER
BLS_OFFICIAL=CONDITIONAL_REQUIRES_MONTHLY_PAGE_EVIDENCE_AUDIT
```

To exercise the lock again, use a new immutable ID:

```powershell
python -m trading_app.services.lock_historical_event_schedule_protocol --protocol-id icmarkets-xauusd-historical-event-schedule-local-01 --reviewed-at 2026-08-01T00:00:00+00:00
```

Expected output:

```text
status=HISTORICAL_EVENT_SCHEDULE_RECONSTRUCTION_RULES_LOCKED
fomc=STRICT_EVIDENCE_SOURCE_IDENTIFIED_READY_FOR_ADAPTER bls=CONDITIONAL_REQUIRES_MONTHLY_PAGE_EVIDENCE_AUDIT
strict_asof_can_authorize=True retrospective_mask_can_authorize=False unknown=NO_TRADE
network=False payloads=False prices=False outcomes=False test=False holdout=False prospective=False training=False pnl=False mt5=False orders=False
```

Run verification:

```powershell
python -m unittest tests.test_historical_event_schedule_protocol tests.test_regime_adaptive_dataset tests.test_regime_adaptive_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 14 focused tests and the complete suite end in `OK`, pip reports
`No broken requirements found.`, and compilation prints no traceback.

Common failures:

- `already exists`: choose a new immutable protocol ID;
- `bound to a different regime protocol`: the blocked adapter and protocol do
  not have matching hashes;
- `does not have the reviewed event-context block`: the wrong adapter was
  supplied;
- `blocked counts are inconsistent`: not every usable row has the reviewed
  unknown-event condition;
- `hash mismatch`: a source or stored protocol changed;
- this lock command does not download historical calendars or train a model.

## Collect and audit official historical schedules (2 August 2026)

No `.env`, broker login, MT5 terminal, account number, or API key is used.
The collector makes five read-only requests to official Fed/BLS pages.

Activate the existing environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Inspect the completed immutable audit; do not rerun its existing ID:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\historical_event_schedule_evidence\icmarkets-xauusd-historical-event-evidence-20260802-01\report.json'); r=json.loads(p.read_text()); print(r['interpretation']); print(r['checkpoint_rows'], r['in_fold_annotation_rows']); print(r['strict_known_in_fold_annotations'], r['strict_normal_in_fold_annotations'], r['event_lockout_in_fold_annotations'], r['strict_unknown_in_fold_annotations']); print(r['strict_known_fraction'], r['strict_normal_fraction']); print(r['by_month']); print(r['price_values_used'], r['ml_training_performed'], r['orders_enabled'])"
```

Expected key result:

```text
status=PARTIAL_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE
checkpoints=14130 in_fold=36684
known=29340 normal=29076 lockout=264 unknown=7344
known_fraction=0.799803729146
prices=False training=False orders=False
```

Hash-verify every retained official and derived file:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.historical_event_schedule_evidence import load_historical_event_schedule_evidence; p=Path(r'data\research\xauusd\historical_event_schedule_evidence\icmarkets-xauusd-historical-event-evidence-20260802-01'); m=load_historical_event_schedule_evidence(p); print(m['audit_id'], m['files']['normalized_events']['row_count'], m['files']['checkpoint_coverage']['row_count'], m['price_values_used'], m['ml_training_performed'], m['orders_enabled'])"
```

To exercise collection again, use a new immutable ID and internet access:

```powershell
python -m trading_app.services.historical_event_schedule_evidence --audit-id icmarkets-xauusd-historical-event-evidence-local-01
```

Run verification:

```powershell
python -m unittest tests.test_historical_event_schedule_evidence -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means five focused tests and 378 total tests end in `OK`, pip prints
`No broken requirements found.`, compilation has no traceback, and collection
prints `PARTIAL_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE`.

Common failures:

- `already exists`: choose a new audit ID; immutable evidence is not replaced;
- `download failed`: internet, TLS, provider availability, or an official
  site's temporary access policy blocked the request;
- `contract text is incomplete` or `lacks exactly one`: an official page no
  longer matches the frozen contract, so the collector stops safely;
- `hash mismatch`: a locked input or retained page changed;
- `Permission denied`: Windows ACLs blocked a generated artifact;
- partial coverage is expected: unverifiable early-May/June rows stay
  NO_TRADE instead of being backdated.

## Integrate historical event evidence into the regime adapter (2 August 2026)

This command needs no `.env`, network, MT5 login, broker account, or API key.
The canonical v3 artifact already exists; do not reuse its ID.

Activate the environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Inspect the canonical real result:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\features\xauusd\regime_adaptive\icmarkets-xauusd-regime-adaptive-event-evidence-v3-20260802-01\quality_report.json'); r=json.loads(p.read_text()); print(r['interpretation']); print(r['checkpoint_annotation_rows'], r['usable_chronology_annotations'], r['event_context_known_annotations']); print(r['model_row_eligible_annotations'], r['eligible_unique_checkpoints'], r['eligible_by_role']); print(r['in_fold_eligibility_reasons']); print(r['by_role']); print(r['source_feature_values_opened'], r['source_outcome_tables_opened'], r['ml_training_performed'], r['orders_enabled'])"
```

Expected key result:

```text
status=BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS
annotations=56520 in_fold=36684 known=29340 eligible=11024
eligible_fit=11024 eligible_calibration=0 eligible_validation=0
features_opened=False outcomes_opened=False training=False orders=False
```

Hash-verify the canonical artifact:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.regime_adaptive_datasets import load_regime_adaptive_dataset; p=Path(r'data\features\xauusd\regime_adaptive\icmarkets-xauusd-regime-adaptive-event-evidence-v3-20260802-01'); m=load_regime_adaptive_dataset(p); print(m['dataset_id'],m['files']['checkpoint_annotations']['row_count'],m['ml_training_performed'],m['orders_enabled'])"
```

To exercise the integration again, use a new immutable local ID:

```powershell
python -m trading_app.services.regime_adaptive_evidence_adapter --dataset-id icmarkets-xauusd-regime-adaptive-event-evidence-local-01
```

Expected status is still the documented blocker, not a Python failure:

```text
status=BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS
eligible_fit=11024 eligible_calibration=0 eligible_validation=0
next_action=AUDIT_SUPPORT_AND_DRIFT_REJECTIONS_BY_ROLE_REGIME_AND_FEATURE_WITHOUT_OUTCOMES_OR_RETUNING
```

Run verification:

```powershell
python -m unittest tests.test_regime_adaptive_evidence_adapter tests.test_regime_adaptive_dataset tests.test_historical_event_schedule_evidence -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 12 focused tests and 381 total tests end in `OK`, pip prints
`No broken requirements found.`, compilation has no traceback, and hash
verification prints `56520 False False`.

Common failures:

- `already exists`: choose a new dataset ID; never overwrite v3;
- `bound to a different adapter`: event evidence and base adapter hashes do
  not match;
- `base adapter is not the reviewed all-unknown artifact`: the wrong base
  adapter was selected;
- `missing checkpoint` or `internally inconsistent`: coverage is incomplete
  or contradictory and cannot authorize rows;
- zero calibration/validation eligibility is the measured research blocker,
  not a command or installation error;
- do not use the superseded v2 artifact for readiness conclusions.

## Audit regime support and PSI drift capacity (2 August 2026)

No `.env`, network, broker login, MT5 terminal, API key, target file, or model
is needed. The canonical audit already exists; do not reuse its ID.

Activate the environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Inspect the canonical result:

```powershell
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\regime_support_drift_audits\icmarkets-xauusd-regime-support-drift-v2-20260802-01\report.json'); r=json.loads(p.read_text()); e=r['evaluation']; print(r['interpretation']); print(e['gate_survival']); print(e['support']); print(e['drift']['states']); print(e['drift']['unknown_breakdown']); print(e['drift']['prior_window_rows']); print(e['drift']['prior_window_capacity']); print(e['drift']['maximum_psi']); print(e['drift']['maximum_psi_driver_counts']); print(r['source_feature_values_opened'], r['source_outcome_tables_opened'], r['thresholds_changed'], r['ml_training_performed'], r['orders_enabled'])"
```

Expected key result:

```text
status=BLOCKED_DRIFT_GATE_HAS_ZERO_EVENT_NORMAL_EVALUATION_SURVIVORS
evaluation_rows=18820 event_normal=13226 support_only=11686 drift_only=0
event_support=8028 event_drift=0 all_gates=0
median prior-window rows=9 maximum=38
median maximum PSI=9.237446511539 block threshold=0.25
features=False outcomes=False thresholds_changed=False training=False orders=False
```

Hash-verify the audit:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.regime_support_drift_audits import load_regime_support_drift_audit; p=Path(r'data\research\xauusd\regime_support_drift_audits\icmarkets-xauusd-regime-support-drift-v2-20260802-01'); m=load_regime_support_drift_audit(p); print(m['audit_id'],m['thresholds_changed'],m['ml_training_performed'],m['orders_enabled'])"
```

To exercise the audit again, use a new immutable ID:

```powershell
python -m trading_app.services.regime_support_drift_audit --audit-id icmarkets-xauusd-regime-support-drift-local-01
```

Run verification:

```powershell
python -m unittest tests.test_regime_support_drift_audit tests.test_regime_adaptive_evidence_adapter -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 7 focused tests and 385 total tests end in `OK`, pip prints
`No broken requirements found.`, compilation has no traceback, and artifact
verification prints three `False` safety values.

Common failures:

- `already exists`: use a new audit ID; never overwrite the canonical v2;
- `does not have the reviewed evaluation-row block`: the wrong adapter was
  selected;
- `changed after event integration` or `hash mismatch`: lineage changed and
  the diagnostic stops safely;
- `drift audit thresholds are invalid`: protocol thresholds are inconsistent;
- `drift_only=0` is the measured methodology blocker, not a Python error;
- do not use the first superseded audit because it lacks UNKNOWN-cause detail.

## Inspect the locked revised drift-capacity protocol (2 August 2026)

This step needs no `.env`, network, broker login, MT5 terminal, API key,
target/outcome data, or model training. The canonical ID already exists; do
not run the lock command again with that ID.

Activate the environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Hash-verify and inspect the canonical protocol:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.revised_regime_drift_protocols import load_revised_regime_drift_protocol; p=load_revised_regime_drift_protocol(Path(r'data\research_protocols\xauusd\revised_regime_drift\icmarkets-xauusd-revised-drift-capacity-v1-20260802-01')); d=p['replacement_drift']; print(p['protocol_id']); print(p['protocol_sha256']); print(d['method_id'], d['grouping'], d['maximum_current_age_hours'], d['minimum_current_observations']); print(p['interpretation']); print(p['ml_training_performed'], p['orders_enabled'])"
```

Expected key output:

```text
icmarkets-xauusd-revised-drift-capacity-v1-20260802-01
669d1d0b1907156142645bd00436db744dfc2a3e6e4b1e7f1ca298d93d267c8e
SESSION_LEVEL_TRAILING_168H_FIT_QUINTILE_PSI_V1 SESSION_BUCKET_ONLY 168 100
status=REVISED_REGIME_DRIFT_CAPACITY_RULES_LOCKED
False False
```

Run focused and full verification:

```powershell
python -m unittest tests.test_revised_regime_drift_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 5 focused tests and 390 total tests end in `OK`, pip prints
`No broken requirements found.`, compilation prints no traceback, and the
artifact inspection ends in `False False` for training and orders.

Only if intentionally exercising immutable creation, choose a new local ID:

```powershell
python -m trading_app.services.lock_revised_regime_drift_protocol --protocol-id icmarkets-xauusd-revised-drift-capacity-local-01 --reviewed-at 2026-08-02T00:00:00+00:00
```

Common failures:

- `already exists`: the ID is immutable; inspect the canonical artifact or
  choose a new local ID;
- `Permission denied`: the process cannot read a generated data artifact;
  close software holding that file and retry from the repository root;
- `diagnostic evidence changed`: the command was pointed at a different audit;
- `bound to a different adapter`: source hashes do not match;
- `hash mismatch`: an input or protocol file changed after it was written;
- the protocol being locked does not mean the new gate passed, and it does not
  mean any model is approved. The next adapter rerun measures that.

## Inspect the revised drift adapter and capacity result (2 August 2026)

No `.env`, MT5 login, broker account, API key, or network connection is needed.
The canonical artifact already exists; do not reuse its immutable ID.

Activate the environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Hash-verify and inspect the canonical result:

```powershell
python -c "import json,pathlib; from trading_app.data_storage.regime_adaptive_datasets import load_regime_adaptive_dataset; p=pathlib.Path(r'data\features\xauusd\regime_adaptive\icmarkets-xauusd-regime-adaptive-revised-drift-v1-20260802-01'); m=load_regime_adaptive_dataset(p); r=json.loads((p/'quality_report.json').read_text()); print(m['dataset_id'],m['files']['checkpoint_annotations']['row_count']); print(r['interpretation']); print(r['reference_capacity']); print(r['eligible_by_role']); print(r['eligible_by_fold_horizon_role']); print(r['drift_states']); print(r['gate_survival']); print(r['capacity_gate_failures']); print(r['maximum_psi_driver_counts']); print(r['source_feature_values_opened'],r['source_outcome_tables_opened'],r['ml_training_performed'],r['orders_enabled'])"
```

Expected key result:

```text
status=REVISED_DRIFT_CAPACITY_GATE_FAILED_BRANCH_CLOSED
annotations=56520
eligible FIT=11024 CALIBRATION=0 VALIDATION=22
BLOCK=18336 WARNING=484
event_and_support=8028 all_gates=22
feature_values_opened=True outcomes_opened=False training=False orders=False
```

The `True` feature flag is intentional: the five market-condition columns had
to be read to recompute PSI. It does not mean labels, targets, P&L, or outcomes
were opened.

Run focused and full verification:

```powershell
python -m unittest tests.test_revised_regime_drift_adapter tests.test_revised_regime_drift_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 10 focused tests and 395 total tests end in `OK`, pip prints
`No broken requirements found.`, and compilation has no traceback.

Only to exercise creation again, use a new local immutable ID:

```powershell
python -m trading_app.services.revised_regime_drift_adapter --dataset-id icmarkets-xauusd-regime-adaptive-revised-drift-local-01
```

Common failures:

- `already exists`: inspect the canonical result or choose a new local ID;
- `feature snapshots changed`: a hash-bound source file no longer matches;
- `session differs from frozen annotation`: source features and adapter do not
  describe the same checkpoint;
- `CAPACITY_UNKNOWN`: fewer than the locked 500 FIT or 100 recent rows, or a
  required feature is missing;
- `FAILED_BRANCH_CLOSED` is a valid research conclusion, not a Python error.

## Inspect the locked weekly rolling adaptation protocol (2 August 2026)

This step needs no `.env`, MT5 login, broker account, network, or API key. The
canonical protocol already exists; do not reuse its immutable ID.

Activate the environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Hash-verify and inspect the canonical protocol:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.rolling_walk_forward_adaptation_protocols import load_rolling_walk_forward_adaptation_protocol; p=load_rolling_walk_forward_adaptation_protocol(Path(r'data\research_protocols\xauusd\rolling_walk_forward_adaptation\icmarkets-xauusd-weekly-rolling-adaptation-v1-20260802-01')); print(p['protocol_id']); print(p['protocol_sha256']); print(p['interpretation']); print(len(p['chronology']['folds']),p['chronology']['training_lookback_days'],p['chronology']['refit_step_days']); print(p['forecast_contract']['sides'],p['forecast_contract']['final_entry_decisions']); print(p['source_feature_values_opened'],p['source_target_values_opened'],p['ml_training_performed'],p['orders_enabled'])"
```

Expected key output:

```text
icmarkets-xauusd-weekly-rolling-adaptation-v1-20260802-01
013c0d2a1a854a5bd4eb23dd982767a300bd30147da99672949dcf1cfd262345
status=WEEKLY_ROLLING_ADAPTATION_RULES_LOCKED
7 28 7
['LONG', 'SHORT'] ['LONG', 'SHORT', 'WAIT', 'NO_TRADE']
False False False False
```

Run focused and full verification:

```powershell
python -m unittest tests.test_rolling_walk_forward_adaptation_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 5 focused tests and 400 total tests end in `OK`, pip prints
`No broken requirements found.`, and compilation has no traceback.

Only to exercise immutable creation, choose a new local ID:

```powershell
python -m trading_app.services.lock_rolling_walk_forward_adaptation_protocol --protocol-id icmarkets-xauusd-weekly-rolling-adaptation-local-01 --reviewed-at 2026-08-02T00:00:00+00:00
```

Common failures:

- `already exists`: inspect the canonical artifact or choose a new local ID;
- `source branch is not the reviewed closure`: the wrong predecessor artifact
  was supplied;
- `feature snapshots changed`: the source no longer matches its locked hash;
- `event evidence hash mismatch`: an official page or normalized coverage file
  changed after collection;
- `closed-branch evidence changed`: the protocol is being built from different
  results and stops rather than silently changing its premise.

## Inspect weekly rolling metadata feasibility (2 August 2026)

No `.env` change, MT5 login, broker login, network connection, or API key is
needed. The canonical immutable artifact already exists, so do not rerun its
creation command with the same dataset ID.

Activate the existing Windows environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Hash-verify the artifact and its sealed capabilities:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.rolling_walk_forward_metadata import load_rolling_walk_forward_metadata; p=Path(r'data\features\xauusd\rolling_walk_forward_metadata\icmarkets-xauusd-weekly-rolling-metadata-v1-20260802-01'); m=load_rolling_walk_forward_metadata(p); print('hash_verified',m['dataset_id'],m['files']['checkpoint_annotations']['row_count']); print({k:m[k] for k in ('source_target_values_opened','source_outcome_tables_opened','ml_training_performed','pnl_calculated','mt5_connected','orders_enabled')})"
```

Expected key output:

```text
hash_verified icmarkets-xauusd-weekly-rolling-metadata-v1-20260802-01 197820
{'source_target_values_opened': False, ..., 'orders_enabled': False}
```

Inspect the research conclusion and surviving row totals:

```powershell
python -c "import json,pathlib; p=pathlib.Path(r'data\features\xauusd\rolling_walk_forward_metadata\icmarkets-xauusd-weekly-rolling-metadata-v1-20260802-01\report.json'); r=json.loads(p.read_text()); print(r['interpretation']); print(r['eligible_by_role']); print(r['drift_states']); print('gate_failures',len(r['metadata_gate_failures']))"
```

Expected key output:

```text
status: WEEKLY_ROLLING_METADATA_GATE_FAILED_BRANCH_CLOSED
eligible_by_role: FIT 35678, CALIBRATION 650, VALIDATION 88
drift_states: BLOCK 27620, OK 12, WARNING 2712
gate_failures 30
```

Run focused and full project verification:

```powershell
python -m unittest tests.test_rolling_walk_forward_metadata tests.test_rolling_walk_forward_adaptation_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 10 focused tests and all project tests end in `OK`, pip prints
`No broken requirements found.`, and compilation prints no traceback.

Only if code-level creation needs to be exercised again, choose a new local ID:

```powershell
python -m trading_app.services.rolling_walk_forward_metadata --dataset-id icmarkets-xauusd-weekly-rolling-metadata-local-01
```

Common failures:

- `already exists`: the immutable ID is already used; inspect it or choose a
  genuinely new local ID;
- `feature snapshots changed`: source features no longer match the locked hash;
- `event coverage does not match feature checkpoints`: strict event evidence
  is missing, duplicated, or misaligned;
- `FAILED_BRANCH_CLOSED`: the program worked and reached a negative research
  conclusion; this is not a Python setup failure.

## Inspect the weekly rolling branch closeout (2 August 2026)

No `.env`, MT5 login, network connection, or API key is needed. The canonical
closeout already exists; do not rerun its creation with the same immutable ID.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
```

Hash-verify the canonical closeout:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.rolling_walk_forward_closeouts import load_rolling_walk_forward_closeout; p=Path(r'data\research\xauusd\rolling_walk_forward_closeouts\icmarkets-xauusd-weekly-rolling-closeout-v1-20260802-01'); m=load_rolling_walk_forward_closeout(p); print('hash_verified',m['closeout_id']); print({k:m[k] for k in ('source_feature_values_opened','source_target_values_opened','source_outcome_tables_opened','ml_training_performed','pnl_calculated','mt5_connected','orders_enabled')})"
```

Expected key output:

```text
hash_verified icmarkets-xauusd-weekly-rolling-closeout-v1-20260802-01
all printed safety values are False
```

Inspect the closeout decision:

```powershell
python -c "import json,pathlib; p=pathlib.Path(r'data\research\xauusd\rolling_walk_forward_closeouts\icmarkets-xauusd-weekly-rolling-closeout-v1-20260802-01\report.json'); r=json.loads(p.read_text()); print(r['branch']); print(r['verified_failure']); print(r['decision']); print(r['future_research_boundary'])"
```

Expected key output includes:

```text
WEEKLY_ROLLING_BRANCH_CLOSED
gate_failure_count: 30
target_join_allowed: False
model_training_allowed: False
threshold_relaxation_allowed: False
NO_MODEL_APPROVED_FOR_TRADING
```

Run focused and complete verification:

```powershell
python -m unittest tests.test_rolling_walk_forward_closeout -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 5 focused tests and all 410 project tests end in `OK`, pip prints
`No broken requirements found.`, and compilation/diff checks have no errors.

Only to exercise creation with the same verified inputs, use a new local ID:

```powershell
python -m trading_app.services.close_rolling_walk_forward_branch --closeout-id icmarkets-xauusd-weekly-rolling-closeout-local-01
```

Common failures:

- `already exists`: the immutable ID has already been used;
- `hash mismatch`: a bound artifact changed after it was recorded;
- `metadata does not reference this protocol`: unrelated evidence was supplied;
- `refuses metadata that passed its gate`: a successful branch cannot be
  falsely recorded as failed;
- `unsafe ... flag`: targets, outcomes, training, MT5, or orders were opened and
  the closeout stopped instead of hiding that state.

## Inspect the information-direction decision (2 August 2026)

No `.env`, MT5 login, network call, or API key is needed for this completed
decision. Do not recreate the canonical immutable ID.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
```

Hash-verify the decision and safety flags:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.information_direction_decisions import load_information_direction_decision; p=Path(r'data\research\xauusd\information_direction_decisions\icmarkets-xauusd-information-direction-v1-20260802-01'); m=load_information_direction_decision(p); print('hash_verified',m['decision_id']); print({k:m[k] for k in ('source_metadata_opened','prior_development_reports_opened','source_feature_values_opened','source_target_values_opened','source_outcome_tables_opened','ml_training_performed','mt5_connected','orders_enabled')})"
```

Expected key output:

```text
hash_verified icmarkets-xauusd-information-direction-v1-20260802-01
source_metadata_opened=True
prior_development_reports_opened=True
all feature/target/outcome/training/MT5/order flags=False
```

Inspect the four candidate directions and final selection:

```powershell
python -c "import json,pathlib; p=pathlib.Path(r'data\research\xauusd\information_direction_decisions\icmarkets-xauusd-information-direction-v1-20260802-01\report.json'); r=json.loads(p.read_text()); print(r['status'],r['selected_direction'],r['selected_scope']); [print(x['direction_id'],x['status'],x['observed'],x['failure_reasons']) for x in r['directions']]; print(r['decision'])"
```

Expected conclusion:

```text
NO_NEW_MODEL_BRANCH_READY_CROSS_ASSET_PROBE_SELECTED
INTRADAY_CROSS_ASSET_CONTEXT FEASIBILITY_PROBE_ONLY
new_model_branch_ready=False
new_model_training_allowed=False
next_action=BUILD_READ_ONLY_MT5_CROSS_ASSET_AVAILABILITY_PROBE
```

Run focused and complete verification:

```powershell
python -m unittest tests.test_information_direction_selection -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 5 focused tests and all 415 project tests end in `OK`, pip prints
`No broken requirements found.`, and compilation/diff checks have no errors.

Only to exercise the metadata-only selection again, use a new local ID:

```powershell
python -m trading_app.services.select_information_direction --decision-id icmarkets-xauusd-information-direction-local-01
```

Common failures:

- `already exists`: the immutable decision ID is already used;
- `hash mismatch`: a declared evidence artifact changed;
- `weekly branch must be formally closed`: the required predecessor closeout
  is absent or inconsistent;
- `prospective outcomes must remain sealed`: future outcomes were opened and
  selection stops;
- `NOT_READY` is a valid evidence conclusion, not a Python error.

## Inspect or rerun the IC Markets cross-asset availability probe (3 August 2026)

Open the repository root in VS Code, select `venv\Scripts\python.exe` as the
Python interpreter, and use the VS Code PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
```

The canonical corrected artifact already exists. Hash-verify it without
connecting to MT5:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.cross_asset_availability import load_cross_asset_availability; p=Path(r'data\research\xauusd\cross_asset_availability\icmarkets-xauusd-cross-asset-availability-20260803-02'); m=load_cross_asset_availability(p); print('hash_verified',m['probe_id']); print({k:m[k] for k in ('price_values_persisted','source_target_values_opened','source_outcome_tables_opened','ml_training_performed','pnl_calculated','orders_enabled')})"
```

Inspect the conclusion and exact symbols:

```powershell
python -c "import json,pathlib; p=pathlib.Path(r'data\research\xauusd\cross_asset_availability\icmarkets-xauusd-cross-asset-availability-20260803-02'); r=json.loads((p/'report.json').read_text()); print(r['status']); print(r['available_categories'],r['missing_categories'],r['probe_failures']); [print(x['category'],x['broker_symbol'],x['proxy_semantics'],[(a['timeframe'],a['bar_count'],a['first_bar_time'],a['last_bar_time'],a['cap_reached']) for a in x['history_availability']]) for x in map(json.loads,(p/'candidates.jsonl').read_text().splitlines())]"
```

Expected key output:

```text
CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED
available categories: EQUITY_RISK, SILVER, USD_DXY_PROXY, YIELD_PROXY
missing categories: none
failures: none
symbols: DXY_U6, UST10Y_U6, UST30Y_U6, XAGUSD, US500, US30
```

Run focused and complete verification:

```powershell
python -m unittest tests.test_cross_asset_availability tests.test_real_mt5_gateway tests.test_fake_mt5_gateway -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 23 focused tests and all 421 project tests end in `OK`, pip
prints `No broken requirements found.`, and compilation prints no traceback.

Only if a fresh real-terminal measurement is needed, log MT5 into the IC
Markets Standard demo account, keep the existing IC Markets `.env` block, and
choose a new immutable ID:

```powershell
python -m trading_app.services.mt5_cross_asset_probe --probe-id icmarkets-xauusd-cross-asset-availability-local-01 --max-bars 20000 --max-aliases-per-category 2
```

The command normally takes tens of seconds. It reads the symbol catalog and
native history arrays, then saves only counts/timestamps. It does not save OHLC
prices or place trades.

Common failures:

- `IPC initialize failed`: MT5 is closed, the Python/terminal architecture does
  not match, or the terminal path is not discoverable;
- `does not match configured broker`: MT5 is logged into Exness or another
  broker while `.env` says IC Markets;
- `already exists`: the immutable probe ID was already used; inspect it or use
  a genuinely new ID;
- `AVAILABLE` plus `cap_reached=True`: at least that many bars exist; it is not
  the oldest available timestamp;
- `CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED`: successful feasibility
  result, not model or trading approval.

## Inspect the locked cross-asset collection protocol (3 August 2026)

No MT5 login, API key, network call, or `.env` change is needed to inspect the
completed protocol.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
```

Hash-verify the canonical protocol:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.cross_asset_collection_protocols import load_cross_asset_collection_protocol; p=Path(r'data\research_protocols\xauusd\cross_asset_collection\icmarkets-xauusd-cross-asset-collection-v1-20260803-01'); x=load_cross_asset_collection_protocol(p); print('hash_verified',x['protocol_id']); print(x['protocol_sha256']); print(x['status'])"
```

Expected output includes:

```text
hash_verified icmarkets-xauusd-cross-asset-collection-v1-20260803-01
418b7dd912c85785142f0c4362875582dad550919eabe1d1d104ee5d70ab681a
LOCKED_RAW_COLLECTION_ONLY_ROLL_AUDIT_REQUIRED
```

Inspect the selected feeds, rules, and safety flags:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.cross_asset_collection_protocols import load_cross_asset_collection_protocol; x=load_cross_asset_collection_protocol(Path(r'data\research_protocols\xauusd\cross_asset_collection\icmarkets-xauusd-cross-asset-collection-v1-20260803-01')); print('required',[(r['category'],r['broker_symbol']) for r in x['sources']['required']]); print('auxiliary',[(r['category'],r['broker_symbol']) for r in x['sources']['auxiliary']]); print('chronology',x['chronology']); print('roll',x['futures_roll']); print('safety',{k:x[k] for k in ('source_price_values_opened','source_target_values_opened','source_outcome_tables_opened','ml_training_performed','pnl_calculated','mt5_connected','orders_enabled')})"
```

Run focused and complete verification:

```powershell
python -m unittest tests.test_cross_asset_collection_protocol tests.test_cross_asset_availability tests.test_real_mt5_gateway tests.test_fake_mt5_gateway -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 28 focused tests and all 426 project tests end in `OK`, pip
prints `No broken requirements found.`, and compilation prints no traceback.

The canonical ID is already used. Do not rerun it. To exercise the lock with
the same verified availability evidence, use a new local-only ID:

```powershell
python -m trading_app.services.lock_cross_asset_collection_protocol --protocol-id icmarkets-xauusd-cross-asset-collection-local-01
```

Expected output includes:

```text
status=LOCKED_RAW_COLLECTION_ONLY_ROLL_AUDIT_REQUIRED
required=DXY_U6,UST10Y_U6,XAGUSD,US500
auxiliary=UST30Y_U6,US30
native=M1 derive=M5,M15,H1
training=False pnl=False orders=False
```

Common failures:

- `already exists`: immutable protocol ID reuse was blocked;
- `file hash mismatch`: the bound availability evidence or protocol changed;
- `probe failures`: the source availability artifact is not clean enough to
  lock;
- `missing a locked symbol`: the exact required/auxiliary catalog evidence is
  absent;
- `content hash mismatch`: a protected rule was edited after locking;
- `ROLL_AUDIT_REQUIRED` is expected and means raw collection can be built, but
  feature joining and model training are still forbidden.

## Collect locked cross-asset M1 context in resumable batches (3 August 2026)

Open the repository root in VS Code, select `venv\Scripts\python.exe` as the
interpreter, and open a PowerShell terminal. MT5 must be open and logged into
the IC Markets **Standard demo** account for `collect`; `status` needs no MT5.

Activate and verify the local environment:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "from trading_app.config import load_settings; s=load_settings(); print(s.broker_name, s.broker_symbol, s.account_type, s.broker_pricing_type.value, s.mt5_history_offset_mode.value)"
```

Expected configuration output:

```text
ICMarkets XAUUSD demo STANDARD ICMARKETS_US_DST
```

Run exactly one first smoke batch. Six means one seven-day request for each
locked symbol, not six days and not six trades:

```powershell
python -m trading_app.services.mt5_cross_asset_m1 collect --collection-id icmarkets-xauusd-cross-asset-m1-development-01 --max-new-chunks 6
```

Expected output shape:

```text
cross-asset chunk symbol=DXY_U6 id=20240910-20240917-m1 status=... bars=... quality=... error=...
...
cross-asset collection id=icmarkets-xauusd-cross-asset-m1-development-01 saved=.../564 remaining=... bars=... complete=False
features=False targets=False outcomes=False training=False pnl=False orders=False
report=data\raw\mt5\xauusd\cross_asset_context\icmarkets-xauusd-cross-asset-m1-development-01\collection_report.json
```

`WRITTEN` means that symbol/date chunk was downloaded, compressed, hashed, and
saved. `UNAVAILABLE` means MT5 returned no M1 history for that exact dated
contract and date range. `FAILED` means validation, terminal, or malformed-data
failure. `complete=False` is expected after the first six requests.

Verify saved chunks without connecting to MT5:

```powershell
python -m trading_app.services.mt5_cross_asset_m1 status --collection-id icmarkets-xauusd-cross-asset-m1-development-01
```

Run implementation tests:

```powershell
python -m unittest tests.test_cross_asset_m1 tests.test_cross_asset_collection_protocol tests.test_cross_asset_availability tests.test_real_mt5_gateway tests.test_fake_mt5_gateway -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 34 focused tests and all 432 tests end with `OK`, pip prints
`No broken requirements found.`, and compilation prints nothing. Those are
engineering checks; the real six-request output establishes broker coverage.

After that result is reviewed, the same immutable ID can resume with a larger
bounded batch:

```powershell
python -m trading_app.services.mt5_cross_asset_m1 collect --collection-id icmarkets-xauusd-cross-asset-m1-development-01 --max-new-chunks 60
```

Do not run the unlimited form yet. `--max-new-chunks 0` requests all remaining
work and may be lengthy and large.

Common failures:

- `cross-asset protocol is locked to ICMarkets STANDARD pricing`: `.env` is not
  using the Standard account contract;
- `does not match configured broker`: the MT5 terminal and `.env` identify
  different brokers;
- `futures symbol lacks broker start/expiration metadata`: the terminal does
  not expose enough contract information for that futures alias;
- `MT5 returned no M1 bars`: that exact contract/date range is unavailable;
- `chunk hash mismatch`: a saved gzip file changed and resumption stopped;
- `collection_id already exists with a different ... request`: an existing ID
  cannot be reused for changed settings or protocol;
- `IPC initialize failed`: MT5 is closed, undiscoverable, or incompatible with
  the active Python process.

## Inventory historical cross-asset futures contracts (6 August 2026)

The existing smoke artifact has `0/564` chunks. Do not run the large collector
again yet. First identify whether IC Markets exposes dated DXY and Treasury
contracts that could cover the requested development window.

Open MT5 and log into the IC Markets **Standard demo** account. In the VS Code
PowerShell terminal run:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "from trading_app.config import load_settings; s=load_settings(); print(s.broker_name, s.broker_symbol, s.account_type, s.broker_pricing_type.value, s.mt5_history_offset_mode.value)"
python -m trading_app.services.mt5_cross_asset_contract_inventory --inventory-id icmarkets-xauusd-contract-inventory-20260806-01
```

Expected configuration line:

```text
ICMarkets XAUUSD demo STANDARD ICMARKETS_US_DST
```

The inventory command reads symbol names and contract metadata only. It should
finish in seconds and print one of these statuses:

- `CONTRACT_CHAIN_METADATA_READY_FOR_HISTORY_PROBE`: contract dates appear to
  cover the window; bar history must still be probed;
- `HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED`: one or more futures roots do not
  have a complete historical date chain in the MT5 catalog;
- `LOCKED_CONTEXT_SYMBOLS_MISSING`: an exact locked context alias is absent.

Expected output shape:

```text
contract inventory status=... candidates=... ready=...
  root=DXY status=... aliases=... overlapping=...
  root=UST10Y status=... aliases=... overlapping=...
  root=UST30Y status=... aliases=... overlapping=...
missing_locked=...
prices=False targets=False outcomes=False training=False pnl=False orders=False
wrote cross-asset contract inventory data\research\xauusd\cross_asset_contract_inventory\icmarkets-xauusd-contract-inventory-20260806-01
```

Inspect the immutable result without MT5:

```powershell
python -c "import json,pathlib; p=pathlib.Path(r'data\research\xauusd\cross_asset_contract_inventory\icmarkets-xauusd-contract-inventory-20260806-01'); r=json.loads((p/'report.json').read_text()); print(r['status']); print(r['missing_locked_symbols']); [print(x) for x in r['families']]; print('history',r['actual_bar_history_verified'],'continuous',r['continuous_price_series_built'],'training',r['ml_training_performed'],'orders',r['orders_enabled'])"
```

Run verification:

```powershell
python -m unittest tests.test_cross_asset_contract_inventory tests.test_cross_asset_m1 tests.test_cross_asset_collection_protocol tests.test_cross_asset_availability tests.test_real_mt5_gateway tests.test_fake_mt5_gateway -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 38 focused tests and all 436 tests end with `OK`, pip prints
`No broken requirements found.`, and compilation prints nothing.

Common failures:

- `IPC initialize failed`: MT5 is closed or its executable cannot be found;
- `does not match configured broker`: the terminal login and `.env` disagree;
- `already exists`: immutable inventory IDs cannot be reused; inspect the
  existing result or use a genuinely new ID;
- `HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED` is a valid research result, not a
  software crash;
- `ready=True` does not prove bars exist and does not approve model training.

## Inspect the locked hybrid context protocol (6 August 2026)

The real inventory found no usable historical DXY/Treasury futures chain. Do
not run the old six-symbol, 564-chunk collector. The replacement protocol uses
existing point-in-time FRED daily context plus native IC Markets M1 history for
XAGUSD, US500, and US30.

The canonical protocol is already created. Inspect it without MT5 or network
access:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "from pathlib import Path; from trading_app.data_storage.cross_asset_hybrid_protocols import load_hybrid_context_protocol; p=Path(r'data\research_protocols\xauusd\cross_asset_hybrid\icmarkets-xauusd-hybrid-context-v1-20260806-01'); x=load_hybrid_context_protocol(p); print(x['status']); print(x['protocol_sha256']); print([(r['provider'],r['series_or_symbol']) for r in x['sources']['required']]); print(x['superseded_futures_route']['decision']); print(x['ml_training_performed'],x['orders_enabled'])"
```

Expected important output:

```text
LOCKED_HYBRID_COLLECTION_ONLY_QUALITY_AUDIT_REQUIRED
f929a544ee9d9d739f7dec0b8feaf18345929b1363833c6223159f5123bfaca5
[('FRED', 'DTWEXBGS'), ('FRED', 'DGS10'), ('MT5', 'XAGUSD'), ('MT5', 'US500')]
REJECT_ICMARKETS_FUTURES_HISTORY_ROUTE
False False
```

Run verification:

```powershell
python -m unittest tests.test_cross_asset_hybrid_protocol tests.test_cross_asset_contract_inventory tests.test_cross_asset_m1 tests.test_cross_asset_collection_protocol tests.test_cross_asset_availability tests.test_real_mt5_gateway tests.test_fake_mt5_gateway -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 41 focused tests and all 439 tests end with `OK`, pip prints
`No broken requirements found.`, and compilation prints nothing. `git status`
may show the existing research work; it should never show `.env` or generated
`data/` artifacts.

Common failures:

- `protocol artifact hash mismatch`: one of the immutable protocol files was
  changed after creation;
- `inventory evidence hash mismatch`: the real broker inventory no longer
  matches the evidence locked into the protocol;
- `FRED manifest ... mismatch`: the vintage artifact changed or is incomplete;
- `protocol directory does not exist`: the canonical generated artifact is
  absent from this clone and must be recreated from the same verified evidence;
- `HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED` is the accepted source decision,
  not a Python failure and not a failed trading model.

There is no new MT5 collection command for the operator in this implementation.
MT5 may remain open, but the next code change will introduce the restricted
XAGUSD/US500/US30 collector and its quality audit.

## Collect and audit hybrid MT5 context (6 August 2026)

The restricted collector is implemented. It can request only XAGUSD, US500,
and US30 from the locked hybrid protocol. The canonical collection already has
the first three real chunks, so do not use a new collection ID.

Confirm the active local settings without printing credentials:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "from trading_app.config import load_settings; s=load_settings(); print(s.broker_name, s.broker_symbol, s.account_type, s.broker_pricing_type.value, s.mt5_history_offset_mode.value)"
```

Expected:

```text
ICMarkets XAUUSD demo STANDARD ICMARKETS_US_DST
```

With MT5 open and logged into the IC Markets Standard demo account, collect all
remaining historical chunks and then print status:

```powershell
python -m trading_app.services.mt5_hybrid_context_m1 collect --collection-id icmarkets-xauusd-hybrid-m1-development-01 --max-new-chunks 0
python -m trading_app.services.mt5_hybrid_context_m1 status --collection-id icmarkets-xauusd-hybrid-m1-development-01
```

`--max-new-chunks 0` means all remaining chunks, not zero chunks. The command
is resumable: if interrupted, run the identical command again. Existing files
are hash-verified and skipped. This downloads historical bars; it does not wait
for live minutes and is not an order or demo-trading command.

Success for the completed collection is:

```text
cross-asset collection id=icmarkets-xauusd-hybrid-m1-development-01 saved=282/282 remaining=0 ... complete=True
features=False targets=False outcomes=False training=False pnl=False orders=False
```

Do not run the full audit until the status line says `saved=282/282`. Once that
is confirmed, the full immutable audit command will be:

```powershell
python -m trading_app.services.hybrid_context_quality_audit --collection "data\raw\mt5\xauusd\cross_asset_context\icmarkets-xauusd-hybrid-m1-development-01" --audit-id icmarkets-xauusd-hybrid-quality-full-20260806-01
```

The existing smoke audit ID must not be reused. Immutable IDs describe the
exact input state at creation time.

Run tests and local checks:

```powershell
python -m unittest tests.test_hybrid_context_collection_quality tests.test_cross_asset_hybrid_protocol tests.test_cross_asset_contract_inventory tests.test_cross_asset_m1 tests.test_cross_asset_collection_protocol tests.test_cross_asset_availability tests.test_real_mt5_gateway tests.test_fake_mt5_gateway -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 44 focused tests and all 442 tests end with `OK`, pip prints
`No broken requirements found.`, and compilation prints nothing.

Common failures:

- `hybrid protocol MT5 source set changed`: the protocol no longer contains
  exactly XAGUSD, US500, and US30 in the frozen roles;
- `cross-asset protocol is locked to ICMarkets STANDARD pricing`: add
  `TRADE_AI_BROKER_PRICING_TYPE=STANDARD` to local `.env` and use the Standard
  demo login;
- `IPC initialize failed`: MT5 is closed or cannot be discovered;
- `does not match configured broker`: `.env` and the active terminal login
  disagree;
- `MT5 returned no M1 bars`: that exact source/date request is unavailable;
- `hash mismatch`: a saved raw or derived file changed, so processing stopped;
- `PARTIAL_COLLECTION_QUALITY_NOT_DECIDABLE`: collection is valid so far but
  incomplete; it is not permission to train and not a rejected model;
- `already exists`: an immutable audit ID was already used; inspect it rather
  than overwriting it.

## Inspect the completed hybrid MT5 and FRED gates (7 August 2026)

The collection and both audits already exist. Do not rerun their immutable IDs.
Inspect the completed MT5 collection offline:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.mt5_hybrid_context_m1 status --collection-id icmarkets-xauusd-hybrid-m1-development-01
```

Expected:

```text
saved=282/282 remaining=0 bars=1905212 complete=True
features=False targets=False outcomes=False training=False pnl=False orders=False
```

Inspect the FRED as-of report without rerunning it:

```powershell
python -c "from pathlib import Path; from trading_app.data_storage.hybrid_fred_asof import load_hybrid_fred_asof_audit; r=load_hybrid_fred_asof_audit(Path(r'data\research\xauusd\hybrid_fred_asof\icmarkets-xauusd-hybrid-fred-asof-20260807-01')); print(r['status']); print(r['result']['checkpoint_count']); print(r['result']['all_required_strict_coverage_fraction']); print(r['result']['all_required_fresh_coverage_fraction']); print({k:(v['fresh_coverage_fraction'],v['maximum_age_days'],v['stale_count']) for k,v in r['result']['per_series'].items()}); print(r['ml_training_performed'],r['orders_enabled'])"
```

Expected important values:

```text
FRED_ASOF_QUALITY_GATE_FAILED_STOP_BEFORE_FEATURE_JOIN
562
1.0
0.6476868327402135
False False
```

The failure is specific to DTWEXBGS freshness: 198 checkpoints are older than
the frozen eight-day limit and its maximum age is eleven days. DGS10, DGS2, and
DFII10 each have 100% fresh coverage and maximum age seven days.

Run verification:

```powershell
python -m unittest tests.test_hybrid_fred_asof_audit tests.test_hybrid_context_collection_quality tests.test_cross_asset_hybrid_protocol tests.test_macro_asof_audit tests.test_fred_vintage_data tests.test_macro_data -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 17 focused tests and all 445 tests end with `OK`, pip prints
`No broken requirements found.`, and compilation prints nothing.

Common failures:

- `full MT5 hybrid quality gate has not passed`: the command was pointed at a
  partial or failed MT5 audit;
- `FRED snapshot manifest hash differs from locked protocol`: the macro source
  changed and cannot be silently substituted;
- `reconstructed common trading-day count changed`: raw MT5/XAUUSD evidence no
  longer matches the full quality artifact;
- `already exists`: the audit ID is immutable and must be inspected, not reused;
- `FRED_ASOF_QUALITY_GATE_FAILED...` is the real frozen source-quality result,
  not a Python error and not a trained-model result.

There is no new operator collection command now. The next code change will lock
a separate v2 source protocol with explicit weekly DTWEXBGS semantics while
preserving the failed v1 result.

## Inspect hybrid source protocol v2 (7 August 2026)

The canonical v2 source protocol is already locked. Inspect it offline:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "from pathlib import Path; from trading_app.data_storage.hybrid_source_protocols_v2 import load_hybrid_source_protocol_v2; p=Path(r'data\research_protocols\xauusd\hybrid_source_v2\icmarkets-xauusd-hybrid-source-v2-20260807-01'); x=load_hybrid_source_protocol_v2(p); print(x['status']); print(x['protocol_sha256']); print([(r['provider'],r['series_or_symbol']) for r in x['sources']['required']]); print(x['dtwexbgs_contract']); print(x['source_quality_decision']); print(x['feature_values_built'],x['ml_training_performed'],x['orders_enabled'])"
```

Expected important output:

```text
LOCKED_V2_SOURCE_QUALITY_PASSED_FEATURE_BUILD_ONLY
7ce2514c8b45f31cb141c93f2ec946cbd840d8b2072e0dc80722c26500c5fbeb
[('ICMARKETS_MT5', 'XAGUSD'), ('ICMARKETS_MT5', 'US500'), ('FRED_ALFRED', 'DGS10')]
False False False
```

The DTWEXBGS contract should show:

```text
maximum_eligible_age_days: 8
when_older_than_limit: SET_VALUE_MISSING_AND_STALE_FLAG_TRUE
forward_fill_stale_value_allowed: False
same_minute_trigger_allowed: False
```

Do not rerun the lock command with the same ID. The generated protocol is
immutable and already verified.

Run tests and checks:

```powershell
python -m unittest tests.test_hybrid_source_protocol_v2 tests.test_hybrid_fred_asof_audit tests.test_hybrid_context_collection_quality tests.test_cross_asset_hybrid_protocol tests.test_macro_asof_audit tests.test_fred_vintage_data tests.test_macro_data -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 20 focused tests and all 448 tests end with `OK`, pip prints
`No broken requirements found.`, and compilation prints nothing.

Common failures:

- `v2 requires the preserved v1 FRED failure`: the wrong FRED evidence was
  supplied or v1 was altered;
- `DGS10 must pass frozen freshness before v2`: the required daily yield source
  is not safe enough for this contract;
- `DTWEXBGS eight-day eligibility limit changed`: code or artifact attempted a
  post-result threshold relaxation;
- `stale DTWEXBGS forward filling is forbidden`: a stale weekly value was
  incorrectly treated as current;
- `file hash mismatch` or `content hash mismatch`: the immutable protocol was
  modified;
- `already exists`: inspect the canonical ID instead of overwriting it.

No MT5 terminal or network connection is required to inspect/test v2. The next
implementation will add the v2 feature builder and quality audit; there is no
new operator data-collection command yet.

## Inspect the completed paired v2 hybrid features (7 August 2026)

The canonical dataset is already built. Do not rerun the build command with
the same immutable ID. Activate the project and inspect it offline:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "import json; from pathlib import Path; from trading_app.data_storage.hybrid_features import load_paired_hybrid_feature_dataset; p=Path(r'data\features\xauusd\hybrid_context\icmarkets-xauusd-hybrid-features-v2-20260807-01'); m=load_paired_hybrid_feature_dataset(p); q=json.loads((p/'quality_report.json').read_text()); print(m['status'], m['row_count'], m['trading_date_count']); print(len(m['control_feature_names']), len(m['hybrid_context_feature_names']), m['treatment_feature_count']); print({k:v for k,v in q['build_counts'].items() if k in ('market_fresh:XAGUSD:M5','market_fresh:US500:M5','market_fresh:US30:M5','macro_fresh:DGS10','macro_fresh:DTWEXBGS','macro_stale:DTWEXBGS')}); print(m['source_outcome_tables_opened'],m['test_opened'],m['holdout_opened'],m['ml_training_performed'],m['pnl_calculated'],m['orders_enabled'])"
```

Expected important output:

```text
PAIRED_FEATURE_QUALITY_PASSED_ABLATION_LOCK_ALLOWED 636670 562
51 98 149
False False False False False False
```

The count mapping should include `macro_fresh:DTWEXBGS=485428` and
`macro_stale:DTWEXBGS=151242`. Stale values are deliberately null; they were
not forward-filled.

Run focused and full verification:

```powershell
python -m unittest tests.test_hybrid_feature_dataset tests.test_hybrid_source_protocol_v2 tests.test_hybrid_fred_asof_audit -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 12 focused tests and all 454 tests end with `OK`, pip prints
`No broken requirements found.`, and compilation prints nothing.

The already completed build command, recorded for reproducibility, was:

```powershell
python -m trading_app.services.hybrid_feature_dataset --protocol "data\research_protocols\xauusd\hybrid_source_v2\icmarkets-xauusd-hybrid-source-v2-20260807-01" --base-features "data\features\xauusd\m1_checkpoint_features\icmarkets-xauusd-m1-features-two-year-01" --context-quality "data\research\xauusd\hybrid_context_quality\icmarkets-xauusd-hybrid-quality-full-20260806-01" --fred-asof-audit "data\research\xauusd\hybrid_fred_asof\icmarkets-xauusd-hybrid-fred-asof-20260807-01" --macro-snapshot "data\raw\macro\fred_vintages\fred-xauusd-vintages-20260703-01" --dataset-id icmarkets-xauusd-hybrid-features-v2-20260807-01
```

Do not run that exact command now because immutable output already exists. A
new ID is appropriate only after an intentionally new locked source/protocol,
not merely to overwrite results.

Common failures:

- `already exists`: the immutable dataset is already complete; inspect it;
- `hash mismatch`: a locked source artifact changed, so the join stops;
- `context bars are not strictly chronological`: source rows overlap or are
  out of order;
- `selected an incomplete future market bar`: the no-future-bar guard fired;
- `FRED audit and macro snapshot ... mismatch`: the wrong FRED snapshot was
  supplied;
- `feature source unexpectedly performed ML training`: an unsafe source was
  supplied;
- `Access is denied`: Windows ACLs block generated data; run from the same
  user-owned VS Code terminal or correct that folder's permissions.

MT5 may be closed. No `.env` changes are needed for these offline commands.
The next code change is to lock the paired ablation evaluation protocol; it is
not yet a training command.

## Inspect the locked paired hybrid ablation protocol (7 August 2026)

The canonical protocol is already locked. Do not rerun the lock command with
the same immutable ID. Inspect it offline:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "from pathlib import Path; from trading_app.data_storage.hybrid_ablation_protocols import load_hybrid_ablation_protocol; p=Path(r'data\research_protocols\xauusd\hybrid_ablation\icmarkets-xauusd-hybrid-ablation-v1-20260807-01'); x=load_hybrid_ablation_protocol(p); a=x['experiment_arms']; print(x['status']); print(x['protocol_sha256']); print(x['feature_source']['row_count'],x['feature_source']['trading_date_count']); print(len(a['control']['features']),len(a['treatment']['features']),len(x['chronology']['folds'])); print(x['target_contract']['sides'],x['target_contract']['horizons_minutes']); print(x['gates']['branch_pass']); print(x['feature_rows_opened_during_lock'],x['development_targets_opened'],x['development_outcomes_opened'],x['test_opened'],x['holdout_opened'],x['ml_training_performed'],x['pnl_calculated'],x['orders_enabled'])"
```

Expected important output:

```text
LOCKED_BEFORE_PAIRED_HYBRID_ABLATION
39e0384953ed79755789ab6279af1ce080a4b8c30f8caa9b9a3a6b9feaca42f1
636670 562
50 148 5
['LONG', 'SHORT'] [15, 60, 240]
AT_LEAST_ONE_LONG_AND_ONE_SHORT_SIDE_HORIZON_PACKAGE_PASS
False False False False False False False False
```

Run focused and full verification:

```powershell
python -m unittest tests.test_hybrid_ablation_protocol tests.test_hybrid_feature_dataset tests.test_hybrid_source_protocol_v2 -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 15 focused tests and all 460 tests finish with `OK`, pip prints
`No broken requirements found.`, and compilation prints nothing.

For reproducibility, the already completed lock command was:

```powershell
python -m trading_app.services.lock_hybrid_ablation_protocol --features "data\features\xauusd\hybrid_context\icmarkets-xauusd-hybrid-features-v2-20260807-01" --protocol-id icmarkets-xauusd-hybrid-ablation-v1-20260807-01
```

Do not run that exact command now. `already exists` means the immutable
protocol is present and should be inspected, not overwritten.

Other common failures:

- `feature quality did not authorize protocol lock`: the wrong or incomplete
  feature artifact was supplied;
- `identical checkpoints`: the source no longer proves fair pairing;
- `hash mismatch`: a source or protocol file changed;
- `50/148 design`: the control/context feature schema changed;
- `ICMarkets Standard ... commission must be zero`: a Raw-account cost was
  incorrectly applied to this Standard-account lineage;
- `unsafe ... flag`: an input opened outcomes, trained, calculated P&L, or
  enabled orders before the lock.

MT5 and network access are not required. There is no `.env` change or operator
data-collection command in this step. The next implementation will build and
audit the shared M1 screening targets; it will still not train a model.

## Inspect the completed paired M1 screening targets (7 August 2026)

The canonical target artifact is already built. Do not rerun the build with
the same immutable ID. In the VS Code PowerShell terminal run:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "import json; from pathlib import Path; from trading_app.data_storage.hybrid_ablation_targets import load_hybrid_ablation_target_dataset; p=Path(r'data\features\xauusd\hybrid_ablation_targets\icmarkets-xauusd-hybrid-ablation-targets-v1-20260807-01'); m=load_hybrid_ablation_target_dataset(p); q=json.loads((p/'quality_report.json').read_text()); print(m['status'],m['row_count'],m['trading_date_count']); print(q['horizon_quality']); print(q['eligible_side_horizon_packages']); print(q['branch_has_pretraining_support']); print(m['test_opened'],m['holdout_opened'],m['prospective_outcomes_opened'],m['ml_training_performed'],m['pnl_calculated'],m['orders_enabled'])"
```

Expected important output:

```text
PAIRED_M1_TARGET_QUALITY_PASSED_MODEL_FIT_ALLOWED 104121 464
{'LONG': [15, 60, 240], 'SHORT': [15, 60, 240]}
True
False False False False False False
```

The horizon mapping should report 102,703, 98,457, and 81,589 complete paths
for 15, 60, and 240 minutes respectively.

Run focused and full verification:

```powershell
python -m unittest tests.test_hybrid_ablation_target_dataset tests.test_hybrid_ablation_protocol tests.test_hybrid_feature_dataset -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 16 focused tests and all 464 project tests finish with `OK`, pip
prints `No broken requirements found.`, and compilation prints nothing.

The already completed build command, recorded only for reproducibility, was:

```powershell
python -m trading_app.services.hybrid_ablation_target_dataset --protocol "data\research_protocols\xauusd\hybrid_ablation\icmarkets-xauusd-hybrid-ablation-v1-20260807-01" --features "data\features\xauusd\hybrid_context\icmarkets-xauusd-hybrid-features-v2-20260807-01" --m1-source "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-m1-two-year-01" --dataset-id icmarkets-xauusd-hybrid-ablation-targets-v1-20260807-01
```

Do not run that exact build now. `already exists` means the immutable result is
present and should be inspected. Other common failures:

- `feature dataset differs from the locked protocol`: the wrong paired feature
  directory was supplied;
- `M1 target source ... is not the locked IC Markets source`: broker, symbol,
  account, timeframe, or DST normalization differs;
- `bars file hash mismatch`: a saved M1 chunk changed;
- `M1 source rows are not strictly chronological`: chunks overlap, duplicate,
  or run backwards;
- `quality ... FAILED_STOP_BEFORE_MODEL_FIT`: at least one required
  side/horizon target lacks the frozen fold/class support;
- `Access is denied`: Windows permissions block generated artifacts; use the
  same user-owned VS Code terminal that created them or repair that folder ACL.

MT5 can be closed and `.env` needs no change. This step is offline and trains
nothing. The next code implementation is the locked paired control-versus-
treatment model runner.

## Inspect the completed paired hybrid model ablation (7 August 2026)

The canonical development comparison is complete. Do not rerun the training
command with the same immutable research ID. Inspect it offline in VS Code
PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "from pathlib import Path; from trading_app.data_storage.hybrid_ablation_model_artifacts import load_hybrid_ablation_model_artifact; p=Path(r'data\models\xauusd\hybrid_ablation\icmarkets-xauusd-hybrid-ablation-model-v1-20260807-01'); m,r=load_hybrid_ablation_model_artifact(p); print(r['status']); print(r['branch_summary']); print({k:(v['package_summary']['status'],v['package_summary']['passed_fold_count'],v['package_summary']['final_two_folds_passed']) for k,v in r['groups'].items()}); print(m['test_opened'],m['holdout_opened'],m['prospective_outcomes_opened'],m['model_selected'],m['pnl_calculated'],m['shadow_mode_activated'],m['orders_enabled'])"
```

Expected important output:

```text
HYBRID_CONTEXT_ABLATION_REJECTED_ON_DEVELOPMENT
{'passed_long_packages': [], 'passed_short_packages': [], 'status': 'REJECT'}
False False False False False False False
```

Every group should print `REJECT`, zero passed folds, and `False` for the final
two-fold requirement.

Run focused and full verification:

```powershell
python -m unittest tests.test_hybrid_ablation_model_research tests.test_hybrid_ablation_target_dataset tests.test_calibrated_path_forecast -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 13 focused tests and all 470 project tests finish with `OK`, pip
prints `No broken requirements found.`, and compilation prints nothing.

The completed resumable training command, recorded for reproducibility, was:

```powershell
python -m trading_app.services.hybrid_ablation_model_research --protocol "data\research_protocols\xauusd\hybrid_ablation\icmarkets-xauusd-hybrid-ablation-v1-20260807-01" --features "data\features\xauusd\hybrid_context\icmarkets-xauusd-hybrid-features-v2-20260807-01" --targets "data\features\xauusd\hybrid_ablation_targets\icmarkets-xauusd-hybrid-ablation-targets-v1-20260807-01" --research-id icmarkets-xauusd-hybrid-ablation-model-v1-20260807-01
```

The first invocation reached its shell time limit after 195/300 work units.
The second identical invocation verified and resumed those units, completed the
remaining 105, and wrote the final artifact. That command should not be run
again now because the immutable result already exists.

Common failures:

- `already exists`: the final comparison is complete; inspect it rather than
  overwriting it;
- `work unit was modified`: a resumable checkpoint hash failed, so results are
  not trusted;
- `work-unit binding changed`: the protocol/features/targets differ from the
  run that created the checkpoint;
- `target quality does not authorize model fitting`: the wrong or failed
  target artifact was supplied;
- `feature manifest changed` or `target feature binding changed`: an immutable
  source no longer matches the locked experiment;
- `timestamp ... not chronological` or `checkpoint ... missing`: the paired
  control/treatment row invariant failed;
- `REJECT` is the valid research result, not a Python/setup error.

MT5 can be closed. No `.env` variable, broker login, FRED key, network call, or
paid API is needed. The next implementation is an immutable closeout of this
failed hybrid hypothesis, not another retuning run.

## Inspect the end-to-end decision research reset (9 August 2026)

The reset artifact is complete. Do not rerun the lock command with the same
immutable protocol ID. In VS Code PowerShell, inspect it with:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "from pathlib import Path; from trading_app.data_storage.end_to_end_decision_protocols import load_end_to_end_decision_protocol; p=Path(r'data\research_protocols\xauusd\end_to_end_decision\icmarkets-xauusd-end-to-end-reset-v1-20260809-01'); x=load_end_to_end_decision_protocol(p); print(x['status']); print(x['protocol_sha256']); print(x['decision_clock']); print(x['decision_problem']); print(x['implementation_boundary']); print(x['ml_training_performed'],x['test_opened'],x['holdout_opened'],x['pnl_calculated'],x['shadow_mode_activated'],x['orders_enabled'])"
```

Expected important output:

```text
LOCKED_RESET_BEFORE_DECISION_EPISODE_DATASET
79f38a93428eec49d38cc99106cf73788353e51033ee3742f1c04101e9ab777c
...
False False False False False False
```

The completed lock command, recorded for reproducibility but not to be rerun
with the same ID, was:

```powershell
python -m trading_app.services.lock_end_to_end_decision_protocol --rejected-artifact "data\models\xauusd\hybrid_ablation\icmarkets-xauusd-hybrid-ablation-model-v1-20260807-01" --blueprint "docs\trading_system_blueprint.tex" --protocol-id icmarkets-xauusd-end-to-end-reset-v1-20260809-01
```

Run the focused and complete verification suites:

```powershell
python -m unittest tests.test_end_to_end_decision_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Focused success means five tests finish with `OK`. Full-suite success is all
475 project tests ending with `OK`; `pip check` must print
`No broken requirements found.`, and successful compilation prints nothing.

Common failures:

- `Permission denied` under `data`: Windows ACLs on generated artifacts blocked
  this process; run from the same VS Code/user context that created the data;
- `already exists`: the immutable reset is already complete and must be
  inspected rather than overwritten;
- `hybrid result is not ... rejected`: the wrong prior artifact was supplied;
- `file hash mismatch` or `content hash mismatch`: an immutable source or reset
  was changed and must not be trusted;
- `unsafe rejected hybrid artifact flag`: later evidence or a trading capability
  was unexpectedly open, so the reset correctly stopped.

No `.env` setting, MT5 login, FRED request, network connection, paid API, model
training, or order operation is needed for this command. The next command to be
implemented later will build the decision-episode dataset contract; there is no
operator data-collection or training command to run for that step yet.

## Inspect the locked decision-episode dataset contract (10 August 2026)

The contract is complete. Do not rerun its lock command with the same immutable
ID. Inspect it in VS Code PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "from pathlib import Path; from trading_app.data_storage.decision_episode_contracts import load_decision_episode_contract; p=Path(r'data\research_protocols\xauusd\decision_episode_contract\icmarkets-xauusd-decision-episode-contract-v1-20260810-01'); c=load_decision_episode_contract(p); print(c['status']); print(c['contract_sha256']); print(c['broker_contract']); print(c['flat_decision_rows']['checkpoint'], c['open_position_supervision_rows']['checkpoint']); print(c['executable_price_rules']); print(c['implementation_boundary']); print(c['source_market_rows_opened'],c['target_values_opened'],c['ml_training_performed'],c['test_opened'],c['holdout_opened'],c['pnl_calculated'],c['orders_enabled'])"
```

Expected important output:

```text
DECISION_EPISODE_CONTRACT_LOCKED_NO_ROWS_OPENED
b42103878858ead23a3e96137d42cea4294d39bd3988c36d33b6a109406385ed
EACH_COMPLETED_UTC_ALIGNED_M5_BAR EACH_COMPLETED_M1_AFTER_COUNTERFACTUAL_FILL
...
False False False False False False False
```

Run focused and complete verification:

```powershell
python -m unittest tests.test_decision_episode_contract tests.test_end_to_end_decision_protocol -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git status --short
```

Success means 11 focused tests and all 481 project tests finish with `OK`, pip
prints `No broken requirements found.`, and compilation prints nothing.

The completed lock command, recorded for reproducibility but not to be rerun
with the same ID, was:

```powershell
python -m trading_app.services.lock_decision_episode_contract --reset-protocol "data\research_protocols\xauusd\end_to_end_decision\icmarkets-xauusd-end-to-end-reset-v1-20260809-01" --contract-id icmarkets-xauusd-decision-episode-contract-v1-20260810-01
```

Common failures:

- `already exists`: the immutable contract is already complete; inspect it;
- `Permission denied` under `data`: run from the same Windows/VS Code user that
  created the generated artifacts;
- `reset does not authorize`: the wrong reset artifact was supplied;
- `file hash mismatch`, `manifest hash mismatch`, or `content hash mismatch`:
  an immutable artifact changed and must not be trusted;
- `IC Markets Standard commission must be zero`: a Raw/legacy commission
  assumption was mixed into the Standard contract;
- `executable price side changed`: LONG/SHORT bid/ask accounting became unsafe.

No `.env` edit, MT5 terminal, broker login, FRED call, network connection, paid
API, model training, or order operation is required. The source-capacity audit
command does not exist yet; it is the next implementation task.

## Inspect the completed decision-episode source-capacity audit (10 August 2026)

Open the repository root in VS Code, select
`venv\Scripts\python.exe` as the interpreter, and run:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -c "import json, pathlib; p=pathlib.Path(r'data\research\xauusd\decision_episode_capacity\icmarkets-xauusd-decision-episode-capacity-v1-20260810-02'); r=json.loads((p/'report.json').read_text()); c=r['capacity']; print(r['status']); print(c['m1_timestamp_count'], c['eligible_m5_checkpoint_count'], c['hourly_episode_seed_count'], c['completed_month_count'], c['walk_forward_fold_count']); print(c['tick_covered_m5_checkpoint_count'], c['tick_coverage_pct']); print({h:v['completion_pct'] for h,v in c['horizon_capacity'].items()}); print(c['gate_checks']); print(r['source_price_values_parsed'], r['target_values_opened'], r['ml_training_performed'], r['test_opened'], r['holdout_opened'], r['pnl_calculated'], r['orders_enabled'])"
```

Expected key output is status
`CAPACITY_PASSED_SOURCE_READY_FOR_DEVELOPMENT_BUILD_PROTOCOL`, counts
`999527 197006 15946 33 20`, tick coverage `16959 8.608367`, every gate
`True`, and all final safety flags `False`.

Run focused and complete verification:

```powershell
python -m unittest tests.test_decision_episode_capacity_audit tests.test_decision_episode_contract -v
python -m unittest discover -s tests -v
python -m pip check
python -m compileall -q src tests
git diff --check
git status --short
```

Success means 11 focused tests and all 486 project tests finish with `OK`, pip
prints `No broken requirements found.`, and compilation plus `git diff --check`
print no errors. `git status --short` is informational and will list the current
uncommitted research branch files.

The completed real audit command is recorded for reproducibility. Do not rerun
it with the same immutable ID:

```powershell
python -m trading_app.services.decision_episode_capacity_audit --contract "data\research_protocols\xauusd\decision_episode_contract\icmarkets-xauusd-decision-episode-contract-v1-20260810-01" --m1 "data\raw\mt5\xauusd\bar_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-m1-full-01" --ticks "data\raw\mt5\xauusd\tick_history\icmarkets-icmarkets-demo-xauusd\icmarkets-xauusd-standard-ticks-20260406-20260702-01" --audit-id icmarkets-xauusd-decision-episode-capacity-v1-20260810-02
```

Common failures:

- `already exists`: the immutable audit already exists; inspect it instead;
- `Permission denied`: the generated dataset ACL belongs to another Windows
  process/context; use the same VS Code user that created the data;
- `content hash mismatch` or `data hash mismatch`: a source/request changed and
  the audit correctly refuses it;
- `does not match contract`: the wrong broker, pricing type, symbol, account,
  timeframe, or timestamp-normalization dataset was supplied;
- `no eligible M5 checkpoints`: the source lacks the uninterrupted 20-minute
  history required at decision time.

No `.env` edit, MT5 login, network request, paid API, training, or trading
command is needed now. The next command does not exist yet; it will lock the
development-build protocol.

## Graph-first plan-refinement status (12 August 2026)

No operator command was added by this documentation-only refinement. Do not
rerun a collection, capacity audit, dataset builder, or training command because
of this plan update. No MT5 terminal or `.env` change is required.

The next command is not implemented yet. It will lock the decision-episode
development-build protocol containing the causal pivot, support/resistance,
repeated-touch, channel, breakout/retest, compact-indicator, multi-timeframe,
fidelity, chronology, ablation, and quality definitions. That lock will still
perform no training.

The only useful verification now is documentation and repository status:

```powershell
.\venv\Scripts\Activate.ps1
git diff --check
git status --short
```

Successful `git diff --check` prints no errors. Line-ending notices about LF and
CRLF on Windows are informational. `git status --short` will continue to show the
existing uncommitted research work and these documentation changes.

## Setup-layer plan refinement (12 August 2026)

The plan now requires setup specialists and lifecycle states, but no new command
exists yet. Do not run training, rebuild historical datasets, or rerun immutable
capacity artifacts. The setup definitions will first be frozen inside the next
development-build protocol implementation.

Current verification remains:

```powershell
.\venv\Scripts\Activate.ps1
git diff --check
git status --short
```

No `.env` edit, MT5 login, data collection, network call, model training, or
trading action is required for this planning refinement.


Private local October 23 audit note (exclude from publication): Read-only incident inspection used `python -m trading_app.services.p2_demo_run status`; no startup/recovery commands changed or run. See current_project_handoff.md for evidence.


<!-- management-unsent-20261030-start -->
## October 30: test unsent SL/TP timing handling

Run from the repository root in VS Code with venv/Scripts/python.exe selected:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_management_unsent*.py" -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_management_retry.py -v
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run status
```

First command:21 new timing/full-stream tests, fake MT5 only.Second:13 existing
rejection/lost-response tests.Third:read-only status, no trading start.
Details:docs/p2_management_unsent_recovery.md. Start/stop/resume commands remain
in docs/p2_project_start_commands.md. Current patch does not clear the prior
saved incident or restart trading; recovery/restart requires owner authorization.
<!-- management-unsent-20261030-end -->


## Product UI — November 5, 2026
UI tests: .\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_tables portal.test_browser. These use isolated PostgreSQL and synthetic accounts, not MT5.

Current product commands and all new catalogue/hosting/adoption CLI equivalents are in docs/product_platform_commands.md. One Django server remains: .\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000.

November5 product setup inventory: `.\web\.venv\Scripts\python.exe web/manage.py product_setup_status --owner platformowner --page 1 [--search Exness]`. Read-only; optional arguments shown in brackets, omit brackets when running. Website `/controllers/setup/`. Short current guide: product_project_start_commands.md. Full UI regression: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py`.

Dedicated account credential: `.\web\.venv\Scripts\python.exe web/manage.py product_account_credential create --owner platformowner --account ACCOUNT_UUID`; list is read-only. No secret output or worker start. Configuration prepare command passed on both actual demo terminals; execution approval and start remain separate.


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

Ctrl+C in that terminal stops only the gateway. Native order authorization and
live signal dispatch remain disabled. This command is not an account-worker start.
For a fresh installation only, run `product_gateway_tls init` once (or use Hosting
→ Create local HTTPS certificate). It refuses to overwrite existing certificates.
Keep web/.env and the encrypted key directory private. The certificate lasts 30
days; rotation is a stopped-service operator task until automated renewal exists.
Do not reuse this localhost certificate for a public/live Windows node.


### Separate product Telegram login

An explicit login-only command now exists; it uses only the private product session,
hidden local prompts and the collector lock. It disconnects on success/failure and
does not start collection or trading:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_product_collector login
```

Enter your phone number, the Telegram login code and your Telegram two-step
password if requested, in that terminal only. Success is
PRODUCT_COLLECTOR_LOGIN_READY_NOT_STARTED. The Message inbox screen shows these
steps. This interactive login has NOT been performed by the agent; no Telegram
code was requested. Eight mocked collector/login/outbox tests passed. Actual
login is the remaining operator input; do not copy the old controller session.


## Product panel redesign - November 5

From trade_ai, serve the Django website (no trading start):
```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```
Open http://localhost:8000/overview/; maintenance at /admin/. Refresh existing tabs with Ctrl+F5. Tables default to 10 rows. Run isolated product regression:
```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```
UI outcome and targeted rerun results: docs/product_ui_redesign_v2.md. Existing server/worker commands remain unchanged.


## Reference panel appearance (November 5)

The existing Django runserver command is unchanged. Open /accounts/ or /overview/.
Use Appearance > Glacier blue or Reference lime; preference is saved in this
browser. Click 10/25/50/100 for server-side page size. No npm, migration, trading
start or environment change is required. UI regression command:
```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal tests.test_browser_foundation billing.test_payment_paging operations.test_setup_status
```
This uses the isolated PostgreSQL test database and Chromium, not customer data.


Panel appearance update (8.2 R8): existing Django run command unchanged. Open /accounts/ and refresh Ctrl+F5; Appearance > Ivory jade or Reference lime. Regression: .\web\.venv\Scripts\python.exe web/scripts/test_product.py portal tests.test_browser_foundation billing.test_payment_paging operations.test_setup_status. Uses isolated PostgreSQL, not product data.


November 6 Reports UI repair: existing Django start commands unchanged. Open /trades/, Ctrl+F5 for versioned filter styles. Exact isolated browser/SQL regression command is in product_ui_reference_redesign.md (8.2 R9).


## Populated product UI audit — November 6, 2026
From trade_ai, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal tests.test_browser_foundation billing.test_payment_paging operations.test_setup_status`.
Uses isolated PostgreSQL and synthetic browser records. Expected final result:
`OK`. Screenshots/manifest: data/product_platform/browser/full-ui-audit/.
Existing Django startup is unchanged; Ctrl+F5 refreshes versioned UI assets.
Details and results: docs/product_ui_audit_20261106.md.


### November 6 update — owner Telegram connection (8.6c.3b)

The owner can complete Telegram sign-in at **Operations → Telegram connection**
(/controllers/telegram/), including phone, login code, optional two-step password,
retry and status. The owner guide describes the screen. Real Telegram sign-in
still requires the owner's private input in the browser. Product account activation
and controlled broker tests follow separately.


Open Operations from the owner sidebar or /controllers/. Local UI height regression: web/portal/test_browser.py, test_owner_fleet_retry_and_recovery_visible_on_phone_and_desktop.


Owner review: use the sidebar for Customers, Plans & payments, Activity & incidents, Help and Operations. The existing product UI browser test generates full-ui-audit/card-rows.json with per-width card measurements. See docs/product_panel_layouts.md.


Accounts registration: use the Add account button at /accounts/ or /accounts/#add-account. Browser validation uses the existing isolated product test runner. No new setup command.


Account setup through the UI: /accounts/ → Add account (dialog; direct fallback /accounts/new/) → Continue to account connection. Account verification reports its result on the same page. Existing equivalent operator commands remain in the connection reference.

Open /packages/ for the owner plan catalogue. Use its Invoices & quotes, Receipt reviews and Receiving methods tabs for the corresponding actions. The existing product test runner covers creation and duplicate errors, customer receipts and viewport checks.

Owner demo controls (November 6): [website and product commands](product_project_start_commands.md) and [original Exness commands](p2_project_start_commands.md) include the UI equivalents, private evidence, resource baseline and reviewed publisher transport.

Product panel and operator commands (Nov 7) — Use [the panel and equivalent operator commands](product_project_start_commands.md#account-automation-november-7) for activation, disable, host recovery and tests.

Telegram product, November 7 — [customer-entered servers, signal history, broker policy, startup and test commands](product_project_start_commands.md#customer-entered-mt5-servers-and-per-account-evidence-november-7).

Shared Windows MT5 base — [panel setup, clean two-broker verification and equivalent operator commands](product_project_start_commands.md#one-mt5-installation-for-multiple-accounts).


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

## November 7 — shared execution and worker key rollover

Use [the current start guide](product_project_start_commands.md) and [mode/rollover validation commands](product_shared_execution_20261107.md#screens-and-commands). Account activation/disable stays in the panel for both Demo and Real accounts. Key rollover needs no daily command. For other installations run `web/manage.py migrate worker_gateway` with the web virtual environment before deploying new workers. Owner `product_close_all request --confirm-all-account-exposure` includes Real accounts; the historical `--confirm-all-demo-exposure` remains Demo-only. This implementation did not execute either closure command or start trading.


## November 8 — clean-base panel acceptance

[Clean-base acceptance and exact commands](product_clean_base_acceptance_20261108.md) records the executed base-registration command and both regression commands. Normal owner entry is http://127.0.0.1:8000/login/ with MFA; Accounts → Add account remains the setup flow. Base registration alone does not create accounts or activate trading.


## November 8 — clean-base three-account verification

Normal operations: http://127.0.0.1:8000/accounts/ → owner email/password/MFA → account card status, Signal history or Reports. All three test demo accounts were left activated; no legacy controller command is needed. Use 127.0.0.1 because another project answered localhost:8000. The development web process-tree recovery limitation and exact regression commands are recorded in [clean-base acceptance](product_clean_base_acceptance_20261108.md).

```powershell
.\venv\Scripts\python.exe -m unittest tests.test_p2_account_terminal_startup tests.test_p2_account_terminal_mode
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_account_configuration operations.test_provisioning
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_activity_clock portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete
```

Final results: 11, 63 and 4 passed respectively. These are isolated fixtures, not market-open fill tests.


## November 8 — Phase 8.6f automatic process recovery

Windows now owns the long-running execution host independently of Django's web process. No manual restart is needed after the tested unexpected process failures. Intentional Disable stays disabled. Use Accounts for readiness and Operations for recovery events; a scheduled-task Running state alone does not prove broker readiness. The updated task has execution limit PT0S, minute/logon triggers and IgnoreNew overlap handling.

[Exact website, task-inspection/reinstall and focused regression commands](product_recovery_20261108.md#operator-commands-and-regression-tests). No new environment variables; existing Exness/IC Markets examples remain unchanged. This local task needs its configured Windows user session; server reboot/logoff acceptance remains separate.


2026-11-19 — 8.4f · Use Accounts → View connection → Retry partner check. The runbook includes the equivalent product_enrollment partner-check command, migration and isolated test suite. [Phase 8.4f runbook](product_exness_partner_verification.md)

2026-11-19 — 8.4f / 8.7: from trade_ai run `.\web\.venv\Scripts\python.exe web/manage.py product_readiness --check-exness --owner platformowner`. Panel equivalent: Help & readiness → Check Exness connection. For the offline 8.6e–f sequence run `.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_management_unsent_stream.py`. [Verification runbook](product_exness_partner_verification.md) Run `.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_message_evidence_audit.py` to verify the offline amendment timing report.

2026-11-19 — Local 8.6g / 8.8c read-only amendment timing command and four regression commands are in the runbook below. [Amendment timing runbook](product_amendment_latency.md)

2026-11-21 — Panel navigation: Accounts → Lot rules / Signal history / Delete account. Owners can open Customers → View accounts → Extend trial on an expired card, enter extension days and reason, then Grant extension. Verify the new deadline. Use Operations → Reload trading services for the existing host action. Run the two new fixture journeys with `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_account_actions_have_distinct_visible_targets_at_each_width portal.test_browser.TemplateBrowserTests.test_billing_trial_extension_inline_is_owner_only_and_retry_safe --keepdb`.

2026-11-21 — Owner UI: Customers → Grant an extension → Extension days and Extension reason → Grant extension. The customer row shows the resulting UTC deadline. Escape or Cancel dismisses without saving. Run the fixture check with `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_extension_modal_motion_focus_scope_and_save --keepdb`.

2026-11-21 - Local PC 8.2 / 8.3. Owner panel: Plans & payments → Plans → Trial & profit-sharing settings, Create monthly plan or Create profit-sharing plan. Activate, Deactivate and Delete are on each plan row; confirm the named version. Optional operator equivalent from trade_ai: `.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner YOUR_OWNER_USERNAME manage-package --package PACKAGE_UUID deactivate` (replace `deactivate` with `activate` or `delete` as appropriate). Verify on the isolated test database with `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing portal.test_browser.TemplateBrowserTests.test_owner_package_controls_and_profit_signup_form --keepdb`.

2026-11-21 - Local PC 8.2 / 8.3: open /packages/free-trial/, /packages/monthly/, or /packages/profit-sharing/ as owner. Optional operator examples from trade_ai: `.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner YOUR_OWNER_USERNAME trial-settings --trial-enabled yes --trial-days 7` and `.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner YOUR_OWNER_USERNAME monthly-grace --grace-days 1 --max-extension-days 15`. Profit publishing uses the existing publish-package command. To test all three screens on isolated PostgreSQL, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_commercial billing.test_commercial_browser portal.test_browser.TemplateBrowserTests.test_separate_owner_plan_screens_and_keyboard_switch --keepdb`.

2026-11-21 - Local PC 8.2 - Open Plans & payments → Plans. Recheck the populated catalogue and responsive package editor on isolated PostgreSQL with `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_package_catalogue_and_editors_at_each_width --keepdb`.

2026-11-21 - Local PC 8.2/8.3/8.4f billing acceptance. From trade_ai run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing trading tests.test_product_acceptance operations.test_entry_access operations.test_enrollment operations.test_runtime_controls portal.test_browser --keepdb` against the isolated test cluster. Run `.\web\.venv\Scripts\python.exe web/manage.py migrate --noinput` when deploying the billing and trading migrations, then `.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000` for the local panel. Customer operations are under Billing → Compare packages / Contact sales. Owner operations are under Plans & payments → Create monthly plan / Sales enquiries.

8.4f / 8.3 identity and activation regressions (trade_ai directory, isolated PostgreSQL running): `.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_terminal_activation operations.test_account_configuration trading.test_partner_verification portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page operations.test_runtime_controls operations.test_entry_access --keepdb`. Use Accounts > Add account, then Activate trading to check execution eligibility.

2026-11-22 - Add account rejection regression, from trade_ai with isolated PostgreSQL running: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py trading.test_partner_verification --keepdb`. The first conflicting customer submission must return an inline error and release its slot.

8.4f visual regression (isolated database running): `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_duplicate_debt_is_visible_on_first_registration_submit --keepdb`. Screenshots: data/product_platform/browser/account-onboarding/debt-block-{1440,768,390}.png.

For package settlement, customer card and scheduled Windows host regression tests, including the isolated MT5 login check, use [Repeat the paid activation check on Windows](product_platform_commands.md#repeat-the-paid-activation-check-on-windows).

2026-11-23 · [Delete account, operator CLI and disposable MT5 cleanup test commands](product_account_self_service.md#terminal-cleanup-and-retry). The panel confirms the exact label. The scheduled host retries pending cleanups after sign-in.

November 23, 2026 · First-time zero-balance preparation regression. From trade_ai in PowerShell use the following commands. The first suite uses injected broker data. The second uses isolated PostgreSQL and a browser.
```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_zero_margin_recovery
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_recovery_feedback portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real --keepdb
```

November 23, 2026 · From trade_ai, verify the worker test safeguard in PowerShell with injected MT5 data:
```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_account_runtime.RuntimeTests.test_payment_acceptance_hold_blocks_cached_mt5_calls_until_released test_p2_account_runtime.RuntimeTests.test_prepare_defence_refuses_accidental_native_send
```

November 23, 2026 · Two-account payment dispatch and amendment timing. Run from trade_ai in PowerShell. The billing suite uses the isolated product test database. The report reads retained worker records. Adjust its date range for newer activity.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_account_choices --keepdb
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_amendment_latency
.\venv\Scripts\python.exe -m trading_app.services.p2_amendment_latency --start 2026-11-20 --end 2026-11-23
```

## Customer records and package editing (local PC)

In the panel, open **Customers → Billing & payments → Edit account allowance** to edit an active monthly repeating-bundle or per-account subscription. The form shows the current terms and asks for the reason. Open **Plans & payments → Edit package** to publish a revision for new subscribers. Only owners can make these edits.

From `trade_ai`, the following command runs the three-width page inventory and the owner editing journey against the disposable product database with brokerage execution disabled.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit portal.test_browser.TemplateBrowserTests.test_directory_package_edit_and_customer_records_navigation billing.test_commercial --keepdb
```

Optional operator equivalents below use the same audited services. Substitute the owner username, record IDs and intended terms before running. These are write commands.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner OWNER edit-allowance --subscription SUBSCRIPTION_UUID --previous-slots 1 --slots 2 --reason "Customer requested two seats"
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner OWNER revise-package --package PACKAGE_UUID --price 110
```

To check the Resume button, customer Packages icon and empty customer screen from trade_ai, run:

    web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_runtime_controls portal.test_browser.TemplateBrowserTests.test_customer_resumes_from_card_without_configuration_or_reload portal.test_browser.TemplateBrowserTests.test_packages_sidebar_icon_and_empty_customer_accounts --keepdb

These tests use the isolated product database. They check stale worker observations, repeated resume requests, mobile navigation and an empty customer profile.

Windows terminal capacity (owner). In Operations → Manage Windows hosting → Your machines, choose Edit terminal limit. The equivalent command below applies only if the current limit is five. This edits reserved terminal capacity and records an audit entry. It does not start terminals or workers.

    web\.venv\Scripts\python.exe web/manage.py product_host_setup resize --owner platformowner --name local-pc --previous 5 --capacity 6

To repeat the isolated provisioning, permission and panel checks:

    web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_provisioning operations.test_host_setup operations.test_account_access_status portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure portal.test_browser.TemplateBrowserTests.test_windows_host_setup_browser_and_unchanged_limits --keepdb


## Windows terminal slot lifecycle

Owners can view and change the limit in **Accounts → Windows terminal slots → Your machines → Edit terminal limit**. The following commands run isolated regression tests from the `trade_ai` folder. The opt-in executable is the installed MT5 base. The test copies it and launches only the disposable copy.

```powershell
$env:SIGNALDESK_TEST_MT5_BASE = 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_cleanup operations.test_runtime_controls operations.test_host_setup operations.test_provisioning operations.test_fleet operations.test_account_supervisor operations.test_enrollment operations.test_managed_host_recovery portal.test_browser.TemplateBrowserTests.test_windows_host_setup_browser_and_unchanged_limits portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders --keepdb
```


## MT5 activation permission diagnostics

From `trade_ai`, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_terminal_activation portal.test_recovery_feedback billing.test_account_choices billing.test_commercial_browser.BillingBrowserTests.test_after_payment_card_explains_broker_restriction_until_permission_changes portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real --keepdb` for isolated permission capture and UI checks. In the panel, open Accounts and inspect the affected account card. An activation failure should show the individual MT5 permission and remain visible after a refresh.

## Panel review and compact editors

From the `trade_ai` folder, run the browser suites against the isolated PostgreSQL test database.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser billing.test_commercial_browser operations.test_host_setup --keepdb
```

For the page inventory alone, replace the suite names with `portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit`. Open `data/product_platform/browser/full-ui-audit/index.html` for screenshots by role and page. The corresponding paths and widths are also in `manifest.json`. An empty `issues.json` after the test completes indicates that its geometry, labels and navigation checks passed. The hosting interaction test saves separate screenshots with the slot editor open.

## Public session browser regressions

From `trade_ai`, run the focused checks with the disposable test database.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_public_site_reflects_panel_session_and_signout_across_tabs portal.test_browser.TemplateBrowserTests.test_session_cookie_survives_tab_close_and_expires_on_normal_browser_exit portal.test_browser.TemplateBrowserTests.test_expired_session_and_owner_mfa billing.test_commercial_browser.BillingBrowserTests.test_public_package_handoff_and_preview --keepdb
```

These exercise owner and customer public navigation, signed-out direct URLs, MFA, server-side expiry, cross-tab sign-out and a clean Chromium restart with the same browser profile.
## Website policies

From the `trade_ai` directory, run these commands when setting up another environment.

```powershell
.\web\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py seed_website_policies
```

The seed creates only missing documents. In the owner sidebar, open **Website pages → Edit page**. On mobile, open **Menu → Website pages**. Enter the operator name, country and monitored mailbox once under **Public contact details**.

Run the isolated tests with `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_website_policies billing.test_public_pages --keepdb`. If another project uses port 8000, serve this website with `.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8018`.

## Signup country catalogue

From `trade_ai`, run `.\web\.venv\Scripts\python.exe web/manage.py migrate` on a fresh deployment. To populate or refresh the signup choices at any time, run:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py seed_countries
```

The command uses the bundled country list offline and can be rerun. Include the flags and Django's Select2 assets in the deployment's normal static collection.

## November 25 — monthly billing cycles

From the `trade_ai` directory, run `.\web\.venv\Scripts\python.exe web/manage.py migrate` when deploying the prepaid-cycle change. Run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_prepaid_cycles billing.test_public_pages --keepdb` for isolated payment-boundary and published trial tests.

Check the local scheduled billing job with `powershell.exe -NoProfile -File web/scripts/product_billing_task.ps1 -Action Status`. The existing billing schedule processes settled downgrades automatically. Customers can prepay from **Packages**.

## Authenticator sign-in and recovery screen

From `trade_ai`, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_auth_design portal.test_mfa_recovery_browser portal.test_customer_verification_browser accounts.test_mfa --keepdb` against the isolated test database. This exercises password sign-in, QR setup, code entry and backup recovery with disposable accounts. To open the screen on the running local site, sign in at `/login/` with an account that requires two-step verification.


## Test shared motion and the package cards

From the trade_ai directory, run the billing browser suite and the shared navigation check on the isolated test database.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_commercial_browser.BillingBrowserTests portal.test_browser.TemplateBrowserTests.test_shared_tradehum_navigation_brand_and_type portal.test_browser.TemplateBrowserTests.test_motion_choice_on_owner_dialog_and_overview_actions --keepdb
```

Open /pricing/#align-card or /billing/offers/#align-card and toggle **See a fee example**. It animates on opening and closing without setup.

To verify the public, panel and maintenance favicon from trade_ai, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_tradehum_favicon_across_public_panel_and_maintenance --keepdb`.


## Apply and verify TradeHum branding

From trade_ai, apply the data migration with ` .\web\.venv\Scripts\python.exe web/manage.py migrate billing 0022 `. To check package and policy pages plus the signed-in panel title and favicon, run ` .\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_website_policies billing.test_public_pages portal.test_browser.TemplateBrowserTests.test_tradehum_favicon_across_public_panel_and_maintenance --keepdb `. The local PC already has this migration.


From the trade_ai directory, run the following to test account-detail layout, enrollment navigation and the populated cross-panel inventory in Chromium. The inventory writes a local screenshot index to `data/product_platform/browser/full-ui-audit/index.html`.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_broker_capture_readonly_reports_responsive_and_private portal.test_browser.TemplateBrowserTests.test_secure_demo_enrollment_customer_and_owner_flow portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit --keepdb
```


## Check shared signal feed recovery

From trade_ai, these commands test archival, interrupted writes, transport retries and gateway delivery in isolation.

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_publisher.py
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_live_signals operations.test_activity_clock --keepdb
Get-Content data/product_platform/telegram_collector/outbox.status.json -Raw | ConvertFrom-Json | Select-Object state,heartbeat_at,pending,reviewed_count,last_review
```

The final command reads collector status. COLLECTING with a recent heartbeat and an empty queue means the collector is waiting for new channel activity. A live gateway receipt for a new natural event separately confirms end-to-end publication.

### Local HTTPS tunnel for customer onboarding

In web/.env set WEB_LOCAL_NGROK_HOST to the exact public hostname, add that hostname to WEB_ALLOWED_HOSTS and add its https:// origin to WEB_CSRF_TRUSTED_ORIGINS. Leave WEB_LOCAL_NGROK_HOST empty when no tunnel is in use. Keep the Django listener bound to loopback. Restart the web server after an environment change.

When starting the local agent for MT5 credential forms, disable local request inspection. From PowerShell, substitute your active ngrok hostname.

```powershell
ngrok http 8000 --url=https://YOUR-NGROK-HOST --inspect=false
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_local_tunnel portal.test_browser.TemplateBrowserTests.test_registration_modal_explains_missing_partner_on_submit --keepdb
```

The isolated tests exercise customer signup transport and the missing-affiliation guide without real MT5 credentials.

### Recheck affiliation for a saved real MT5 account (8.4f)

Use Accounts → the account card → Recheck Exness affiliation, or View connection → Recheck Exness affiliation. The panel shows the latest result and, while waiting, its UTC check time. From the project folder the existing operator command is:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_enrollment partner-check --user USERNAME --account ACCOUNT_UUID
```


### Verify the affiliation button feedback (8.4f)

From the trade_ai repository in PowerShell, run the isolated browser test.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_registration_modal_explains_missing_partner_on_submit --keepdb
```

It checks the account card and connection page against controlled partner-report results. A pass includes the message appearing above the button on desktop and mobile, dismissing smoothly, and activation becoming available when the account is verified.


To reproduce the customer connection layout and its screenshots from the repository folder, run the following isolated browser test.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page --keepdb
```

Open Accounts → View connection in the panel to see the layout. In the test, the guide appears above the MT5 settings when the partner listing is missing, and the panel updates when verification succeeds.


### 2026-11-25 · Billing overview and invoice checkout

From the trade_ai directory run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_billing_navigation billing.test_commercial_browser billing.test_crypto_browser billing.test_nowpayments billing.test_payment_providers portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit --keepdb`. The responsive audit report is in data/product_platform/browser/full-ui-audit/index.html.


### 2026-11-25 · Direct payment and renewal

From trade_ai run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_prepaid_cycles billing.test_billing_navigation billing.test_commercial billing.test_commercial_browser billing.test_crypto_browser billing.test_nowpayments billing.test_payment_providers --keepdb` for the local subscription and payment flow. Browser tests use fixture data and intercept the payment provider.


### 2026-11-25 · Payment invoice and provider handoff

From trade_ai, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_billing_navigation billing.test_crypto_browser billing.test_commercial_browser billing.test_prepaid_cycles billing.test_payment_providers billing.test_nowpayments --keepdb` to test the invoice, direct provider handoff, print view and provider-offline path.


### 2026-11-25 · Panel card and button colors

Run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit --keepdb` from trade_ai. The browser audit writes desktop, tablet and phone renders plus issues.json in data/product_platform/browser/full-ui-audit.

For the panel action palette, run the following from the trade_ai directory.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_directory_package_edit_and_customer_records_navigation portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit billing.test_commercial_browser.BillingBrowserTests.test_profit_card_text_contrast_in_public_and_panel_themes --keepdb
```

A palette failure in the route audit records the role, width, route, element, appearance and rendered color in the audit's issues.json. The directory test checks the actual Manage packages link in both appearances with a mouse and keyboard.

The existing populated page inventory test also rejects pink and peach panel fills independently of the theme token list. It checks the resolved error background and border in each appearance.

From trade_ai run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_account_tool_colors_on_cards_and_details portal.test_browser.TemplateBrowserTests.test_account_actions_have_distinct_visible_targets_at_each_width --keepdb` to check the account links and their responsive click targets.

Check scarlet error and delete states with `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_delete_confirmation_and_validation_use_translucent_scarlet portal.test_browser.TemplateBrowserTests.test_signin_error_tint_in_light_and_dark portal.test_browser.TemplateBrowserTests.test_access_expiry_and_payment_cards_desktop_tablet_mobile --keepdb` from trade_ai. The delete test submits an incorrect confirmation to the isolated test database.
## Package discounts

In **Plans & payments → Edit package**, set **Discount (%)**, **Discount occasion** and **Last discount day (UTC)**. The form previews the unit price as you enter the percentage. Save to publish. Edit the last day to extend the offer, or clear all three fields to end it. Compare the home page, pricing page and panel package list.

From `trade_ai` in PowerShell, the equivalent owner command is:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner OWNER package-discount --package PACKAGE_UUID --percent 25 --occasion black_friday --through 2026-11-30
```

Replace `OWNER` and `PACKAGE_UUID` with the owner username and package ID. Supply `--clear` instead of the three promotion options to remove it. The command prints the saved package ID and active terms. An incomplete set of fields is rejected. Run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_package_discounts --keepdb` to check calculation and display on disposable data.

## Seasonal card verification

From `trade_ai`, apply `web/.venv/Scripts/python.exe web/manage.py migrate billing`. Verify with `web/.venv/Scripts/python.exe web/scripts/test_product.py billing.test_package_discounts billing.test_card_descriptions billing.test_public_pages billing.test_commercial billing.test_nowpayments billing.test_prepaid_cycles --keepdb`. The isolated suite renders the active, expired, and regular catalogue states. It writes actual browser captures to `data/product_platform/browser/package-discounts/implemented-*.png`.

### USD catalogue and package editing

From `trade_ai`, apply the catalogue migration and exercise used and unused package edits with the isolated database.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate billing --noinput
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_commercial billing.test_card_descriptions billing.test_commercial_browser.BillingBrowserTests.test_package_editor_pricing_model_opens_one_picker --keepdb
```

Open Plans & payments, edit a package, then reopen the same link. The list shows one entry with the saved price in USD. A subscriber who already bought the package keeps their agreed terms.

To verify first-payment display, renewal deadlines, gateway evidence and sandbox settlement, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_billing_navigation billing.test_nowpayments billing.test_customer_access_pilot billing.test_prepaid_cycles --keepdb` from `trade_ai`.

To verify the customer review link and the enrolled tester’s zero-receipt screen, run `web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_billing_navigation billing.test_customer_access_pilot --keepdb` from trade_ai.

First-payment display, filtered invoice lists, owner billing, trial conversion and expired renewals are covered by `web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_billing_navigation --keepdb`.

Subscription lifecycle and sign-in audit: `web\.venv\Scripts\python.exe web/scripts/test_product.py billing accounts.test_recovery portal.test_home --parallel 4`. This runs on a fresh disposable database with external payments disabled.

To render the customer billing overview at 1440 px and 390 px, run `web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_crypto_browser.CryptoBrowserTests.test_billing_layout_with_first_payment_under_review --keepdb`. Chromium saves both PNGs under `data/product_platform/browser/customer-billing/` using an isolated customer and receipt.

Verify the registration payment gate with web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_billing_navigation billing.test_customer_access_pilot portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure --keepdb from trade_ai.

Reproduce an unpaid first package being replaced and a zero-received sandbox checkout with web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_billing_navigation.BillingNavigationTests.test_unpaid_first_package_replaced_before_sandbox_checkout --keepdb.

## Subscription lifecycle audit · 27 November

From `trade_ai`, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --parallel 4` for the isolated product suite. For the browser journeys alone, run `.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_commercial_browser billing.test_crypto_browser billing.test_customer_access_pilot.CustomerAccessPilotBrowserTests --parallel 1`. The runner uses disposable databases and fixture gateway credentials. The separate native terminal cleanup acceptance uses the serial runner and its existing opt-in setting.

## Signal execution repair · December 1

Run the [December 1 execution regression command](signal_repair_plan_20261201.md#reproduce-the-regression-suite) from the trade_ai folder to verify the missed-message cases on fake accounts.

## Owner terminal capacity breakdown · December 2

From trade_ai, use the disposable database runner: .\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_capacity_reservations portal.test_browser.TemplateBrowserTests.test_owner_hosting_shortcuts_on_desktop_and_mobile portal.test_browser.TemplateBrowserTests.test_windows_host_setup_browser_and_unchanged_limits --parallel 1. This covers slot conversion, booking eligibility, owner navigation and the machine editor.
## Test signal dispatch and trade controls

From `trade_ai` in PowerShell, run the worker suite with simulated MT5 connections.

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_*.py'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_close_all operations.test_close_only worker_gateway.test_close_all portal.test_browser.TemplateBrowserTests.test_owner_close_all_screen_scope_confirmation_and_responsive_results --parallel 1
```


Platform entry stop and resume are available in **Trading operations → Trade controls**. [Scoped web and worker test commands](trade_controls_and_signal_dispatch_20261202.md#reproduce-the-focused-checks).

For the parser-to-order and late protection target selection regressions, use the worker unittest command in [Three-target gold signals](trade_controls_and_signal_dispatch_20261202.md#three-target-gold-signals).

The local parser and compound stop/add command tests are documented in [Stop change followed by extra entries](trade_controls_and_signal_dispatch_20261202.md#stop-change-followed-by-extra-entries).
### Checkout and Windows capacity acceptance

With the disposable PostgreSQL test cluster running on port 45038, run from `trade_ai`:

```powershell
$env:TRADEHUM_TEST_CLUSTER_PORT='45038'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_capacity_reservations billing.test_payments billing.test_nowpayments billing.test_crypto_browser --parallel 1
```

December 3 local result: 70 tests passed, including full-capacity payment acceptance, partial reservations on expansion, concurrent account registration and checkout browser coverage. Provider responses were simulated.
## Single-account demo pair acceptance

From trade_ai, run `web/.venv/Scripts/python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --entry-stop-only --source-demo ACCOUNT_UUID` during an authorized test window with that owner's demo worker stopped and the account flat. The dedicated test cluster must be running. The run uses an isolated gateway and database. Verify its closed deal evidence, register it with `product_demo_test_evidence`, then restore the source account and verify a fresh listening heartbeat. See the December 3 handoff for the observed test.


December 3 controller snapshot regression: from the project root with PYTHONPATH set to src;tests, run `venv/Scripts/python.exe -m unittest test_p2_controller_stream test_p2_snapshot_race test_p2_account_adapter test_p2_product_fix_parity`. 79 tests passed with simulated brokers.
## Windows worker setup

Use the download and owner approval steps in the [LAN and VPS worker runbook](lan_worker_phase3.md#enroll-a-windows-machine-lan-or-vps). For equivalent server-side approval, run `python web/manage.py product_host_setup approve-pairing --owner OWNER --name MACHINE --code XXXX-XXXX-XXXX` in the central application environment.


Main customer worker setup: from the main owner panel open /controllers/hosts/?machine=pc2#remote-workers. The installer is also available from /controllers/hosts/windows-installer/ in an authenticated owner session. For this private LAN, web/manage.py main_worker_gateway --prepare initializes or verifies the stable private root, and deploy/windows/Enable-MainWorkerGateway.ps1 -Address 192.168.1.102 -Port 18445 -WorkerAddress 192.168.31.193 installs the scoped Windows startup task and firewall rule as administrator. Linux uses deploy/central.py gateway and the deployed TLS endpoint. See docs/lan_worker_phase3.md.

Run `web\.venv\Scripts\python.exe deploy/windows/test_worker_archive.py -v` from trade_ai on Windows to verify the installer handles temporary and persistent locks and preserves an existing archive.

### Verify scalable account lists on Windows
From trade_ai run `web\.venv\Scripts\python.exe web/manage.py test operations.test_host_setup portal.test_tables portal.test_repair_pages_browser --settings=config.test_settings --keepdb --noinput`. The suite uses test records in the test database. Owner navigation: Windows hosting → Windows terminal limits → Terminal inventory. Search by account label, customer email or machine. The inventory page position is independent of the machines list.

## Native Linux service names · 12 December

From a root SSH login, use `systemctl status tradehum_web tradehum_billing` for the website and billing scheduler. After a reviewed release and successful Django migrations and static collection, use `systemctl restart tradehum_web tradehum_billing`. Follow the [native installation and upgrade steps](linux_central_phase1.md#native-linux-deployment-contract) when installing new unit files.

## 13 December · Partner admission, server tables and owner notifications

Sign in at [the local panel](http://127.0.0.1:8000/login/). Use **Accounts → Add account** for a registration. For a real customer, an unavailable report, missing login or conflicting Exness client prevents registration even when all servers are full. The operator should never ask for the broker password via chat. See **Windows hosting → Windows terminal limits** for machine status, capacity and cleanup. **Servers & waiting customers** groups the paid queue separately. **Connections & delivery → Notification settings** is also linked from **Capacity alerts & reservations**.

Run from the repository root in PowerShell. Commands below use a local owner named `ajay`. Use the authenticated owner's actual username on another installation. In the Linux web directory with the virtual environment active, replace `docker compose exec -T web python web/manage.py` with `python manage.py`. The site, capacity, reporting and communications processes must load the new code after applying migrations.

```powershell
docker compose exec -T web python web/manage.py migrate
docker compose exec -T web python web/manage.py check
docker compose exec -T web python web/manage.py product_host_setup list --owner ajay
docker compose exec -T web python web/manage.py product_notification_settings show --owner ajay
```

The last command displays private owner destinations and a revision. The following examples replace settings or send real messages only on an owner's explicit instruction. Copy the newest revision from `show`. Include every desired additional email using a separate `--recipient`. Include `--enable-telegram --chat PRIVATE_ID_1 --chat PRIVATE_ID_2` with verified private user IDs for Telegram, which requires the server token. Omitted channels are disabled and omitted recipients are removed. Review first and append `--confirm-removal` only if that is the intended result. Save queues alerts for open shortages. Tests use the saved version and report the number accepted by the provider. Check inboxes separately.

```powershell
docker compose exec -T web python web/manage.py product_notification_settings save --owner ajay --revision REVISION --enable-email --recipient ops@example.test
docker compose exec -T web python web/manage.py product_notification_settings email --owner ajay --revision REVISION
docker compose exec -T web python web/manage.py product_notification_settings telegram --owner ajay --revision REVISION
```

The two test runners below target disposable fixtures and the local test cluster on 55438. The PostgreSQL runner must use its own bootstrap credentials, never production credentials. The browser cases use Chromium.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_notifications trading.test_admission operations.test_capacity_reservations.ReservationTests.test_per_recipient_retry_and_owner_access billing.test_nowpayments.CryptoTests.test_can_pay_with_no_windows_hosts_and_add_account_waits billing.test_nowpayments.CryptoTests.test_joining_and_daily_profit_use_same_verified_payment_path portal.test_browser.TemplateBrowserTests.test_owner_can_configure_capacity_alerts_on_desktop_and_mobile portal.test_browser.TemplateBrowserTests.test_machine_table_filters_pages_and_independent_overview portal.test_browser.TemplateBrowserTests.test_registration_modal_explains_missing_partner_on_submit portal.test_browser.TemplateBrowserTests.test_duplicate_debt_is_visible_on_first_registration_submit portal.test_browser.TemplateBrowserTests.test_saved_wrong_type_registration_can_be_corrected_from_card --keepdb -v 2
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --parallel 5 -v 2
$env:PYTHONPATH='src;web/scripts'
.\venv\Scripts\python.exe -m unittest discover -s tests -q
```

The first command checks partner screening, permissions, notifications, payment and form behavior. The second runs the Django regression suite. The last two lines run the separate native tests.

### Windows terminal usage display

From PowerShell in the repository root, run the Chromium tests on a disposable local database.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_machine_table_filters_pages_and_independent_overview portal.test_browser.TemplateBrowserTests.test_cleanup_hold_and_automatic_release_on_terminal_limits portal.test_browser.TemplateBrowserTests.test_windows_host_setup_browser_and_unchanged_limits --parallel 1 -v 2
```

These verify the separate Limit column and In use ratio on a full server, during cleanup and after rejected and successful limit edits. The denominator must follow the saved limit even while the editor contains unsaved changes.

## 16 December · Phase 3 · Verified login and activation

Open `trade_ai` in VS Code. Select `web\.venv\Scripts\python.exe` as the interpreter. In a PowerShell terminal at the repository root, with local PostgreSQL and Chromium available, run the following. Each WEB_TEST_DB_NAME applies only to that terminal and identifies a separate test database. The test runner creates its test data. Do not point these commands at a server.

```powershell
$env:WEB_TEST_DB_NAME='test_th_process_monitor'
.\web\.venv\Scripts\python.exe -B web/manage.py test operations.test_account_access_status operations.test_remote_hosts operations.test_enrollment operations.test_account_configuration portal.test_browser.TemplateBrowserTests.test_activation_readiness_failure_demo_real portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders portal.test_browser.TemplateBrowserTests.test_verified_account_with_restriction_rechecks_without_activation portal.test_browser.TemplateBrowserTests.test_stale_activate_click_defers_to_the_next_permission_result portal.test_browser.TemplateBrowserTests.test_remote_lookup_failure_and_success_refresh_without_activation portal.test_process_monitor --keepdb --noinput --verbosity=1
$env:WEB_TEST_DB_NAME='test_th_payment_routes'
.\web\.venv\Scripts\python.exe -B web/manage.py test billing.test_nowpayments billing.test_crypto_browser billing.test_customer_access_pilot --keepdb --noinput --verbosity=1
```

Look for `OK` in each run. The first checks the account page, background observations, stale activation requests and owner process visibility. The second checks simulated receipts, sandbox eligibility and browser checkout. A missing Chromium executable or refused database connection means the environment needs attention. No real provider charge is part of these suites.

For a local visual check use `docker compose up` from the repository root with your local configuration. On Accounts, a stopped and verified remote account with grants off should explain the platform restriction. The owner sees the disabled setting. Customers should see no internal setting names. Never enable execution just to check the message.

### NOWPayments production checklist

1. Use the [dashboard currency checklist](#nowpayments-production-review). Verify custody or payout destination and withdrawal controls separately.
2. Use Settings → Payments → API keys and Instant payment notifications. Save the production API key and the one-time IPN secret privately. Do not reuse sandbox secrets. The integration sends `https://tradehum.com/payments/nowpayments/ipn/` with the invoice. Keep the final slash. If using a global callback, check whether another integration relies on the same account first.
3. On Linux, use `nano /etc/tradehum/web.env` to edit the existing settings once approved. The planned production values are below. Replace the two private placeholders before use. Leave production disabled until the merchant account, HTTPS callback and credentials are ready. Preserve the existing sandbox configuration privately for rollback.

```dotenv
WEB_CRYPTO_PROVIDER=nowpayments
WEB_NOWPAYMENTS_ENABLED=0
WEB_NOWPAYMENTS_ENVIRONMENT=production
WEB_NOWPAYMENTS_PUBLIC_URL=https://tradehum.com
WEB_NOWPAYMENTS_API_KEY='PRIVATE_PRODUCTION_API_KEY'
WEB_NOWPAYMENTS_IPN_SECRET='PRIVATE_PRODUCTION_IPN_SECRET'
```

4. After owner approval, change only the enable flag to 1 and restart TradeHum services that read this file. Verify that the payment selector offers only the intended methods. A price below the provider's current minimum will be rejected before invoice creation. Keep the normal public price unchanged while arranging a private test. Check the final receipt, access and duplicate callback handling separately. Never treat a return URL as proof of payment.

## Delegated administrators · Team management

Use **Workspace settings → [Team management](https://tradehum.com/workspace/team/)** after release. The [operator guide](team_management.md) covers login, invitation delivery, access editing, suspension and restoration. It includes exact PowerShell verification and `python web/manage.py team_access` equivalents for list, invite, resend, features, show, set, suspend, resume and history. Existing deployments need the team migration, static collection and web service restart before use.

The [local verification section](team_management.md#local-verification) includes the isolated cluster start and stop commands and an ephemeral test key for existing worker enrollment fixtures. Run the browser inventory separately from other tests using the same retained test database.

## P2 · Team roles for existing customers

For a Linux deployment, keep any private transfer mask scoped to the temporary file. Run the tracked checkout with its normal mask (`umask 022` for this installation). Before restarting the web service, run the following from `/opt/tradehum` as the checkout owner.

```bash
set -o pipefail
git ls-files -z -- web/ | sudo -u tradehum .venv/bin/python -c 'import os,sys; files=[p for p in sys.stdin.buffer.read().split(b"\0") if p]; bad=[os.fsdecode(p) for p in files if not os.access(p,os.R_OK)]; print(len(files),"checked,",len(bad),"unreadable",bad[:10]); sys.exit(bool(bad) or not files)'
sudo -u tradehum env PYTHONDONTWRITEBYTECODE=1 .venv/bin/python web/manage.py shell -c 'from django.template.loader import get_template; print([get_template("team/"+page+".html").template.name for page in ("base","directory","permissions","history")])'
```

Expect a nonempty inventory, zero unreadable paths and all four template names. If a read fails, review the changed paths and their parent directories. Avoid recursive permission changes. After deployment, confirm the signed-in owner can open [Team management](https://tradehum.com/workspace/team/), Permissions and Activity history without saving anything. A redirect to login only checks anonymous access.

For a layout check, open [local Team management](http://127.0.0.1:8000/workspace/team/) as the primary owner and select **Permissions**. The member header and save bar should share both edges within the workspace. In the [isolated test environment](team_management.md#local-verification), use `python web/scripts/test_product.py team.test_browser --parallel 1` to check desktop and phone widths. The browser test writes `permissions-wide.png` under `data/product_platform/browser/team/`.

The [team guide](team_management.md) covers the customer picker, separate invitations, changing grants and the isolated test commands. The owner can also use `python web/manage.py team_access promote --owner OWNER_EMAIL --customer CUSTOMER_PUBLIC_UUID` in the configured web environment. This acts on one verified customer and creates an active membership with no delegated permissions. It changes no password, sends no invitation and reserves no terminal. Use `team_access show` before making permission or suspension changes. A new installation needs the team app and trading migration 0012.
