# Product platform implementation progress

## November 3 — Local PC 8.4e.1 terminal preparation

Added isolated executable preparation with immutable broker templates, disabled
capacity reservations, retry recovery, owner screens and equivalent commands.
This removes per-account manual file copying; it does not yet automate verified
broker login or enable trading. 8.4e.2 is next;8.4e overall remains incomplete.
See product_terminal_preparation.md and current_project_handoff.md for evidence,
run/test commands and categorized remaining work. Existing Exness/IC Markets
observers remain separate and unchanged; no risk, legacy trading or ML changes.

Final regression:319 product tests passed in206.469s, including Chromium. Applied
operations0004 after a verified45-table backup; pinned actual Exness/IC Markets
executable snapshots. File preparation is tested with isolated fixtures; new
portable-terminal startup/login and actual customer trading remain untested.

## November 3 — Local PC: account observer controls and server commands

Completed8.6d.1 shared owner-screen/CLI service with scoped read-only controls,
operation receipts, duplicate-request protection, busy-read handling and status
freshness. Actual trading8.6d.2/e remains pending8.4e/f and8.6c.3. Updated8.5d
reporting to persist and display missing-terminal waits rather than generic
configuration failures; actual configured MT5 path is missing, not an account
authorization fault. Automatic log now reports TERMINAL_PATH_MISSING.

Full302 product tests passed in196.525s, including17 browser journeys; final12
focused checks passed plus a final screenshot-only browser rerun. Unit/fixture
and real browser navigation evidence, not broker multi-account execution.
Backup44tables and additive operations0003 applied to product5432. Read-only
owner status command verified WAITING_FOR_MT5. No demo/risk/ML/env changes.

Local next: verified two-terminal setup,8.4e automatic secure onboarding, then
8.4f/8.6c.3 dispatch and8.6d.2/e/f actual controls/recovery. Live server8.7/8.8d
awaits hosting; Payment+email: Whop/crypto deferred to domain/hosting and secure
secondary-email setup pending. Guide: product_account_operations.md.


<!-- product-reporting-final-20261102-start -->
## November 2 — automatic reporting, attribution and demo restart checkpoint

Implemented product8.5d and owner-demo portion8.5e. Windows task
TradeAI-Product-Reporting runs every minute while signed in, reads the already
running MT5 terminal, catches up bounded history with persistent account/terminal
locks/cursors and imports saved diagnostics. Real automatic runs: CAUGHT_UP,
IMPORTED, attribution VERIFIED,0failures; LastTaskResult0. No Codex required.
No controller lifecycle or order calls exist in the collector. Keep the PC awake.

31-day owner capture294deal accounting rows,117new;282verified bot links and12
unknown. Identity-bound ledger provenance is a separate table; original deal rows
remain immutable. Reports/CSV show target allocation and signal. Unknown does not
mean manual; no every-Telegram-message or ten-day acceptance conclusion. Coverage
and selected full-capture accounting totals matched the requested31-day window.

Validation:262product tests passed in187.734s, including15browser journeys;
107focused controller tests passed in120.501s and275extended controller tests
passed in151.109s, all simulated broker tests. Corrected fixture failures are
recorded in product_reporting_automation_20261102.md. Product schema/pip/check
passed; actual PostgreSQL5432 backup/restore matched40tables/37migrations.
No .env/risk/ML changes or demo orders. No controller started/restarted.

Actual MT5 process was running, controller absent. Read-only resume around02:41
Dhaka cleared/reconciled saved state;0positions/pending orders and0orders sent.
Final status around03:00Dhaka: P2_DEMO_READY_TO_START, STOPPED, last_error=null.
This is a dated startup check, not a guarantee of later quotes/network/signals.
Use docs/p2_project_start_commands.md: exact venv Python run/status/stop/resume,
no activation needed. Product reporting commands are in product_platform_commands.

