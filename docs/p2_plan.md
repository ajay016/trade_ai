Final November 10 check, 18:02:13 Dhaka: the tested fix is loaded into a new managed host; all three original workers are Listening for signals, publisher alive, all accounts flat. Saved risk hashes and lot overrides/revisions are unchanged.

## November 10 — existing recovery acceptance continuation

November 10 continuation: [extended outage repair and test results](product_extended_recovery_20261110.md). The three-minute isolated gateway test reproduced a restart-budget defect, then passed on both Exness and IC Markets after repair. Known gateway outages now wait 60 seconds between read-only recovery attempts without consuming the crash budget; uncertain broker effects still block. No test orders were sent. Risk/lot rules and ML unchanged; no new environment variables.

Existing **8.6e-f / 8.8c**: 91 controller/native/runtime regressions and 54 isolated PostgreSQL supervisor/recovery/status tests passed, plus three final acceptance-proof predicates (overlap). The Accounts status now distinguishes Waiting for gateway and Waiting for MT5 from Listening. The latter fixes a live worker being incorrectly shown as ready during a broker-read outage. Tested lost SL/TP/close replies are reconciled without duplicate sends; unproven effects remain blocked.

**Local PC left:** actual favorable-price SL-to-entry, actual broker/network outage and uncertain native response evidence, fresh-terminal retry (8.6e-f/8.8c), historical attribution/message audit (8.5e/2.1-2.2), sustained representative capacity (8.6g). Partial manual volume reductions still require reconciliation. The owner plans clean manual account onboarding tonight; no accounts or terminals were deleted in this continuation. **Live server:** deployment/security/recovery/load (8.7c-f/8.8d-e). **Payment + email:** production Whop/crypto/billing/sender acceptance (8.4d/g/8.3g). No new product phases.

## November 10 — existing local acceptance continuation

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

## November 10 — existing-phase update (no new phases)

8.6e–f / 8.8c: tested pending-cancel repair loaded into all three workers with positions preserved. Actual post-reload Exness TP1 close and runner break-even confirmed; no blind resend on repeat. 8.5e report evidence repaired and historical allocations resolved;15 legacy signal pairs and unknown origins remain. 2.1–2.2 retained audit rebuilt; it exposes remaining pending-replacement/compound-target implementation, not just market-open tests. [Detailed status, tests and remaining categories](product_reload_reporting_20261110.md). Risk and ML unchanged.

# P2: Telegram signal collection and evaluation

<!-- product-controller-reports-20261102-start -->
Product 8.5c owner controller reporting adapter/UI implemented; actual saved artifacts imported, no execution actions. Customer attribution and runtime readiness are not inferred. Next 8.5d automatic/incremental collection, then 8.5e complete coverage/ledger reconciliation. Current product table and evidence are in docs/p2_product_platform_plan.md and docs/product_controller_reporting_20261102.md. Existing trading/risk/ML roadmap untouched.
Final product regression: 239 tests passed in 164.608 seconds, including 14 browser journeys.
<!-- product-controller-reports-20261102-end -->

<!-- product-broker-reports-20261102-start -->
Product 8.5b implemented: bounded MT5 capture, exact account fingerprint import, append-only snapshot/history and responsive views. Actual 177 row source imported/replayed/reconciled;222 tests passed.8.5c controller heartbeat/incident adapter is next;8.5d scheduling and 8.5e full coverage/ledger attribution still partial. Existing risk/controller/ML unchanged. Current product phase table updated in docs/p 2_product_platform_plan.md.
<!-- product-broker-reports-20261102-end -->


<!-- native-android-roadmap-20261102-start -->
Product Phase8 roadmap expanded into explicit lettered subphases in docs/p2_product_platform_plan.md section10. Android8.2e–g/native acceptance8.8f planned; Capacitor superseded. Immediate work8.5b–e real read-only reporting, then8.4e–f/8.6c–g worker integration,8.7 deployment,8.8 real acceptance and9 launch. Existing demo and MetaApi gates retained; ML separate.
<!-- native-android-roadmap-20261102-end -->


<!-- product-django-final-20261102-start -->
## Product plan revision — Django templates (2026-11-02)

Current Phase8 plan is docs/p2_product_platform_plan.md. 8.2a homepage/identity,8.2b customer,8.2c owner,8.2d React retirement are implemented. Local billing/payment/report regression and8.6 HMAC simulated gateway,8.7 local recovery and8.8 browser acceptance passed196tests. No npm/Vite website required. Product remains disconnected from trading; real broker bridge/report ingestion/entitlement enforcement are next8.4–8.6 integration work, followed by real external/staging/native acceptance. Existing P2 acceptance/MetaApi ordering and all risk settings unchanged. ML is the other chat's scope.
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

Phase 8.4 manual payment code is implemented locally; Phase 8 customer release remains incomplete. Phase 7 MetaApi and other-chat ML are unchanged.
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
## November 1: product platform direction and Phase8 subphases

New product specification: [Django/PostgreSQL platform plan](p2_product_platform_plan.md).
This planning update supersedes older statements that a dashboard is outside the
future product scope; it does not rewrite historical P2 acceptance or enable live
trading. Phase8.1 foundation/User/tenants ->8.2UI ->8.3calendar billing/trials ->
8.4payments/entitlements ->8.5reports/incidents ->8.6root controls/worker bridge ->
8.7deployment/recovery ->8.8browser and multi-account demo acceptance. All planned,
not implemented. Offline web work can proceed before Phase7 broker migration.
Phase7 follows existing operational acceptance; Phase9 release remains gated.
Next implementation8.1; ML remains with the other chat. Clarify post-grace late
payment arithmetic and stop-all/open-position semantics before dependent code.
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


## October 22: owner-approved order of work; documentation only

