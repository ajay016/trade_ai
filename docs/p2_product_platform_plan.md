November 17 — Supersedes the PC-restart instruction: owner panel now provides Operations → Reload trading services with scoped Windows task/Python-tree checks, confirmation and inline feedback. Account recovery is a prominent red alert; progress/listening have distinct states. 25 isolated tests and the harmless Windows task reload/preservation test passed. No operational trading reload, orders, risk or ML changes; owner executes next. [Panel steps and results](product_panel_service_reload_20261117.md). No new environment variables.

November 17 — Recovery warnings now explain stopped trading, the Resume trading action and conditional success. Resume acknowledgement survives the immediate status poll. 15 isolated tests passed, plus the expanded progress/failure browser regression. No trading reload/resume, orders, risk or ML changes. Owner steps and tests: [recovery UI repair](product_recovery_message_ui_20261117.md). No new environment variables.

## November 16 — zero-margin and recovery repair (existing 8.6c / 8.6e–f / 8.8c)

**Local PC:** repaired shared demo/live zero-margin calculation and reservation validation, separated signed account observations from new-entry funding gates, and fixed paced read-only recovery retries and specific diagnostics. Risk policy, missed messages, running trading services and ML remain unchanged. Synthetic mode tests and isolated PostgreSQL checks are documented in [the repair report](product_zero_margin_recovery_20261116.md). No real-money trades or service reload was performed. The actual order-disabled real-account reconciliation passed at 16:09:41 UTC with one position preserved, zero sends and USD89.75 equity (balance USD90.00), superseding the earlier zero-balance observation. The worker remains BLOCKED with no active lease; it is not claimed listening. The final historical generic recovery error has no retained underlying exception.

**Live server:** controlled deployment and operational acceptance remain. **Payment + email:** unchanged. No new phase, migration or environment variable. Next step is controlled loading and observation of new activity, subject to the no-real-trades boundary; do not replay missed signals.

## November 16 — billing-access flow (existing 8.2b–c / 8.3b–g / 8.4c–f / 8.6c / 8.8a,c)

**Local PC:** implemented readable customer-wide subscription/payment notices, prominent Pay now links, provider-independent bills with remaining amounts/deadlines, server-side invoice filters, and an idempotent missing-renewal fallback. Existing manual/verified-provider settlement and per-send subscription enforcement are exercised together. Payment restores billing eligibility after all overdue dues clear; management continues and deliberately disabled accounts stay stopped. See [billing-access implementation and test report](product_billing_access_completion_20261116.md) for exact validation, screen navigation and commands.

**Live server:** deployed scheduler supervision, HTTPS, alerts and production end-to-end acceptance remain. **Payment + email:** actual provider selection/configuration and external receipt acceptance remain; existing NOWPayments adapter retained without activation, Whop/Cryptomus deferred. No actual payments, subscription changes, account recovery, trading-process changes, risk changes or ML work in this implementation. No new .env variables or migrations. This is completion of this bounded billing-access scope, not a new phase or a claim of production readiness.

## November 16 — account expiry and payment notices (existing 8.2b–c / 8.4f / 8.6e–f / 8.8c)

Account cards now distinguish expired app permission, expired trial/subscription, overdue payment, payment review and inactive customer access, with readable UTC deadlines and role-appropriate actions. Explicit **Renew permission & resume** preserves the exact approved risk policy and queues reconciliation; it cannot renew revoked permission or bypass billing. Existing automatic-renewal opt-ins remain unchanged (both saved broker presets currently have renewal off). No operational account activation, orders, payment mutation, worker restart, risk or ML changes.

128 final combined isolated tests passed (earlier focused follow-ups overlap), including Chromium owner/customer Demo/Real at desktop/tablet/mobile sizes and inline recovery-error feedback. [Implementation, verification, UI steps, commands and remaining categories](product_account_expiry_ui_20261116.md). Actual demo permission recovery/trial restoration remain explicit operator actions, not claimed complete by UI tests. No migration or new environment variables.

## November 15 - crypto provider portability (existing 8.4b-d/g, 8.8a,c)

NOWPayments remains selected; Cryptomus is a future candidate awaiting confirmation; Whop is deferred. Shared crypto checkout/settlement now uses provider adapters. Existing checkouts retain their provider/environment, external IDs are scoped by both, old receipts keep working after new-checkout routing changes, and cross-provider callbacks are rejected. Only NOWPayments is implemented. Optional new `WEB_CRYPTO_PROVIDER=nowpayments` is documented in `web/.env.example`; no actual `.env` change required.

Full isolated billing suite: 135 passed; final 7 focused provider/backfill tests passed (overlap). Django checks clean. Billing migration 0016 applied after a 104-table database backup. Trading processes, risk settings and ML unchanged; no external payment was sent. [Implementation, tests, commands and remaining categories](product_crypto_provider_portability_20261115.md). Local provider-separation code is complete; provider credentials/domain and external acceptance remain. Cryptomus implementation is not claimed complete.

## November 14 — NOWPayments and local billing completion

Owner priority: **NOWPayments now; Whop/cards deferred**. Existing phases 8.3b–g / 8.4b–d,f,g / 8.5d–e / 8.2b–c / 8.8a,c. Implemented crypto checkout and independently verified callbacks, duplicate/timeout handling, daily billing catch-up, statement corrections, refund evidence, package changes/lifetime rejoining, billing scheduler and email controls, and explicit paid-account activation. Trading processes, risk settings and ML unchanged. See [implementation, screens, commands and configuration](product_nowpayments_billing_20261114.md).

Final isolated regression: **211 tests passed in 116.653 seconds**, including PostgreSQL concurrency and Chromium desktop/tablet/mobile flows. Django checks and migration consistency passed. Billing migrations 0011-0015 were applied after a database backup. The separate windowless Windows task `SignalDesk-Product-Billing` is installed/enabled and verified with LastTaskResult 0; no orders, payment transfers or emails were sent in actual acceptance. External NOWPayments testing is blocked by missing merchant keys and public HTTPS origin; Whop is deferred. This entry supersedes older billing “planning only” or “Whop first” statuses below, not historical test evidence.

## November 13 — billing requirements approved for planning, not implemented

[Trial, monthly, profit-sharing and manual-payment plan](product_billing_profit_sharing_plan.md). Owner confirmed the minimum daily profit is a configurable money amount (example USD 10), not a percentage. New scope: one activated trial account, dynamic monthly packages, one profit-sharing package with a lifetime joining fee, global/customer share rates, customer-wide daily net closed-position profit, 06:00 UTC dues and manual payment for every charge. Existing monthly grace/date rules and admin subscription exemptions remain.

**Local PC:** planned extensions within 8.3a–g / 8.4a,c,f / 8.5b,d–e, screens in 8.2b–c and acceptance in 8.8a,c. Next: 8.3a / 8.3c / 8.4a package and trial configuration. **Live server:** 8.7c–f / 8.8d–e deployment and scheduled billing acceptance. **Payment + email:** 8.4b–d / 8.4g / 8.8b real payment and billing-email acceptance, with commercial exceptions finalized in 8.3g. These are new requested extensions, not a new phase series or a claim that existing work disappeared.

Planning only: no application implementation, migrations, runtime tests, payment collection, trading/risk/ML changes or new environment variables. This amendment takes precedence over conflicting older billing descriptions below.

## November 13 — existing activation/recovery phases repaired

[Real-account activation recovery repair](product_real_activation_recovery_20261113.md). Existing Local PC 8.6c / 8.6e–f / 8.8c: recovery now shares entry-mode validation; first activation with positively identified manual exposure and an empty bot ledger is supported. Missing bot history/foreign exposure still block. Activation errors are readable. Actual real-account read-only recovery passed with one position preserved, zero orders sent, unchanged risk digest and no activation. No ML or worker restart. No new environment variables.

## Conditional channel lot increases — November 12 implementation result

This is the new owner-requested option under existing **8.4f / 8.6c / 8.8c**, not a new numbered phase or previously missing local feature.

| Existing phase | Completed in this turn | Still left for this feature |
|---|---|---|
| Local PC / 8.4f | Per-account default-off checkbox, ? help, confirmation, revision protection, owner/customer isolation, reset disables option, operator CLI. Migration 0008 applied locally; all three accounts remain off. | No further setting/UI implementation identified. |
| Local PC / 8.6c | Account-scoped eligibility, frozen 2x/3x sizing for market/OPEN/EXTRA/pending entries, fresh lease option, preserved existing guards and re-entry compatibility. | Load the tested code into the shared gateway and account workers before enabling the option. Existing running processes were NOT restarted this turn. |
| Local PC / 8.8c | Automated controller, adapter, history, isolation and responsive browser tests; actual read-only evidence checks on all three demo accounts. | Actual multiplied-order broker acceptance remains separate: no new broker orders were sent for this feature. |

**Behavior:** off means existing lots. When enabled, an explicit double/triple instruction on a new entry qualifies if an account position is adverse by >=5 price units, or any of its last three fully closed positions has negative net realized P&L and an SL-caused final exit. Manual positions count without being managed. Partial reductions are not completed positions. TP1/TP2 count individually. Closed history uses all available broker history, with full histories verified for the latest three closed positions; unavailable/incomplete evidence cannot authorize a boost. Open-loss evidence uses fresh executable bid/ask and the actual fill price. No broker-dependent pip conversion is assumed.