Next dependent product work:8.4e–f verified customer account/worker binding and
actual dispatch entitlement, then8.6c–g broker controls/failure/capacity acceptance.
These are not implemented by this reporting change. Whop8.4g.1 research identified
day-based billing_period and no multi-quantity renewal variants; preserve the
owner's calendar and bundle rules pending approved API/merchant capability.
Whop onboarding/API credentials, SMTP/domain/hosting and real customer-worker
setup are external dependencies; do not invent approval or activate payments.
ML remains the other chat's scope. Shared unrelated changes must be preserved.
<!-- product-reporting-final-20261102-end -->

## November 2 — Phase 8.5d automatic product reporting

Implemented bounded incremental collection with persisted PostgreSQL coverage,
account/terminal locks, overlap and restart recovery. Owner Controllers/Incidents
shows collector failures separately from trading status. Tests: 51 initial backend
checks passed; responsive browser journey passed; final 11 collector tests passed
including clock rollback. Initial fixture and test-label failures were corrected.
Actual owner tick CAUGHT_UP, diagnostics IMPORTED, failure_count0, orders_sent0;
Windows task TradeAI-Product-Reporting installed every minute while signed in and
verified LastTaskResult0. No demo controller started, no risk or ML changes.
Existing controller was stopped; read-only resume passed with zero positions and
pending orders. 107 simulated controller regression tests passed in120.501s.
This is startup reconciliation/simulation evidence, not a new live-signal test.
Next:8.5e report coverage and verified execution attribution.

<!-- whop-plan-20261102-start -->
Owner selected Whop as preferred provider. Plan updated; no payment adapter or live setup implemented. 8.4g.1–g.5 and 8.8b acceptance remain pending as detailed in product_whop_payment_plan.md. Manual Binance/USDT retained as optional. Documentation consistency/whitespace checks only; earlier application test counts are historical evidence, not tests rerun for this change.
<!-- whop-plan-20261102-end -->

## Current checkpoint

Final local product checkpoint: 147 tests passed in 198.762 seconds (131 backend/integration + 16 Chromium journeys); five frontend tests, build, dependency checks and Capacitor asset sync passed. Fresh backup/restore matched 28 tables and 29 migrations. Renewal command completed with zero due records/payments/orders. Fixed admin referrer/CSRF regression found by full browser coverage, then reran all tests. Full Phase 8 release remains incomplete: real payment, mail, broker workers, hosting/alerts and native acceptance are open. Demo trading, risk settings and ML were untouched.

Current status: product_platform_acceptance_20261101.md. Sections below are chronological implementation history; their earlier next-step/test counts are superseded.

## Phase 8.1 — local foundation complete

November 1, 2026. Separate `web/` app; no trading_app imports or controller operations.
- Django 5.2.18, PostgreSQL 18, custom `accounts.User` in first migration.
- Session login/logout, CSRF, DB-backed login throttling, case-insensitive unique email.
- UUID account reads scoped to owner; staff is not root; root fleet status.
- Account metadata only; no broker credentials or execution connection.
- Generated local secrets in ignored `web/.env`; isolated loopback PG port55438.
- Exact Python dependency snapshot: `web/requirements.txt`.

Evidence: empty-database migrations passed; 12 PostgreSQL identity/permission tests
passed; 1 real Chromium root login, Users navigation, logout and customer-denial
journey passed. Browser installation timing caused the first attempt to fail;
rerun after installation passed. Django system check and migration drift check passed.
No broker test, no production gate, no evidence of trading profitability from this work.

Still required: frontend, billing, payments, report ingestion, execution bridge,
root MFA, registration/email verification/password reset, deployment and acceptance.
Next:8.2 shared React frontend; native checks require Android tooling and macOS/iOS.

The Phase8 numbers here belong to the Telegram product plan, not the separate
research blueprint's instrument-expansion phase numbering.

## Phase 8.2 — responsive web shell implemented; native acceptance open