This notice supersedes earlier deployment sequencing. No runtime implementation,
repair, training, data collection, risk-setting change or trading start/restart is
authorized by this planning turn. The owner will explicitly say when to fix next.

1. Next authorized repair (Phase 2.3b/c/f): investigate unresolved trade references
   and TP1-confirmation-dependent entry-stop instructions against complete message
   sequences. Bind explicit replies/context to the correct owned allocation;
   distinguish an explicit move-SL-to-entry command from an instruction conditional
   on TP1 actually closing. Test overlap, wrong targets, duplicates and restart
   behavior. Preserve the owner's risk settings. Do not implement until requested.
2. Finish Phase 2.1-2.2: the agreed ten active trading days and broker/message
   reconciliation on the existing local MT5 route. Keep evidence of defects and
   corrections; do not label an unverified or failed session an acceptance pass.
3. Then Phase 7.1: integrate MetaApi as the Linux-hosted broker route. Preserve the
   existing interpreter, linking and risk semantics; verify the exact demo server,
   required broker operations and service costs before deployment. No purchase or
   credential transfer is authorized by this plan update.
4. Phase 7.2: test migration separately with automated adapter tests, controlled
   demo orders and disconnect/restart/duplicate/reconciliation drills, followed
   by an initial target of 2-3 active trading days covering required scenarios.
   This is coverage-based acceptance, not an automatic time-based pass. Retain
   the original ten-day evidence; do not automatically restart ten days. Material
   behavior changes or critical failures require extending affected checks.
5. Phase 8 multi-user/accounting and Phase 9 real-money release remain later gates.

ML is a parallel research track, not required to enable MetaApi hosting. Phase
3.1 causal-data tooling exists. Phase 3.2's bounded extension is complete and
READY_FOR_PROTOCOL (all six exploratory sample floors pass); its development
sample is not an untouched final test. Next ML implementation: freeze costs,
features, decisions, baselines, chronological splits, acceptance criteria and a
later untouched evaluation interval. Then Phase 4 performs a bounded comparison
(maximum two model families/12 fits). An earlier four-fit Ridge/tree exit cycle
already ran and closed without promotion; no ML model controls demo orders.
Phases 5 shadow and 6 ML-assisted demo remain conditional on evidence and approval.
Do not confuse predictive exit research with language interpretation of provider
instructions. Explicit applicable instructions do not wait for model agreement.

Commands and file/function inventory are unchanged. There is no implemented
MetaApi start command yet. Supporting ML evidence: `docs/p2_exit_extension.md`
and `docs/p2_exit_baselines.md`. Current workflow repair details remain in
`docs/p2_management_precision_fix.md`. No runtime tests were needed or run for
this documentation-only update; validate the scoped documentation diff.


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


## October 20: owner equity-sizing revision and finite Phase 2 completion scope

Owner replaced fixed sizing and the fixed USD50 risk cap with equity tiers and
provider SL geometry. Per TP allocation: below100=0.01;100=0.02;600=0.03;
800=0.04;1000=0.05;1500=0.06;2000=0.08;3000=0.10;5000=0.12;
6000=0.15;8000=0.18;10000+=0.25 lots (USD thresholds inclusive).
Each signal has TWO allocations; total volume is twice the tier. Freeze equity
and volume per new signal; downgrade on a later signal if equity falls. Do not
resize existing positions or multiply the tier on DOUBLE LOTSIZE messages.
Actual provider SL is retained; a usual 20-price-unit distance is not a USD loss
limit and does not mandate a 20-unit stop on every signal. Native lot-step,
margin, account ownership, freshness and group-capacity checks remain.

Phase2.3a-f remaining work: reviewed full-sequence coverage and demonstrated
interpretation/linking repairs; provider-detail SL amendments; versioned sizing
and safe activation; integrated native/failure tests. No LLM installation is
required for the known workflow. An LLM is conditional on measured unresolved
language gaps, not a prerequisite and never an order sender. No market ML in
this execution work. Phase2.1-2.2 is the separate 10-active-day operational
review and can run alongside Phase3 data/protocol preparation. Do not mark
operational acceptance complete from offline tests or claim universal wording
coverage. Phases1 and3-9 retain the published roadmap scope.

Sizing/protection code and fake-broker tests are implemented. Production migration
is NOT applied. Owner selected temporary SL20 / TP1 5 / TP2 10 price units.
Current implementation/activation evidence is recorded in p2_equity_sizing.md.
This notice authorizes no controller start or broker order. Existing signed
runtime settings remain authoritative until a tested stopped-account migration;
do not hand-edit approvals or ledgers to enable the policy.


## October 20: Phase 2.3 provisional-entry extension (implemented; offline tests passed)

Owner explicitly requests immediate OPEN GOLD BUY/SELL entries, EXTRA entries,
and later details amending the same positions. Earlier 2.3f completion covered
complete envelopes, not this sequence. The runtime extension and fake-native sequence/restart tests are implemented.
21 new tests, 126 fixed acceptance checks, and the 780-message fake sequence
passed (128 reviewed expectations;652 unlabelled). Operational evidence remains. No trading start or
risk-setting changes are authorised by this task.

2.3a/b: recognise short calls and durably link the later full envelope; explicit
replies first, otherwise uniquely latest compatible call, never guess between
multiple unresolved groups. 2.3c/d: provisional SL/TP protection and guarded later
amendment. 2.3e: explicit EXTRA linked to an owned parent under existing limits.
2.3f: first-call execution, duplicates, edits, restart, stale messages, ambiguous
links, failed amendments, and aggregate risk regression tests.

