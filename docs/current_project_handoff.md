November 17, 03:16–03:20 Dhaka — Read-only follow-up after owner reported nothing working: operational reload history records REQUESTED / OLD_TASK_STOPPED / START_REQUESTED at 03:14:55–56. New managed host is SERVING, gateway listening, publisher alive; Ajay Dmo 3 process RUNNING. Ajay Real 1 retains the earlier BLOCKED state and revision 3; no successful resume event exists after its November 16 start. Browser shows the new prominent warning and enabled Resume trading button. Read-only preflight with both ensure_host and control mocked reached the recovery-request boundary; approval remains enabled/unexpired, no active configuration check. This is not a broker recovery proof. No real control action, order, reload, risk or ML change was performed. Asked which Resume result the owner sees; do not report the real account recovered.

November 17 — Supersedes the PC-restart instruction: owner panel now provides Operations → Reload trading services with scoped Windows task/Python-tree checks, confirmation and inline feedback. Account recovery is a prominent red alert; progress/listening have distinct states. 25 isolated tests and the harmless Windows task reload/preservation test passed. No operational trading reload, orders, risk or ML changes; owner executes next. [Panel steps and results](product_panel_service_reload_20261117.md). No new environment variables.

November 17 — Recovery warnings now explain stopped trading, the Resume trading action and conditional success. Resume acknowledgement survives the immediate status poll. 15 isolated tests passed, plus the expanded progress/failure browser regression. No trading reload/resume, orders, risk or ML changes. Owner steps and tests: [recovery UI repair](product_recovery_message_ui_20261117.md). No new environment variables.

## November 17 — latest real signal remained queued (read-only)

[Evidence](product_real_queued_signal_20261117.md): message 21063, OPEN GOLD SELLS NOW at November 16 23:42:13 Dhaka, has zero processing attempts on Ajay Real 1; Ajay Dmo 3 recorded both fills. Real worker remains BLOCKED from 21:27:07 Dhaka, no active lease and no subsequent resume event. The previous read-only reconciliation did not start trading or load services. No new zero-margin rejection on this signal: it was never processed. No orders, replay, reload, recovery, risk or ML changes in this check.

## November 16 — zero-margin and recovery repair (existing 8.6c / 8.6e–f / 8.8c)

**Local PC:** repaired shared demo/live zero-margin calculation and reservation validation, separated signed account observations from new-entry funding gates, and fixed paced read-only recovery retries and specific diagnostics. Risk policy, missed messages, running trading services and ML remain unchanged. Synthetic mode tests and isolated PostgreSQL checks are documented in [the repair report](product_zero_margin_recovery_20261116.md). No real-money trades or service reload was performed. The actual order-disabled real-account reconciliation passed at 16:09:41 UTC with one position preserved, zero sends and USD89.75 equity (balance USD90.00), superseding the earlier zero-balance observation. The worker remains BLOCKED with no active lease; it is not claimed listening. The final historical generic recovery error has no retained underlying exception.

**Live server:** controlled deployment and operational acceptance remain. **Payment + email:** unchanged. No new phase, migration or environment variable. Next step is controlled loading and observation of new activity, subject to the no-real-trades boundary; do not replay missed signals.

## November 16 — real-account missed signals diagnosed (read-only)

[Signal-by-signal evidence and repair targets](product_real_missed_signals_20261116.md). Received entry messages fail before native submission: broker returns valid zero margin on unlimited leverage, but NativeGroups.amounts demands positive margin; offline reproduction returns the same numeric error. Six distinct entries affected, including 12:04/12:53 Dhaka; later details skip unexecuted calls. Separate 12:09 manual-risk-unknown and 09:21 entry-distance outcomes. Worker now needs attention after later recovery failures; broker currently reports zero balance/equity, distinct from positive equity at entry times. No code fix, orders, replay, recovery, settings or ML changes in this diagnosis. Repair remains under existing execution/recovery phases, not new feature phases.

## November 16 — real account activation checked, 08:58:54 Dhaka

Owner activated Ajay Real 1 through the panel. Read-only checks initially found waiting-for-worker/stale broker observation. Its assigned MT5 terminal then appeared without an assistant start/recovery action. At 02:58:47 UTC the observer reported READ_ONLY_READY and failures=0. Final 02:58:54 UTC status: Listening for signals, fresh heartbeat at 02:58:52, active lease, execution_connected=true, process RUNNING, last_error=null, attempts=0/fills=0. Approval enabled through November 20. Confirms current connection/publisher/worker readiness, not future fill acceptance. No assistant orders, account changes, risk changes or ML work.

## November 16 — startup read-only recheck, 08:42 Dhaka

[Current startup diagnosis](product_startup_check_20261116.md): host startup service is running, one MT5 terminal (Ajay Dmo 3). Owner Exness/IC Markets are now explicitly disabled by saved web control events at 00:04 Dhaka and also have expired app permissions; customer Exness trial/permission expired; real account deliberately disabled. Both preset automatic-renewal flags remain false. This supersedes the earlier running-intent snapshot, not historical evidence. No actual recovery or trading/risk/ML mutation; exact panel steps are in the report.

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

## November 14 — billing core implemented; whole addition remains in progress

[Billing implementation and operating guide](product_billing_core_20261114.md) · [phase/status plan](product_billing_profit_sharing_plan.md). Existing 8.3a,c / 8.4a: versioned monthly/profit offers, email-verified trial signup, one activated trial account, paid bundles and customer rate scheduling. 8.3b–g / 8.4c: three invoice kinds, manual partial/full receipts, deduplication, audited unpaid-partial voids, trial-to-paid invoice, cancellation. 8.5b,d–e / 8.3f: reconciled daily-net calculation and private position evidence with pending incomplete/currency data and no duplicate invoices. 8.4f / 8.6c: deadline entitlement, no forced closure/activation on payment, root management recovery retained. Responsive owner/customer screens in 8.2b–c / 8.8a,c.

Verification: final regression **162 passed**. Earlier wide 199-test run had five outdated browser assertions; all five passed after fixture/label corrections in the final run. Chromium covers 1440/768/390, inline saves, tenant isolation, partial receipt correction and daily-detail paging. Additive billing migrations 0007–0010 applied after local product backup; Django/migration-drift checks clean. Screenshots private under data/product_platform/browser/billing-20261114. No broker orders, actual receipts, worker restart, risk or ML changes. No new environment variables; Exness/ICMarkets examples unchanged.

**Local PC remaining:** 8.3b–g / 8.4c package switching, lifetime rejoining, paid refunds/access adjustments; 8.3f / 8.5d–e automatic daily scheduling/catch-up and corrected-evidence handling; 8.4f / 8.6c / 8.8c integrated billing-to-worker and concurrent activation acceptance. Day calculation currently uses the owner screen/command, not an installed automatic job. Missing evidence creates no debt; mismatched currencies remain pending. Existing completed daily bills are not automatically repriced. No need to ask for new local implementation permission.

**Live server:** 8.7c–f / 8.8d–e deploy durable jobs/alerts/recovery and acceptance. **Payment + email:** 8.4b–d / 8.4g / 8.8b Whop cards + NOWPayments crypto, provider/domain/credentials, verified payment integrations and billing email acceptance. Next independent work: package transitions/paid corrections, then daily jobs; no new phase series.

## November 13 — billing requirements approved for planning, not implemented

[Trial, monthly, profit-sharing and manual-payment plan](product_billing_profit_sharing_plan.md). Owner confirmed the minimum daily profit is a configurable money amount (example USD 10), not a percentage. New scope: one activated trial account, dynamic monthly packages, one profit-sharing package with a lifetime joining fee, global/customer share rates, customer-wide daily net closed-position profit, 06:00 UTC dues and manual payment for every charge. Existing monthly grace/date rules and admin subscription exemptions remain.

**Local PC:** planned extensions within 8.3a–g / 8.4a,c,f / 8.5b,d–e, screens in 8.2b–c and acceptance in 8.8a,c. Next: 8.3a / 8.3c / 8.4a package and trial configuration. **Live server:** 8.7c–f / 8.8d–e deployment and scheduled billing acceptance. **Payment + email:** 8.4b–d / 8.4g / 8.8b real payment and billing-email acceptance, with commercial exceptions finalized in 8.3g. These are new requested extensions, not a new phase series or a claim that existing work disappeared.

Planning only: no application implementation, migrations, runtime tests, payment collection, trading/risk/ML changes or new environment variables. This amendment takes precedence over conflicting older billing descriptions below.

## November 13 — real-account activation recovery repaired

[Real-account activation recovery repair](product_real_activation_recovery_20261113.md). Existing Local PC 8.6c / 8.6e–f / 8.8c: recovery now shares entry-mode validation; first activation with positively identified manual exposure and an empty bot ledger is supported. Missing bot history/foreign exposure still block. Activation errors are readable. Actual real-account read-only recovery passed with one position preserved, zero orders sent, unchanged risk digest and no activation. No ML or worker restart. No new environment variables.

## November 13 — verification feedback and inactive Resume controls repaired

[Verification feedback and controls repair](product_verification_feedback_20261113.md). Existing local 8.2 / 8.4f: successful demo/real repeat verification displays a timestamped success notice instead of failure; genuine failures remain errors. Inactive Resume is hidden/disabled despite generic form CSS, updated immediately after Activate/Disable and on heartbeat. Assets cache-busted. 30 distinct isolated PostgreSQL/Chromium tests passed, plus a screenshot recapture rerun; owner/customer, demo/real, 1440/768/390 widths, async and non-JS paths covered. Operational real account remains verified and not activated. No operational broker probes/orders, worker reloads, risk changes or ML edits. No environment variables/migrations.

## November 12, 19:38 Dhaka — enabled customer sizing verified and gateway loaded

[Conditional-sizing verification](product_channel_sizing_check_20261112.md). New customer demo equity confirmed USD 2,220; checkbox on, no qualifying loss, preview 0.08 per allocation. Found the gateway was running pre-feature code and omitted the flag; reloaded through managed-host recovery after verifying all four accounts flat. Actual signed lease now returns true. All four workers RUNNING with live leases and no runtime errors; publisher alive; risk, lots, activation and flat exposure unchanged. 53 automated tests plus 12 exact-equity assertions passed. No test broker orders were sent: actual 2x/3x fill acceptance remains under 8.8c. 8.4f / 8.6c implementation is loaded, superseding the older load-pending note. Diagnostic now reports balance/equity and respects account lot overrides. No new .env variables; ML untouched.

## November 12 — requested local terminal capacity increased to five

Applied explicit owner request through a locked, validated WorkerHost update and BillingAudit: local-pc capacity 3 -> 5; concurrency stays 3. Verified 3 allocated terminal slots / 2 free, unchanged slot IDs and unchanged account runtime desired states/revisions. No credentials, accounts or terminals created; no activation or process changes. Capacity is a maximum, not a startup terminal count: supervisor launches only accounts with running/close-only desired state, within capacity; concurrency bounds launch waves rather than the five-account total. Customer can retry the existing connection form personally. Raising capacity alone does not prove five-terminal sustained hardware acceptance or cure other possible onboarding failures.

## November 12 — requested owner authenticator-only reset

Owner explicitly reported deleting the Authy entry and having no backup codes. Per that request, locked the exact active superuser, removed only its RootAuthenticator record and revoked any unused MFA backup codes (0). Created an mfa_reset audit with the reason. Verified the user ID, password hash, email, active/staff/superuser flags and every other user’s authenticator version/confirmation remained unchanged. No account, trading, risk or ML change; no process restart. Existing version-bound owner panel sessions no longer pass MFA. The next fresh email/password sign-in presents the existing QR setup flow; the owner must add it to Authy and confirm the six-digit code, then generate new backup codes. No secret was printed, exported or placed in chat.

## November 12 — Gmail verification delivery recovered

After the owner replaced the Gmail App Password in web/.env, product_email_check returned SMTP_AUTHENTICATION_PASSED. The owner resend service sent the single pending customer a verification email; SMTP accepted it and identity_email_sent was recorded at 07:31:37 UTC (13:31:37 Dhaka). This confirms server acceptance, not inbox receipt or customer verification. The customer remains pending until they confirm the email themselves.

Reloaded only the four identified Django runserver parent/child processes to load the new sender configuration. Started the same website at 127.0.0.1:8000 hidden, with local web-email-reload stdout/stderr logs under data/product_platform; /login/ returned HTTP 200. Trading workers, MT5, risk and ML were not changed. Customers -> Email verification now shows Sent / last sent and retains the previous failed-attempt timestamp. No new environment variables.

## November 12 — customer verification repair (Phase 8.1)

Implemented owner Customers email-verification state/timestamps and Send/Resend with asynchronous feedback, owner/MFA/CSRF authorization, one-minute send reservation and customer-row locking. Successful SMTP acceptance and failed attempts are audited separately; acceptance does not prove inbox delivery. Pending signup login now explains verification only after the correct password. Signup/verification success flashes use the returned message. No entitlements, trading processes, risk settings or ML changes; no schema migration or new environment variables.

Validation: 36 focused checks and 151 broader identity/billing/browser checks passed (overlap). Final 12-check concurrency/responsive rerun passed, including two simultaneous owner requests sending one email. Desktop/tablet/mobile screenshots were reviewed. Isolated Chromium exercised signup, admin send failure/resend without navigation, verification, customer MFA and owner-only controls. Real mail remains blocked: Gmail returned SMTP 535 via TLS on ports 587 and 465 with configured credentials. Owner was asked to replace WEB_EMAIL_PASSWORD in web/.env for WEB_EMAIL_USER; never collect the secret in chat. Do not report actual delivery or the pending customer as verified. See product_customer_verification_20261112.md for final results and operator steps.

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

November 12, 10:00:48 Dhaka — **Read-only continuation checkpoint; no new implementation or test pass claimed.** All three demo accounts Listening, recovery attempts zero, publisher alive, same host/worker PIDs as the prior check. The current local checklist has no queued specific code change: remaining 8.6e–f vendor-update evidence, 8.5e / 2.1–2.2 missing historical evidence and 8.6g representative fleet verification require external evidence/resources. Do not invent subphases or repeatedly run passed tests to imply progress. Live-server and production payment/email work remain deferred pending their stated dependencies. No process, risk, ML, env or command changes. Private snapshot: data/product_platform/acceptance/recovery_20261108/local_remaining_check_20261112.json.

November 12, 09:57:38 Dhaka — **Tasks completed within existing 8.5e / 2.1–2.2 / 8.6g; not whole-phase completion.** Private audit now explains both exact target trades already closed before details, only with complete verified volume/identity/time evidence; rendered UTC corrected. 85 automated tests and three headless report navigation checks passed. Rebuilt the same frozen evidence, changing two owner report classifications without adding fills or hiding unknown history. Five-minute three-terminal observation: 20/20 samples, zero failures/process changes, peak 59.5 MiB RSS/13.758% machine CPU. Capped dispatch sample: 24 timed entries, median 3745.1ms/p95 5289.7ms; not a fleet capacity or full-day claim. All three Listening; risk/lot hashes, processes and ML unchanged. No env variables/migrations. [Results, commands and limits](product_audit_capacity_followthrough_20261112.md). Fresh 8.8c natural sequence remains verified; external updater, older evidence and representative fleet tests remain. Earlier entries below are historical.

November 12, 09:34:21 Dhaka — **Work within 8.6e–f / 8.8c / 8.5e; not whole-phase completion.** Fixed updater journal midnight rollover, malformed timestamps and stale update matching; 71 product + 16 native tests passed. Fresh natural-channel follow-through verified: 22 expected/actual entries, 12 confirmed detail amendments and eight confirmed owner SL-to-entry amendments. Two customer margin rejections and owner details after both targets closed are explained, not parser failures. Earlier missing source evidence remains unresolved. All three Listening, original processes unchanged; risk/lot settings and ML unchanged. Helper is loaded on the next preparation subprocess; no service reload needed or performed. No env variables/migrations. [Results, commands and limits](product_midnight_recovery_followthrough_20261112.md). Current remaining checklist separates implementation from external verification; earlier dated observations are historical.

November 12, 08:17:56 Dhaka — **Existing 8.6e–f / 8.8c: actual unattended terminal-loss tests passed on all three demo accounts.** Owner Exness recovered in 111.15s, owner IC Markets in 131.87s, customer Exness in 134.79s. No controller command during each recovery, no new broker deals/entries, native entry keys unchanged, peer processes unchanged; all accounts flat and Listening afterward. Newly discovered bug: the outer 95-second preparation timeout still became a blocking generic error; fixed, tested and loaded. 67 isolated regression tests passed. Risk/lot settings and ML unchanged; no new .env variables or migrations. [Full results and exact commands](product_automatic_terminal_recovery_20261112.md). This is the original recovery acceptance plus one repaired bug, not a new phase. Vendor-update verification, fresh natural entry/details, missing historical evidence and representative fleet capacity remain as listed in the current checklist; earlier checkpoints below are historical.

November 12, 02:25:47 Dhaka — **8.6g / 8.6e–f / 8.8c completed in this continuation:** bounded dispatch coverage display; 150-customer/300-account/1,800-delivery queue regression; recovery of a proved failed MT5 updater restart; paced setup-timeout retries; portable observer/report attachment and readable recovery messages. **238 tests passed** across four final suites; responsive resource page checked at 390/768/1440px. All three demo workers Listening after approved graceful host reload. Six positions and their SL/TP, zero pending orders, entry-attempt keys and risk/lot settings preserved. Actual portable report capture/import passed on all three accounts. [Full results, exact test commands and evidence limits](product_fleet_update_recovery_20261112.md). No new .env variables or migrations; ML untouched. **Local left:** 8.6e–f unattended vendor-update follow-through; 8.8c / 2.1–2.2 continued natural-channel acceptance; 8.5e historical missing evidence (21 rows/four pairs); 8.6g representative terminal-fleet capacity. **Live server:** 8.7c–f / 8.8d–e. **Payment + email:** 8.4d/g / 8.3g after domain/hosting. No new phases; older dated observations below are historical.

November 12, 01:05 Dhaka — **8.6c.3c / 8.6e–f / 8.8c: stale later-detail preview fixed, tested and loaded.** [Full results, commands and exact remaining work](product_normal_channel_20261112.md). 122 checks passed, including simulated real-account mode. Actual retained channel evidence: two OPEN groups per account (12 allocations total), six confirmed SL-to-entry updates; one customer margin rejection retained, one IC Markets stale-preview defect repaired. All three workers Listening after sequential reload; six positions/protection, risk/lot rules and native entry-attempt keys unchanged. 8.5e report refresh still leaves 21 older Exness rows/four pairs evidence-limited. 8.6g observation completed 60/60 samples with three terminals; no large-fleet capacity claim. No new .env variables or migrations; ML untouched. **Local left:** 8.8c natural follow-through, 2.1–2.2 historical evidence limits, 8.5e missing proof, 8.6g representative capacity. **Live server:** 8.7c–f / 8.8d–e. **Payment + email:** 8.4d/g / 8.3g after host/domain. Existing phases only; older dated notes below are historical.

November 12 — **8.2 / 8.6e–f / 8.8c activity wording and terminal-lock repair completed and loaded.** Readable signal/incident labels, customer-safe explanations with account links and owner-only technical detail. All 36 recorded decision codes covered. Held terminal lock now waits for paced reconciliation; bounded private diagnostics retained. 96 product + 13 terminal tests passed. Approved reload recovered all three automatically at 00:46:37 Dhaka. Two prior owner positions closed by broker TP during observation (exact position/volume evidence); customer already flat. Risk/lot settings unchanged. No .env/migration/ML changes. Earlier generic failure root cause remains unproven; repaired lock contention is reproduced independently. [Results, commands and remaining work](product_activity_recovery_20261112.md).

November 12 — **8.2 / 8.6e–f / 8.8c: account-card Resume trading loaded.** All three demo workers verified Listening at 00:20:40 Dhaka; six positions and their protection, risk/lot settings and entry-attempt counts preserved. 66 focused tests passed. Customers use the account card; configuration/server commands remain superuser-only (403 verified). Initial post-reload terminal checks failed generically; fresh no-order checks and the same Resume service recovered all three. Exact initial cause remains unproven. [Evidence, UI flow and commands](product_account_resume_20261112.md). No environment changes.

November 12, 00:00:51 Dhaka — **MT5 startup recovery fixed and all three demo accounts verified Listening.** [Root cause, repair, actual results and commands](product_startup_recovery_20261112.md). Exact-config update handoffs may wait 45 seconds; known startup timeouts requeue paced read-only checks instead of permanent blocks. User explicitly approved recovery. Publisher and three workers healthy, all accounts flat/no pending orders, entry attempts unchanged 29/21/36. Risk hashes and lot settings unchanged; ML untouched. 88 + 11 + 17 + 2 tests passed (plus visual rerun). Account cards now use readable current-state messages with responsive wrapping. No env variables/migrations. Remaining: other pages’ human-readable diagnostic presentation, continued normal signal acceptance, historical evidence/capacity limits; hosting/payment remain deferred. Existing 8.2 / 8.6e–f / 8.8c, no new phases. Earlier blocked/Listening snapshots below are historical.

November 11 — **Recovery UI repair completed after interrupted handoff.** [Scope, UI steps and tests](product_recovery_ui_20261111.md). Recovery now shows in-place progress and readable pass/fail feedback, with clear Trading controls navigation. Ten isolated backend/browser tests passed, including 390/768/1440 px layout checks. No operational recovery or trading process change was performed. Account startup/grant failure remains a separate unresolved verification; earlier Listening snapshots below are historical. Risk settings and ML unchanged; no environment variables or migrations. Existing phases 8.2 / 8.6e–f.

November 11, 02:56 Dhaka — **Historical audit and loaded management/reporting repairs.** [Findings, actual broker results, tests and remaining evidence limits](product_historical_audit_20261111.md). Reviewed 1,643 legacy messages/2,322 revisions on nine dates plus three-account publisher/delivery evidence. Missing entry proof no longer prevents authorized existing-position management. Actual owner demo test: 4 expected = 4 actual entries, zero duplicates; all closed (Exness +$0.15, IC -$0.10); unfavorable-price SL-to-entry correctly blocked without stopping subsequent closes. All three workers Listening, customer positions/protection preserved, risk/lot rules unchanged. 216 runtime regressions, 8 focused management checks, 11 audit checks, 190 reporting/lifecycle/browser checks and 32 follow-up checks passed (overlapping). 183 test-deal rows identified; 13 verified partial pairs corrected; 21 older unknown-origin rows and four older pairs remain evidence-limited. Fifteen-minute observation: 60/60 samples, three terminals, peak 301 MiB terminal RSS; no large-fleet capacity claim. Migration reporting.0010 applied; no new .env variables; ML untouched. Existing phases 2.1–2.2 / 8.5e / 8.6c,e,f,g / 8.8c; no new phases. Earlier snapshots below are historical.

November 11, 02:11:35 Dhaka — **8.6e–f / 8.8c actual network-outage acceptance verified.** [Results, limitations and commands](product_network_outage_20261111.md). Real per-terminal four-minute Windows Firewall blocks: Exness 242.3 seconds observed offline, original pending tickets retained after automatic recovery, subsequent pair and exact cancellations passed. Independent history across both attempts: 6 expected = 6 actual pending orders, zero duplicates/fills. IC Markets 242.2 seconds observed offline; installed worker recovered automatically without restart commands; read-only follow-up confirmed zero new attempts/deals and unchanged flat exposure. Initial test-monitor failures are documented; persistent IPC observation and stable post-recovery quote checks were repaired. 18 focused tests passed. All three workers Listening; customer positions/protection and process preserved; risk/lot rules and ML unchanged; all temporary firewall rules/tasks removed. No new environment variables or migrations. Historical audit and sustained capacity remain; no new phases.