Shared React/TypeScript/Vite/Tailwind app: customer/root navigation, phone bottom
navigation, tablet rail, desktop sidebar, account detail, trade filters, sample
pricing calculator, role-specific incident/directory views. Signed-in sessions
show only owned PostgreSQL metadata, with empty states instead of fictional profit.
Explicit /preview/customer and /preview/root routes contain labelled fixtures only.
No account connection, payment, or execution buttons can submit broker operations.

Evidence: production build and5 frontend unit tests passed;4 Chromium journeys
passed across360/390/768/1024/1440px, including account drill-down/back, trade
filters, customer/root navigation, real login/logout and cross-user isolation,
network error/retry. Browser testing found and fixed missing accessible names on
the tablet icon-only navigation. Fixture creation was moved before Playwright's
loop to fix the test harness's synchronous DB context failure. Integrated browser
also navigated Accounts/details/More/Subscription and verified5slots => $200.
Screenshots/traces are ignored in frontend/test-results. Local fixture preview
was visually inspected; it is not a report of real trading performance.

Capacitor Android project generation and asset sync passed. Android SDK/JDK/emulator
are unavailable: native execution/back/keyboard acceptance is BLOCKED. iOS also
needs macOS/Xcode. Native auth, deep links, full tablet master/detail and mobile
filter-sheet refinements remain open; web tests do not count as native passes.
Build-tool audit found4moderate dependency findings; a scoped rimraf->glob14.0.3
override removed them. npm audit now0; build and Capacitor sync passed with override.

Phase8.2 is PARTIAL, not a completed native app. Independent8.3 billing foundation
can proceed without those device/layout checks; no trading/ML changes are needed.

## Phase 8.3 — billing core and owner/customer workflows

Implemented versioned per-account/bundle packages, configurable default trial and
paid grace policy, trial grants/extensions, invoices, interval-based grace,
remaining-service renewal, root approval/direct grants and append-only service
records. Customer requests cannot grant access. Root may grant without a request;
expected revision prevents duplicate trial extensions, including expired trials.
The framework admin is now root-only even for ordinary staff accounts.

Paid example: Oct12 -> Nov12; grace extended through Nov27; pay Nov20 -> Dec12;
pay Dec1 after suspension -> Dec16. If a root grant resumes access after a gap,
actual access intervals exclude the gap from consumed service. Calendar anchors
preserve month31 and original wall time through DST; post-suspension renewal uses
the documented resumed-expiry anchor. Payments are synthetic internal tests only.
No external provider, card processing or public settlement endpoint is connected.

Evidence: 51-test combined suite passed before the final direct-grant/admin
hardening. Final regression:52PostgreSQL-backed tests passed in95.6s, including8actual
Chromium journeys. Frontend
build and5unit tests passed. Browser coverage includes package creation/reload,
trial grant, customer request, root approval and direct extension.
A broad test label initially discovered the repository test directory; stopped
that run and changed manage.py to bound discovery to web/. No trading or ML code
was modified. An overlapping test invocation correctly refused the occupied test
DB; subsequent tests run sequentially. Root admin import ordering and select
accessible labels were corrected from observed startup/browser failures.

Remaining: automatic invoice/entitlement worker integration, real payment provider,
capacity enforcement, MFA/email/reset, report ingestion and runtime connection.
Mid-cycle proration/refunds/payment terms still need owner/provider decisions.

## Phase8.2 web refinements complete

Phone filter sheet and tablet account master/detail built and tested.
7workspace browser journeys passed in40.9s; production build passed.
Native device/auth acceptance still blocked by missing tooling; no native-pass claim.

## Phase 8.4 -- account capacity and entitlement registration

Implemented draft account registration with active trial/paid/grace checks,
subscription-row locking, idempotent request IDs and unique HMAC account identity.
Five concurrent requests for four slots admit exactly four accounts. Customer
input cannot supply another owner, risk configuration or broker password. Raw
account numbers are discarded after masking/fingerprinting. This registers
metadata only: broker ownership verification and encrypted credentials remain open.