Double requests use 2x the account's base tier. Triple requests use 2x at equity <=$2200 and 3x above $2200. Both allocations/retries retain the frozen base, multiplier, reason and account binding. Normal signals, standalone size notes and later details never resize existing trades. Re-entry evaluates its new instruction, without inheriting an earlier contract's size request or rewriting historic contract digests. Broker volume, margin and existing risk/protection rules remain unchanged.

**Tests:** 579 affected trading regressions passed. The final focused channel-sizing/re-entry suite passed 28 checks, including pending fills, native adapter paths in simulated demo/real modes, full OPEN/EXTRA/details/SL-to-entry/TP1/TP2 sequence, lost acknowledgement/no duplicate, custom tiers and exact thresholds. Product tests passed: 15 account/lease/browser checks, then 6 lifecycle/CLI checks (overlap), and final browser repeat after layout corrections. Screenshots reviewed at 1440, 768 and 390 pixels. The desktop form grid and squeezed tablet Remove buttons were fixed. `makemigrations --check --dry-run`: no changes.

**Actual demo evidence, read-only:** all three existing accounts returned OBSERVED, one open position and three recent closed positions each. IC Markets had two qualifying SL-loss positions; both Exness accounts had none and did not qualify on open loss at the check. The hypothetical multiplier for IC Markets was 2x, for Exness 1x. All account options remained off. Before/after open/pending exposure was unchanged. These are eligibility checks, not proof of actual doubled/tripled order execution.

**Panel:** Accounts -> select account -> Lot rules. The new checkbox appears above the editable sizing fields; open ? for rules. Existing protection requires automation disabled and its worker exited before saving sizing changes. Confirm and Save rules; Reset defaults restores recommended tiers and turns this option off. Do not enable it on operational accounts until the gateway/worker reload has loaded this code.

**Remaining categories:** Local PC: load/controlled broker acceptance for this new feature (8.6c/8.8c); prior acceptance limits remain vendor MT5 update interruption (8.6e-f), missing historical proof (8.5e / 2.1-2.2), and representative larger-fleet capacity (8.6g). Live server: 8.7c-f / 8.8d-e. Payment + email: 8.4d/g / 8.3g after domain/hosting. No ML work or existing risk values changed. No new .env variables; both broker examples remain unchanged.

**Next:** controlled service reload followed by isolated broker-demo execution of this opt-in feature. No additional unimplemented code is being claimed complete by the read-only checks.

November 12, 09:57:38 Dhaka — **Tasks completed within existing 8.5e / 2.1–2.2 / 8.6g; not whole-phase completion.** Private audit now explains both exact target trades already closed before details, only with complete verified volume/identity/time evidence; rendered UTC corrected. 85 automated tests and three headless report navigation checks passed. Rebuilt the same frozen evidence, changing two owner report classifications without adding fills or hiding unknown history. Five-minute three-terminal observation: 20/20 samples, zero failures/process changes, peak 59.5 MiB RSS/13.758% machine CPU. Capped dispatch sample: 24 timed entries, median 3745.1ms/p95 5289.7ms; not a fleet capacity or full-day claim. All three Listening; risk/lot hashes, processes and ML unchanged. No env variables/migrations. [Results, commands and limits](product_audit_capacity_followthrough_20261112.md). Fresh 8.8c natural sequence remains verified; external updater, older evidence and representative fleet tests remain. Earlier entries below are historical.

November 12, 09:34:21 Dhaka — **Work within 8.6e–f / 8.8c / 8.5e; not whole-phase completion.** Fixed updater journal midnight rollover, malformed timestamps and stale update matching; 71 product + 16 native tests passed. Fresh natural-channel follow-through verified: 22 expected/actual entries, 12 confirmed detail amendments and eight confirmed owner SL-to-entry amendments. Two customer margin rejections and owner details after both targets closed are explained, not parser failures. Earlier missing source evidence remains unresolved. All three Listening, original processes unchanged; risk/lot settings and ML unchanged. Helper is loaded on the next preparation subprocess; no service reload needed or performed. No env variables/migrations. [Results, commands and limits](product_midnight_recovery_followthrough_20261112.md). Current remaining checklist separates implementation from external verification; earlier dated observations are historical.

November 12, 08:17:56 Dhaka — **Existing 8.6e–f / 8.8c: actual unattended terminal-loss tests passed on all three demo accounts.** Owner Exness recovered in 111.15s, owner IC Markets in 131.87s, customer Exness in 134.79s. No controller command during each recovery, no new broker deals/entries, native entry keys unchanged, peer processes unchanged; all accounts flat and Listening afterward. Newly discovered bug: the outer 95-second preparation timeout still became a blocking generic error; fixed, tested and loaded. 67 isolated regression tests passed. Risk/lot settings and ML unchanged; no new .env variables or migrations. [Full results and exact commands](product_automatic_terminal_recovery_20261112.md). This is the original recovery acceptance plus one repaired bug, not a new phase. Vendor-update verification, fresh natural entry/details, missing historical evidence and representative fleet capacity remain as listed in the current checklist; earlier checkpoints below are historical.

November 12, 02:25:47 Dhaka — **8.6g / 8.6e–f / 8.8c completed in this continuation:** bounded dispatch coverage display; 150-customer/300-account/1,800-delivery queue regression; recovery of a proved failed MT5 updater restart; paced setup-timeout retries; portable observer/report attachment and readable recovery messages. **238 tests passed** across four final suites; responsive resource page checked at 390/768/1440px. All three demo workers Listening after approved graceful host reload. Six positions and their SL/TP, zero pending orders, entry-attempt keys and risk/lot settings preserved. Actual portable report capture/import passed on all three accounts. [Full results, exact test commands and evidence limits](product_fleet_update_recovery_20261112.md). No new .env variables or migrations; ML untouched. **Local left:** 8.6e–f unattended vendor-update follow-through; 8.8c / 2.1–2.2 continued natural-channel acceptance; 8.5e historical missing evidence (21 rows/four pairs); 8.6g representative terminal-fleet capacity. **Live server:** 8.7c–f / 8.8d–e. **Payment + email:** 8.4d/g / 8.3g after domain/hosting. No new phases; older dated observations below are historical.

November 12, 01:05 Dhaka — **8.6c.3c / 8.6e–f / 8.8c: stale later-detail preview fixed, tested and loaded.** [Full results, commands and exact remaining work](product_normal_channel_20261112.md). 122 checks passed, including simulated real-account mode. Actual retained channel evidence: two OPEN groups per account (12 allocations total), six confirmed SL-to-entry updates; one customer margin rejection retained, one IC Markets stale-preview defect repaired. All three workers Listening after sequential reload; six positions/protection, risk/lot rules and native entry-attempt keys unchanged. 8.5e report refresh still leaves 21 older Exness rows/four pairs evidence-limited. 8.6g observation completed 60/60 samples with three terminals; no large-fleet capacity claim. No new .env variables or migrations; ML untouched. **Local left:** 8.8c natural follow-through, 2.1–2.2 historical evidence limits, 8.5e missing proof, 8.6g representative capacity. **Live server:** 8.7c–f / 8.8d–e. **Payment + email:** 8.4d/g / 8.3g after host/domain. Existing phases only; older dated notes below are historical.

## November 10 continuation - existing Phase 8.6g

Timed OS-only resource observation is implemented. [Results and limits](product_resource_observation_20261110.md); [single current checklist](product_remaining_work.md). Capacity and broker acceptance remain evidence requirements within the same phases. No risk, trading-process or ML changes.

## Current repair status — November 9 continuation

Use the [current checklist](product_remaining_work.md), [repair record](product_local_repairs_20261109.md) and [8.5e outcome-report implementation](product_execution_outcomes_20261109.md). The original phase numbers remain authoritative. Local MFA, identity, scoping, recovery and reporting repairs are implemented; private historical reconciliation, controlled broker acceptance and operational/load evidence remain. No new product phase is being introduced. Earlier dated checkpoints below are historical.

Broker names are admin-managed. The account holder enters the exact MT5 server, login and password. There is no Listed server / Enter my server mode. Risk settings, trading processes and ML are unchanged.

The November 7 checkpoints below are historical, not competing next-step lists.

## November 7 — shared execution and automatic key handover

**Current implementation:** [shared Demo/Real pipeline, rollover and acceptance](product_shared_execution_20261107.md). Local **8.6c.3c / 8.6e–f** now has mode-bound execution for both environments and automatic scoped worker-key rollover. This supersedes older statements that product real execution is unimplemented or disabled solely by account type. Existing numerical risk policies and ML are unchanged. Actual real-money trading was not run.

**Local PC left:** market-open fresh-terminal broker sequences/recovery (8.6c.3c / 8.8c), sustained capacity (8.6g), historical attribution and operational trading-day audit (8.5e / 2.1–2.2). These acceptance tasks do not mean a separate real execution engine remains to be built. **Live server left:** 8.7–8.8 Windows deployment and operational acceptance. **Payment + email left:** 8.1 / 8.3 / 8.4 / 8.8b provider/domain and production acceptance. The next step is the existing multi-account demo acceptance, not a risk-policy change.

## November 7 — roadmap after the live-trading audit

The approved SL policy used during the nine trading days is settled. All work below must preserve it and the recommended equity tiers in `src/trading_app/p2/demo/equity_tiers.json`. On a new account, prefill each **Equity from (USD)** and **Lots per target** input pair with its recommended values. The account holder can edit either field or choose **Add row** for another pair. Reopening the editor shows that account’s saved values. Keep change warnings, removal confirmation, fallback to the recommended value and **Reset defaults**. Verify these behaviors as regressions.

### Local PC

