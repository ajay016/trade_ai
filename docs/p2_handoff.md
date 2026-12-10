Final November 10 check, 18:02:13 Dhaka: the tested fix is loaded into a new managed host; all three original workers are Listening for signals, publisher alive, all accounts flat. Saved risk hashes and lot overrides/revisions are unchanged.

## November 10 — extended gateway recovery repaired

November 10 continuation: [extended outage repair and test results](product_extended_recovery_20261110.md). The three-minute isolated gateway test reproduced a restart-budget defect, then passed on both Exness and IC Markets after repair. Known gateway outages now wait 60 seconds between read-only recovery attempts without consuming the crash budget; uncertain broker effects still block. No test orders were sent. Risk/lot rules and ML unchanged; no new environment variables.

Existing **8.6e-f / 8.8c**: 91 controller/native/runtime regressions and 54 isolated PostgreSQL supervisor/recovery/status tests passed, plus three final acceptance-proof predicates (overlap). The Accounts status now distinguishes Waiting for gateway and Waiting for MT5 from Listening. The latter fixes a live worker being incorrectly shown as ready during a broker-read outage. Tested lost SL/TP/close replies are reconciled without duplicate sends; unproven effects remain blocked.

**Local PC left:** actual favorable-price SL-to-entry, actual broker/network outage and uncertain native response evidence, fresh-terminal retry (8.6e-f/8.8c), historical attribution/message audit (8.5e/2.1-2.2), sustained representative capacity (8.6g). Partial manual volume reductions still require reconciliation. The owner plans clean manual account onboarding tonight; no accounts or terminals were deleted in this continuation. **Live server:** deployment/security/recovery/load (8.7c-f/8.8d-e). **Payment + email:** production Whop/crypto/billing/sender acceptance (8.4d/g/8.3g). No new product phases.

## November 10 — manual coexistence and natural-fill acceptance

November 10, 16:26:42 Dhaka: [manual trading, cashflow and natural-fill recovery](product_cashflow_natural_acceptance_20261110.md). All three account workers are Listening for signals with the tested cashflow fix loaded; final broker checks found no open positions or pending orders. Risk/lot settings unchanged. Actual natural fills and 30-second isolated gateway recovery passed on both brokers; favorable-price SL-to-entry remains unproven. No new environment variables. Earlier runtime observations below are historical.

Existing **8.6e-f / 8.8c**: product workers reconcile verified plain balance cashflows without treating withdrawals as losses or resetting loss anchors; zero-net manual activity still accounts for gross losses. Full manual bot-allocation closes are covered; partial manual reductions still require reconciliation. Bounded initial terminal IPC retry and correct profiled-worker failure exit codes implemented. 227 regression and 81 isolated PostgreSQL product tests passed; final focused 28 tests passed (overlapping). Actual tests lost Exness $28.12 and IC Markets $9.13 in demo balance, all test positions closed and evidence reconciled. The customer account received no test orders. No real orders or actual cash transfers.

**Local PC left:** favorable-price SL-to-entry, fresh attach-retry broker verification, longer broker/network outage and uncertain-result acceptance (8.6e-f/8.8c), historical report/message audit (8.5e/2.1-2.2), representative sustained capacity (8.6g). **Live server:** selected host/domain and deployed recovery/security/load (8.7c-f/8.8d-e). **Payment + email:** Whop/crypto and production billing/sender acceptance (8.4d/g/8.3g). No new phases; ML unchanged.

## November 10 — first-group targeting and pending replacement passed

November 10, 15:44 Dhaka: [ordinal targeting and actual pending replacement](product_ordinal_replacement_20261110.md). All three workers are Listening for signals with tested code loaded. Exness and IC Markets pending replacement, old-reference isolation and final cancellation passed; no filled trades or realized P&L in this test. Risk/lot settings and ML unchanged. No new environment variables.

Existing 8.6c.3c: first BUY/SELL group selection uses causal source order and verified overlap history; closed/skipped/deleted or ambiguous originals never promote a survivor. Later details remain aliases. Existing actual-entry-or-better and five-minute deadline are preserved. 249 native/controller tests and seven acceptance predicate tests passed. The retained 2,620-revision corpus contains one recognized ordinal instruction; this is syntax evidence, not retrospective execution proof.

8.8c/8.6e-f actual run acceptance_demo_20261110_093925_555858 used fresh isolated profiles and the isolated DB, with existing Exness0.03/IC0.01 lot rules selected by current equity. All four pending attempts per broker were canceled; no fills. Restored owner workers and reloaded customer worker; all three Listening at15:44Dhaka. Private logs remain under data/product_platform/acceptance/.

[Remaining work](product_remaining_work.md): natural pending fills, favorable-price break-even, longer outage/uncertain-result acceptance (8.6e-f/8.8c), historical report and trading-day evidence (8.5e/2.1-2.2), sustained capacity(8.6g). No additional specific implementation gap is currently listed for the reviewed sequences; acceptance failures can require fixes. Deployment and Whop/crypto/email await host/domain.

## November 10 — actual pending recovery and compound management

November 10, 15:08 Dhaka: [actual broker results and recovered workers](product_recovery_pending_acceptance_20261110.md). Both Exness halts were reconciled; all three workers are Listening for signals with tested code loaded. Both brokers passed pending placement/cancellation, independent worker recovery and subsequent market-pair TP1/TP2 closes. Break-even was not demonstrated in that run. All accounts were flat; risk/lot rules unchanged. No new environment variables. Earlier dated runtime observations below are historical.

Existing phases 8.6c.3c / 8.6e-f / 8.8c: added side SL plus entry-band/actual-fill conditional close, reviewed break-even typo, native pending-expiry clock conversion, definitive 10022 rejection handling, surviving-allocation cancellation and mixed test-deal proof import. Demo test market losses: Exness $64.54, IC Markets $50.04, using unchanged 0.03/0.02 lots per allocation. This is execution evidence, not profit validation.

302 combined native/controller tests and 64 isolated product tests passed; exact commands are in the linked report. Private evidence stays under data/product_platform/acceptance/. [Remaining work by original phase and category](product_remaining_work.md): ordinal target implementation, actual pending fill/replacement and favorable break-even, long outage acceptance, historical evidence/report audit and sustained capacity. Deployment and Whop/crypto/email remain external. ML unchanged.

## November 10 — pending replacement, message targeting and monitoring recovery

Existing phases **8.6c.3c / 8.6e–f / 8.8c**: implemented exact pending replacement after confirmed cancellation, fill-race/duplicate protection, explicit price-targeted closes and break-even, priced EXTRA and SL-before-entry sequencing. Account-read outages during runner protection and group reconciliation now use bounded retry; uncertain sends remain blocked.

Validation: **386 broad native tests, 95 focused follow-up tests (overlapping coverage), 64 isolated product tests passed**. Retained language check: 2,264 revisions, five additional messages recognized. No broker orders or trading-service changes. At 13:10 Dhaka, IC Markets was listening; both Exness workers needed reconciliation after saved overnight stops. All three accounts were flat. New code is not yet loaded into existing workers. Risk/lot settings match the preceding verified snapshot; ML unchanged.

[Detailed results, limitations, panel recovery steps and test commands](product_pending_target_recovery_20261110.md). [Current checklist by Local PC / Live server / Payment + email](product_remaining_work.md).

Next implementation: remaining ordinal and compound conditional targets. Next operational acceptance: controlled code load, saved Exness halt reconciliation, actual pending/recovery sequences. Historical report audit and sustained capacity tests remain; deployment and payment/email remain external. No new environment variables or migrations.

## November 10 — loaded repair and remaining evidence

[Current recovery/reporting continuation](product_reload_reporting_20261110.md). Approved three-worker reload preserved six open positions, exact protection and policy hashes. Actual later Exness signal: overlapping pair filled, TP1 closed, runner SL-to-entry confirmed; IC/customer kept existing margin rejection and wrong-target protection. No synthetic order tests while accounts occupied. 94 native/sequence/audit tests and175 isolated reporting/browser tests passed. Reporting corrections recovered missing history; ML unchanged.

Retained nine-day audit is not full trading acceptance:569 actionable/review messages,271 missing retained live receipt,14 reviewed messages without current executable intent. Pending-contract replacement and compound/ordinal/price-target support are still implementation work; ambiguous/malformed statements must not be guessed. Preserve original phase numbers and make this distinction in future handoffs.

# P2 continuation handoff

<!-- product-controller-reports-20261102-start -->
Product 8.5c owner workspace reporting implemented and exercised: 1,421 saved controller evidence records, replay 0 duplicates, 222 source files unchanged. No trading lifecycle/risk/ML changes. Stale saved status is unknown current state; recovery and retained halt reasons remain separate. Docs/product_controller_reporting_20261102.md records tests, artifacts and limitations. Next product 8.5d automatic/incremental reporting; 8.5e attribution still partial.
Final product regression: 239 tests passed in 164.608 seconds, including 14 browser journeys.
<!-- product-controller-reports-20261102-end -->

<!-- product-broker-reports-20261102-start -->
Product 8.5b now imports actual read-only MT5 balances/positions/history into platformowner dashboard.177 source rows imported, duplicate replay and overlapping recapture add 0 deals; captured totals independently matched.222 tests passed,13 browser journeys. No controller/order/risk/ML actions. Owner MFA setup remains user-private. Next 8.5c controller logs/heartbeat. Evidence/commands: docs/product_broker_reporting_20261102.md and docs/product_platform_commands.md.
<!-- product-broker-reports-20261102-end -->


<!-- native-android-roadmap-20261102-start -->
Product roadmap now uses native Android Studio/Kotlin/Compose, not Capacitor. Full current Phase8 lettered status table: docs/p2_product_platform_plan.md section10. Next8.5b read-only source ingestion; real worker and production gates remain pending.196local tests are the previous verified result, not a new trading acceptance claim. Documentation only; demo/risk/ML unchanged.
<!-- native-android-roadmap-20261102-end -->


<!-- product-django-final-20261102-start -->
## Product website checkpoint — 2026-11-02

Django templates now replace React; homepage at http://localhost:8000/. Existing customer/root features preserved and browser-tested. Optional HMAC FastAPI interface is disabled and simulated-only. Final196tests passed, including12browser and19HMAC cases; local5432 backup/restore matched36tables/32migrations. No demo controller/risk/ML changes. See product_django_migration_20261102.md and product_platform_commands.md. Product8.2a-d/local8.3-8.8 complete; real worker/mail/payment/hosting/native acceptance still pending; no new claim about P2 trading acceptance.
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

This is product Phase 8.4, not Telegram execution or ML training. Existing trading acceptance evidence remains separate.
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
## November 1: subscription product planning

Full plan docs/p2_product_platform_plan.md; UI concept docs/ui/p2_product_dashboard_concept.html.
Phase8.1–8.8 are planned; next8.1Django/PostgreSQL/custom accounts.User/tenant isolation.
Do not implement billing's post-graceDec1date branch or assume stop-all liquidation
until owner clarifies the two questions. Default suggested protective management
continues after entitlement expiry; customers get no stop/start controls. No
trading/account/risk changes, migrations or tests of live payments. Browser file
navigation was policy-blocked, so only static concept/date checks are claimed.
Existing Phase2acceptance, Phase7MetaApi migration and Phase9live gates remain.
<!-- product-platform-20261101-end -->

## October 29: eight-day Telegram message audit and reviewed-language repairs

Audited the eight UTC activity dates October 20–23 and 26–29 from frozen local
records (refreshed snapshot 17:41:24 UTC; today partial): 1,464 retained
messages/2,020 revisions, 518 actionable-or-review messages; 248 have live receipts,
270 history-only. Native saved evidence records 109 filled allocations/56 groups.
Four filled groups lack a retained source in the selected set. These are not
8 accepted uninterrupted days. Current grammar recognition is not historical
execution. Complete Telegram server history/atomic cross-ledger coverage is not
certified; do not silently score missing records as successful trades.

Implemented grammar 11 / parser 1.4.4 reviewed OPEN/EXTRA/hedge, stop/close/TP variants,
short-entry dependency boundary repair, and explicitly replied SELL LIMIT removal
with side-conflict protection. A TP claim/size annotation no longer makes an
otherwise confirmed management action report PARTIAL_OR_BLOCKED; real rejects
and unresolved executable operations remain blocked. 75 actionable/review wordings newly recognized
(42 had live receipts); this is not 75 executed/recovered trades. Private per-message
notes, broker evidence and HTML stay in ignored data/p2/reports/eight_day_audit/.
See [full findings, limits and reproducible commands](p2_eight_day_message_audit.md).

Phase 2.3a/b/c/f repairs; Phase 2.1–2.2 acceptance remains open. Remaining 15 reviewed
cases include pending contract replacement, compound SL+entry, priced/ordinal
references, ambiguous fragments and invalid provider geometry. Next engineering:
guarded pending replacement and compound operation sequencing with exact targeting.
No blanket completion claim. ML stays with the other chat; MetaApi follows acceptance.

Controller kept running; no stop/start/restart/resume, no real test orders, no
risk/approval changes. Confirmed same session and settings digest on read-only
status. Running process remains grammar 10 / parser 1.4.3 until owner-authorized
restart. Do not deploy/restart automatically. No .env.example changes required.

Validation: 466 distinct automated tests passed (463 broad plus 115 affected
rerun including 3 new tests). All 1,464 retained messages processed in fake daily
streams: 6 without halts, 2 with expected negative-synthetic-equity order pauses;
subsequent messages still recorded. Zero real test orders. Detailed evidence and
limits are in the audit document; these are not 8 operational passes.

<!-- eight-day-audit-update-end -->

## October 29: recent demo trading-day count checked

Read saved native execution ledger and acceptance reports only. Confirmed fills
occurred on eight UTC session dates in the current recent trial: October 20, 21,
22, 23, 26, 27, 28 and 29. This is seven earlier dates plus today as the eighth
activity date, not eight accepted uninterrupted/full trading days. Keep UTC session
dates consistent with the previous five-date audit; overnight Dhaka fills must
not be counted as a separate extra session. Older September/October fills exist
but are outside this recent trial count.

The acceptance_current report is stale: generated October 20 and has one sampled
date. It does not substantiate a current formal pass count. Two more activity dates
reach ten, but final acceptance still requires reviewing failures, gaps and fixes;
previous failure days remain valid test evidence rather than disappearing/resetting.
No MT5 connection, order, controller control, settings edit or code/test change.

## October 29: execution isolation and edited NEW delivery repair

Current Telegram scope: Phase 2.3e/f reliability. TP-only differences on previously
verified owned positions become explicit warnings with unchanged SL/volume/identity.
Uncertain execution pauses orders while Telegram collection continues. NEW messages
already edited on first arrival are admitted through existing chronology/revision
checks, fixing today's timely EXTRA rejection. Original risk settings are unchanged.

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
Read-only MT5 verification: two existing SELL positions confirmed, zero pending,
zero orders/modifications. Details: [repair](p2_execution_isolation.md).
The ten-day operational gate is still outstanding; paused collection is not healthy
trading. ML remains in the other chat. Do not claim all future messages are covered.

<!-- execution-isolation-update-end -->

## October 29 21:00 Dhaka: new halt diagnosed as unexplained TP mismatch

Inspected current saved failure, error log, execution/management ledgers, relevant
channel journal sequence, and native MT5 position/order/deal history (read only).
Controller started 09:46:59 Dhaka and halted 20:14:31 (last heartbeat20:14:32)
with P2_DEMO_POSITION_PROTECTION_MISMATCH. A SELL TP1 allocation originally
requested TP4016.488; original native order history agrees. The current native
position has TP4015.923, with SL4041.488 unchanged and volume0.02 unchanged.
No management action for that allocation and no matching modification in the
local terminal log. Origin of TP change is NOT established; do not blame owner,
broker or another program without evidence. This is not a failed SL modification.
Another runner's SL-to-entry was confirmed20:12:41 with native10009 before the halt.
Read-only native check20:59:08 found2openpositions and0pendingorders. No recovery,
restart, orders, protection edits, risk/config edits or runtime code changes.

Private evidence: data/p2/reports/protection_mismatch_20261029_audit.json and
protection_mismatch_20261029_native.json (latter includes local terminal evidence;
keep ignored/local). Global reconciliation currently halts on unexplained SL or TP
drift. Next design decision: handling owner/external edits to bot-owned protection
without stopping message ingestion, while retaining exact ownership and risk checks.
Do not silently adopt unexplained TP values or overwrite current broker targets.
Prior145tests cover the rejected-SLTP repair, not native provenance for this mismatch.


## October 29 09:45 Dhaka: saved management halt reconciled, trading left stopped

Owner reported startup blocked by the previous P2_MANAGEMENT_UNCONFIRMED halt.
Ran the existing read-only p2_demo_run resume command with the configured MT5
terminal. It returned P2_DEMO_RESTART_CHECK_PASSED at 03:45:53 UTC (09:45:53 Dhaka):
balance/equity 448.19 USD, zero open positions, zero pending orders, reservations
RECONCILED, zero orders sent. The old halt was cleared after flat reconciliation.
No controller start/restart, native order, risk change, runtime edit or new tests.
The next operator action is the normal run command, followed by status in another
terminal. The prior retry patch remains backed by its 145 fake-broker tests; this
recovery does not establish live retry effectiveness or completed operational acceptance.


## October 29: rejected SLTP retry repair (Phase 2.3e/f)

Implemented exact-position proof for rejected SLTP changes, bounded three-send dispatches,
persisted RETRY_PENDING/backoff, fresh preflight on every retry, runner heartbeat recovery
and same-session channel retry within the original deadline. Newer actions supersede
old retries; uncertainty/close behavior remains conservative. Risk settings, current
halt, trading process and ML untouched. See [repair and tests](p2_management_retry.md).

Final validation: 145 fake-broker/controller regression tests passed (0 failures/errors);
log data/p2/management_retry_final.log. Native behavior after deployment is not yet observed.
The saved incident halt remains untouched; no claim of complete operational acceptance.


## October 29: hedge missed because controller halted before publication

Read saved status/journal/native-management and fetched latest100VIP messages using
existing Telegram adapter under exclusive process.lock. Private separate history
only; no writes into live execution journal, no orders/recovery/restart/risk change.
Found exact OPEN GOLD SELLS LETS HEDGE at00:04:45Dhaka October29, KEEP GOLD BUYS
OPEN AND SELLS00:04:54, SELL4038 details00:05:39. Further OPEN AGAIN GOLD SELLS
00:15:50 and SELL4031 details00:16:31. All occurred after controller halt00:00:06.971.
Last saved live observation23:58:30October28; these new hedge instructions were
not received/processed by the controller. Do not describe this incident as a parser
rejection or group-cap rejection. Other historic parser gaps remain separate.

Fatal action: automatic runner MOVE_SL_TO_ENTRY at00:00:03, TP2 BUY entry4041.861,
targetSL4041.861/TP4060. MT5 returned10011 (installed SDK TRADE_RETCODE_ERROR).
Managed action stayed ATTEMPTED after bounded verification; _manage raised
P2_MANAGEMENT_UNCONFIRMED and persisted stop. Earlier group reconciliation diagnostic
was caught. Native server protection after halt not independently inspected here.

Next repair: management error outcome/confirmation handling and read-only recovery,
with no blind resubmission of uncertain changes; sequence tests must include SL
amendment failure followed by hedge messages, preservation of original BUY and correct
opposite-entry lineage. This analysis did not implement a fix or verify that exact
hedge wording would otherwise pass. Existing grammar/timeliness fixes remain pending.
Evidence:data/p2/reports/hedge_audit_20261029.json and hedge_history_20261029.json.
ML work untouched. Ten-day acceptance remains operational, not automatic pass.

## October 28: reconciliation halt recovered, controller left stopped

Owner reported startup P2_DEMO_RECONCILIATION_REQUIRED. Saved fatal event at
October27 20:32:16UTC/October28 02:32Dhaka originated in native_broker._snapshot_once
on UNKNOWN evidence; a subsequent AccountInfoUnavailable was logged. Original
exception did not preserve affected client/reason, so precise initial cause remains
unproven. Two previously filled SELL allocations became UNKNOWN during recovery.

First sandbox recovery timed out; desktop-access recovery connected but was blocked
by UNKNOWN evidence. Direct read-only exact-position broker history then verified
both affected0.02SELL allocations closed byTP: gross1.74 and35.71, no current
positions for either. A repeat native recovery succeeded09:57:16UTC/15:57Dhaka:
P2_DEMO_RESTART_CHECK_PASSED, balance/equity467.00,0positions,0pending,0orders sent,
reservations reconciled, saved halt cleared. No startup, liquidation or risk change.
This is successful recovery, NOT a code fix or proof the intermittent history
problem is eliminated. Possible availability/snapshot race needs reproduction;
do not assert order=0 on closing deals caused this. Preserve ledgers.

Private broker evidence:data/p2/reports/reconciliation_20261028_native.json;
recovery:data/p2/reports/demo_restart.json. No new automated tests or runtime edits.
Next Telegram maintenance: retain specific UNKNOWN reasons and test transient
history/position races with bounded read-only retries while never resending unknown
orders. Previously found message grammar/timeliness/pending amendments remain.
ML remains owned by other chat. Owner starts trading using existing run command.

## October 27 03:04 Dhaka: five recent execution dates; latest session stopped cleanly

Saved ledger confirms fills on UTC October20,21,22,23,26 in the current recent
trial: five trading dates with activity, not five accepted fault-free/full-day
observations. Overnight Dhaka October24/27 fills belong to those preceding UTC
sessions. Earlier September/October fills also exist. Acceptance_current report
is stale (generatedOctober20, old settings); do not claim formal5/10 acceptance.

Read-only status:STOPPED, stop_requested=true, last_error=null, engine halted=false.
Stop request20:58:06UTC October26 followed by final heartbeat20:58:07UTC
(02:58AM Dhaka October27). Latest start15:13UTC; earlier session09:05UTC. No saved
fatal crash found for the reviewed day; cannot identify who issued stop from this
record. Orders disabled.24 filled allocations/12 signal groups onUTC October26,
21 closed and3 still open in last saved reconciliation, not a fresh MT5 position check.

Six diagnostic events: one caught group exposure-change reconciliation error and
five exit-comparison report refresh failures. These were non-fatal; execution
continued. Day was not clean: earlier parser/timeliness misses plus later unparsed
Close around4020-4021 and Change sell limit to this... wording, and removed-context
entry blocking remain. Do not conflate commentary with actionable missed orders or
PARTIAL_OR_BLOCKED labels with failure of every contained amendment.

Evidence: data/p2/reports/session_check_20261027.json. No trading control, native
MT5 connection, settings change, ML work, code fix or tests performed. Next remains
Phase2.3e/f exact-sequence parser/admission/timeliness repairs and reporting diagnosis;
Phase2.1-2.2 acceptance evidence must be refreshed separately.

## October 26: running Telegram controller audit

Read-only status and saved journal/native/management ledgers inspected; no MT5
connection, process control, trading action, risk change or ML change. Session
started09:05UTC/15:05Dhaka; fresh connected heartbeat, orders enabled, no last_error.
Snapshot around14:09-14:14UTC records7 signal groups/14 allocations today,13 closed
and1 open. This is saved broker reconciliation evidence, not a separate broker query.

Not all instructions acted: OPEN NEW GOLD BUYS NOW, OPEN GOLD BUYS AGAIN NOW,
OPEN ALSO EXTRA GOLD BUYS NOW, CLOSE AT ENTRY in surrounding text, CLOSE FOR NOW
AND STAY READY, Close entry and Move sl to3984 one last time fell through as
MISSING_SIGNAL_ENVELOPE. BUY4009 at17:21Dhaka rejected distance2.174>2.00.
Several live messages received about1-2seconds after publication nevertheless
received NOT_FRESH_LIVE_MESSAGE; root cause needs tracing before calling them stale.
Deleted-context details also blocked. Do not treat all skips as deliberate or all
past tests as complete grammar coverage. Next: reproduce these exact new sequences,
trace grammar/admission/timeliness and targeting, repair confirmed defects without
replaying old commands or restarting the controller. Current request is an audit.

Automatic runner protection exists and worked: four MOVE_SL_TO_ENTRY actions
confirmed today. Latest runner entry3990.58 protected20:00:07Dhaka, before channel
reminder20:00:22; reminder returned ALREADY_PROTECTED. Trigger requires native TP1
closure or bot-confirmed early TP1 close, not a mere channel TP1 claim. Broker
preflight/confirmation still matters. No new tests run in this diagnostic turn.
Private snapshot: data/p2/reports/signal_audit_20261026/report.json.
Phase2.3e/f defects now evidenced; ten-day acceptance remains. ML stays other chat.

## October 25: Telegram ownership and next verification work

Owner assigns Telegram signal execution/reliability to this chat and ML market
prediction to another chat. Do not edit ML experiments, collectors or scheduled
tasks here without an explicit request. Preserve concurrent P1/ML changes.

Documentation review only: latest notes report fixes for explicit EXTRA after a
skipped parent, stale pre-send quote retries, verified partial-group admission,
deleted-source ownership and explicit SL-to-entry. Do not repeat superseded
incident notes as current confirmed defects. No current runtime/native account
check or new tests were performed in this review.

Remaining evidence gaps: ambiguous/missing references cannot safely be guessed;
the documented 780-message replay has only 160 reviewed expectations (620 are
unlabelled); several repaired sequences and manual/bot coexistence have synthetic
rather than actual broker acceptance evidence. Unknown sends require reconciliation,
not blind retry. Current owner capacity is THREE groups, not unlimited.