Provisional policy v1: allocate at most total approved risk / allowed group count,
subtract the existing cost/slippage buffers, round the stop inward to broker tick
size, and use 1R/2R price distances for provisional TP1/TP2. Keep approved lots.
This is a transparent initial engineering policy, not an optimal exit claim.
Existing native margin, stop/freeze, protection and aggregate risk checks remain.
Missing or rejected later details leave provisional server protection intact.
No automatic timeout close, synthetic replay entry, or risk-limit increase.

Phase 2.1–2.2 operational acceptance must exercise this new sequence. Phase 3
causal data quality / bounded Phase 4 ML remain subsequent research work; neither
is required to obey an applicable provider instruction. P1 and phases 5–9 remain
as previously recorded.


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


## October 19 correction: intended channel workflow is NOT complete

**NOT READY FOR THE OWNER'S INTENDED DEMO WORKFLOW. Keep the controller stopped.**
This supersedes the earlier next-step instruction to resume/start for operational
acceptance. The previous 46-case pass covers supported single-pair behavior only;
it does not complete the requested overlapping-signal workflow.

### Next implementation: Phase 2.3e, with 2.3b–d integration

1. Maintain independent durable trade groups for overlapping initial signals,
   with provider/source identity, original and correction references, allocation
   ownership, broker tickets, pending/fill/close state and lineage for add-ons/hedges.
2. Route close/hold/SL/TP instructions to the correct group and allocation. Prefer
   exact replies and explicit references; do not blindly target the newest trade.
   Ambiguous references must remain visible and blocked rather than guessing.
3. Support reviewed explicit hedge/add-on instructions through normal entry and
   reservation checks. An opposite hedge must not accidentally close/replace the
   original group. Do not infer an entry from commentary or incomplete instructions.
4. Enforce account-wide exposure, margin and reserved risk across all groups before
   each send. Identify every current single-pair blocker. Do not silently raise
   risk, lot or exposure settings, or credit a hedge as eliminating gross risk.
   If a saved one-group cap prevents concurrency, document the exact constraint
   and prepare a concrete reviewed policy change before requesting approval.
   Code support alone cannot be called ready while approved settings block it.

### Phase 2.3f: intended-workflow acceptance (still outstanding)

Test the full saved October12–16 message sequences, not just isolated phrases,
covering overlapping groups, hedge/add-on lineage, linked management, pending-fill
races, partial fills, duplicate/revised messages, disconnects and restart. Include
fake-broker execution assertions and per-message reasons for actions/rejections.
Report supported versus blocked messages separately; unlabelled messages are not
accuracy evidence. Passing old tests is regression evidence, not completion.

**Say READY FOR YOUR INTENDED DEMO WORKFLOW only after these behaviors pass and
approved settings permit the intended supported concurrency.** List remaining
language/policy limits clearly; this is not a promise to act on every message.
Then seek explicit restart instruction, reconcile against current MT5 state, and
start the Phase2.1–2.2 observed operational acceptance. Actual broker verification
remains separate from offline readiness. No trading starts from a plan update.

Phases3–6 (causal data, bounded ML, recommendation/shadow and ML demo),7 hosting,
8 multi-user and9 live release retain their gates. ML does not replace explicit
management routing or deterministic execution/risk controls. P1 is unchanged.

This update changes documentation only: no runtime implementation, tests, orders,
halt clearing, risk/approval changes or .env edits were performed for this correction.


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

## October 15 owner-directed demo risk correction

Phase 2.3: remove indefinite cumulative-loss gating from entry and recovery,
keeping the existing per-pair USD50 and margin/exposure checks. Phase 2.1–2.2:
report the removed rule and loaded version explicitly. This is implemented in
signal-risk-4; no daily/weekly replacement rule was selected. Loss history stays.
Next is operator restart and observed fresh-signal/management acceptance. The
existing data/ML phases are unchanged. See p2_loss_gate_removal_20261015.md.

## Reliability update — 9 October 2026

Phase 2.3 guarded execution and 2.1–2.2 monitoring: two observed shutdown paths
repaired in `resilient-execution-3`; 387 affected tests passed. Operational
acceptance still requires fresh broker events after operator restart. This is
repair work within the existing phases, not a new research phase. Next: verify
continued management and later-signal handling in demo operation. No new ML,
lot sizing, risk limit or P1 plan change. See `p2_shutdown_repairs_20261009.md`.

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

## VIP migration completed — 24 September 2026

Same P2 system now selects VIP only, with a separate reviewed parser profile and
provider identity. Free source history remains; no account ledger or loss reset.
17 complete snapshots parsed from100 bounded historical messages; no trading
outcomes evaluated.734 tests passed; read-only account check flat/connected.
Owner starts usual demo command; no new risk approval or forced rehearsal added.
Next stays Phase2 fresh VIP observation/acceptance. This migration is not a new
phase or renewed ML experiment. See p2_vip_switch.md for commands and limits.

## Phase 2 health evidence refinement — 24 September 2026

The existing acceptance watcher now retains unhealthy states and recovery
transitions, with sampling gaps marked unknown. See p2_health_history.md.
This completes a missing operational-history detail in Phase2 tooling; it is
not a new phase or acceptance PASS.8 new and28 existing reporting tests passed.
Real report2 sampled dates/0 complete pairs, prior-20.47 separate. Current target
remains10 observed market dates/10 complete pairs, then explicit acceptance/P1
findings. No trading change, VIP switch or additional ML cycle.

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

## Reporting/product clarification - 18 September 2026

One-account local demo remains the immediate finish line. Owner requests a local
report page now (implemented; see p2_account_report.md), and later automatic signal
execution across opted-in users with private P&L, broker costs and service-charge
reports. Preserve per-account risk/state/consent and billing isolation as described
in deployment_and_multiuser_plan.md. Multi-account live execution and fee terms
are not approved or implemented. Draft demo limits remain unapproved.