**Required end-to-end onboarding test (8.4f / 8.6c.3b–c).** Start with one trusted MT5 installation on the Windows host. The operator sets the host's installation folder once using `WEB_MT5_INSTALL_ROOT` in `web/.env`. From the panel alone, two different users add their logins, passwords and exact broker servers. The product prepares separate account folders, verifies the identities, and reports any unsupported broker or permission failure. Activation configures and checks Algo Trading and Python trading permission for that account, starts its own worker, and must show readiness before accepting signals. Verify one eligible signal independently on both brokers with each account's lot rules. November 7 local acceptance passed from one signed-out shared installation with fresh Exness owner and IC Markets customer profiles. Both passed read-only terminal permission checks in Chromium-driven onboarding. New signal execution on these profiles, real-money release, and a blank live Windows host remain open. See the current checklist in product_remaining_work.md.

**Completed:** The prepared Exness and IC Markets demo flow passed its scoped two-account test. Admin-owned accounts are subscription-exempt. Per-account lot editing and separate workers are implemented.

1. **8.4f / 8.6c.3b — implemented locally, including clean shared-base onboarding.** Accept the customer's MT5 login, password and selected or entered broker server. Verify the broker endpoint and actual Demo/Real mode before binding the account. Test a previously unlisted server, a wrong password, an investor login and conflicting registrations. An unverified registration must not lock out the verified customer.
2. **8.6c.3c / 8.6e–f — next outstanding broker acceptance: execution and protection with positions open.** Apply the verified account mode consistently to routing, worker startup, grants, reconciliation, reporting and Close all. Discover broker capabilities. Isolate a failed account or route from its peers. Test overlapping entries, later details, partial fills, ambiguous sends, SL/TP and close instructions, approval renewal and recovery with open positions. Require separate authorization for an actual real-account pilot.
3. **8.5e / 2.1–2.2 — operational evidence.** Show durable per-account Telegram decisions, reasons and confirmed broker outcomes. Show publisher and worker health separately. Continue the trading-day audit.

### Live server

**8.6g / 8.7–8.8 — pending.** Prepare a blank Windows host once, then prove two customers can onboard without desktop clicks or manual server-catalogue edits. Test reboot, logoff, terminal updates, outages and recovery; measure capacity and signal latency under load before adding hosts.

### Payment + email

**8.1 / 8.3 / 8.4 — pending deployment work.** Keep Whop and crypto settlement, production email and paid renewal acceptance separate. Preserve admin exemptions and customer trial/package account limits.

## November 7 — local account self-service

8.4f / 8.6c.3b account entitlement, account-specific sizing, terminal preparation and activation are implemented. 8.6c.3c / 8.8c passed the scoped two-broker acceptance, including delete/re-add. Windows-host and ten-day operational acceptance are tracked separately. See [results and remaining phases](product_account_self_service.md).

## Current November 4 continuation:8.6f recovery and8.6g measurement

Read-only unknown-close resolution, command-specific closure-only workers for
stopped accounts and same-host proof-before-replacement are implemented locally.
No ordinary-trading restart, risk settings change or ML work. Real account and
Windows recovery acceptance remain.8.6g bounded OS resource measurement now has
an owner screen and equivalent CLI; actual sample found no running MT5 terminals.
Next is configured multi-account acceptance and sustained load/latency evidence,
requiring account setup and a separately authorized trading test window.
Current categorized checklist and commands:
[product_remaining_work.md](product_remaining_work.md),
[product_emergency_recovery.md](product_emergency_recovery.md).
[product_terminal_resources.md](product_terminal_resources.md).

## Previous November 4 continuation:8.6e and8.6f

Local8.6e owner Close all now has a real native-worker execution path with durable
intent, close-only TLS/HMAC grants, manual+bot demo scope and history/flat checks.
Local8.6f observed gateway-loss recovery now performs read-only broker reconciliation
before bounded respawn. Neither has real multi-account acceptance yet. Remaining
8.6f: unknown sends, stopped-account emergency dispatch and host-loss recovery.
No new phase numbering, risk change, demo restart or ML work. Current categorized
status: [product_remaining_work.md](product_remaining_work.md); commands:
[product_close_all.md](product_close_all.md), [product_automatic_recovery.md](product_automatic_recovery.md).

## November 4 current product checkpoint — configuration, recovery, attribution

Current completed/left categories: [product_remaining_work.md](product_remaining_work.md).
Local PC8.6c.3b/8.4f configuration review/prepare/approve/export/revoke and8.6d.2
read-only reconciliation/resume-check UI+CLI are implemented.8.5e now links customer
broker deals to that customer's private ledger; unknown rows are not guessed manual.
Actual multi-account acceptance remains. Next implementation:8.6e broker-confirmed
Close all, then8.6f order-aware automated recovery. This supersedes older next-step
notes below, without marking actual activation or whole Phase8 complete.

# Telegram trading product: Django, subscriptions and account operations