Evidence: 63 PostgreSQL-backed tests passed in 102.5 seconds, including nine
Chromium journeys; five frontend unit tests, production build and dependency audit
passed. Coverage includes exact expiry, occupied capacity, concurrent submissions,
repeated/changed requests, cross-owner duplicates, forbidden fields, and browser
registration followed by a capacity rejection. No orders or broker connection.

The dedicated WEB_ACCOUNT_FINGERPRINT_KEY is generated in the isolated local env.
Do not rotate it without a fingerprint migration. Real payment provider/webhook,
automatic invoices and worker-side entitlement enforcement remain open. Provider
country/currency question sent; independent report work can proceed while pending.

## Phase 8.5 -- reporting and diagnostic read models

Implemented typed append-only accounting/diagnostic records, per-account source
idempotency, arrival timestamps, currency-separated totals and cashflow separation.
Customers can filter/download only their reports; root can read the fleet.
Controller status uses event chronology and marks evidence older than 120 seconds
unknown; the page refreshes every 30 seconds. No observation means unknown.
Structured diagnostic fields reject raw log/credential payloads. There is no
public ingest or execution endpoint, and no actual broker history was accessed.

Evidence: 81 PostgreSQL-backed tests passed in 112.2 seconds, including ten Chromium
journeys. Five frontend unit tests and production build passed. The first report
browser run exposed an ambiguous accessible label on the origin selector after
CSV download; fixed and rerun successfully. Tests cover currencies, entry costs,
partial accounting records, deposits, export formula escaping, private access,
concurrent duplicates, changed evidence, exact UTC windows and stale/out-of-order
observations. Mobile report layout screenshot inspected locally.

Actual broker ingestion, complete trade/group reconciliation, correction workflow,
incident traces with verified redaction and production retention remain open.
Application-level immutability is not database-admin tamper protection. No claim
that imported accounting rows equal completed signal trades or accepted profit.
Next independent work: Phase 8.6 durable command/lease contracts with a fake adapter;
the running demo remains isolated, and dashboard execution controls stay disabled.

## Phase 8.6 -- durable operation contracts with fake broker

Implemented root-only idempotent command batches, a latched global entry block,
account leases with increasing fencing epochs, dispatch intents, acknowledgements
and transition history. Close-all simulation cancels pending orders and closes
manual plus bot positions. Lost acknowledgements and process death after dispatch
become uncertain; they are not resent. Fresh flat evidence resolves an uncertain
simulated close without another close request. Another account can keep working.
Reconciliation records exposure counts and does not clear the stop latch.

There is no real worker or public submission path. The runner accepts only the
exact in-memory FakeBroker type; no MT5/network adapter can be plugged into it.
Root sees read-only operation history; customer API calls are denied and root
POST returns 503. No current controller, broker state, risk or ML data was touched.

Evidence: all 14 operation unit/integration tests passed. The initial combined
24-test run passed 23 and found an overly broad browser locator matching two
account rows. Scoped it to the expanded row; the 15-test targeted rerun passed
(14 operation cases and the browser journey). Other nine browser journeys passed
in the first run. Frontend build and five unit tests passed. Full cumulative
regression will run again for the local acceptance checkpoint.

Remaining: authenticated actual workers, per-send gateway fencing and entitlement
checks, start/resume/restart approval/reconciliation paths, queue dispatch,
real close-all fill races and broker acceptance. Simulation contracts do not
prove network exactly-once execution or certify the current trading engine.
Next independent step: Phase 8.7 isolated database backup/restore drill and
release-readiness diagnostics, without deployment or controller changes.

## Phase 8.7 -- local recovery and release diagnostics