Final check November 11 **01:43:17 Dhaka**: all three normal workers Listening, publisher alive. Both owner accounts flat, all accounts have zero pending orders. The customer's two positions and their SL/TP are exactly preserved; both Exness worker PIDs are unchanged. Saved risk-policy hashes and per-account lot rules/revisions match the pre-test snapshot. Private verification: `ic_partial_final_proof.json`.

November 11 — **8.6e–f / 8.8c IC Markets partial-reduction acceptance completed.** [Full broker results and commands](product_icmarkets_partial_reduction_20261111.md). Actual 0.02 → 0.01 manual reduction preserved stops; replay of the same manual request was rejected; forced worker restart retained the exact remainder without a duplicate entry. Wrong-target close, correct TP1/TP2 closes and a subsequent pair passed. Independent broker history: 4 expected = 4 actual entries, 9 deals, zero duplicates; all closed; net USD -2.42. Trading runtime needed no new fix; the independent history auditor was corrected for multiple closing deals. 23 focused tests, 23 isolated reporting tests, then 10 audit/remainder predicates passed (overlapping). Risk/lot settings and ML unchanged. No new environment variables or migrations. Earlier IC partial-test blockers below are historical.

Final follow-up check: November 11 **01:35:16 Dhaka** — all three operational workers Listening, publisher alive, owner accounts flat and zero pending orders on all accounts. Customer position tickets/volume/entry/SL/TP match the pre-test snapshot; both Exness process IDs are unchanged. Policy hashes and lot-rule overrides/revisions are unchanged. Private proof: `pending_ic_topup_final_proof.json`.