Next Telegram implementation: complete the message-to-broker outcome audit and
regression coverage using saved full sequences. Classify each actionable message
as recognized, correctly linked, attempted, broker-confirmed or blocked with an
exact reason; distinguish deliberate restrictions from defects. Independently
review expected actions/targets, including the unlabelled actionable messages;
fix reproducible defects found and test consecutive/overlapping OPEN/EXTRA,
later details, TP1 close -> entry stop -> TP2 close, pending orders, deletion,
duplicates, partial fills and disconnect/recovery. Preserve manual positions,
existing risk settings and ledgers. No controller start/restart or real orders
are authorized by this planning response. This is Phase 2.3e/f maintenance;
Phase 2.1-2.2 ten-day operational acceptance remains. MetaApi migration follows
that acceptance with separate tests. ML phases belong to the other chat.

## October 24: Windows Task Scheduler replaces Codex collection

Deleted the Codex heartbeat collect-mt5-ml-holdout-data. Installed and verified
Windows task TradeAI-ML-Holdout-aecf4c165c27 for the current Windows login, every
15 minutes and at login. Runs this project's pythonw.exe in its project directory,
InteractiveToken / LeastPrivilege, no password, no wake request, IgnoreNew for
parallel runs. Codex can be closed; collection uses no AI/API/Codex quota.
Windows must be signed in and awake, and MT5 connected for data reads.

Implemented p2_exit_holdout_task install/status/run/disable/enable/remove/work.
Task ownership checks prevent modifying unexpected actions. Worker keeps latest
and previous local logs, invokes the existing bounded tick, and disables this
research task on FINISHED/DISABLED. No training/evaluation or trading action added.
Research metadata and HTML now identify WINDOWS_TASK_SCHEDULER, not Codex.
.env.example and both broker presets are unchanged.

194 offline tests passed, including 14 new Windows task tests. Actual OS task
installation, start-on-demand run, disable and enable all succeeded. Task result 0;
first Windows-run collection added six empty intervals, 215 total through October
24 17:55 UTC / 23:55 Dhaka, zero ticks, no read error. Empty records are not ML
samples. All 29 captured trading/configuration files were byte-unchanged; saved
demo remains STOPPED / READY_TO_START, orders disabled, same settings digest.
Task left Ready/enabled. No demo controller start/restart or risk change occurred.

This remains Phase 4.2 acquisition. Next: automatic collection over the frozen
window, then one-time evaluation after November 7 06:00 Dhaka and acquisition
completion. Ten-day demo acceptance and later conditional ML shadow remain
separate. See p2_exit_holdout_auto.md for the Windows commands and limitations.

## October 24: automatic Phase 4.2 collection enabled

Implemented `p2_exit_holdout_auto` with tick/status/enable/disable commands.
A Codex chat schedule named Collect MT5 ML holdout data (id
collect-mt5-ml-holdout-data) is ACTIVE at 15-minute intervals. This is local
Codex scheduling, not a Windows service; the computer must be awake and Codex
running. Scheduled agent runs use Codex account usage. No trading start/restart,
risk changes, model training/evaluation or automatic halt clearing is authorized.

Each tick verifies the configured terminal executable is running, uses the
bounded collector with a repeated pre-initialize process check, and resumes its
existing checkpoint. Separate tick/download locks prevent duplicate collection.
MT5 absent -> WAITING_FOR_MT5; controller health failure -> BLOCKED; completed
window/budget -> disable collection, report once and pause the schedule. No future
labels are opened. Operator disable prevents later ticks from collecting; an
already-running bounded collection may finish. Models remain disabled in trading.

Verification: 180 research tests passed (14 new automatic-collection tests).
A real automatic tick completed successfully: four additional empty weekend pages,
209 total through October 24 17:25 UTC / 23:25 Dhaka, zero ticks, no errors.
Demo status remained STOPPED / READY_TO_START, orders disabled, one open position;
saved settings digest unchanged. Updated HTML explains the configured schedule
without changing the sealed evaluator/source hash. No broker orders were sent.

This is Phase 4.2 acquisition automation. Next remains collection over the reserved
window and one-time evaluation after November 7 06:00 Dhaka. Phase 5 ML shadow
remains conditional on results; ten-day operational demo acceptance is separate.
See [p2_exit_holdout_auto.md](p2_exit_holdout_auto.md) for controls and limitations.

## October 24 23:09 Dhaka: approved reconciliation and collection succeeded

Owner approved read-only reconciliation and collection, leaving demo trading stopped.
`p2_demo_run resume` returned P2_DEMO_RESTART_CHECK_PASSED at 17:09 UTC;
owned open exposure was reconciled and preserved, saved halt cleared, zero orders.
`p2_exit_holdout collect --batches 24` completed successfully with no read error.
205 checkpointed five-minute intervals cover October 24 00:00–17:05 UTC
(06:00–23:05 Dhaka). All 205 contain zero ticks and zero M1 candles, consistent
with the weekend closure; these are empty retrieval records, not ML samples.
Manifest/page integrity inspection passed. Collection state WAITING_FOR_CLOSED_PAGE,
no backlog at completion, last attempt FINISHED, no blocker. No new fits or evaluation.

Post-run saved demo state: STOPPED / READY_TO_START, orders disabled, last_error null,
one owned position preserved, no pending orders at reconciliation. Settings digest
matches the pre-run digest; risk settings were not changed. No controller start,
restart or trade modification was performed. Native MT5 connection and training
source identity were verified during collection; the status-only field
native_connection_verified=false describes that status call, not a failed download.

Next action remains periodic Phase 4.2 collection when new closed pages exist,
especially after gold trading resumes. No scheduler installed. The one-time
frozen evaluation remains pending until November 7 06:00 Dhaka and completed
collection; no profitable-model or readiness conclusion follows from empty pages.
No code changes or new automated tests in this operational run.

## October 24: Phase 4.2 collection operations and diagnostics

Implemented collector preflight and persistent attempt diagnostics in the CLI,
without changing frozen models, protocol, source bindings or evaluator code.
Status now shows closed pages due, readiness/blocker, last attempt, and whether
the evaluation window has ended. No scheduler is installed. Failure, interruption
and timeout preserve committed pages; only the collector's own child is stopped.
Worker failures retain their specific sanitized cause rather than only WORKER_FAILED.
Budget exhaustion returns without launching another worker.

Verification: 166 research tests passed, including 13 new orchestration tests.
Actual collect was attempted and blocked by P2_EXIT_EXTENSION_DEMO_NOT_HEALTHY.
At 09:42 UTC the saved report had zero pages/rows and 116 closed calendar pages
due (not 116 trade samples; the interval includes the weekend). Evaluation has
not started. MT5 was not visible; saved demo status was FAILED with
P2_MT5_ACCOUNT_INFO_UNAVAILABLE, heartbeat 03:44 UTC and one recorded open position.
This is not a current broker position check or proof of the underlying failure's
cause. Three-group capacity was present in that saved runtime status.
All 30 captured runtime/configuration files were unchanged after the commands.
No trading, native connection, restart, halt clearance or risk change occurred.

Phase 4.2 remains incomplete pending actual collection and its one-time evaluation
after November 7 06:00 Dhaka. Phase 3.1-3.2 and 4.1 remain complete for the bounded
experiment; 2.1-2.2 operational acceptance remains separate. Next action: restore
MT5 connectivity, owner-run read-only resume if needed, then collect while trading
can remain stopped. Do not bypass the existing health gate or open holdout labels
early. See [p2_exit_holdout_operations.md](p2_exit_holdout_operations.md).

## October 23: latest owner instruction sets THREE signal groups

This supersedes the immediately preceding unlimited-group request. Saved signed
capacity policy now has max_groups=3, effective NEXT_SESSION. Three groups normally
mean six automated trades (TP1 + TP2 per signal); partial/pending groups occupy slots.
A fourth group is rejected until capacity frees, never queued/replayed automatically.
Other sizing, equity90/SL32, funding, ownership and manual-trade rules are unchanged.
Repeated explicit linked children share the same total three-group capacity.

Implemented finite staged capacity, truthful status and protection against replacing
an already-adopted policy under a running controller. Existing active ledgers and
base approvals are untouched. No controller stop/restart and no orders sent.
Actual staging returned P2_GROUP_COUNT_LIMIT_STAGED / max_groups=3; settings and
base-approval hashes unchanged. Private audit: data/p2/reports/three_groups_staged.json.
68 offline tests passed, including three pairs/fourth rejection, close then new entry,
partial counting, repeated EXTRA, funding rejection, stage replacement and regressions.
Log: data/p2/three_group_tests.log. Phase 2.3e/f maintenance; ML/acceptance plan unchanged.

Stage command (already run): python -m trading_app.services.p2_group_capacity --max-groups 3
After the owner's next restart, status should show max_active_groups=3 and COUNT_LIMITED.
Focused test: python -m unittest discover -s tests -p test_p2_three_groups.py -v
See p2_project_start_commands.md and p2_group_capacity_deleted_linking.md.


## October 23: remove group count cap and repair deleted-source management

Owner authorized no numerical group cap, with existing equity/risk checks retained.
Implemented EQUITY_RISK_GROUP_CAPACITY_V1: staged signed policy, adopted only on the
next session into a new reservation generation preserving every exposure and ledger.
Repeated explicit linked children are risk-checked rather than count-limited; exact
parent/direction rules remain. Status reports max_active_groups=null and
EQUITY_AND_RISK_ONLY once adopted. Existing settings and approval hashes unchanged.

Deleted-source ownership now uses exact native requests plus Telegram tombstones,
without restoring text. Unrelated later details, explicit replies/reply chains and
side/basket close/SL/TP commands can manage verified owned allocations. Deleted
latest entries remain chronology barriers; ambiguous context cannot target older
survivors. Deleted executed rehearsal proof remains valid only with matching
signed account/settings proof and verified native fill/history. Manual trades
remain observation-only and count toward funding.

Verification: 315 combined offline tests passed (zero failures/errors), plus the
separate persisted staging-isolation test. Full receive-loop test kept four groups
(eight allocations) open, processed management and then accepted the next entry.
Includes pending orders, duplicate/wrong-target cases and failure recovery. These
use synthetic broker responses and incident wording/topology, not exact historical
fill replay or real test orders. Logs: data/p2/capacity_deleted_complete.log and
capacity_staging_test.log. No real orders or process restart were performed.

Operator action performed: saved P2_GROUP_COUNT_REMOVAL_STAGED, effective NEXT_SESSION.
Read-only saved status still showed the original CONNECTED_IDLE session and max2;
the current process has NOT loaded these fixes. Existing approval/settings hashes
were unchanged. Private staging audit: data/p2/reports/group_capacity_staged.json.
Owner-controlled restart is still required. Do not replay old missed signals.

Phase 2.3e/f reliability maintenance. Ten-day acceptance remains operational work;
Phase 3 ML stays offline; MetaApi follows acceptance with separate migration tests.
Ambiguous/removed entry contracts, unknown ownership, stale prices, broker rejects
and insufficient funding remain blockers. See p2_group_capacity_deleted_linking.md
and p2_project_start_commands.md for limitations and exact commands.


## October 23: consecutive entry after a verified partial group

The latest OPEN NEW message was recognized but rejected as
P2_GROUP_RECONCILIATION_REQUIRED because a prior known one-fill/one-unsent group
was OPEN_PARTIAL. Engine admission incorrectly treated all partials as unknown.
Added verified_unsent_partial: exact known skip proof, one matching FILLED native
attempt and current protected fill are required. Native risk/margin/group-slot
checks still run; no missing second allocation is backfilled. 132 regression tests
passed, followed by all five focused cases after the final uncertainty guard.

The inspected account already had two active groups, matching its saved maximum
of two. This repair does not make a third group eligible or change risk settings.
The later basket SL message was separately blocked by deleted-source binding,
which remains unresolved. The controller was not stopped/restarted, no real order
was sent by this work, and running code needs an owner-controlled restart.
Phase 2.3e/f maintenance; acceptance/ML plans unchanged. See
[p2_partial_admission.md](p2_partial_admission.md). Private evidence is in
`data/p2/reports/partial_admission_20261023.json`.


## October 23: remove first-fill slippage cancellation

Owner explicitly requested removal of the 0.10 post-fill rule that skipped TP2.
Engine.execute now logs confirmed adverse slippage and continues to the ordinary
second-allocation checks: actual first-fill protection/risk, fresh quote, original
deadline, entry distance and account funding. Numeric settings and approvals are
unchanged. Unknown sends are never retried, and legacy partial records are not
backfilled on restart. 120 offline regressions passed, including observed 0.119
slippage, OPEN NEW/EXTRA/details/closes, funding loss and second-order lost ack.

Code changed; running controller was NOT stopped or restarted and still needs an
owner-controlled restart to load it. No real orders sent by this work. Phase
2.3e/f maintenance; missing/deleted-source isolation remains a separate unresolved
binding issue. Ten-day acceptance and ML work are unchanged. See
[p2_slippage_continuation.md](p2_slippage_continuation.md).


## October 23: latest OPEN NEW SELL investigation

Read-only journal/native/engine inspection confirmed this wording was recognized
and one allocation filled. The second allocation was deliberately left unsent
because actual adverse slippage exceeded the unchanged saved 0.10 threshold.
This was partial execution, not a parser miss or controller crash. The separate
2.00 entry-distance limit was not the rejection here.

The later details message was blocked by P2_BINDING_SOURCE_UNAVAILABLE: an earlier
still-open idea's source had a Telegram deletion notice, and global binding
requires source rows for every open idea. This source-isolation limitation remains
unfixed; do not claim all management is ready from a healthy heartbeat alone.
Controller remained connected with no last_error at inspection. No settings,
orders, process state or runtime code were changed. Next repair: isolate unrelated
missing/deleted-source context for explicitly linked management without recreating
deleted content or guessing targets; retain strict handling for ambiguous baskets.
Private incident evidence: data/p2/reports/open_new_sell_20261023.json.


## October 23: manual and automated demo coexistence

Owner confirmed the manual positions were opened after the earlier crash and
explicitly authorized observation-only coexistence. Implemented account-bound
manual exposure accounting, exact bot-only management, manual P/L reconciliation,
and recovery preserving verified owned/manual positions and pending orders.
Manual risk participates in existing funding and equity90/SL32 calculations;
lot tiers, risk settings and automated group limits are unchanged. Unknown manual
risk blocks new entry while owned closes/tightening remain available.

Verification: 225 regression tests passed, followed by 28 focused tests after
stronger same-symbol and between-allocation assertions. No real test orders sent.
Authorized observation policy saved; actual read-only resume returned
P2_DEMO_RESTART_CHECK_PASSED and cleared the halt. Controller remains STOPPED /
READY_TO_START, orders disabled. MT5 was already flat before this recovery and
remained flat afterward; no positions were closed or modified by this work.
Existing settings/approval file hashes are unchanged. Actual open-manual-position
preservation was tested with fake brokers, not demonstrated on today's now-flat
account. Private evidence stays under data/p2.

Phase 2.3e/f maintenance; ten-day operational acceptance and Phase 3 ML/holdout
work remain separate. Next: owner starts the controller and verifies its heartbeat;
observe manual/bot coexistence during demo operation. No automatic restart.
See [p2_manual_trade_coexistence.md](p2_manual_trade_coexistence.md) and
[p2_project_start_commands.md](p2_project_start_commands.md).


## October 23: resume with verified owned exposure

Fixed the startup deadlock where run refused a saved halt and resume required a
flat account. Recovery now preserves verified bot-owned positions and pending
orders while checking exact engine/native ownership, protection, coverage and
reservations. Uncertain submissions, unowned exposure and unfinished replacement
transactions still block. No automatic startup, risk change or liquidation.

157 recovery/account/pending/concurrency regressions passed, followed by all 10
focused recovery tests after the final adjustment. Actual no-order resume was
attempted; it is still blocked by P2_DEMO_RECOVERY_UNOWNED_EXPOSURE. The broker
contains positions outside this controller's ledger; ownership clarification is
pending. Do not describe the controller as ready or the halt as cleared.
See [p2_open_position_recovery.md](p2_open_position_recovery.md) and the updated
[p2_project_start_commands.md](p2_project_start_commands.md). This is Phase 2.3e/f
maintenance; ten-day acceptance and ML/holdout plans remain unchanged.


## October 23: stale-quote preflight recovery (Phase 2.3e/f)

OPEN/EXTRA now refresh after parent resolution and retry stale read-only checks
before entry intent. Unsent allocation checks also retry without repeating a
confirmed fill. Original deadlines and all approved risk settings remain in force;
unknown send outcomes still require reconciliation. See
[p2_stale_quote_retry.md](p2_stale_quote_retry.md) for tests, limits and commands.

No controller stop/restart or broker order was performed. The fix is on disk,
not loaded into the existing process. A read-only status check found a separate
saved ACCOUNT_MOVEMENTS_REQUIRE_RESUME halt with an old heartbeat; recovery was
not run. Phase 2.1-2.2 ten-day acceptance and Phase 3/4 research remain unchanged.

Verification: 320 tests passed across 17 suites, including 16 new stale-preflight
tests. Fake external adapters only; final log: data/p2/stale_verified_regression.log.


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


## P2 October 21: remaining workflow fixes verified

Fixed pending pre-send limit-race halts, pending-fill ownership, latest-entry
management binding and persisted reply aliases. Owner selected actual-entry-or-
better for AROUND ENTRY; explicit entry-stop directives survive unspecified TP
claims. Risk settings, .env and real trading process were not changed.
252 distinct regression tests passed. Full780-message pending-enabled replay:
128 fake allocations,100 message-time management requests,zero halted rows.
Pending14placed/6filled/8expired. Repaired16949 no-send rejection now permits
14 later allocations instead of blocking156 subsequent messages. Original
OPEN16269 still exhausts the existing3quote checks; nine parent references and
incomplete/conditional wording remain non-executable, with reasons documented.
Phase2.3f corrections verified;2.1-2.2 ten-day operational acceptance remains.
Phase3.2 protocol/data work and later Phase4 model evaluation remain separate.
No actual orders, account recovery or restart. Reload requires owner approval.
Details/results: [p2_remaining_workflow_fixes.md](p2_remaining_workflow_fixes.md).
Report:data/p2/reports/quote_retry_week_pending_diagnostic/index.html.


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

## October 20: Phase 3.2 tied-quote invariance study completed

Implemented and ran `python -m trading_app.services.p2_exit_ties` on the same72
broker-only setups. New separate dataset:312 decisions,281 resolved/31 censored
labels versus124/56/68 previously. All56 original resolved labels and features
preserved exactly. No sorting or guessed sequence:3,292 of5,815 conflicting groups
certified order invariant;2,523 conservatively blocked (full-window counts, not
trade losses). Original datasets/reports and saved demo settings hashes unchanged.

63 distinct tests passed (14 new,49 adjacent); real saved-data report inspected.
No MT5, Telegram, controller, orders, settings changes, fitting or P1 work.
Capacity:train pre/post30/17, validation11/6, evaluation10/5. Five of six floors
pass; post-TP1 evaluation remains5 short of10. NOT_READY is not a trading result.
Report:data/p2/reports/exit_ties/index.html. Details/commands/full phase status:
[p2_exit_ties.md](p2_exit_ties.md).

Next finite3.2 implementation: freeze one additional separate development block,
October14 00:10 toOctober20 00:10Dhaka, exclusive end; max1,728 five-minute pages,
5million ticks,100MiB. Keep prior splits and thresholds; no claim of untouched
final test. Count capacity once, then protocol/fitting if ready or INCONCLUSIVE
without automatic extension.2.1-2.2 operational acceptance remains independent.

## October 20: Phase 2.3f full P2 reliability verification

Owner requested thorough crash/continuation tests before demo observation.
Added five mixed lifecycle/fault tests: ten cycles /40 fake allocations, short
OPEN/details/EXTRA, targeted SL changes, TP1/runner/TP2 closes, restart/dedup and
subsequent entry; transient post-fill history failure, ticket-history fallback,
monitor outage recovery, and uncertain-second-fill halt without resend.

ACTUALLY RUN:1,512 distinct P2 tests passed after bounded/resumed execution and
targeted reruns; discovery cross-check found zero missing/unresolved cases.
Fixed one stale test assertion (acceptance version5 ->10). A test-temp location
caused a diagnostic-path assertion failure; isolated rerun passed all51 recorder
tests. No production execution defect was demonstrated; no runtime behavior,
risk setting or controller state changed. Saved settings hash unchanged.

Details/limits/commands: [p2_reliability_verification.md](p2_reliability_verification.md).
Evidence: data/p2/reliability_verified_summary.json and its five test logs.
Initial test folders nested under data/p2 routed injected error diagnostics into
application logs; preserve them but do not mistake test-time faults for orders.
Use normal system temp or data/reliability_test_temp for future test isolation.

2.3f gained regression evidence;2.1-2.2 actual ten-day acceptance still remains.
Unknown fills still intentionally halt rather than resend. Zero-crash/all-wording
coverage is not promised. Next research implementation remains3.2 tied-quote
ordering/outcome ambiguity; no new strategy or ML activation in this task.

## October 20: Phase 3.2 activity split and path-censor diagnosis

Implemented and ran the separate saved-file audit `python -m
trading_app.services.p2_exit_activity`. Details, full phase status and commands:
[p2_exit_activity.md](p2_exit_activity.md). Report:
`data/p2/reports/exit_activity/index.html`.

Actual result: 72 broker-only setups / 124 decision rows, NOT_READY. Availability
split increases validation nonempty pages from 34 to 380. Resolved independent
pre/post-TP1 setups: train9/6, validation3/4, evaluation3/1; floors remain10/5/10
per stage. Among56 CENSORED_PREFIX episodes, first defects were53 differing quotes
at the same millisecond and3 gaps over5seconds. These are not losing-trade counts
and do not establish bad broker data. No labels were changed.

31 tests passed (8 new plus adjacent capacity/dataset suites). Original v1 report,
source dataset report and saved demo settings hashes unchanged. Zero fits/orders;
no controller command or MT5 call. This is previously inspected development data,
not an untouched test. Next finite Phase3.2 package: investigate tied-quote order
and outcome invariance, test ambiguous entry/exit sequences, then publish a
separate versioned label/capacity result. Do not relax criteria to obtain a pass.
Phase2 operational acceptance continues separately; this does not enable ML.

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

## October 20, 18:16 Dhaka: missed 17:54 signal diagnosed (read-only)

VIP message17448 published11:54:52UTC, received11:54:52.720074UTC, correctly
parsed SELL4125-4126 / SL4143 / TP1 4122 / TP2 4110. Quote quality OK.
Saved demo_shadow blocker=P2_DEMO_COMBINED_RISK_LIMIT; decision REHEARSAL_REJECTED.
The owner-started controller still has legacy0.02/USD50 settings and grammar5;
new equity/provider-stop implementation and later repairs are not loaded/applied.
No Telegram delay or parser failure caused this particular rejection. No orders
were submitted for it. Native ledger has zero submission attempts on October20
Dhaka; last saved fill is October16. This is controller-ledger evidence, not a
fresh account-wide broker history query. Today's saved full-signal rejections:
4 old combined-risk-cap and2 entry-distance. Two short-call message IDs also
report P2_BINDING_SOURCE_UNAVAILABLE; this separate issue is not explained or
fixed by policy migration. Do not claim migration resolves every missed entry.
No controller stop/start/resume, migration, broker call or order was performed.
Owner activation instructions remain p2_demo_operator_guide.md. Next diagnosis:
source-binding failure for17431 and17452 without disturbing the running journal.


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

## October 20, 15:32 Dhaka: missed-entry diagnosis (read-only)

Controller status was CONNECTED_IDLE, heartbeat age 0.6s, no last_error,
no open/pending positions. It did not crash. Inspected current journal and code:
14:59:51 Dhaka message 17415 OPEN GOLD SELLS had MISSING_SIGNAL_ENVELOPE;
15:17:30 message 17416 was parsed as SELL 4122, TP1 4118, TP2 4100, SL 4139.
Received at 15:17:31.722826; same-cycle validation rejected P2_DEMO_ENTRY_DISTANCE.
Recorded bid/ask 4125.199/4125.439, quote age 0.856s. Current approved distance
2.00 and slippage buffer 0.10 imply checked SELL entry 4125.099 and distance
3.099. The current check is absolute distance; it also rejects a higher,
favourable SELL entry. REHEARSAL_REJECTED is the wrapper, not evidence of an
intentional first-signal sacrifice. At 15:28:48 OPEN EXTRA GOLD SELLS (17417)
also had MISSING_SIGNAL_ENVELOPE; 17418 JUST DO IT had NO_SUPPORTED_INSTRUCTION.
Workflow interpreter separately recognises 17415 as PRECURSOR and 17417 as ADD.
However, persist_ready calls initial-signal check_rows before workflow routing
while proof_valid is false; these short messages did not pass that entry gate.
This is a routing/eligibility limitation, not proof the workflow grammar cannot
recognise ADD. No new orders were submitted for these observations. Workflow
routing and favourable/adverse entry-distance policy need follow-up; do not
claim the existing controller follows every channel instruction. No runtime,
risk, approval, broker, restart or trading changes were made in this diagnosis.

## October 20: Phase3.1–3.2 source catch-up and exit capacity

Completed the original Oct4–14 Dhaka registered window:2880pages,1601715ticks,
25007562bytes,WINDOW_QUERIED. Added805290ticks; no date extension or re-registration.
Sandbox MT5 connection failed; bounded host read-only catch-up succeeded. No
trading stop/start/order/risk/.env/P1 change; no background collector left running.
Actual assembly:72 broker-only setups,124decisions,56resolved/68censored labels.
Capacity NOT_READY:resolved pre/post setups train10/7,validation0/1,evaluation4/2.
Fixed calendar validation is mostly weekend (34/576 nonempty pages);56 paths have
CENSORED_PREFIX. These are not VIP trade counts or account profits. No new fits.
Frozen capacity checks count independent episodes,not repeated rows; hash/causality
checks,full-horizon splits/embargoes and unknown labels preserved.23/23 tests pass.