Added product_backup create/verify, restricted to DEBUG local product databases
on 127.0.0.1:55438. Exported PostgreSQL snapshots align table-count/migration
manifests with pg_dump. Signed manifests and SHA-256 reject altered archives.
Verification always creates a new random restore_check_product database and
removes only that database; it cannot select or overwrite an existing database.
Passwords stay out of subprocess arguments and diagnostic output.

Operator drill actually run: BACKUP_CREATED then RESTORE_CHECK_PASSED; 26 table
counts and 27 migration records matched. Temporary restore DB removed. Archive
is private and ignored under data/product_platform/backups. This is a local
logical recovery drill, not encrypted off-site backup or production PITR.

Readiness CLI and root Help & status display explicit blockers. No empty heartbeat
or development configuration is presented as release success. Nine targeted tests
passed (eight backend/guard checks and one browser journey); frontend build and
five unit tests passed. A test mock initially overwrote Django's connection guard
and failed teardown; patched the module dependency instead, then reran cleanly.

Remaining: target hosting/budget, TLS/deployment, MFA/verified identity/recovery,
encrypted off-site backup/secrets custody/retention, restore application journeys,
alert delivery and production failure drills. No deployment or controller action.
References: PostgreSQL 18 pg_dump and pg_restore documentation for snapshot export
and single-transaction restore; these are local implementation mechanisms only.

## Phase 8.8 -- local cumulative acceptance checkpoint

107 tests passed in 129.6 seconds, including 13 Chromium journeys and a synthetic
cross-module lifecycle. Five frontend tests, build, npm audit (0), pip check,
migration drift check and Android asset sync passed. Added landscape/short-screen
navigation and expired-session checks; sidebar now scrolls on short screens.
No native execution, external payment or broker acceptance claimed. Full evidence
and remaining gates: product_platform_acceptance_20261101.md.

## Identity hardening follow-up (8.1 / 8.7): owner MFA

Implemented encrypted TOTP enrollment, verification with persistent replay and
failure protection, version-bound privileged sessions, root-only local enrollment
and audited lost-device reset. Both the API login and Django admin enforce MFA;
admin password attempts also have shared DB rate limits. Production cannot disable
root MFA through the development flag. Secrets/codes are not stored in audit logs.
Only synthetic owners were enrolled during tests; real owner setup is still yours.

Final combined regression: 121 tests passed in 162.9 seconds, including 14 browser
journeys and concurrent OTP replay testing. Frontend build and five unit tests
passed. Fresh local restore passed with 28 tables and 28 migration records.
Existing baseline tests explicitly disable MFA only inside their test contexts;
dedicated MFA tests and real runtime default enforce it. No trading/ML changes.

WEB_MFA_ENCRYPTION_KEY is generated privately in web/.env; keep it stable and
recoverable separately from DB backups. The root_mfa command prints a private
setup key only to the operator who invokes it; never share it. Setup/recovery
commands and limitations are in product_platform_commands.md. Customer email
verification/password recovery and actual email delivery remain open.

## Customer identity follow-up (8.1 / 8.7)

Customer registration, email verification/resend and password recovery now work locally with CSRF, expiry, single-use tokens, throttling and fixed-origin links. Verification requires the registration password; reset invalidates old sessions. Neither flow grants a subscription or trading access. Sixteen backend tests and one complete Chromium registration/recovery journey passed (17 total). Real email delivery remains disabled pending SMTP setup and delivery acceptance. Demo trading, risk settings and ML were not changed.

## Renewal maintenance (8.3 / 8.7)

Added bounded, repeatable billing_tick renewal processing, with subscription locks and payment-period rechecks. Fixed delayed invoice creation retroactively consuming grace days that were never available. All 41 billing/backend/browser checks passed, including concurrent jobs, late payment accounting and customer invoice display. Five frontend tests, production build and Android asset sync also passed. No payment, message or order is sent; no scheduler was installed. Browser identity pages now explicitly suppress referrers.
