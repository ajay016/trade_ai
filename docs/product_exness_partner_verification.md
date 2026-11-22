# Phase 8.4f · Exness partner verification

## Local PC

Open **Accounts → Add account**. Select the account type and Exness, then enter the exact Exness server, MT5 login and trading password. New registrations accept Exness directory server names beginning with `Exness-`. Existing IC Markets accounts retain their history and controls.

For a customer's real account, SignalDesk first verifies the MT5 connection. It then checks the referred MT5 account in the signed first-level Exness report. An exact match binds the full Exness client UUID to one SignalDesk profile. Additional logins with that UUID can join the original profile within its existing package allowance. The binding survives deletion of an individual trading account. No email matching is involved. Demo accounts and administrators’ own accounts are exempt from the partner check.

| What appears | What to do |
| --- | --- |
| Pending partner verification | Confirm MT5 login verification first. Check whether the referral appears under the partner. Choose **View connection → Retry partner check**. |
| Verification temporarily unavailable | Retry later. The administrator can check the report host, key permission and availability. |
| Account recovery required | Use the original SignalDesk profile, recover its password, or contact support. The page does not disclose the other profile's email. |
| Exness partner verified | Return to the account card and choose **Activate trading** when ready. Existing billing, terminal, approval and risk checks still apply. |

Retries are available after 30 seconds. Requests sign the exact paginated GET path and only go to the two configured Exness hostnames over HTTPS. Report rows are matched in memory against an MT5-proven account fingerprint. Only the ownership claim, account status and check time are persisted. Resume, management and dispatch do not make a partner API request. The migration marks formerly inactive customer real Exness accounts as pending and preserves existing running and close-only workers.

Older customer real Exness accounts with an empty partner status now appear as **Pending partner verification** immediately. The same rule applies to activation and to each new entry authorization, including for workers which already hold a lease. Go to **Accounts → View connection → Retry partner check** after the real MT5 login is verified. A matching signed Exness report binds the account and clears the warning. Position protection, cancellation and closing retain their existing authorization checks. The rule is evaluated when the record is read and needs no database backfill.

### Configuration and operator commands

Run these from the `trade_ai` directory. Django reads its private `web/.env`. The three variables are `EXN_API_BASE_URL` (locally verified value `https://api.exness-api.com`, other dashboard-listed origin `https://api.exness.com`), `EXN_API_KEY` (Partnership read key) and `EXN_PRIVATE_KEY` (corresponding hex Ed25519 signing key). Keep secrets out of commands and source control.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate trading
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
.\web\.venv\Scripts\python.exe web/manage.py product_enrollment partner-check --user "<authorized username>" --account "<account UUID>"
.\web\.venv\Scripts\python.exe web/scripts/test_product.py trading tests.test_product_acceptance operations.test_entry_access operations.test_account_auto_recovery operations.test_runtime_controls operations.test_runtime_lease portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure portal.test_browser.TemplateBrowserTests.test_broker_catalogue_owner_edit_and_customer_search portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page --keepdb
```

The CLI is the equivalent of the partner retry button. The test runner uses a separate PostgreSQL cluster, synthetic customers, mocked broker responses and blank API keys. The signed production-reader smoke check was separate and returned two distinct MT5 logins linked to one full client UUID. No order is part of this check.

### Verified locally on November 19

The 83-test PostgreSQL suite passed, including three Chromium panel flows. It covered registration capacity, a second login for the same customer, competing profiles, authenticated retries, report outages, control and lease checks, and resume using saved proof. The local product database applied trading migration 0009. The live Exness smoke check read report data only. No real customer account was activated as part of these tests.

### Owner host check · 8.4f / 8.7

From **Help & readiness → Check Exness connection**, run a signed report request from the Django host. Opening the page does not contact Exness. The result appears inline and omits identifiers and credentials. An empty report confirms access only. The check is independent of billing, referral claims, account activation and order execution. The equivalent server command is:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_readiness --check-exness --owner platformowner
```

Use the active owner username for that installation. Success prints a confirmation and exits zero. Failures print guidance and exit nonzero. For authentication errors, check the key pair, source IP restrictions and clock. For access errors, check the configured host and Partnership read permission. For rate limiting, wait before retrying. A successful check on a PC does not establish connectivity from the VPS.

November 19 follow-up: the command successfully read mapping fields from the configured Exness API on the local PC. The owner and customer onboarding/readiness suites passed 20 tests, including two Chromium journeys. Reproduce with:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_backup trading.test_partner_verification portal.test_browser.TemplateBrowserTests.test_owner_checks_exness_report_access_inline portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page --keepdb
```

### Identity verification and activation

**Accounts → Add account** authenticates the exact real login and checks the signed partner report even when the broker has disabled trading. Customers with an earlier broker-permission enrollment failure can use **View connection → Verify real account (no order)** with their saved credentials.

If this submission proves the Exness client belongs to a different SignalDesk profile, Add account rejects it immediately. A new conflicting registration releases its plan slot and MT5 login reservation. The profile link used to enforce unpaid dues is retained. An existing customer with unpaid dues sees the recovery instruction in the registration form. Activate trading separately enforces the restriction on accounts already on that profile. If the partner report is unavailable or the referral is missing, the account remains pending verification.

**Activate trading** checks identity and outstanding dues first. A previously restricted login gets a fresh read-only broker check. If permissions have changed, the normal activation checks continue. An identity conflict remains visible on the duplicate profile. An outstanding payment on the original profile blocks further registration and activation. See the [billing acceptance results](product_billing_profit_sharing_plan.md) for the two unfunded real accounts.

## Live server

Set the three partner variables in the deployed Django environment, apply the migration, and check report reachability from the Windows hosting IP. Complete one live-host customer onboarding acceptance check. Partner attribution only covers records Exness makes visible to this partner. Separate Exness client identities cannot be tied to a single person using this report.

## Payment + email

This onboarding change does not require a payment provider or an email match. Subscription and payment deployment retain their existing scope.