Next existing3.2:market-activity-aware chronological protocol from availability
metadata plus censored-path diagnosis,without rewriting this v1 conclusion or
claiming untouched evaluation.4 fitting stays bounded and conditional on data;
previous four-fit run remains closed/no deployable edge.2.3a–f implemented;
2.1–2.2 actual demo observation continues;5–6 conditional,7hosting/API,8multi-user,
9real-money pending. Full commands/results: [p2_exit_capacity.md](p2_exit_capacity.md).

Final source-bound evidence:119/119 fixed cases,128/128 reviewed week expectations
(780total,652unlabelled,0halts),fingerprints matched. Final15:20Dhaka demo status
fresh/CONNECTED_IDLE/noerror;0.02allocation,2groups,USD50 cap unchanged.

## October 20: current-release observation window registered (Phase 2.1–2.2)

Implemented a separate signed prospective window in acceptance_current. Actual
registration: 2026-10-20 08:57:33.187234 UTC /14:57:33 Dhaka. Repeating begin and
normal controller restarts preserve the start/samples; no backdating/reset option.
Settings/policy/account changes require review; old release statuses earn no
health credit. Earlier results stay in acceptance_dynamic. Legacy open exposure
and account-wide integrity faults still block acceptance; no old fault was cleared.

Actual refresh14:59Dhaka: controller healthy and waiting for inline validation,
one sampled date (not a full day),0 new attempts/closed pairs,$0 new-window net,
no detected integrity issues,INSUFFICIENT_OBSERVATIONS. Repeated begin verified
old report files and signed window byte-for-byte unchanged. No MT5 inquiry,
trading start/stop, orders, risk/settings/.env/P1 changes. Watcher not left running.

Next: owner runs acceptance reporter with --current --watch beside the existing
controller; observe/reconcile10 active trading days and review rather than assume
success. 2.3a–f supported implementation complete;2.1–2.2 acceptance remains.
3 dataset quality, bounded4 follow-up, conditional5–6,7hosting/API,8multi-user,
9real-money release remain. No new prerequisites to start supported demo trading.
Commands/results: [p2_current_observation_window.md](p2_current_observation_window.md).

ACTUALLY RUN:56/56 focused tests,119/119 fixed workflow checks,128/128 reviewed
week expectations (780total/652unlabelled,0halts). Fake execution only.

## October 20: Phase 2.1–2.2 observation readiness corrected

The owner-started signal-risk-5 controller has a fresh heartbeat, connected
Telegram, good quotes and no error in the inspected saved status. No agent start,
stop, resume, broker call, order or risk/settings change occurred. Acceptance
reporting now recognizes READY_FOR_SIGNAL_VALIDATION while preserving
orders_enabled=false: the next eligible receipt can validate and execute in one
cycle. Old controller versions and stale/mismatched settings cannot earn that credit.

Actual refreshed report: one sampled date (not a complete test day); overall FAIL
still reflects the September30 window's DECISION_SETTINGS_MISMATCH and other
missing/legacy evidence. Five old completed pairs are not new-release results.
Do not clear old evidence or infer acceptance from a current healthy heartbeat.
Next remains actual 2.1–2.2 observation/reconciliation over 10 active trading days,
with release/settings-window separation before certification. 2.3a–f supported
implementation complete; 3 data quality, bounded 4 follow-up, conditional 5–6,
7 hosting, 8 multi-user and 9 real-money gates remain as documented.

Details, commands and test results: [p2_observation_readiness_20261020.md](p2_observation_readiness_20261020.md).

ACTUALLY RUN: 41/41 focused tests;119/119 fixed workflow cases;128/128 reviewed
week expectations (780 total,652 unlabelled),0 halt rows. Fake execution only.
Saved acceptance page refreshed; no trading/runtime policy changed.

## October 20: owner startup check — controller not running

Read-only host inspection found MT5 running but both Python processes belonged to
`lsp_server.py`, not the demo controller. Two status reads returned the unchanged
October16 13:19:53UTC failed snapshot (signal-risk-4); its account figures are historical.
The new October20 00:15:33 Dhaka diagnostic points to p2_demo_run.py:306: startup
refused the existing engine.stop marker before creating a worker. Saved restart
report remains October9; no new successful production resume is evidenced.
Next: owner runs resume, requires P2_DEMO_RESTART_CHECK_PASSED, then one run.
No resume/start, halt clearing, orders or risk/settings changes performed by this check.
Code readiness does not imply an active controller or current account health.

## October 19: first-signal correction — Phase 2.3f

**READY TO START DEMO TRADING for the supported signal workflow — Phase 2.3f is complete.**
Start only after saved-fault recovery returns P2_DEMO_RESTART_CHECK_PASSED.
The first eligible signal now validates and can execute in the same cycle.
Actual demo observation (2.1–2.2) remains; this is not a profitability claim.

ACTUALLY RUN: 463/463 affected regression tests passed (98.516s); fixed acceptance
119/119 passed; retained Oct12–16 replay processed780 messages,128/128 reviewed
expectations passed,652 unlabelled,0 halt rows. Counts overlap. Fake brokers and
invented quotes/receipts only; no actual orders or new trading-outcome conclusion.

The deliberate rehearsal-only first-signal return has been removed. The first
eligible fresh signal is validated and can execute in the same cycle, through
normal account, risk, quote, freshness and idempotency checks. Failed validation
sends nothing; later success does not replay an earlier rejected receipt.

Approved 0.02 per target, two-group capacity and USD50 aggregate gross-risk cap
are unchanged. No trading start, production resume, halt clearing, real orders,
MT5 connection, .env change or P1 work occurred in this correction.

Current commands and startup meaning: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
Implementation, final test evidence and phase table:
[p2_first_signal_completion_20261019.md](p2_first_signal_completion_20261019.md).
Earlier notices saying the first signal is deliberately sacrificed are superseded.

## October 19: approved workflow configured; owner start remains

**2.3e–2.3f supported-workflow implementation, offline checks and account
configuration are complete. No trading started or orders sent.** Owner approval
of overlap and 0.02 per target is already given; do not ask for it again.

Saved: 0.02 TP1 + 0.02 TP2 = 0.04 per signal; maximum 2 simultaneous groups; one
explicit linked child per original; unchanged USD50 account-wide gross-risk cap.
Close-before-entry verifies every required close target before the next complete
entry, including a recognized close prefix + full signal in one message. Failed
replacement does not poison later unrelated ideas. Unknown wording/references stay
blocked; no universal message-understanding or profitability claim.

ACTUALLY RUN: 432 affected regression tests passed (before the final dependency
scope refinement); final 110/110 fixed acceptance checks passed on current source,
including 16 dependency and 8 migration tests. Full retained Oct12–16 sequence:
780 messages, 128/128 reviewed expectations passed, 652 unlabelled, 0 halt rows.
Invented quotes/receipts, 4 fake entries and 2 fake management calls: plumbing evidence,
not historical profits, eligibility or complete comprehension. Counts overlap.

`configure-approved --lots-per-allocation 0.02 --max-groups 2` APPLIED at
22:35:34 Dhaka; post-migration read-only recovery PASSED 22:35:45 (16:35:45UTC).
Balance/equity 438.55, 0 positions / 0 pending. All 20 original order requests and account
anchors verified preserved. Signed local migration backup is ignored runtime data.
Original halt retained; no original resume/clear/start, broker order or .env edits.
The initial sandbox regression run hit an asyncio socketpair timeout; the bounded
outside-sandbox fake suite passed. P1 dirty work and recorded next step preserved.

NEXT 2.1–2.2: owner runs `resume`, waits for P2_DEMO_RESTART_CHECK_PASSED, then ONE
continuous `run`. The first qualifying fresh signal after sizing changes remains
no-order rehearsal; later eligible signals execute. Do not run the old 0.01-lot
adoption/digest or repeat completed configuration. Instructions and all commands:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). Details, files and tests:
[p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md).

Remaining roadmap: 3.1–3.2 causal exit data/experiment quality;4.1–4.2 prior bounded
ML run found no deployable edge;5–6 conditional recommendation/shadow/model-demo;
7 hosting;8 multi-user;9 separately approved real-money readiness. These are not
new prerequisites for beginning the supported signal-driven demo observation.
Older conflicting notices below are historical.

## October 19: owner clarified sizing — approved request, not yet applied

The owner explicitly selected **0.02 lot per allocation: 0.02 TP1 + 0.02 TP2 =
0.04 lot per signal**. This supersedes the earlier proposed 0.01-per-allocation
size. No additional sizing approval is needed. This clarification did not explicitly
approve the proposed two simultaneous groups. Existing USD50 aggregate risk remains.

Runtime settings/approvals/ledgers have NOT been changed; no trading was started.
The previous activation digest/command below was prepared for 0.01 per allocation
and must not be used to activate the newly requested sizing. Next: preserve historical
ledger bindings while migrating the approved sizing and regenerate the workflow
proposal, then adopt only the approved concurrency limit. Do not simply overwrite
settings.proposed.json: existing signed policies bind to the old settings digest.
This turn inspected configuration code/docs only; no tests or broker actions ran.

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


## October 19 plan correction: overlapping workflow comes before restart

**NOT READY FOR THE OWNER'S INTENDED DEMO WORKFLOW. Keep the controller stopped.**
Next is Phase2.3e concurrent trade groups/hedge-add-on support with2.3b–d targeted
management integration, followed by2.3f full overlapping-sequence acceptance.
The prior46-case checkpoint covered supported single-pair behavior only. It does
not justify moving directly to operational acceptance of the intended workflow.
Existing risk/size/approval settings remain unchanged; identify and explicitly
resolve any single-group configuration blocker before claiming concurrency ready.
After readiness and explicit start authorization: current broker reconciliation,
then Phase2.1–2.2 observed operation. Full ordered scope and completion criteria:
[p2_delivery_roadmap.md](p2_delivery_roadmap.md). Documentation-only correction;
no runtime changes, tests, orders, halt clearing or P1 work.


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


## October 19: actual-entry exit triggers implemented

Phase 2.3c-d (plus interpretation/testing): explicit CLOSE AT ENTRY now uses each
allocation's actual confirmed fill. BUY requires bid >= fill; SELL requires ask
<= fill. Check before/after preflight; poll only unsent triggers until the ORIGINAL
deadline. Duplicate/restart/revision/stop safeguards remain. AROUND ENTRY still has
no inferred tolerance; no longer lifetime, concurrent hedge or risk change.
Grammar channel-workflow-4. Native broker is still the only order sender.

ACTUALLY RUN: 361 affected fake-broker tests passed in 56.691s (18 new); all 780
saved posts replayed, 128 reviewed checks passed. Five inspected AT-entry labels
were versioned separately; old labels/source preserved. Conditions: 5 AT, 5 AROUND,
1 explicit band. These are messages, not filled trades or profits. No MT5/Telegram
connection, orders, start/stop/recovery, .env/approval/risk change, ML fits or P1 work.
Saved partial-fill/missing-stop discrepancy remains unreconciled; current exposure
not queried. Dynamic operational acceptance still pending.

NEXT Phase 2.3f: integrated supported-sequence execution acceptance with explicit
unsupported-instruction inventory. Vague tolerance/extended-lifetime choices stay
separate; actual broker reconciliation is required before operational restart.
Full functions, tests, commands and phase table:
[p2_entry_exits_20261019.md](p2_entry_exits_20261019.md).

## October 19 follow-up: corrected entry and ownership implemented

Phase2.3a-d: a uniquely replied SL correction to a rejected geometry signal can
now use the ordinary entry path, preserving original signal identity, publication
AND receipt deadlines. Both sources must be fresh unedited NEW receipts in the
same healthy session; rehearsal/outage/halt/backfill originals cannot be revived.
The engine persists both source revisions/contract digest before sending. Later
management links to the original/correction; duplicates never create another pair.
A newer skipped corrected idea cannot redirect its close onto an older owned trade.
The previous correction-review-only limitation now applies to OFFLINE historical
replay, not this guarded runtime path. No new timeout/tolerance/risk setting.

ACTUALLY RUN:343 affected fake-broker tests passed in53.508s, including26 new tests;
saved780-message week replay:128/128 reviewed checks,0 failures,1 historical
correction proposal,0 orders. No MT5/Telegram connection, controller start/stop,
halt clearing, risk/approval/.env changes, ML fits or P1 changes. Current account
exposure not queried; saved partial-fill/missing-stop discrepancy remains unreconciled.
No new trading outcome/profitability conclusion. Dynamic operational acceptance pending.

NEXT Phase2.3c-f: resolve conditional-exit lifetime/entry-relative tolerance semantics
and full-sequence execution acceptance; reconcile broker fault separately before
restart. All files/functions, tests, commands and full phase/subphase status:
[p2_corrected_entries_20261019.md](p2_corrected_entries_20261019.md).

## October 19 P2 update: exact-range exits and correction proposals

Phase 2.3a-d continues; this is not a new research phase. Explicit numeric close
ranges now wait for the executable bid/ask within the ORIGINAL instruction deadline,
recheck after native preflight and use frozen owned targets. Restart, expiry,
changed source or a superseding instruction cancels unsent waits. No new timeout,
price tolerance, risk limit or lot size was chosen. Vague entry-relative exits,
simultaneous hedges/add-ons and corrected initial-entry execution remain unfinished.
Exact-reply SL corrections now produce fully reparsed, provenance-preserving
REVIEW-ONLY contracts; they do not become fresh entries. Grammar: channel-workflow-3.

ACTUALLY RUN: 317 affected fake-broker tests passed (21 new), plus all 780 saved
Oct12-16 posts replayed with 128/128 reviewed checks passing. One correction proposal
(16993 replying to 16991, SL4163) was inspected; original source time preserved.
No MT5/Telegram connection, orders, controller start/stop, halt clearing, ML fits,
.env/approval/risk changes or P1 work. The saved partial-fill/missing-stop discrepancy
is still unreconciled; current broker exposure was not queried. This is no trading
or profitability result. Monitoring/reporting operational acceptance remains pending.

NEXT Phase2.3: integrate uniquely corrected entries through normal age/dedup/risk
and ownership checks, finish conditional-exit tolerance/lifetime semantics, then
sequence execution acceptance. Broker reconciliation is separate before restart.
Full files/functions, tests, commands, limitations and ALL phase/subphase statuses:
[p2_conditional_exits_20261019.md](p2_conditional_exits_20261019.md).

## October 18 weekly-sequence repairs — implementation, no trading

See [p2_weekly_sequence_repairs_20261018.md](p2_weekly_sequence_repairs_20261018.md).
Implemented channel-workflow-2 grammar, conditional-exit blockers, explicit entry
references, guarded Close-here/TP allocation fragments, safer SL correction
continuations, and persisted missing-stop/protection confirmation reasons.
Replayed all 780 posts with 128 reviewed expectations: 128 passed, 0 failed.
This is known-case interpretation/link checking, not 128 executed trades. Full
sequence still has ambiguous/unresolved references and invalid initial contracts.
296 affected fake-broker tests passed in 38.304s, including 17 new sequence tests.
No real broker connection, orders, controller stop/start, saved halt clearing,
risk/approval/.env changes or ML. Prior saved partial fill/protection remains
unreconciled; specific diagnosis is not stop repair. Concurrent entries/hedges
remain disabled. Conditional entry/range exits are recognized but not executed.
Phase 2.3a–d corrective slice; 2.1–2.2 operational acceptance and 2.3e/f remain.
Next: causal correction-to-rejected-entry linkage and conditional-exit semantics,
then guarded recovery/sequence execution acceptance. P1 next step unchanged.
Private updated replay: data/p2/reports/workflow_replay/index.html.

## October 18 review of the full October 12–16 VIP week

Read [p2_weekly_workflow_review_20261018.md](p2_weekly_workflow_review_20261018.md).
Retrieved and reviewed 780 accessible posts: 79 initial signal posts and 128
identified management posts; 40 of those management posts are unsupported by
current offline workflow interpretation. Multiple concurrent ideas, separate
allocation closes, SL corrections/widening and an explicit keep-BUY/SELL hedge
are evidenced. These are message findings, not a verified profitability result.
Last saved controller FAILED Friday19:19:53 Dhaka; one partial position then,
with cached SL0 versus requested4147. Current exposure/protection not queried.
No runtime/settings change, orders, restart or ML. Next: Phase2.3a–d correction,
owned-allocation management and reconciliation;2.3e/f bounded concurrent/hedge
sequence acceptance. Operational2.1–2.2 remains unproven; P1 unchanged.
Private report: data/p2/reports/week_workflow_20261012_16/index.html.

## October 16 separate-message SL correction missed — 18:57 Dhaka

Read-only status/journal review: signal-risk-4 connected/armed with fresh heartbeat
and no last_error. VIP17035 at18:54:27 BUY4168–4169, TP4172/4199, SL4253 was
received18:54:28.144 and rejected INVALID_PRICE_GEOMETRY. VIP17037 at18:55:52
("Move all gold stoplosses to 4253") had P2_BINDING_SOURCE_UNAVAILABLE.
VIP17038 at18:56:42 explicitly corrected "I mean 4153 sl"; received18:56:43.442,
rejected MISSING_SIGNAL_ENVELOPE. Separate-message correction is not linked to
the rejected initial signal or revalidated as a complete entry candidate. This
is a functional gap, not lost delivery, cumulative-loss gating or controller crash.
Correction has no explicit reply target; scope/linking must be resolved uniquely,
not guessed across multiple signals. No claim corrected entry would pass current
price-distance/age/risk/margin checks. No code, orders, restarts or broker calls.
Next implementation candidate: auditable correction-to-initial linkage retaining
both source messages, original age, current quote checks and duplicate protection.
Do not automatically replay this historical entry. P1/research plan unchanged.

## October 16 latest signal rejection — read-only investigation

Around 15:39 Dhaka, signal-risk-4 is connected with fresh heartbeat, orders_enabled
true, fresh rehearsal proof true and no last_error; cumulative gate removed.
Session started14:54:43. VIP message16990 at15:10:28 SELL LIMIT4193–4194,
SL4210,TP4190/4175 passed broker/request checks (USD35 planned pair risk) but
was the existing no-order rehearsal. Its identical edit was deduplicated.
Message16991 at15:28:01 specified BUY4184, TP4188/4199, SL4270. Received15:28:02.353,
rejected15:28:02.445 as INVALID_PRICE_GEOMETRY because the BUY stop is above entry.
No corrected SL was observed in the retained slice; do not guess4170 or place
this historical signal. Native ledger has zero October16 submission attempts.
Channel follow-up16992 at15:39:10 claims the earlier SELL move started4192 rather
than4193; this is a provider statement, not independently verified broker fills.

No code/settings change, tests, broker connection, restart or orders performed.
Inspected status, retained live observations/decisions and saved native ledger.
Next: only a valid fresh signal can enter under existing gates; a correction
workflow would need explicit linking/chronology/idempotence rather than guessing.
Current rehearsal behavior remains. P1 and phase/research plan unchanged.

## Owner removed P2 cumulative-loss entry restriction — 15 October 2026

Explicit owner instruction: remove the persistent loss allowance that blocked
four signals with USD88.94 historical losses and only USD11.06 remaining under
the old USD100 rule, despite USD423.83 balance. Implemented `signal-risk-4`:
removed lifetime-loss gates from rehearsal/market planning, second-leg checks,
native risk checks, pending orders and read-only restart recovery. The USD50
pair cap, lot sizes, margin/exposure controls, protection, account binding and
uncertain-order halts remain. No daily/weekly substitute was introduced.

Loss accounting and ledgers are preserved. `loss_limit_usd` remains only for
legacy signed-settings/digest compatibility; no runtime gate consumes it.
Status exposes `cumulative_loss_gate: REMOVED_BY_OWNER` and
`loss_accounting_purpose: REPORTING_ONLY_NOT_ENTRY_BUDGET`. HTML distinguishes
installed next-run policy from the old running process. Historical funded-study
budget experiments were not rewritten and are not current demo policy.

No real broker connection/order, controller stop/start or recovery was run.
Owner must stop the old process and restart one controller; see
`docs/p2_demo_operator_guide.md`. Existing no-order fresh rehearsal still applies
when no valid proof exists; past rejected signals are not retroactively traded.
Details/tests: `docs/p2_loss_gate_removal_20261015.md`. No .env changes/dependencies.
Phase 2.3 policy and 2.1–2.2 visibility update; operational acceptance remains.
P1 and prospective data/ML plan unchanged. Final tests: 302 affected tests passed in 53.381s (fake brokers only).

## P2 no-entry investigation — 15 October 2026

Read-only status/journal/native-ledger inspection around 20:22–20:28 Dhaka:
controller resilient-execution-3 is connected, heartbeat fresh, last_error null,
open/pending counts zero. This saved session started 17:19:20 Dhaka (not 16:00).
Four parsed live initial signals at 18:22:33, 19:04:03, 19:23:16 and 19:40:19
were rejected in rehearsal with P2_DEMO_COMBINED_RISK_LIMIT. Saved total loss
budget is USD100; consumed gross-loss budget USD88.94 leaves USD11.06. Reconstructed
two-leg risks from recorded bid/ask, saved 0.01-per-leg size, contract100 and
buffers are USD37.92/29.114/34.790/33.712, all below the USD50 pair cap but above
remaining total-loss allowance. This budget persists across restarts and winning
trades do not replenish consumed gross losses; it is not today's loss or net P/L.
The same rejection code covers both pair cap and total-budget checks, obscuring
the actual constraint. Mode remains WAITING_FOR_FRESH_SHADOW/orders_enabled false.
Native ledger has no October15 attempts. Three optional exit-report refresh errors
were logged but did not halt trading; latest report state MONITORING.

No orders, broker connection, restart, recovery, settings or runtime edits done.
No tests run: diagnostic inspection only. Private evidence summary saved at
`data/p2/reports/no_entries_20261015.json`. No fresh channel-history query, so this
is evidence of received/retained messages, not full-day channel coverage. Needed
next: expose remaining-budget rejection clearly; any change to approved loss
budget/reset policy requires an explicit policy decision, not repeated restart.
P1 and the ML plan remain unchanged.

## P2 shutdown repair — 9 October 2026

Implemented `resilient-execution-3`: known protected adverse fills remain tracked;
a first-allocation slippage breach skips allocation 2 and blocks new entries only
until confirmed closure. Windows report sharing locks now create durable cleanup
work, retry, and expose exact safe file paths rather than crashing the journal.
Critical ledger/unknown-fill failures still halt; approvals and risk limits remain.

Verification: **387 affected tests passed**, including real Windows file locking,
restart cleanup, management of slipped fills and later-signal continuation.
No broker query/order, trading restart, or halt recovery was run for this repair.
Existing ledgers/halt files and unrelated P1 work are preserved. No .env change.
Details: `docs/p2_shutdown_repairs_20261009.md`. Operator restart/status/stop:
`docs/p2_demo_operator_guide.md`; load version `resilient-execution-3`.
Phase 2.3 execution and 2.1–2.2 monitoring repairs are implemented; operational
acceptance requires observed fresh demo events after operator restart. The
prospective data/ML plan and P1 next step are unchanged.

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

## Dynamic exit decision dataset — 30 September 2026 (latest)

Phase3.1/3.2 implemented and actually run: new frozen broker-only pre/post-TP1
close-versus-hold proxy dataset across all2708 prior independent setups.855 causal
rows from317 setups;258 resolved labels from71 setups,597 unknown. Whole-episode
60/20/20 partitions derive from nonempty tick-page availability June19–Sep23,2026;
old experiment/splits untouched. No Telegram/P1 join or original-receipt claim.
47 targeted tests passed(18 new);actual output IDs,hashes and feature chronology
verified. No training,orders,MT5 connection,activation/recovery or demo changes.

Full results,functions,commands and every phase/subphase:
[p2_dynamic_exit_dataset.md](p2_dynamic_exit_dataset.md).
Report:data/p2/reports/dynamic_exit_dataset/index.html. Command already run:
`python -m trading_app.services.p2_dynamic_exit_dataset`; no need to repeat.
Next plan step4.1/4.2: bounded always-close/always-hold versus simple ML candidates,
two families/max12 fits, episode grouping and chronological evaluation. Post-TP1
evaluation has only5 resolved setups; no deployment/profitability inference.
Dynamic operational2.1/2.2 remains pending;2.3a–d implemented;5–9 pending. Existing
demo can continue independently, no restart required by this dataset-only change.
No .env/risk/size/approval change; both broker blocks and unrelated P1 work preserved.

## Dynamic management audit — 29 September 2026 (latest)

Phase 2.1/2.2 reporting implementation: reusable p2_management_audit page/watcher
joins retained instructions, decisions, allocation actions and saved confirmations.
13 new audit tests; 88 targeted tests passed (12.088s). Actual one-shot report and
account report run; saved result inspected:119 supported management receipts,
Sep21 08:36:59–Sep28 15:08:35 UTC;11 NOT_NEW_SIGNAL_MESSAGE,
11 NOT_PARSED_INITIAL_SIGNAL,97 without saved decisions. Zero dynamic actions;
management approval/sidecar absent. Status OBSERVATIONS_INCOMPLETE, not acceptance
or profitability evidence. This journal window differs from the separate 222-message
history review. Saved controller still has an old halted Sep28 heartbeat.

No trading start/stop, activation, recovery, MT5 inquiry, orders, ML, .env or P1
changes. Existing dirty work/ledgers/approvals/risk preserved. Complete commands,
functions, limits and every phase/subphase: [p2_management_audit.md](p2_management_audit.md).
New report: data/p2/reports/management_audit/index.html. One-shot already run;
optional --watch runs separately from trading and was not started.

