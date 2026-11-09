# Broker onboarding and workspace repairs — November 9

## Controlling requirement

Admins add broker names from Accounts. Users select a saved broker and enter the exact MT5 server supplied for their own account, login and password. Users do not create brokers. Servers are not selected from an admin catalogue. This corrects the assistant's prior plan, not the user's requirement.

## Implemented local work — L1c / 8.2 / 8.4f / 8.6c.3b

- Separate `Broker` model with case-insensitive name uniqueness, availability and audited admin changes. Migration 0006 imports administered legacy broker names; existing accounts, bindings, risk and server values are untouched.
- Accounts has an admin-only Add / manage brokers modal with search, paging, add/update and availability editing. Customers cannot access the write endpoint. CLI `product_brokers` uses the same service and now manages names only.
- One Add account form: Demo/Real, label, searchable broker, entered MT5 server, login and password. No listed/custom server switches. Empty catalogues explain the next step without exposing customer broker creation.
- Server-side broker checks prevent forged/unavailable broker choices, including raw account API submissions. Search is paginated and not limited to initial dropdown options.
- Connect account registers idempotent metadata and invokes existing separate-terminal preparation, protected enrollment and read-only login verification. It does not activate trading. Verified retries do not replace credentials. A preparation/login failure shows that the account was saved but not connected, with a link for recovery.
- Password transport requires HTTPS outside development loopback. Passwords are absent from account metadata, result payloads and error displays. The form clears its password after a saved-account response.

## Personal/customer workspaces — L1a / 8.1 / 8.2 / 8.4f

- Accounts, Overview and Trades default to the signed-in user's own accounts, including when that user is an administrator.
- Customers has a **View accounts (N)** link. That workspace names the selected customer and keeps account filters, report totals, exports and searchable account options within that customer.
- Admins can deliberately choose **All-account reports**. Existing authorized fleet APIs retain their operator access; personal HTML explicitly supplies its scope. A customer cannot use admin scope parameters to cross ownership boundaries.
- Explicit admin links to an individual customer account show its owner context. Actions still pass through existing account authorization. No ownership, risk or runtime settings are changed.
- Tests cover two admins plus three customers, scoped counts/exports, forged customer IDs, wrong-customer account combinations, and a Chromium customer-directory → accounts → reports → CSV journey at desktop/tablet/mobile widths.

## Maintenance user email — L1b.1 / 8.1 / 8.2

The maintenance Add user form now requires an email. Creation/edit normalize it and reject a case-insensitive duplicate with a form error. New users can use their email to sign in; existing MFA and email-verification requirements remain in force. The internal username remains an administrative identifier. Browser and unit tests cover creation, duplicates, editing and customer denial. This closes A03, not the separate A08 lost-authenticator recovery gap. L1b remains partly open.

## Validation

71 targeted tests passed, including browser journeys, account capacity, enrollment and provisioning regressions. New service tests prepare separate synthetic terminal folders for Demo and Real, use encrypted fixture secrets and mock broker responses. They verify exact account isolation, rejected-login recovery, no duplicate preparation and no activation. New browser checks exercise admin additions, customer selection, entered servers, mode changes, visible login failure, capacity error and no page navigation during modal submission. Responsive captures at 1440/768/390 are inspected.

The first full run completed 658 tests with one obsolete account-submission fixture failure; the fixture was corrected. Follow-up scope and browser tests passed after fixing their test expectations/URL. The combined run completed **672 tests in 773.591 seconds: 671 passed, one outdated pagination fixture failed** because it expected customer accounts in the owner's personal directory. The fixture now creates 25 owner-owned accounts. The corrected pagination/layout test and the final broker modal test both passed on the focused rerun (**2 tests, 54.667 seconds**). No production code was changed to restore mixed ownership. The complete suite was not rerun after this fixture/loading-state correction; the affected browser tests were rerun instead. Migration trading.0006_broker_names was applied to the local operational product database. Only catalogue-name tables/import were added; existing accounts and policies were preserved. No actual FP Markets login was tested. Existing Exness/IC Markets tests do not certify that broker. No real-money orders, demo controller restart or ML work are part of this repair.

## Operation and optional server equivalents

Normal operation: sign in, open Accounts, use Add / manage brokers as admin, save a name, then Add account. Customer accounts show only Add account. Enter server/login/password and select Connect account. Inspect the returned connection result; activation is a separate existing action.