## Current agreed plan: Exness demo, three bounded stages — 16 September 2026

This section supersedes older P2 next-step and broker-selection notices below.
The finish line is the first automatically placed, inspected **Exness demo** order
from a fresh eligible Telegram signal, after verification and owner approval of
the exact execution settings. This is a plan, not implemented execution or an
authorization to place orders now. Real-money trading remains out of scope.

### Stage 1 — Exness connection and available data

Guide the owner through Exness MT5 demo setup; obtain account type and the exact
server/symbol locally, never credentials in chat. Adapt the existing ICMarkets-only
P2 reader/validation without changing P1. Verify fresh bid/ask, clock convention,
contract size, lot steps, stop/freeze restrictions and relevant account costs/mode.
Inventory accessible Telegram history and available Exness bid/ask history.

**Deliverable:** successful short paired capture and explicit historical coverage.
Current status: COMPLETE for connection and access feasibility. Exness live
capture passed; 3,000 raw ticks saved/reverified at June 19, August 17 and September
15. 406 P2 tests pass. This does not establish continuous three-month coverage;
Stage 2 retrieves and audits the fixed cohort's full signal windows. Telegram
inventory last observed 846 messages/850 backfill revisions, Sep 4–16 publications.
No new trading outcome. [Evidence and commands](p2_exness_history.md).
Prior ICMarkets results remain evidence for that broker, not Exness fills/costs.

### Stage 2 — One fixed original-SL versus moved-SL comparison

Freeze one historical window of at most three months and at most 500 qualifying
initial signals, selected chronologically before examining outcomes. Record exact
dates and selection rules before the replay. Include missing/unresolved cases in
the coverage report; do not select only winners or assume 500 usable signals exist.
Unavailable edits or original message versions limit historical reconstruction.

Use identical signals, entry assumptions, two equal allocations, costs and price
paths for both policies: (A) keep the provider's original SL after TP1; (B) move
the remaining allocation's SL to its actual entry after TP1. Policy A is the
reference; policy B must demonstrate its benefit rather than being assumed safer.
The owner's 4409-entry/4408.99-SL example means a 0.01 price offset, not a one-cent
account loss. It is not an adopted default or a universal broker requirement.

**Deliverable:** one report distinguishing original SL before TP1, TP1 then
original SL versus TP2, premature moved-stop exits, avoided original-SL losses,
simulated net results, drawdown and overlapping exposure. Report incomplete paths
separately. A later TP2 touch is not an executed TP2 after a moved-stop exit.
Choose a documented demo policy, or identify a concrete reason neither should
proceed. Do not repeatedly tune or extend the sample until results look good.
Current status: fixed comparison COMPLETE on 139 recognized initial signals.
99 completed/usable paired cases: 77 both-policy TP1/TP2, 12 premature moved-stop
exits before original-policy TP2, nine original-SL-before-TP1 cases, one TP1 then
original SL. 40 remain outside paired completed P&L. Keeping original SL had higher
gross result (94.8530 versus 82.3885 normalized price units). Proposed first demo
policy: KEEP ORIGINAL SL. Exact execution settings remain subject to owner approval.
Owner accepts this recognized subset as sufficient for controlled demo preparation;
full parser coverage is a limitation, not another required bulk-history stage.
417 P2 tests passed at study completion; 655 Exness batches and the timing report inspected.
[Full results, limitations and commands](p2_stop_study.md). No orders or ML ran.

### Stage 3 — Demo execution, verification and first eligible order

Implement demo-only execution for the selected policy. Present one configuration
covering account type, total size across both allocations, entry/expiry policy,
maximum simultaneous exposure and demo loss limit. Verify broker acceptance,
initial SL/TP, partial exits, rejects, duplicate prevention, stop switch and restart
reconciliation. Complete recorder/simulator checks and one new signal through the
live shadow workflow; no orders during that shadow verification. Test fault cases
offline before enabling demo. After checks pass and the owner approves the exact
settings, activate for the next eligible signal and inspect the actual order/fill.

**Deliverable:** first verified demo order plus its management/monitoring record.
Current status: STARTED. Core, real Exness preflight, foreground fresh-signal
rehearsal and guarded native demo adapter are implemented. Native sends were
exercised ONLY with fake broker responses. Persistent loss/deal reconciliation and
read-only account inspection are added. Foreground activation/approval controller,
one successful fresh-signal rehearsal and exact risk/loss approval remain.
Owner chooses a $100 start and two .01-lot trades; original SL, TP1/TP2. Existing
$50 combined-risk/$100 loss draft is unchanged and unapproved. No more bulk-history
gate. [Current native workflow and evidence](p2_native_demo.md).
The first verified demo order completes the milestone, not profitability or
real-money approval.

### Scope, timing and blockers

- Target three bounded implementation tasks, not necessarily three messages.
  Planning estimate: 3–5 active working days after Exness setup, roughly one
  calendar week if data, connectivity and tests cooperate. It is not a guaranteed
  deadline; signal arrival and usage limits can delay completion.
- Measure account usage before/after stages. No fixed percentage estimate or
  promise that remaining Plus allowance covers the work. Run bulk replay in local
  Python without LLM calls; an inactive chat does not develop or monitor software.
- Preserve correctness checks for orders/risk. Name concrete blockers and the
  required action promptly; do not add unrelated work while blocked or conceal a
  schedule change. If evidence cannot support proceeding, explain why directly.
- No ML, dashboards, VPS, paid APIs, extra strategies or P1 work on this path.
  P1 profitability and guaranteed P2 profitability are not prerequisites for a
  controlled demo experiment. Telegram-derived ML/training and automatic P1 joins
  remain excluded; separate future research plans do not change those constraints.