Next implementation is in plan3.1/3.2: frozen causal pre/post-TP1 decision rows and
close/hold outcome windows, not another reporting prerequisite. Operational2.1/2.2
still needs actual dynamic lifecycle evidence after owner activation/reconciliation/
start;2.3a–d are implemented.4–9 remain pending/conditional. P1 Phase1.4 preserved.

## Dynamic management implementation — 29 September 2026 (latest)

Phase 2.3b live linkage, 2.3c guarded close/SL/TP operations and 2.3d confirmed
TP1-close → runner-entry-stop are implemented; 243 targeted fake/offline tests
passed (30.891s). No broker orders, controller start, policy activation or recovery
were run. Fresh accessible VIP history: 222 messages through September 29 23:20:13
Dhaka; 31 management, 2 claims, 189 other/unsupported. Historical links are not
broker execution evidence. No new profitability or ML finding.

Saved later halt: second SELL fill was 0.192 adverse versus approved 0.10; actual
fill occurred. Limit unchanged, no resubmission. Current exposure/recovery remains
unverified. Earlier pending-expiry recovery does not establish current health.

Full function map, limits, exact start/stop/test/report commands, results and ALL
phase/subphase states: [p2_management_execution.md](p2_management_execution.md).
One-time `p2_demo_run adopt-management` saves the additive signed policy for the
next run; it sends no orders. Existing halt requires read-only `resume` success
before owner starts ONE controller. These activation/recovery/start commands were
not run here. Dynamic acceptance uses `data/p2/reports/acceptance_dynamic/`,
separate from old fixed-exit observations; lifecycle review is still required.

Next operational step: 2.1/2.2 actual dynamic lifecycle observation/review after
current broker reconciliation. Next research implementation: 3.1/3.2 causal
pre/post-TP1 exit decisions and labels, followed by bounded 4.1/4.2 baseline/ML
comparison. Explicit channel instructions never await prediction. Phases 5–9
remain conditional/pending. Existing sizing, risk, .env broker blocks, P1 Phase1.4
and unrelated dirty work are preserved.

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

## Additional collection retry blocked by MT5 IPC — 27 September 2026

Owner renewed collection authorization. Retried existing P2 M1 collector:
P2_MT5_CONNECTION_FAILED; no new bars/fits/orders. Confirmed terminal64 process
is running/responding at the configured path. Independent read-only initialization
outside sandbox returned false, native error -10005 (IPC timeout). Did not close
MT5, restart the controller, switch accounts or modify settings. Asked owner to
inspect MT5 foreground/startup dialogs and connected Exness demo state. Collection
is pending that connection repair; no automatic retry loop. Original request dates
and failure history retained in exness_m1_extension_v1/manifest.json. No code/test
changes or new strategy finding. P1 unchanged.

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

## Automatic daily exit review completed - 26 September 2026

Phase2.2 reporting now adds a daily review to the existing prospective exit page:
Bangladesh receipt-day totals; actual net wins/losses/flat; matched actual versus
TP1-only gross; better/worse/tied pairs; signal cohorts, saved decisions and unknown
reasons. Actual closed pairs missing shadow evidence remain visible in separate
actual totals, including losses. Missing results display Unavailable, not $0 or a
winning strategy. A stale/future/invalid heartbeat cannot verify current monitoring.
This is descriptive evidence, not a new acceptance gate or automatic policy change.

Actually run:35 focused exit/comparison/review tests passed; report and account
page rebuilt and inspected. Current artifact:SCHEDULED,0signals,0matches,
NO_MATCHED_RESULTS, saved controller STALE_STATUS. No native connection, trading
start/stop/order, policy/.env changes, model fit or new trading outcome. Full P2
suite was not rerun for this reporting-only change (prior turn880 passed).

Files: `p2/demo/exit_review.py` groups days/cohorts and renders review; existing
`services/p2_exit_comparison.py` includes it and rejects future receipts; paths
under `src/trading_app/`. New `tests/test_p2_exit_review.py` plus the comparison
regression cover totals, missing data, date boundaries, stale status and escaping.

Instructions and phases: [p2_live_exit_comparison.md](p2_live_exit_comparison.md).
Same demo start command, same automatic report refresh; no second process or .env
edits. Next remains Phase2.1/2.2 actual Monday collection/review. No additional
feature prerequisite before that session. Existing10market-date/10complete-pair
acceptance remains; phases1implemented,2ongoing,3NOT_READY,4-9unstarted. P1 preserved.

## Monday prospective exit comparison - 26 September 2026

Actual VIP demo remains TP1/TP2 (0.01 + 0.01 lots), with existing signed risk,
pending, cap and losing-opposite replacement policies. Normal demo start now
attaches a read-only TP1-only observer for Monday28 September, 00:00 Bangladesh
(27 September18:00UTC) onward. No extra trades: compare the same two confirmed
native fills, all volume at TP1 in simulation. It does not independently admit
extra signals after an earlier hypothetical exit. Actual profit/charges/net are
separate from shadow gross; unknown shadow charges never become zero net costs.

Persist native fill/close chronology; collect short recent broker tick windows
outside the incoming-order path. Missing/gapped/ambiguous chronology and open
simulations across restart become UNKNOWN, never retrospective wins. Derived
records stay attached to source for deletion/retention. Comparison read failures
are visible/logged without themselves halting demo orders; shared journal faults
remain recorder failures. Page refresh is automatic every~15s with the controller.

Actually run:24 new targeted tests passed;880 full P2 tests passed. Refreshed and
inspected comparison: SCHEDULED,0 observed signals,0 matched pairs,0 orders.
Read saved demo status: STALE_PROCESS. No fresh MT5 inquiry, native order,
Telegram connection, demo start/stop, ML fit, .env edit or P1 change this turn.

Guide, commands, function map, limits and all phase/subphase states:
[p2_live_exit_comparison.md](p2_live_exit_comparison.md). New page:
`data/p2/reports/exit_comparison/index.html` (linked from account report).
Current Phase2.1 monitoring /2.2 reporting slice implemented; native prospective
comparison and existing acceptance evidence remain. Next: Monday normal demo
session, inspect first matched comparisons/replacement; no forced trade or new
historical rerun. Phases1.1/1.2 implemented;2in progress;3preparation NOT_READY;
4-9 conditional/unstarted. P1's saved next step preserved.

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

## Guarded opposite-signal replacement implemented — 25 September 2026

Phase **2.1** now implements `LOSING_OPPOSITE_V1`: with one verified demo pair,
a fresh qualifying opposite MARKET signal can close its losing remaining
allocation(s), confirm all closures from broker history, then recheck and attempt
the normal TP1/TP2 pair. Same-direction, profitable/flat-floating and LIMIT
signals do not trigger reversal. Duplicate, partial, uncertain or interrupted
closes cannot blindly resend or open overlapping replacement exposure.

Signed `EXECUTE` policy was saved with `adopt-replacement` for the next normal
start; this command was actually run and need not be repeated. No MT5/Telegram
connection, controller start/stop, position closure or order was made this task.
Existing 0.01+0.01 lots, stop cap, risk/loss budget, price/age limits and pending
policy are preserved. No `.env`/`.env.example` or P1 changes, no ML fitting.

Tests actually run: **27 replacement tests passed; 856 full P2 tests passed**.
Cases include both sides, remaining TP2 only, risk rejection, lost/partial close,
account switch, stop, expiry, server exit race and restart/flat recovery. These
are fake-native software tests; an actual demo replacement remains unverified.
Refreshed saved acceptance: `INSUFFICIENT_OBSERVATIONS`, two observed dates,
zero complete closed pairs, no audit issues. Saved +$3.40 phase and -$20.47 legacy
realized amounts predate this change; they are not replacement results. Inspected
heartbeat was stale; its saved position count is not a fresh broker inquiry.

Full behavior, file/function map, commands, recovery and phase table:
[p2_replacement_demo.md](p2_replacement_demo.md).
**Next: Phase 2.1 actual eligible replacement verification / 2.2 acceptance**;
inspect closes, new fills or rejection, charges and chronology. Existing acceptance
sample remains 10 observed market dates / 10 complete closed pairs. No PASS yet.
Phases 1.1/1.2 implemented; 2.1/2.2 in progress; 3.1/3.2 preparation remains
NOT_READY for fitting; 4–9 conditional/unstarted. P1's saved next step is preserved.

## VIP joint chronology report completed — 25 September 2026

Reran all 513 recognized VIP snapshots / 4,008 messages / 19,218,796 ticks in
144 combinations of stops, linked management, exits, overlap and arrival delay.
At10s original-stop split HOLD: 269 pairs,227W/42L,+222.261; losing-only opposite
replacement:295 pairs,245W/50L,+444.296 (15 switches), drawdown195.478. Capped
losing-only +390.063 reproduces. TP1-only +333.796 and reactive1s +345.402 with
original-stop losing-only replacement. These exclude funding/lifetime-loss gates;
not actual account profit or a deposit recommendation. Best rule changes by delay.

18 independent TP2 winners finish after a later opposite signal;9 take >24hours.
154 explicitly linked update messages;242 missing reply,11 unparsed parent.
Supported management changes12 paths:283 bothTP,49 SLfirst,32 TP1thenSL,1unknown.
Eight10s linked split comparisons INCOMPLETE_DO_NOT_RANK because a missing
management quote cannot be cured by a later replacement. No guessed global updates.

Full report: `data/p2/reports/vip_timeline/index.html` (513 inspectable timelines,
48 detailed10s ledgers, UTC/local times, sampled quote and realized-P&L graphs).
Guide/actual results/commands/phase table: [p2_vip_timeline_analysis.md](p2_vip_timeline_analysis.md).
102 targeted tests passed;144 count/P&L/monthly identities inspected; report JS
syntax and DOM-stub interactions passed, rendered browser inspection unavailable.
No broker/session calls, orders, ML, controller stop/restart or .env changes.
Phase2.1/2.2 evidence/reporting complete for this slice, no acceptance PASS or new
phase. Next remains guarded losing-only replacement/prospective comparison in2.1;
Phase3 NOT_READY,4–9 conditional/unstarted. P1 and its saved next step preserved.

## Full-cohort TP1/TP2 decision study — 25 September 2026

Completed all 513 recognized VIP snapshots with NO cumulative account/funding/
overlap cutoff; original provider SL. At 10s, 365 filled: 295 both TP, 49 SL first,
21 TP1 then SL. Split net -30.523; both at TP1 -120.670; reactive close after 1s
-108.160. Fixed far-distance/momentum rules fail to improve. 74 TP2 winners revisit
entry after TP1; four original TP2 winners lose under capped-stop diagnostic.
No filled original SL distance >=50; supplied 113-distance case not represented.

30 comparisons across 10/60/120s entry and 1/5s reaction; 17 new +55 existing VIP
tests passed, saved report counts/P&L inspected. New exit-v1 causal preparation:
252 quality/feature-complete rows, only 11 close-better, 233 interval clusters;
NOT_READY for ML (eligibility, untouched evaluation and exit-specific criteria
missing), zero fits/orders. Running demo, approval, risk, .env and P1 unchanged.
Guide/results/commands/full phase table: [p2_tp_exit_analysis.md](p2_tp_exit_analysis.md).
Report `data/p2/reports/tp_exit/index.html`. This is 2.1/2.2 policy evidence plus
3.1/3.2 exit preparation, not Phase4 training or an operational acceptance PASS.
Next execution proposal remains guarded opposite replacement in2.1; selective TP1
exit stays inactive. ML next requires eligible unexamined data/frozen protocol,
not fitting an apparently untouched test from this already-inspected period.

## VIP account-funded comparison completed — 25 September 2026

Owner-requested Phase 2.1 policy/funding refinement; 2.2 evidence update, no new
numbered phase. Six rules x balances $100/$400/$500 x delays 10/60/120s plus cost/
margin stresses: 90 offline cases, all 513 VIP snapshots classified per case.
10s current hold and losing-opposite tie: $100/$400 eight pairs (5W/3L), -$57.474;
$500 three (1W/2L), -$82.178. No funded opposite replacements qualify. $100 lifetime
loss budget stays fixed; $100/$400 consume $95.995 gross allowance, leaving $4.005.
Original-SL TP1-only is worse; two $100/5x-margin stress cases breach equity and
are explicitly INVALID. No larger-deposit recommendation or strategy promotion.

Built offline runner/report and 20 new tests; 55 VIP tests passed. Real report run,
JSON counts/pair/balance reconciliation inspected. No MT5/Telegram calls, orders,
controller stop/restart, real ledger reset, .env/dependency/P1 changes. Supplied
4257/4370 signal not in frozen cohort; its market path was not evaluated.
Guide/results/commands and ALL phase statuses: [p2_vip_funded_analysis.md](p2_vip_funded_analysis.md).
Report `data/p2/reports/vip_funded/index.html`. Next proposed code: guarded demo
losing-only opposite replacement in 2.1 (still inactive), retaining approved limits;
no claim funded benefit was proven. 2.2 release remains incomplete, 3 readiness
attempts closed NOT_READY, 4–9 conditional/unstarted. P1 next remains preserved.

## Corrected full-cohort VIP overlap analysis — 25 September 2026

The previous eight-pair funding replay did not establish overlap equivalence.
Completed all 513 recognized VIP snapshots, June 26–September 24, using 19,218,796
saved Exness ticks. At 10s: hold 231 winning/47 losing pairs, +$167.26; every qualified
signal 291/74, -$68.81; two shared-risk pairs +$244.16; three +$233.87; opposite
replacement +$375.84; opposite only while losing 244/52, +$390.06. Opportunity totals
remove funding depletion OFFLINE; minimum path -$199.22 prevents a $100-fundability
claim. No rule passes the full predeclared robustness criterion; no execution change.
12 losing-only switches cut nine eventual losers and three eventual winners.
Full independent capped SL is $38.29 worse than original SL; owner cap unchanged.

Details, limits, files and commands: [p2_vip_complete_analysis.md](p2_vip_complete_analysis.md).
Aggregate report `data/p2/reports/vip_complete/index.html`; private row publication
skipped while controller owns lock. Analysis actually run, JSON inspected; 17 targeted
tests passed (including 30 seeded reference price-path comparisons). No MT5/Telegram
connection, order, ML, .env edit or controller stop/restart. Existing nine phases and
P1 next step preserved. Next recommendation: one actual-account-constrained,
read-only HOLD/opposite-if-losing counterfactual within Phase 2; equity LOT tiers
remain pending. Old monetary wallet replay is separate, not a full-cohort ranking.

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

## VIP running and free SELL LIMIT explanation — 24 September 2026

Read-only status at 14:06:29 UTC (20:06:29 Dhaka): CONNECTED_IDLE,
DEMO_EXECUTION, orders_enabled true, heartbeat age 0.1s, no error, PENDING_V1,
started 14:03:06 UTC; zero current open/pending positions. Owner started it.
Assistant did not start/stop/restart or connect to MT5/Telegram.

Retained free-channel NEW LIVE_CAPTURE signal at 11:30:43 UTC (17:30:43 Dhaka)
was received 11:30:49.112304 and decided 11:30:49.487373. Parsed SELL LIMIT
4273–4274, SL 4300, TP1 4270, TP2 4269. Saved decision:
P2_DEMO_COMBINED_RISK_LIMIT; quote quality OK. Near endpoint policy selects
4273: 27 price units times 100-unit contract times 0.01 lots times two legs
plus $1 buffer = $55 estimated combined risk, above approved $50 cap.
This arithmetic reconstructs the policy; the saved decision does not store a
numeric risk amount. It was received and deliberately rejected, not missed
because LIMIT was unsupported or because of delivery age. No policy changed.

Coverage clarification: earlier free-channel study requested 90 days, June 18
through September 16 (exclusive), selecting 139 signals and 99 usable completed
pairs. The separate one-year request was independent broker ticks, not one year
of Telegram signals: returned June 19–September 22, 2026 (21,214,949 ticks).
VIP comparison so far is only the 100-message onboarding window, 17 signals.
A broader VIP study needs its own accessible source cohort and matched broker
coverage; reuse existing quote archive where it overlaps, do not repeat the
independent download. No new replay, model training or software tests this turn.
Equity sizing remains the next implementation; Phase 2 demo observation continues.

## Owner equity tiers recorded; VIP suffix repair — 24 September 2026

Owner requested future equity-based lot tiers; see p2_equity_sizing_plan.md for
per-allocation table and exact boundaries. Schedule is NOT implemented/active.
Current 0.01+0.01, risk caps, loss anchor and signed approval unchanged. Owner has
specified tier values; no repeat approval of those same values is needed later.
Parser 1.4.1 now accepts owner-reported VIP USE DOUBLE LOTSIZE alongside existing
DOUBLE LOT/DOUBLE LOTSIZE as metadata only. Free profile unchanged. 59 focused
tests passed (9 VIP, 29 parser, 21 controller); fake execution confirms 0.01+0.01 unchanged.
Saved status STOPPED; no broker calls, orders, source downloads or process control.
Next scoped implementation: deterministic equity sizing within Phase 2, with native
risk/margin/volume checks and frozen pair size; no added roadmap phase. P1 next
unchanged. ML remains gated by eligible data/readiness and finite protocol; more
VIP messages do not themselves clear broker-only v2's NOT_READY result.

## VIP/free matched-window report — 24 September 2026

Owner requested an outcome comparison, not another format check. Implemented
p2_provider_comparison, reusing the existing chronological bid/ask simulator.
Frozen signal window is VIP onboarding coverage:23Sep14:53:29–24Sep13:11:52 UTC.
252,663 read-only Exness ticks through24Sep13:37:46.750247 UTC. No new Telegram
acquisition or controller start/stop. Same$100 start,0.01+0.01,original SL,TP1/TP2,
limits/overlap,near LIMIT/1h expiry,uniform10s after saved edit/publication for both.
Free USE DOUBLE LOTSIZE normalized ONLY for this report; production parser unchanged.

Conditional result:VIP17signals/5entered pairs;3fully closed profitable,1closed
losing,1partly open. Realized41.388 USD before commission/swap, floating11.961,
drawdown24.628,8TP leg exits/1SL exit/1open leg. Free2signals both rejected by
combined-risk cap;0filled and0result. This favors VIP usability under these rules
in this small window, not general channel superiority or actual account profit.
Largest quote gap3751.044s affects1VIP pair; unseen path/stop touches cannot be
excluded. Current margins/specs and hypothetical fills/zero costs remain assumptions.
Report lists ALL19signals, per-signal portfolio decisions, independent outcomes,
exit times and gap flags. Do not sum independent fresh-account runs as portfolio.

39focused tests passed(8comparison+15day audit+16pending study). Real JSON/HTML
regenerated from saved ticks and inspected. Added comparison to source-change/
privacy invalidation; publication refuses an active recorder rather than stopping
it. Report may be removed on the next source change. No orders/ML/.env/P1/policy
changes. Commit excludes runtime data. Next stays actual VIP demo observation;
this bounded replay does not certify profitability or close Phase2 acceptance.
See p2_provider_comparison.md and data/p2/reports/provider_comparison/index.html.

## VIP source migration completed — 24 September 2026

Owner selected FXTV | VIP 3.0. Existing session resolved the exact joined channel;
access/protection checks passed. Retrieved only100 messages,23Sep14:53:29 through
24Sep13:11:52 UTC, all HISTORICAL_BACKFILL. No live receipt times invented.
Reviewed formats, added separate fxtradingvision_vip parser profile(version1.4.0):
unnumbered first TP requires explicit TP2; DOUBLE LOT/DOUBLE LOTSIZE are metadata,
never lot authority. Free grammar unchanged.17 complete snapshots parsed(11 market,
6 LIMIT);44 irrelevant,39 unsupported updates/commentary/media. All17 entry/SL/
TP1/TP2 values verified against saved source. Syntax evidence only, no outcomes.

Ignored .env P2_CHANNELS now selects VIP ONLY using locally resolved ID. Other keys
unchanged. Free provider binding/history retained under existing retention; no
alias reuse or purge. Both broker .env.example blocks preserved; added alias help.
MT5 read-only inspect13:24:03 UTC: connected approved Exness demo, flat/no pending,
balance/equity79.53, oldloss20.47, one historic attempt. Retained account approval/
rehearsal verified; no forced new first-signal rehearsal/reset. Controller remains
STOPPED; owner starts usual command. No orders, ML, assistant start/stop or P1 edits.

Tests:9 VIP-specific passed0.421s; full734 P2 tests passed40.955s. Fake integration
switches providers, retains broker proof, rejects history, filters free events and
opens two0.01 lots for fresh VIP despite DOUBLE LOT. Real data/source fields also
checked; aggregate artifact data/p2/reports/vip_onboarding_summary.json.
Next: start VIP demo + acceptance watcher, observe fresh decisions/fills. Existing
risk/exposure/age/spread limits apply. Informal open/close/SL/missing-reply updates
remain unsupported; original SL remains policy. VIP profitability unknown.
No new phase or ML cycle; Phase2 acceptance/P1 findings still next. Commands and
limits: p2_vip_switch.md. Controller startup remains owner-controlled.

## Phase 2 health history — 24 September 2026

Added durable detailed health observations to the existing acceptance watcher:
READY, WAITING_FOR_MT5, HALTED, STOPPED, stale/missing status and clock warnings.
Same-minute state/reason/session transitions survive deduplication. Gaps over90s
are UNOBSERVED, not inferred downtime. Existing healthy-only samples remain;
new detailed history begins now, with no reconstruction of earlier failures.
Whitelisted times/state/reason only; no account/channel IDs, messages or secrets.
No change to orders, risk, trading acceptance thresholds or ML/P1 plans.

Tests:8 new health tests passed(final0.343s);28 existing acceptance tests passed
1.014s. No execution-suite rerun: no executor changed. Real report regenerated
and saved JSON/HTML inspected:2 sampled dates,0 Phase2 attempts/complete pairs,
phase net0,legacy-20.47, no ledger issues; INSUFFICIENT_OBSERVATIONS.
First detailed sample24Sep09:28:58 UTC was READY. Historical gap means no detailed
health observations, not proof the controller stopped. No assistant MT5/Telegram
connection, orders, controller start/stop, .env changes or watcher left running.

Controller09:24:37 UTC was healthy and still had08:27:56 UTC start time; the prior
repair's one-time restart remains outstanding. This reporting update itself
requires no demo restart. Restart only an older report watcher to load this code.
Next: run watcher alongside demo, then finite Phase2 acceptance/P1 findings at
10 observed market dates/target10 complete pairs. VIP onboarding separate; no
invented new package or ML cycle. P1 next preserved. See p2_health_history.md.

## MT5 account-response recovery repair — 24 September 2026

Owner's resume succeeded at 08:22:50 UTC: old partial pair reconciled, flat,
balance/equity79.53, historical loss20.47; no orders sent by resume. Assistant
read status at08:30:04 UTC: fresh CONNECTED_IDLE/DEMO_EXECUTION, orders_enabled
true, PENDING_V1, zero open/pending, one historical attempt. This is a dated
snapshot, not a guarantee the process is still running. Owner started it during
editing; restart ONCE after this repair, never a second simultaneous instance.

Implemented AccountInfoUnavailable, separate from actual identity mismatch.
During established controller operation, missing account_info pauses entries,
keeps Telegram recording, logs one sanitized diagnostic per outage and retries
monitoring at five-second intervals. Successful full reconciliation restores
readiness. Signals skipped during the pause are recorded and never replayed.
Native account snapshots now use the identity-validated response itself.
Wrong account/server, uncertain submissions, storage faults and other hard
failures still halt. This repair does not prove the previous ambiguous identity
error was caused by a missing response; its old logs cannot distinguish that.
Startup still requires available MT5; hung native calls retain watchdog behavior.

Final offline P2 regression:717 tests passed in35.300s, including nine new
broker-recovery tests (outage/recovery, persistence/dedup, open pairs, post-send
uncertainty, identity change and later snapshot-read loss). No real outage was
injected, no orders sent by assistant, no start/stop/resume performed by assistant.
No .env/settings/allowlist/P1 changes; both broker example blocks preserved.
Instructions: p2_demo_operator_guide.md. Next remains Phase2 demo observation,
reconciliation and acceptance; VIP onboarding separate. P1 next unchanged.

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

## P2 per-signal acceptance timeline — 24 September 2026

Implemented saved-evidence timeline in the existing acceptance JSON/page; see
[p2_signal_decision_timeline.md](p2_signal_decision_timeline.md). Publication,
receipt/delay, decision time/explanation and native allocation states are separate;
intents/pending are not fills, unknown fees are not zero, backfill has no original
live latency. No message/account/channel/broker-ticket identifiers are exposed.
28 acceptance tests passed (1.033 s); real page/JSON regenerated and inspected.
Two retained Phase 2 signals: 22 Sep 14:58:13 Dhaka SELL received +9.092 s,
ENTRY_DISTANCE; 19:49:40 BUY +3.650 s, STALE_QUOTE. No recorded attempt for either.
Acceptance still insufficient: one sampled date, zero Phase 2 attempts/complete
pairs, earlier -20.47 USD separate. No new trading outcome or profitability finding.
At status inspection controller heartbeat was fresh, CONNECTED_IDLE/PENDING_V1,
no last error; quote stale and entries disabled. No claim about subsequent status.
No demo restart/settings/broker calls/ML/P1/.env changes. Reporter-only update;
restart only an old report watcher if present. No watcher left running by this task.
Next: Phase 2 actual observation/reconciliation and scheduled acceptance; no new
phase or extra code needed just to await signals. P1 next preserved (1.3 then 1.4).

## P2 causal-input v2 closeout — 24 September 2026