November 11 funded follow-up — **8.6e–f / 8.8c pending-response acceptance completed on both brokers.** IC Markets equity USD 238.25; unchanged tiers selected 0.02 per allocation. Actual four pending placements with hidden replies, worker restart retaining original tickets, wrong/old-target cancellation isolation and final cancellation passed. Independent history: 4 expected = 4 actual, zero duplicates/fills, USD 0 test P/L. Both Exness workers continued unchanged. [Detailed results and existing commands](product_pending_response_recovery_20261111.md#ic-markets-funded-follow-up--november-11-2026). No risk, ML, environment or runtime-code changes. Earlier funding-blocked entries below are historical.

Final verification: November 11 00:59:36 Dhaka, all three normal workers Listening with tested code loaded; customer positions/protection preserved, both owners flat, no pending orders; publisher alive. Risk hashes and lot rules unchanged.

November 11 — existing **8.6e–f / 8.8c**: [lost pending-order response recovery](product_pending_response_recovery_20261111.md). Exact saved-request/history recovery now adopts a uniquely proven pending order without resending; immediate-fill and cancellation/expiry races repaired. 129 combined regressions, 52 disposable-PostgreSQL recovery tests and 11 acceptance-predicate checks passed (overlapping suites). Actual Exness sequence passed after correcting test-harness reporting: worker restart retained tickets, wrong/old cancellations were isolated, consecutive pairs canceled. Independent broker history across all attempts: 8 expected = 8 actual pending orders, zero duplicates, zero fills. IC Markets sent no test order: USD 38.25 equity failed unchanged combined-margin checks; actual acceptance needs a demo top-up. Five owner positions were closed only with explicit approval; customer positions preserved. Risk/lot policy and ML unchanged; no new .env variables or migrations. Earlier dated observations below are historical.

November 11, 00:08:57 Dhaka — **8.6e–f / 8.8c**: [lost-response and extended-outage results](product_lost_response_recovery_20261110.md). Repaired exact-history recovery when a market entry fills but its native reply is lost. Actual demo tests withheld entry, SL/TP and close replies on both brokers; broker-history audit proved 8 Exness and 6 IC Markets entries, all closed, zero duplicates. Test net USD -28.34. Separate 180-second native-read outages recovered both workers without peer interruption or orders. These are injected bridge outages, not physical internet outages. All three regular workers restored to Listening; two genuine customer positions/protection preserved. Risk/lot policy unchanged; ML untouched; no new environment variables or migrations. Actual network outage, pending-placement uncertainty, historical audit and sustained capacity remain as detailed in the report. Earlier status snapshots below are historical.

Final check November 10, 23:44:31 Dhaka: all three demo workers are Listening for signals with the tested fixes loaded; publisher alive. Broker check at 23:43 showed all accounts flat with zero pending orders. Risk-policy hashes and per-account lot overrides/revisions match the pre-test snapshot. Entry-attempt counts stayed 24 Exness, 16 IC Markets, 32 customer: no duplicate entries. No new environment variables or migrations. ML unchanged.

November 10, late continuation — existing **8.6e-f / 8.8c / 8.5e**: [partial manual reductions and actual broker results](product_partial_manual_reduction_20261110.md). Verified closing history now proves the remaining volume without rewriting the original request; subsequent management, retries, conditional closes and reservations use that remainder. Actual Exness demo 0.03 -> 0.02 passed, restart did not duplicate the entry, then natural TP1 completion exposed and verified a second repair: multiple closing deals now preserve the final broker-TP trigger. TP2 SL moved automatically to exact entry 4017.748; TP remained 4000. Intentional manual-test realized net USD -0.01. 14 focused scenarios, 141+113+62 broader regression executions, 23 reporting tests and 3 sizing predicates passed (overlapping suites). IC Markets positions at 0.01 cannot be partially reduced while retaining a broker-sized remainder; unchanged lot rules were not increased for testing. Risk/lot settings and ML unchanged; no new environment variables. Earlier runtime snapshots below are historical.

November 10, 22:24 Dhaka — existing 8.6e–f / 8.8c: [broker disconnect and SL-to-entry acceptance](product_broker_disconnect_entry_stop_20261110.md). Repaired persistent terminal/account-info recovery; exact identity still required, unknown execution effects still blocked. Actual Exness and IC Markets terminal disconnect/automatic reconnect passed without duplicate orders or peer interruption. Resting-order worker recovery passed. Follow-up SELL pair proved TP1 close, SL exactly at entry (IC 4027.10; Exness 4026.898), then TP2 close. 222 automated tests passed. All three original workers restored to Listening for signals; publisher alive; risk hashes and lot overrides/revisions unchanged. Demo functional-test net -26.59 USD. No new environment variables or migrations. ML untouched. Longer actual internet/broker-server outage and uncertain native-response acceptance, partial manual reductions, historical audits and sustained capacity remain. Earlier runtime observations below are historical.

Final November 10 check, 18:02:13 Dhaka: the tested fix is loaded into a new managed host; all three original workers are Listening for signals, publisher alive, all accounts flat. Saved risk hashes and lot overrides/revisions are unchanged.

## November 10 — extended gateway recovery repaired

November 10 continuation: [extended outage repair and test results](product_extended_recovery_20261110.md). The three-minute isolated gateway test reproduced a restart-budget defect, then passed on both Exness and IC Markets after repair. Known gateway outages now wait 60 seconds between read-only recovery attempts without consuming the crash budget; uncertain broker effects still block. No test orders were sent. Risk/lot rules and ML unchanged; no new environment variables.

Existing **8.6e-f / 8.8c**: 91 controller/native/runtime regressions and 54 isolated PostgreSQL supervisor/recovery/status tests passed, plus three final acceptance-proof predicates (overlap). The Accounts status now distinguishes Waiting for gateway and Waiting for MT5 from Listening. The latter fixes a live worker being incorrectly shown as ready during a broker-read outage. Tested lost SL/TP/close replies are reconciled without duplicate sends; unproven effects remain blocked.

**Local PC left:** actual favorable-price SL-to-entry, actual broker/network outage and uncertain native response evidence, fresh-terminal retry (8.6e-f/8.8c), historical attribution/message audit (8.5e/2.1-2.2), sustained representative capacity (8.6g). Partial manual volume reductions still require reconciliation. The owner plans clean manual account onboarding tonight; no accounts or terminals were deleted in this continuation. **Live server:** deployment/security/recovery/load (8.7c-f/8.8d-e). **Payment + email:** production Whop/crypto/billing/sender acceptance (8.4d/g/8.3g). No new product phases.

## November 10 — natural fills, gateway recovery and manual cashflow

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

## November 10 — recovery fix loaded, report gaps repaired, retained audit refreshed

[Exact work, results, commands and blockers](product_reload_reporting_20261110.md). Sequential approved reload returned all three demo workers to Listening; six existing positions and their protection unchanged across reload, risk/lot hashes unchanged. Native pending-cancel lost-response fix is loaded. A later real channel entry filled both owner Exness legs; TP1 closed and automatic runner SL-to-entry succeeded with one native amendment. IC/customer entries retained margin rejections and did not retarget older positions. All workers remained healthy.

8.5e: fixed native FILLED-vs-CLOSED proof contract, approved IC broker-clock report capture/UTC interpretation with immutable evidence corrections, and broker balance-correction rows. Migrations reporting0008/0009 applied. Recovered38 IC rows,27 clock corrections,300 older Exness deal links; all known allocation histories resolved. Final projections Exness161 CLOSED/3 OPEN/3 NO_TRADE, IC10 CLOSED/2 OPEN, customer22 CLOSED/2 OPEN. Fifteen legacy signal pairs remain incomplete; unknown-origin rows77/42/0 remain unclassified. These are historical reports, not test pass counts.

175 isolated reporting/browser tests and94 native/injected sequence tests passed. Nine-day retained audit rebuilt privately:1,610 messages,569 actionable/review,271 without retained live receipts; not271 proven missed trades. Fourteen reviewed messages still lack executable intent, including guarded pending-contract replacement and compound/price/ordinal targeting. This is remaining implementation under existing Telegram scope, not only market testing. Do not repeat a blanket local-complete claim. Pending broker acceptance still needs flat source identities; original six positions retained. No new env/risk/ML changes. See product_remaining_work.md for Local PC / Live server / Payment + email.

## November 10 — pending cancellation recovery continuation

Existing 8.6c.3c / 8.6e–f / 8.8c: [pending integration repair, exact tests/commands and remaining evidence](product_pending_acceptance_20261110.md). Found/fixed lost pending REMOVE response unnecessarily halting after broker-confirmed cancellation. Exact terminal history or verified racing fill now continues without resend; uncertain results stay blocked. Product receipt/session restart tests cover both allocations, wrong targets, duplicate delivery, pending fill/expiry, overlapping market trades and TP1/SL-entry/TP2. Added opt-in isolated `--pending-sequence` runner and no-send exposure/quote inspection. Final 119 native tests and 67 isolated product tests passed. No environment/migration/risk/ML changes.

All three operating demo accounts had one open position and no pending orders at preflight. No synthetic broker orders or worker restarts this turn; new native code is NOT loaded into already running processes. At 01:53:43 Dhaka all three still Listening for signals with original PIDs. Pending actual broker tests wait for flat source accounts and a coordinated reload/test window. No spontaneous reload after this handoff.

8.6g: 5-minute observation 20/20 samples, no failures; four terminals including one unregistered terminal, three managed process identities stable. Peak total RSS ~475 MiB, sampled machine CPU peak12.881%, p95 10.609%; not a capacity claim. Observed dispatch p50 2192.8ms/p95 3946.6ms over30 native-attempt samples; four initially in-flight deliveries finished on follow-up. Private evidence retained locally. Full remaining categories in product_remaining_work.md.

## November 10 — shared trading fixes verified through account workers

See [integration repairs, broker evidence, tests and commands](product_integration_fixes_20261110.md) and [remaining original phases](product_remaining_work.md). Existing controller/native logic is reused. Repaired product manual exposure binding, rejected-EXTRA retargeting, unresolved closes after verified flatness, per-scope gateway budgets, no-autostart diagnostics and numeric publisher readiness. Migration worker_gateway0004 applied. Final two-broker 11-message sequence passed: IC four 0.02 allocations and Exness six 0.04 allocations closed; IC EXTRA retained its margin rejection. Actual SL-to-entry attempt was stop-distance blocked, so real-broker break-even success and pending lifecycle remain acceptance items. Independent worker crash/recovery passed. Automated groups: 408 native, 91 historical, 40 gateway, 65 dispatch/recovery, nine helper, five readiness tests passed (overlap documented).

User explicitly approved reload all three workers/shared gateway preserving positions. At 2026-11-09 19:26:33 UTC all three reported Listening for signals, host SERVING, publisher healthy. Four customer positions unchanged across reload, including SL/TP; owner accounts flat. Risk hashes and lot overrides/revisions match. All closed test deals registered for original-account reconciliation. No new env variables, real trades or ML edits. Private audit artifacts remain local. No UI layout/browser acceptance claimed in this backend task.

## November 10 - existing Phase 8.6g timed resource observation

Owner Start/Stop/progress and bounded OS-only CLI are implemented; operations migration0026 applied. See [implementation, test evidence and private actual resource/dispatch observations](product_resource_observation_20261110.md) and [current checklist](product_remaining_work.md). Final regression: 38 tests passed; responsive browser rerun passed. No worker or terminal actions, orders, account capacity/risk changes, new env settings or ML edits. Saved dispatch evidence includes 160 queued records across two accounts with old terminal-unavailable worker observations; these were inspected, not replayed or cleared. Actual busy-market/load and controlled broker recovery acceptance remain.

## November 9–10 — Phase 8.5e execution outcomes

TP1/TP2 and signal outcome reports are implemented; see [implementation, panel steps, tests and saved-evidence results](product_execution_outcomes_20261109.md) and the [current original-phase checklist](product_remaining_work.md). Reporting migration0007 is applied. Three saved account captures passed bound-ledger attribution. At the check: 16 closed allocations, seven completed signals; eight allocations/five signals incomplete; 43 trade rows remain unknown. The four missing tickets were absent from 2,648 saved captures (one unreadable/changing file left untouched). Need matching broker history, then controlled broker/load/day acceptance. No new env settings, risk changes, trading restarts/orders or ML changes. Running host activation of earlier recovery changes remains a separate planned operation. See the outcome record for final test results; earlier repair labels below are historical, not new phases.

## November 9 continuation — MFA and local repair batches

Current record: [product_local_repairs_20261109.md](product_local_repairs_20261109.md); current remaining list: [product_remaining_work.md](product_remaining_work.md). L1b.2 MFA backup-code recovery, L2a global draft identity reservations, L2b Demo/Real report parity, L3a account status, L3b bounded background recovery, L4a fleet pagination and partial L4b report/maintenance cleanup are implemented. Full product regression697 passed before the final scheduler change; native regression137 passed. Final scheduler/browser counts are in the continuation record. Two additive migrations are applied; no new env variables. Existing risk settings, activation, trading processes and ML were not changed. The running host was not restarted to load scheduler changes. Next implementation: L4b completed-position/allocation and channel outcome evidence; L5 real broker acceptance and L6 operational/load audit remain separate. New MFA normal UI: Profile → Security and backup codes; lost-device link follows email/password, requires one saved code and replacement authenticator verification. Without authenticator or saved codes, self-service recovery is unavailable. No private audit evidence was published.

Older handoff entries below retain historical checkpoints, not the current next-step order.

# Current project handoff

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
## November3 continuation — Local PC8.6c.3a message transport

Commit4cd124c contains enrollment, entry prerequisites and fleet reporting.
Continued independently into durable account message transport. Root screen/CLI
routes future arrivals, imports atomic bounded replay files, preserves arrival
order/replies/edits/deletions, and records per-account replay receipts with fencing.
No Telegram session or broker adapter is attached.362 full product tests passed
225.833s;16 final focused tests passed6.582s; browser journey passed again3.706s
after screenshot-driven checkbox/layout correction.300-account fan-out tested
synthetically, not300 real terminals. Malformed envelopes rejected atomically;
reporting status now exits on DB outage instead of entering the run-loop retry.
Migration0006 applied after50-table backup+temporary restore verification. No
real routes/messages or broker credentials were seeded. Existing hidden fleet
reporting task remains enabled; no trading/risk/ML actions.
Next8.6c.3b: account-specific engine adapter, policy/approval binding, private
ledger, actual-send entitlement/risk checks and order-aware recovery. Inspected
legacy p2_demo_run service hardcodes owner_demo files, Exness and initial100
balance bootstrap; do not copy it for customers or copy its approval to another
account. Fresh managed-terminal login acceptance still requires owner-entered
credentials; none extracted.8.6c.3c/8.6d.2/e real controls and multi-account demo
acceptance remain. Live-server and payment/email external gates unchanged.
Docs product_message_inbox.md and categorized product/fleet plans updated.
<!-- signal-inbox-20261103-end -->

<!-- enrollment-20261103-start -->
## November3 continuation — enrollment, entry prerequisites, fleet reporting

Continued8.4e.2,8.4f local prerequisite subset,8.5d multi-account collection.
351 product tests passed226.659s;18 reporting-focused tests passed;4 hidden
launcher tests passed. Enrollment includes DPAPI, root/customer UI isolation,
hidden CLI prompts, portable signed/hash-pinned startup, identity checks,
leases/backoff and onboarding loop. Fresh real prepared-terminal login has NOT
been exercised: no credentials supplied, no existing account switched.
8.4f checks fresh billing/capacity/host/worker/lease state but is not an execution
adapter or risk approval. No legacy integration changed.
Actual two-account reporting: Exness+IC caught up with0failures/0orders;
stored accounting rows294 and1 respectively. Exness attribution verified;
IC ledger evidence unavailable (SOURCE_RETRY_REQUIRED), origin not fabricated.
Existing hidden TradeAI-Product-Reporting task updated to fleet mode, last result0;
no new task, no flashing console, existing observer and ML tasks unchanged.
48-table backup and restore passed; operations0005 applied to product5432.
Docs product_secure_enrollment.md and product_multi_account_reporting.md.
Next:8.6c.3 durable account-scoped message delivery, then real execution adapter;
fresh terminal acceptance and live server/payment/email gates remain.
No orders, legacy controller actions, risk settings or ML edits.
<!-- enrollment-20261103-end -->

<!-- terminal-preparation-20261103-start -->
## November 3 — Local PC 8.4e.1: isolated terminal preparation

Implemented owner-approved broker executable snapshots, account-specific file
preparation, locked host-capacity reservations, disabled slots, bounded queue
selection, retry backoff and actor/source/cause history. Shared service supports
owner screen `/controllers/provisioning/` and product_provision CLI. Copies only
terminal64.exe, never account/profile files; pinned SHA-256, no overwrite,
junction/symlink/traversal checks. Crash after publication can retry the same
reservation. Existing assigned accounts use the previous replacement flow.

No terminal launch/login, credentials, scheduled provisioning task, orders or
risk/ML changes. This completes the file-preparation subset8.4e.1, not8.4e overall.
Next8.4e.2: secure credential enrollment/ownership, verified portable startup,
broker resource initialization and scheduled onboarding. Then8.4f/8.6c.3 actual
customer Telegram dispatch and entitlement checks;8.6d.2/e/f real controls and
order-aware recovery;8.8c actual multi-account demo acceptance.

Targeted13 tests passed, including Chromium390/768/1440px and concurrency,
capacity, copy failure/retry, tampering, inactive/live accounts, MFA/CSRF and
customer isolation. Initial crash fixture patched creation too early; corrected.
Browser found implicit select labels; explicit labels fixed. First full319 run
found bounded event prefetch rendering failure; fixed using a separate cached
list. Final full suite:319 tests passed in206.469s, including Chromium journeys.
No remaining failure in that run; this does not prove broker startup/execution.

Inspected actual files: both installed Exness/IC Markets terminal64 executables
had Valid Authenticode signatures from MetaQuotes. This was an operator check,
not an automatic signature gate in the import service. Real new-terminal startup
remains untested. Product45-table backup created and restore-verified privately
before migration. Applied operations0004 successfully after tests. Pinned actual
Exness and IC Markets executable-only snapshots using product_provision template;
both returned TEMPLATE_PINNED/orders0. Both binaries have the same build hash;
broker identity is not inferred from that hash. No new customer preparation was
performed: both existing accounts already have terminals. Status results empty,
trading_enabledfalse. No new scheduler installed. Read-only fleet status10:49UTC: bothREAD_ONLY_READY,0failures,
current heartbeat,0positions/0pending. No trading controller was touched.

Docs: product_terminal_preparation.md provides screens, exact commands, tests,
success/error meanings and remaining Local PC / Live server / Payment+email work.
Both broker environment presets retained; no .env/example changes needed.
Unrelated research/code/doc changes from the other chat preserved.
<!-- terminal-preparation-20261103-end -->

## November 3, 15:26 Dhaka — actual Exness/IC Markets observation passed

Owner uninstalled old MT5 and has two running replacements. Discovered paths:
E:\Software\MetaTrader5 Apps\exness_demo_1\terminal64.exe and
E:\Software\MetaTrader5 Apps\icmarket__demo_1\terminal64.exe. Read-only captures
confirmed both DEMO; Exness matched existing product identity; IC Markets created
a second owner reporting account. One-day capture: Exness0 accounting rows,
IC Markets1 accounting row, both0positions. This is not a trade/profit count.

Added shared verified relocate_observer service, product_fleet_relocate CLI and
owner replacement-terminal form. Correct demo fingerprint required before path
change; locks recheck active read/assignment; wrong-account/duplicate-slot rejected;
pause and event history preserved. Applied verified Exness relocation, registered
IC Markets slot/worker. One actual tick checked2 isolated subprocess workers:
both READ_ONLY_READY, both0positions/0pending, orders_sent0. Actual deliberate
cross-terminal reads both returned IDENTITY_MISMATCH, without persisting failed
results or changing bindings. Both accounts belong to owner; not multi-customer
execution acceptance.8.6c.2 real two-demo observation evidence now exists.

Updated ignored reporting-task.json terminal path atomically after verified
capture; preserved owner/account/schedule and private backup. No trading process
or task restarted. Automatic reporting recovered15:26 Dhaka: CAUGHT_UP,0failures,
LastTaskResult0. Fleet task LastTaskResult0 too. IC Markets automatic connection
checks run, but incremental deal-report scheduling is still Exness-only.

Tests:15 initial controls/browser checks then42 final controls/fleet/2browser
checks passed in21.906s. Actual read-only broker checks above are separate evidence.
First negative-check shell invocation had interactive syntax error; rerun as a
complete script succeeded. No orders/login/account switch, risk/env/ML changes.
Updated current demo start guide's Exness executable path only; did not run the
legacy trader or resume it. Next local work remains8.4e automatic secure onboarding,
8.4f/8.6c.3 per-account Telegram dispatch then real controls/recovery acceptance.
Live server8.7 and Payment+email dependencies unchanged.


## November 3 — owner observer screens/server CLI and missing-terminal reporting

Owner requires every operation button to have equivalent server commands using
the same service; saved in AGENTS.md and plan8.6d.1/d.2. Implemented8.6d.1 owner
account detail page at /controllers/accounts/UUID/, linked from Controllers,
and product_account_control status/start/stop/resume/restart/recheck. These are
read-only OBSERVER controls; real trading8.6d.2/e remains unavailable. Active-root
authorization, web MFA/CSRF, durable request receipts, idempotency across UI/CLI,
reason/source/actor/history, current-vs-stale status and busy-read protection.
AccountWorker.enabled prevents new claims/placements after stop, even if a
previous read finishes. Other accounts continue; no terminal process is killed.

Diagnosed reporting failure by read-only checks: owner/account/fingerprint valid,
but configured C:\Program Files\MetaTrader 5\terminal64.exe is missing. No MT5
process visible. Collector now persists TERMINAL_PATH_MISSING and checkpoints,
shows actionable owner message and retries; it never guesses another terminal.
Actual scheduled log subsequently showed this status with orders_sent0 and
controller_changedfalse. Physical installation/second-account verification remain
blocked pending owner installation paths; async question sent, no answer yet.

Validation:37 controls/fleet tests passed;2 targeted browser journeys passed;
13 reporting tests passed; full302 product tests passed in196.525s including17
Chromium journeys; final12 controls/browser tests passed in5.300s. Counts overlap.
Initial test attempt could not reach test PostgreSQL55438; started the existing
isolated cluster and reran. A new recovery fixture initially used a future time;
corrected fixture, retained strict chronology validation. Expected403/400 logs
are negative tests. Reviewed390/1440px screenshots;768px also browser-tested.

Actual operator actions: created44-table product backup, applied additive
operations0003 on5432; Django check/migration consistency passed. New status CLI
on existing owner account reported WAITING_FOR_MT5, not connected. No owner
observer mutation run against real account; mutation tests use isolated fixtures.
No trading start/stop/resume/restart/order, risk/ML/payment/email/env changes.
Existing fleet foundation from prior paused work remains part of this checkpoint.

Commands: docs/product_account_operations.md and product_platform_commands.md.
Next Local PC: verify two distinct demo terminals,8.4e secure enrollment/automatic
provisioning,8.4f/8.6c.3 account-specific Telegram dispatch, then8.6d.2/e/f actual
controls/recovery and8.8c demo acceptance. Live server8.7/8.8d deferred to hosting;
Whop+crypto deferred until domain/hosting; secondary email setup still pending.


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
Whop is now the preferred monthly card-subscription provider (owner decision November 2). Payment plan only: no Whop runtime, credentials, webhook, merchant application or real payment exists. Updated product plan 8.4g into g.1 eligibility/contract, g.2 checkout, g.3 verified events/reconciliation, g.4 date-rule compatibility, g.5 testing; production acceptance remains 8.8b. Preserve calendar anchors, remaining-service late renewal, trials/grace and per-account/bundle pricing. Manual Binance/USDT remains optional existing code; Paddle is not selected. Written approval must describe automatic Telegram-to-MT5 execution and verify merchant country/ownership and payouts. Read docs/product_whop_payment_plan.md. Independent next product step remains 8.5d reporting automation. Documentation checked only; no new application tests, controller/risk/ML/configuration changes.
<!-- whop-plan-20261102-end -->

<!-- product-controller-reports-20261102-start -->
Phase 8.5c implemented: owner-only saved controller status/halt/recovery and sanitized diagnostic ingestion, paginated API and Django Controllers/Incidents panel. No customer attribution from legacy logs. File-only importer imports no trading/MT5 modules and performs no lifecycle/order/risk/ML actions. Actual command product_controller_collect --owner platformowner imported 1,421 records (1 status, 1 halt snapshot, 1 recovery, 1,418 diagnostic entries); replay added 0. All 222 source files unchanged. Diagnostics are not a crash count. Last saved heartbeat October 31 02:07:59 Dhaka is FAILED/P2_DEMO_RECONCILIATION_REQUIRED and stale; current process state is unknown. Saved halt=false retains an older reason, and prior recovery success is separate evidence, not readiness. Product migration 0004 applied on PostgreSQL 5432 after backup; post-change restore verified 38 tables/35 migrations. Owner login/MFA uses normal product flow, no bypass.

Tests: 16 importer and 59 reporting/browser targeted checks passed; cumulative final result recorded in docs/product_controller_reporting_20261102.md. Existing browser whole-page unknown badge count was scoped to account status after new workspace status added. An existing Chromium datetime-local zero-second test flake was fixed with canonical formatting and a forced minute-boundary quote; payment runtime unchanged. Both corrected browser tests passed. New command, source filters, limitations and restart meanings are documented in docs/product_platform_commands.md and API/plan/file map. Next 8.5d automatic/incremental product reporting, then 8.5e full coverage and verified attribution. No background scheduler or live process check added. Existing website/MT5/controller left untouched.
Final product regression: 239 tests passed in 164.608 seconds, including 14 browser journeys.
<!-- product-controller-reports-20261102-end -->

<!-- product-broker-reports-20261102-start -->
Phase 8.5b read-only broker reporting implemented and verified. User created platformowner; do not request credentials. Actual seven-day Exness demo capture/import:177 deal accounting rows,0 positions at capture. Identical replay and a fresh overlapping capture add 0 duplicate deals. Independent raw-source vs PostgreSQL checks match counts/net/balance/equity. No orders/controller/risk/ML changes. Root reporting account registration grants no trading entitlement. Owner MFA not yet confirmed at last check; user must privately run root_mfa if not provisioned and sign in normally; never bypass MFA.

New command (repo root): `.\web\.venv\Scripts\python.exe web/manage.py product_report_collect --register-owner-account --owner platformowner --broker Exness --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --days 7`. Requires MT5 already running; runs once, no scheduler. Website localhost8000 Overview/Accounts → Broker account reports; Trades & reports for rows. Captures older120s are stale, not proof of controller failure. Unknown origin until ledger matching. Source files/backups ignored/private; no account numbers/financial values committed.

Final 222 tests passed 177.804 s (13 browser journeys;25 new backend reporting tests+1 new browser). Fixed empty positions, path resolution, MT5 double-price noise and mutually-exclusive command delegation. Actual combined command verified. Schema/check/static/pip passed; product 5432 backup/restore 37 tables/34 migrations matched. Read docs/product_broker_reporting_20261102.md, current product commands and phase plan. Next 8.5c controller heartbeat/incident ingestion;8.5d automatic/incremental collection and 8.5e ledger attribution/full-period reconciliation remain. ML stays other chat's scope.
<!-- product-broker-reports-20261102-end -->

<!-- native-android-roadmap-20261102-start -->
Current product roadmap updated in docs/p2_product_platform_plan.md section10 with all lettered subphases and evidence-based statuses. Owner now requires a native Android Studio app (Kotlin/Compose), not Capacitor or converted website. Web stays Django templates; shared Django APIs/PostgreSQL; private FastAPI HMAC remains server-to-server only. Android8.2e–g is planned/not started, device acceptance8.8f pending. Website-only pilot need not wait for Android, but requires8.8b–e and existing trading gates. Next implementation8.5b–e read-only broker/controller reporting, then account-worker integration8.4e–f/8.6c–g. Latest evidence remains196tests; no new runtime tests or controller/risk/ML actions in this documentation-only update. Existing global phase numbers preserved; subphase letters make unfinished work explicit.
<!-- native-android-roadmap-20261102-end -->


<!-- product-django-final-20261102-start -->
## Product Phase8 — Django migration and HMAC checkpoint (2026-11-02)

Owner requested one Django-template website, sequential testing, no demo/risk/ML changes. Homepage and identity pages, all existing customer/root workflows and responsive layouts now run from Django; tracked React/Vite source removed. Start: `.\web\.venv\Scripts\python.exe web/manage.py runserver`, open http://localhost:8000/. Existing user website/PG5432 left running; web/.env/root .env preserved. Custom model remains accounts.User.

Private FastAPI gateway implemented with encrypted/scoped/expiring/revocable HMAC keys, persistent replay nonces, timestamp/body integrity, rate limits and account leases. Disabled by default; simulated commands only; no broker-order/controller endpoint. Identity link tokens redirect into purpose-specific server sessions before rendering.

Final cumulative verification: **196 PostgreSQL tests passed in189.941s**, including12 browser journeys and19 HMAC tests. Schema/check/pip/static checks passed. Private PostgreSQL5432 backup/restore matched36tables/32migrations; temporary restore DB removed. Actual public homepage/sign-in/registration inspected via integrated browser. No external mail/payment/order sent. Tests ran in isolated55438/test_product_templates, not the website DB.

Read docs/product_django_migration_20261102.md, docs/product_platform_commands.md, docs/product_worker_security.md and updated docs/p2_product_platform_plan.md. Older React167-test reports are historical. Phase8.2a-d and local8.3-8.8 checks complete; production release false. Remaining real SMTP/owner MFA enrollment, payment/QR acceptance, broker ownership/ingestion/worker entitlement integration, hosting/TLS/recovery/alerts and native acceptance. Next integration: isolated account worker/report bridge (8.4–8.6), without attaching to the existing controller under the current no-touch constraint. Do not confuse product-phase8 with ML/research phase numbers.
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

Files: web/billing/payment_models.py, payments.py, payment_views.py, test_payments.py, migrations 0005/0006; frontend/src/PaymentWorkspace.tsx; package currency support and product readiness. No environment changes were needed; both existing broker presets remain. Product servers and isolated PostgreSQL are left stopped after verification.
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
## November 1: multi-user Django product plan (planning only)

Owner requested a subscription product around P2: PostgreSQL; custom model named
exactly User; user reports/multiple accounts; root-configured per-account or bundle
pricing, trials, grace/extension dates; root-only trading controls; durable incidents,
status and guarded recovery; modern UI and browser navigation tests. Full proposal:
docs/p2_product_platform_plan.md. Static, fictional customer/root concept:
docs/ui/p2_product_dashboard_concept.html. No Django/runtime implementation, package
installation, DB connection, payment setup, risk changes or controller operations.

Existing Phase8 expanded into8.1–8.8; next8.1 is Django/PostgreSQL/accounts.User
in the initial migration and tenant isolation. Offline web work may proceed while
Phase2 acceptance continues. Phase7 MetaApi still follows existing acceptance;
Phase9/live-money deployment requires separate gates/approval. Owner reports9days
and profit; neither claim was independently re-audited this turn. ML otherchat.

Two async clarifications remain pending: Dec1 payment after15days consumed grace
is stated as endingDec15, but15elapsed days endsDec16; choose paused remaining
service vs calendar anchor before billing implementation. Stop-all semantics need
confirmation: recommended block entries/cancel bot pending entries, maintain
protective management, versus explicit liquidation. No execution authorization.
Default grace1day and proposed15total-day extension ceiling include that firstday,
matchingNov12->Nov27. Payment provider/proration/renewal terms remain decisions.

Documentation and static HTML/date checks only. Integrated browser refused local
file:// concept by URL security policy; no browser workaround or navigation-pass
claim. Future local/staging application browser journeys and automated Playwright
are specified. Plan does not claim always-successful recovery of unknown sends.
<!-- product-platform-20261101-end -->

## October 30: S2 runner built/tested; market training stopped at CPU budget preflight

Latest guide:`p1_sequence_forecast_training.md`; active phase plan updated in
`p1_market_prediction_plan.md`. S1 unchanged. Implemented `sequence_models.py`,
`sequence_research.py`, service `market_prediction_sequence_research.py`,18tests,
and pinned optional `requirements-p1-sequence-cpu.txt`. Linear/70,988parameterTCN,
masked joint15/60/240horizons, primary60, original chronology/CAL/gates. Three
folds/threefixedseeds=9neuralruns,20epochs,2CPUthreads,7200s. Matched shared20kFIT
pool; equal-seed ensemble, no bestseed/epoch tuning. TCN gate also references
linear. Includes atomic cells/weights, report/status, source/hash checks and
incomplete-ID protection; no budget reset/retry under a stopped ID.

Actual attempted record:
`data/research/xauusd/sequence_forecasts/icmarkets-xauusd-sequence-forecast-20261030-01`.
`INCOMPLETE_NO_SELECTION`. Runtime medianbatch0.478656s ->projected9448.43s
(2h37m28s), above7200s. Stopped after8.63s BEFOREdevelopmenttarget payloads.
0realestimatorfits,0marketneuralruns,0marketepochs. No report.json/forecast result.
This is COMPUTE CAPACITY, NOT model rejection or gold accuracy failure.
No finaltest/holdout/prospective/P2 outcomes opened. No task process remains.

Actual runtime installed/imported:torch2.15.0+cpu and8previouslyabsent pinned
dependencies, officialCPUindex,--no-deps; existingNumPy2.5.0/sklearn1.9.0 unchanged,
pipcheck clean. No P2 restart/account/config changes; do not assume its process
has loaded new files. Synthetic forward/backward learning works; runtime loss
1.5745->1.4904 is NOTmarketaccuracy. Full nine-run/72-cell orchestration tested
with fake estimators only.18new tests;185forecast/sequence+26audit+152episode=
363targetedP1testspass. Source manifests and frozen code hashes unchanged.
Fixed synthetic contract fixture and local zero-reference relative-metric edge
case before real preflight. No entire-repository/P2 test claim.

S2.1DONE; S2.2attempted/nottrained; S3unavailable. OldPhase1/2/C complete with
unsupported forecasting; Phase3finaltest/4rolling/5tradingstillconditional. No P1
model approved. Next recommendation is one EXPLICITbudget-only2->3hour amendment
andnewID, same architecture/epochs/seeds/data/folds/primary/gates; preserve S1 and
this stopped record. Proposal not applied automatically. Faster approved compute
with oldcap is alternative. No new strategy/data collection/preparation cycle.

Owner should run `market_prediction_sequence_research status --research ...`,
not rerun this ID; exact commands top of `project_commands.md`. `run` now exists
but refuses incomplete IDs; `inspect` requires a completed artifact. `.env`,
`.env.example`,pyproject and bothbrokerpresets unchanged. P2 execution/collector/
runtime/ledgers/settings untouched. Preserve pre-existing dirty/untracked work.
Publish task-only branch `codex/p1-sequence-training-20261030` based on S1 P1-only
publication158d407, never push localmain with unrelatedP2 ancestors.

## October 30: P1 S1 ordered-candle inputs complete; S2 training is next

Owner approved the distinctly bounded S1–S3 sequence experiment after C3's
negative closeout. This is not a reopened C3 search or permission for orders/RL.
Active plan: `p1_market_prediction_plan.md`, detailed new guide:
`p1_sequence_forecast_experiment.md`. C3 remains negative/no nominee.

Implemented `sequence_windows.py`, `sequence_dataset.py`, CLI
`market_prediction_sequences.py`,31offline tests. Actual artifact built/inspected:
`data/features/xauusd/candle_sequences/icmarkets-xauusd-candle-sequences-20261030-01`.
All199,353parent checkpoints/35months retained,4,819,112bytes. UniqueM5=199,353,
H1=15,920.96M5window:full199,258/partial95/missing0;48H1window:full190,275/
partial564/missing8,514. Observed ordered OHLC,age,gaps,mask; no filling prices.
Missing current frame hides branch; state retained across gaps/months. Full means
observed candles, not uninterrupted clock hours. Parent is the existing
`icmarkets-xauusd-price-forecast-dev-20261025-01`, audit
`icmarkets-xauusd-chart-context-20261029-01`; both bound hashes verified unchanged.

Frozen `sequence_windows.EXPERIMENT`:15/60/240targets,primary60,folds1/10/20;
one20kFITpoolperfold eligible for anyhorizon, per-horizon validity masks shared
across models/control; original boundaries/purge/CAL/VAL and gates. Refit matched
C3 WITH control on that pool rather than reuse differently trained scores.
Linear sequence comparator plus one70,988parameter two-branch causalTCN;
3seeds×3folds=9JOINT neural runs,20epochs,2CPUthreads,7200s,no search/revisions.
No best-seed/validation-epoch selection; mean fixedseedensemble before calibration.
Input/spec/hash frozen before any learning; TCN must justify complexity vslinear.

31new tests pass;167forecast/sequence+26audit+152decision-episode=345distinct P1
tests pass; pipcheck clean. Independent allrow alignment,35parentfeature hashes,
101,808window scalars and156source OHLC checks pass. Initial synthetic aliasing
test fixed; no real-source patch. No fullrepo/P2 test claim. Real build/inspect
run here; owner only needs inspect, not rebuild with this existing ID.

Environment unchanged:Python3.13.8/NumPy2.5.0/sklearn1.9.0;Torch NOT installed.
OfficialCPU-index pipdryrun resolved torch2.15.0+cpu and8new dependencies, no
existing replacements. Report:`data/research/xauusd/p1-sequence-dependency-preflight-20261030-01.json`.
This is dependency resolution, not successful runtime import/learning/benchmark.
S2 must check pinned additions, import and compute budget before actual fitting.

**Next: S2.1 implement fixed linear/TCN/control runners and tests/runtime smoke;
S2.2 run the bounded comparison if resources fit. Then S3 report/gate/close.**
S1.1/S1.2done; S2/S3NOTdone. OldPhase1/2 andC1–C3 done (no supported model);
Phase3finaltest/4rolling forecasts/5trading stillconditional. Do not insert another
preparation-only cycle. Incomplete resource run is not a model failure; unsupported
complete S closes with no further automatic revision. No accuracy improvement
claimed by S1. No target/admission/test/holdout/prospective payloads opened here.

P2 runtime/collector/accounts/settings/ledgers/execution and packages untouched;
do not assume a running P2 process loaded any disk commit. No background process
left by this task. `.env`/`.env.example`/pyproject unchanged; broker presets retained.
Preserve all pre-existing dirty/untracked work. Task-only publication is based on
P1 C3 publication3475140, never push localmain with unrelated P2 ancestors.

## October 30: P1 C3 trained and checked — context hypothesis closed, no nominee

Completed the owner's explicit C3 request. Added `context_research.py`, service
`market_prediction_context_research.py`,24tests and `p1_context_forecast_comparison.md`.
Real artifact:
`data/research/xauusd/market_prediction_context/icmarkets-xauusd-context-forecast-20261030-01`.
Bound original `icmarkets-xauusd-price-forecast-dev-20261025-01`, C2 sidecar
`icmarkets-xauusd-observed-context-20261030-01`, original research
`icmarkets-xauusd-price-forecast-research-20261025-01`. Original source/artifacts
unchanged; immutable exact timestamp join, only34extra fields in WITH configuration.

Actual training/evaluation complete:90/90estimator fits,63cells,262.76seconds.
TREE_GRAPH versus TREE_GRAPH_CONTEXT; unchanged full FIT/cap20k, CAL/VAL, three
folds/horizons, primary60, estimator settings and gates. No recency revision,
new setups or search. Control predictions reproduce original exactly (maxdiff0).
Previously inspected DEVELOPMENT labels opened, not final TEST/holdout/prospective.

Primary60:15,823rows(15,810nonflat). WITHOUT ->WITH endpoint MAE5.9916 ->5.9853,
still loses to no-change5.9820. Accuracy51.94% ->51.80% versus CAL-only52.26%.
Brier0.250597 ->0.249861, barely better than50/50's0.25; AUC0.5212 ->0.5338.
80%endpoint interval coverage79.71%, width19.5345; simple intervals also calibrate.
Fiveof7gates fail; only1of3months beats ZERO endpoint error; week-block improvement
interval versus ZERO[-0.03492,+0.02545]. Four-hour accuracy improves52.50% but
endpoint error worsens. **CONTEXT_HYPOTHESIS_CLOSED_NO_SUPPORTED_MODEL**, no nominee.
Small mixed gains are not reliable forecast approval. Trading costs were not used
and cannot explain this price-only rejection. No claim all future approaches fail.

Tests:24new;136forecast/context+26audit+152decision-episode=314distinct P1 tests
pass; pipcheck clean. Independent recalculation of21aggregate score sets from
63prediction cells,162payload hashes,9paired FIT/control samples, scales, original
predictions and bound manifests verified. Real `run`/`inspect` executed here;
operator only needs inspect, not retraining. Initial synthetic fixture path error
was fixed before the real run. Nonfatal Windows core-detection warning did not
prevent completion. No full-repository/P2 test claim or task process left running.

Phase1.1–1.3 done; Phase2.1–2.5 closed negative; C1/C2/C3 DONE. Recorded next action
is closeout with no nominee (completed); no automatic C4 or extra tuning. Phases
3.1/3.2 final evaluation,4.1/4.2 rolling forecasts,5.1/5.2 trading remain conditional
and not started for this forecast system. No eligible next-phase implementation
until a distinct bounded hypothesis is explicitly planned and supported.

P2 execution/collector/runtime/accounts/settings untouched; do not assume any P2
process loaded this commit. `.env`/`.env.example` unchanged, both broker presets
preserved. New artifacts ignored. Pre-existing shared dirty/untracked work remains.
Publication uses P1-only `codex/p1-context-forecast-20261030`, based on P1 C2
publication3838357; local checkout stays main and unrelated P2 commits are not pushed.
See the C3 guide and the top commands/file-map sections for exact owner instructions.

## October 30: P1 C2 observed-candle context built; C3 comparison next

Completed the recorded C2 scope without P2 runtime/collector/account/settings
access or changes. Original Phase2 forecasting family remains CLOSED/no nominee;
no new training or target/admission/test/holdout/prospective outcome reading here.

Implemented `decision_episodes/observed_context.py`, `context_dataset.py`,
`services/market_prediction_context.py` and30 tests. Real build completed and
inspected with all shard checks:
`data/features/xauusd/observed_context/icmarkets-xauusd-observed-context-20261030-01`.
Bound parent `icmarkets-xauusd-price-forecast-dev-20261025-01` and C1 audit
`icmarkets-xauusd-chart-context-20261029-01`. 199,353 matching checkpoints,
35 monthly files,34 columns; approximately5.7MB. Parent969features remain unchanged.

Ten observed-candle fields plus seven gap/span fields per M30/H1; actual complete
bucket counts32,600/15,920 and retained gaps761/754 reconcile with C1. H1 EMA60
available95.37% (formerly0%), M30 EMA60 97.86% (formerly0%). H1 EMA20-distance
95.61% (formerly8.16%). This is improved INPUT availability, NOT forecast accuracy.
No synthetic candles or safe-closure claims. Missing expected current buckets
still yield missing context. EMA/RSI advance per observed bucket, not wall time;
actual jumps enter true range, retained61-bucket gap/span metadata and cumulative
gap count expose missing intervals. See `p1_observed_context_dataset.md` for details.

Testing:30new+260existing=290distinct targeted P1 tests pass; pipcheck clean.
Independent all-row timestamp/count checks,35unchanged parent feature hashes and
4,311sampled numerical comparisons across two months pass. A first causality
fixture lacked enough warmup; expanded to30hours and final suite passed. No P2/full
repository test claim. Build/inspect ran here; operator need only inspect, not rebuild.

Status: Phase1.1–1.3 complete, Phase2.1–2.5 closed negative; C1 and C2 COMPLETE.
NEXT C3: freeze/run ONE paired fixed TREE_GRAPH forecast experiment with/without
these34columns, exact parent row/fold/target admission, existing horizons15/60/240,
primary60/cap/gates, simple ZERO/MOMENTUM/empirical/FAIR/CAL_PRIOR baselines. No new
parameter/window search or automatic revision. Report negatives; failure closes
this context hypothesis. Phases3final-test/4rolling-forecast/5trading remain
conditional. Existing training CLI does NOT automatically consume this sidecar.

No `.env`/`.env.example` changes; both broker presets preserved. No task process
left running. Shared pre-existing dirty/untracked work preserved. Publication uses
P1-only branch `codex/p1-observed-context-20261030`, based on the prior P1 audit
publication, to exclude unrelated unpublished P2 commits; shared checkout stays main.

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

## October 29: P1 C1 context-availability audit complete; C2 next

P1-only implementation, distinct from the CLOSED Phase2 forecasting/recency
family. No P2 execution/runtime/collector access or restart, MT5 connection,
order, configuration change, training, target/admission payload reading or reserved
outcome opening. Concurrent P2/unrelated dirty and untracked work preserved.

Implemented `decision_episodes/context_audit.py`, `services/chart_context_audit.py`,
26 tests and `p1_chart_context_audit.md`. Real command run and artifact inspected:
`data/research/xauusd/chart_context_audit/icmarkets-xauusd-chart-context-20261029-01`.
Source: existing `icmarkets-xauusd-price-forecast-dev-20261025-01` and its hashed
chart snapshots. All199,353 checkpoints,35 partitions,969columns reconciled.
154 entirely missing columns =4 BASIC+14 GRAPH+136 SETUP; inapplicable setup
strengths are not automatically defects. M30/H1 longest uninterrupted sequence
45/22candles,761/754resets. EMA60 and return60 unavailable everywhere. EMA20
distance available53.43% M30 /8.16% H1. No prediction score was improved today.
Missing context is proven; its role in failed predictions remains unproven.

Counterfactual counts only: enough observed buckets without any resets for
return60 at195,075 M30 /190,119 H1 checkpoints. NOT computed features, safe-gap
classification, or permission to bridge outages. No synthetic candles. Complete
bucket gaps include partial-bucket rejection; do not call them broker outage lengths.

Tests run:26new+82forecast+152decision-episode=260passing targeted P1 tests;
pipcheck clean. Independent matrix counts (all969), reset totals vs original chart
report, run lengths and gap/snapshot totals verified. Original artifacts/code unchanged.
No process from this task remains running. Use `inspect`, not rerun the same audit ID.

Phase1.1–1.3 and2.1–2.5 completed; Phase2 remains closed/no nominee. New bounded
context track C1 COMPLETE. NEXT C2: implement/test/build a separately versioned
observed-complete M30/H1 context representation with span/gap metadata; retain old
strict features and label admission. C3 then one paired fixed TREE_GRAPH comparison
with/without context, unchanged primary60/gates, no extra search/revision. Failed
C3 closes that hypothesis. Original Phases3–5 remain conditional, not implemented.
See `p1_market_prediction_plan.md` and the audit guide for finite scope and commands.
`.env`/`.env.example` and both broker presets unchanged. P2 can resume its separate
handoff below; these P1 findings do not modify its approved execution or ML data.

## October 29: execution isolation and edited NEW delivery repair

Supersedes the earlier pending-design note below. Phase 2.3e/f runtime repairs:
TP-only drift on previously verified owned exposure is explicitly observed as a
warning (original intent preserved; exact SL/volume/identity required). Execution
uncertainty disarms orders but no longer cancels Telegram collection. Every message
in a failed burst is recorded; duplicates and later recovery cannot replay it.
NEW-with-edit first snapshots now use first-observed EDIT chronology checks. Actual
20:08 EXTRA arrived after 1.5s but was rejected by the old NEW-plus-edit check.

Code and tests: see [implementation, limits and commands](p2_execution_isolation.md).
Validation: 559 distinct tests passed across the broad regression and targeted reruns;
latest-outcome manifest: data/p2/reports/execution_isolation_test_results.json.
The broad run initially had one temp-log-path test assertion failure; the corrected
recorder/boundary rerun passed 59/59. Final delivery suite 183/183, acceptance suite
57/57. Full-stream fake MT5/Telegram tests are not native order-execution trials.
Native read-only probe confirmed both current SELL allocations, including the actual
TP-only mismatch; two open positions, zero pending, zero orders/modifications sent.
Operator command: read-only p2_demo_run resume PASSED at 2026-10-29 15:31:29 UTC
(21:31:29 Dhaka). Saved halt cleared, two open positions preserved, zero pending,
zero orders sent; trading left stopped. Balance 503.27 USD, equity 493.25 USD are
that snapshot only. Owner may use normal run then status; no second resume needed
unless another halt occurs.
Risk settings, approvals, sizing, existing manual positions and ML work unchanged.
No `.env.example` changes required. Private logs and native audit remain local.

Remaining: operational verification on fresh channel messages, ten-day acceptance,
unseen/ambiguous language and exact trade links, external TP-change provenance.
Execution pause is NOT operational readiness; unknown fills, SL/volume/account
changes still block orders until reconciled. OS/storage/hung-call failures can still
stop the process. No claim to exhaustive testing or guaranteed profitability.
Next: owner-controlled start and acceptance observation. ML belongs to the other
chat; MetaApi integration follows the ten-day test with separate migration tests.

<!-- execution-isolation-update-end -->

## October 29: rejected SLTP retry repair (Phase 2.3e/f)

Implemented exact-position proof for rejected SLTP changes, bounded three-send dispatches,
persisted RETRY_PENDING/backoff, fresh preflight on every retry, runner heartbeat recovery
and same-session channel retry within the original deadline. Newer actions supersede
old retries; uncertainty/close behavior remains conservative. Risk settings, current
halt, trading process and ML untouched. See [repair and tests](p2_management_retry.md).

Final validation: 145 fake-broker/controller regression tests passed (0 failures/errors);
log data/p2/management_retry_final.log. Native behavior after deployment is not yet observed.
The saved incident halt remains untouched; no claim of complete operational acceptance.


## October 25: P1 Phase 2.5 completed; bounded forecast family closed

Implemented the ONE planned recency revision in `forecast_recency.py` and
`services/market_prediction_recency.py`. Four fixed TREE configs: BASIC/GRAPH x
trailing6/12 calendar months. Same model parameters,20k FIT cap, horizons and
CAL/VAL samples; fair50/50 and CAL-prevalence probability controls added. Strongest
original/window-matched simple reference used per metric; no relaxed criteria.
Original code and artifacts remain unchanged. Exact windows/specification/code/
source hashes frozen in request.json before any new fitting.

Actual artifact `data/research/xauusd/market_prediction_recency/icmarkets-xauusd-price-forecast-recency-20261025-01`:
180/180 estimator fits,126 cells,295.59s, complete and inspected.21 new tests plus
213 regressions (234 total) pass; pip check clean. Independent recomputation of42
pooled scores, all paired VAL samples and36 actual FIT selections passed; six
unchanged first-fold12m cases reproduce original forecasts. No worker from this
run remains active. Do not assume anything about P2 worker state/code loading.

Conclusion: BOUNDED_FORECAST_FAMILY_CLOSED_NO_SUPPORTED_MODEL, nominee=None.
Primary60m15,823 observations,13 flats,three validation months,15 week blocks.
Best revision M06_TREE_GRAPH accuracy52.54%, balanced52.34%, endpoint MAE5.9844
versus ZERO5.9820, Brier0.250342 versus FAIR0.25. A chart-free CAL-frequency
reference already reaches52.26% accuracy. Small gains over old models do not
establish useful prediction; every revision still fails pooled endpoint/Brier
criteria. Reasonable80% interval coverage is broad (~19.36 price units); some
range improvements remain secondary. This is not a spread/commission failure.
No trade/P&L or untouched final-test result. Full results and interpretation:
`p1_market_prediction_recency.md`. Dataset is inspected development only.

Phase1 and2.1–2.5 complete, sole revision consumed. Phases3 final test,4 rolling
forecasts and5 trading have no eligible candidate. Closeout is done; no automatic
next training job or TEST opening. A distinct future hypothesis would need explicit
bounded scope. Known missing long M30/H1 context/session resets are one possible
data question, NOT proven cause or promised rescue, and outside this completed
experiment. Do not invent a third recency revision or silently change the gates.

No .env/.env.example changes; both broker presets preserved. No MT5/Telegram/P2
runtime, account, orders, risk, Windows collector/task or reserved outcomes touched.
Pre-existing dirty/untracked work preserved. P2 chat resumes its own handoff,
not this model. Owner only needs inspect now; no repeat training or new research ID.

## October 25: P1 forecasting comparison completed (ML owner)

Active plan remains `p1_market_prediction_plan.md`, prediction before trading.
New Phase2.1–2.4 implemented AND actually run: frozen request, simple forecasts,
linear/tree x BASIC/GRAPH/SETUP,15/60/240m, preselected folds1/10/20. Training uses
up to20,000 chronological FIT rows per cell; all eligible CAL/VAL. No random split.
Prior Phase1 data is unchanged and previously inspected DEVELOPMENT only.

Artifact: `data/research/xauusd/market_prediction/icmarkets-xauusd-price-forecast-research-20261025-01`.
216/216 estimator fits,81 cells,478.56s through fit comparison, complete report
inspected and all hashes checked. No process from this run remains active.
25 new tests+36 dataset+152 related P1 tests passed; pip check clean. Independent
recomputation of27 pooled scores matched MAE/Brier/coverage/counts/chronology.
Import isolation check: no MT5/P2/config imports. These are separate software
checks, not evidence of trading success. See `p1_market_prediction_research.md`.

Research result: `NO_CONFIGURATION_PASSES_DECLARED_PRIMARY_FORECAST_CRITERIA`.
Primary60m15,823 observations,13 flats,15 calendar-week blocks; November2024,
August2025,June2026 validation. Best direction accuracy52.15% (LINEAR_GRAPH),
but every model endpoint MAE is worse than zero-change5.9820; best model5.9906
(TREE_SETUP). TREE_BASIC Brier0.250007, not better than50/50's0.25. Marginal80%
bands cover about80% but average width about19.5 price units. Slight range-error
improvements, notably secondary240m, do not rescue primary endpoint prediction.
No nominated model, final test, P&L or orders. This failure is not a cost filter.

Next Phase2.5 (PROPOSED, not built): ONE bounded revision, four TREE configs:
BASIC/GRAPH x trailing6/12-month FIT. Same parameters/cap/CAL/VAL/horizons/gates;
freeze exact dates/budget before fitting, compare original and window-matched
baselines plus50/50 and CAL-only prevalence. Motivation: weak signal and time
variation, not a guarantee. If it fails, close this bounded family; do not keep
searching or open TEST. If supported, Phase3.1 final-test provenance next.
Phases3 final test,4 rolling forecasts,5 trading translation remain pending.

No .env/.env.example edits, credentials, MT5 connection, Telegram/P2 runtime,
Windows collector/task, account, risk or execution changes. P2 chat can resume
its own recorded work; do not assume this changes running P2 code or settings.
Preserve pre-existing dirty/untracked files and shared documentation changes.
Commands and function map updated; completed research ID is for inspection,
not a request to repeat training. No reserved outcome files were opened.

## October 25: P1 Git publication note

P1 task commit `a3d68da36920a4ee39236fccea36a7dd29188010` contains only its11
code/test/documentation files; pre-existing dirty work stayed unstaged. However,
the push advanced remote main from `c1a3f7e` and also published12 already-existing
local ancestor commits (`a99c72a` through `7ec6b55`) from P2/collector work. This
exceeded the requested task-only publication scope; outgoing history should have
been checked first. Their contents were not edited by this P1 task. No force-push,
rollback, process restart or assumption of runtime loading was made. This note
records the publication for the Telegram chat; do not rewrite shared history.

## October 25: P1 prediction-first assembly (ML chat)

Owner assigns continuous XAUUSD market prediction to this chat and Telegram
execution to the other chat. Active P1 sequence: `p1_market_prediction_plan.md`.
This refines the September roadmap: assemble price-only prediction data now;
do not wait for full lifecycle/TP/SL/close-HOLD assembly before forecasting.
Frozen historical artifacts remain unchanged; P2 reservations remain separate.

Implemented `forecast_features.py`, `forecast_dataset.py` and
`services/market_prediction_dataset.py`: explicit BASIC/GRAPH/SETUP feature groups,
as-of setup joins, separate 15/60/240m endpoint/up/down targets, primary60,
shared maximum-horizon chronological admission, hash-bound monthly NumPy files.
Uses only bound development chart/setup/price_paths payloads. Missing higher
context/answers remain explicit; no future price in inputs, no cost/position gate.
Historical reconstruction is not demonstrated live-arrival parity. Existing
history is previously inspected development data, NOT an untouched final test.

36 new offline tests and152 related P1 tests passed; pip check clean. Windows
sandbox temp access required rerunning synthetic tests outside that restriction.
Actual build/inspect succeeded: `icmarkets-xauusd-price-forecast-dev-20261025-01`
under `data/features/xauusd/market_prediction`. 199,353 checkpoints,35 months,
969 columns,20 development folds. Complete15/60/240m answers197,037/190,190/163,172
before fold admission. All matrices/admissions/counts independently verified;
four complete example horizons recalculated from original candles and two
missing horizons correctly censored. 154 always-missing columns are disclosed;
future trainer must handle unusable columns using FIT only. First full build
caught a cutoff-equality bug, corrected/tested then rebuilt atomically; a cutoff
checkpoint may contain past bar inputs but no complete future answer past cutoff.
No training, P2 runtime access, collector/task changes, .env edits, MT5 connection
or orders. New Phase1.1–1.3 complete for available prediction inputs, not full
lifecycle assembly or forecast-skill evidence. Details in the dataset guide.
Next: Phase2 freeze/run the bounded six-configuration forecasting comparison and
simple forecasts, not another lifecycle or capacity detour. Final-test source
assignment remains explicit and pending; do not borrow P2's reserved outcomes.
See `p1_market_prediction_dataset.md` for commands, functions and artifact details.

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


## October 23: Phase 4.2 collection/evaluation tooling implemented

Built and tested isolated read-only collection and single-use frozen-model
holdout evaluation. Registered the existing October 24 00:00 UTC to November 7
00:00 UTC interval (Dhaka 06:00 endpoints). Actual register passed; collect
returned before native connection because the window is future; early evaluate
correctly returned P2_EXIT_HOLDOUT_WINDOW_NOT_FINISHED without consuming a look.
Zero actual pages, new fits or orders. No controller stop/restart or risk changes.

Collection uses five-minute checkpointed pages, training broker/symbol identity,
4,032-page / 10-million-tick / 512-million-byte limits and a bounded read-only
worker. No scheduler installed: run collect periodically, preserve checkpoints,
then finish retrieval after the interval. This is not an always-running collector.
Evaluation is unavailable until the interval and acquisition finish, consumes
one look before labels, and reuses hashed results. Insufficient coverage yields
INCONCLUSIVE; failed criteria NO_PROMOTION; even gross success stays deployment
blocked by unverified net costs, broker/capital and live receipt parity.

153 research/collector tests passed (23 new); controller acceptance 202/202;
saved-week fake replay 160/160 reviewed expectations over 780 messages with zero
halts, 620 unlabelled. Source-matched validation passed. Read-only controller
status remained healthy; no universal recognition/uptime/profit claim is made.

3.1-3.2 and 4.1 remain complete for this bounded broker experiment. 4.2 tooling
is complete but actual collection and one-time result remain pending; next action
is that fixed acquisition/evaluation, not additional fits. 2.1-2.2 ten-day demo
acceptance continues independently; supported 2.3a-f is unchanged. 5-6 conditional,
7 MetaApi/Linux after the ten-day trial with migration tests, 8-9 pending.
See [p2_exit_holdout.md](p2_exit_holdout.md) for commands, limits and phase map.
.env.example and both broker presets are unchanged. Private artifacts stay local.

## October 23: Phase 4.1 bounded training completed

Actual new experiment run completed12/12 fixed fits and saved sealed validation
choices before development scoring: PRE_TP1 tree depth4/minleaf8; POST_TP1 Ridge
alpha10. Repeating run/status verifies cached artifacts; no extra fits. Earlier
four-fit exploratory run remains separate. Frozen Phase3.2 protocol unchanged.

Development combined mean gross ATR advantage: selected ML -0.161072, reference
HOLD0, first-close -0.028113, first-post-TP1 close +0.060880 on48shared resolved
setups. Post-TP1 alone: ML +0.067397 versus simple close +0.097408 on30setups.
These broker-only reconstructed setups are not VIP trades or dollar account P&L.
Conclusion DEVELOPMENT_ONLY_NO_PROMOTION; no evidence to enable these models.
No outcome-based retuning or new search. Future evaluation remains reserved,
not collected, October24 00:00 UTC through November7 00:00 UTC exclusive.

Implemented durable STARTED-before-fit accounting, consumed failed/interrupted
slots, cached JSON model state, train-only scaling, validation selection, sealed
choices, first-close replay, shared-cohort censor handling, cost stress and paired
date-cluster intervals.99research tests passed (18new); saved-week fake replay
160/160reviewed expectations passed over780messages,0halts,620unlabelled.
Controller acceptance202/202 and source-matched verification also passed.
No actual orders, risk/settings change or controller stop/start/restart. Read-only
status showed continued execution readiness; this is a snapshot, not a guarantee.

Phase4.1 complete; next4.2 bounded acquisition/evaluator for the reserved future
window, then one evaluation of sealed models with no refits. Missing net costs,
broker acceptance/capital and live receipt parity remain deployment blockers.
Phase2.1/2.2 operational ten-day evidence continues separately; supported2.3a-f
implementation stays unchanged.3.1/3.2 complete for this experiment;5/6conditional,
7MetaApi/Linux after ten-day trial with separate migration tests,8/9pending.
See [p2_exit_training.md](p2_exit_training.md) for results, commands and phase map.
Use exit_training status for current fits; exit_experiment remains the historical
zero-fit registration receipt. No .env changes; both broker presets preserved.

## October 23: Phase 3.2 exit experiment frozen; Phase 4.1 next

Implemented and actually ran the new offline exit-experiment registration and
verification. It preserves source hashes, chronological splits/purges, the twelve
fixed fit slots and a later untouched evaluation reservation. No model trained:
zero fits in this new experiment; earlier four-fit exploration was not promoted.
582 included rows:175 training,70 validation,337 previously inspected development
rows;544 resolved,38 censored,23 boundary-purged rows excluded. These are independent
broker setup decision histories, not VIP signals or actual account profits.

The reserved interval is October24 00:00 UTC through November7 00:00 UTC exclusive.
It is RESERVED_NOT_COLLECTED; no collection/scheduler started. Next is Phase4.1's
bounded Ridge/small-tree training (two families,12 fits maximum) and separate
holdout acquisition, then4.2 one-time evaluation. Do not call development data
untouched, and do not enable models on gross proxy results. Costs/fill/capital
validation, Phase5 shadow and later approval remain separate requirements.

81 research tests passed, controller acceptance202/202 passed, saved-week replay
160/160 reviewed expectations passed among780 messages with0halts (620unlabelled).
These are offline fake-execution checks, not profitability or universal recognition
claims. Source-matched acceptance validation passed. No controller stop/start,
orders, risk/settings or broker-presets change. Phase2.1/2.2 ten-day observation
continues; MetaApi follows it with separate migration validation. Phase2.3a-f
supported implementation is tested, not a claim of fault-free future operation.

See [p2_exit_experiment.md](p2_exit_experiment.md) for precise results, limitations,
all phase/subphase statuses and reproducible commands. Phases5-9 remain conditional
or pending; this closes the current Phase3.2 registration package.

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


## October 20, 23:46 Dhaka: user-started controller healthy

Read-only check: MT5 and the user-started Python launcher/child were running.
Two status snapshots advanced heartbeat from17:46:17 to17:46:32 UTC (ages0.3/0.4s),
with advancing broker reconciliation and Telegram roundtrip. CONNECTED_IDLE,
DEMO_EXECUTION, orders_enabled=true, fresh_signal_shadow_verified=true,
quote_quality=OK,last_error=null; no saved halt or stop request. Continuous mode,
no expiry,0open/0pending; controller-reported balance/equity398.20USD. Settings
digest unchanged. Started17:18:24UTC; no new submission attempts (21 cumulative).
Existing historical warnings/old-message rejection counters are not new fills.
Group status RECONCILED; execution_eligible=false is the reconciliation result,
not global order disablement (per-group admission is checked on each request).
No controller/broker mutations performed. Next: observe next eligible live signal;
this health check does not itself prove a future fill or complete acceptance.


## October 20, 23:17 Dhaka: owner restart status check

Read-only p2_demo_run status returned STOPPED/READY_TO_START with last_error null;
its heartbeat was the historical 21:03 Dhaka recovery snapshot. Direct filesystem
inspection found no engine.stop halt and no stop request. Read-only OS process
inventory found MT5 running and no p2_demo_run controller. No fresh broker account
inspection, resume, start, stop, settings change or order was performed. Owner can
start ONE controller using the standard run command; resume is unnecessary unless
a new saved halt appears. Check two advancing status heartbeats after startup,
CONNECTED_IDLE/RECORDING, last_error null, quote_quality OK and Telegram roundtrip.
WAITING_FOR_FRESH_SHADOW may validate and execute the first eligible signal inline.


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

## Fresh channel-message recheck — 29 September 2026

At the owner's request, re-fetched the allowlisted VIP channel under the existing
session ownership lock, bounded to four history pages and starting 28 September
00:00 Dhaka. Retrieved 90 available messages, boundary reached; latest publication
29 September 00:42:52 Dhaka. Compared IDs/text/captions/replies/publication/edit
fields against the prior review: no new IDs or changed available messages.
Private refresh: data/p2/reports/message_review_20260929_refresh.json.
Historical retrieval does not reconstruct missing original revisions/receipts.

Independently read the message bodies this turn: 14693 requests closing after the
21:04 SELL; 14699 reports TP1 and asks SL to entry; 14700 revises TP2; 14702 is a
native reply to 14698 asking to close TP2; 14718 asks close TP1 and move SL to
entry. The last instruction is first-allocation close plus remaining-stop
management, not unconditional close-all. 14661 says Close here without a reply;
exact target remains ambiguous. This confirms management support is necessary,
not proof all unclosed trades would have lost or any ML policy already works.

Re-read the saved tick diagnostic, not rerun: idea14692 TP1 precedes original SL;
idea14717 TP1 occurs after the early-close call and no original SL touch in its
previously inspected window. Owner's exact 0.04-lot fills and reported profits/
avoided loss remain unmatched; no claim against their actual account result.
Next plan unchanged: management intent/linkage replay, guarded execution, then
separate bounded pre-TP1/post-TP1 baseline and ML evaluation. Explicit applicable
provider closes must not wait for predictive model agreement. No runtime edit,
training/test run, MT5 connection, orders, restart or sizing change this turn.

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

## Exact dates of the eight capped-study pairs — 24 September 2026

Read-only reconstruction after the detailed report was invalidated by source changes
reproduced 513 signals and -$57.474. Signal dates/times in Dhaka (UTC+6):
29 June 2026 18:00:26 (+9.956), 19:59:29 (-21.756), 20:43:56 (+7.946);
30 June 13:16:33 (+6.590), 17:09:41 (+6.928), 23:38:15 (+4.148);
1 July 15:17:26 (-46.240); 17 September 15:35:05 (-25.046).
These are hypothetical pair results, not actual demo fills or today's signals.
The 30 June final pair closes 1 July 01:21:58 Dhaka. Full requested study window
remains 26 June–24 September. No controller/broker calls, policy changes or new
model tests; only the capped-one-pair replay was reconstructed from saved inputs.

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

## P2 requested sizing policy and suffix support — 24 September 2026

Recorded owner equity tiers in p2_equity_sizing_plan.md; NOT active yet. VIP parser
now accepts USE DOUBLE LOTSIZE as metadata without changing 0.01+0.01 execution.
59 focused tests passed; no .env/risk/approval edits, broker calls or process control.
Saved controller STOPPED. Next P2 implementation is the requested deterministic
sizing change within existing Phase 2; observation/acceptance and later roadmap
remain. No unbounded ML reopening or automatic P1 join; P1 next 1.3 then 1.4 preserved.

## P2 VIP/free outcome comparison — 24 September 2026

Same-window conditional replay built/inspected:17VIP versus2free complete signals,
23Sep14:53:29–24Sep13:11:52 UTC;252,663Exness ticks through13:37:46 UTC24Sep.
VIP5entered pairs,realized+41.388/floating+11.961USD before unknown costs; free0
entries(both risk rejected). VIP3closed profitable/1closed loss/1partly open.
Largest quote gap3751.044s crosses1VIP pair; not confirmed outcomes/actual P&L or
proof of channel superiority.39focused tests passed. No demo/process/settings,
.env,ML or P1 changes. Source changes invalidate the private report; no background
comparison worker. See p2_provider_comparison.md. Next remains Phase2 actual VIP
observation/acceptance; P1 next preserved(1.3 supervision then1.4 assembly/quality).

## P2 switched to VIP-only source — 24 September 2026

Owner-selected VIP identified through existing authorized Telegram session.
100 bounded backfill observations;17 complete gold snapshots(11 market/6 LIMIT)
parsed and source prices verified. New fxtradingvision_vip profile supports reviewed
unnumbered TP + explicit TP2 and sizing notes without changing approved volume.
Ignored .env now selects VIP only; free history/binding and account loss anchor
remain.734 P2 tests passed, including9 VIP tests; no P1 changes. Read-only MT5
inspection flat/connected, balance79.53 and prior-20.47 separate. Existing signed
approval/rehearsal valid; controller STOPPED, not started by assistant. No orders,
ML or strategy-outcome result. See p2_vip_switch.md for exact owner start commands.
Next: actual VIP demo observation and Phase2 acceptance; MLv2 remains closed
NOT_READY. P1 next remains Phase1.3 supervision then1.4 assembly/quality.

## P2 detailed health history — 24 September 2026

Existing acceptance watcher now retains unhealthy states/recovery transitions and
explicit unknown sampling gaps. It does not infer past downtime, cause of a missed
trade, fills or profitability.8 new health tests and28 acceptance tests passed;
real JSON/page inspected:2 sampled dates,0 Phase2 complete pairs/attempts, prior
-20.47 separate, INSUFFICIENT_OBSERVATIONS and no detected ledger issues.
No executor/settings/.env/P1 change, broker calls or assistant process control.
Controller's08:27 UTC session was still running: prior repair restart outstanding;
this reporter change needs only an old report watcher restart, if one is running.
Next stays Phase2 observations/finite acceptance; MLv2 NOT_READY stays closed.
P1 Phase1.3 supervision then1.4 assembly/quality remains saved. See p2_health_history.md.

## P2 MT5 monitoring recovery repair — 24 September 2026

Owner resume succeeded08:22:50 UTC, flat, balance79.53 and old loss20.47.
Read-only status08:30:04 UTC showed a running continuous PENDING_V1 controller,
DEMO_EXECUTION/orders_enabled true, no error/open positions/pending orders.
Owner started during edits; one owner-controlled restart loads the final fix.
Missing account_info now pauses entries/retries monitoring every five seconds;
recording continues, skipped signals are not replayed, and complete reconciliation
is required before readiness returns. Actual identity changes/uncertain sends
still halt. Validated account responses replace unchecked duplicate reads.
717 offline P2 tests passed35.300s (nine recovery tests included); no real outage
injection, assistant broker calls, start/stop/resume or new trading finding.
No .env/P1 edits. See p2_handoff.md and p2_demo_operator_guide.md.
Next P2: Phase2 observation/reconciliation/acceptance; VIP onboarding separate.
P1 saved next remains Phase1.3 supervision then1.4 assembly/quality.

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

## P1 zones/touches and two-sided setup implementation — 22 September 2026

Phase1.1–1.2 runtime continuation: `docs/p1_setup_component.md` records the exact
algorithm choices, commands, verification and actual build result. New isolated
`setup_states.py`/`setup_dataset.py` plus `services.decision_episode_setup_dataset`.
Repeated zones use last20 confirmed pivots and confirmation-time scale; separated
touches require3 bars plus an earlier0.5V departure beyond the band. Third-touch
rejection is detected without future confirmation of that third high/low.
Six families run independently LONG/SHORT, k2/k5, on complete M5/M15/M30/H1.
Active levels/V/origins freeze, transitions include invalidation/failure/expiry;
unknown gaps reset. Historical touches are CURRENT-asof geometry reconstructions,
not a claim each level/line was already known at each earlier touch.

One compact frame snapshot holds24 states; rows join by checkpoint+timeframe.
Later assembly must not forward-fill over incomplete expected buckets. H4/D1
remain UNBOUND_TRADING_CALENDAR. The new component is still NOT model-ready;
TRIGGERED is a chart description, not an order, profitable trade or probability.
Future labels, wait/geometry, stop-bounded POSITION supervision and episode
admission remain next. This is setup lifecycle, not open-position management.
34 new tests/85 related tests passed3.348s; pip check and isolated import check
passed. No P2 suite/runtime, MT5, ticks, sealed outcomes, training or P&L accessed.

Real build completed AND saved report/manifest inspected, all shards hash-verified:
`data/features/xauusd/decision_episode_setups/icmarkets-xauusd-decision-setups-v1-20260922-01`.
999,527 candles/313,826 frame snapshots/7,531,824 states/103,346 trigger transitions;
invariant failures0;35 monthly shards/~252MiB. M5=199,353/M15=65,953/M30=32,600/
H1=15,920. Family LONG/SHORT transitions: pullback5373/4858, zone-channel18169/
17755, breakout9040/7444, reclaim16826/17908, range1876/1874, transition1085/1138.
Overlapping patterns, not independent trades or win rates. Warmup/missingness
remains significant (volatility1,430,904 state observations, structure/EMA309,688).
The creation ID already exists: INSPECT only; do not rerun build with that ID.

Next: Phase1.3 two-sided path/geometry/wait and supervision; then1.4 assembly,
calendar/reference/tick-context handling and complete quality. Same finite
roadmap, no extra capacity gate. See component guide for the real artifact
inspection rather than inferring research success from synthetic tests.
Owner's venv is ALREADY activated: user-facing commands now use `python`.
`.env`/example and both broker blocks unchanged. P2 operational observation and
acceptance remain independent; no account switch or restart requested. Preserve
all prior dirty work; this P1 chat retains editing ownership until coordination.

## P1 chart component built on real history — 22 September 2026

Phase1.1 implementation, NOT the complete episode dataset. See
`docs/p1_chart_component.md` and finite six-phase `docs/p1_delivery_roadmap.md`.
New standalone chart_features/chart_dataset modules plus
`services.decision_episode_chart_dataset` build/inspect CLI. Implements causal
M1/M5/M15/M30/H1 candle/indicator/developing-turn, delayed k2/k5 pivot, structure,
channel-line and RSI-divergence measurements. Repeated zones/third-touch counts,
six setup states, paths/geometry/wait/supervision and episode admission are NOT done.
No source-bound calendar: H4/D1/reference levels unavailable; unknown gaps reset
technical histories and cause substantial longer-frame warmup missingness.

Real build completed and all shard hashes verified:
`data/features/xauusd/decision_episode_chart/icmarkets-xauusd-decision-chart-v1-20260922-01`.
999,527 M1 bars;199,353 checkpoints;15,960 hourly;35 monthly shards;~726MiB;
invariant failures0. Prior capacity197,006/15,946 reconciles separately: locked
past-five-only sampling adds2,347 checkpoints versus old prior20+entry sampling.
M5 k2 descriptions: UP51,928/DOWN46,886/MIXED84,019/unavailable16,520. These are
chart snapshots, not trades, labels, prediction accuracy or profit evidence.
Saved manifest/report inspected. Historical reconstructed candle-close knowledge
is NOT proof of local arrival parity. Status explicitly
CHART_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE; model_ready=False.
24 new tests;51 related tests passed2.099s; pip check passed. Import check no
MT5/P2/config. No training, P&L, ticks, sealed outcomes or broker runtime accessed.

Next within unchanged BUILD_DECISION_EPISODE_DEVELOPMENT_DATASET: implement
repeated zones/separated touches and six independent LONG/SHORT setup-state
machines, then remaining labels/supervision/calendar/admission. No new capacity
gate. Existing creation ID already exists: owner should INSPECT, not rebuild it.
P2 running process, account, settings and runtime untouched. `.env` and its example
unchanged. P2 still owns its later observation/reconciliation/acceptance work;
this P1 chat retains repository-edit ownership until coordinated handoff.

## P1 resumed: development-build protocol locked — 22 September 2026

This chat owns edits; P2 is idle. Completed
`LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`. See
[p1_decision_episode_build_protocol.md](p1_decision_episode_build_protocol.md)
for specification, exact commands, file/function map and evidence.
Artifact: `data/research_protocols/xauusd/decision_episode_build/icmarkets-xauusd-decision-episode-build-v1-20260922-01`.
SHA256: `fd08cbd9ad53603fdbcf14869d65b864138a29131523be1aa779bb42d0c12489`.
Real metadata lock passed:34 M1/64 tick manifest bindings,20 development folds,
2-240-minute horizons, independent LONG/SHORT, graph-first setup registry and
dynamic lifecycle outcomes.16 new tests/27 related tests passed; pip check passed.
Only metadata was opened: no price payloads, targets, sealed outcomes, training,
P&L, MT5 or P2 runtime. P1 has no model approved for trading.
Next P1: `BUILD_DECISION_EPISODE_DEVELOPMENT_DATASET` under the locked contract.
No P2 code/settings/account/process changed; its next step remains Phase2
operational observation/reconciliation, acceptance report and P1 findings handoff.
Do not infer which commit a running P2 process has loaded. Older 'P1 next' notes
below are historical and superseded by this completed lock.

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

## Latest P2: fixed Exness stop study — 17 September 2026

Implemented the fixed original-SL versus moved-SL study: 139 recognized initial
signals selected chronologically within June 18–September 15 UTC, 655 saved
Exness tick batches (~1.61 GB), timing report and resumable verified storage.
417 P2 tests passed. Results, exact commands and remaining demo work are in
[p2_stop_study.md](p2_stop_study.md). No orders, ML or P1 research ran.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
Final 99 usable completed pairs favor original SL in gross price units; 12 moved
stops missed later TP2, nine original stops occurred before TP1. Proposed demo
policy: keep original SL. Stage 3 execution/settings/shadow approval remains.

## Latest P2: Stage 1 access complete — 16 September 2026

Exness live capture was verified previously; now 3,000 historical ticks were saved
and verified at June 19, August 17 and September 15. 406 P2 tests passed. This is
sampled access, not a complete three-month dataset; timestamp conflicts retained.
Next: Stage 2 fixed cohort/SL comparison, then Stage 3 demo execution. No new
trading outcome, orders, ML or P1 run. Owner authorizes pushing implemented work;
unrelated dirty P1 remains local. [Evidence/commands](p2_exness_history.md).
P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Latest navigation: P2 scaffold and separate-chat handoff (6 September 2026)

P2 now has an offline scaffold inside `src/trading_app/p2/` in this same repo.
Read `docs/p2_handoff.md`, `docs/p2_plan.md`, and `docs/p2_start_prompt.md` for
the complete agreed Telegram plan, file responsibilities and new-chat prompt.
Next P2 task: `BUILD_LOCAL_READ_ONLY_TELEGRAM_RECORDER`. No Telegram connection,
real P2 data, parser, shadow results, training, orders or background job exists yet.
Keep one writer at a time; preserve the existing dirty P1 work.

P1's latest recorded state is the August source-capacity pass and graph/setup
refinement near the end of this file. It is paused for P2 work; its saved next
step is `LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`. No model is approved
for trading. The owner clarified that research prototypes should be built and
improved without demanding deployment-quality profitability at each early step.
Chronology, confidentiality and execution approvals remain in force.

The July dates/HEAD and earlier 'next' statements below are historical. HEAD
before this scaffold was `fdac73c`; use Git for current state. The old 486-test
pass and capacity figures were read from documentation, not rerun this turn.
For current P2 verification use `docs/p2_handoff.md`. `.env.example` is unchanged.

Status date: 2 July 2026

This is the continuation document for a new Codex/chat session. It distinguishes
between code implemented, tests passed, operator commands run, artifacts
inspected, and actual research conclusions.

## Required reading order

1. `AGENTS.md`
2. `docs/trading_system_blueprint.tex`
3. `docs/current_project_handoff.md` (this file)
4. `docs/xauusd_research_plan.md`
5. `docs/project_commands.md`
6. `docs/project_file_map.md`

The blueprint is authoritative. Stop and ask the owner if another document or
an implementation choice conflicts with it.

## Project in one paragraph

We are building a zero-paid-data, risk-controlled MT5 trading research system.
XAUUSD is first; BTCUSD and ETHUSD come later; US oil is deferred. The current
system reads market data from a local MetaTrader 5 demo terminal, stores it with
timestamps and provenance, audits quality, derives reproducible candles,
simulates hypothetical execution, and prepares historical features and answers
for later ML research. It does not place orders. ICMarkets Demo is the primary
XAUUSD research source; Exness Demo was measured as a comparison.

## Explain it like a child

We want to teach a careful robot about the gold market.

1. We built empty labeled boxes and safety locks.
2. We connected the robot to MT5 but only let it look at prices.
3. We measured gold data from ICMarkets and Exness. ICMarkets had the smaller
   spread in our clean samples, so it became the primary research source.
4. We collected roughly two years of one-minute gold candles from ICMarkets.
5. We checked that the candles were valid, ordered, complete where expected,
   and had not been changed.
6. We made consistent larger candles from the one-minute candles.
7. At each completed minute, we described only what the robot could know then.
   These descriptions are called features.
8. Separately, we looked forward and recorded what happened afterward. These
   answers are called labels.
9. We built code that puts old examples in training and newer examples in
   validation, test, and untouched holdout boxes without leaking answers back.

We prepared the schoolbooks and trained one simple logistic baseline; it failed
its predictive/utility gates and was rejected. The robot is not allowed to
trade.

## Safety and scope

- No `order_send`, buy, sell, close, or modify-position implementation.
- No demo execution or live trading.
- MT5 is currently read-only.
- No real broker credentials or account numbers in Git.
- `.env` is ignored and contains local non-secret settings only.
- No paid data APIs, FastAPI, Django, or dashboard.
- No BTCUSD or ETHUSD implementation yet.
- No deep learning or reinforcement learning.
- Future deterministic risk controls must be able to reject model output.
- Bar-level research is screening only; shortlisted periods require later
  bid/ask tick replay.

## Environment and Git state

- Windows, VS Code PowerShell, and Codex App are primary.
- Virtual environment: `venv`.
- Activation: `.\venv\Scripts\Activate.ps1`.
- Interpreter: `venv\Scripts\python.exe`.
- Editable install: `python -m pip install -e .`.
- Branch: `main`.
- HEAD: `5af8506042a4c01d2c331879e0ac600e119f96ac`.
- Recorder, simulator, research, dataset, test, and documentation work after
  that commit is still in the working tree. Do not reset or discard it.
- Preserve existing owner edits, including `.env.example`, `README.md`, and
  `docs/codex_setup.md`.
- `venv/`, `.env`, and `data/` are ignored by Git.

## Architecture

- `config.py`: environment settings and safe defaults.
- `schemas.py`: typed, validated market/account/data records.
- `mt5_gateway/`: isolated real and fake read-only MT5 access.
- `data_storage/`: immutable files, manifests, hashes, and quality records.
- `research/`: candles, features, labels, folds, and research governance.
- `simulator/`: offline event-driven bid/ask execution replay.
- `services/`: command-line workflows that orchestrate core modules.
- `api/`: reserved for later; no server exists now.
- `tests/`: deterministic fake, mocked, and offline tests.

Research calculations operate on saved data and do not directly depend on MT5.

## Completed work and important code

### Foundation and configuration

- `load_settings()` in `src/trading_app/config.py` reads `.env` and rejects
  unsafe settings such as live account type.
- `MarketBar` and related types in `src/trading_app/schemas.py` validate OHLC,
  spreads, symbols, and timezone-aware timestamps.
- `FakeMT5Gateway` in `src/trading_app/mt5_gateway/fake.py` lets tests run
  without MT5.

### Read-only latest-tick recorder

- `MT5ReadOnlyGateway.initialize()` in `mt5_gateway/real.py` connects to the
  local terminal and checks demo information when available.
- `get_latest_tick()` reads XAUUSD bid/ask and rejects stale data.
- `XAUUSDSnapshotRecorder.collect_once()` in `services/mt5_recorder.py` adds
  local arrival timestamps, calculates spread, and appends one JSONL row.
- `run_collection_loop()` repeats safely and reports failures.

There is intentionally no order-submission method.

### Broker comparison

ICMarkets Demo uses `XAUUSD`; Exness Demo uses `XAUUSDm`. Clean samples showed
ICMarkets spread generally near 0.08-0.11 price units and Exness near 0.24 or
higher. ICMarkets was selected as the primary XAUUSD research source. This is a
project measurement, not a universal broker recommendation.

- `broker_scorecard/report.py` calculates broker spread/specification summaries.
- `services/broker_scorecard_report.py` reports saved data by broker and run.

### Historical storage and simulator

- `services/mt5_history_recorder.py` orchestrates read-only historical capture.
- `write_historical_run()` in `data_storage/history.py` stores immutable ticks,
  M1 bars, specification, quality, and provenance.
- `simulator/engine.py` replays hypothetical entries/exits with bid/ask,
  commission, slippage, latency, gaps, stops, targets, and censoring.
- `simulator/batch.py` reports P&L, expectancy, profit factor, drawdown, and
  stressed costs.
- `simulator/baselines.py` contains NO_TRADE, trend, mean-reversion, and
  breakout references.

The old five one-hour mean-reversion result is an engineering smoke test only,
not evidence of profitability. The narrow prospective rule is retired as a
promotion gate but retained as an audit record.

### Two-year native M1 history

The data came through:

```text
Python -> MetaTrader5 package -> local MT5 desktop terminal
       -> logged-in ICMarkets Demo history
```

It was not downloaded from a paid REST API.

- `collect_m1_bar_history()` in `services/mt5_bar_history.py` requests and
  stores date chunks.
- `MT5ReadOnlyGateway.get_bars_range()` in `mt5_gateway/real.py` makes the exact
  `MetaTrader5.copy_rates_range()` call.
- `_bar_from_row()` converts MT5 rows to validated `MarketBar` objects.
- `_normalized_history_row_time()` applies ICMarkets seasonal GMT+2/GMT+3 UTC
  normalization.
- `write_bar_chunk()` in `data_storage/bar_history.py` writes immutable JSONL,
  manifests, quality data, and SHA-256 hashes.

The five-year probe found availability from 1 September 2023. The core dataset
contains roughly two years from late June 2024 through late June 2026.

### Candles and larger timeframes

MT5 supplied native M1 candles containing timestamp, open, high, low, close,
tick volume, spread, real volume, and retrieval time. M1 candles were not built
from the sampled recorder ticks.

Larger candles use first open, maximum high, minimum low, last close, summed
volume, and maximum spread from their complete M1 group.

- `resample_complete_m1_bars()` in `research/bar_resampling.py` builds UTC M3,
  M5, M10, M15, M30, M45, H1, and H4 bars and rejects incomplete groups.
- `compare_native_bars_to_m1()` in `research/native_bar_comparison.py` audits
  derived OHLC against broker-native bars.
- `resample_icmarkets_session_bars()` in `research/session_resampling.py`
  builds broker-session-aware H4/D1 bars.

Quality result: 24/24 M1 chunks passed structural/hash/alignment checks. The
native H4/D1 sample matched derived OHLC. Session derivation accepted 3,063 H4
and 489 D1 bars and rejected partial/abnormal bars without filling prices.

### Labels: historical answers

`generate_horizon_path_labels()` in `research/path_labels.py` records future
after-cost long/short return, favourable/adverse movement, timing, rollover,
quality, and GOOD_LONG/GOOD_SHORT/NO_EDGE over 2, 5, 10, 15, 30, 60, 240, and
1,440 minutes. Each horizon has 706,798 checkpoints.

`generate_barrier_label_rows()` in `research/barrier_labels.py` asks whether a
past-scaled hypothetical stop or target was touched first. The built dataset has
1,413,596 rows: 1,216,395 complete and 197,201 censored/invalid.

If one M1 candle touches both stop and target, OHLC cannot tell the order. The
code marks `AMBIGUOUS_SAME_BAR` instead of guessing. Candidate stop/target
geometry is a research probe, not a permanent fixed policy.

### Features: information available at the time

- `M1FeatureSeries.from_bars()` in `research/features.py` validates M1 input.
- `feature_names()` defines stable feature columns.
- `generate_m1_feature_rows()` uses only the current completed candle and older
  candles—never future data.
- `write_feature_dataset()` in `data_storage/features.py` writes immutable
  compressed data, quality counts, manifests, and hashes.
- `build_m1_feature_dataset()` in `services/feature_dataset.py` orchestrates the
  offline build.

Features currently cover candle body/wicks, rolling returns, distance from
averages/highs/lows, range position, movement/range, spread/activity, and UTC/
ICMarkets time/session information over 5, 15, 60, and 240 minutes.

Built result: 706,799 rows; 579,871 complete; 126,928 degraded with explicit
missing-history reasons. Missing values are not fabricated.

### Chronological model-ready split code

- `calculate_chronological_boundaries()` in `research/dataset_folds.py` creates
  60% training, 15% validation, 15% test, and 10% final holdout periods.
- `assign_purged_split()` removes a row if its future outcome window reaches
  the next period.
- `build_model_dataset()` in `services/model_dataset.py` verifies feature/label
  hashes and common M1 provenance, joins exact checkpoints, removes degraded,
  censored, or ambiguous rows, and writes the four splits.
- `_joined_rows()` performs the join without loading the full datasets at once.
- `write_model_dataset()` in `data_storage/model_dataset.py` atomically writes
  four gzip JSONL files plus request/manifest files and hashes.

Code and real artifact status: implemented, built, and inspected. The artifact
contains 1,002,627 usable rows: 609,600 TRAIN, 148,365 VALIDATION, 149,023 TEST,
and 95,639 HOLDOUT. It purged 600 boundary-overlap rows and recorded hashes for
all four files.

### First regularized logistic baseline code

- `fit_standardizer()` in `research/logistic_baseline.py` fits feature mean and
  scale from TRAIN only.
- `train_logistic_model()` fits a three-class L2-regularized multinomial
  logistic model using deterministic NumPy/Adam passes.
- `evaluate_model()` reports classification, calibration, action coverage, and
  after-cost label-utility screening metrics.
- `run_logistic_baseline_research()` in
  `services/logistic_baseline_research.py` tests declared L2 values and trade
  probability thresholds on VALIDATION, freezes the winner, evaluates TEST
  once, and never opens HOLDOUT.
- `write_logistic_artifact()` in `data_storage/model_artifacts.py` stores the
  weights, train-fitted preprocessing, report, request, and hashes immutably.

Code and artifact status: implemented, trained, inspected, and rejected as a
promotion candidate. The real experiment used 608,004 eligible TRAIN rows,
148,059 VALIDATION rows, and 148,592 TEST rows; HOLDOUT remained unopened.

Selected settings and results:

- L2 strength `0.01`, trade threshold `0.55`;
- validation accuracy 28.85%, macro-F1 15.94%, mean label utility -1.356 ticks
  per row, trade coverage 1.81%;
- test accuracy 28.78%, macro-F1 20.32%, mean label utility -2.135 ticks per
  row, trade coverage 11.97%;
- the selected model predicted no confident GOOD_SHORT examples on validation
  or test;
- NO_TRADE produced zero utility and therefore beat the model.

Conclusion: the training/data-safety machinery passed, but predictive quality,
stability, and after-cost screening utility failed. Preserve the immutable
artifact at
`data/models/xauusd/logistic/icmarkets-xauusd-logistic-baseline-01`; do not
rerun, overwrite, promote, or evaluate HOLDOUT.

Important corrected edge case: some otherwise usable barrier rows know the
best historical side but have unknown `net_price_ticks` for the opposite side
because that side touched stop and target inside one M1 candle. Since the model
could predict either side, the logistic reader now excludes rows unless both
long and short utility are known. It records the exclusion counts for every
model split and never invents the missing result. The failed first real-training
attempt produced no artifact, so the same research ID can be rerun safely.

## Important generated datasets

These live under ignored `data/` and must not be committed:

- M1: `data/raw/mt5/xauusd/bar_history/icmarkets-icmarkets-demo-xauusd/icmarkets-xauusd-m1-two-year-01`
- Session H4/D1: `data/normalized/mt5/xauusd/session_bar_history/icmarkets-xauusd-session-h4-d1-two-year-01`
- Path labels: `data/normalized/mt5/xauusd/path_labels/icmarkets-xauusd-path-labels-two-year-01`
- Features: `data/features/xauusd/m1_checkpoint_features/icmarkets-xauusd-m1-features-two-year-01`
- Barrier labels: `data/normalized/mt5/xauusd/barrier_labels/icmarkets-xauusd-barrier-labels-two-year-01`
- Confirmed model-ready output:
  `data/features/xauusd/model_ready/icmarkets-xauusd-model-ready-two-year-01`

Dataset IDs are immutable output folder names, not broker/account IDs.

## Tests and present capabilities

The complete suite passes 128 tests. Tests cover configuration, schemas,
gateway safety, storage, candle derivation, quality, simulator accounting,
features, labels, provenance, chronological splitting, and boundary purging.
They prove code behavior with controlled fixtures, not profitability.

The project can collect/read XAUUSD demo data, store/audit candles and ticks,
derive timeframes, simulate hypothetical execution with costs, build features
and labels, and prepare chronological model data.

It can now train the first offline logistic screening model. It still cannot
make an approved trading decision, place/modify an order, run shadow/demo/live
execution, collect point-in-time news/macro data, serve an API/dashboard,
support BTCUSD/ETHUSD, resolve intrabar order from M1 OHLC, or claim any
strategy is robustly profitable.

### External Claude-work discrepancy

On 2 July the owner supplied text from another Claude session claiming that a
logistic diagnostic and four side-specific binary models had already been
built, run, and rejected. Those source files, tests, documentation entries, and
generated artifacts are not present in this shared workspace, so their results
cannot be verified or treated as project evidence. Do not claim they exist
unless the missing files/artifacts are later copied here and inspected.

### Fixed-barrier geometry and continuation audit

The next measurement code is now implemented and covered by tests. It opens
only TRAIN, VALIDATION, and TEST model-ready files, joins them chronologically
to verified 60/240/1,440-minute path labels, defines volatility bins from TRAIN
only, excludes path horizons crossing the HOLDOUT boundary, and never opens the
HOLDOUT file.

It measures:

- stop and target distance distributions;
- estimated round-trip cost relative to target distance;
- stop distance relative to current M1 range and candidate lookback range;
- long/short first-barrier outcomes and event times;
- post-target continuation only when path MFE occurs after target time;
- additional favourable movement beyond the target;
- conservative pre-target adverse movement evidence;
- path net/MFE/MAE by candidate, horizon, session, and TRAIN-defined volatility
  regime.

Important files:

- `research/geometry_continuation.py` performs the measurements;
- `services/geometry_continuation_audit.py` verifies provenance/hashes and
  performs the no-HOLDOUT streaming join;
- `data_storage/diagnostic_reports.py` writes immutable request/report/hash
  bundles;
- `tests/test_geometry_continuation_audit.py` proves measurement, immutability,
  and no-HOLDOUT behavior using a deliberately corrupted HOLDOUT file.

Code status: implemented. Automated status: all 128 tests pass. Real artifact
status: completed and inspected on 2 July 2026. The immutable report contains
906,988 development rows, did not open HOLDOUT, and passed its recorded source
and report-hash checks.

The inspection produced two useful conclusions. First, transaction cost is not
the primary defect in the tested geometries: median estimated round-trip cost
was about 9.46% of the 15-minute candidate target and 6.61% of the 60-minute
candidate target. Second, the protective stops were close to ordinary M1
movement: their median distance was only about 1.09-1.12 current M1 ranges, and
the median first-barrier event arrived in three to four minutes. Target-first
rates were only about 31-37%, so these geometries stop many paths very quickly.

There is nevertheless strong continuation evidence among target-first paths.
At 240 minutes, 95.9-97.3% recorded additional favourable excursion after the
fixed target; median additional excursion was 851-897 price ticks depending on
candidate and side. This does not prove that a realizable model can capture the
best later price: MFE is a hindsight measurement conditional on target-first
winners. It does prove that the small fixed target frequently truncates much
larger movement and supports researching dynamic position management.

### Locked position-lifecycle research protocol

The lifecycle protocol implementation and real immutable artifact were completed
on 2 July 2026. The protocol is stored under
`data/research_protocols/xauusd/position_lifecycle/`
`icmarkets-xauusd-position-lifecycle-01`. It is hash-bound to the inspected
geometry audit and the model/path/barrier source manifests.

The protocol defines a neutral, model-free research cohort every 60 minutes for
both LONG and SHORT. Hypothetical positions are reconsidered every five minutes
for at most 240 minutes. There is no fixed profit target. Two wider research
protective-stop candidates use 1.5 and 2.0 times the past-only 60-minute average
M1 range. These are research geometries, not approved broker orders.

At each future state, separate 5/15/60-minute labels compare reproducible net
utility from closing immediately with net utility from holding to that fixed
horizon or an earlier protective stop. Differences within five ticks are
`INDIFFERENT`; the five-tick band is the ceiling of one exit's configured
slippage plus commission. The protocol explicitly forbids a hindsight-best exit
label, purges split-crossing labels, censors unsafe paths, states that overlapping
examples are not portfolio P&L, and keeps HOLDOUT unopened.

Important files/functions:

- `build_position_lifecycle_protocol()` verifies the audit and source hashes and
  constructs the locked rules;
- `validate_position_lifecycle_protocol()` fails if safety or hash invariants
  change;
- `write_position_lifecycle_protocol()` writes an atomic immutable bundle;
- `load_position_lifecycle_protocol()` verifies both file and payload hashes;
- `lock_position_lifecycle_protocol.main()` exposes the command-line lock.

Automated status at protocol lock: all 133 unit tests passed. Real artifact status: created and
read back successfully. `holdout_opened=False`, `ml_training=False`, and
`orders=False`. Optional Ruff was not run because Ruff is not installed in the
current `venv`.

### Position-lifecycle dataset

The development-only builder is implemented, tested, run, and inspected. Its
real immutable artifact is
`data/features/xauusd/position_lifecycle/`
`icmarkets-xauusd-position-lifecycle-two-year-01`.

It produced 336,583 repeated open-position states: 227,471 TRAIN, 57,350
VALIDATION, and 51,762 TEST. The three compressed file hashes passed. No HOLDOUT
rows were written or model HOLDOUT file opened; no model was trained and no
orders were enabled.

The generator creates model-free hourly entry cohorts for both sides and both
locked stop candidates, records surviving position state every five minutes,
uses bid plus recorded spread for executable-side short calculations, includes
slippage and commission, terminates on a hard stop, censors gaps, and prevents a
position or label from crossing a chronological split. Rows reference the
hash-bound entry/current feature checkpoints rather than duplicating the full
feature vector.

Aggregate label balance:

- 5m: 49.1% CLOSE, 47.1% HOLD, 3.3% INDIFFERENT, 0.5% CENSORED;
- 15m: 49.9% CLOSE, 44.9% HOLD, 1.7% INDIFFERENT, 3.5% CENSORED;
- 60m: 48.1% CLOSE, 33.8% HOLD, 0.6% INDIFFERENT, 17.4% CENSORED.

The higher 60-minute censor rate is expected: late position states cannot look
another hour past the locked 240-minute maximum. Build counts include 10,172
hourly checkpoints considered, 8,288 accepted entries, 33,152 side/stop
positions, 28,109 protective-stop terminations, and 830 data-gap terminations.
These are overlapping research examples, not trades or portfolio P&L.

Important implementation files/functions:

- `generate_position_lifecycle_rows()` creates state and fixed-horizon labels;
- `_scan_position_path()` applies executable-side hard stops and tracks only
  MFE/MAE observed by each state;
- `write_position_lifecycle_dataset()` writes immutable split files and quality;
- `build_position_lifecycle_dataset()` verifies protocol, audit, model, feature,
  raw-M1, and chunk hashes without opening model HOLDOUT;
- `tests/test_position_lifecycle_dataset.py` covers side pricing, stop labels,
  boundary censoring, safety flags, and immutable storage.

Automated status: all 136 unit tests pass and compileall is clean.

### Dollar and yield context decision

Free FRED dollar/yield context is approved for a later phase, not inserted into
this already locked price-only dataset. Planned initial daily series are the
nominal broad U.S. dollar index `DTWEXBGS`, nominal Treasury yields such as
`DGS2`/`DGS10`, and potentially the 10-year real yield `DFII10`. They are regime
context, not minute-level execution prices. A future collector must store the
actual availability timestamp and use an as-of join so a bar never receives a
value that had not yet been published. MT5 remains execution truth.

An external Claude-folder implementation was inspected read-only and not merged.
Its deterministic trailing idea remains a useful later comparison, but its
reported study used the first HOLDOUT row instead of the declared boundary,
unpaired entry cohorts, and continuation metrics not conditioned on target-first
paths. Its current numerical conclusions are therefore not project evidence.

## Exact current operator action

No data command is required now. The vintage snapshot, availability audit, and
macro feature dataset were completed and inspected. Do not rerun their existing
immutable IDs, use the unreadable Codex-sandbox-owned CSV snapshot, rebuild the
lifecycle dataset, or rerun the rejected price-only lifecycle model.

### Price-only lifecycle logistic baseline

The simple development-only lifecycle baseline is implemented, trained, and
inspected. It joins each state to the hash-bound entry/current feature snapshots
and trains a separate regularized logistic model for 5/15/60-minute HOLD versus
CLOSE. CENSORED rows are excluded, INDIFFERENT remains an abstention case,
preprocessing is fitted on TRAIN, hyperparameters/thresholds are selected on
VALIDATION, TEST is evaluated once, and HOLDOUT remains unopened.

Real artifact:
`data/models/xauusd/lifecycle_logistic/`
`icmarkets-xauusd-lifecycle-logistic-01`.

All three models are rejected because positive VALIDATION utility reversed on
TEST relative to deterministic `ALWAYS_CLOSE = 0`:

- 5m: validation +1.194 ticks/row; TEST -5.149, coverage 100%, macro-F1 0.497;
- 15m: validation +2.405; TEST -15.804, coverage 100%, macro-F1 0.492;
- 60m: validation +1.368; TEST -9.942, coverage 45.1%, macro-F1 0.334.

`ALWAYS_HOLD` was also negative on TEST (-7.305, -19.161, and -95.021 ticks
per row respectively). The learned models improved on blindly holding at some
horizons but still lost to always closing. Both sides and both stop candidates
were negative. Five- and fifteen-minute utility was negative in every TEST
month; sixty-minute utility was positive only in February 2026 and negative in
the other TEST months.

The strongest evidence is regime drift: TEST average-range/realized-movement
features shifted by about 2.7 TRAIN standard deviations. This price-only model
did not generalize to the later volatility regime. These values are overlapping
state-label utility, not trades or portfolio P&L, so the rejected model must not
advance to replay, shadow, or execution.

Important files/functions:

- `fit_binary_standardizer()` fits horizon-specific preprocessing on clear
  TRAIN labels only;
- `train_binary_lifecycle_model()` trains deterministic regularized logistic
  models;
- `evaluate_lifecycle_model()` reports calibration, abstention, utility, and
  side/stop/month stability;
- `run_lifecycle_logistic_research()` performs VALIDATION selection and one TEST
  evaluation without opening HOLDOUT;
- `write_lifecycle_logistic_artifact()` stores all three models and hashes;
- `tests/test_lifecycle_logistic_research.py` uses a deliberately corrupt
  HOLDOUT file to prove it is never opened.

All 141 unit tests pass, compileall is clean, and request/report/model hashes
match. This is genuine offline ML training, but it produced no approved policy.

## Point-in-time FRED external-context foundation

The provider-neutral schema, immutable storage, official read-only FRED graph
CSV collector, and leakage audit are implemented. The collector uses no API
key and no paid API. It stores observation date, actual UTC retrieval/arrival
time, source/release metadata, and a conservative latest-at-retrieval revision
identity. Because graph CSV is the latest vintage and does not prove original
publication time, historical values become usable only at retrieval time; they
are never backdated to their observation dates.

The real immutable snapshot `fred-xauusd-context-20260703-01` was collected and
inspected. It contains 1,992 observations: 498 each for `DTWEXBGS`, `DGS2`,
`DGS10`, and `DFII10`. The range begins 1 July 2024. The three yield series end
29 June 2026; the dollar index ends 26 June 2026, consistent with its later
publication lag. All request/observation/quality files have SHA-256 records.
No model was trained, no HOLDOUT was opened, MT5 was not contacted, and no order
path exists.

Important files/functions:

- `FredCsvGateway.fetch_series()` downloads only the four approved series and
  assigns conservative retrieval-time availability;
- `collect_fred_macro_snapshot()` gathers one retrieval snapshot and writes its
  official metadata and safety flags;
- `write_macro_snapshot()` writes an immutable, hash-recorded artifact;
- `resolve_as_of()` returns only observations actually available by a model
  checkpoint;
- `run_macro_asof_audit()` compares strict availability with the deliberately
  unsafe observation-date-only counterfactual without opening HOLDOUT;
- `tests/test_macro_data.py` and `tests/test_macro_asof_audit.py` prove parsing,
  immutability, hash checking, allowlisting, and no historical backdating.

The full suite passes: 141 tests. The real FRED collection passed. Codex could
not run the real cross-artifact audit because the desktop sandbox denied one
generated data tree in normal mode and the other in elevated mode; this is a
tool boundary, not an application failure. The owner must run the documented
audit locally and share its terminal output/report.

## Next gate after the FRED snapshot

The free vintage-aware FRED/ALFRED implementation is complete. The optional
`fred_api_key` setting validates the local 32-character key, while
`.env.example` remains blank. `FredVintageGateway` uses official API v1
`output_type=1` real-time periods, paginates safely, sanitizes provider errors,
and never persists the key or a keyed URL.

Because FRED supplies a historical availability date but not an exact intraday
publication timestamp, every version becomes usable at `00:00 UTC` on the day
after `realtime_start`. This deliberately delays information rather than
leaking same-day knowledge. Each row stores real-time start/end dates and a
stable revision identity. Snapshot quality now reports unique observations and
revision-version counts per series.

The local API key was validated read-only against the official DGS10 vintage
endpoint. The implemented gateway also passed a real read-only probe: six DGS10
rows, with the first 22 June observation conservatively available on 24 June.
No artifact was written by Codex, preventing another sandbox-owner ACL problem.
All 146 unit tests pass.

Important files/functions:

- `Settings.fred_api_key` and `load_settings()` load and validate the optional
  local key without introducing broker credentials;
- `FredVintageGateway.fetch_series()` retrieves all real-time versions with
  pagination and key-safe errors;
- `_parse_vintage_rows()` assigns next-day availability and revision identity;
- `collect_fred_vintage_snapshot()` persists an immutable versioned snapshot
  while explicitly recording `api_key_persisted=false`;
- `write_macro_snapshot()` now reports unique observations and revision counts;
- `resolve_as_of()` selects the latest observation/version genuinely available
  at a checkpoint;
- `tests/test_fred_vintage_data.py` covers pagination, revision timing, secret
  redaction, immutable storage, and quality counts.

The next gate is operator collection plus the real as-of coverage audit. Do not
create macro features or retrain until that report is inspected. No paid API,
execution, deep learning, RL, shadow mode, or live trading is authorized.

## Verified vintage coverage and macro feature dataset

The real user-owned vintage snapshot and audit were completed and inspected.
The snapshot contains 2,478 versions across 517 unique dates per series:
`DFII10`, `DGS10`, and `DGS2` each have 517 versions and no revisions;
`DTWEXBGS` has 927 versions, including 410 revision versions. Its first values
are dated 3 June 2024. The yields end 29 June 2026 and the dollar index ends 26
June. The API key was not persisted; file hashes pass; HOLDOUT, training, and
orders are all false.

The strict as-of audit passed 100% coverage for 61,607 TRAIN, 15,068 VALIDATION,
and 14,892 TEST unique lifecycle checkpoints. This is 91,567/91,567 total. It
means the external values can be joined without known future leakage under the
conservative next-day policy. It does not mean they improve predictions.

The point-in-time macro feature builder is implemented, tested, run, and
inspected. Real immutable artifact:
`data/features/xauusd/macro_context/`
`icmarkets-xauusd-macro-context-two-year-01`.

It produced all 91,567 rows with zero insufficient-history skips and 18
features: level, one-release change, five-release change, and age for each of
the four series, plus 10y-minus-2y Treasury slope and 10y nominal-minus-real
spread. Average information age is 2.99 days for `DTWEXBGS` and 1.03 days for
each yield series; maxima are 7.91 and 5.91 days respectively. Freshness is an
explicit model input, so weekends and slower dollar publication are visible.

Important files/functions:

- `generate_macro_feature_rows()` advances observation versions only when
  their `available_at` time is reached and computes past-release changes;
- `_SeriesState.latest_history()` selects the latest version known at a
  checkpoint without opening future data;
- `write_macro_feature_dataset()` writes hash-bound TRAIN/VALIDATION/TEST gzip
  files and no HOLDOUT file;
- `build_macro_feature_dataset()` requires exact snapshot/lifecycle hashes and
  a 100%-coverage audit before building;
- `tests/test_macro_feature_dataset.py` proves revision timing, derived
  features, hash binding, immutable IDs, and no-HOLDOUT/no-training behavior.

All 148 unit tests pass. No model was trained in this step. The next safe
implementation is a paired macro-aware lifecycle logistic baseline using the
same labels, chronology, algorithm, and selection rules as the rejected
price-only baseline. Only the additional 18 macro inputs may differ. This will
measure whether macro context actually improves untouched TEST utility rather
than merely improving data coverage.

## Paired price-plus-macro lifecycle logistic result

The paired macro-aware logistic baseline is implemented, trained, and inspected.
It used the exact lifecycle labels/splits, optimizer, epochs, batch size, L2
grid, confidence grid, abstention policy, and TEST metric as the price-only
artifact. Only 18 point-in-time macro features were added at each decision
state. HOLDOUT remained unopened.

Real artifact:
`data/models/xauusd/lifecycle_macro_logistic/`
`icmarkets-xauusd-lifecycle-macro-logistic-01`.

TEST incremental utility versus `ALWAYS_CLOSE = 0` and paired price-only delta:

- 5m: macro -7.579 ticks/row, price-only -5.149, delta -2.430 (worse);
- 15m: macro -0.103, price-only -15.804, delta +15.702 (near break-even but
  still negative);
- 60m: macro -6.984, price-only -9.942, delta +2.957 (better but negative).

Therefore the macro logistic model is rejected. Macro context materially helped
the 15-minute horizon and modestly helped 60 minutes, but it did not produce
positive TEST utility and damaged five-minute decisions. Five-minute utility was
negative for both sides, both stop candidates, and every TEST month. Fifteen
minutes was positive only for the 1.5x stop subgroup and March; sixty minutes
was positive in February and April but strongly negative in March. The
dominant TEST drift remains long-window price range/movement at roughly 2.7
TRAIN standard deviations; macro inputs did not remove that regime problem.

Important files/functions:

- `run_lifecycle_logistic_research()` now optionally attaches the verified
  macro index while preserving price-only defaults;
- `_load_macro_feature_index()` verifies schema, hashes, chronology, row counts,
  and safety flags for TRAIN/VALIDATION/TEST only;
- `_load_lifecycle_matrix()` adds macro context only at the current decision
  checkpoint, avoiding duplicate slow features at entry;
- `_paired_comparison()` requires identical training/search settings and reports
  validation/TEST deltas against the immutable price-only artifact;
- `lifecycle_macro_logistic_research.main()` exposes the paired command and
  explicitly disables automatic promotion;
- `tests/test_lifecycle_logistic_research.py` tests exact paired settings,
  added-feature count, mismatch rejection, and HOLDOUT isolation.

All request/report/model hashes passed. All 149 tests pass. No order, shadow,
demo, or live path was enabled. The next blueprint-aligned implementation is a
paired gradient-boosted-tree baseline for nonlinear price/macro interactions,
with the same chronology and no HOLDOUT access. It must be compared against both
logistic artifacts and `ALWAYS_CLOSE`; model complexity alone is not promotion.

## Exness cross-broker expansion status

The owner activated an Exness Demo terminal with `XAUUSDm`, fixed UTC history
offset zero, read-only MT5 enabled, and demo account type. A real one-tick
preflight passed with spread price 0.240 / 240 broker points. No order function
was called.

The five-year availability probe was completed and inspected. Exness does not
extend the project to five years: it exposes 999,523 M1 bars from 1 September
2023 through 2 July 2026, almost the same period as ICMarkets. Exness therefore
serves cross-broker robustness, not longer history. The full available source
was collected into 34/34 immutable `quality=OK` chunks under
`data/raw/mt5/xauusd/bar_history/exness-exness-demo-xauusdm/`
`exness-xauusdm-m1-full-01` with zero failures.

The native H4/D1 audit passed for 22--26 June 2026: 30/30 H4 and 5/5 D1 OHLC
matched M1 exactly. Exness native boundaries are UTC H4
`00/04/08/12/16/20` and D1 `00:00`. M1 history shows a roughly 68-minute daily
maintenance break shifting between UTC 20:57--22:05 and 21:57--23:05 with US
DST; weekends remain market closures.

An explicit fail-closed broker research profile is implemented. It preserves
the existing ICMarkets profile and adds `EXNESS_XAUUSDM_UTC_V1`, accepted only
for Exness + `XAUUSDm` + fixed zero offset. Feature, path-label, and barrier-
label builders now use the reviewed profile instead of an ICMarkets-only guard.
Path gaps are supplied by the profile, and scheduled maintenance is kept
separate from unexpected data gaps and weekend closures.

The real Exness past-only M1 feature dataset was built and inspected:
`data/features/xauusd/m1_checkpoint_features/`
`exness-xauusdm-m1-features-full-01`. It contains 999,523 rows: 816,423 OK and
183,100 DEGRADED, with a matching compressed-file hash. The request records the
Exness profile, no model training, and no orders.

Important files/functions:

- `research_profile_for()` returns only reviewed ICMarkets/Exness combinations;
- `exness_gap_classifier()` identifies measured daily breaks, weekends, and
  unexpected gaps;
- `M1BarSeries.from_bars()` now accepts the selected gap classifier;
- `generate_m1_feature_rows()` accepts the profile's broker-local offset;
- feature/path/barrier services record the selected profile and validate source
  history offset fields instead of hardcoding ICMarkets;
- `tests/test_broker_research_profiles.py` covers summer/winter maintenance,
  weekends, unexpected gaps, accepted settings, and fail-closed mismatches.

Exness documents `XAUUSDm` as the `-m` Standard-account symbol. Standard
pricing charges no separate commission, so the Exness research profile now
records `EXNESS_STANDARD_SUFFIX_M` and requires commission per lot per side
`0`. Label services reject a conflicting declared commission rather than
silently copying the ICMarkets assumption.

Real Exness artifacts built and inspected on 3 July 2026:

- path labels: `exness-xauusdm-path-labels-full-01`, with 999,522 rows per
  horizon and 997,876 complete two-minute paths;
- barrier labels: `exness-xauusdm-barrier-labels-full-01`, with 1,999,044
  candidate rows and 1,713,315 complete rows;
- model-ready data: `exness-xauusdm-model-ready-full-01`, with 839,592 TRAIN,
  217,280 VALIDATION, 211,098 TEST, and 143,312 sealed HOLDOUT rows;
- logistic baseline: `exness-xauusdm-logistic-baseline-01`.

The baseline is rejected. It selected L2 `0.01` and threshold `0.55`, but made
only one validation trade (coverage 0.000461%) and that label lost 3,582 ticks.
TEST coverage rose to 0.689% and screening utility appeared positive, but that
large regime/coverage change is unstable and the report explicitly says the
overlapping label utility is not portfolio P&L. Validation macro-F1 was 0.1790
and TEST macro-F1 0.1668. HOLDOUT remained unopened.

All generated request hashes and safety flags passed. No orders were enabled.
All 151 tests pass. The next safe Exness research step is the geometry and
continuation audit followed by an Exness lifecycle protocol/dataset; it must
not promote the rejected fixed-barrier classifier. The broader primary-model
plan still proceeds to one paired gradient-boosted lifecycle baseline before
any shadow or execution work.

## ICMarkets Standard pricing correction (3 July 2026)

The owner confirmed that the historical ICMarkets `XAUUSD` M1 source came from
a Standard demo account. ICMarkets Standard embeds its markup in the recorded
spread and has zero separate commission. Earlier ICMarkets cost-aware artifacts
incorrectly added the Raw Spread USD commission of `3.50` per lot per side to
the already-recorded Standard spread. Those old labels, geometry, lifecycle
datasets, and downstream price/macro models are preserved for audit but are
superseded and must not be used for promotion or the tree experiment.

The implementation now separates `account_type=demo` from
`broker_pricing_type=STANDARD|RAW_SPREAD`. `validate_declared_commission()`
forces ICMarkets Standard to `0`, Raw Spread to `3.50`, and rejects unspecified
pricing for cost-aware labels. New bar-history requests persist the pricing
tier. Because the older source request predates this field, corrected label
requests explicitly record `OPERATOR_CONFIRMED_LEGACY_SOURCE` provenance.

Corrected immutable artifacts were built and inspected:

- path labels: `icmarkets-xauusd-standard-path-labels-two-year-01`;
- barrier labels: `icmarkets-xauusd-standard-barrier-labels-two-year-01`, with
  1,413,596 rows and 1,216,395 complete rows;
- model-ready data: `icmarkets-xauusd-standard-model-ready-two-year-01`, with
  609,600 TRAIN, 148,365 VALIDATION, 149,023 TEST, and 95,639 sealed HOLDOUT;
- fixed-barrier logistic: `icmarkets-xauusd-standard-logistic-baseline-01`;
- geometry audit: `icmarkets-xauusd-standard-geometry-continuation-01`;
- locked lifecycle protocol: `icmarkets-xauusd-standard-position-lifecycle-01`;
- lifecycle data: `icmarkets-xauusd-standard-position-lifecycle-two-year-01`;
- price-only lifecycle logistic:
  `icmarkets-xauusd-standard-lifecycle-logistic-01`.

The corrected fixed-barrier logistic improved TEST screening utility from
`-2.1350` to `-1.3000` ticks per row, but validation (`-1.2359`) and TEST remain
negative. Accuracy is 28.85% VALIDATION / 28.78% TEST and macro-F1 is 0.1594 /
0.2032. It remains rejected; HOLDOUT was not opened.

Corrected median cost-to-target fell from 9.46%/6.61% to 5.04%/3.52% for the
two barrier candidates. Continuation rates after target are unchanged because
commission does not alter the observed price path. This strengthens the prior
conclusion that cost mattered but fixed short-horizon geometry and regime
instability are the larger defects.

The corrected lifecycle logistic is also rejected. VALIDATION utility was
positive at 5/15/60 minutes (`+1.0945`, `+2.9292`, `+1.1137`) but TEST reversed
to `-6.0607`, `-15.9769`, and `-5.8114`. HOLDOUT remained unopened and no order
path was enabled.

The corrected macro rebinding and nonlinear experiment are now complete. The
new as-of audit had 100% strict coverage over 61,607 TRAIN, 15,068 VALIDATION,
and 14,892 TEST checkpoints. The corrected 18-feature artifact is
`icmarkets-xauusd-standard-macro-context-two-year-01`.

The corrected paired macro logistic remains rejected. TEST utility was
`-7.9131`, `-0.2651`, and `-5.7172` ticks per row at 5/15/60 minutes. Macro
context again helped 15 and 60 minutes but did not beat `ALWAYS_CLOSE=0`.

The first predeclared nonlinear lifecycle model is implemented and run using
scikit-learn 1.9 histogram gradient boosting. It used only two complexity
choices (7 or 15 leaves), fixed 100 iterations, no random internal validation,
VALIDATION-only selection, and one TEST evaluation. Artifact:
`data/models/xauusd/lifecycle_boosted/`
`icmarkets-xauusd-standard-lifecycle-boosted-01`.

TEST utility versus corrected references:

- 5m: tree `+0.0694`, price logistic `-6.0607`, macro logistic `-7.9131`,
  positive in 3/5 TEST months;
- 15m: tree `-7.0829`, price logistic `-15.9769`, macro logistic `-0.2651`,
  positive in 1/5 TEST months;
- 60m: tree `-24.9267`, price logistic `-5.8114`, macro logistic `-5.7172`,
  positive in 1/5 TEST months.

The tree is rejected: it is not positive at every horizon, does not beat both
logistic references at every horizon, and is not stable across months/groups.
The narrow 5-minute result is evidence worth preserving, not permission to
retune TEST or open HOLDOUT. No order or execution path was enabled.

The read-only tick availability probe and full pricing-aware Standard M1
collection are now implemented/run. Real immutable tick probe:
`data/research/xauusd/tick_history_probes/`
`icmarkets-xauusd-standard-ticks-five-year-availability-01.json`.

The five-year request sampled 59 calendar chunks using three 15-minute weekday
windows per chunk. Only 3 chunks were available, 56 unavailable, and zero
failed. The first sampled tick was 6 April 2026 and the last was 2 July 2026.
Nine available windows contained 65,525 ticks, averaging 485.37 ticks/minute.
Median sampled spreads were usually 7--10 points; p90/p99 were generally 10,
with one 5 May window widening to 22/47 points. Maximum sampled quote gaps were
2.17--6.38 seconds. Estimated uncompressed JSONL volume is roughly 127.76 MB
per 23-hour trading day. No bulk ticks were saved and no orders were enabled.

The full Standard M1 source is now:
`data/raw/mt5/xauusd/bar_history/icmarkets-icmarkets-demo-xauusd/`
`icmarkets-xauusd-standard-m1-full-01`. It contains 999,527 M1 bars across
34/34 `quality=OK` chunks, from 5 September 2023 through 2 July 2026, with zero
failed chunks and explicit `broker_pricing_type=STANDARD`. This adds roughly
ten early months beyond the previous two-year training source.

Important interpretation: broker tick history does not provide five years; it
provides roughly April--July 2026 in sampled windows. It can improve recent
execution/path validation but cannot expand long-term TRAIN. The M1 source is
the coverage expansion.

The timestamp audit and compressed collector are now implemented. Across 135
M1 bars, seasonal broker normalization matched all 540 OHLC fields (`1.0`),
while native UTC matched about one field in 540 (`0.00185185`). The audit chose
`BROKER_SEASONAL_OFFSET` and approved bulk collection.

The real 2 July smoke chunk contains 600,863 ticks, no out-of-order rows, two
exact duplicates, p50/p90/p99 spread `0.09/0.11/0.12`, and a 4.47 MB gzip
file. Its stored and recomputed SHA-256 hashes match. The 3,660.653-second
maximum gap is the daily metals maintenance closure. No orders were enabled.

The full compressed collection is complete: 64 weekday chunks, 40,117,559
ticks, 293.19 MB compressed, zero unavailable/failed days, zero out-of-order
ticks, and 64/64 matching data hashes. There are 2,558 exact duplicate rows;
they are retained as source observations and explicitly measured.

The final ask-aware fidelity artifact is
`data/research/xauusd/tick_m1_fidelity/`
`icmarkets-xauusd-standard-tick-m1-fidelity-02`. It compared 86,226 minutes
and all 40,117,559 spreads. Bid M1 OHLC is highly faithful: 99.99942% of fields
matched and 86,225/86,226 minutes matched exactly. The constant-spread ask
reconstruction is not faithful: only 34.7697% of ask OHLC fields and
10,232/86,226 complete ask minutes matched. The M1 spread understated the
actual tick spread on 69.4585% of ticks; tick spread p50/p90/p99 was 10/12/24
points and mean absolute spread error was 0.027626 price units.

All 697 M1 `AMBIGUOUS_SAME_BAR` cases in the overlap were resolved by tick
order: 420 stop-first and 277 target-first. HOLDOUT was not opened, no model was
trained, and no order path exists. Artifact `-01` lacks the final ask-side
fields and is superseded by `-02`.

Research conclusion: M1 bid candles remain suitable for long-history price
features, but M1 plus one constant spread is not reliable enough for
executable-side labels, especially short exits/stops. Existing M1-derived
lifecycle results remain historical baselines, not promotion evidence.

The development-only tick correction is now complete. Final artifact:
`data/normalized/mt5/xauusd/tick_corrections/`
`icmarkets-xauusd-standard-tick-corrections-development-02`. Artifact `-01`
lacks the final grouped summaries and is superseded by `-02`.

The service enforced the locked HOLDOUT boundary by flooring it to the last
complete minute (`2026-04-18T02:12:00Z`). It read 4,155,204 verified ticks from
10 files and built 13,544 executable quote minutes. It corrected 23,300
barrier rows and 6,397 lifecycle rows across 474 hypothetical positions.
All output hashes match; HOLDOUT/training/orders are false.

Barrier result: 22,884 best actions were unchanged, 251 changed, and 165 became
data-invalid because the tick path had a missing minute. M1 utility was
optimistic: corrected minus old utility averaged `-12.2380` ticks for LONG and
`-13.5475` for SHORT. The wider 60m/2x candidate was most overstated
(`-13.3234` LONG, `-14.9333` SHORT). Wide entry-spread SHORT rows were worse by
`-22.0484` ticks on average. Outcome changes included 128 SHORT and 85 LONG
old target-first cases becoming stop-first; only four LONG stop-first cases
became target-first.

Lifecycle result: action changes increased with horizon: 76 at 5m, 187 at 15m,
and 697 at 60m. Corrected HOLD-minus-CLOSE comparison shifted negatively at
every side/horizon (`-1.50/-1.09` ticks at 5m LONG/SHORT,
`-4.14/-2.21` at 15m, and `-17.18/-5.34` at 60m). The largest grouped error was
60m LONG with the 2x stop in elevated spreads: `-31.5964` ticks. This confirms
the old M1 execution labels were generally optimistic; tick fidelity does not
rescue the rejected lifecycle baseline.

The owner approved the recommended boundary reset. Generation-two protocol
`data/research_protocols/xauusd/multifidelity/`
`icmarkets-xauusd-multifidelity-20260704-01` is now locked. Its protocol file
hash matches its manifest and its internal content hash validates.

The old April 18 lifecycle protocol is explicitly
`RETIRED_REJECTED_NOT_PROMOTION_ELIGIBLE`; it is preserved for audit but cannot
promote a model. All inspected data through `2026-07-03T00:00:00Z` is now
development. July 3--6 is an embargo, and the new prospective HOLDOUT begins
`2026-07-06T00:00:00Z`. The HOLDOUT requires at least 20 completed trading days
and 28 calendar days before one-time outcome evaluation. Operational collection
and quality checks are allowed; outcome labels are not.

The protocol hash-verifies 999,527 M1 bars across 34 chunks and 40,117,559
ticks across 64 chunks. Roles are strict: M1 bid history supplies past-only
features/regime context; recorded bid/ask ticks supply executable labels. M1
plus a constant spread is forbidden as label truth. Development selection uses
expanding monthly walk-forward windows (May, then June--2 July) with a 240-minute
purge. There is no claim of an untouched historical TEST because all old data
was inspected. No training or order path was enabled.

The full generation-two development dataset is now complete:
`data/features/xauusd/generation2_development/`
`icmarkets-xauusd-generation2-development-20260702-01`.

It contains 17,490 five-minute feature checkpoints, 28,109 tick-accurate
barrier rows, and 45,476 tick-accurate lifecycle states. The files total only
about 8.28 MB compressed because label rows reference feature timestamps rather
than duplicating all features. They were built from all 40,117,559 development
ticks and 86,226 quote minutes. All request, quality, and data-file hashes
match; HOLDOUT/training/orders are false.

Feature timestamps run from 6 April 00:00 through 2 July 23:55 UTC. Barrier
labels stop at 2 July 20:55 and lifecycle states at 20:20 because later rows
would require future paths beyond the development cutoff. No July 6+ data was
read. There are 14,065 quality-OK and 3,425 degraded feature checkpoints; only
OK checkpoints can create entries. The build produced 4,456 hypothetical
lifecycle positions. Tick gaps censored 102 LONG and 100 SHORT barrier rows.

Walk-forward membership was inspected from the stored rows. Fold 1 has 5,222
feature TRAIN and 5,746 feature VALIDATION checkpoints; fold 2 has 10,967 TRAIN
and 6,523 VALIDATION checkpoints. Barrier labels have 8,417/9,374 fold-1
TRAIN/VALIDATION and 17,802/10,307 fold-2 TRAIN/VALIDATION rows. Every lifecycle
horizon has 12,853/15,386 fold-1 and 28,239/17,237 fold-2 TRAIN/VALIDATION
memberships. Boundary-crossing labels are `EXCLUDED`, not silently reassigned.

Disk handling: the first attempt to materialize all one million feature rows
stopped safely because E: had only 6 MB free. With owner-approved cleanup, only
three reproducible derived Exness artifacts (features, path labels, model-ready)
were removed, freeing about 1.1 GB. The raw Exness M1 archive was preserved.
The compact protocol-specific builder then succeeded and leaves about 1.1 GB
free. Exness-derived artifacts can be rebuilt from raw data if that work resumes.

The first generation-two price-only walk-forward lifecycle baseline is now
implemented, trained, and inspected. Artifact:
`data/models/xauusd/generation2_lifecycle_logistic/`
`icmarkets-xauusd-generation2-lifecycle-logistic-01`.

It uses fixed logistic settings (`l2=0.001`, confidence `0.55`) rather than
searching the validation periods. Fold 1 fits April and evaluates May. Fold 2
fits April--May and evaluates June--2 July. Feature normalization and model
weights are fit on TRAIN only. HOLDOUT remained unopened and orders remained
disabled.

Validation incremental utility versus `ALWAYS_CLOSE=0` ticks per eligible row:

- fold 1 / May: 5m `-1.0148`, 15m `-1.9821`, 60m `+2.3246`;
- fold 2 / June--2 July: 5m `+0.0479`, 15m `+4.8542`, 60m `+12.0099`.

This is a real improvement over the earlier uniformly rejected lifecycle
evidence: the tick-accurate 60-minute model was positive in both chronological
folds. It is not promotion-ready. Five and fifteen minutes failed the earlier
fold, and 60-minute side stability reversed: May LONG was `+19.6188` while
SHORT was `-14.9128`; June--July LONG was `-3.6522` while SHORT was `+26.1359`.
The report therefore records `PROMOTION_NOT_ALLOWED`. Accuracy ranged roughly
51--60%, but utility, chronology, and group stability—not accuracy alone—are
the gates. Overlapping lifecycle states are research comparisons, not portfolio
P&L.

Important code responsibilities:

- `run_generation2_lifecycle_baseline()` verifies source hashes/safety flags,
  loads referenced features and labels, trains all six fold/horizon models, and
  builds the research report;
- `_load_matrices()` obeys the stored fold role for each horizon and never
  silently moves boundary-crossing rows;
- `_lifecycle_vector()` combines entry/state M1 context with only position
  information known at the decision time;
- `write_generation2_lifecycle_artifact()` atomically saves models,
  TRAIN-only preprocessing, request, report, and hashes.

The paired generation-two point-in-time macro ablation is now implemented,
trained, and inspected. Artifact:
`data/models/xauusd/generation2_lifecycle_macro_logistic/`
`icmarkets-xauusd-generation2-lifecycle-macro-logistic-01`.

It added 18 FRED features for the broad dollar index, 2-year yield, 10-year
yield, and 10-year real yield, plus derived yield spreads. All 12,284 unique
lifecycle checkpoints received a complete vector selected by `available_at`;
no row was dropped. Mean source age was about 0.96 days for yields and 2.86
days for the dollar index. The macro run used the exact price-only dataset,
folds, algorithm, L2 value, threshold, epochs, learning rate, and batch size.

Paired macro utility versus price-only utility, in ticks per eligible row:

- fold 1 / May: 5m `-0.1172` vs `-1.0148`; 15m `-8.7579` vs `-1.9821`;
  60m `+3.4720` vs `+2.3246`;
- fold 2 / June--2 July: 5m `-0.1438` vs `+0.0479`; 15m `+4.7226` vs
  `+4.8542`; 60m `+14.6740` vs `+12.0099`.

The macro model failed the full paired gate because it did not improve every
horizon and remained negative at short horizons. It is
`PROMOTION_NOT_ALLOWED`. The useful result is narrower: 60-minute aggregate
utility improved in both folds, and both LONG and SHORT groups became positive
in both folds. May 60m LONG/SHORT were `+4.4061/+2.5410`; later they were
`+9.8167/+19.0549`. However, the later monthly result is uneven: June was only
`+2.8383`, while the partial 1--2 July sample was `+130.0114`. That tiny July
segment can distort the combined result.

Important code responsibilities:

- `_load_macro_features()` builds a macro vector at each lifecycle timestamp
  using only observations/revisions available then and refuses incomplete
  coverage rather than changing the paired sample;
- `_paired_price_only_comparison()` verifies identical datasets/settings and
  reports macro-minus-price deltas plus LONG/SHORT stability;
- `generation2_macro_lifecycle_baseline.main()` exposes the paired command and
  prints its direct fold/horizon comparison;
- `write_generation2_lifecycle_artifact()` now supports distinct verified
  price-only and price-plus-macro artifact types.

The frozen 60-minute position/day robustness audit is now implemented and
inspected. Artifact:
`data/research/xauusd/generation2_lifecycle_robustness/`
`icmarkets-xauusd-generation2-lifecycle-60m-robustness-01`.

The audit did not retrain or tune. It loaded the saved price and macro weights,
selected the first chronological validation state for each hypothetical
position, refused to replace censored/unusable first states with later states,
and scored 2,155 of 2,212 positions across 45 development trading days. Fifty-
seven first states were censored. This removes repeated counting of many
five-minute states from the same position.

The result rejects the surviving 60-minute lifecycle candidate:

- price-only: `-1.6543` ticks per position; without partial July `-2.8301`;
- price-plus-macro: `-5.3244`; without partial July `-5.9733`;
- macro minus price-only: `-3.6701` ticks per position;
- positive-day fraction: 13.33% price-only and 31.11% macro.

Macro monthly means were May `-1.2177`, June `-10.5923`, and partial July
`+8.7474`. July had only 95 positions and did not rescue the May--June result.
Macro LONG/SHORT means were both negative (`-3.2516/-7.4262`), as were both
stop groups. Removing the macro model's best day worsened its mean to
`-8.2143`. Concentration itself was not the only failure: the mean, no-July
mean, paired improvement, and positive-day gate all failed. Final status is
`ROBUSTNESS_GATE_FAILED`.

Important interpretation: the earlier positive row-level 60-minute utility
was produced by repeatedly evaluating later states inside the same positions.
It does not survive a single early HOLD/CLOSE decision per position. This
candidate is rejected and must not enter prospective HOLDOUT, shadow, demo, or
live stages.

Important code responsibilities:

- `run_generation2_lifecycle_robustness()` verifies frozen artifacts, rebuilds
  their exact vectors, scores positions, and writes the immutable audit;
- `_load_frozen_artifact()` verifies model/report/request hashes and restores
  saved weights plus TRAIN-only preprocessing;
- `_first_position_records()` enforces one first-state decision per position;
- `_summarize()` reports month/day/side/stop results, no-July sensitivity,
  best-day removal, and absolute contribution concentration;
- `_interpret()` applies the predeclared robustness checks without retraining.

The first generation-two tick-accurate entry screening baseline is implemented,
trained, and inspected. Artifact:
`data/models/xauusd/generation2_entry_logistic/`
`icmarkets-xauusd-generation2-entry-logistic-01`.

It trains separate fixed logistic models for both barrier candidates in both
chronological folds. Inputs are past-only M1 features. Targets are LONG, SHORT,
or NO_TRADE, determined from actual tick-side net results. The rejected
lifecycle models are not inputs. Fixed settings are L2 `0.001`, trade
probability `0.55`, and eight epochs; validation was not searched.

Validation utility in ticks per candidate checkpoint:

- fold 1 / May, 60m candidate: `-1.4920`, 1.26% coverage;
- fold 1 / May, 240m candidate: `-2.4312`, 1.89% coverage;
- fold 2 / June--2 July, 60m candidate: `+0.4239`, 1.83% coverage;
- fold 2 / June--2 July, 240m candidate: `-0.0804`, 0.14% coverage.

The result is rejected. The only positive aggregate—the later 60m candidate—
was `+0.8200` in June but `-3.6674` in partial July. Its LONG predictions lost
`-60.4884` ticks per trade while SHORT predictions made `+93.7451`; therefore
it is side-unstable. The May 240m period also had an always-SHORT reference of
`+10.6185` while the model lost `-2.4312`, showing that the linear model failed
even against a simple period-wide action. Final status is
`PROMOTION_NOT_ALLOWED`.

The loader read 27,924 eligible source rows and excluded 185 rows with a
censored side. Candidate rows share checkpoints, so utility remains screening
evidence rather than portfolio P&L. Fixed barrier outcomes are entry proxies;
they do not change the final requirement for dynamic exits and hard protective
stops.

Important code responsibilities:

- `run_generation2_entry_baseline()` verifies the dataset, trains all four
  fold/candidate models, evaluates fixed references, and applies the gate;
- `_load_entry_matrices()` joins barrier rows to quality-OK features and obeys
  each stored fold role;
- `_target_action()` independently verifies the stored best action against
  LONG/SHORT executable utility;
- `train_entry_model()` performs deterministic chronological multinomial
  logistic training;
- `evaluate_entry_model()` reports coverage, utility, classification,
  predicted-side, and month metrics;
- `write_generation2_entry_artifact()` atomically stores models, TRAIN-only
  preprocessing, request, report, and hashes.

The one allowed generation-two nonlinear entry comparison is implemented,
trained, and inspected. Artifact:
`data/models/xauusd/generation2_entry_boosted/`
`icmarkets-xauusd-generation2-entry-boosted-01`.

It uses scikit-learn histogram gradient boosting with one fixed configuration:
15 leaves, learning rate `0.05`, 100 iterations, minimum 200 samples per leaf,
L2 `1.0`, no early stopping, random seed zero, and the same `0.55` trade
threshold as logistic. There was no tree or threshold search. Every result is
paired to the saved logistic artifact on identical fold/candidate rows.

Validation utility in ticks per candidate checkpoint, tree versus logistic:

- fold 1 / May, 60m: `+0.8231` vs `-1.4920`;
- fold 1 / May, 240m: `-0.8038` vs `-2.4312`;
- fold 2 / June--2 July, 60m: `+0.3393` vs `+0.4239`;
- fold 2 / June--2 July, 240m: `+0.0362` vs `-0.0804`.

The tree improved logistic in three of four comparisons and made three
aggregates positive, but it failed every complete promotion condition. May
240m remained negative and far below always-SHORT `+10.6185`. The later 60m
candidate was worse than logistic and reversed from June `+0.6485` to partial
July `-2.8546`. Later LONG predictions were negative for both candidates. The
later 240m model made only 18 trades and made none in partial July, so its tiny
`+0.0362` aggregate is not stable evidence. Final status is
`PROMOTION_NOT_ALLOWED`.

This closes price-only entry-model escalation for the inspected generation-two
development period. Do not add macro, tune another tree, or search thresholds
to rescue it. Fixed-barrier entry labels remain useful research proxies but no
entry or lifecycle candidate is eligible for prospective HOLDOUT evaluation.

Important code responsibilities:

- `run_generation2_entry_boosted()` verifies the dataset/logistic pairing,
  trains exactly four fixed trees, and applies the strict paired gate;
- `EntryBoostedConfig` freezes the one allowed tree complexity;
- `evaluate_entry_probabilities()` applies identical utility/classification
  metrics to logistic and tree probabilities;
- `_load_logistic_reference()` verifies hashes, dataset, candidates, threshold,
  and HOLDOUT safety before comparison;
- `write_generation2_entry_boosted_artifact()` atomically persists trusted
  local joblib models, reports, requests, and hashes.

The generation-two prospective HOLDOUT tick collector and operational monitor
are now implemented. `prospective_tick_collection.py` binds one appendable
daily dataset to the locked protocol and existing timestamp audit. It accepts
only ICMarkets Standard XAUUSD demo settings, dates on/after 6 July, and UTC
days that are already complete. Each weekday is stored as an immutable gzip
chunk using the existing hash-verified tick storage. Repeated dates verify both
manifest/data hashes and skip rather than overwrite.

The status command verifies every saved chunk and exposes only tick count,
chronology state, duplicates, maximum quote gap, spread percentiles, quality-
approved trading-day count, blocked-day count, and calendar-day count. It also
reports whether the protocol's minimum 20 trading days and 28 calendar days
have accumulated. Reaching that collection minimum does not authorize outcome
opening because no candidate is currently eligible.

Safety invariants are explicit in code and reports: outcome labels created
false, models scored false, strategy metrics exposed false, HOLDOUT outcomes
opened false, and orders enabled false. No account number or credentials are
stored. The collector has no order method.

Automated fake-MT5 tests collected 6 and 7 July as separate appendable chunks,
verified two quality-OK days, proved reruns skip both chunks without requesting
ticks again, and rejected pre-HOLDOUT and unfinished dates. The real status-only
command was also run on 4 July and correctly returned:

```text
quality_ok_days=0 blocked_days=0 calendar_days=0 minimum_gate=False
outcomes_opened=False labels=False models_scored=False orders=False
```

Important functions:

- `collect_prospective_ticks()` validates protocol/settings/dates, appends daily
  raw tick chunks, and never creates labels or predictions;
- `build_prospective_tick_status()` hash-verifies all chunks and builds the
  operational-only progress report;
- `_validate_dates()` rejects pre-HOLDOUT and unfinished UTC days;
- `_quality_state()` blocks out-of-order or outside-day timestamps while
  treating duplicates/spreads/gaps as visible measurements;
- `_validate_collection_request()` verifies the appendable root request hash,
  protocol hash, and all outcome/order safety flags.

Next action is operational, not another model implementation. Keep ICMarkets
Standard demo selected. After the full 6 July UTC day ends—7 July 2026 after
06:00 Asia/Dhaka—collect 6 July with the documented command. Thereafter append
completed days or backfill completed ranges and inspect only `status`. Do not
train another entry/lifecycle model, generate prospective labels, or inspect
performance while this outcome-sealed evidence accumulates.

## Documentation roles

- `trading_system_blueprint.tex`: authoritative specification.
- `current_project_handoff.md`: current state and continuation instructions.
- `xauusd_research_plan.md`: research rationale and phased plan.
- `project_commands.md`: exact PowerShell commands and expected output.
- `project_file_map.md`: detailed file/function responsibilities.
- `codex_setup.md`: local Codex/environment setup.

Update this handoff after each meaningful implementation or verified artifact.

## Copy-paste prompt for a new chat or AI

```text
We are continuing an existing Windows/VS Code Python MT5 trading-system project.
Before answering or editing anything, read these files in order:
1. AGENTS.md
2. docs/trading_system_blueprint.tex
3. docs/current_project_handoff.md
4. docs/xauusd_research_plan.md
5. docs/project_commands.md
6. docs/project_file_map.md

Treat those files as the memory of the previous conversation. The blueprint is
authoritative. Preserve all existing working-tree and owner changes; inspect
git status before editing and never reset/discard them. The environment uses
Windows PowerShell, `venv`, `.\venv\Scripts\Activate.ps1`, and editable install.

Current scope is XAUUSD with ICMarkets Demo as the primary read-only research
source. Do not connect credentials, place orders, add order_send, enable demo or
live execution, add paid APIs, add BTCUSD/ETHUSD, build FastAPI/dashboard, or
train deep learning/RL. Keep HOLDOUT unopened.

First summarize the current status back to me. Then continue only with the
`Exact next implementation` in docs/current_project_handoff.md. For every code
change, add useful comments around non-obvious logic, add/update tests, update
the handoff, command reference, file map, and research plan where relevant, and
explain in plain English which files and functions do what. Do not claim a
model or artifact succeeded unless its real output was inspected.
```

<!-- management-unsent-20261030-start -->
## October 30: SL/TP known-unsent timing repair (not deployed by this task)

Implemented pre-send timing proof in native_broker/management_execution;
management_retry accepts proven-unsent retries with ownership/supersession checks;
provisional details preserve both allocation outcomes and aliases. Stale quotes
retry at most three preparations within the original deadline. Expired channel
updates are not revived. True send uncertainty and proof-write failures still
block execution. Automatic TP1 runner protection can retry a known-unsent check
on a later monitor. No risk/settings/approval changes; no real orders; no
stop/resume/restart or production ledger mutation.

184 distinct tests pass:182 affected regressions plus final21 focused tests
(19 overlap,2 additional SELL streams). Real controller/supervisor with fake
Telegram/MT5 boundaries; BUY/SELL OPEN/details/EXTRA/close/SL/TP, both allocations,
partial success, expired preflight/persistence, stale retries, lost acknowledgement,
proof-write failure and later signals covered. Initial sandbox temp-directory
failure and allocation-order assertion corrections are documented. Evidence:
data/p2/reports/management_unsent_20261030/verified.json and logs (local only).
Guide:docs/p2_management_unsent_recovery.md; start guide updated.

Final read-only status reported STOPPED with saved P2_MANAGEMENT_EXPIRED,
last heartbeat2026-10-30T12:57:25.767532+00:00 (18:57:25Dhaka). This task did
not stop it. Same session/settings digest as initial investigation; no fresh
MT5 inventory claim. Old ATTEMPTED has no new no-send proof: inspect/reconcile
only with authorization; do not automatically clear it or restart. Phase2.3c/f
repair;2.1–2.2 acceptance and separate interpretation cases remain. ML otherchat.
<!-- management-unsent-20261030-end -->

Accounts flow: card directory, Add account dialog with Demo/Real modes, MT5-specific labels and step-based broker connection. Inline verification distinguishes timeout, failure, verified and blocked, including the exact cooldown time. Browser tests use synthetic credentials/probes. See docs/product_panel_layouts.md.

The MT5 connection screen now puts the last failure, retry eligibility and primary action together, with broker identity alongside on desktop and below on smaller screens. Ten focused tests passed using synthetic broker responses, including a saved terminal-connection failure at 1920, 1440, 768 and 390 pixels. No broker call or controller action was performed.

The MT5 account summary shows the registered server, masked login and a password-presence indicator independent of the last verification result. A retry uses the existing protected credentials. Only an explicit replacement asks for the full matching login and new password. Status reads do not fetch or decrypt the protected secret. The 31 focused browser and enrollment checks passed using synthetic credentials.

The owner billing workspace now separates the plan catalogue, customer invoices and quotes, receiving methods, and receipt reviews. The product guides cover navigation and the customer subscription page keeps its original workflow.

Owner demo update (November 6): [verified local results and remaining acceptance](product_demo_console_acceptance.md). Active root-owned accounts now have built-in billing access. Exness and IC Markets passed read-only preparation, recovery was exercised on flat Exness, and the two-account order-enabled run is pending.

Product local handoff (Nov 7) — Both managed demo terminals filled and closed both target allocations. Original registrations are disabled and reconciled flat. See [account acceptance](product_account_self_service.md).

Telegram product, November 7 — [local onboarding, per-account decisions, approval renewal and operational evidence](product_remaining_work.md#november-7-customer-onboarding-and-worker-evidence--current-checklist). Product migrations 0023–0025 and trading 0005 were applied. This work sent zero orders.

Windows MT5 onboarding: the product installation root is now configurable per host. Default and alternate-drive checks passed and a relative folder was rejected. The plan records the single-install, multi-broker acceptance requirement; real execution and generic broker provisioning remain open.

Shared MT5 base, November 7. [Current local, live server and payment/email status](product_remaining_work.md#shared-mt5-base-acceptance--november-7-current). Actual Chromium admin/customer demo onboarding and read-only Algo permission checks passed from one signed-out base. No demo controller restarted and no orders sent.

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


Final November 7 continuation verification: 620 product/browser tests passed,
130 account-worker/controller tests passed, 107 management tests passed, and seven
preflight tests passed. Counts for focused suites overlap these totals. Django
checks passed, no migration drift. Actual isolated broker test evidence is in
`data/product_platform/acceptance/acceptance_demo_20261107_120628_95064a/result.json`.
Both workers recovered independently and customer Disable/Activate preserved the
peer; both stale quotes blocked order acceptance. Original desired-running controls
and final MT5 process counts were zero; both copied settings objects exactly
matched original policies. No orders, risk edits, ML changes or `.env` changes.

## November 7 — shared account execution and automatic credential rollover

User-authorized implementation now uses the same product execution pipeline for Demo and Real accounts, with exact broker-reported mode checks. Automatic scoped worker keys rotate through authenticated lease responses without restarting the worker or changing the risk policy. See [implementation, validation and remaining work](product_shared_execution_20261107.md). The additive worker_gateway.0003 migration was backed up and applied; saved policy/lot/manifests/controller-state hashes were unchanged. No real orders or regular trading restart were performed. ML work remains separate.

Local 8.6c.3c / 8.6e–f code is implemented. Next: market-open demo acceptance/recovery, 8.6g capacity and 8.5e / 2.1–2.2 audit evidence. Live server 8.7–8.8 and Payment + email 8.1/8.3/8.4/8.8b acceptance remain. Existing old processes need an approved lifecycle deployment to load updated code; no hot reload is claimed.


## November 8 — clean-base reset checkpoint

See [clean-base acceptance](product_clean_base_acceptance_20261108.md). Removed obsolete unused Exness/IC Markets template records only after exact policy comparison; rebuilt the shared executable from the retained MT5 Base. Zero product accounts/slots/runtime controls remain. Risk policy hashes unchanged. 92 isolated account tests and six browser regressions passed. Real owner/customer account creation and activation are still pending owner panel sign-in/MFA; do not claim this checkpoint proves broker activation. No ML/configuration changes or orders.


## November 8 — three-account clean-base panel acceptance (latest)

Owner MFA was completed. Added owner Exness, owner IC Markets and a separately authenticated test customer's Exness through the actual panel. Each has a newly provisioned terminal beneath the approved install root, verified demo identity/permissions, original risk settings/default lots and an activated account worker. Final 16:11 UTC check: three Listening for signals, healthy publisher, zero submission attempts/fills. Customer isolation, global duplicate rejection and one-account trial capacity passed through the browser. The customer trial is a seven-day local fixture; its inactive test package was never offered publicly and email was fixture-verified, not delivery-tested. Test credentials/MFA are DPAPI-encrypted locally, not committed.

Fixed startup config lifetime/update-handover handling, dated journal selection (metaeditor.log previously hid startup), controlled cold-start authentication and sanitized failure codes. Fixed a heartbeat read-clock race in account-card status. Final suites: 11 native startup/mode, 63 product, 4 status/browser tests passed. No environment/risk/ML changes.

The development web-server session restart also terminated its child execution tree. Owner Exness auto-recovered; IC Markets/customer Exness needed explicit scoped terminal recovery/reactivation, then all three returned to listening. This is an unresolved 8.6f whole-tree cold-recovery/host-lifetime gap, not a successful unattended recovery test. Next implementation is that gap; then fresh-market 8.6c.3c/8.8c sequence acceptance. Historical attribution, capacity and trading-day audits remain. Live server and Payment + email remain separate. Full evidence and commands: [clean-base acceptance](product_clean_base_acceptance_20261108.md). Use 127.0.0.1:8000; localhost:8000 also reached another local project. The panel is left at owner sign-in after signing out the test customer. Accounts remain activated.


## November 8 — Phase 8.6f independent process recovery

Implemented scheduler-owned execution hosting, protected cold-terminal restoration before read-only reconciliation, fresh-observer gating, host heartbeats during broker checks, bounded pre-heartbeat failure recovery, sanitized child failure codes, and retry-budget reset after sustained verified health. Web lifetime no longer owns trading workers. Actual tests covered owner Exness, owner IC Markets and customer Exness. See [recovery results and limits](product_recovery_20261108.md) for final fault-test outcomes and regression counts. This supersedes the earlier November 8 host-lifetime/cold-recovery blocker. Risk policy hashes and account lot settings are unchanged; ML and environment settings were not edited.

Local PC: this 8.6f process-recovery work is complete; fresh-market 8.6c.3c/8.8c sequences and open-exposure recovery, 8.5e attribution, 8.6g capacity and 2.1–2.2 operational audit remain. Live server: 8.7–8.8 deployment, reboot/logoff and production recovery remain. Payment + email: Whop/crypto production settlement and domain/email acceptance remain. Normal control stays in the panel. Do not run the legacy single-account controller alongside product workers.

2026-11-19 — Local 8.4f now enforces Exness-only registration and binds referred real MT5 logins to customer profiles. See the verification report for results and rollout scope. [Phase 8.4f runbook](product_exness_partner_verification.md)

2026-11-19 — 8.4f / 8.7 owner-only Help & readiness → Check Exness connection passed from this PC. 20 tests passed including two browser flows. 8.6e–f / 8.8c: compared the saved detail and native action records for 21147 against entry 21146. Both real updates confirmed. On demo TP1 confirmed at 18:40:02.093924 UTC; TP2 expired before a native send record, deadline 18:40:02.881572 UTC. No stale-quote rejection recorded in that batch. Later demo details 21169, 21319, 21322 and 21331 also recorded expired/stale per-target updates, and real 21322 recorded the aggregate margin limit. 11 fake-MT5 unsent-management regressions passed. These results do not establish which processing stage consumed the available time. Next local acceptance is measuring receipt-to-amendment latency on fresh activity. No worker reload, trade, risk or ML change. [Verification runbook](product_exness_partner_verification.md) The offline audit now exposes preparation latency and remaining time at confirmation per allocation; 15 audit tests passed. Applied read-only to 21147: real receipt-to-prepared 3311.394 ms and confirmations with 4275.119 / 3123.890 ms left; demo receipt-to-prepared 4200.109 ms and TP1 confirmation with 787.648 ms left. TP2 has no matching native action.

2026-11-19 — Local 8.6g / 8.8c measured 20 saved amendment batches and added per-stage worker diagnostics. Next collect timings after the next normal worker load and compare confirmations and expiries. [Amendment timing runbook](product_amendment_latency.md)

2026-11-21 — Local PC 8.2 / 8.3: account cards and details have labelled Lot rules, Signal history and Delete account buttons. Owner trial-expiry cards open the customer-specific extension form. Its confirmation gives the new deadline. Operations exposes Reload trading services in the header.
Validation passed on isolated PostgreSQL: 14 distinct Chromium journeys and 10 account-access tests. The card and trial-extension controls were checked at 1440, 768 and 390 px. The live web server served the new stylesheet. No production account operation was submitted.

2026-11-21 — Local PC · 8.2 / 8.3. Customers → Grant an extension now opens a customer-specific animated dialog. Saving uses the audited direct extension API, updates only the selected row, and preserves directory filters and position. Validation and concurrent-change errors stay in the dialog.

2026-11-21 - Local PC 8.2 / 8.3. The owner package catalogue now has dedicated trial/settings, monthly and profit-sharing buttons. Activate, Deactivate and Delete use confirmed, audited operations. Deactivation closes new signup while preserving subscriptions and invoicing. Delete rejects packages with customer records or unresolved historical use. Browser checks covered desktop, tablet and phone using an isolated database. No operational packages were modified.

2026-11-21 - Local PC 8.2 / 8.3: Plans & payments has separate owner destinations for the free trial, monthly plans/grace, and profit sharing. The trial switch is keyboard accessible, and each policy form saves only its own fields. Old settings bookmarks lead to the corresponding screen. Customer-wide upgrade navigation, capped monthly tiers and Contact sales remain on the billing checklist.

2026-11-21 - Local PC 8.2 - The Plans catalogue uses shared native table columns on desktop and labelled package cards in narrower workspaces. The populated-catalogue regression measures alignment, action positions, row height and overflow with active, inactive and profit-sharing fixtures.

2026-11-21 - Plan editor layout: centered the trial, monthly and profit-sharing headers, cards and save feedback within the panel workspace. Three isolated Chromium tests passed, including margin checks at 1440, 768 and 390 pixels.

2026-11-21 - Local PC 8.2/8.3/8.4f: implemented paid real-account onboarding, durable Exness duplicate-profile debt checks, fixed monthly tiers, customer upgrade cards and the owner sales inbox. Applied billing.0017 and trading.0010 after a local product backup. Separate protected terminal probes confirmed demo and real login and rejected a demo submitted as real. All sent zero orders. The designated empty real login is absent from the partner report. The signed report confirmed another pair maps to one UUID. The full debt scenario uses isolated invoices and synthetic profiles. See docs/product_billing_profit_sharing_plan.md.

2026-11-21 - Local PC 8.4f follow-up: both supplied real logins match the same full Exness client UUID. Two temporary customer registrations stopped before the claim because both MT5 accounts reported trade_allowed=False. Actual duplicate-debt panel acceptance awaits broker permission; see product_billing_profit_sharing_plan.md.

2026-11-21 - Local 8.4f / 8.3 passed. Read-only MT5 login now verifies Exness identity independently of broker trading permission. Both real logins registered through separate customer sessions against the signed partner report. The first activation rechecked and reported broker trading disabled, the duplicate activation required account recovery, and further demo and real additions were blocked. Original USD 150 unpaid, second USD 110 paid, both isolated fixtures. Zero orders. 68 enrollment/configuration/partner/browser tests, 24 runtime/access tests and the MT5 mode regression passed.

2026-11-22 - 8.4f / 8.3: confirmed on two referred real MT5 accounts that Add account rejects the first conflicting registration on submission, releases the account and slot, and preserves the cross-profile debt restriction. The original USD 150 invoice remained due and the other USD 110 receipt paid in isolated PostgreSQL. Existing account activation was blocked independently. Zero orders.

2026-11-22 - 8.4f visual acceptance: Chromium submitted the conflicting Add account form against an isolated invoice at 1440, 768 and 390 px. Fixed a clipped mobile alert. All three widths show the complete inline warning, preserve the page, clear the password and leave the customer account count unchanged. Two browser journeys passed; broker responses in these visual checks were fixtures.

November 22 - Signup, package cards, paid account allocation and customer selection are documented in [packages](packages.md) and [remaining work](product_remaining_work.md). Billing migration 0018 creates an empty selection table. Existing accounts acquire selections at a qualifying settlement or package change. No fleet-wide backfill is performed.

November 22, phases 8.3 / 8.6 / 8.8c. Corrected paid activation on the Windows task's actual scheduled entry point for idle and running hosts. Customer cards distinguish broker trading permission from a verified login and a pending start. Separate real Exness checks confirmed two verified customer registrations, settled test receipts and retained retries when MT5 denied trading permission. No running worker was observed for these test accounts. The operating host needs its next normal service load. See [package status](packages.md) and [repeatable checks](product_platform_commands.md).

November 22, phases 8.4f / 8.7 / 8.8. The [local security review](local_security_review_20261122.md) records overly broad Windows permissions on application secrets, code and managed MT5 terminals, a flagged dependency, and the legacy customer partner-verification exception. Restrict and verify Windows permissions before shared hosting. External penetration testing, production ingress and merchant acceptance remain open.

November 22, phases 8.4f and 8.7. The product web environment uses cryptography 50.0.2. Legacy customer real Exness accounts now require a verified partner status for activation and new-entry grants. Other protective authorizations keep their existing checks. See the [remediation and verification evidence](local_security_review_20261122.md#remediation-of-the-dependency-and-exness-findings).

2026-11-23 · 8.4 / 8.6e–f / 8.8c. Delete account now persists a cleanup job before closing the dedicated MT5 process. A failed cleanup holds the slot and resumes on the assigned Windows host. Local migration operations.0027 applied. See [owner steps and disposable Windows acceptance](product_account_self_service.md#terminal-cleanup-and-retry).

November 23, 8.4f / 8.8c. The partner-listed customer test login reached Exness and was rejected on the dedicated and fresh real terminals. Customer connection feedback now persists through reload and refresh. The 58 isolated enrollment and browser tests passed. Payment-to-listening acceptance awaits valid broker credentials. See [MT5 login verification feedback](product_account_self_service.md#mt5-login-verification-feedback).

November 23, local 8.4f. Customer real-account registration checks the Exness partner report automatically after MT5 login succeeds. Updated registration, cards, connection and control screens distinguish missing referral, provider failure, login rejection and duplicate identity. The managed host retries eligible delayed matches even when there are no active trading accounts. See [automatic partner checks and customer steps](product_account_self_service.md#automatic-exness-partner-verification-customer-real-accounts-phase-84f). Isolated suite: 100 tests passed, including mobile registration and phone/tablet/desktop status transitions. The customer test terminal still reports a rejected MT5 login.

November 23, local 8.2 / 8.4f. The customer connection screen places the MT5 result and credential form first, groups the masked account details with automatic partner status and separates trading controls. Reopened the isolated customer page and reviewed its 390, 768 and 1440 pixel layouts. Read-only display check.

November 23, local 8.2 / 8.4f. Reset the isolated paid-customer signup fixture through the scoped deletion service, confirmed zero customer profiles and trading accounts, and verified that its dedicated terminal folder was removed. The main database was inspected only. The owner customer directory and scoped trading-account layout now distinguish the two views. Two Chromium workflows passed, including desktop/tablet/phone captures, customer isolation, links to reports and trial extension.

November 23, 2026 (local 8.1). Django listens on 127.0.0.1:8000. On this Windows host localhost also resolved to a different service on IPv6, which returned 404 for email links. Verification and password-reset emails now use Django's named routes and the configured public URL. The local configuration and launch guide use the IPv4 address. A replacement verification email was accepted for the pending signup.

November 23, 8.2 / 8.4f. Add account now displays the single supported broker as read-only and submits its catalogue ID. Upgrade navigation is below the connection form. A rejected MT5 password can be corrected inline using the original registration. Sixteen isolated catalogue and Chromium tests passed, including responsive registration, partner checks, duplicate debt and retry. No broker calls or trades were made in this test.

November 23, 8.2 / 8.4f. Add account checks explicitly typed Exness MT5 server names against Demo/Real in the form and API before creating a draft. MT5 still verifies its actual mode. A legacy unverified mismatch now shows Correct account type on its card and a guarded in-place correction on its connection screen. The same slot and protected credentials are retained. Partner checks still apply. Chromium tested both directions at three widths and a customer correcting an existing draft; 34 tests passed overall and one opt-in Windows MT5 terminal cleanup test was skipped. No trading orders or activations.

November 23, 8.4f local customer registration. A definitive MT5 login rejection or reported mode mismatch on a newly submitted registration releases its card, worker, identity claim and reserved slot through the guarded deletion service. A corrected retry works in the modal. Pending or transient verification is distinct from a confirmed rejection. Customer trial reset verified with zero trading accounts and no pending terminal cleanup on the current profile. One separate stopped legacy demo remains: expired configuration and two read-only connection failures prevented fresh position/order evidence for retirement. 23 isolated tests passed; the opt-in Windows terminal cleanup test was skipped.

November 23, local 8.2 / 8.4f. Registration feedback now explains that MT5 rejected a submitted sign-in and that the form cleared the password after the attempt. All 14 selected isolated probe/browser tests passed, including exact dummy password handling (spaces and punctuation) and separate handling of an unsubmitted saved-session failure. No external broker authentication or trade was attempted in this check.