- Preserve P1's next step: `LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`.

The initial plan update was documentation-only. Stage 1 code now includes Exness
support as recorded above; no orders or new signal outcome have been produced.

## Quote readiness — 15 September 2026

Readiness diagnostics and stop-on-bad-quotes rotation implemented; 389 tests pass.
Current real check blocked by MT5 connection timeout. Next: restore connectivity,
clean short capture, explicit shadow assumptions, then extended collection.
No new trading outcome. [Guide and evidence](p2_capture_loop.md).

## P2 operational progress — 15 September 2026

Bounded capture rotation and explicit restart/resume are implemented and tested.
The real two-segment smoke rotated correctly but returned stale quotes, so no new
signal outcome was evaluated. Next: verify fresh paired quotes, finish the explicit
shadow assumptions and run an extended forward trial, then build the combined
receipt-based report. Inline evaluation, automatic service restart and deployment
remain future work. Exact evidence and commands: [p2_capture_loop.md](p2_capture_loop.md).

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

Latest P2, 10 September: automatic signal-path report implemented; 267 tests pass.
Real build/check independently reproduced the same five completed TP1/TP2 paths,
with timestamp ledger, charts and source-bound report invalidation. No new price
sample, actual execution or profitability finding. Full evidence/commands:
p2_signal_report.md. Next BUILD_P2_ACCOUNT_COST_EVIDENCE, then broker/risk/lot
binding and prospective shadow. The six-month research plan remains separate;
no Telegram-derived training/P1 join. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No .env changes or P1 reruns.

Owner's separate long-term proposal is now documented in
[p1_p2_six_month_research_plan.md](p1_p2_six_month_research_plan.md): at least six
months of chronological evidence toward an independent gold model, with explicit
data provenance, permitted-use boundaries and later evaluation. This is a proposed
program, not a collection/training launch. Immediate P2 next stays
BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT; P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No new code/tests/data this turn.

Latest P2 clarification, 10 September: verified and plotted five saved signal
paths; all show entry -> TP1 -> moved SL -> TP2. Positive gross sample results do
not establish account profitability; full initial-SL payoff asymmetry is recorded
in p2_chronology_review.md. User prioritizes timestamped path/SL/TP visual analysis;
TP3/4 later. Next: BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT with privacy invalidation,
then actual cost evidence and prospective shadow. No Telegram-derived AI/ML/P1
training join; premium onboarding reuses code but requires its own profile/evidence.
No new runtime code or suite run; previous 251 tests remain. P1 next unchanged:
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest P2, 10 September: same five-signal history extended to five hours in a
new bounded/resumable run; strict-zone vs touch-market entry policies now explicit.
251 tests pass. Real 1525-page/535466-quote dataset independently verified, with
175 original pages preserved byte-for-byte. All five show initial entry/TP1/TP2
observations; gaps/ambiguities and incomplete historical evidence remain explicit.
Managed touch-market replay with 0.10 extra slippage completes TP1/TP2 for all
five; net remains unknown. Empty pages are outside the simulated holding periods.
Full managed results, commands and limits: p2_extended_history.md. The horizon
was chosen after observing later claims; this is exploratory, not untouched
profitability evidence. Next cost evidence/broker mechanics/prospective coverage.
P1 next LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no ML/orders/P1 rerun.

Latest P2, 10 September: chronological batch offsets and bounded cost-scenario
comparison implemented; 241 tests pass. Five more signals downloaded and eight
archive scenarios inspected: four paths still open after 30 minutes, one no-entry
at zero extra slippage. Linked target claims on four occur 38-244 minutes after
publication; outside our window, not price-verified. Single-price entries explain
why the unchanged strict fill-zone policy rejects positive slippage. No loss or
profitability conclusion. Next: longer bounded coverage, explicit entry semantics,
measured account costs and broker/risk rules. Full evidence: p2_sensitivity.md.
No P1 runs/ML/orders; P1 next LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest 10 September implementation: conditional managed historical replay is
built; 233 tests pass. Source-time updates, two TP allocations/survivor entry-stop,
explicit spread/latency/slippage scenarios and optional price-unit fees now work.
Real three-signal sample: two complete TP1+TP2 paths in both archive/reference
scenarios, one no-entry; no net/account P&L. Full evidence/limits/commands:
p2_historical_replay.md. Next is account cost evidence, broader unbiased coverage,
scenario sensitivity and broker/risk/lot mechanics before execution. No ML/P1 join.
The older first-level-only/history-pending notices below are superseded.

Latest 10 September: bounded historical broker retrieval/review implemented and
real-run verified; see p2_history.md. Three latest signals now have pre-signal
context; two show initial entry/TP1/TP2 observations and one unresolved entry.
History/live timestamps and midpoints match in a reference minute but spread does
not: live bid/ask is 0.05 wider per side. No universal past adjustment, win rate or
P&L inferred. 210 tests pass. Next is evidence-bounded account/cost scenarios and
chronological two-allocation historical reconstruction, followed by expanded
coverage independent of outcomes. Existing owner/ML/P1 constraints remain.

Latest 10 September implementation: first descriptive pre-signal context report
is built and saved-file verified; 190 P2 tests pass. See p2_context.md. The real
report retains all 30 signals as missing matching pre-signal prices; linked
claims exist for TP1 on 22 and TP2 on 22, with no measured outcomes. Context does
not filter signals. Next data slice is bounded broker history for the relevant
windows (or longer prospective overlap), followed by broader context/target
chronology and the still-pending cost/scenario contract. The refinement below is
now partially implemented; repeated levels/channels/breakout/retest remain planned.

## Owner refinement: investigate signal outcomes and preceding market movement