Implemented separate `p2_ml_protocol_v2.json` and offline causal inputs; v1 unchanged.
See [p2_causal_inputs.md](p2_causal_inputs.md) for definitions, commands and results.
Dates frozen before generation: train 19 Jun–29 Jul, validation 29 Jul–12 Aug,
test 12 Aug–23 Sep (UTC, exclusive ends). No new acquisition or lower sample floors.
Real build: 21,214,949 source ticks -> 93,054 minute rows / 68,941 feature rows.
Original candidate upper bounds: 248 train, 91 validation, 267 test; frozen minima
300/100/185 RESOLVED decisions. Train/validation fail even this optimistic bound.
V2 closes NOT_READY. Stop before full paired replay/labels/model fitting; do not
spend more work proving the same shortfall or silently lower requirements.
15 focused tests passed in 0.775 s. Real build/inspect and all 93,054 saved rows
verified; null labels/position fields and >=120-minute candidate spacing confirmed.
No trading outcomes, labels, model fits, broker calls, demo changes/restarts,
.env/dependency edits or P1 changes. Both broker example blocks preserved.
Next project work returns to Phase 2 demo observation/reconciliation and finite
acceptance/P1 findings. ML continuation is not automatic; it needs a specifically
agreed new data/hypothesis plan. Phases 4–6 conditional; hosting after Phase 2 need
not wait for ML. P1 next remains Phase 1.3 supervision, then 1.4 assembly/quality.

## P2 independent Exness history result — 23 September 2026

Built and ran the single frozen calendar acquisition; see
[p2_independent_history.md](p2_independent_history.md). QUERY_COMPLETE in 132.193 s:
21,214,949 saved ticks, 19 June 2026 00:00:00.138 UTC through 22 September 2026
23:59:58.238 UTC, 189,915,953 compressed payload bytes. Requested the full frozen
23 September 2025–23 September 2026 interval; earlier windows returned no ticks.
All 1,460 page hashes verified; independently opened every array and checked rows
and prices. Zero invalid prices/regressing timestamps/out-of-window rows; 153,971
conflicting same-time quotes, 2,977 adjacent gaps over five seconds, 1,176 empty
pages. Gaps/empty responses are not automatically outages or market closures.
Frozen split counts: train 0, validation 3,103,388, test 18,111,561 ticks, not
independent decisions. ML v1 remains NOT_READY: no automatic date shift, repeat
job, labels, training, model selection or P1 join. Acquisition is now complete.
15 focused history tests passed (0.441 s); 14 preparation tests passed (0.245 s).
Related history suite earlier passed 53 tests (overlaps focused tests); no full
execution-suite rerun. Read-only MT5 connection used; zero orders sent. No demo
restart/settings/allowlist/.env/P1 changes. Both broker example blocks preserved.
Next operational work: Phase 2 observation and finite acceptance/P1 findings.
ML continuation requires an explicit new protocol version using available coverage
before causal labels/outcomes, or a separately chosen eligible source. Do not build
v1 training on an empty train split. No new acquisition/model budget is implied.
P1 next remains Phase 1.3 supervision, then 1.4 assembly/quality.

## P2 Phase 3 preparation — 23 September 2026

Implemented the bounded ML protocol registration and offline metadata inventory;
see [p2_ml_preparation.md](p2_ml_preparation.md) and `p2_ml_protocol.json`.
Real command completed NOT_READY: 17 known P2 metadata files, 29,669 bytes,
7 signal-selected history manifests, 1 stop study, 1 daily audit, 8 quote captures
with unverified selection; 0 verified independent training datasets. Counts are
files, not unique signals. Daily metadata declares 110,269 ticks over 21 September
08:48:13–17:00:32.300436 UTC; tick arrays/outcomes were not opened or verified here.
Independent decision frequency, causal paired episodes, split counts and historical
cost/constraint completeness remain unknown. No new strategy or profitability result.
Frozen broker-only fallback has causal independent setups, fixed dates/costs/splits,
minimum samples, two families and maximum 12 fits; it cannot establish performance
on Telegram-selected trades. Existing provider-data eligibility boundaries remain.
12 focused tests passed in 0.253 seconds; no execution-suite rerun. No broker calls,
downloads, training, orders, .env edits, controller restart or P1 work in this task.
Phase 3 preparation closes NOT_READY; Phase 4 cannot start. Phase 2 observation
continues independently. Next research prerequisite is one bounded independent
Exness calendar acquisition/quality job under frozen limits, then causal dataset
checks if adequate; no automatic acquisition/extension or P1 data/outcome reuse.
P1 next remains Phase 1.3 path/geometry/wait supervision, then 1.4 assembly/quality.

## P2 Phase 2 observation and acceptance page — 23 September 2026

Owner returned editing work to P2. Implemented isolated read-only evidence summary
and optional 60 s watcher: `python -m trading_app.services.p2_demo_acceptance --watch`.
See [p2_demo_acceptance.md](p2_demo_acceptance.md). No execution code/settings,
.env, Telegram channels, MT5 connection or running controller changed/restarted.
Samples record only observed recent healthy heartbeats; no invented overnight
uptime, historical receipt promotion, or blanket whole-day coverage claim.
Report validates engine/native mapping, duplicate tickets, terminal evidence and
cost totals; counts complete CLOSED/CLOSED allocation pairs separately from
pending/open/partial/expired pairs and separates pre-phase broker results.
Status is FAIL, INSUFFICIENT_OBSERVATIONS or READY_FOR_ACCEPTANCE_REVIEW; never
automatic operational PASS, trading approval or profitability. Final gap/lifecycle/
restart/stop evidence still needs Phase 2.2 review at the fixed observation target.
21 focused tests passed 0.833 s. Existing execution suite not rerun: no executor
changed. Real report generated and JSON/HTML inspected: 1 sampled market date,
0 Phase 2 attempts/complete pairs,0 Phase 2 realized USD; legacy -20.47 USD separate.
Two retained live initial signals both have recorded rejection decisions; no
ledger integrity issue detected. No new trade outcome or hypothetical win claimed.
Controller was running with PENDING_V1; one later status sample was quote-stale
while still connected, so not counted healthy. Reporter can start without restart.
The page is data/p2/reports/acceptance/index.html; samples/report are ignored files.
Next remains Phase 2 observation/reconciliation and final acceptance/P1 findings;
no new phase. ML preparation remains separately bounded and can later overlap.
Preserve latest P1 next: Phase 1.3 path/geometry/wait and stop-bounded supervision,
then 1.4 dataset assembly/quality. Do not revert to its already-completed protocol lock.

## P1 setup component continuation — 22 September 2026

P1 implemented repeated levels/separated third touches, channel touches and six
independent LONG/SHORT descriptive setup-state machines on saved ICMarkets data.
See `docs/p1_setup_component.md` for build/test results. No trained/approved P1
model or trading decision resulted.34 new/85 related P1 tests passed, not a P2
suite run. Next P1: path/geometry/wait labels and stop-bounded supervision within
the existing finite dataset phase. No automatic Telegram-to-P1 training join.
Real P1 build completed/inspected:999527 candles,313826 snapshots,7531824 setup
states,103346 overlapping trigger transitions;0 invariant failures and verified
hashes. These are descriptive counts, not P2 signals/orders or profitability.

No P2 execution code/runtime data/process/settings/account or MT5 was accessed
or modified. Running loaded version remains unverified; no restart requested.
P2 next stays observation/reconciliation, acceptance report and P1 findings.
Coordinate edit ownership before resuming P2 changes. Existing owner venv is
activated, so new user-facing instructions use `python` without a path prefix.

## P1 Phase1.1 runtime handoff — 22 September 2026

P1 built an offline graph-feature component on its bound saved ICMarkets candles:
999,527 bars/199,353 snapshots, no labels/training/P&L/trading approval. Details in
`docs/p1_chart_component.md`; finite roadmap in `docs/p1_delivery_roadmap.md`.
Next P1 is repeated zones/touches and six setup state machines within the existing
decision-episode dataset build; that full build remains incomplete.24 new/51
related P1 tests passed, not a new P2 suite result.
No P2 code/runtime/journals/settings/MT5/account/process accessed or modified.
No restart requested; loaded running version remains unverified. P2's next step
is unchanged operational observation/reconciliation, acceptance and P1 findings.
P1 chat owns repository editing; coordinate before P2 resumes edits. No automatic
Telegram-derived training join and no new dependency/environment requirement.

## P1 coordination update — 22 September 2026

P1 completed its recorded development-build protocol lock while this P2 chat was
idle. See `docs/p1_decision_episode_build_protocol.md`. Its next step is now
`BUILD_DECISION_EPISODE_DEVELOPMENT_DATASET`; no P1 model/trading approval resulted.
Only P1 capacity/contract/source metadata and a new ignored P1 artifact were used.
No P2 execution code, runtime files, approved settings, account or running process
was accessed or changed. The636-test P2 result below was not rerun. Running code
version remains unverified; no restart is implied or requested by P1 work.
P2 next remains operational observation/reconciliation, acceptance report and P1
findings handoff. The P1 chat currently owns repository editing; coordinate ownership
before resuming edits in P2. No automatic Telegram-to-P1 training join.

## Missed-signal diagnosis and quote refresh repair — 22 September 2026

Inspected the running controller, read-only journal/ledger and two bounded broker
history windows. Controller remained CONNECTED_IDLE/DEMO_EXECUTION; both initial
signals were received, no new submission attempted. At14:58:13 Dhaka SELL was
rejected ENTRY_DISTANCE; at19:49:40 BUY was rejected STALE_QUOTE. Original quote
prices/ages were not saved, so exact terminal-cache cause is unproven. Retrieved
history (85 ticks total) had a fresh quote at each decision; both corresponding
entries would exceed the unchanged2.00 distance limit (with buffer:3.813/3.061).
History is NOT original runtime quote evidence or proof that retry would fill.
Repair: execution quotes use approved2s age independent of general recorder300s;
up to10 current-quote re-reads with0.1s waits for staleness only; late snapshot
refresh after account/deal work; signal deadline rechecked before durable intent.
Structured quote age/price/threshold/refresh evidence is saved in source-bound
journal demo_decision. No order-send retry, age/risk relaxation or historical entry.
636 P2 tests passed39.996s, including8 new regressions. Running terminal was left
untouched; owner must Ctrl+C, wait for exit, then run the normal continuous command
ONCE to load this code. Existing pending policy persists. No .env or P1 changes.
Details: [p2_quote_refresh_repair.md](p2_quote_refresh_repair.md).
Next remains Phase2 operational observation/acceptance, not a new roadmap phase.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Native pending demo support — 22 September 2026

Phase 1.2 implemented; see [p2_native_pending.md](p2_native_pending.md).
Fresh explicit BUY/SELL LIMIT instructions can create two protected 0.01-lot
pending orders under the signed PENDING_V1 addendum: near endpoint, one-hour
server expiry (provider expiry can shorten), original SL, TP1/TP2 and existing
risk/loss limits. Unfilled pairs reserve the slot. Eligible replacements and exact
fresh linked CANCEL use durable cancellation intents and broker confirmation;
fills/uncertainty prevent replacement. Partial volumes halt for review, never resize
or resend. Native order/deal evidence supports restart and expired/cancelled records.
Status/account page expose pending policy/count. Existing market consent, anchor,
proof and attempts are preserved. Running processes were not restarted or stopped.
Owner activates with p2_demo_run run --pending-policy PENDING_V1; no .env change.
624 P2 tests passed in 36.310s; final 31 focused pending tests passed in 5.112s.
Real read-only probe at 2026-09-21T20:01:24Z passed both order_check calls (retcode0),
combined hypothetical risk11.00 USD and margin4.34 USD. Orders sent:0.
Saved controller status inspected: STOPPED/READY_TO_START, not active collection.
No new trading P&L or actual pending-fill evidence. Next Phase2: 10 active market
days, target10 reconciled pairs; acceptance PASS/FAIL/INSUFFICIENT, then P1 findings.
No hidden Phase1.3; demonstrated defects would be named repairs. ML remains bounded
Phases3–6; hosting7, multi-user8, live-release9. P1 next step is unchanged:
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Pending-entry replay and policy proposal — 22 September 2026

Phase1/package1 delivered; see [p2_pending_entry_plan.md](p2_pending_entry_plan.md).
Optional pending replay now covers reserved one-pair exposure, near/far range
entry,1h/4h expiry, exact linked cancellation, qualifying unfilled replacement,
activation and original SL/TP chronology. Default market-only execution unchanged.
Current retention10 days: of139 frozen revisions,12 eligible,97 outside window,
30 unavailable; eligible older cohort has no LIMIT. Three21 September LIMITs
replayed with110,269 saved ticks through23:00:32 Dhaka; no new collection/orders.
With first rehearsal skipped: baseline-$34.004 closed; pending-$30.104 closed plus
$4.268 floating, equity improvement$8.168; max drawdown rises48.594 to59.420.
All four pending variants tie in the portfolio. Sample cannot establish best expiry.
597 P2 tests passed39.984s; final16 pending regressions passed0.008s; saved-data command and separate temporary HTTP page
verified10 portfolio/12 independent cases. Existing processes untouched.
Proposal: near endpoint,1h owner timeout, cancel unfilled only for qualifying new
signal or exact linked cancellation; filled exposure is not reversed. Proposal is
not enabled/approved by this change. Next: Phase1/package2 native pending adapter,
ledger/reconciliation and broker feasibility. No .env or P1 change; P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. ML phases remain bounded/later.

## Finite P2 delivery roadmap — 21 September 2026

Owner requested explicit phases and an end to open-ended ML development.
Current sequence and exit criteria: [p2_delivery_roadmap.md](p2_delivery_roadmap.md).
1 pending-entry replay/implementation;2 operational demo acceptance and P1 findings;
3 bounded ML dataset/protocol;4 at most two model families/12 candidate fits;
5 fixed10-market-day shadow decision;6 optional10-day ML demo;7 hosted single-demo
operation;8 isolated two-account demo/private accounting;9 explicit live-release decision.
Operational v1 closes at Phase2 independently of ML. ML closes with adopt/reject/
inconclusive, no automatic extra models or extended observation windows. Phase2
has a10-market-day review, with insufficient observations reported honestly.
Next implementation: Phase1 pending-entry replay and policy specification.
No running process/settings/data permissions changed. No new research result,
training, test run or broker call; this update is documentation only.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Automatic daily report — 21 September 2026

Implemented separate local reporting process; see [p2_automatic_report.md](p2_automatic_report.md).
`python -m trading_app.services.p2_day_report` serves http://127.0.0.1:8766/,
rebuilds every five minutes, refreshes the browser every30s and follows Bangladesh
date rollover. Uses incremental read-only MT5 history plus saved Telegram messages;
no AI usage, trading commands, duplicate Telegram client or execution-process lock.
Source/settings changes, deletion and retention expiry hide outdated derived content.
Reports remain in memory, broker ticks on disk; raw exception text is never displayed.
26 focused tests passed0.756s. Actual temporary HTTP server/chart/JSON check passed;
real MT5 refresh reached110,269 ticks through23:00:32 Dhaka. Same recorded eight
signal paths:4 both-target,3 original-stop,1 unresolved. No new Telegram backfill.
Actual executed result remains distinct from these hypothetical signal outcomes.
No continuous reporter was left running; owner starts it beside the demo terminal.
No .env, trading settings, controller start/stop or P1 change. Next trading work:
pending-entry comparison and supported cancellation/expiry/exposure handling.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Daily signal audit — 21 September 2026

Built a read-only daily portfolio/timeline audit; see [p2_daily_audit.md](p2_daily_audit.md).
Inspected 94 accessible messages, eight initial gold signals (five immediate,
three SELL LIMIT) and 105,394 Exness bid/ask ticks through 22:26:07 Bangladesh time.
Actual recorded result remains one allocation, -$20.47; no order sent in this audit.
Conditional two-allocation replay with first signal skipped for rehearsal:
current rule -$34.004; opposite-only replacement -$34.004; replace on any eligible
new immediate signal -$38.208; overlapping immediate signals -$59.088.
Including the first BUY, current rule is -$74.052. That BUY hit original SL before
TP1/TP2; intervening immediate signals included both a winner and a loser.
Two unsupported SELL LIMIT paths reached both targets; one remains unresolved at
the cutoff. Later signals all SELL; no evidence of provider foreknowledge.
Six signal snapshots are backfilled, so original delivery/revisions are unknown.
Totals assume fills, current margin/specifications and costs described in the audit;
no stop-out simulation, no claim of final-day performance or strategy profitability.
570 P2 tests passed in 29.437s; real read-only tick download, replay and chart checked.
Controller observed STOPPED/READY_TO_START; owner controls startup. No controller,
.env, approval or risk-policy change; no ML training. Keep demo development and
research parallel. Next: verify a real complete pair, then compare pending-entry
handling over the retained broader sample before implementing that capability.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Fill confirmation repaired and closed partial pair recovered — 21 September 2026

Fixed NativeBroker.evidence: when order-ticket history is unavailable/empty,
query a bounded10-minute UTC window around submission and match the EXACT saved
order; then validate opening deal, position history, volume/side/symbol/magic and
protection. Verified position mapping is reused. No nearest-trade matching or
blind order retry. submit retries UNKNOWN evidence reads for0.1/0.2/0.4s only,
and saves initial lookup/error diagnostics plus response deal ticket.

Checked resume now retires a closed one-allocation pair only with flat approved
account, every native attempt CLOSED, and exact one-to-one engine/native mapping.
It retains PARTIAL_PAIR_CLOSED, original attempts, loss budget and duplicate keys;
never submits the missing allocation. Engine reconciliation preserves this reviewed
outcome across restart. Recovery status now includes actual balance/P&L/loss;
halted-start console output explains checked resume instead of generic failure.

Tests:555 P2 tests passed37.444s; after final partial-state persistence adjustment,
9 targeted failure regressions passed0.845s and72 demo tests passed7.778s.
Regressions cover ticket query None/error-2 with large synthetic tickets, two
protected fake fills, delayed history/read-only retries, wrong/duplicate opening
records, missing protection, closed-partial restart, open-partial/missing mappings.
Real read-only resume PASSED15:34:11 UTC: actual saved order verified CLOSED via
ORDER_TIME_WINDOW; balance/equity79.53, realized/loss-20.47/20.47 USD, positions0,
pending0, recovered partial pairs1. Retained rehearsal evidence still valid.
Controller LEFT STOPPED/READY_TO_START; owner alone starts it from VS Code.
No new native order submitted, no .env/approval/lot/risk change. No profitability
or error-free claim. A new real two-allocation execution remains unverified.
Next: owner starts normal continuous run; inspect first eligible actual pair.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## 21 September halt: first actual demo order filled, confirmation failed

Read-only incident analysis: controller halted09:43:36 UTC with FILL_UNCONFIRMED,
then RECONCILIATION_REQUIRED. Native ledger contains one attempt, retcode10009,
order ticket present but evidence UNKNOWN. Actual MT5 inspection confirms demo
account/server; ticket-based history_deals_get returns None/error-2 (invalid
parameters). Bounded same-day history found the matching opening deal; position
history also succeeds. Thus saved UNKNOWN did not mean no fill.
Broker evidence: one0.01-lot SELL filled09:43:36 UTC; closed by original SL at
11:44:20 UTC. Broker profit-20.47 USD, commission/swap/fee0 on these two deals;
current balance/equity79.53, positions0. Second allocation was never submitted.
Controller's saved100 balance was stale. No claim about later missed signal time.
No restart/stop/approval/ledger changes or order calls during investigation.
Fix needed: robust confirmed-order history lookup and terminal rejection/closed
single-leg reconciliation, with offline regressions and actual read-only checks.
Do not clear halt blindly or resend old signal. Owner controls all startup.
This is one actual demo loss, not a conclusion about overall profitability.
P1 next step unchanged. No software tests run for this read-only investigation.

## 21 September 14:49 signal: rehearsal passed, no order

Read-only inspection of retained journal and running status: signal published
08:49:13 UTC (14:49:13 Dhaka), LIVE NEW receipt08:49:16.154360, parsed NEW_SIGNAL.
Check08:49:16.617184 PASSED_REQUEST_CHECKS, blockers empty, orders_sent0.
Decision REHEARSAL_PASSED_REQUEST_CHECKS08:49:16.643536. Existing first-rehearsal
branch deliberately returns without submission; no latency/parser/risk rejection.
Status09:37:25 UTC: CONNECTED_IDLE, DEMO_EXECUTION, fresh proof true, orders enabled,
quote OK, zero attempts/open positions, no error. Next eligible fresh signal may
execute under existing limits. No restart/stop/config/code changes or tests run.
Owner controls startup. No profitability conclusion; P1 next step unchanged.

## Owner controls startup — 21 September 2026

Owner clarified they will start P2 themselves from the VS Code terminal.
Do not start/restart a controller on their behalf without an explicit request.
Assistant stopped its background instance; verified STOPPED at21:05:28 UTC,
zero submission attempts/open positions, no error. Recovery already completed;
normal run is the next owner command. No need to repeat resume for this stop.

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

## Signal suffix, error history and continuous recovery fixed — 18 September 2026

The 16:33:45 UTC historical signal's extra line was DOUBLE LOTSIZE. Parser 1.3.0
now accepts exactly this reviewed suffix after the known footer and records
provider_size_instruction=DOUBLE_LOTSIZE_OWNER_SIZE_UNCHANGED. Owner-approved
0.01+0.01 lots remain authoritative; unknown/duplicate extra directives reject.
Read-only inspection confirmed PARSED/NEW_SIGNAL; one corrected source-attached
parse saved under process lock. It remains HISTORICAL_BACKFILL and cannot trade.

A second real shutdown at16:56:59 UTC was P2_RECONNECT_LIMIT_REACHED (six failures),
not another proven file lock. The underlying network cause was not retained.
Continuous demo now retries recoverable source errors indefinitely with bounded
backoff (Telegram flood waits honored); successful recovery resets consecutive
attempts/error. Bounded runs retain retry limits. Authentication/access/privacy,
ledger and uncertain execution faults still stop; no blind order retry added.

New content-free error history: data/p2/logs/errors-<PID>.jsonl (per-process,
2MB rotation to .previous.jsonl). Records UTC, operation, source error code,
exception/cause types, code locations, OS/Windows codes and runtime target file
for atomic writes. No exception text, locals, credentials or message bodies.
Append+fsync is independent of status replacement; stderr fallback if log fails.
Status-only PermissionError after bounded retries skips that snapshot; financial
commits still fail. Persistent stale controller status still triggers45s watchdog.

Validation:546 P2 tests passed in36.812s, including approved lots despite sizing
suffix, >5 reconnects, error-file persistence/redaction, status vs ledger failures,
real Windows file lock and existing regression. First test run had one Windows
OSError-subclass expectation failure; corrected test, final full run passed.
Real read-only resume17:06:11 UTC confirmed flat account/zero attempts and loss.
ONE background continuous controller restarted17:06:31 UTC; connected fresh
heartbeat/quote OK, zero orders, waiting for fresh rehearsal. Do not duplicate.
No .env/settings/approval/P1 changes. Tests establish behavior, not profitability.
Next: inspect first fresh rehearsal and later eligible actual demo execution;
review persistent logs if a fault occurs. No live-money/multi-user enablement.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Windows status-write failure fixed; missed message inspected — 18 September 2026

Continuous worker failed15:05:31 UTC (21:05 Dhaka). New diagnostics identified
PermissionError in DemoController.status -> atomic_json -> os.replace; no orders
had been attempted. A brief Windows rename/delete-sharing denial can occur during
status reads/scanning; the exact process holding the file was not identified.
Added bounded retry of atomic replacement only: eight attempts, under1s total,
no target deletion/truncation; permanent/non-permission disk errors still fail.
Diagnostic code paths now use the final trading_app segment; numeric errno and
winerror retained, message text/locals remain excluded. Four dedicated tests passed,
including actual Win32 reader lock; full P2 regression539 passed in34.831s.
Read-only resume confirmed flat bound demo, zero attempts/positions/pending/loss.
Started ONE background continuous worker16:50:09 UTC (22:50 Dhaka). Connected,
fresh heartbeat, quote OK, zero orders/$100, waiting for fresh rehearsal; no expiry.
Do not start a duplicate. Verified seven post-failure retained snapshots recovered
as HISTORICAL_BACKFILL. Post16:33:45 UTC (22:33:45 Dhaka), edited16:33:46, has
reviewed NEW TRADE IDEA heading and known footer but one extra trailing line;
strict parser returns UNPARSED/UNRECOGNIZED_SIGNAL_FOOTER. No original live version
was captured. A16:37:41 reply parses as COMPOUND_UPDATE, not a new order or proof
of broker TP execution. No stale post was traded; parser grammar not broadened.
Next: review the unsupported suffix before any parser extension; continue waiting
for an eligible fresh rehearsal/actual demo pair. No trading settings/.env change.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Startup failure investigated; continuous session restored — 18 September 2026

Owner's 13:59 UTC attempt failed with generic P2_DEMO_SHADOW_FAILED. Recorder
had connected/recovered two pages before a redacted local exception; original
exception details were not saved, so root cause remains unproven. Native ledger
had zero attempts, no engine signal state. Read-only resume confirmed flat $100
demo, zero positions/pending orders/loss, and cleared the fault halt.
Added safe error_type and repository-relative code_locations to worker failures;
never exception text/locals/credentials. Twenty controller tests passed in2.987s,
including diagnostic redaction assertions. Real 15s bounded check succeeded;
then continuous foreground check succeeded and stopped gracefully with zero orders.
Started ONE hidden background continuous process at14:17:03 UTC (20:17 Dhaka),
no scheduled expiry. Initial verified status CONNECTED_IDLE, fresh heartbeat,
quote OK, no error, waiting for fresh rehearsal, zero attempts/positions, $100.
Do not launch a duplicate. Use status/stop from a terminal; Ctrl+C in an unrelated
terminal does not stop the background worker. Ignored logs: data/p2/logs/.
Not a Windows service/autostart or unattended chat monitor. Fault may recur;
new diagnostics should expose its code location. No root-cause fix claimed,
no changed approval/settings/.env/P1 plan. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Opposite-signal review — 18 September 2026