No new environment variables are needed. Existing provisioning, database, protected-credential and host configuration still apply; no risk defaults change.

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py product_brokers list --owner platformowner
.\web\.venv\Scripts\python.exe web/manage.py product_brokers save --owner platformowner --broker "FP Markets"
# To prevent new registrations, add --disabled. Existing accounts keep their bindings.
.\web\.venv\Scripts\python.exe web/scripts/test_product.py trading operations.test_account_onboarding operations.test_enrollment operations.test_provisioning portal.test_browser.TemplateBrowserTests.test_broker_catalogue_owner_edit_and_customer_search portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure
```

The test runner uses isolated PostgreSQL 55438 and disables native/live dispatch. It must never be redirected at the operational database. CLI catalogue writes do not connect accounts or send orders. `--server` and `--environment` are no longer broker-catalogue CLI options: users provide account-specific values in the connection form.


## Current completion and remaining work

### Local PC

| Repair batch / phase | Status | Remaining implementation or acceptance |
|---|---|---|
| L1c / 8.2, 8.4f, 8.6c.3b | Broker-name onboarding implementation complete; isolated checks passed | Actual newly added broker connection and market execution evidence remain part of L5; no FP Markets account was tested. |
| L1a / 8.1, 8.2, 8.4f | Personal/customer separation implemented and targeted checks passed | Covered by the combined run and corrected browser rerun. |
| L1b.1 / 8.1, 8.2 | Required maintenance email implemented and targeted checks passed | Covered by the combined run and corrected browser rerun. |
| L1b.2 / 8.1, 8.2 | **Next implementation** | Lost-authenticator recovery, protected single-use recovery evidence, session revocation, re-enrollment and negative security tests (A08). Existing MFA is unchanged in this repair. |
| L2a / 8.4f | Code work left | Cross-user draft/verified identity lifecycle, normalization/alias and concurrent registration cases. |
| L2b / 8.5e, 8.6c.3c | Code work left | Shared Demo/Real automatic reporting and attribution; no real-money orders needed for isolated parity tests. |
| L3a–b / 8.6d–f, 8.2, 8.8c | Code/investigation left | Evidence-based status labels, independent recovery scheduling, updated native lost-acknowledgement tests. The separate native suite's three old failures are not cleared by product tests. |
| L4a–b / 8.5e, 8.6g, 8.2 | Code/evidence left | Fleet/options pagination, reporting distinctions and evidence-backed attribution, remaining labels/docs. |
| L5 / 8.6c.3c, 8.6e–f, 8.8c | Actual demo acceptance left | Full message sequences, failures/recovery and account isolation on brokers after repairs. |
| L6 / 8.6g, 2.1–2.2 | Measurements/audit left | Sustained terminal capacity and Telegram trading-day/message audit. Product tests do not count as trading days. |

### Live server

8.7c–f and 8.6g / 8.8d–e remain: Windows deployment/service identity, boot/logoff, TLS/networking, alerts/backups/restore, measured multi-node capacity and production acceptance. Hosting/domain are required. MetaApi remains deferred.

### Payment + email

Whop and crypto production integration/settlement, domain email delivery and renewal acceptance remain under 8.1 / 8.3 / 8.4 / 8.8b. These are separate from local account onboarding. ML remains with the other chat.

## Open and check the updated screens

1. Open `http://127.0.0.1:8000/login/`, sign in with your existing email/password and complete MFA.
2. Accounts → **Add / manage brokers** → save a broker name. No server catalogue is required.
3. Accounts → **Add account** → select Demo/Real and broker; enter label, exact server, login and trading password → **Connect account**.
4. Read the result. Verified means broker login was confirmed; a saved-but-incomplete result supplies a connection-details link. Trading activation is separate.
5. Customers → **View accounts** shows that customer's accounts; Reports keeps that customer scope. Your own accounts stay under Accounts.

If the website is not running, its existing start command is:

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

This starts the website, not a trading command. Do not start a second web process if one already owns port 8000. Existing owner operational command equivalents are unchanged and remain in product_platform_commands.md. No new environment variables, scheduler or trading activation were introduced.

Full isolated product verification (success is `OK`; do not run two copies concurrently because they share the disposable test database):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests
```

The suite exercises application boundaries and synthetic browser/broker fixtures. It does not establish live broker compatibility, market performance or production readiness.


## Final evidence

- Isolated full run: `data/product_platform/broker_onboarding_20261109_final_tests.log` (671/672 initially, obsolete owner-pagination fixture corrected).
- Focused final rerun: `data/product_platform/broker_onboarding_20261109_followup_tests.log` (2/2 passed; correct owner pagination and settled broker modal).
- Populated page inventory: **228 renders, 76 role/page cases, 390/768/1440px, no recorded layout assertion issues**. The screenshots are local under `data/product_platform/browser/full-ui-audit/`; additional changed-workflow captures are in `account-onboarding/` and `customer-workspaces/`. Inspected the loaded modal/form and customer workspace captures.
- `makemigrations --check --dry-run`: no changes detected. `showmigrations trading`: 0006 applied.
- Existing three native controller-test expectation failures from A10 were not modified or rerun in this product repair. They remain a separate open repair, not hidden by these results.
- No new `.env` variables. Neither `.env.example` was changed. No actual broker account was created, logged in, activated or traded during this repair; connection tests used synthetic files/credentials and mocked broker replies.

Reproduce just the final focused checks:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_studio_redesign_compact_forms_serials_and_responsive_screens portal.test_browser.TemplateBrowserTests.test_broker_catalogue_owner_edit_and_customer_search
```