Recorded 9 September 2026 after paired-capture verification. The owner observes
frequent TP1/TP2 hits and requests analysis of market movement before each signal,
with ML considered only if needed. This is a hypothesis to investigate, not a
verified hit rate or a requirement to make the measured result positive.

Extend COMPLETE_P2_CAPTURE_BOUND_COST_SCENARIO_AND_REPLAY with a descriptive
pre-signal context report. Start with deterministic broker-price measurements:
returns/trend, range and volatility, causal swings/repeated levels, proximity to
support/resistance, breakout/retest and spread. Only completed bars/quotes before
the cutoff may inform context; a swing requiring later confirmation is not yet
available. Report data coverage and lookback choices explicitly. Do not silently
turn these measurements into filters that discard provider signals. Preserve P1's
independent graph-first work and saved development protocol; no P1 rerun required.

Maintain distinct findings for each retained signal: provider TP claims; price
path evidence for entry, TP1, TP2 and SL chronology; executable two-allocation
scenario outcome after spread/costs; and software/input/coverage uncertainty.
Unknown, unparsed, unavailable or insufficient-history cases are not automatic
losses or wins. Keep their counts and reasons visible in the denominator/coverage
report. Investigate parsing, entry assumptions, timing and missing prices before
attributing a mismatch to provider performance. Genuine negative results remain
negative; do not tune assumptions or delete cases to force a favorable outcome.
Report TP1 and TP2 separately, including whether SL occurred before the target.

Accessible old signals may support a separately labelled historical reconstruction
when corresponding broker history exists. They remain ineligible for fresh
orders; reconstruction cannot invent original receipt times or missing edits.
Current saved quote minute is not historical coverage for the older signals.
Keep any future context-based selection policy separate from the provider-only
baseline and evaluate it on later held-out observations.

ML is conditional future research, not implemented or required for these initial
measurements. Preserve the existing no-Telegram-derived-ML boundary: do not use
message text, signal-selected training rows or signal outcome labels for training,
tuning or model selection. A future independent market-data model requires its
own permitted dataset and chronology-preserving evaluation; learning from provider
signals requires separately licensed data and applicable terms review as already
recorded. No LLM parser fallback, P1 training join or order execution is authorized.

This turn changes planning/documentation only. No new message-body or market-path
analysis, code, tests, collection or ML was run. The prior 171 passing tests verify
software; they establish no TP rate. Next implementation should add context and
outcome explanations alongside the pending cost/scenario binding, retaining
explicit uncertainty instead of overly restrictive automatic strategy rejection.

Latest status: PAIRED_READ_ONLY_CAPTURE_VERIFIED_COST_SCENARIO_PENDING.
The paired quote/Telegram slice is implemented and the clean 60-second real run
exported 173 distinct quotes from 230 snapshots, with 171 P2 tests passing.
No new live signal revision occurred in that clean minute; no provider P&L.
Next: COMPLETE_P2_CAPTURE_BOUND_COST_SCENARIO_AND_REPLAY. Cost evidence and explicit
experimental assumptions remain incomplete; no orders or ML. See
[p2_quote_capture.md](p2_quote_capture.md) and the latest p2_handoff.md for inspected
artifacts and commands. Previous status entries below are historical.

Decision date: 6 September 2026. Updated 9 September 2026.
Status: OFFLINE_BID_ASK_REPLAY_SLICE_VERIFIED_PAIRED_QUOTES_PENDING.

Latest 9 September replay: first offline bid/ask engine implemented and verified
with 151 P2 tests. Actual saved-data audit excludes 12 backfilled signals; no real
quote input or provider P&L. Invented two-target fixture reconciles to 27.46 USD
net under fictional costs. Full command/results/limitations: p2_shadow_replay.md.
Next: BUILD_P2_PAIRED_READ_ONLY_QUOTE_CAPTURE with measured costs/specs, then
paired new-message/quote replay. No continuous shadow/broker gate/ML/orders yet.

Previous 9 September: deterministic update parsing and causal provider lifecycle
are implemented. 110 P2 tests pass. Agent-run saved replay links 9 updates to 12
signals, preserves timing/identity, and leaves ambiguous cases unresolved. Durable
source/dependency checks pass; repeated runs do not duplicate output. Source
changes/privacy removal invalidate the cross-message cache. All execution disabled.
See p2_lifecycle.md. Next: BUILD_P2_BID_ASK_SHADOW_REPLAY; no price/ML/orders yet.

Latest correction, 8 September: owner explicitly requested representative saved
message review for deterministic parser development. Three reviewed signals
established the full provider heading/footer, TP numbering and SL @ format.
Version 1.1.0 extracts 12 distinct saved signals and rejects one SELL with SL below
entry. 83 tests pass; repeat writes zero. This supersedes the zero-coverage status.
Next: BUILD_P2_CAUSAL_SIGNAL_LIFECYCLE_AND_UPDATE_PARSING before broker-price shadow.

Latest 8 September: strict explicit gold parser and source-attached results are
implemented; 80 P2 tests passed. Real pass examined 200 historical revisions and
accepted zero: current grammar does not yet cover the channel's forms. Next:
EXTEND_PROVIDER_GRAMMAR_WITH_SYNTHETIC_FORMAT_FIXTURES, then causal reply/lifecycle
resolution before shadow prices. See p2_parser.md for commands and measured limits.
Alias registration is not a validated provider adapter. Older notices are history.

8 September: owner selected `https://t.me/FXTradingVision` as the public target.
Local authentication, allowlist and recording configuration are now operational.
Agent-run 60-second connection retained 200 historical revisions, no errors,
and stopped cleanly; a separate journal replay confirmed persistence/checkpoint
and timestamp metadata. No new live event arrived. 55 offline tests passed.
No provider retention entitlement or completed terms review is inferred from config.