Owner asked whether to close/reverse an open pair on a new opposite signal,
implementing only if better. Targeted saved-data analysis: 127/139 retained;
16 adjacent opposite pairs within5h; seven old signals never entered, five
already closed, four still open under $2/60s/original-SL scenario. One replacement
failed entry distance. Three eligible comparisons: switch improved one/worsened
two; hold gross -13.3200 versus switch -7.4930, delta +5.8270 normalized units.
Conditional pair results only, not account dollars or full sequential portfolio;
closure/reentry assumed, unknown commission and account risk/margin not applied.
No basis to declare unconditional reversal better. CURRENT EXECUTION UNCHANGED:
one active pair, original SL/TP; no new close/reverse native call, settings/.env or
approval change. Created local opposite_signals report; privacy/source invalidation
added with two focused passing tests (0.030s). No full regression repeated.
Status inspected STOPPED/READY_TO_START; no session start/stop/order/ML/download.
Next remains first eligible actual demo pair; reversal review adds no demo gate.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
[Full review and commands](p2_opposite_signal_review.md).

## Continuous demo operation implemented — 18 September 2026

Normal `p2_demo_run run` now has NO scheduled expiry; optional --seconds retains
bounded checks. stop/Ctrl+C requests cooperative shutdown; a 45s watchdog/hung
native call or partial/uncertain pair preserves a hard halt. New read-only resume
checks the bound demo account is flat and all attempts reconciled before clearing
a halt; preserves settings, identity, loss anchor and duplicate records. Run must
be started separately. Native permits stay short-lived; stale weekend quotes may
be monitored but cannot authorize entries. Existing 300s publication/10s processing,
$2 deviation, original SL, .01+.01 and all approved risk settings unchanged.
Execution/rejection decisions attach to retained revisions (privacy expiry applies).
Report rebuilds about every15s while running, with continuous mode, fresh/stale
status and order eligibility; browser refresh still required. No auto OS startup.
531 P2 tests passed in28.051s; final16 focused continuous tests in3.637s. Read-only
actual Exness resume/reconciliation succeeded twice (including ready-status check):
zero attempts/positions/pending orders/loss. Old Ctrl+C halt cleared; application
LEFT STOPPED, READY_TO_START. No orders, ML, new historical replay or .env edits.
Next: owner starts continuous session; inspect first eligible actual demo pair and
broker-confirmed closure/costs. Historical findings unchanged. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
[Start/stop/Monday instructions](p2_demo_operator_guide.md).

## Entry-distance comparison completed — 18 September 2026

Implemented and ran flat $2/$3/$4 plus 0.05%/0.10%/0.15% of provider entry
midpoint at the SAME 60-second source-time delay and original SL/TP1/TP2.
127/139 frozen sources retained; 12 unavailable, no replacements or downloads.
Both-target counts: 67/83/93/70/93/94 respectively; SL-before-TP1:
6/10/12/7/12/12. $3 adds 23 entries (16 both targets, four initial SL,
one TP1 then SL, two open); $4 adds 36 (26/six/two/two).
Completed additional gross totals are negative for every alternative; more
entries did not improve this scenario's completed gross result. Unresolved,
earlier target touches and ambiguous prices remain explicit. Not an account
backtest or proof of optimality. 21 focused entry tests passed in 0.584s;
saved JSON/HTML inspected. Demo entry cap remains $2; no orders or .env edits.
Details and commands: [comparison guide](p2_entry_distance_comparison.md).
Next operational milestone remains continuous demo controller/health and first
inspected eligible demo pair. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Delivery-delay and identical-edit correction — 18 September 2026

Owner challenged unsupported ten-second publication cutoff. Fixed audit ran six
additional delays (1/10/30/60/120/300s) on 127 of the frozen 139 sources; 12 are no
longer retained and were not restored. At 60s: 67 TP1/TP2, six SL-before-TP1,
49 fixed-entry-distance rejections and five unsupported/unresolved. Conditional
price-path evidence only, not live receipt distribution/account backtest. Two
30s common-outcome paths have ambiguous fill prices, excluded from exact P&L.
Actual prior two rejection observations were ONE NEW+EDIT signal with identical
parsed instructions, received ~9.88s after publication. Equivalent edits now do
not block or double-count; changed/unparseable instructions still block.
Saved publication allowance corrected to 300s, processing after receipt remains
10s; same lot/SL/risk/spread/entry limits. Five minutes is tested experiment boundary,
not optimal expiry. Guarded unused-account migration preserves approval/binding/
loss anchor; new digest 168d4eab131e67aad7b8e37a0decc3675b67936cba04e57821dde47bfac77896.
Reconnect backlog now stays historical. Full P2 505 passed, followed by focused
50 recorder, 55 demo and seven final delay tests. Saved sources/report/config
inspected. No orders/restart/.env changes. Continuous operation still pending;
next is continuous controller/health and first inspected eligible demo pair.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
[Results, code, limits and commands](p2_entry_delay_correction.md).

## Demo session ended without orders — 18 September 2026

Status inspected at 11:02 UTC: the bounded controller stopped normally at
09:20:12 UTC (15:20 Bangladesh). Two parsed initial-signal observations were
rejected as P2_DEMO_REVISED_SIGNAL; 13 observations were not initial signals.
Fresh rehearsal did not pass, submission attempts/fills were zero, no positions,
and last observed balance/equity were $100. No runtime error. These are counts
of observations, not a verified count of distinct tradable signals. Approval
remains saved; controller is not running. Next: inspect the revised-signal
chronology before deciding whether handling needs refinement, then resume a
bounded session when requested. P1 next step remains unchanged. No tests rerun.

## Approved demo controller and connected run — 18 September 2026

Owner explicitly approved the recorded settings and requested autonomous continuation.
Approval is saved for $100 start, .01+.01 lots, original SL, $50 combined estimated
risk/$100 persistent loss budget, spread .50, entry distance 2, slippage .10,
cost buffer $1, signal age 10s and quote age 2s. No repeat approval is needed for
these values. Native controller/consent/rehearsal/reconciliation now implemented;
first qualifying fresh signal is shadow only, later eligible signals may execute.
494 P2 tests passed. Actual Exness inspection confirmed $100, demo/hedging,
permissions, no exposure. First run hit slightly future quote time; bounded actual
waiting now preserves timestamps and requires nonnegative age (larger skew blocks).
Clean real run 08:17:03–08:18:04 UTC: connected Telegram+MT5, zero initial signals,
zero attempts, $100 unchanged. Signed consent/account binding, empty execution
ledger and generated approved-state HTML inspected. One-hour run started at
08:20:11 UTC (14:20:11 Dhaka), expires 09:20:11 UTC (15:20:11 Dhaka); latest inspected
08:20:28 UTC connected/idle, no attempts, waiting for fresh rehearsal. This is a
snapshot, not a claim of ongoing health; use p2_demo_run status. Do not start a
second writer. No strategy result/ML/live-money trade. P1 next preserved:
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No .env changes.
Next: fresh rehearsal and first inspected eligible demo pair under saved approval.
[Commands, files, tests and limits](p2_demo_controller.md). Older notices below are historical.

## Native demo adapter implemented, still disarmed - 18 September 2026

Owner settled $100 starting balance and TWO separate 0.01-lot trades (.02 total),
TP1/TP2, original provider SL retained. Dollar risk/loss limits remain unapproved;
saved $50/$100 draft unchanged, so a $30 stop distance would still be rejected.
NativeBroker now implements guarded demo send, durable per-account attempts,
order/position/deal evidence and restart-persistent loss accounting. No submission
CLI/activation issuer yet; only fake-native tests exercised sends. Actual read-only
account inspection failed twice with MT5 connection failure (also outside sandbox).
No orders or new strategy outcomes. Page rebuilt with inspection/cost fields.
Full suite 475 passed; final scoped-inspection integration/regression: 21 native
tests passed. [Details, commands, limitations](p2_native_demo.md).
Next: foreground execution/approval controller, fresh eligible shadow signal,
final loss-limit approval, first inspected demo order. No additional history gate.
P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No .env changes.

## Owner report page and multi-account intent - 18 September 2026

Built local `p2_account_report` page from saved shadow status and demo proposal.
Four focused tests passed; generated HTML inspected for expected sections and
opened via the app browser request. No broker/Telegram connection or order run.
Actual earnings/costs are unavailable; service charge is unconfigured. Existing
historical findings and P1 next step are unchanged. Settings remain unapproved.
Future product: shared signals, independent user/account execution and private
profit/commission/service-charge reporting. Immediate milestone remains one demo
account. Detailed boundaries: deployment_and_multiuser_plan.md. Commands and page:
[p2_account_report.md](p2_account_report.md). No .env changes.

## Fresh-signal demo rehearsal implemented - 18 September 2026

New p2_demo_shadow foreground workflow links persisted live Telegram revisions to
the existing candidate/risk gates and native Exness two-allocation request checks.
Combined broker margin and modeled SL loss are checked; no native submission.
Decisions remain inside source journal rows for deletion/retention. Backfills,
edits, duplicates, stale signals/quotes and existing exposure cannot pass.
The short real check and test evidence are in [p2_demo_shadow.md](p2_demo_shadow.md).
Next: one fresh eligible signal through this workflow, native demo submission and
persistent broker reconciliation/loss accounting, exact-settings approval, then
first inspected demo order. No additional bulk-history gate, P1 run or ML.
P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Actual verification: full P2 suite 449 passed; final status fix/regression 33
focused tests passed (18 new total). After MT5 restart, 60s and final 15s connected
runs completed without reconnects. Saved report/journal inspected: 6,875 retained
revisions, zero fresh initial signals/checks/orders. Fresh-signal gate still open.
No foreground collector remains running. Commands need no .env edits.

## Exness real preflight passed - 18 September 2026 local time

Saved report inspected: September 17 22:08:47 UTC, P2_DEMO_PREFLIGHT_READY,
no blockers, fresh XAUUSDm quote and all four hypothetical native order_check
requests passed (BUY/SELL, allocations 1/2). Zero orders sent. This resolves
terminal permissions and stale-quote blockers from the preceding checks; it does
not prove fills or enable execution. Next: native demo adapter/live coordinator,
fresh-signal shadow, exact-settings approval, then first approved demo order.
No runtime changes or tests rerun; last full P2 suite remains 432 passed.
Historical study and P1 next step remain unchanged.

## Permission recheck - 18 September 2026 local time

Owner reported enabling Algo Trading. Actual preflight at September 17 21:53 UTC
still returned AUTOMATED_TRADING_DISABLED and STALE_QUOTE; zero checks/orders.
Boolean-only diagnostic: connected=true, account trade_allowed/trade_expert=true,
terminal tradeapi_disabled=false, terminal trade_allowed=false. Latest XAUUSDm
quote approximately 55 minutes old; cause not established. Check Allow algorithmic
trading in the exact terminal C:\Program Files\MetaTrader 5\terminal64.exe,
then repeat preflight when quotes resume. No code or test changes, no strategy
conclusion changed; previous 432-test result remains. P1 next step preserved.

## Connected-terminal follow-up - 17 September 2026

Actual read-only preflight at 09:03:29 UTC connected to the expected Exness demo;
XAUUSDm quote quality OK. Blocked only by AUTOMATED_TRADING_DISABLED; no order
checks or orders sent. Separate boolean-only diagnostic confirmed account
trade_allowed/trade_expert=true, terminal tradeapi_disabled=false, but terminal
trade_allowed=false. Next: owner enables the terminal Algo Trading switch, then
rerun the same preflight. Native submission remains unimplemented; proposal is
unapproved. No code changes or new test run; previous 432 tests remain the last
suite result. Historical findings and P1 next step remain unchanged.

## P2 demo core started — 17 September 2026

Demo execution core/fake broker and proposal/read-only preflight implemented.
432 P2 tests pass (15 new). Both actual preflights, including outside sandbox,
failed MT5 connection; zero orders. Unapproved draft: .01 lot each/.02 total,
one signal pair, $50 estimated combined risk, $100 loss budget. No native order
submission or live coordinator yet. Next: real preflight, native adapter/coordinator,
fresh shadow, exact-settings approval, first demo order. No further bulk history
required; owner accepted recognized cohort limitations. [Guide](p2_demo_core.md).
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Fixed Exness stop comparison complete — 17 September 2026

Run 20260916T180356Z-56750116 selected 139 recognized initial signals within
June 18–September 15 UTC. Saved/reverified 655 Exness batches (~1.61 GB).
Final 99 usable completed pairs: 77 both-policy TP1/TP2, 12 original-SL TP2
versus premature moved stop, nine original SL before TP1, one TP1 then original
SL (moving reduced the loss). 33 open/no-entry/ambiguous and seven coverage cases
remain outside paired P&L. Gross normalized totals: original 94.8530 vs moved
82.3885. Proposed first demo policy KEEP ORIGINAL SL. Stage 2 comparison complete;
next Stage 3 demo executor, exact settings approval, fault/shadow checks and first
approved demo order. No orders, ML, P1 or .env changes. 417 full-suite tests passed
plus eleven targeted tests after a progress-output edit. Detailed report inspected.
[Evidence, timing examples and all commands](p2_stop_study.md). P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Owner authorizes pushing code.

## Stage 1 closed: Exness historical access — 16 September 2026

Count-limited retrieval saved/reverified 3,000 Exness ticks: 1,000 each from
June 19, August 17 and September 15. Oldest request timed out then one retry
succeeded. Same-millisecond conflicts retained (8/5/1 respectively), not sorted
into invented chronology. 406 tests passed. Stage 1 connection/access feasibility
complete, not continuous three-month coverage. Next is Stage 2's fixed signal
cohort and original-SL/moved-SL comparison, then Stage 3 demo execution. No new
trade outcomes, orders, ML, .env or P1 changes. Owner now authorizes git pushes.
[Evidence, changed functions and commands](p2_exness_history.md).

## Exness Stage 1 implementation — 16 September 2026

Exness USD demo/hedging and XAUUSDm verified. Real paired run
20260916T151137Z-256e0551: 60 snapshots/15 distinct clean quotes, readiness READY;
114 recovered Telegram revisions, zero live revisions. Raw log/export inspected.
History check timed out at its first one-minute request; native worker now has a
60-second limit and cleanup. History coverage remains unknown, not zero. 399 P2
tests passed (ten Exness tests). Telegram inventory after recovery: 846 messages,
850 backfill revisions, publications Sep 4–16 UTC; these are not signal counts.
Stage 1 connection/capture passed; historical availability blocker remains.
Next: bounded history retrieval and Stage 2 original-SL/moved-SL comparison;
Stage 3 demo execution still unimplemented. No orders/ML/P1/.env changes.
Guide/evidence/commands: [p2_exness_setup.md](p2_exness_setup.md).

## Current direction: bounded Exness demo plan — 16 September 2026

Owner selected Exness and requested a fixed path to the first demo order. The
current agreed plan is now saved in [p2_plan.md](p2_plan.md): (1) Exness adaptation,
short paired capture and history coverage; (2) one fixed <=3-month, <=500-signal
original-SL versus moved-SL comparison; (3) demo execution, fault/recovery and
shadow verification, approved settings, then first eligible demo order. All three
stages are pending. Keeping original SL is the comparison reference; moving to
entry after TP1 is no longer an assumed chosen policy. The 0.01 price offset is
not a selected setting. No new original-SL counterfactual has been calculated.
3–5 active working days is a conditional estimate, not a deadline or usage promise.
No extra ML/dashboard/VPS/P1 stages. This was documentation only: no new tests,
connections, .env changes or orders. Earlier 389-test result is historical.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## P2 quote-readiness update — 15 September 2026

Added saved-window clock/quality diagnostics and terminal connection observations;
rotation now stops after a bad quote segment until explicit resume. 389 P2 tests
passed (five new). Actual ten-second capture attempted twice, including outside
sandbox: MT5 connection failed before quote recording. Terminal process exists;
owner asked to confirm connected/updating XAUUSD. New readiness command inspected
saved run 20260914T215142Z-32d9901d: three stale quotes aged 3163–3165 seconds,
unknown historical connection status, no clean export. No new TP/SL outcome or
change to historical findings. No orders, ML, P1 run, .env edits or long capture.
Next: restore MT5 connectivity, verify a fresh short paired capture, complete
shadow assumptions, then extended forward trial. Guide with code, exact commands,
results and limits: [p2_capture_loop.md](p2_capture_loop.md). P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## P2 capture rotation and explicit resume — 15 September 2026

Implemented foreground bounded paired-capture rotation, durable exact run linkage,
status and explicit remaining-budget resume. Interrupted attempts stay reviewable;
rotation has gaps, no automatic shadow evaluation or Windows service. Six new
unit tests; all 384 P2 tests passed. Real two-by-three-second loop
20260914T215131Z-abc459d9 completed with review: six raw snapshots, both segments
STALE_QUOTE, no eligible quote exports. Both saved logs verified; rotation gap
1.263114s. No new trading outcome, orders, ML or P1 run. No .env edits. Earlier
historical findings unchanged. Guide with files, commands, results and limits:
[p2_capture_loop.md](p2_capture_loop.md). Next: fresh-quote short check, explicit
shadow settings, then extended local collection and combined shadow report.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## P2 receipt-based market-entry integration — 15 September 2026

Prospective captured-live-data replay now accepts explicit market-on-availability
with a slipped-fill distance cap; receipt+latency, freshness, spread, cancellation,
broker geometry and combined-risk checks remain. Rejection never waits for a better
quote. Legacy plans keep strict-zone; new fields freeze in the pre-capture binding.
378 P2 tests passed (nine new). Actual local scenario check found the same nine
unset operating values; file unchanged. No new market outcome, connection, orders,
ML, P1 run or .env edit. Continuous capture/inline decisions are not implemented.
Guide, exact already-run and future commands, files and limits:
[p2_shadow_market_entry.md](p2_shadow_market_entry.md).
Next: explicit settings plus capture rotation/recovery, then extended local shadow.
Historical-context research remains parallel. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.


## Latest P2 bounded market-entry comparison (15 September 2026)

Implemented historical market-on-availability and compare-market with mandatory,
repeatable max-entry-deviation-price-units. One first actionable quote attempt;
BUY ask/SELL bid plus declared slippage, absolute distance from entry zone on both
sides, terminal rejection if beyond cap. No waiting for a nicer price. Existing
exact-touch policies remain; same-timestamp alternatives and SL/TP rules retained.
Owner delegated exploratory cap selection; compared 1.00 and 2.00, not live defaults.
Reused Sep 9 five-signal run 20260913T150809Z-2ce3bb73, fixed windows/delay/slippage.
Strict: zero entries. Touch benchmark: two both-TP, two open, one no entry. Cap 1:
one both-TP, one open, three rejected. Cap 2: two both-TP, one TP1-then-SL, two open.
New stop on 17:00:58 BUY: entry +2.014s, TP1 +77.913s, SL-to-entry +78.951s,
STOP +105.563s; later TP2 +284.569s is uncredited. No SL before TP1 observed here.
This qualifies earlier no-stop findings; it is not a full losing signal before
fees (TP1 gained 2.25 price units; remaining leg lost .10). Account net unknown.
Three completed cap-2 paths are NOT three both-target completions. Same historical
signals, no new independent sample. Two old-policy benchmark counts reproduced.
369 P2 tests passed in 18.232s (ten new). Offline replay/build/check succeeded;
saved JSON/HTML/five PNGs inspected, new stopped case visually checked. No MT5 or
Telegram connection/download, new dollar calculation, orders, ML, P1 run or .env
changes. Current signal_paths shows scenario 4, cap 2, without a money section.
Guide with exact commands, tests, interpretation, changed functions and limits:
[p2_market_entry.md](p2_market_entry.md). No optimal/live cap has been selected.
Next: prospective shadow integration of explicit bounded entry policy and complete
operating settings, then continuous capture/recovery trial. Historical pre-signal
context research proceeds alongside that operational milestone, with no automatic
Telegram-derived P1 training join. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Shared dirty work preserved.


## Latest P2 September 9 sample and entry explanation (13 September 2026)

Evaluated all six recognized September 9 initial signals in five-plus-one batches,
keeping 5-minute pre/115-minute post windows, archive bid/ask, 1s delay and .10
adverse slippage. A=20260913T150809Z-2ce3bb73 (five); B=20260913T151031Z-7988b630
(one, skip 5). 720 pages, 384048 raw rows, 345917 globally unique timestamp/bid/ask
tuples across overlapping windows. Both-policy replays and chart/money checks ran.
Touch-market: two TP1/TP2 completions, three open at cutoff, one no-entry, zero
stops. Two completed paths subtotal $17.20 gross / $16.92 published Raw commission
only at .01 lot EACH leg; whole-day and account net unknown. Three morning signals
overlap the original five-hour study, which documented later completion: do not
count them twice or call shorter-window unknowns losses. Three afternoon signals
are additional publications. The 17:00:58 BUY has no exact 4409 ask touch among
43763 post-edit-plus-delay quotes despite range 4405.20–4421.60. Entry semantics
matter; price bracketing is not proof of a recorded touch or an execution.
Implemented entry_quote_summary and human-readable report explanation, version
1.2.0. Quotes use BUY ask/SELL bid, scenario widening and edit+latency. Full-window
counts do not imply permission after cancel/expiry/exit. Five new tests; 359 P2
tests passed in 15.880s. Agent inspected saved JSON/HTML and all six PNGs; three
charts visually checked. Latest verified managed report holds A's five cases;
B's earlier chart was checked then replaced; no combined six-case HTML yet.
History latest pointer remains B: use explicit run IDs. Raw pages are preserved.
Full chronology, overlap, files, exact already-run/view/rebuild/test commands:
[p2_september09_evidence.md](p2_september09_evidence.md).
Next: explicit bounded market-on-availability entry-policy comparison on the same
sample, preserving this exact-touch benchmark, then prospective receipt shadow.
No orders, new Telegram collection, deal search, ML, P1 run, .env or dependency
changes. P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.


## Latest P2 date-selected evidence (13 September 2026)

Implemented UTC publication-date selection, persisted through resume/extension,
replay and charts; eight new tests, 354 P2 tests passed in 22.285s. Evaluated ALL
five retained initial signals dated September 10 (four SELL, one BUY), fixed
5-minute pre/115-minute post windows, 1s delay, 0.10 adverse slippage. Real run
20260913T135915Z-df01da8f: 600 pages, 488981 raw rows, 488962 globally unique
source-time/bid/ask tuples across five separate two-hour windows. Actual retrieval
September 13 13:59:17.398614–14:01:08.924129 UTC. This adds a different date.
Touch-market: five TP1/TP2 completions, zero stop exits; TP2 54.418–3494.424s after
publication. Three stop amendments; two TP2 exits occurred before an amendment.
Strict-zone: five slipped entry rejections, not losses. Same illustrative .01 lot
EACH leg (.02 total/signal): $43 gross / $42.30 published Raw commission-only;
actual account net unknown. All messages are backfill, not live entry receipts.
Agent ran download/resume, offline replay, read-only money/chart build and offline
check; saved_report_verified=true. Actual JSON/HTML and five PNGs inspected; BUY
case 5 and SELL case 3 visually checked. Software tests are not trading evidence.
Exact results, timestamps, changed functions, commands already run, viewing/test
commands and failure meanings: [p2_date_cohort.md](p2_date_cohort.md).
Managed signal_paths now shows this run; earlier derived charts are replaced,
raw pages preserved. New source data can still invalidate source-bound runs.
No orders, ML, P1 rerun, deal search, new Telegram collection or .env edits.
Next: September 9 fixed-window evidence, all six signals in bounded five-plus-one
batches, then explicit-policy live receipt shadow comparison. No demo execution.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.


## Latest P2 expanded real signal evidence (13 September 2026)

Priority shifted to more actual signal/price evidence following the owner's feedback.
Downloaded/evaluated five newer SELL signals from 11 September 14:16:10–14:52:12 UTC,
selected by recency before outcomes, with fixed 5-minute pre/115-minute post windows.
Run 20260913T131639Z-63269a25: 600 pages, 550651 raw rows; 148792 unique timestamp/
bid/ask tuples across overlapping windows, spanning 14:11:10–16:47:12 UTC that day.
Touch-market, 1s delay, 0.10 adverse slippage: all five entry -> TP1 -> SL-to-entry
-> TP2. TP1 120.608–1501.258s; TP2 129.278–1561.610s after publication. No stops.
Strict-zone comparison: five quote touches but no entries due to slippage outside
allowed entry geometry; policy rejections, not losses. Both results retained.
Read-only broker money at 0.01 lot EACH leg (0.02 total/signal): $43 gross and
$42.30 Raw published commission-only total; actual net unknown. Five correlated
SELL messages from one afternoon, not independent regimes or a general win rate.
Code: corrected multi-signal row budget within existing 1.25M absolute ceiling;
added persisted elapsed-time summaries and all-signal HTML overview. 346 tests
passed in 21.091s (five new). Initial run hit old ceiling after 274 pages; same
selection/horizon resumed with 326 new pages. No outcome-based horizon extension.
Agent ran real download, offline two-policy replay, money/chart build and offline
check; actual JSON/HTML/all five PNGs verified, cases 1/2 visually inspected.
Full chronology, exact commands, files and interpretation:
[p2_expanded_signal_evidence.md](p2_expanded_signal_evidence.md).
New historical projection invalidated the old live_shadow derived report under
existing cache rules. Raw market captures remain; current viewing target is signal_paths.
No new Telegram collection, orders, deal searches, ML, P1 runs or .env changes.
Next prioritize fixed-cohort evidence on other dates, then actual live receipt
shadow comparisons with an explicit entry policy. Rotation is a supporting task.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Latest P2 multi-capture continuity (13 September 2026)