November4 architecture clarification: continue the current implementation order.
Existing8.6f/g,8.7c/e and8.8d now explicitly require a documented queue comparison,
measured terminal/latency capacity, Windows service/user-session recovery and
account-scoped observability. See [fleet architecture clarification](windows_mt5_fleet_plan.md#architecture-review-clarification--november-4).
No Celery/Redis adoption, phase renumbering, trading activation or risk change.

## November 4 account execution checkpoint

Implemented the next Local PC subsets of8.6c.3b/8.4f: strict account launcher,
serial live queue/position monitoring, renewable HMAC/TLS leases and independent
durable Telegram publisher.8.6d.2 now has owner web/CLI start/stop/restart requests,
observed process state and a bounded host supervisor. Existing approval/risk
digests are required; no actual activation or policy changes were performed.
No claim that8.6c.3b,8.6d.2 or Phase8 is completely accepted.

**Local PC left:**8.6c.3b/8.4f account policy configuration/activation workflow;
8.6d.2 reconciliation/resume;8.6e broker-confirmed Close all;8.6f order-aware
crash/failover recovery;8.5e account attribution;8.6c.3c/8.8c real customer-account
acceptance;8.6g measured terminal capacity. Owner MFA/managed login/collector
login/TLS credentials are additional setup/acceptance prerequisites.

**Live server left:**8.7c–f and8.8d–e deployment, Windows service identity,
private network, secrets, alerts, backup/recovery and real capacity/security tests.
**Payment + email left:**8.4d/g Whop/crypto setup/acceptance,8.3g final terms,
8.1d/8.8b actual email delivery. MetaApi/native Android deferred; ML separate.

Latest file purposes, commands and test evidence:
[product_account_runtime.md](product_account_runtime.md).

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

Planning baseline: November 1, 2026; Django migration update: November 2, 2026. **Django-template implementation and local regression passed. Full Phase 8 production release remains incomplete. Current evidence: product_django_migration_20261102.md; the earlier 167-test React checkpoint is historical.**
Owner: project root administrator. ML development remains with the other chat.

## 1. Product direction and existing work

Build a multi-user subscription product around the existing Telegram trading
engine, not a replacement signal parser. Users see their own accounts and trading
reports; the owner controls packages, access exceptions and trading operations.
PostgreSQL is the operational database. The custom Django authentication class
is named exactly `User`.

The owner reports nine trading days and encouraging profitability. That claim
was not audited again in this planning turn. Activity days, profitable days,
automated test passes and accepted uninterrupted operating days remain different
evidence. Product development can proceed while operational acceptance continues.

This extends the existing **Phase 8 multi-user/accounting** plan. It does not
declare Phase 2 acceptance complete, authorize live-money execution, or change
the authoritative blueprint's risk/approval gates. Django is the web application;
the blueprint's optional internal schema/service boundaries remain intact.
Windows MT5 hosting is selected (November 2). MetaApi Phase 7 is deferred.
See windows_mt5_fleet_plan.md for pooled hosting, automatic placement, isolated
workers, recovery and 100/200/300-account acceptance. Operational gates remain.

## 2. Architecture and proposed repository layout

```text
Customer browser / owner browser / future native Android app
                  | HTTPS
        Django templates + session APIs (Linux-ready)
        accounts.User / billing / reports / operations
                  |                 |
          PostgreSQL          background jobs + scheduler
                  |                 |
         durable commands / events / account leases
                  |
        account-specific execution workers
                  |
        Windows host pool -> isolated MT5 terminal per brokerage account
```

- Use one modular Django project with server-rendered templates, static CSS and minimal progressive JavaScript. The owner's explicit Django-template instruction supersedes the React/Vite choice. PostgreSQL, accounts.User, permissions, billing and reports remain in Django. No npm/frontend server is needed to run the website.
- Preserve responsive phone/tablet layouts, bottom navigation and desktop sidebar navigation. Customer and root views reuse the same validated application services. HTML forms use Django CSRF/session protections and POST-redirect-GET.
- Keep FastAPI private and optional for worker communication, using HMAC-SHA256, TLS, scoped credentials, durable replay protection and account leases. It is not browser authentication. The current gateway handles simulated commands only; it does not connect the existing controller.
- Native Android is a separate Kotlin/Jetpack Compose application built in Android Studio, using the shared Django APIs. No Capacitor, React requirement or converted website. Native revocable authentication and secure device storage must be designed/tested separately from browser sessions. Never ship worker HMAC keys or broker credentials in the Android app.
- Trading workers run on the execution host independently of whether the browser
  or phone app is open. Offline screens may show labelled cached reports, never
  queue trading/admin operations for silent replay after reconnection.
- Use a supported Django release with pinned dependencies at implementation;
  PostgreSQL is required in integration tests as well as production.
- A durable DB outbox records jobs/commands in the same transaction as state.
  A queue (proposed Celery + Redis) dispatches them; the queue is not the truth
  for payments or execution. Periodic recovery of outstanding jobs is idempotent.
- Keep HTTP requests outside order execution. Browser controls create authorized
  command records; workers validate and apply them, then report acknowledgement.
- Do not import MT5 or research dependencies into web startup. Give the web app
  its own dependency lock/environment, reusing versioned P2 interfaces. Preserve
  the existing CLI and real demo ledger until a separately tested migration.
- One process/terminal context per broker account for the current MT5 adapter;
  never switch a shared terminal login underneath another account's worker.
  Linux web hosting alone does not remove the MT5 execution-host requirement.
- Durable account leases with fencing prevent two workers submitting for the
  same account. Signal interpretation can be shared; risk, fills, lot size,
  entitlement and SL/TP state are always account-specific.
- Account A's error must not stop account B. A global stop is a distinct root
  control. Worker identity, demo/live environment and broker/account ownership
  are checked on every command. No network-wide retry of unknown submissions.

Current product paths (real broker/native integration remains pending):

```text
web/manage.py
web/config/                 # Django settings/URLs/ASGI
web/accounts/               # User, authentication, account ownership
web/billing/                # packages, invoices, periods, grants, payment events
web/trading/                # account records, reporting, worker-facing contracts
web/operations/             # incidents, recovery commands, owner control panel
web/portal/                # Django homepage, customer/root templates and CSS
web/worker_gateway/        # private HMAC FastAPI simulation boundary
web/portal/test_browser.py # responsive browser workflow acceptance
web/tests/ + web/tests/browser/
```

## 3. Identity, accounts and permissions

Define `accounts.models.User(AbstractUser)` and `AUTH_USER_MODEL = "accounts.User"`
**before the first migration**; the model is in `accounts/0001_initial.py`.
All relations use `settings.AUTH_USER_MODEL`; runtime lookups use `get_user_model()`.
Do not create a second concrete `auth.User`, `CustomUser`, or `CustomerUser`.
Suggested login: unique verified email, with explicit normalization policy, UUID
public identifier, timezone and Django password management. Billing data belongs
in related models rather than authentication fields. Final email-vs-username
form choice is a UI detail, not a reason to rename the model.

| Capability | Customer | Owner/root |
|---|---|---|
| Own reports, history, subscription, account health | Yes | All customers |
| Add an account within paid/trial capacity | Yes, ownership verified | Yes |
| Buy/renew/request extension/cancel next renewal | Yes | Yes |
| Start/stop/resume/restart trading | No | Yes, guarded commands |
| Change packages/prices/trial/grace rules | No | Yes |
| Place an arbitrary trade from the dashboard | No | Out of scope |
| Inspect detailed internal incidents | Sanitized own summary | Authorized detailed view |
| Access another customer's accounts/logs | No | Audited access |

Expiry does not lock the user out of login, invoices, renewal, reports or support.
It removes new-trade entitlement. Paid status must not be implemented by toggling
`User.is_active`. No customer stop endpoint, hidden button or account-delete
shortcut that bypasses owner trading controls; removal of a connected account
requires the owned-position/pending-order offboarding workflow. Broker-side
credential revocation remains technically outside the product's control.

Require root MFA, strong session protection, CSRF checks, rate-limited login and
password reset. Separate user ownership from operator permissions. Every query,
download, cache key, WebSocket/stream and job carries tenant/account scope.
Test cross-user access even with guessed valid UUIDs. PostgreSQL row-level
security is defense in depth where used; the runtime role must not be table
owner/superuser/BYPASSRLS. Root operations use explicit audited service paths.

## 4. Packages and account capacity

Root creates versioned packages, prices/currency, billing mode, account capacity,
trial eligibility, availability and effective dates. Never rewrite old invoices
when changing a package. Existing subscribers retain their purchased version
until a disclosed change takes effect.

| Pricing mode | Formula | Examples |
|---|---|---|
| Per account | account slots × price | $25: 1=$25, 4=$100, 5=$125/month |
| Account bundle | ceiling(slots / bundle size) × bundle price | $100 per 4: 1–4=$100; 5–8=$200/month |

Amounts above are owner examples, not hard-coded prices. $100/account is also a
valid per-account plan. Charge for purchased connected-account slots, not for
how many trades happen to be open. A broker/server/login combination cannot
silently attach to two customers. Parallel account additions lock subscription
capacity transactionally; five concurrent requests cannot consume four slots.

One active subscription/package per customer initially; multiple units support
both pricing modes. All slots share that subscription's billing period. Mid-cycle
increases require an explicit invoice and confirmation; proposed proration is
remaining seconds / current period seconds. Decreases take effect next renewal,
with explicit account selection/offboarding rather than silently abandoning open
positions. Final proration policy must be signed off before payment integration.

**Local implementation, November 25.** A customer can pay a monthly downgrade invoice during the current paid period. Full settlement schedules the target package for the current paid-through instant. Same-package early renewals append a calendar month to that same boundary. Partial payments do not start the new package. The existing higher-tier switch still waits for the end of active monthly access.

## 5. Calendar billing, trials, grace and extensions

Store aware UTC timestamps; display a clearly labelled timezone. Freeze each
subscription's billing timezone/anchor, independent of changes to profile display
timezone. A month means a calendar month, not a hard-coded 30-day timer.
October 12 08:00 -> November 12 08:00. For day31, clamp a short month to its last
day and restore the original day31 in a later month. Test leap years and DST;
proposed local-time ambiguity policy is first occurrence, and move a nonexistent
time forward by the DST gap, recorded in the period. Default billing zone: UTC
unless root explicitly configures another zone before activation.

Keep distinct fields/records for **paid period**, **entry-access deadline**, and
**invoice balance**. Grace is borrowed access, not a new paid month or a trial.
Intervals are `[start, end)`; exactly at the access deadline new entries are denied.

### Trials

- Root enables/disables trials and defines default duration and account slots.
- An individual trial duration/extension can override the default; record actor,
  reason, original expiry and new expiry. Extensions add to trial expiry only.
- Once a paid subscription activates, `ever_paid_at` makes the user permanently
  ineligible for another trial, even after cancellation, refund or account removal.
  Prevent duplicate-account trial reuse where broker identity is known.
- Trial expiration has no automatic paid grace unless root explicitly grants
  a trial extension. Payment during trial starts a paid calendar period at
  successful activation; do not accidentally stack trial and paid time.

### Paid grace and extensions

- Default automatic paid grace: **one day**, editable by root for future cycles.
- Root can grant extensions directly or approve a user's request. A request
  alone grants nothing. Default maximum: **15 total days beyond paid expiry**,
  configurable by root; this includes the automatic day, not 1+15. This matches
  November12 -> November27. Record policy version and the explicit grant.
- Changes to defaults do not silently change existing grants. Root sees a
  before/after date preview and must explicitly apply an individual change.
- During valid grace, account access continues. At its exact end no new entries
  are allowed. Returning from expiry never backfills old missed entry messages.

### Required date examples and approved late-payment rule

| Event | Expected result |
|---|---|
| Subscribe Oct12 08:00 | Paid through Nov12 08:00 |
| No payment; one-day automatic grace | Entry access through Nov13 08:00 |
| Root grants 15 total extra days | Entry access through Nov27 08:00 |
| Pay Nov20 while extended access is active | Pay November renewal; next paid expiry Dec12 08:00, not Dec20 |
| Pay Dec1 08:00 after Nov27 suspension | Resume15 unused days; access ends Dec16 08:00 |

Owner confirmed November1: **resume the remaining service time from payment**.
The30-day Nov12–Dec12 renewal period has15 days consumed through Nov27; the
remaining15 days are frozen during suspension. Payment Dec1 at08:00 resumes them
until **Dec16 at08:00**. Do not charge service time for Nov27–Dec1, erase consumed
grace, grant a fresh full month, or issue a second trial. The Dec15 example is
superseded by this explicit answer.

Record the original invoiced period, actual grace/access intervals, remaining
duration, verified payment time and resumed expiry separately. Compute remaining
duration from the actual calendar period, not a universal30-day constant; count
overlapping grants once. Duplicate payment notifications must not extend it again.
Active-grace payment still ends on the existing anchor (Nov20 -> Dec12). For
post-suspension payment, proposed subsequent renewal uses the resumed expiry as
its new anchor (Dec16 -> Jan16), shown explicitly in checkout and the receipt;
this follow-on anchor is a planning default, not an additional owner quotation.

### Payments

Whop is the owner's preferred monthly card-subscription provider as of November 2,
2026. Selection is a planning decision, not merchant approval or an implemented
integration. Obtain written acceptance for automated Telegram-to-MT5 execution,
merchant country/ownership, settlement and recurring payments before connecting
real payments. Paddle is not the planned provider. Keep a provider adapter;
emerchantpay is a candidate only if Whop declines, not an automatic fallback.
Existing manual Binance/USDT code stays available as an optional owner-configured
route; it is no longer the primary future payment direction. No paid service,
merchant application, real charge or external message is authorized by this update.
See `product_whop_payment_plan.md` for the sequence and acceptance matrix.

Use hosted checkout; no card data stored in this product. Access activates on
verified server-side payment evidence, not the browser's success page. Validate
webhook signatures, currency, amount, customer/invoice and transaction identity.
Handle duplicate/delayed/out-of-order webhooks with unique event IDs and atomic
payment-to-period allocation. Root-confirmed manual payments use an auditable
reference; refunds/disputes retain original history and follow a stated access
policy. Money uses decimal amounts plus currency, never binary floats.

## 6. Entitlement and treatment of existing trades

Before **each entry send**, validate account ownership, active paid/trial/grace
access, purchased capacity, owner stop state, current risk checks and worker lease.
Recheck immediately before submission, not only when a signal is first queued.
Use a short-lived signed entitlement lease if workers cannot reach PostgreSQL;
never extend access past the known deadline. If control-plane freshness cannot
be verified, block new entries and continue permitted protective operations.

Proposed subscription-expiry behavior (distinct from root's explicit stop-all):

- Block fresh entries, EXTRA and risk-increasing hedges/changes.
- Cancel bot-owned pending entry orders as a worker operation with confirmation;
  broker execution can race cancellation, so reconcile any fill that wins.
- Continue closes and risk-reducing protection on existing bot-owned positions;
  SL to entry is allowed when valid. Never strand positions solely for nonpayment.
- No forced liquidation on subscription expiry by default. Manual positions are
  counted under existing exposure rules and never modified as bot-owned trades.

Owner confirmed November1: **STOP ALL TRADES means close every open trade on
the platform's connected trading accounts**, not merely pause new entries.
This explicit root emergency action includes manual positions on those accounts;
routine signal management remains restricted to bot-owned positions. The panel
must show the full account/position scope, including manual exposure, before
execution. This plan does not authorize closing anything in the current session.

The action first blocks new entries, cancels pending entry orders so they cannot
reopen exposure, and submits closes for all open positions. Reconcile fill/cancel
races and every close result. Keep entries disabled until root explicitly enables
them again. Customers have no access to this action. Show requested, in-progress,
partially completed and confirmed-flat states; never equate a click or accepted
request with successful closure. Unknown sends require reconciliation before retry.
If a broker is disconnected or the market is closed, show the outstanding
positions and reason; do not claim they were closed. A separate pause-new-entries
control may exist, but it must never substitute for STOP ALL TRADES.

## 7. Operational dashboard, recovery and debugging

Status dimensions remain separate: process heartbeat, Telegram connection, broker
connection, execution permission, subscription entitlement and reconciliation.
A green process heartbeat alone must never mean “ready to trade.” Show server
timestamps, last successful check, current version/config digest, last accepted
message and explicit blocked reason. Display stale data as stale.

Suggested states: Starting, Ready, Market closed, Broker unavailable,
Entry access expired, Execution paused, Reconciliation required, Stopped,
Heartbeat missing. Root sees the affected accounts and a recommended next action.

Root-only recovery workflow:
1. Inspect incident and current process/account ownership.
2. Request read-only reconciliation with a command ID and expiry.
3. Show expected versus actual broker state and unknown submissions.
4. If reconciliation passes, offer explicit start/resume/restart.
5. Wait for worker acknowledgement and fresh heartbeat before showing Ready.

For a known no-send failure, use bounded retries/local rejection. For an unknown
send, reconcile before retry. A supervised process crash can restart the worker
in **collection/recovery mode**, not blindly enable order submission. Apply
backoff/crash-loop limits. A critical issue may require root intervention; the
product must explain that rather than claim “restart works no matter what.”

Persist structured events in PostgreSQL: incident ID, account/user scope, UTC
occurred/observed/received times, severity, exception type, sanitized traceback,
source revision, signal group/allocation, command ID, preflight checks, native
send-started flag, broker return code, confirmation evidence, retry count,
worker/code version, configuration digest and resolution chronology. Keep raw
secrets, tokens and credentials out of logs. Payment and broker secrets are
encrypted with keys outside the DB, narrowly scoped and rotated; root UI masks
them rather than exposing plaintext.

Use local durable spooling if DB/event ingestion is temporarily unavailable;
ordered idempotent upload on recovery. A process crash must not erase the final
intent. Monitor the scheduler/queue as well as the worker. Preserve append-only
audits for privileged commands, grant changes and incident resolution.

Support debugging through scoped read-only SQL views or sanitized incident exports,
preferably a read replica. Connecting this chat to a DB later does not imply
automatic monitoring, access to credentials, or permission to mutate production.
Test backups and restore, not just creation. Retention limits for detailed logs
are configured; essential payment/order/decision history remains auditable.

## 8. Core data model

| Model/group | Purpose |
|---|---|
| User | Authentication, ownership, timezone, ever-paid marker |
| TradingAccount / AccountCredentialReference | Broker identity, environment, owner, secret reference, lifecycle |
| Package / PackageVersion | Root-defined pricing mode, quantity, currency, trial/extension policy |
| Subscription / BillingPeriod | Anchor, immutable terms, paid period and lifecycle |
| TrialGrant / AccessExtension / ExtensionRequest | Independent, auditable access grants and requests |
| Invoice / Payment / PaymentEvent / Allocation | Amounts and idempotent assignment to the correct invoice/period |
| Entitlement / AccountSlotAssignment | Effective permissions and purchased capacity |
| SignalMessageRevision / SignalGroup / TradeAllocation | Source and exact account-specific trade targeting |
| OrderIntent / BrokerReceipt / PositionSnapshot / Deal | Causal send/confirmation/history, monetary results |
| WorkerLease / Heartbeat / OperationalCommand | Exclusive worker ownership and acknowledged recovery/control |
| Incident / DiagnosticEvent / AdminAuditEvent | Debugging and accountability |

Use database uniqueness/check constraints and transactions for ownership, payment
deduplication, slot allocation and command processing. Keep transport message
IDs separate from internal UUIDs. Never use a shared unscoped ledger for customers.
Migrate existing private records by a verified import with hashes/counts and owner
mapping; preserve the source files. No destructive cutover or dual writer to the
same execution state. Historical missing evidence stays explicitly unknown.

## 9. UI specification

Reference concept: [customer and owner screens](ui/p2_product_dashboard_concept.html).
This is a static, labelled design preview with fictional values, not the product.

The existing concept is a desktop-oriented visual reference, not a completed
mobile app design. Phase 8.2 must implement the adaptive layouts below.

### 9.1 Modern visual system

| Token | Initial color | Purpose |
|---|---|---|
| Navigation | `#142C3B` | Deep navy sidebar and app chrome |
| Primary | `#087F76` | Teal main actions and selection |
| Workspace | `#F4F7F9` | Soft light background |
| Surface | `#FFFFFF` | Cards, sheets and panels |
| Text | `#182F3C` | Primary readable content |
| Warning | `#936000` | Degraded/pending state text |
| Error | `#AE3345` | Faults and destructive actions |

Use shared tokens rather than page-specific colors. Consistent 8px spacing,
readable tabular financial numbers, clear typography, restrained shadows and
modest corners. Status always includes text/icon, not color alone. Verify contrast,
visible keyboard focus and 200% text zoom. Respect reduced-motion preferences.
Light theme first; prepare semantic tokens for dark mode without claiming that
dark mode is already implemented or tested.

### 9.2 Adaptive, app-style layouts

- **Phone (initial target below 768px):** fixed bottom navigation Home, Accounts,
  Trades and More; compact top bar with account switcher; full-screen detail
  routes with a back button; bottom sheets for filters. Replace wide tables with
  summary cards and drill-down details. Respect safe-area insets and the software
  keyboard. Minimum 44px touch targets, no hover-only actions or page overflow.
- **Tablet (768–1199px):** navigation rail, expanding sidebar when space permits,
  and list/detail panes for accounts, trades and incidents. Portrait can collapse
  to one pane; landscape uses the extra width. Never simply stretch phone cards.
- **Desktop (1200px and above):** persistent sidebar, multi-column dashboard and
  sortable tables. Filters, selected account and dates survive layout changes.
- Breakpoints are starting design values; test content at intermediate widths,
  including small phones, rather than using device-name detection.
- Root mobile navigation prioritizes Fleet, Incidents, Users and More. Root
  controls remain permission-checked; customers never receive trading controls.
  A destructive action uses a dedicated confirmation view with scope and progress,
  not a swipe gesture or a button beside ordinary navigation.

### 9.3 Native Android delivery — supersedes Capacitor

Build the future app with Android Studio, Kotlin and Jetpack Compose. It has its own native screens and uses the same Django account/subscription/report APIs; it does not package Django templates or use a webview conversion. No Android implementation is claimed by the earlier React asset-sync experiment.

Implement revocable user/device authentication, secure token storage, logout/revocation, deep links, back navigation, keyboard handling and app foreground/resume refresh. Cached records must show their timestamps; no offline trading/admin action queue is allowed. Worker HMAC keys stay on trusted servers, never in the app.

Native UI work is tracked under8.2e–8.2g; emulator/device acceptance under8.8f. Signing/distribution is Phase9. Website acceptance can be completed separately; native acceptance is required before distributing the Android app. iOS is not currently in scope. Trading continues on server-side account workers regardless of whether the app is open.

### 9.4 Screen content and permissions

**Customer navigation:** Overview · Accounts · Trades & Reports · Subscription
& Invoices · Notifications · Help · Profile. Global account/date filters and
timezone label persist. Root-only controls never appear on these pages.

- Overview: subscription/grace deadline, account connectivity, realized and
  unrealized P&L separately, equity chart, latest activity, unresolved notices.
- Accounts: masked broker login, balance/equity timestamp, connection status,
  slot usage, account-add wizard and ownership validation.
- Trades: group -> TP1/TP2 allocations -> broker deals; manual trades labelled
  separately. Deposits/withdrawals are not trading profit. Explain why a signal
  was skipped or a management instruction did not execute. Filters/export and
  explicit incomplete-data labels; no fabricated win rate when data is missing.
- Subscription: plan, price formula, billed slots, calendar renewal date,
  effective access end, extension used/remaining, invoices, payment and requests.
  Expired users can still renew and inspect reports. No customer trading toggle.
- Help/status: customer-specific status and plain-language incident explanation;
  commands to operate infrastructure are root-only, not instructions customers
  can use to start unauthorized workers.

**Root navigation:** Fleet overview · Users · Accounts · Packages · Billing &
Extensions · Controllers · Incidents · Audit trail · Settings.

- Fleet view: ready/paused/offline counts, exposed accounts, payment expiry queue,
  heartbeat freshness and failures; direct links to account incident timelines.
- User view: subscription history, trial eligibility, package/capacity, extension
  request decisions, date preview and audit of every change.
- Package editor: per-account vs bundle, editable price/currency/bundle size,
  trial default, version/effective date and live example calculator.
- Controller detail: last error with evidence, read-only reconcile, guarded
  start/resume/restart, action progress and safe copyable CLI fallback.
- Global controls: prominently labelled scope and operation; no arbitrary trade
  entry screen. Dangerous actions require explicit confirmation and root MFA.

All screens need loading, empty, stale, permission-denied, error and success states.
Tables support pagination/sorting, never unbounded downloads of private logs.

## 10. Current full product plan and subphase status — November 3, 2026

This retains the existing Phase8 product numbering. The lettered subphases below break down the existing deliverables; they do not represent new completed work. Historical checkpoints below are evidence of earlier states, not the current roadmap.

**Local done** = implemented and automated tests passed. **Simulated** = tested without real broker effects. **Pending** = no acceptance claim. **Partial** = some code exists but the real integration remains. Latest recorded full product run:288 tests including16 browser journeys; later26 focused fleet tests and3 launcher tests passed separately. These counts overlap. Evidence: windows_mt5_fleet_results_20261102.md and current_project_handoff.md. No new test run in this status update.

### Existing trading and hosting dependencies

| Phase | Scope | Current status |
|---|---|---|
| 2.1–2.2 | Reconciled operational evidence and ten-trading-day acceptance | Open in the saved plan; no trading-day count or health audit performed in this update |
| 2.3 | Telegram interpretation, linking and execution reliability | Implemented in parts; operational sign-off remains separate from product tests |
| 7.1 | MetaApi alternative adapter | Deferred; Windows MT5 host pool selected |
| 7.2 | Separate MetaApi migration/recovery tests | Deferred with7.1; Windows MT5 hosting is the current direction |
| ML/research phases | Market prediction/model work | Managed by the other chat; no status claim or modification here |

### 8.1 — Django foundation and identity

| Subphase | Deliverable | Status |
|---|---|---|
| 8.1a | Django project, PostgreSQL, custom model named User, migrations | Local done |
| 8.1b | Session login/logout, CSRF and tenant/account authorization | Local done |
| 8.1c | Owner MFA, throttling, recovery and session invalidation | Code/tests done; actual owner enrollment pending |
| 8.1d | Customer registration, email verification, password recovery | Code/browser tests done; Gmail connection/TLS pass but authentication disconnects; real delivery pending |

### 8.2 — Website and future native Android interface

| Subphase | Deliverable | Status |
|---|---|---|
| 8.2a | Public homepage, pricing display, FAQ and identity navigation | Local done |
| 8.2b | Customer dashboard, accounts, reports, subscription and notifications | Local done; real records depend on8.5 |
| 8.2c | Owner customer/package/payment/incident/controller screens | Local done; actual broker controls depend on8.6 |
| 8.2d | Responsive Django templates, mobile/tablet navigation; remove React dependency | Local done |
| 8.2e | Native Android project and Kotlin/Compose screens in Android Studio | Planned; not started |
| 8.2f | Native user/device authentication, token storage and revocation | Planned; not started; no worker HMAC secret on device |
| 8.2g | Android API integration, refresh, deep links and labelled offline report display | Planned; after shared APIs/integration are stable |

### 8.3 — Packages, trials and subscription dates

| Subphase | Deliverable | Status |
|---|---|---|
| 8.3a | Owner-defined per-account/bundle package versions and pricing | Local done |
| 8.3b | Calendar-month subscriptions, exact expiry time, month-boundary handling | Local done |
| 8.3c | Default/individual trials; no new trial after paid subscription; trial extension | Local done |
| 8.3d | Default grace, configurable maximum extensions and owner approvals | Local done |
| 8.3e | Late renewal within grace and resuming remaining paid service after suspension | Local done for agreed examples |
| 8.3f | Idempotent renewal invoice maintenance | Code/tests done; production schedule/alerts pending |
| 8.3g | Final commercial terms: post-gap anchor, expiry handling, refunds/proration | Pending finalization; refunds/proration not implemented |

### 8.4 — Payments and account access

| Subphase | Deliverable | Status |
|---|---|---|
| 8.4a | Multiple-account capacity, duplicate prevention and concurrent registration checks | Local done; registration is metadata, not broker connection |
| 8.4b | Binance Pay/USDT routes, QR, invoices, quotes and customer reference submission | Local done with synthetic tests |
| 8.4c | Owner receipt review, atomic settlement and duplicate-payment protection | Local done; independent real receipt verification is still required |
| 8.4d | Configure/verify actual receiving addresses, Pay ID, QR and payment acceptance | Pending owner setup and real acceptance |
| 8.4e.1 | Prepare isolated terminal files from owner-approved broker snapshots, with capacity reservation and UI/CLI | Implemented locally; disabled slots, no login or execution |
| 8.4e.2 | Secure credential enrollment, broker access verification, portable startup and account onboarding loop | Local implementation and351 product checks passed; fresh real-account startup/access acceptance remains, so overall8.4e is not accepted |
| 8.4f | Enforce subscription/trial/grace eligibility at actual trade dispatch | Fresh per-send checks/grants integrated with account runtime and supervisor; exact-policy configuration/activation workflow and real acceptance remain; no actual approvals enabled |
| 8.4g | Whop monthly card subscriptions and verified payment integration | Selected in plan; approval, implementation and acceptance pending; see 8.4g.1–g.5 in product_whop_payment_plan.md |

### 8.5 — Actual reports and controller visibility

| Subphase | Deliverable | Status |
|---|---|---|
| 8.5a | Tenant-scoped report/event storage, filters and CSV exports | Local done |
| 8.5b | Read-only import of broker balances/equity, positions and completed deals | Implemented; actual Exness owner capture/import verified (177 accounting rows, zero captured positions); bounded manual collection |
| 8.5c | Import controller heartbeat, halt/failure reason and recovery history | Implemented for owner workspace: saved heartbeat/halt/recovery and sanitized diagnostics imported and browsed; no independent process proof or legacy customer attribution |
| 8.5d | Checkpoints, duplicate prevention, late/out-of-order events and reconnection | Implemented locally: bounded incremental ticks, PostgreSQL account/terminal locks, one-day overlap, durable cursors, interruption recovery, scheduled minute task and owner status panel; real read-only tick and Windows task verified. Production scheduling remains8.7e |
| 8.5e | Reconcile broker totals to dashboard; verify manual/bot attribution | Implemented for owner-demo captured history:31-day capture294rows;282 verified bot links,12 unknown; covering-window accounting/gap audit and report/CSV labels. Customer-worker/manual attribution and every-channel-message acceptance remain separate gates |

### 8.6 — Private worker API and owner controls

| Subphase | Deliverable | Status |
|---|---|---|
| 8.6a | Durable command records, account leases and duplicate-effect prevention | Simulated tests passed |
| 8.6b | Private FastAPI/HMAC, account scopes, key rotation/revocation, nonce replay checks | Local HMAC/replay/scoping tests passed; simulation plus separately disabled native authorization endpoint. It cannot place orders or start a worker |
| 8.6c.1 | Windows host/slot registry, durable placement queue and capacity locking | Implemented and tested locally; simulated scale, not real MT5 capacity |
| 8.6c.2 | Separate read-only account processes, identity checks, heartbeat and bounded retries | November3: both actual Exness/IC Markets owner demo workers returned READ_ONLY_READY together; cross-terminal identity checks rejected both wrong targets. This verifies two-account observation, not customer trading |
| 8.6c.3 | Account-specific Telegram trading engine and bounded concurrent order dispatch |3a inbox done;3b interpreter/native adapter, live transport, serial runtime, publisher and bounded supervisor tested locally. Configuration/activation workflow remains;3c real demo acceptance pending |
| 8.6d.1 | Owner account observation screen and equivalent server CLI, permissions, audit and idempotency | Implemented locally; observer Start/Stop/Resume/Restart/Recheck are read-only, not trading controls |
| 8.6d.2 | Owner trading Start/Stop/Resume/Restart/status with equivalent server commands and broker/worker confirmations | Start/Stop/Restart requests, matching CLI, host supervisor and process observations implemented/tested. Reconciliation/Resume and real broker acceptance remain; observed process is not broker readiness |
| 8.6e | Owner stop-all closes all open positions, cancels pending entries and prevents new entries until re-enabled | Simulated contract tested; real broker execution pending |
| 8.6f | Disconnects, unknown acknowledgements, crash recovery and isolation between accounts | Native-adapter code fault-tested with injected MT5; real broker/worker and host-failover acceptance pending |
| 8.6g | Measured fan-out/capacity limits on target infrastructure | Synthetic placement tested with300 customers/600accounts; real MT5/node capacity remains pending |

Customers do not receive trading stop/start controls. Routine subscription expiry is not the owner's stop-all command; management of existing positions must follow the finalized policy, never silently abandon them. Existing demo controller/risk settings remain outside the authorized changes.

### 8.7 — Production operations and security

| Subphase | Deliverable | Status |
|---|---|---|
| 8.7a | Local startup/recovery runbook and product readiness report | Local done |
| 8.7b | Private local PostgreSQL backup and disposable restore verification | Local done: November3 latest pre-migration backup/restore verified61tables/45migrations; additive0010 applied afterward |
| 8.7c | Domain, hosting, HTTPS, restricted network and separate service deployment | Pending selection/configuration |
| 8.7d | Production secret storage, restricted DB users and access/security review | Partial: application guards exist; deployed configuration/review pending |
| 8.7e | Production job scheduling, failure alerts and operational monitoring | Pending |
| 8.7f | Encrypted off-site backup, retention, secret recovery and disaster drill | Pending |

### 8.8 — Integrated acceptance

| Subphase | Deliverable | Status |
|---|---|---|
| 8.8a | PostgreSQL/unit/security and real browser workflow regression | November3 latest full390 product tests passed; final21 interpreter/intent/browser tests passed after final hardening. Counts overlap; no real multi-account trading acceptance |
| 8.8b | Real SMTP and Whop payment/renewal acceptance; QR receipt acceptance if manual route enabled | Pending; sandbox evidence cannot replace real provider acceptance |
| 8.8c | End-to-end multi-account broker/demo acceptance, entitlement and owner controls | Pending |
| 8.8d | Deployment load, outage, recovery, isolation and security acceptance | Pending |
| 8.8e | Controlled website/product pilot readiness review | Pending8.8b–d and existing trading gates |
| 8.8f | Native Android emulator/device, authentication and lifecycle acceptance | Pending8.2e–g; required for Android release, not a prerequisite for website-only pilot |

### 9 — Commercial release

| Subphase | Deliverable | Status |
|---|---|---|
| 9.1 | Controlled customer onboarding, final terms, support and incident response | Pending release review |
| 9.2 | Production website subscription service / separately approved real-money execution | Not authorized or ready; requires acceptance gates and owner approval |
| 9.3 | Signed native Android distribution and device/release acceptance | Later; requires8.8f |

**Ready now:** local Django website and tested product workflows. **Controlled multi-user demo pilot:** after8.8b–e plus the existing trading acceptance gates pass. **Commercial website:** Phase9 review after pilot acceptance. **Android:** separate native implementation/testing; no converted website. No full-project or production-ready claim is made from 239 local tests.

Implementation order from here: **8.4e–f / 8.6c–g → 8.7 deployment work → 8.8 real integration acceptance → 9 website launch**. SMTP/payment configuration can proceed in parallel. Native Android8.2e–g follows stable APIs and has its own8.8f release gate. No demo controller, risk settings or ML changes in this planning update.

## 11. Test and browser-navigation plan

1. **Unit/date tests:** exact expiry instant, month29/30/31, leap year, timezone,
   DST, active-grace renewal, post-suspension remaining-time renewal, default and
   individual trial extensions, paid-user trial denial, extension limits and
   automatic-day inclusion. Clock-controlled tests; no month-long waiting.
2. **PostgreSQL integration:** migrations from an empty DB; authentication and
   constraints; simultaneous fifth-account attempts; duplicate payments; extension
   approval vs expiry; transaction rollback; tenant-scoped rows and background jobs.
3. **Execution integration:** paid->grace->expired during queued signal and between
   TP1/TP2 sends; only still-eligible sends proceed; manage already-open allocation;
   pending fill/cancel races; risk checks remain unchanged; partial groups explicit.
   Late renewal never replays stale signals. Worker A failure leaves B operating.
4. **Operational faults:** stale quotes, order rejects, lost acknowledgement,
   terminal/network outage, process kill after intent and after send, duplicated
   commands, DB/queue outage, old-worker lease, crash loops, restart/reconciliation,
   callback outage, stop-all partially acknowledged and broker market closure.
   Root stop-all includes manual positions in its explicit scope, cancels pending
   entries, reconciles concurrent fills, and remains latched until root re-enables
   entries. Routine subscription expiry must not accidentally invoke stop-all.
5. **Browser automation:** Playwright/pytest with separate owner, user A and user B
   sessions; deterministic seeded PostgreSQL fixtures, fake broker/payment provider.
   Retain failure screenshots/traces; CI runs repeatably without this chat.
   Cover 360/390px phone, 768/1024px tablet and 1440px desktop widths, intermediate
   resizing, portrait/landscape, touch targets, overflow and text zoom. Verify
   bottom navigation, rail/sidebar, list/detail transitions and all UI states.
   Browser emulation does not count as native testing: separately test the Kotlin/Compose Android app for back navigation, keyboard, insets, suspend/resume, deep links and revoked login on a device/emulator. Android implementation/acceptance is pending; iOS is outside the current plan.
6. **Integrated browser walkthrough here:** use the available browser navigation
   tools on the local/staging app to click login, account-add, pricing calculator,
   checkout sandbox, invoices, extension requests/approvals, expiry screens,
   reports, root incidents and recovery controls. Verify visible UI plus underlying
   test-state changes. Reload/back navigation, double-clicks, expired sessions,
   keyboard and mobile widths included. No production payment or orders in UI tests.
7. **Security/authorization:** direct forbidden URLs and POSTs, customer attempts
   to stop/start or grant access, cross-account export/log reads, invalid webhook
   signature/replay, credential redaction, root sessions and restore permissions.
8. **Performance and acceptance:** measure multi-account event fan-out and dashboard
   response on target hosting; set capacity limits from measurement. Reconcile
   reports with broker history. Zero critical tenant leaks/duplicate orders or
   unresolved payment-entitlement errors before pilot. Test results are published
   by phase with exact environment and fake vs broker evidence labelled.

Historical planning snapshot (superseded by the implementation checkpoints and current phase table): no application tests or Django migrations were run in the initial planning turn. Browser
verification of the local concept was blocked by the integrated browser's file-URL
security policy; no workaround or alternate browser was used. Static HTML checks
verified unique IDs, both role panels and absence of external resources/form
endpoints. Date arithmetic for the15-day examples was checked separately. This
does not validate navigation, responsive rendering or any functional gate.
Current setup/run/test commands are now in docs/product_platform_commands.md. Broker presets remain unchanged.

## 12. Decisions to resolve before dependent implementation

- Late-payment remaining-time and root stop-all definitions are now confirmed.
  Subsequent renewal-anchor default and subscription-expiry treatment of existing
  positions must be explicit in final terms; expiry is not a root stop-all command.
- Whop is preferred for automatic monthly card renewals. Merchant approval,
  business country/ownership, settlement currency, date-rule compatibility,
  proration and refund/dispute terms remain prerequisites for real payment work.
- Production account connection/hosting method and deployment budget before
  provisioning; Windows MT5 is selected and MetaApi is deferred.

Sources checked for engineering planning:
- [Django custom User and first migration](https://docs.djangoproject.com/en/5.2/topics/auth/customizing/).
- [Calendar billing anchor examples](https://docs.stripe.com/billing/subscriptions/billing-cycle) — reference only, provider not chosen.
- [PostgreSQL row security and bypass roles](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).
- [Playwright pytest/browser traces](https://playwright.dev/python/docs/test-runners).

## Historical first checkpoint: Phase 8.1 (November 1)

See `product_platform_progress.md` and `product_platform_commands.md`. Separate
Django5.2.18 environment and PostgreSQL18 cluster; custom User initial migration,
read-only tenant-scoped account API, session/CSRF/login throttle, root-only status.
Twelve DB tests and one Chromium navigation test passed. First browser attempt
ran before the browser download finished; rerun passed after installation.
At that initial checkpoint these features were still open. Subsequent work below implemented root MFA and customer verification/password reset; actual delivery, execution connection and deployment remain release gates. No demo/risk/ML changes.

## Customer identity checkpoint

Customer registration, email verification/resend and password recovery now work locally with CSRF, expiry, single-use tokens, throttling and fixed-origin links. Verification requires the registration password; reset invalidates old sessions. Neither flow grants a subscription or trading access. Sixteen backend tests and one complete Chromium registration/recovery journey passed (17 total). Real email delivery remains disabled pending SMTP setup and delivery acceptance. Demo trading, risk settings and ML were not changed.

## Renewal maintenance checkpoint

Added bounded, repeatable billing_tick renewal processing, with subscription locks and payment-period rechecks. Fixed delayed invoice creation retroactively consuming grace days that were never available. All 41 billing/backend/browser checks passed, including concurrent jobs, late payment accounting and customer invoice display. Five frontend tests, production build and Android asset sync also passed. No payment, message or order is sent; no scheduler was installed. Browser identity pages now explicitly suppress referrers.

## Historical payment direction: manual Binance/USDT (November 1)

Superseded on November 2 by Whop as the preferred provider (section 5 and
product_whop_payment_plan.md). The following records existing manual functionality,
not a requirement to implement manual payments before Whop.

The owner chose Binance Pay and USDT wallet transfers first; a future UK company
and card/payment-provider integration remain a later migration. Interpreting
"TEC20" as TRC20 (TRON). Provide BEP20/BNB Smart Chain, TRC20/TRON, ERC20/Ethereum,
Arbitrum One, Polygon and Solana setup presets. Presets are not a claim that the
owner's Binance account currently supports every route. Each receiving route must
be configured and checked by the owner before customers can use it.

Implemented Phase 8.4 manual payment workflow: immutable receiving-instruction versions, explicit
USDT invoice quotes, customer transfer-reference submission and root receipt
verification/approval. Customer claims/screenshots never activate access. Root
must verify actual credited receipt, asset, network, destination, amount and time;
atomic settlement prevents duplicate subscription extensions and reuse of a
receipt across invoices. No API credentials, automatic blockchain watcher,
withdrawals, refunds or recurring charges are included. USD package amounts must
not silently become USDT: the root explicitly quotes the required USDT amount.
Wallet-address QR and original Binance Pay QR payload remain distinct. No real
receiving address or Pay ID is configured by Codex.

This is authorized product work only; existing demo trading, risk and ML stay
untouched. Actual payment acceptance requires configured destinations and a
verified end-to-end receipt test, separate from synthetic browser/unit tests.

## Django template migration (November 1)

Owner replaces React/Vite with one Django-template website. Sequential phases: 8.2a homepage/navigation; 8.2b customer screens; 8.2c owner screens; 8.2d remove React after parity; 8.3-8.5 feature regression; 8.6 private HMAC FastAPI and simulated worker checks; 8.7 startup/security/recovery; 8.8 cumulative browser acceptance. Preserve PostgreSQL configuration (currently port5432), custom User, billing and all data. No demo/risk/ML changes. External payment/mail/worker/hosting/native gates remain pending.

## Current sequential implementation checkpoint — November 2, 2026

- **8.2a–8.2d done locally:** public homepage and identity pages; customer pages; owner pages; React retirement after feature parity tests.
- **8.3–8.5 local regression done:** subscription/date/extension rules, manual payment and account capacity, reports/CSV/incidents retain their backend enforcement.
- **8.6 private interface done locally:** scoped HMAC keys, timestamp/nonce checks, encrypted secrets, simulated concurrent-account work and idempotency/failure tests. Real trading integration remains explicitly disconnected.
- **8.7 local recovery/security checks done:** PostgreSQL5432 backup and disposable restore verified, clean identity URLs, startup commands and release blockers documented.
- **8.8 local browser acceptance done:** actual Django forms/navigation, responsive layouts and PostgreSQL tests. This is not production or broker acceptance.

Next implementation from this plan is the isolated account-worker/report ingestion adapter and entitlement enforcement contract (8.4–8.6), followed by separately authorized broker validation. This must not attach to or alter the current demo controller under the present no-touch instruction. Independent deployment work requires the actual hosting/domain/mail inputs. Owner enrollment, real receiving-route/QR checks, production scheduling, off-site recovery and native acceptance remain open. ML belongs to the other chat.

## Read-only reporting implementation — November2

8.5b collector/import/UI implemented and exercised on the owner's running Exness demo terminal.177accounting rows imported; identical replay and a new overlapping seven-day capture added zero duplicate deals. Source totals and balance/equity matched stored evidence. No orders/controller/risk/ML changes. Owner account registration is reporting-only and does not grant trading entitlement. No background collector/scheduler is installed. Next8.5c is controller heartbeat/incident ingestion;8.5d/e still need scheduling, broader coverage and execution-ledger attribution. Evidence and remaining limitations: product_broker_reporting_20261102.md. Current commands: product_platform_commands.md.


## Controller reporting checkpoint — November 2, 2026

8.5c implemented as an owner-only, read-only adapter. Final verification: 239 tests passed, including 14 browser journeys. Actual saved evidence imported: 1,421 records (1 status, 1 saved halt flag, 1 recovery result, 1,418 diagnostic entries). Replay added zero rows; all 222 source files remained byte-identical. This is not 1,418 controller crashes or a fresh runtime-health check. Historical status is stale and explicitly shown as unknown. No orders, controller lifecycle calls, risk changes or ML changes.

Next 8.5d: automatic/incremental product reporting with durable checkpoints and recovery after interruptions, separate from trading and the ML collector. 8.5e: complete history reconciliation and verified account/manual/bot/signal attribution. Legacy shared error logs cannot be assigned to a customer just because that customer has a registered account. Remaining real broker worker/entitlement controls, production deployment and external acceptance retain their existing phase gates. See product_controller_reporting_20261102.md for test evidence and limitations.

### November3 continued local implementation

8.5d now supports all bound account workers with fair bounded reporting ticks, owner screen and matching CLI. Existing hidden reporting task was updated to fleet mode and returned0. Actual Exness and IC Markets reports caught up, with zero failures/orders. Stored accounting rows:294 Exness and1 IC Markets; these are accounting rows, not numbers of trades. Exness ledger attribution verified; IC Markets attribution remains unverified.8.4e.2 migration0005 applied after48-table backup/restore verification. Fresh prepared-terminal login acceptance is still required. Next independent8.6c.3 work: durable account-scoped message delivery before actual broker dispatch; no legacy controller/risk/ML changes.


### Local PC8.6c.3a — durable message transport (November3 continuation)

Split8.6c.3 into: **a** durable per-account message transport/replay; **b** isolated
Telegram interpretation/execution adapter with private state, fresh entitlement
and unchanged risk checks; **c** real multi-account demo acceptance. This is a
breakdown of existing integration work, not a claim that product trading is ready.
3a implemented: stable event keys, arrival order, reply metadata, immutable
revision/deletion records, explicit future-only routes, account-isolated replay
receipts and expired-claim recovery. No Telegram session or broker adapter is
connected to it. 362 full product tests passed;16 final focused tests and the repeated browser
journey passed after validation/status/UI corrections. Includes300-account fan-out,
concurrent duplicate/claim cases, and mobile/tablet/desktop navigation.
3b/3c remain; prepared-terminal broker-login acceptance still needs credentials
entered by the owner through the secure flow. No saved passwords are extracted.

Migration0006 applied after50-table backup/restore verification. No real replay routes/messages or broker credentials seeded. Existing owner-demo service inspection confirmed hardcoded owner_demo workspace, Exness selection and initial100 balance bootstrap; it must not be cloned for customer accounts.8.6c.3b needs account-specific configuration, policy/approval binding, private ledgers, broker intents and recovery before actual sending.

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

Categorized completed/left checklist and exact next integration: [product_account_adapter.md](product_account_adapter.md).

## November 6 — Phase 8.4f owner billing rule

An active root’s own MT5 accounts have billing access without a subscription or account-slot limit. Never create a synthetic subscription to represent that exemption. It ends when the owner loses root status or is disabled. Customer accounts, including those managed by an admin, use their actual owner’s paid, grace or trial entitlement. All account, broker, execution and risk gates still apply.

## November 7 local roadmap checkpoint

The onboarding and broker proof portion of **8.4f / 8.6c.3b** and durable signal-decision reporting in **8.5e** are now implemented. **8.6c.3c / 8.6e–f** has account-scoped route health, broker capability checks, conditional approval renewal and worker isolation. See [completed components and release gates](product_remaining_work.md#november-7-customer-onboarding-and-worker-evidence--current-checklist). The next acceptance step is part of the original plan. Real order execution remains disabled.


## November 7 continuation — fresh terminals and worker recovery

Current results and remaining gates: [local acceptance](product_local_acceptance_20261107.md).
8.6e–f now has actual flat-account crash/recovery evidence on both newly created
Exness and IC Markets terminals, plus customer Disable/Activate while the peer
kept running. The order-enabled acceptance run stopped at STALE_QUOTE on both
brokers (about 14 hours old); it sent no orders. This is not a missing owner
permission. The original controller stayed stopped; complete settings matched
both original policies. The full local release is still open until fresh-quote
order/management/failure acceptance, loaded capacity, attribution and the trading-day
audit are complete. Real-money execution remains gated. ML was not touched.

Expanded controller sequences found and fixed a lost management reply causing an
unnecessary halt despite an observable broker effect. Exact effect/history is
now checked before halting; unconfirmed sends remain blocked and are never
blindly repeated. The owner timing page excludes malformed historical timestamps.


## November 8 — actual clean-base activation and recovery gap

**Local PC — completed:** 8.4f/8.6c.3b clean-base account creation, customer trial/admin exemption, unique terminal provisioning, identity/permission verification and activation passed through the panel for three demo accounts. Browser duplicate, trial-capacity and cross-account rejection passed. Final risk policies/default lots are unchanged.

**Local PC — next implementation:** 8.6f must isolate execution-host lifetime from the development web process and restore protected cold-terminal login plus fresh observation after whole-tree loss. A web execution-session restart exposed this: one account recovered automatically, two needed scoped terminal recovery/reactivation. All three ended listening, with zero sends. Then complete fresh-market 8.6c.3c/8.8c signal/fill/management tests; retain 8.5e attribution, 8.6g loaded capacity and 2.1–2.2 audit gates.

**Live server — left:** 8.7–8.8 Windows service deployment, reboot/logoff recovery, monitoring and production acceptance. **Payment + email — left:** Whop/crypto settlement, production domain/email delivery and external acceptance. This turn makes no ML or real-money execution claim. [Detailed results](product_clean_base_acceptance_20261108.md).



2026-11-19 — 8.4f · Local customer real-account referral checks implemented. Live-host configuration and acceptance remain. [Phase 8.4f runbook](product_exness_partner_verification.md)
## Billing pilot · 8.4 / 8.8

Follow the [subscription and one-account access phases](billing_customer_access_pilot.md). Disposable sandbox acceptance is recorded there. The owner's invited-customer pilot and live two-account listener acceptance remain open.