The recorder milestone below is now implemented using Telethon 1.44.0 in the
existing venv: local authentication, bounded history/live capture, durable raw-file
journaling, privacy and status. Read `p2_recorder.md` for actual commands and
limitations, and `p2_handoff.md` for verification. Real Telegram history and a
timed connection are verified. Next: deterministic parsing using synthetic
fixtures; actual live message/edit/delete observation remains pending.
All downstream trading/evaluation/ML boundaries remain unchanged.

## Ownership and product goal

P2 is a subsystem of the existing `trade_ai` Python package. A separate chat owns
its implementation; it is not another repository, environment, or application
framework. The owner wants to receive gold signals from premium Telegram channels,
extract their instructions, measure what could be executed on ICMarkets, and
eventually follow them through approved demo execution. P1 is the independent
graph-first market research system. Future combination is an experiment, not an
assumption that agreement improves profitability.

Read `AGENTS.md` and `trading_system_blueprint.tex` as controlling instructions.
This plan adds a provider-signal source within their collector/policy/risk/service
boundaries. It does not authorize orders. The original `.tex` is unchanged.

Use the same Windows root, `venv`, editable install, MT5 reader, and suitable
shared schemas. Keep new domain code under `src/trading_app/p2/` and CLI wrappers
under `src/trading_app/services/p2_*.py`. Do not refactor P1 to start P2.

## Start small, make a working system

The owner explicitly rejected endless preliminary audits. Build a small vertical
slice: connect, record, parse, replay, explain. Use software correctness and
honest evidence requirements from the start. An unprofitable prototype may still
be useful for debugging and comparison; do not demand production profitability
before allowing local recording or experimental shadow evaluation.

Start with one chosen channel. Carry stable provider and channel identities in
all persistent records so a second provider can be added without rebuilding.
Traders Paradise and FX Trading Vision were examples mentioned by the owner, not
confirmed identities, access permissions, selected channels, or verified results.
The advertised 70-80% TP hit rates have not been independently measured here.

## Delivery sequence

1. **Completed scaffold:** event types, receive-only interface, fake source,
   allowlist filter, offline selftest, tests, documents. No real recordings.
2. **Implemented; history/timed connection verified, live event pending: recorder.** Choose and document a
   maintained Telegram user-client adapter; TDLib is the initial candidate, not
   an installed dependency. Implement local authentication, explicit chat
   selection, bounded history retrieval, live observations, durable storage,
   edits/deletion handling, reconnect/checkpoints, and a health/status command.
   Complete offline tests before the owner authenticates locally.
3. **Provider parser and initial causal lifecycle implemented.** Extract BUY/SELL, gold symbol, entry
   range, SL, targets, expiry where explicit, replies, and amendments. Classify
   new signal, modify SL, provider TP claim, close, cancel, and irrelevant text.
   Unknown or ambiguous numbers/instructions remain unparsed for review; do not
   use an LLM fallback or invent SL/TP. Store parser version and source revision.
   The strict grammar now supports reviewed compound updates and explicit reply
   chains; the saved sample has 12 signals and 9 linked updates. Unsupported,
   global, stale and contradictory instructions remain unresolved. This is
   source-receipt reconstruction, not proof of live availability or broker fills.
4. **Offline quote replay slice implemented; paired real capture/continuous shadow pending.** Follow candidates without orders,
   explain every entry/rejection/exit, reconcile simple cases by hand, report
   uncertainty and after-cost results. P1 profitability is not a prerequisite.
5. **Optional continuous hosting.** Once the local recorder and shadow process
   work, prepare a Windows host running MT5 and Python, restart recovery, health
   alerts, backups, and private report export. No hosting purchase or deployment
   is authorized by this scaffold. The program runs continuously; the chat does
   not watch it continuously.
6. **Demo execution after explicit approval and operational readiness.** Test
   sizing, fills, protective stops, partial exits, duplicates, reconciliation,
   and recovery, with shadow results alongside demo results. A working recorder
   alone is not approval. Live execution remains a later separate approval.
7. **Provider comparison and possible P1 combination.** Compare P1 alone, each
   P2 provider alone, and permitted deterministic combination policies. Review
   applicable data terms before linking Telegram-derived inputs to any ML use.

## Telegram access and confidentiality

The user does not own the example channels. Bot API access depends on a bot
actually being allowed into the relevant chat; bot ownership alone grants no
access. Use the owner's legitimately authorized user-client access. MTProto is
the Telegram client protocol; TDLib is a client library, not another data source.
Do not join channels, send messages, bypass protection, or download attachments
indiscriminately. Handle the platform's required privacy/deletion behavior.

Use an application allowlist before writing channel content to P2 storage.
A user client may itself cache other chat metadata; do not claim this filter
prevents all client-side caching. Treat the entire session directory as secret.

Authentication values belong in ignored `.env` or private local configuration;
session/database files belong under ignored `.secrets/p2/`. Codes and 2FA
passwords should be entered in the owner's local terminal, never in chat or
committed files. Do not print raw credentials, phone/account numbers, or private
message content in routine logs or handoff files. Back up only with appropriate
access protection. Ignore rules are not encryption or filesystem access control.

The adapter implementation must add its actual, supported configuration keys to
a sanitized example. This scaffold does not load Telegram settings, so it does
not add misleading unused keys to `.env.example`. Preserve the owner's ICMarkets
and Exness blocks (XAUUSD versus XAUUSDm; one commented out). Do not read `.env`
just to write documentation. Do not assume account pricing or commission from a
server label; verify it before cost calculations. No paid API or new subscription.

## Observation and persistence contract

- Preserve transport namespace, chat ID and message ID; native identifiers may
  differ between TDLib and other MTProto clients. Map providers explicitly.