Implemented BUILD_P2_MULTI_CAPTURE_CONTINUITY: repeated --run-id selects an
ordered series; full retained-input replay carries TP1/TP2/SL/pending operations
and existing risk reservations across runs without re-entering a signal. Frozen
settings and broker facts must match; missing windows/gaps remain explicit.
341 P2 tests passed in 19.398s, including 15 new chronology/privacy/bounds tests.
Agent ran build/check on saved runs 20260909T173019Z-78f0b0f6 and
20260912T035949Z-4426957a; saved JSON/HTML and raw/combined hashes inspected.
346 snapshots across only 90.01156 recorded seconds; 210516.426906 seconds of
unrecorded downtime between them. 47 historical signals excluded, zero live
signals/outcomes, stale second run, unknown dollars. No new market evidence.
No new connection, orders, history queries, ML, P1 runs or .env changes. Guide:
[p2_capture_series.md](p2_capture_series.md). Same managed live_shadow output
now holds this series; raw data and unrelated dirty work remain preserved.
Existing risk-reservation behavior was confirmed and its field documentation
corrected; full account equity/margin/execution policy is still not implemented.
Operational next: explicit settings and fresh paired captures. Next code:
automatic bounded capture rotation in one foreground paired collector, then
account-margin/equity checks. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No demo execution approved.

## Latest P2 settings fixed before capture (12 September 2026)

Implemented BUILD_P2_PRE_CAPTURE_SCENARIO_BINDING: explicit local draft/check,
paired recorder --scenario, settings snapshot fsynced in START before quotes,
provider/current symbol-fact checks and automatic snapshot reuse in reports.
Later draft edits cannot rewrite a capture; report overrides are rejected.
326 P2 tests passed in 12.635s (14 new tests). Agent created/reopened the actual
ignored shadow_scenario.json from the saved measured broker facts; nine explicit
risk/lot/cost/timing choices remain null. This is an incomplete draft, not an
approved scenario or a precommit. No new connection, prices, orders or ML.
Rebuilt/checked existing run 20260912T035949Z-4426957a successfully: 47 historical
initial signals excluded, zero live signals/outcomes, stale quotes and unknown
money. That old capture remains scenario_precommitted=false. No new market result.
Guide with every field/function, exact commands and failures: [p2_scenario.md](p2_scenario.md).
.env/example and both broker blocks unchanged. Pre-existing P1/dirty work preserved.
Next operationally: complete settings and collect fresh paired data. Next code:
multi-capture continuity for open allocations, followed by portfolio exposure/
margin and approved risk policy. No demo execution approval. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no sealed outcomes opened.

## Latest P2 live-capture shadow reporting (12 September 2026)

Implemented BUILD_P2_CAPTURE_BOUND_LIVE_SHADOW_REPORT: verified capture-window
selection of original live first receipts, optional explicit receipt replay,
source/capture/scenario-bound JSON/HTML and separate TP1/TP2/TOTAL lot labels.
312 P2 tests passed in 12.357s (ten new tests). Real paired 30-second run
20260912T035949Z-4426957a finished 03:59:55-04:00:25 UTC: 116 stale snapshots,
zero replay-ready quotes; 197 backfill revisions, zero live revisions in window.
First quote source was Friday 11 September 20:56:57 UTC. New report build/check
both verified successfully: all 47 recognized historical signals excluded from
live selection; zero selected live signals/outcomes and null dollar results.
No win/loss conclusion, orders, trade-history queries, ML, P1 runs or config changes.
Actual JSON/HTML/hash chain/timestamps inspected; clients STOPPED. New observations
invalidated the prior historical derived chart via its existing source rules;
prior five-signal findings remain documented, not overturned. Unrelated work kept.
Guide/functions/commands/limits: [p2_live_report.md](p2_live_report.md).
Scenario choices are NOT precommitted; no full real-data risk/timing scenario was
supplied. Next agree/save explicit settings before longer fresh-price collection,
then multi-capture continuity and portfolio exposure/margin/risk controls. P1 next
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL is unchanged.

## Latest P2 money attached to historical signals (12 September 2026)

Implemented BUILD_P2_REPLAY_MONEY_REPORT, the historical slice of the planned
replay/shadow binding. Existing source-bound HTML/JSON now accepts explicit lots
and values simulated leg exits with read-only current ICMarkets broker calls.
302 P2 tests passed in 11.854s (nine new tests). Real build on the same five-signal
run 20260910T103112Z-598a3155 scenario 4 at 0.01 lot per allocation succeeded.
All five still complete TP1/TP2: $8.60 gross / $8.46 after Raw published commission
alone each; $43.00 / $42.30 total. Standard commission-only total $43.00. No actual
account net, tariff confirmation or risk-budget approval. Original-SL gross-loss
diagnostics range $46.20-$54.20, excluding additional adverse SL fill/gaps.
Agent reopened JSON and verified all legs, five HTML money tables and five PNGs.
Money is in the existing managed report so source deletion/expiry/replay changes
invalidate it. Ambiguous/partial totals remain unknown; later target touches never
resurrect a stopped allocation. No deal history, new signals/prices, orders or ML.
Details, commands and limits: [p2_replay_money.md](p2_replay_money.md).
.env/example and dependencies unchanged, both broker blocks preserved. P1 next
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL unchanged; pre-existing work kept.
Remaining next: prospective paired shadow money reporting and portfolio exposure,
margin reserve and explicit risk-policy integration. This is not yet completed.

## Latest P2 published tariffs and broker feasibility (11 September 2026)

Implemented BUILD_P2_BROKER_LOT_RISK_FEASIBILITY: explicit two-allocation
hypothetical geometry, lot/tick/min-distance checks, read-only MT5 profit/margin
calculations and conditional published Standard/Raw tariff comparison. No orders.
Owner thinks account may be Raw Spread but is unsure; .env says STANDARD, so
confirmed_pricing_type remains null. No more deal-history search for missed signals.
Agent ran a real hypothetical BUY calculation and saved-file check successfully;
293 P2 tests passed in 10.290s (11 new tests). Two 0.01-lot allocations, entry 3000,
SL 2990, TP1 3005, TP2 3010: $20 gross SL exposure, $15 gross TP proceeds and $6
standalone margin estimate. Raw published/prorated commission $0.14 total before
broker rounding/other costs. HEDGING mode observed; pricing tier still unconfirmed.
No declared risk budget; no execution approval, signal replay change or new sample.
Full functions, commands actually run, saved findings and limits:
[p2_broker_feasibility.md](p2_broker_feasibility.md). .env unchanged; example only
adds clarifying comments and preserves both broker blocks. No ML/P1 reruns/orders.
Next P2 BIND_P2_BROKER_FEASIBILITY_TO_REPLAY_AND_SHADOW, including source/privacy
binding and remaining exposure/margin/risk inputs. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Existing dirty work preserved.

## Latest P2 account cost evidence (10 September 2026)

Implemented BUILD_P2_ACCOUNT_COST_EVIDENCE: bounded read-only ICMarkets demo
history, sanitized commission/fee/swap observations, entry-type summaries and
atomic verified snapshot. 282 P2 tests passed in 11.919s (15 new tests).
Agent ran seven-day and then 31-day real queries with the existing explicit P2
terminal/server overrides. Both succeeded with zero deals. Latest requested
window: 10 August 2026 17:55:10 UTC to 10 September 2026 17:55:10 UTC;
31 successful empty pages. This is an account-history query, not new signal/price
coverage. Reopened JSON, verified checksums/summary/specification and no identifiers.
Current contract size 100; min/step 0.01; maximum 100; zero reported stop/freeze
levels. These do not establish actual order acceptance or an approved lot size.
Actual fees remain unknown, not zero; five prior TP1/TP2 paths are unchanged.
No orders, ML, P1 runs or .env/example changes. Existing dirty work preserved.
Details, functions, commands actually run, failures and limits: [p2_account_costs.md](p2_account_costs.md).
Next P2: BUILD_P2_BROKER_LOT_RISK_FEASIBILITY, then prospective paired shadow.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Latest P2 automatic signal-path report (10 September 2026)

Implemented BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT: local HTML, JSON event ledger
and per-signal PNGs from independently reconstructed saved scenarios. Exact source/
receipt/simulation times, allocation exits, active SL and later uncredited target
touches remain distinct. Fixed managed reports invalidate before source/lifecycle
mutations and on stale/incomplete cache reconciliation. No recursive deletions.

Agent installed optional reports extra in the existing venv; 267 P2 tests passed
in 9.030s (16 new tests). Actual build and check on extended run
20260910T103112Z-598a3155, scenario 4, both passed saved_report_verified=true.
Five cases independently reproduced entry -> TP1 -> SL change -> TP2, each 4.30
gross price units and unknown net. Reopened five HTML sections/PNG links and
actual-receipt fields; all PNG files verified, BUY/SELL charts visually inspected.
This is the same historical evidence, not a new sample or actual execution.

Full files/functions, already-run commands, privacy limits and failure handling:
[p2_signal_report.md](p2_signal_report.md). No .env/example changes; both broker
blocks preserved. No Telegram/MT5 connection, collection, ML, orders or P1 rerun.
Managed reports are command-driven; no inactive-process expiry or recall of copies.
Older manual visual_review artifacts retain their manual-cleanup requirement.
Next: BUILD_P2_ACCOUNT_COST_EVIDENCE, then broker/risk/lot binding and prospective
shadow. P1 next LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL unchanged; existing
P1 dirty/untracked work preserved. Six-month proposal remains separate future work.

## Separate six-month research proposal (10 September 2026)

At the owner's request, saved the long-term objective in
[p1_p2_six_month_research_plan.md](p1_p2_six_month_research_plan.md): collect at least
six months of market/signal evidence, investigate causal setups, and work toward
an independent P1-based gold model informed by permitted P2 research. The plan
includes unsuccessful/no-signal examples, chronology, costs, provenance/retention,
untouched later evaluation and shadow/demo gates. It starts no collection schedule,
training/join, deployment or orders and does not change P1's saved next step.

Immediate P2 implementation remains BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT:
repeatable timestamp ledger and bid/ask chart showing TP1/TP2/SL order, source
binding and privacy invalidation. Then account-cost evidence and prospective
shadow collection. Documentation only this turn; no new code, tests or data runs.
Prior 251-test result remains the latest full-suite result.

## Latest P2 owner questions and visual chronology review (10 September 2026)

Created and visually inspected a private five-case price chart and timestamp
ledger from the saved extended run. Reopened all 535466 quotes, verified source/
manifest/coverage/aggregate bindings and entry -> TP1 -> SL-to-entry -> TP2 for
all five. Historical reconstruction, not original live capture or executed trades.
No new production runtime code, collection or suite run; prior 251 tests remain.

Clarified that unproven profitability does not mean demonstrated unprofitability.
The five paths each earn 4.30 gross price units under the declared scenario. A
hypothetical full initial-SL exit before TP1 would lose 23.20-27.20, exceeding the
five gross wins combined; no such loss occurred here. Keep TP1/TP2 scope; TP3/4
later. Future premium onboarding reuses infrastructure but needs separate provider
identity/profile/evidence. Current parser registry has only fxtradingvision.

Full answers, exact timestamps, source links for Telegram AI/ML restrictions,
private artifact/retention notes and commands: p2_chronology_review.md. No Telegram
training/P1 join or orders approved. Month-long observation starts with shadow;
calendar duration alone is not a trading approval. Next P2 implementation:
BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT, including source-bound event ledger/charts,
SL/TP ordering, unknown/measured cost fields and report privacy invalidation;
then cost evidence and prospective shadow. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Existing P1 work preserved.

## Latest P2 extended history and entry-policy comparison (10 September 2026)

Implemented longer bounded history in a new child run, preserving the original
selection and source pages. Per-call page budgets pause/resume safely; whole pages
retain original batch receipts. New explicit strict-zone/touch-market comparison
keeps entry assumptions separate from provider evidence. No fresh orders or ML.

251 P2 tests passed in 6.607s (ten new tests). Agent completed run
20260910T103112Z-598a3155: same five signals, skip=3, 300 seconds before and 18000
after publication; 1525 pages, 535474 raw rows / 535466 distinct per-window quotes.
1350 new pages were downloaded in five bounded chunks; all 175 inherited pages
were verified byte-identical to the parent, with matching manifest binding.
Initial-level review finds observed entry/TP1/TP2 for all five without an observed
initial-SL hit. 124 empty pages and 3047 differing same-timestamp transitions
remain visible; history completeness is not guaranteed. Five-hour horizon was
chosen after seeing later claims, not an untouched profitability validation.

Managed replay and saved-file verification are now complete: both zero-slippage
policies and touch-market with declared 0.10 adverse slippage complete TP1/TP2 for
all five, including conditional survivor stop-to-entry. Gross sums 22.50 and 21.50
price units respectively; net/account USD remain unknown. Strict-zone with 0.10
slippage rejects all five entries, not losses. Targets occur about 37-243 minutes
after publication; the formerly no-entry case enters after 78 minutes. All 124
empty pages lie outside the simulated holding periods. Actual saved aggregate/
source checks match. Encouraging conditional evidence, not measured profitability.

Managed replay conclusions, exact commands already run, functions and limitations:
[p2_extended_history.md](p2_extended_history.md). Do not count this as five new
independent signals; it extends the existing five. No .env/dependency changes;
ICMarkets and commented Exness examples preserved. Next: measured costs, remaining
claim/path or fill-policy mismatches, broker mechanics/risk/lot constraints and
prospective coverage. P1 next LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL is
unchanged; no P1 reruns, sealed outcomes or runtime edits. Earlier notices below
are historical. Shared handoff/commands/file map/research plan updated.

## Latest P2 batch and sensitivity implementation (10 September 2026)

Implemented bounded chronological batch offsets and an offline delay/slippage/fee
comparison (max 24 scenarios). Saved offsets survive resume; old manifests default
to zero. Scenarios share verified quotes, retain unknowns and never select a winner.
Entry diagnostics explain exact-price/slippage rejection without changing policy.

Agent ran 241 P2 tests successfully in 7.687s (eight new tests). Actually ran 16
scenarios on the prior three signals, then downloaded the next five (skip=3): run
20260910T090820Z-4beb0519, 175 pages, 77,146 raw rows / 77,143 distinct quotes.
MT5 initially failed twice; owner opened it, resume succeeded, client now closed.
New eight archive scenarios: zero-slippage variants have four open/unresolved paths
and one no-entry after 30 minutes; positive slippage rejects four candidate entries.
All eight examined signals specify a single price, so the existing requirement that
the slipped fill remain inside the zero-width entry zone blocks adverse slippage.
This is a policy limitation, not evidence of provider loss. It is now explicit.
Four new signals have linked TP1/TP2 claims posted about 38, 43, 155 and 244 minutes
after publication, all beyond the captured window. Claims remain unverified.

Actual saved journal/report inspection confirmed matching aggregates/source,
non-overlapping batches and five records per each of eight scenarios. All new net
values remain null, no complete exits. Earlier three-signal zero-slippage paths
remain two TP1/TP2 completions + one no-entry at both 1/5-second delays; hypothetical
0.10 fee yields 8.80 price-unit sum, not actual account P&L. No profitability or
failure conclusion; missing coverage stays unresolved. No orders/ML/P1 runs.

Full changed functions, actual findings, commands already run, failures and limits:
[p2_sensitivity.md](p2_sensitivity.md). No .env/example/dependency changes; both
broker blocks preserved. Next: longer bounded price coverage beyond later claims,
explicit single-price entry semantics, account cost evidence, then broker/risk/lot
mechanics. P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Existing
P1 dirty/untracked work preserved. Earlier notices below are historical.

## Latest P2 managed historical replay (10 September 2026)

Implemented p2-historical-managed-replay-1.0.0: retained source-time update replay,
two equal TP1/TP2 allocations, delayed survivor stop to entry, explicit close/
cancel/SL changes, claims distinct from fills, archive vs reference-spread scenario,
optional per-unit costs and bounded same-timestamp alternative paths. Decimal
formatting cannot create false economic alternatives. Raw timestamps/receipts
remain unchanged; this is conditional reconstruction, not original execution.

Agent ran 233 P2 tests successfully in 4.231s (23 new tests). Real offline run on
20260909T184135Z-4853b8cf used explicit 1-second delay, zero extra slippage and unknown
fees. Archive and 0.05-per-side reference-widening scenarios each reconstruct two
entered signals reaching TP1 and TP2 with conditional survivor stop changes. The
third remains no-entry/not-evaluated. Gross equal-weight sum 9.0 price units in
each scenario across two completed signals, not dollars/account return. Net
price result, USD P&L and win rate stay null. Reference extrapolation is not proven
historical account spread; broker acceptance/margin/risk/lot/financing remain unmodeled.

Actual saved journal/scenario/report inspection confirmed source/aggregate match,
3 records per scenario, four stop changes across scenarios and all unknown net
values preserved. Saved independent recomputation passes; final repeat wrote no
new snapshot. Existing history/context/receipt-replay projections preserved.
Early same-timestamp uncertainty was investigated: bounded path support added,
then actual case resolved as decimal formatting, with regression tests. Genuine
ambiguities retain ranges/unknowns. No loss assigned for missing data/entry.
No Telegram/MT5 connection, downloads, P1 runs, sealed outcomes, ML or orders.
No .env/example/dependency changes; both broker blocks preserved.

Full functions, actual results, exact commands already run, cost units, lock
conflicts and limitations: [p2_historical_replay.md](p2_historical_replay.md).
Next: account-specific cost evidence and broader non-outcome-selected sample;
latency/slippage/cost sensitivity, then broker mechanics/combined risk/lot rules.
Do not infer profitability or promote to execution from these two cases. P1 next
stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; existing dirty/untracked
work preserved and shared docs updated without staging pre-existing P1 changes.
Earlier managed-history-pending notices below are historical.

## Latest P2 historical-price implementation (10 September 2026)

Implemented p2-history-review-1.0.0: bounded demo-only ICMarkets tick history,
fsynced hashed page checkpoints, resume/offline inspection, actual shared batch
receipts, raw/source clocks, pre-signal context and grouped initial-level threshold
observations. Same-millisecond differing quotes stay raw; descriptive context
uses labelled distinct-quote means and threshold ties remain uncertain. No order
execution, historical live receipts, automatic loss for missing entry/data, ML or
cost assumptions invented. Provider amendments/two-leg management remain pending.

Agent ran collect for latest 3 of 30 recognized signals, 300 seconds before /1800
after publication: run 20260909T184135Z-4853b8cf, 105 pages, 74,383 raw rows,
74,382 distinct quotes. Pre-signal context available for all 3 (2 UP/1 DOWN).
Two had an observed entry-range quote followed by TP1 and TP2 before any later
observed initial SL; one had no observed entry quote in the window and remains
unresolved. 27 signals not selected in this bounded slice. No win rate or P&L.

Independent archive/live comparison: all 172 overlapping timestamps and midpoints
match prior clean live run 20260909T173019Z-78f0b0f6, but no exact bid/ask matches.
Live minus historical: bid -0.05 / ask +0.05 on all 172, i.e. 0.10 wider live spread.
Time alignment supported; historical bid/ask is not equivalent to this account's
live feed. Cause/past applicability unverified; no universal adjustment applied.
Reference raw page/hash/result persisted and incorporated into the review.

210 P2 tests passed in 3.963s (20 new history tests). Tests initially exposed a
numbered-target tuple conversion bug; real history exposed an overbroad tied-time
rejection; both corrected and regression tested. Agent reopened/verified raw pages,
private journal review/reference evidence and aggregate report; independent
saved recomputation passes. Repeated offline inspect reuses 105 pages, downloads
zero and writes no duplicate snapshot. Prior context/shadow replay preserved.
MT5 client closed, status STOPPED; no Telegram connection or new live recording.
No .env/example changes/dependencies; ICMarkets and commented Exness blocks intact.

Full files/functions, actual metrics, exact already-run/optional commands,
resume/status/failures and limitations: [p2_history.md](p2_history.md).
Next: measured historical/live feed differences and explicit cost scenarios,
chronological updates/two-allocation historical reconstruction, then broader
non-outcome-selected coverage. P1 remains untouched with next
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no sealed outcomes or training.
Pre-existing dirty/untracked work preserved; shared docs updated but unstaged.
Earlier all-context-missing notices describe the older one-minute dataset.

## Latest P2 context implementation (10 September 2026)

Implemented p2-pre-signal-context-1.0.0: descriptive pre-publication quote direction,
range, sampled volatility, spread, path efficiency and confirmed local extrema.
Strict before-publication cutoff; later confirmations excluded. Historical/edited
snapshots use labelled reconstruction, never fresh-order eligibility. Context is
not a signal filter; missing data is unknown, not a win/loss. TP1/TP2 claims are
counted separately without turning them into price outcomes. Broader repeated
levels/channels/breakout-retest analysis and costs remain pending.

Agent ran **190 P2 tests successfully in 4.166s** (19 new context tests), synthetic
saved-file/privacy selftest, and the real context command twice with explicit
300-second lookback against run 20260909T173019Z-78f0b0f6. Actual report: **30 signals,
173 quotes, all 30 NO_MATCHING_PRE_SIGNAL_QUOTES; 22 signals with linked TP1 claims
and 22 with TP2 claims**. This supports the owner's observation about channel
messages, not an independently measured hit rate. No price outcomes/P&L; unknowns
stay visible. 374 revisions: 55 parsed, 135 unparsed, 184 irrelevant (revision
counts, not numbers of signals). All source/events and 30 signals verified.

Real snapshot stored at journal.lifecycle.market_context; independently reopened
saved journal/report and capture digest, verified aggregate match and null unknown
metrics/P&L. Prior shadow replay preserved. Repeat wrote zero new parses and no
new context snapshot. Privacy invalidation verified on invented data. No new
Telegram/MT5 connection, history retrieval, live collection, training or orders.
No .env/example edits or dependencies; both broker example blocks intact.

Full functions, commands already run versus optional new collection, output and
failures: [p2_context.md](p2_context.md). Next: bounded historical broker-price
retrieval around retained signals (or longer prospective overlap), then context/
TP chronology with the pending cost/scenario binding. Existing one-minute quotes
cannot explain older signals. Do not discard the provider because coverage is
missing or force results positive. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no P1 runtime edits, research
reruns, model approval or sealed outcomes. Pre-existing dirty/untracked work
preserved; shared docs updated but left unstaged. Earlier notices are historical.

Latest owner refinement (9 September 2026): extend the pending capture-bound
cost/scenario replay with deterministic analysis of market movement preceding
each signal. Explain TP1/TP2/SL chronology and distinguish software/input/coverage
problems from simulated losses; unknown cases are neither wins nor losses.
Do not automatically reject the provider or add context filters before evaluating
its baseline, and do not force positive results. Separately labelled historical
reconstruction remains possible with suitable broker data, without fresh-order
eligibility or invented original receipts. Details: p2_plan.md, "Owner refinement".
ML remains conditional future research under the existing independent/licensed
data boundary; no Telegram-derived training or P1 join. This turn is documentation
only: no new code, tests, collection or measured hit rate. Existing commands and
171-test result are unchanged. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Latest P2 paired capture verification (9 September 2026, 23:32 Asia/Dhaka)

Implemented BUILD_P2_PAIRED_READ_ONLY_QUOTE_CAPTURE, version
p2-quote-capture-1.0.0. A bounded foreground command runs the existing Telegram
recorder beside a separate read-only ICMarkets demo bid/ask adapter. It records
actual post-call receipts, original broker times and explicit clock conversion,
stable demo identity/symbol facts, fsynced hash-chain samples, deduplicated exports,
health and sibling cleanup. No P1 runtime file was edited for this slice.

Automated verification: **171 P2 tests passed in 3.274s**. Offline capture selftest
saved four invented snapshots, exported three distinct quotes, removed one
repeat while preserving first receipt, and rebuilt saved data identically.

Agent actually ran the paired 60-second command after the owner fixed Windows
Time. Cloudflare probe changed from about +30.23 seconds to about -0.0042 seconds.
Clean run **20260909T173019Z-78f0b0f6**, 17:30:19-17:31:19 UTC:
**230 snapshots, 173 distinct quotes, 57 repeats, no issues, quotes_exported=true**.
Observed spread 0.17-0.19 XAUUSD price units; source-to-receipt age 0.170-0.423s;
maximum observed event gap 1.271s. These are sampled-feed observations, not full
tick coverage or measured execution latency. Contract size 100, lots min/step
0.01, max 100, observed stop/freeze distances zero. Commission remains unmeasured.

Agent reopened capture.jsonl, quotes.jsonl, summary.json and the partial scenario
template: 232 complete chained records, 173 valid ordered saved quotes, matching
capture hash, no torn tail. Rebuild matched. The incomplete scenario is correctly
rejected. Capture hash:
669006b95b4dc2766da383bd5764a3ec6969ef093fb3f0a467ffe2044f8fc508.

Telegram had one retained backfill revision received in this clean quote window,
zero LIVE_CAPTURE revisions, and stopped normally with no error/reconnect. Saved
journal now has 374 historical revisions and 27 suppressed message keys. Their
saved reason is UNAVAILABLE_OR_DELETED, with unknown source deletion time: do not
call them verified deletions or infer deletion from ID gaps. Earlier capture had
400 revisions including one live; these were earlier observations, not today's
retained inventory. Older-history cursor remains 84490. Agent reran saved replay:
30 historical signals all excluded from fresh entry; 374 source/events and 30
signals verified on disk; zero simulations and no measured P&L. No price/scenario
arguments were supplied to that audit. Clean quotes now exist separately.

Earlier three clock-invalid runs remain preserved with no quote export, including
20260909T172006Z-1e65b591 (232 samples). No old receipts were repaired. Both current
collectors are STOPPED; no background monitoring remains active.

Full files/functions, actual commands, expected success/failures and constraints:
[p2_quote_capture.md](p2_quote_capture.md). No .env edit, new dependencies or keys;
ICMarkets and commented Exness blocks unchanged. P2 CLI overrides the actual
terminal path, ICMarketsSC-Demo server and explicit icmarkets-server clock only
for that invocation, preserving shared P1 settings.

Next P2: COMPLETE_P2_CAPTURE_BOUND_COST_SCENARIO_AND_REPLAY, then collect sufficient
new signal/quote overlap. Fill cost evidence and explicit experimental assumptions;
do not invent commission, risk/lot allocation or freshness/latency limits. Current
slice cannot establish profitability, provide complete tick history, run unattended
shadow, train ML, deploy or place/manage orders. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no model approved for trading,
no sealed outcomes opened or P1 research rerun. Pre-existing dirty/untracked work
preserved. Shared docs updated in place but left unstaged to preserve P1 edits;
commit only isolated P2 files. No push or PR. Earlier notices below are historical.

## Latest P2 offline bid/ask replay slice (9 September 2026)

Implemented the first working BUILD_P2_BID_ASK_SHADOW_REPLAY slice, version
p2-bid-ask-receipt-replay-1.0.0. Offline normalized quote/scenario input, BUY ask / SELL
bid entry, opposite-side exits, two equal TP1/TP2 allocations, delayed entry-stop
request after price-proven TP1, Decimal commission/slippage, gap-through-stop fills,
linked updates, freshness/volume/stop/freeze/spread/combined scenario risk checks,
rejection fault inputs and explicit incomplete outcomes. Claims remain claims;
backfill/initial edited snapshots never become fresh entries. No defaults approved
for risk or timeout; invented test settings are isolated from real CLI input.

Agent ran 151 P2 tests successfully in 3.548s (41 new), the saved synthetic selftest,
the real saved-journal replay/audit twice and recorder status. Synthetic arithmetic:
8.73 + 18.73 = 27.46 USD under invented quotes/costs; a separate entry-stop test
loses 0.17 USD on the survivor after costs. This is software evidence only.
Real result: 200 historical revisions, 12 signals all EXCLUDED because backfilled;
zero supplied quotes, zero completed simulations, P&L null (unmeasured). Existing
lifecycle still has 21 applied events (12 roots + 9 updates), 78 unresolved, 101
no-pattern. No provider win-rate/profitability conclusion. STOPPED collector.

Agent independently opened the actual journal and both saved reports: 200 source
hashes/event links and 12 signal references verified, all 12 have no fills and
execution disabled, history cursor unchanged. CLI reopens and recomputes its saved
replay; identical repeat snapshot_written=false, parse_results_written=0. Private
per-signal replay lives inside the existing lifecycle cache, so source changes,
deletes/redactions/expiry/purge invalidate and compact it. Aggregate report has no
message bodies/IDs/prices; selftest report contains only invented examples.

Full behavior, files/functions, input contract, exact already-run/optional/future
commands and failures: [p2_shadow_replay.md](p2_shadow_replay.md). No .env edits,
dependencies, Telegram/MT5 connection, training, deployment, monitoring or orders.
Both ICMarkets and commented Exness example blocks preserved. Price inputs were
not available; no P1 price/outcome artifact was opened to fill that gap. This is
an offline simulator slice, not continuous shadow or a completed broker gate.
LIMIT/STOP orders, financing, margin/account mechanics and actual cost calibration
remain unimplemented; unknown cases are excluded/censored, not invented wins.

Next P2: BUILD_P2_PAIRED_READ_ONLY_QUOTE_CAPTURE, with measured symbol/cost evidence
and explicitly selected experimental assumptions, then replay paired new messages
and quotes. P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no model
approved for trading. All pre-existing dirty/untracked work preserved. Shared docs
remain unstaged because they contain pre-existing P1 edits; commit only isolated
P2 files. No push/PR. Earlier price-replay-pending notices below are historical.

Last updated: **9 September 2026**, Asia/Dhaka.
Status: **OFFLINE_BID_ASK_REPLAY_SLICE_VERIFIED_PAIRED_QUOTES_PENDING**.

## Latest lifecycle implementation (9 September 2026)

Implemented BUILD_P2_CAUSAL_SIGNAL_LIFECYCLE_AND_UPDATE_PARSING. Agent inspected
representative actual updates under the owner's continuing authorization. Added
full-match compound TP claims/entry-stop requests and contextual SL/close forms.
Parser 1.2.0; lifecycle provider-lifecycle-1.0.0. Ordinary commentary and ambiguous
global requests do not become guessed signal updates. No runtime LLM path or ML.

Explicit reply chains resolve within provider/chat boundaries. Receipt-based
availability, delayed parent resolution, parent revision cutoffs, stale/conflicting
edits, terminal states, target/context checks and explicit expiry are implemented.
TP claims remain claims; SL to entry is a symbolic actual-fill-entry request,
never a fabricated fill price. Full event reasons/references are inspectable.
Today's reconstruction does not invent an original historical decision timestamp.

Agent ran 110 P2 tests successfully, the saved lifecycle selftest and the real
p2_lifecycle --provider fxtradingvision command repeatedly. Real result: **12
signals and 9 linked compound updates** from 200 historical revisions; 21 APPLIED
events total. 78 UNRESOLVED (39 media, 29 missing signal envelope, 4 missing reply,
3 unparsed parent, 2 ambiguous global scope, 1 invalid initial geometry), 101 no
supported pattern. All 12 states TRACKING; 9 symbolic entry-stop requests plus
TP claims, 3 numeric stops. These are provider instruction states, not open trades
or measured wins. No profitability or full-channel accuracy conclusion.

Every CLI run reopens the saved journal under its writer lock and verifies source
hashes, event/root references, dependency chronology and disabled execution flags:
200 source revisions/events and 12 signals passed. Agent separately inspected
saved event timestamp samples, state counts, aggregate report and synthetic final
state. History checkpoint preserved. Repeat: snapshot_written=false and
parse_results_written=0. Synthetic replay tests compound update, reply-chain
close, orphan cancellation, durable replay and purge invalidation.

Journal now stores one rebuildable lifecycle projection with computed_at and a
source fingerprint. Source/parse changes, deletes, redactions, expiry or purge
invalidate the entire projection and compact old derived content, avoiding
cross-message privacy leaks. Reports are content-free historical aggregates.
No new .env settings/dependencies; both broker blocks unchanged. No Telegram/MT5
connection, P1 run/outcome inspection, orders or background process in this step.

Exact commands, functions, limits and failures: [p2_lifecycle.md](p2_lifecycle.md).
Owner need not repeat already-run checks. Stop recording before running the
lifecycle command; it shares the writer lock and refreshes parses automatically.
Next P2: **BUILD_P2_BID_ASK_SHADOW_REPLAY**. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; all pre-existing work preserved.
Earlier 'next lifecycle' notices below are historical.

## Latest: actual provider format reviewed and fixed (8 September 2026)

Owner explicitly requested reading representative saved bodies to implement the
channel's specific format; the earlier blanket refusal was an overbroad
interpretation of no-LLM-parser requirements. Agent reviewed three real signal
messages: fixed NEW TRADE IDEA heading, direction/entry, numbered TP lines,
SL @ and a fixed disclaimer. No raw recorded price examples were copied into
tracked tests/docs. The parser remains deterministic Python with no LLM calls,
training, P1 dataset join or execution. Credentials/session contents stay private.

gold-explicit-1.1.0 now requires the complete known heading/footer for new signals,
allows SL @ and validates all body lines. It rejects bare lists, arbitrary
commentary containing BUY/GOLD, quoted examples and unknown prefix/footer text.
Changed parser.py, synthetic.py (invented prices in reviewed layout), and three
new tests. **83 P2 tests passed in 2.402s**. Selftest: 16 expected outcomes, 0.0583s.

Agent ran p2_parse --provider fxtradingvision twice and inspected saved results:
**12 distinct messages parsed of 200 revisions**; one matching-format SELL is
rejected because SL is below entry (body reviewed to confirm the inconsistency).
Other counts: 47 missing envelope, 39 media, 101 no supported pattern. Those are
detector classifications, not a verified inventory of all real signals. Three
saved parsed outputs matched their reviewed bodies. First version-update pass
wrote 200 results; repeat wrote zero. All historical/execution-ineligible.

No new .env keys, dependency, collection process or MT5/orders. Commands unchanged;
owner need not repeat already-run checks. Updated runbook: p2_parser.md.
Next: BUILD_P2_CAUSAL_SIGNAL_LIFECYCLE_AND_UPDATE_PARSING, then price shadow.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL, untouched.
Earlier zero-result/inspection restrictions below are historical and superseded.

## Latest parser implementation and actual results (8 September 2026)

Later local body-structure inspection: an agent-run Python diagnostic read the
200 source bodies locally under WriterLock and emitted counts only. 161 revisions
have text/captions; 39 do not. Thirteen contain direction, gold, SL and target
markers. Thirteen have a supported BUY/SELL gold header below the first line;
zero have one on the first line. The parser currently requires that header on
line one, establishing a concrete recognition failure. This does not establish
that all thirteen are genuine complete signals or that their other fields parse.
Do not blindly discard preceding prose: it could qualify/negate/quote a signal.
Next investigation is safe message-boundary/heading handling with synthetic
negative examples, retaining the no-LLM-message-processing boundary. No runtime
code changed, no tests rerun, no message body emitted to the model, no collection
or orders started. This finding refines the earlier generic coverage diagnosis.

Implemented strict explicit gold grammar, revision-bound structured results,
durable source-attached parses and aggregate reports. gold-explicit-1.0.0 is
registered for fxtradingvision but is not yet validated for the channel's actual
forms. Full commands, functions, results and limits: [p2_parser.md](p2_parser.md).

Agent ran the existing venv's P2 unittest suite (**80 passed in 1.322s**),
p2_parser_selftest (**16 invented cases**, 8 PARSED / 7 UNPARSED / 1 IRRELEVANT,
0.0642s), and p2_parse --provider fxtradingvision on the actual saved journal.
Real result: **200 historical revisions, zero PARSED**, 60 unsupported text
formats, 39 media without usable text, 101 with no supported instruction pattern.
IRRELEVANT is a detector status, not human-verified irrelevance. No accuracy,
strategy or profitability conclusion follows. 176 EDIT source kinds are retained
historical snapshots, not newly observed live edits.

Each source row now carries signal_parse plus separate signal_parsed_at. A first
pass wrote 200 results; repeat wrote zero. Independent locked disk replay verified
200 unchanged source hashes, valid result references, processing-time chronology,
preserved history checkpoint and execution disabled. Agent inspected saved real
aggregate and invented BUY/SELL outputs. No real message body or secret entered
model context. No Telegram/MT5 connection was made during this parser step.

Functions: signals/parser.py ParseResult/parse_observation; signals/pipeline.py
observation_from_row/parse_journal; journal.py save_signal_parses;
services/p2_parse.py run/main; signals/synthetic.py cases;
services/p2_parser_selftest.py run_selftest; tests/test_p2_parser.py (25 tests).
Derived fields share source deletion/expiry/purge. Reply updates preserve explicit
namespaced references and remain unresolved; TP claims are not fills. No risk,
timeout, position lifecycle, shadow evaluator, ML or execution was added.

No .env or .env.example changes: ICMarkets/commented Exness blocks are preserved;
no new configuration or dependency. Parser and recorder share the writer lock;
stop collection before parsing. No collector was left running. Future agent work
must execute and inspect commands/artifacts, then explicitly label owner commands
already run, needed or optional, explaining output and conflicts.

Next: **EXTEND_PROVIDER_GRAMMAR_WITH_SYNTHETIC_FORMAT_FIXTURES**. Cover required
forms with independently authored fictional examples, without Telegram content
in LLM context; measure again before causal lifecycle/shadow work. This first
grammar is useful infrastructure, not a completed provider adapter. P1 remains
untouched: LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL, no approved model,
no source/outcome reopening. Earlier sections below are historical where they
describe the parser as absent or as the next build.

## Agent-operated real verification (8 September 2026, latest)

Owner completed local login/configuration and authorized the agent to run the
read-only commands. Owner's one-page history output was confirmed by local status:
100 retained HISTORICAL_BACKFILL revisions. Agent then ran:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder status
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder record --history-pages 0 --seconds 60
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_*.py" -q
```

Concurrent status showed CONNECTED_IDLE with a fresh heartbeat and successful
server roundtrips. The timed run exited 0 and STOPPED at
2026-09-07T19:20:46.938176+00:00 (8 September locally). It retained **200 historical
revisions**, with **600 duplicate deliveries**, two recovery pages, zero requested
older-history pages, zero reconnects/errors/suppression. The startup recovery
fetches up to 200 recent message slots even with --history-pages 0. Periodic
retained-ID checks explain repeated deliveries; they did not add duplicate rows.
No LIVE_CAPTURE event arrived in this minute. Real new/edit/delete delivery and
network-failure recovery remain unverified; their tests are offline evidence.

A separate local Python process acquired WriterLock and replayed Journal in
maintenance mode, emitting only aggregate checks: 200 persisted revisions, only
fxtradingvision, all historical and execution-disabled, distinct timezone-aware
source/receipt timestamps, and the previous history checkpoint restored. No
message bodies, credentials, session contents or other channel metadata were
displayed to the agent. Journal replay also performs its normal atomic compaction.
git check-ignore confirmed .env, session, raw journal and status are ignored.
**55 offline tests passed in 1.278s**; no runtime code changed in this verification.

P2_TERMS_REVIEWED_ON is a local configuration bookkeeping date, not a Telegram
credential or permission grant. A valid configured date is not evidence that a
review occurred; the configured ten-day retention is not independently verified
as a channel-authorized duration. No .env edits were made by the agent.

Next implementation: **BUILD_ONE_PROVIDER_DETERMINISTIC_SIGNAL_PARSER**, with
synthetic fixtures and no LLM fallback or raw Telegram content in model context.
Live-event observation remains an operational follow-up. No background collector
is left running. P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL;
no P1 artifacts, MT5 connection, strategy evaluation, ML or orders were involved.
Earlier dated evidence below is historical where it conflicts with this notice.

## Owner channel discovery succeeded (8 September 2026)

Owner ran `python -m trading_app.services.p2_recorder channels --limit 100` in
the existing activated venv and supplied its successful terminal output.
The selected FXTradingVision display title and a numeric marked channel ID were
present. This establishes authenticated dialog discovery, not history retrieval
or continuous capture. No raw messages, .env or session files were inspected.
Other channel names/IDs and the selected numeric ID are intentionally omitted
from tracked docs. Owner should copy the selected ID into ignored `.env` using
the stable alias `fxtradingvision`. Retention/review configuration has not been
confirmed. Next: complete local recording configuration, then one-page smoke.
No tests rerun for this documentation-only observation; 55 remains the prior
offline test result. P1 state and saved next step are unchanged.

## Previous recorder work and next action at that checkpoint

8 September usability fix: `login` and `channels` now use separate
`LoginSettings`/`load_login_settings()` requiring only P2_API_ID/P2_API_HASH.
P2_CHANNELS, P2_RETENTION_DAYS and P2_TERMS_REVIEWED_ON can remain blank until
history/record. No review date or retention allowance is invented by login.
The owner selected the public target `https://t.me/FXTradingVision`; numeric ID
and authenticated discovery are now evidenced by the owner output noted above.
History and a timed connection are now verified as detailed in the latest notice.

Ran `.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_*.py" -q`:
**55 tests passed** (four additional tests for credential-only login/discovery,
secret-safe errors and unchanged recording requirements). These tests use fakes;
no real Telegram connection, .env inspection, channel content or MT5 access.
Changed config loader, CLI routing, tests and configuration/runbook documentation.

BUILD_LOCAL_READ_ONLY_TELEGRAM_RECORDER is implemented in this existing
E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai repository.
Use the existing venv, not .venv or a second repository. One editing chat at a
time; P1 is paused while P2 owns edits. Do not copy to trade_ai_claude.

Completed operator action: **OWNER_LOCAL_TELEGRAM_LOGIN_AND_ONE_CHANNEL_RECORDER_SMOKE**.
Login, configuration, bounded history and the agent-run timed connection have
succeeded. See [the recorder runbook](p2_recorder.md) for subsequent foreground
collection; the owner does not need to repeat setup or this smoke test.
No numeric channel/account, win rate or retention entitlement was invented.
FXTradingVision is now the owner's public target; Traders Paradise remains an
example. Never request secrets in chat.

Next implementation after that evidence: **BUILD_ONE_PROVIDER_DETERMINISTIC_SIGNAL_PARSER**,
using permitted synthetic/redacted fixtures. Ambiguous instructions stay unparsed;
no LLM fallback. Broker bid/ask shadow evaluation follows, approved demo later.
P1 profitability is not a prerequisite for developing P2.

## Code that actually exists

- Existing scaffold remains runnable: MessageObservation, read_allowed_batch(),
  TelegramObservationSource, FakeTelegramSource and p2_selftest.
- Maintained **Telethon 1.44.0** user adapter, pinned optional p2 extra, installed
  in the existing venv. TDLib was evaluated but not installed; the Python client
  avoids its native Windows build/auth bridge for this slice. No Bot API assumption.
- P2-only five-key config, hidden local login, bounded channel metadata listing,
  numeric channel allowlist and immutable channel/provider alias bindings.
- Bounded history/live capture with NEW/EDIT/DELETE and separate privacy REDACT;
  captions, album IDs, reply namespace; no media downloads.
- Real application receipt time distinct from Telegram publication/edit dates.
  BACKFILL versus LIVE provenance, live timeliness explicitly unverified.
- Durable local JSONL raw spool: observations and cursors share one fsynced
  transaction, torn-tail recovery, privacy compaction and OS single-writer lock.
  This is the blueprint's raw filesystem collector boundary, not a replacement
  for the future PostgreSQL decision/order database.
- Reconnect/flood waits, independent 200-slot recent-head recovery per connection,
  explicit history-head restart, rotating retained-ID rechecks, heartbeat/status.
- Deletion/retention scrubbing and credential-free offline provider purge.
  Suppression prevents replay resurrection; every row has execution_eligible=false.
- Fake recorder source, 55 offline tests including existing scaffold, measured
  synthetic recorder selftest. Full function map is in project_file_map.md.

## What has not happened

No actual live new/edit/deletion observation, causal signal lifecycle, price matching, P2 P&L,
training, deployment, scheduled monitoring or orders. No MT5 connection.
Real history and connection are verified; only safe aggregate artifact metadata
was inspected. Latest status is STOPPED. The CLI read local settings privately;
the agent did not display or edit .env or session material.
Only blank supported P2 keys were appended to .env.example; both broker blocks
remain intact. signals/ and shadow/ remain reserved packages.

No trade risk or signal timeout was hard-coded. Later reference remains two equal
TP1/TP2 allocations, initial provider SL, then remaining SL to entry after TP1.
Entry-stop does not guarantee breakeven after costs. Future demo must validate
hedging/netting, lots/steps, combined risk, commission and broker bid/ask evidence.

## Operational and data boundaries

Accessible history is not complete original history. Numeric ID gaps are never
deletion evidence. Telegram may omit old revisions/deletions; no unknown original
receipt is invented. Telegram/Telethon update offsets and the raw journal cannot
commit atomically: a crash can lose queued intermediate revisions. Bounded
history/rechecks help but cannot reconstruct unavailable content. Backfill stays
historical and live-stream delivery alone never proves freshness.

Deletion, privacy restriction, unavailability and retention have distinct reasons.
Known affected content is scrubbed from the active spool with minimal time/identity
metadata. Offline retention needs maintain; no inactive chat enforces it.
Backups, filesystem snapshots and forensic storage remnants require separate
owner handling. Git ignore does not encrypt or apply Windows ACLs.

Start one channel; up to ten mappings, dialog discovery capped at 500. Larger
account pagination/high-volume hosting remain later work. Five reconnect attempts
per invocation, full flood wait, bounded 1,000-event queue, visible failure on
overflow/disk/cursor errors. Status runs concurrently; only one authentication,
collection or maintenance command may hold the session lock.

Telegram content is not P1/ML/LLM data. Official terms were rechecked; the selected
provider's permission/retention remains owner-specific. The runbook has source
links/register. Future learning needs a separately licensed dataset and terms
review, not moving Telegram messages into another directory.

## Verification actually run

All commands used the existing venv interpreter; no new environment:

```powershell
.\venv\Scripts\python.exe -m pip install --no-cache-dir -e ".[p2]"
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_*.py" -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_*.py" -q
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder_selftest
.\venv\Scripts\python.exe -m trading_app.services.p2_selftest
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder status
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder --help
.\venv\Scripts\python.exe -m compileall -q src/trading_app/p2 src/trading_app/services/p2_recorder.py src/trading_app/services/p2_recorder_selftest.py
.\venv\Scripts\python.exe -m pip check
git diff --check
git check-ignore .env .secrets/p2/user.session data/p2/raw/journal.jsonl data/p2/state/status.json venv/
```

Results at this checkpoint:

- **51 P2 tests passed**, no skips (44 recorder tests and seven scaffold tests).
  Real Telethon classes were exercised through fake clients, not network access.
  Coverage includes config, provenance, pagination/cursors, overlap/revisions,
  allowlist, partial persistence/restart, disconnect/flood waits, disk failure,
  deletion/retention, offline purge, health and single-writer locking.
  The final `-q` run includes hidden 2FA, existing-session login, protected-channel
  rejection, source-policy replay and history-response peer validation.
- P2_RECORDER_OFFLINE_OK: two revisions before delete, zero after; one duplicate,
  one filtered delivery, one fake reconnect. One measured run wrote **1,000
  synthetic revisions in 10 durable commits in 0.0911 seconds**; total selftest
  **0.1625 seconds**, compacted spool **747,124 bytes**. Temporary synthetic files
  were removed by the selftest. Timings vary; this is local storage evidence.
- Original P2_SCAFFOLD_OK: four synthetic / three allowed / one filtered.
  External-action flags false. Real local recorder status: NOT_STARTED.
- Dependency check, compilation, CLI help, whitespace and ignore checks passed.
  Git LF/CRLF/global-ignore-access warnings were advisory; repo ignore rules matched.
- Initial pip install failed on its wheel-cache permissions; --no-cache-dir
  succeeded. Installed Telethon 1.44.0, pyaes 1.6.1, rsa 4.9.1, pyasn1 0.6.4.
  Existing P1 numerical package versions were unchanged.
- Initial receipt-time test assumed the local date was already UTC; fixed to
  bracket the actual UTC clock. Data was never backdated.
- P1 suite/research was not rerun. No sealed outcomes were opened. Ruff was not
  run; no passing lint result is claimed. Software tests are not strategy evidence.

The complete runbook provides exact .env edits, owner-only login/history/record/
status/privacy commands, VS Code interpreter setup, success outputs and failures.
Those real account commands are **new owner actions**, not already-run commands.

## P1 checkpoint preserved

P1 is graph-first XAUUSD research: causal confirmed/developing swings, repeated
levels/double-triple tops and bottoms/third-touch, channels, breakout/retest and
failed breaks, six setup specialists, broad-model coexistence, independent LONG/
SHORT, WAIT/NO_TRADE and eventual dynamic HOLD/REDUCE/EXIT under deterministic
risk. No mandatory all-timeframe upward alignment. Planned features are not all built.

Recorded capacity: 999,527 M1 timestamps; 197,006 M5 checkpoints; 33 complete
months; tick coverage 8.608%. Recorded artifact:
data/research/xauusd/decision_episode_capacity/icmarkets-xauusd-decision-episode-capacity-v1-20260810-02.
These figures were read from docs, **not rerun/reopened**. The old 486-test result
is historical. No model is approved for trading.

P1 next remains **LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL**. Preserve
the August graph/setup refinements, rejected candidates and sealed TEST/holdout/
prospective outcomes. Do not reopen them for P2.

## Git and coordination

Actual starting HEAD was aab9be5 (scaffold), not the older documented fdac73c.
Twelve shared/P1 files were already modified, with many untracked P1 modules/tests.
No pre-existing changes were reset or staged as P2. Shared handoff/commands/file
map/research plan edits remain mixed with pre-existing uncommitted documentation;
do not stage those files indiscriminately. Only isolated P2 files and clean
configuration/doc changes are eligible for this task's commit. No push or PR.

After a real owner run, record its command, permitted status evidence, artifact
inspected locally, limitations and next action here and in the shared handoff.
Never copy private raw channel content into these documents.


<!-- management-unsent-20261030-start -->
## October 30: unsent management timing fix

See docs/p2_management_unsent_recovery.md.184 distinct fake-broker/controller
tests passed. Expired/stale pre-send SLTP no longer writes a global stop;
no-send evidence is durable; bounded fresh preparations retain deadlines;
both detail allocations keep outcomes; actual send uncertainty stays blocked.
No risk change or controller restart. Final status STOPPED with old expiry saved;
old intents require reconciliation, not automatic reclassification.2.3c/f repair,
operational acceptance and separate grammar/linking cases remain.
<!-- management-unsent-20261030-end -->