- Record NEW, EDIT, DELETE, text/caption, reply linkage, source publication/edit
  times where supplied, actual local observation time, schema/adapter version,
  and capture mode. Unsupported media stays unsupported, not guessed text.
- Distinguish `HISTORICAL_BACKFILL` from `LIVE_CAPTURE`. The former still has a
  real retrieval time, but no known original local arrival time. A recovered
  update after downtime also cannot prove timely original receipt.
- A message identity is not a revision identity: keep distinguishable revisions
  and deduplicate repeated deliveries without losing edits or cancellations.
- Persist before advancing the restart checkpoint. Add crash/replay tests.
- Telegram history may omit inaccessible/deleted material and earlier edit
  versions. A missing numeric ID is not proof of a deleted losing signal.
- Deletion handling must comply with platform/provider retention requirements.
  Prefer a permitted metadata tombstone; an append-only audit is not permission
  to retain erased/protected content forever.
- Planned storage: `data/p2/raw/`, `data/p2/state/`, `data/p2/reports/`; all ignored.
  Create them when the recorder actually needs them, not as tracked empty folders.

## Signal lifecycle and execution assumptions for later stages

Use separate per-provider states with stable signal IDs. Candidate states:
RECEIVED, PARSED, REJECTED, WAITING_FOR_ENTRY, ENTRY_ELIGIBLE, EXPIRED,
CANCELLED, SHADOW_OPEN, TP1_HIT, SL_MOVED_TO_ENTRY, TP2_HIT, STOPPED,
CLOSED_BY_PROVIDER, and outcome-uncertain where price evidence is missing.
These are design names, not implemented enum values yet.

Example: BUY GOLD 3362-3365, SL 3355, TP1 3370, TP2 3375.
Use current broker ask for a long entry and bid for long exits; reverse for a
short. Check broker/source price differences, quote age, spread, arrival delay,
stop geometry and configured exposure. If entry is missed, wait under a declared
expiry and revalidate or reject; do not chase or enter an old backfilled signal.
A provider's 'TP HIT' post is a claim, not evidence of our executable fill.

The owner's requested reference is two equal-size allocations: A exits at TP1,
B at TP2, both initially protected by the provider SL. After TP1, B's stop moves
to its entry under the declared policy. This does not guarantee breakeven after
commission, spread, slippage or gaps. For real demo mechanics, inspect hedging
versus netting: two tickets or one position with a partial close may be required.
Round volume to broker limits without exceeding the combined monetary risk.
No approved risk amounts, timeout, pricing tier or commission are set yet.

Measure counts, entry availability, parse failures, delays, completed/uncertain
outcomes, TP/SL ordering, provider updates, cost-adjusted P&L, expectancy,
drawdown and favorable/adverse excursions. Separate historical assumptions,
live shadow observations and actual demo fills. Overlapping/copied signals from
different channels are not independent votes and must not multiply exposure.
Final use of one or several providers depends on measured incremental value.

## ML and integration boundary

P1 continues training only on permitted market/context datasets. P2 is currently
deterministic collection/parsing/evaluation. No Telegram-derived ML training,
fine-tuning, model selection, or programmatic LLM parser/fallback is authorized.
The owner explicitly requested representative example review for deterministic
code development; do not misstate that as an inability to inspect saved messages.
Keep raw recorded examples out of tracked fixtures/docs. Current
Telegram terms restrict broader AI/ML use too; deterministic parsing is not a
blanket permission for all retention or downstream integrations.

The owner is interested in later learning from provider signals. That remains a
conditional future idea requiring an independently obtained, appropriately
licensed source and review of all applicable terms. A premium subscription or
exporting Telegram data into another folder does not itself grant ML rights.

Keep the possible combination interface structured and versioned: source kind,
provider/model version, decision time, source references, instrument, direction,
entry/expiry, invalidation, targets, quality, and reason codes. A P2 signal does
not have a calibrated probability just because it has TP levels. Compare combined
policies before promotion; conflicting forecasts need an explicit policy.

## Host access and coordination

Run locally first. Later, the service processes signals when chats are closed.
Health reports distinguish idle channels from a failed connection. Use checkpoint
recovery, bounded backoff/rate-limit handling, storage checks and stale-price
handling. Do not call a missing market interval a winning trade.

Reports can be exported locally or pulled through separately configured secure
server access; no permanent assistant access or scheduled monitoring exists now.
No public dashboard/FastAPI/multi-user system is required for this phase.

One writer at a time in the shared working directory. The P2 chat updates its
handoff and the shared documentation after meaningful work. This chat can then
inspect them and report progress when asked. Concurrent development later would
need deliberately coordinated Git worktrees and integration; never blindly
copy or overwrite the dirty working tree.

## Official references checked 6 September 2026

- [Telegram API terms](https://core.telegram.org/api/terms), especially section 1.5.
- [TDLib getting started](https://core.telegram.org/tdlib/getting-started): user
  authorization, update handling and accessible history retrieval.
- [Bot FAQ](https://core.telegram.org/bots/faq): bot visibility depends on chat access.

Recheck the applicable terms and adapter documentation before enabling real access.


<!-- management-unsent-20261030-start -->
## October 30: management timing repair status

2.3c/2.3f:known-unsent SL/TP expiry and stale quote handling implemented;
184 distinct tests pass, including21 new tests and9 full-controller streams.
See docs/p2_management_unsent_recovery.md. Saved legacy incident recovery and
real-runtime observation remain; no automatic restart or risk changes.
2.1–2.2 operational acceptance is not closed by these tests. Separate pending
replacement/compound instruction/ambiguous linking work remains as recorded
in the eight-day audit. ML work remains with the other chat.
<!-- management-unsent-20261030-end -->
