November 17 — Supersedes the PC-restart instruction: owner panel now provides Operations → Reload trading services with scoped Windows task/Python-tree checks, confirmation and inline feedback. Account recovery is a prominent red alert; progress/listening have distinct states. 25 isolated tests and the harmless Windows task reload/preservation test passed. No operational trading reload, orders, risk or ML changes; owner executes next. [Panel steps and results](product_panel_service_reload_20261117.md). No new environment variables.

New host_reload.py and product_host_reload.ps1 provide scoped owner service reload; host_reload.js supplies confirmation/progress; verify_host_reload_windows.py/.ps1 test a dummy Windows task. account_controls.html/account_setup.js/account_workspace.css render prominent account alerts. Unit and browser tests cover both flows.

November 17 — Recovery warnings now explain stopped trading, the Resume trading action and conditional success. Resume acknowledgement survives the immediate status poll. 15 isolated tests passed, plus the expanded progress/failure browser regression. No trading reload/resume, orders, risk or ML changes. Owner steps and tests: [recovery UI repair](product_recovery_message_ui_20261117.md). No new environment variables.

Changed: operations/account_messages.py and account_activity.py provide recovery copy/actions; portal/static/portal/account_setup.js preserves resume feedback; matching unit/browser tests cover state transitions and responsive roles.

## November 16 — zero-margin and recovery repair (existing 8.6c / 8.6e–f / 8.8c)

- `src/trading_app/p2/demo/account_funds.py`: finite positive equity / nonnegative free-margin gates for new entries; signed observations remain available for monitoring/reconciliation.
- `native_groups.py`, `group_reservations.py`: accept verified zero required margin, retain stop-risk reservation and all identity/funding checks.
- `native_checks.py`, `native_broker.py`, `engine.py`, `equity_sizing.py`: observe signed account funds and reject unfunded new entries explicitly.
- `web/operations/account_supervisor.py`: paced retry after read-only timeouts and temporary postchecks; bounded recovery diagnostics without secrets.
- `web/portal/activity_copy.py`: readable funding rejection reasons.
- `tests/test_p2_zero_margin_recovery.py`, `web/operations/test_account_supervisor.py`, `web/portal/test_activity_copy.py`: injected demo/live orders, recovery/peer isolation and presentation checks.
- [Repair report and commands](product_zero_margin_recovery_20261116.md): evidence, limitations and no-real-order testing.

## November 16 — billing navigation/access files

- `web/billing/presentation.py`: read-only subscription notice, currency-separated outstanding totals and invoice states; confirmed manual/provider aggregates avoid multiplied joins.
- `web/billing/portal.py`, `templates/billing/{summary,notice,invoice,customer,day}.html`, `static/billing/billing.css`: role-scoped bill pages, customer notices, responsive payment navigation and server filters.
- `web/billing/commercial.py::request_renewal_invoice` and `management/commands/product_billing.py`: idempotent missing monthly bill fallback shared by screen/owner CLI.
- `web/portal/navigation.py`, header/sidebar templates, panel styles and URL: persistent customer Pay now and Subscription navigation.
- `web/operations/account_access_status.py`: role-appropriate direct invoice links on overdue account cards.
- `web/billing/test_billing_navigation.py`, `test_customer_access_cycle.py`, commercial/crypto browser tests: privacy, receipt accounting, renewal fallback, customer-wide authorization and payment restoration.
- `docs/product_billing_access_plan_20261116.md`, `docs/product_billing_access_completion_20261116.md`: bounded plan and final evidence; responsive screenshots stay in ignored `data/product_platform/browser/billing-access-20261116/`.

## November 16 — account expiry and payment notices (existing 8.2b–c / 8.4f / 8.6e–f / 8.8c)

Account cards now distinguish expired app permission, expired trial/subscription, overdue payment, payment review and inactive customer access, with readable UTC deadlines and role-appropriate actions. Explicit **Renew permission & resume** preserves the exact approved risk policy and queues reconciliation; it cannot renew revoked permission or bypass billing. Existing automatic-renewal opt-ins remain unchanged (both saved broker presets currently have renewal off). No operational account activation, orders, payment mutation, worker restart, risk or ML changes.

128 final combined isolated tests passed (earlier focused follow-ups overlap), including Chromium owner/customer Demo/Real at desktop/tablet/mobile sizes and inline recovery-error feedback. [Implementation, verification, UI steps, commands and remaining categories](product_account_expiry_ui_20261116.md). Actual demo permission recovery/trial restoration remain explicit operator actions, not claimed complete by UI tests. No migration or new environment variables.

Files: `web/operations/account_access_status.py` translates authoritative billing/approval state; `account_activity.py` combines it with worker observations; `approval_renewal.py`/`runtime_controls.py` handle explicit same-policy renewal. Portal views, account controls/cards, account setup JS and workspace CSS render/poll notices. `test_account_access_status.py` covers access states/isolation; existing configuration/browser tests cover renewal and responsive navigation.

## November 15 - crypto provider portability (existing 8.4b-d/g, 8.8a,c)

NOWPayments remains selected; Cryptomus is a future candidate awaiting confirmation; Whop is deferred. Shared crypto checkout/settlement now uses provider adapters. Existing checkouts retain their provider/environment, external IDs are scoped by both, old receipts keep working after new-checkout routing changes, and cross-provider callbacks are rejected. Only NOWPayments is implemented. Optional new `WEB_CRYPTO_PROVIDER=nowpayments` is documented in `web/.env.example`; no actual `.env` change required.

Full isolated billing suite: 135 passed; final 7 focused provider/backfill tests passed (overlap). Django checks clean. Billing migration 0016 applied after a 104-table database backup. Trading processes, risk settings and ML unchanged; no external payment was sent. [Implementation, tests, commands and remaining categories](product_crypto_provider_portability_20261115.md). Local provider-separation code is complete; provider credentials/domain and external acceptance remain. Cryptomus implementation is not claimed complete.

New `web/billing/crypto.py` owns common billing orchestration; `payment_providers.py` defines the adapter contract/registry; `nowpayments.py` implements API/signature translation. Migration 0016 preserves provider/environment references; `test_payment_providers.py` proves isolation and migration backfill.

## November 14 — NOWPayments and local billing completion

Owner priority: **NOWPayments now; Whop/cards deferred**. Existing phases 8.3b–g / 8.4b–d,f,g / 8.5d–e / 8.2b–c / 8.8a,c. Implemented crypto checkout and independently verified callbacks, duplicate/timeout handling, daily billing catch-up, statement corrections, refund evidence, package changes/lifetime rejoining, billing scheduler and email controls, and explicit paid-account activation. Trading processes, risk settings and ML unchanged. See [implementation, screens, commands and configuration](product_nowpayments_billing_20261114.md).

Final isolated regression: **211 tests passed in 116.653 seconds**, including PostgreSQL concurrency and Chromium desktop/tablet/mobile flows. Django checks and migration consistency passed. Billing migrations 0011-0015 were applied after a database backup. The separate windowless Windows task `SignalDesk-Product-Billing` is installed/enabled and verified with LastTaskResult 0; no orders, payment transfers or emails were sent in actual acceptance. External NOWPayments testing is blocked by missing merchant keys and public HTTPS origin; Whop is deferred. This entry supersedes older billing “planning only” or “Whop first” statuses below, not historical test evidence.

New billing modules: `nowpayments.py`/`gateway_models.py`/`crypto_views.py` (receipt adapter and screens); `jobs.py`/`scheduler.py`/`notifications.py` (independent automation); `transitions.py`/`adjustments.py`/`activation.py`/`operations_views.py` (scoped audited workflows); migrations 0011–0015; `product_billing_task.ps1` and windowless `product_billing_hidden.py`; focused service/concurrency/browser tests.

## November 14 — billing extension files

- `web/billing/commercial.py`: audited plan selection, signup fulfillment, policy/package publication, scheduled customer rates, receipts/partial voids/cancellation and evidence-backed day calculation. No broker sends or process control.
- `web/billing/models.py`, migrations `0007`–`0010`: invoice kinds, daily evidence, manual receipt provenance/voids, signup choice and future rate changes. Existing subscription/calendar service is extended, not replaced.
- `web/billing/forms.py`, `portal.py`, `templates/billing/`, `static/billing/`: scoped owner/customer billing screens, inline feedback and responsive tables/forms.
- `web/billing/management/commands/product_billing.py`: owner command equivalents using the same service functions as screens.
- `web/billing/test_commercial.py`, `test_commercial_browser.py`: accounting/access/privacy assertions and real Chromium journeys using synthetic records.
- `web/accounts/identity.py`, portal signup/navigation/templates: selected trial/package fulfillment after email verification.
- `web/operations/entry_access.py`, `runtime_controls.py`: one active trial slot with owner locking; preserve root management recovery when billing expires. Risk formulas/ML untouched.
- `docs/product_billing_core_20261114.md`: verified results, operating steps, limitations and remaining work; `docs/product_billing_profit_sharing_plan.md`: existing phase IDs and explicit component status.

## November 13 — billing requirements approved for planning, not implemented

`docs/product_billing_profit_sharing_plan.md`: confirmed trial/monthly/profit-sharing/manual-payment rules, existing-phase implementation order, UI navigation, reconciliation safeguards and acceptance cases. Planning document only; runtime files unchanged.

## November 13 — activation recovery mode and first-start handling

- `src/trading_app/p2/demo/run_control.py`: shared account-mode recovery and guarded first initialization with manual exposure.
- `tests/test_p2_account_runtime.py`, `tests/test_p2_account_modes.py`: launcher recovery in demo/real modes, manual positions/pending orders, missing history and permissions.
- `web/portal/views.py`, `web/portal/recovery_feedback.py`: human-readable activation failures.
- `web/portal/test_recovery_feedback.py`, `web/portal/test_browser.py`: isolated demo/real error, retry and screen tests.
- `docs/product_real_activation_recovery_20261113.md`: root cause, evidence, commands and remaining scope.

## November 13 — account verification feedback and action visibility

- `web/portal/templates/portal/account_steps.html`, `web/portal/views.py`: distinguish recorded successful verification from unsuccessful retry feedback, including non-JavaScript responses.
- `web/portal/templates/portal/account_controls.html`, `web/portal/static/portal/account_workspace.css`, `web/portal/static/portal/account_setup.js`: keep Resume hidden/disabled before activation and synchronize controls after responses/polling. Account templates carry refreshed asset versions.
- `web/operations/test_enrollment.py`, `web/portal/test_browser.py`: demo/real, customer/owner, preserved cooldown, no activation, responsive and recovery regressions.
- `docs/product_verification_feedback_20261113.md`: results, scope and exact test commands.

## November 12 — conditional-sizing verification

- `web/scripts/check_channel_sizing_evidence.py`: read-only demo evidence check; includes broker balance/equity and sizing previews using the account-specific lot overrides. Never sends orders.
- `docs/product_channel_sizing_check_20261112.md`: automated test results, exact-equity examples, deployed gateway flag verification, recovery evidence and remaining actual-fill limitation.

## Customer verification repair — November 12

- web/accounts/verification.py: verification summaries and serialized owner send/resend; no activation or trading permissions.
- web/accounts/identity.py: verification/reset send evidence without tokens or passwords in audit records.
- web/accounts/backends.py, web_login.py, views.py: explain a pending signup only after the correct password.
- web/accounts/management/commands/product_customer_verification.py: owner command equivalent to status/send controls.
- web/portal/customer_verification.py: owner/MFA/CSRF-protected POST, JSON feedback and non-JavaScript fallback.
- web/portal/templates/portal/customer_verification.html and customers_table.html: customer verification state and action.
- web/portal/static/portal/customer_verification.js and .css: async feedback and responsive customer cards.
- web/accounts/test_verification_controls.py: authorization, delivery failure, status, cooldown and concurrent send checks.
- web/portal/test_customer_verification_browser.py: isolated signup, resend, verification and MFA browser flow.
- docs/product_customer_verification_20261112.md: repair results, limits and UI instructions.

## Conditional channel sizing — November 12

- `src/trading_app/p2/demo/channel_sizing.py`: reviewed size request extraction, account-local open-loss and last-three-closed-position evidence, deterministic multiplier decision. Includes manual exposure, excludes unfinished partial closes; submits no orders.
- `equity_sizing.py`, `engine.py`, `provisional.py`, `context_entry.py`, `native_broker.py`, `account_adapter.py`, `account_runtime.py` in that directory: frozen account-bound sizing across both allocations/retries, account option transport and unchanged native guards. Pair preparation now validates against the actual account's tier overrides too.
- `web/trading/models.py`, migration `0008_tradingaccount_channel_lot_increases.py`, `lot_rules.py`: default-off database field and confirmed/revision-protected settings service.
- `web/operations/runtime_lease.py`: authenticated per-account option. `management/commands/product_account_lots.py`: owner CLI using the same settings service, no orders.
- `web/portal/templates/portal/account_lots.html`, `views.py`, `static/portal/account_lots.js`, `static/portal/page_layouts.css`: checkbox/help, reset behavior, usable full-width sizing editor and mobile/tablet field cards.
- `tests/test_p2_channel_sizing.py`, `tests/test_p2_account_runtime.py`, `web/trading/test_account_lifecycle.py`, `web/operations/test_credential_rollover.py`, `web/portal/test_browser.py`: sizing thresholds/history, full controller sequences, pending fill, fake demo/real adapter, lease isolation, setting confirmation and responsive browser regression.
- `web/scripts/check_channel_sizing_evidence.py`: read-only existing-demo-terminal evidence diagnostic; protected identity verification, no account/worker changes and no sends. Actual eligibility checked on three accounts. Screenshots stay ignored in `data/product_platform/browser/channel-sizing`.

November 12 audit/capacity follow-through — `src/trading_app/p2/signals/evidence_audit.py` distinguishes both exact targets already fully closed before details from an unconfirmed amendment, and renders UTC under its UTC heading. `tests/test_p2_message_evidence_audit.py` validates both-leg proof, wrong/partial/malformed/late evidence rejection and timestamp rendering. [Evidence report](product_audit_capacity_followthrough_20261112.md) records 85 tests, three private report browser checks and the bounded three-terminal measurement. Private files stay under ignored data/product_platform/acceptance; no runtime trading/risk/ML change.

November 12 journal follow-through — `web/operations/terminal_update_recovery.py` reads bounded today/yesterday journal tails and validates chronological evidence without crashing on malformed timestamps. `web/operations/test_terminal_update_recovery.py` covers midnight/stale/invalid/successful-login cases. `tests/test_p2_account_terminal_startup.py` integrates the real reader with mocked cold preparation in demo/live modes and verifies no repeat restart or order call. [Acceptance report](product_midnight_recovery_followthrough_20261112.md); private frozen messages and broker proof stay ignored under data/product_platform/acceptance. No ML or policy edits.

November 12 recovery follow-through — `web/operations/terminal_activation.py` now preserves the outer subprocess timeout as the existing retryable terminal-probe code. `web/operations/test_account_auto_recovery.py` covers the approved wrapper, private-error sanitization and unrelated OS failure. [Full acceptance record](product_automatic_terminal_recovery_20261112.md) distinguishes the new bug fix from the original 8.6e–f recovery tests. Private per-account interruption traces, independent broker-history captures and message audits remain ignored under `data/product_platform/acceptance/`; no risk or ML files changed.

November 12 file map — [Fleet/update-recovery result](product_fleet_update_recovery_20261112.md): `web/operations/terminal_update_recovery.py` recognizes a proved abandoned updater restart and permits one scoped recovery; `trading_terminal_probe.py` applies it under the existing lock/identity checks. `account_supervisor.py` distinguishes retryable setup timeouts; `fleet.py`/`fleet_probe.py` and `web/reporting/mt5_source.py`/`management/commands/product_report_collect.py` bind managed reads to portable mode. `terminal_resources.py` and its portal template disclose sampling limits; `account_messages.py` provides readable new states. Associated queue, recovery, reporting and browser tests cover these changes. Private broker/channel evidence remains ignored under `data/product_platform/acceptance/`.

November 12, 01:05 Dhaka — **8.6c.3c / 8.6e–f / 8.8c: stale later-detail preview fixed, tested and loaded.** [Full results, commands and exact remaining work](product_normal_channel_20261112.md). 122 checks passed, including simulated real-account mode. Actual retained channel evidence: two OPEN groups per account (12 allocations total), six confirmed SL-to-entry updates; one customer margin rejection retained, one IC Markets stale-preview defect repaired. All three workers Listening after sequential reload; six positions/protection, risk/lot rules and native entry-attempt keys unchanged. 8.5e report refresh still leaves 21 older Exness rows/four pairs evidence-limited. 8.6g observation completed 60/60 samples with three terminals; no large-fleet capacity claim. No new .env variables or migrations; ML untouched. **Local left:** 8.8c natural follow-through, 2.1–2.2 historical evidence limits, 8.5e missing proof, 8.6g representative capacity. **Live server:** 8.7c–f / 8.8d–e. **Payment + email:** 8.4d/g / 8.3g after host/domain. Existing phases only; older dated notes below are historical.

November 12 — `web/portal/activity_copy.py` supplies safe display-only labels/guidance; signal/incident/controller-evidence templates retain owner diagnostics separately. `web/operations/trading_terminal_probe.py` identifies held terminal locks; `account_supervisor.py` retries read-only recovery; `terminal_activation.py` validates no-order evidence and retains bounded diagnostic metadata. `portal/test_activity_copy.py`, `operations/test_terminal_activation.py` and extended browser/supervisor/startup tests verify these paths. [Full report](product_activity_recovery_20261112.md).

November 12 — **Account-card recovery (8.2 / 8.6e–f / 8.8c):** `operations/automation.py` authorizes Resume; `runtime_controls.py` records idempotent requests; `account_supervisor.py` waits for old-worker exit and reconciles before replacement; `managed_host.py` advertises support. `portal/account_controls.html`, `account_setup.js` and `views.py` provide same-page customer-safe progress. `product_account_automation` exposes the operator equivalent. Supervisor/runtime/browser regressions verify isolation, recovery and command-page denial. [Detailed results and file purpose](product_account_resume_20261112.md).

November 12 — **Startup recovery and readable account status:** `web/operations/enrollment_probe.py` bounds exact-config update handoff; `account_supervisor.py` requeues only verified transient startup/connection failures; `account_messages.py` and `account_activity.py` provide readable current-state feedback. Account workspace CSS/JS wrap and render the message; account runtime template explains retries. New `test_startup_handoff.py`, `test_account_messages.py`, supervisor and browser regressions verify delays, stops, no duplicate launches and responsive cards. [Report](product_startup_recovery_20261112.md).

November 11 — **Recovery feedback/navigation repair.** `web/portal/recovery_feedback.py` maps service outcomes to readable owner feedback; `static/portal/account_recovery.js` submits recovery in place with progress/errors; `views.py` distinguishes failed recovery from success; account configuration/runtime templates add recovery navigation. `test_recovery_feedback.py` and `test_browser.py` cover authorization, feedback and responsive navigation. [Evidence and handoff](product_recovery_ui_20261111.md).

November 11, 02:56 Dhaka — **Historical audit and loaded management/reporting repairs.** [Findings, actual broker results, tests and remaining evidence limits](product_historical_audit_20261111.md). Reviewed 1,643 legacy messages/2,322 revisions on nine dates plus three-account publisher/delivery evidence. Missing entry proof no longer prevents authorized existing-position management. Actual owner demo test: 4 expected = 4 actual entries, zero duplicates; all closed (Exness +$0.15, IC -$0.10); unfavorable-price SL-to-entry correctly blocked without stopping subsequent closes. All three workers Listening, customer positions/protection preserved, risk/lot rules unchanged. 216 runtime regressions, 8 focused management checks, 11 audit checks, 190 reporting/lifecycle/browser checks and 32 follow-up checks passed (overlapping). 183 test-deal rows identified; 13 verified partial pairs corrected; 21 older unknown-origin rows and four older pairs remain evidence-limited. Fifteen-minute observation: 60/60 samples, three terminals, peak 301 MiB terminal RSS; no large-fleet capacity claim. Migration reporting.0010 applied; no new .env variables; ML untouched. Existing phases 2.1–2.2 / 8.5e / 8.6c,e,f,g / 8.8c; no new phases. Earlier snapshots below are historical.

Historical-audit repair files:
- `src/trading_app/p2/demo/controller.py`, `account_controller.py`, `account_session.py`, `native_broker.py`: separate entry proof from active authorized management; retain account/session guards.
- `management_execution.py`, `workflow_execution.py`, `provisional.py`: apply management authorization to existing-position actions, including later details and runner protection.
- `src/trading_app/p2/signals/evidence_audit.py` / `services/p2_message_evidence_audit.py`: UTC-normalized frozen legacy/product audits with exact account/revision delivery evidence and deletion notes.
- `web/reporting/attribution.py`, `outcomes.py`, `models.py`, `migrations/0010_demo_test_provenance.py`: signed test provenance and explicit unsent-target partial summaries without rewriting broker facts.
- `web/reporting/views.py`, `outcome_views.py`, `web/portal/templates/portal/reports.html`: Demo test origin and Partial outcome filters/exports.
- `web/trading/account_removal.py`: remove the new provenance rows during existing authorized account deletion.
- `tests/test_p2_management_without_entry_proof.py`, `tests/test_p2_message_evidence_audit.py`, `web/reporting/test_outcomes.py`, `test_test_provenance.py`, `web/portal/test_outcomes_browser.py`: authorization, chronology, attribution, report and responsive browser regression tests.
- `web/scripts/demo_pair_acceptance.py`: bounded isolated demo sequence now also withholds test entry proof before TP1/TP2 management.
- `docs/product_historical_audit_20261111.md`: audit findings, actual test results, limitations, commands and unchanged phase mapping.

November 11, 02:11:35 Dhaka — **8.6e–f / 8.8c actual network-outage acceptance verified.** [Results, limitations and commands](product_network_outage_20261111.md). Real per-terminal four-minute Windows Firewall blocks: Exness 242.3 seconds observed offline, original pending tickets retained after automatic recovery, subsequent pair and exact cancellations passed. Independent history across both attempts: 6 expected = 6 actual pending orders, zero duplicates/fills. IC Markets 242.2 seconds observed offline; installed worker recovered automatically without restart commands; read-only follow-up confirmed zero new attempts/deals and unchanged flat exposure. Initial test-monitor failures are documented; persistent IPC observation and stable post-recovery quote checks were repaired. 18 focused tests passed. All three workers Listening; customer positions/protection and process preserved; risk/lot rules and ML unchanged; all temporary firewall rules/tasks removed. No new environment variables or migrations. Historical audit and sustained capacity remain; no new phases.

Network acceptance files:
- `web/scripts/demo_network_block.ps1`: single-program four-minute firewall block, independent timed/startup cleanup and scoped removal.
- `web/scripts/demo_network_outage.py`: persistent read-only connection observer and minimum offline-evidence requirement.
- `web/scripts/demo_network_existing.py`: no-order test of an already-running owner demo worker, stable fresh-quote recovery and independent history check.
- `web/scripts/demo_pair_acceptance.py` / `demo_pending_reply_acceptance.py`: opt-in actual-network scenario with exact pending-ticket and subsequent-signal verification.
- `tests/test_demo_network_outage.py`: disconnect continuity, unchanged exposure and stable recovery predicates.
- `docs/product_network_outage_20261111.md`: actual results, initial failures, final verification, commands and remaining work.

November 11 — `web/scripts/demo_partial_acceptance.py` tests a real demo manual reduction, durable duplicate-request rejection, worker restart preserving remainder, wrong-target closes and a subsequent pair. `demo_pair_acceptance.py` exposes its single-broker opt-in mode. `demo_history_check.py` handles several closing deals without assuming one aggregate close timestamp. `tests/test_demo_manual_reduction.py` and `test_demo_history_check.py` verify remainder integrity and partial-history audit predicates. Results/commands: `docs/product_icmarkets_partial_reduction_20261111.md`. Runtime risk/lot/ML code unchanged.

November 11 — lost pending response recovery (8.6e–f / 8.8c):
- `src/trading_app/p2/demo/lost_pending.py`: uniquely correlates the saved pending contract with current/history orders; never resends.
- `native_broker.py`, `engine.py`: persist pending send proof and reconcile accepted/terminal results; settle fill/expiry/cancellation races without false halts.
- `tests/test_p2_lost_pending.py`, `tests/test_p2_product_lost_pending.py`: native and full product recovery, targeting, restart, demo/real identity regressions.
- `web/scripts/demo_pending_reply_acceptance.py`, `demo_response_fault_worker.py`, `demo_pair_acceptance.py`: isolated opt-in demo reply suppression and exact-ticket restart/consecutive-pair acceptance.
- `web/scripts/demo_history_check.py`, `tests/test_demo_history_check.py`, `tests/test_demo_pending_acceptance.py`: independent broker-history duplicate/fill audit and acceptance validation.
- `docs/product_pending_response_recovery_20261111.md`: results, limitations, operator commands and remaining work.

November 11 recovery continuation:
- `src/trading_app/p2/demo/lost_entry.py`: exact, read-only market-entry correlation after a lost native reply.
- `src/trading_app/p2/demo/native_broker.py`: persists the contract before sending, reconciles lost responses without resend.
- `web/scripts/demo_response_fault_worker.py`: isolated demo-only reply/read loss; never used by normal workers.
- `web/scripts/demo_pair_acceptance.py`: three-minute read-outage and complete lost-reply coverage scenarios.
- `web/scripts/demo_history_check.py`: independent broker-history order/deal count and cost audit.
- `tests/test_p2_lost_entry.py`, `tests/test_p2_product_failure_sequences.py`, `web/operations/test_account_supervisor.py`, `tests/test_demo_history_check.py`: recovery, long-outage and duplicate-proof regression cases.
- `docs/product_lost_response_recovery_20261110.md`: actual results, costs, commands and limits.

Final check November 10, 23:44:31 Dhaka: all three demo workers are Listening for signals with the tested fixes loaded; publisher alive. Broker check at 23:43 showed all accounts flat with zero pending orders. Risk-policy hashes and per-account lot overrides/revisions match the pre-test snapshot. Entry-attempt counts stayed 24 Exness, 16 IC Markets, 32 customer: no duplicate entries. No new environment variables or migrations. ML unchanged.

November 10 partial-reduction repair: `src/trading_app/p2/demo/partial_reduction.py` validates a history-proven remainder and final broker-TP completion. Native evidence, workflow binding, management retries/execution and group reservations consume it without changing the original request. `tests/test_p2_partial_manual.py` exercises the complete demo/simulated-real sequence. `web/scripts/demo_manual_reduction.py` is an explicit demo-only, one-send external partial-close acceptance helper; `tests/test_demo_manual_reduction.py` validates broker-sized remainders. Reporting outcomes/views/tests recognize a verified partial/open allocation. Details: [repair and actual results](product_partial_manual_reduction_20261110.md). No ML files changed.

November 10 — broker-disconnect recovery and actual entry-stop acceptance:
- `src/trading_app/p2/demo/product_source.py`: reject cached account identity when terminal disconnected.
- `src/trading_app/p2/demo/account_runtime.py`: sustained broker-read failure releases the session for read-only host recovery.
- `web/operations/account_supervisor.py`: paced retry for known terminal/IPC/account-info failures; unchanged identity, authorization and uncertain-effect gates.
- `web/operations/account_activity.py`: show Waiting for MT5 during broker recovery.
- `web/scripts/demo_pair_acceptance.py`: isolated terminal shutdown/reconnect and bounded entry-stop-only scenarios.
- `web/scripts/demo_pending_acceptance.py`: bounded market-pair evidence and exact-reference cleanup; optional BUY/SELL test direction.
- `tests/test_p2_account_runtime.py`, `tests/test_p2_account_adapter.py`, `tests/test_demo_pending_acceptance.py`, `web/operations/test_account_supervisor.py`, `web/operations/test_activity_clock.py`: runtime, recovery, status and acceptance regressions.
- `docs/product_broker_disconnect_entry_stop_20261110.md`: actual broker outcomes, costs, commands and remaining work.

## November 10 — extended recovery files

- `web/operations/account_supervisor.py`: paced read-only recovery for known gateway outages, separate from the bounded unknown-crash budget.
- `web/operations/account_activity.py`: honest gateway/MT5 waiting states instead of false listening readiness.
- `web/operations/test_account_supervisor.py`, `web/operations/test_activity_clock.py`: long outage, stop precedence, uncertain effects and account-status regressions.
- `web/scripts/demo_gateway_recovery.py`: exact-account/epoch/freshness and no-order acceptance evidence predicates.
- `web/scripts/demo_pair_acceptance.py`: explicit 90/180-second no-order isolated gateway acceptance option.
- `tests/test_demo_gateway_recovery.py`: invalid recovery proofs and forbidden order-test combinations.
- `tests/test_p2_product_failure_sequences.py`: full product lost-response, long read-outage and manual-close sequences in both simulated account modes.
- `docs/product_extended_recovery_20261110.md`: actual failed reproduction, repaired acceptance, limitations, commands and remaining phases.

## November 10 — cashflow and natural recovery files

- `src/trading_app/p2/demo/account_movements.py`: verified product balance cashflows and zero-net manual-history loss accounting.
- `src/trading_app/services/p2_account_worker_profile.py`: optional profiling that preserves worker failure exit codes for recovery.
- `web/operations/enrollment_probe.py`: one identity-checked retry after initial terminal IPC timeout.
- `web/operations/account_supervisor.py`: uses the correct profiling launcher; normal worker launch remains the same.
- `web/scripts/demo_natural_pending_acceptance.py`: bounded real-demo natural-fill, entry-stop observation, gateway outage and exact-target cleanup.
- `web/scripts/demo_pair_acceptance.py`: opt-in natural-pending orchestration and authenticated post-outage readiness check.
- `tests/test_p2_product_cashflow.py`: deposits/withdrawals and manual-close lifecycle with both simulated account modes.
- `tests/test_p2_product_pending_sequences.py`: stale versus fresh management after pending-fill restart in both modes.
- `tests/test_p2_worker_profile.py`, `tests/test_demo_natural_pending_acceptance.py`: failure exit status, actual-fill stop proof and cleanup invariants.
- `docs/product_cashflow_natural_acceptance_20261110.md`: actual outcomes, limitations, commands and remaining phases; private broker evidence stays ignored locally.

## November 10 — ordinal and replacement acceptance files

- `src/trading_app/p2/demo/ordinal_targets.py`: verified overlap/source-order ordinal binding; preserves skipped/closed/deleted reference barriers and exact replies.
- `tests/test_p2_ordinal_targets.py`: complete account-worker sequences, immutable deal chronology, both identity modes, partial closes, wrong replies, details, expiry and flat boundaries.
- `web/scripts/demo_pending_replacement_acceptance.py`: opt-in isolated two-broker pending replacement, old/new reply isolation and exact cancellation; no planned market entry.
- `tests/test_demo_pending_replacement_acceptance.py`: rejects wrong-target mutation and unexpected fills instead of reporting successful pending acceptance.
- `docs/product_ordinal_replacement_20261110.md`: results, controls, test commands and remaining work.

## November 10 — pending recovery and compound close files

- `tests/test_p2_compound_exit_sequence.py`: side SL then conditional close, exact entry-band/fill checks, expiry, wrong-target and TP1/break-even typo sequences.
- `tests/test_p2_test_deal_proof.py`: mixed canceled-pending/closed-market proof import and rejection of uncertain or conflicting evidence.
- `tests/test_p2_pending_native.py` and `test_p2_product_pending_sequences.py`: native expiry clock, definitive rejection and surviving-allocation cancellation through account-worker message processing.
- `docs/product_recovery_pending_acceptance_20261110.md`: actual broker outcomes, limitations, recovery steps, commands and remaining original phases.

## November 10 — pending/targeting and recovery files

- `src/trading_app/p2/demo/pending_replacement.py`: routes explicit pending replacement to one exact owned pending pair, preserves revision/target barriers and records outcomes.
- `tests/test_p2_pending_replacement.py`: cancellation/replacement, fill races, ambiguity, overlap and restart tests in injected demo/real modes.
- `tests/test_p2_price_target_sequences.py`: named-price management and compound/priced OPEN/EXTRA sequences, including wrong-target and rejected-amendment cases.
- `tests/test_p2_monitor_transient_recovery.py`: read-outage retry versus uncertain-send halt, preserving positions and skipping stale outage messages.
- `docs/product_pending_target_recovery_20261110.md`: implementation, test evidence, observed runtime blockers and panel/CLI recovery guidance.

## November 10 — broker reporting and loaded native recovery

- `web/reporting/execution_proof.py`: validates existing native open-history evidence separately from closed-history evidence; not execution authority.
- `web/reporting/history_clock.py`: approved UTC/server-clock conversion and bounded query windows; rejects ambiguous timestamps.
- `web/reporting/deal_clock.py`: verified separate timestamp corrections, immutable original deal evidence and effective report-time query.
- `web/reporting/migrations/0008_broker_history_clock.py`, `0009_broker_correction_rows.py`: clock provenance/corrections and distinct broker adjustment type.
- `web/reporting/test_history_clock.py`: capture/query bounds, DST, old-row preservation, rollback, corrected date filters/CSV and account configuration.
- Existing reporting collector/import/attribution/outcome/views/audit now use these paths. Existing native-proof and correction-row regression extended.
- `src/trading_app/p2/signals/evidence_audit.py`: offline audit no longer asserts a worker deployment state it cannot observe.
- `docs/product_reload_reporting_20261110.md`: loaded fix, actual account results, report recovery, retained audit, exact tests and remaining work.

November 10 / pending recovery continuation:
- `src/trading_app/p2/demo/native_broker.py`: lost cancellation responses reconcile exact broker evidence; no repeated REMOVE.
- `tests/test_p2_pending_native.py`: confirmed cancellation, uncertain response and racing fill outcomes.
- `tests/test_p2_product_pending_sequences.py`: full product receipt/session pending sequences including reconstructed sessions and lost response.
- `web/scripts/demo_pending_acceptance.py`: bounded isolated pending/cancel/recovery and conditional break-even broker acceptance.
- `web/scripts/demo_pair_acceptance.py`: opt-in --pending-sequence plumbing and terminal-state evidence.
- `web/scripts/demo_acceptance_probe.py`: optional exact exposure and executable quote inspection, retaining nonflat status.
- `tests/test_demo_pending_acceptance.py`, `tests/test_demo_acceptance_probe.py`, `web/operations/test_demo_pending_acceptance.py`: predicate, no-send and orchestration/cleanup verification.
- `docs/product_pending_acceptance_20261110.md`: tests, actual runtime/resource observations, commands and remaining evidence.

November 10 / shared trading integration:
- `src/trading_app/p2/demo/manual_exposure.py`: verified product-account manual coexistence and exposure accounting.
- `src/trading_app/p2/demo/provisional.py`: rejected explicit entries cannot alias parent trade targets.
- `src/trading_app/p2/demo/entry_dependencies.py`: standalone unresolved closes release only after broker-verified flatness/history.
- `web/worker_gateway/models.py`, `security.py`, `migrations/0004_requestbudget.py`: transaction-serialized per-scope request budgets.
- `web/operations/account_activity.py`: actual integer publisher route readiness.
- `web/scripts/demo_pair_acceptance.py`: isolated gateway and full two-broker signal sequence with recorded decisions.
- `web/scripts/demo_acceptance_probe.py`, `close_demo_acceptance_positions.py`: no implicit terminal startup; exact test-account cleanup scope.
- `tests/test_p2_product_fix_parity.py`: product receipt/controller/native replay of historical fix families and wrong-target cases.
- `tests/test_p2_demo_cleanup_scope.py`, `tests/test_demo_acceptance_probe.py`, `web/operations/test_demo_acceptance_isolation.py`, `test_activity_clock.py`, `web/worker_gateway/tests.py`: helper isolation, readiness and concurrent budget regression.
- `docs/product_integration_fixes_20261110.md`: actual successes/failures, cleanup, limitations, unchanged settings and commands.

November 10 / 8.6g timed observation:
- `web/operations/resource_observation.py`: bounded persisted windows, per-slot idempotence/locks, probe retry and coverage summaries.
- `web/operations/models.py` / `migrations/0026_terminalresourcesample_observation_slot_and_more.py`: observation records and nullable links to OS samples.
- `web/operations/management/commands/product_resource_observation.py`: matching start/tick/status/stop and bounded observe CLI.
- `web/portal/resource_observation.py`: owner-only CSRF-protected JSON endpoint.
- `web/portal/templates/portal/resource_observation.html`, `static/portal/resource_observation.js` and `.css`: no-navigation progress/stop/results in existing colours.
- `web/operations/test_resource_observation.py`, `web/portal/test_resource_observation_browser.py`: isolated database concurrency/failure and responsive navigation tests.
- `docs/product_resource_observation_20261110.md`: panel instructions, results, operator equivalents and acceptance limits.

November 9–10 / 8.5e report outcomes:
- `web/reporting/outcomes.py`: account-bound allocation/paired-signal projections; full volume/cost/closed-position evidence, incomplete history, no broker calls.
- `web/reporting/models.py`, `migrations/0007_allocationoutcome_signaloutcome.py`: separate report projections, leaving broker accounting rows immutable.
- `web/reporting/outcome_views.py`: scoped database pagination, filters and CSV export; `attribution.py` invokes projection only after ledger verification.
- `web/portal/templates/portal/report_tabs.html`, `outcomes.html`: accounting/allocation/signal navigation and evidence explanations in existing panel styling.
- `web/reporting/test_outcomes.py`, `web/portal/test_outcomes_browser.py`: sequence/evidence/isolation regressions and owner/customer responsive browser tests.
- `docs/product_execution_outcomes_20261109.md`: implementation, command reference, test and private saved-data audit results. Current original-phase status remains `docs/product_remaining_work.md`.

November 9 MFA/local repairs:
- `web/accounts/recovery.py`, `accounts/migrations/0004_mfarecoverycode.py`: hashed single-use codes, replacement enrollment, session version revocation, audited notifications; `accounts/management/commands/product_mfa_codes.py`: optional same-service CLI; `accounts/test_recovery.py`: concurrency/security tests.
- `web/portal/security.py`, `templates/portal/security.html`, `templates/portal/recovery.html`, `static/portal/security.css`, `test_mfa_recovery_browser.py`: owner/customer recovery screens and responsive browser coverage.
- `web/trading/identity_claims.py`, migration `0007_account_identity_claim.py`, `test_identity_claims.py`: expiring global server/login reservation and verified proof arbitration.
- `web/operations/account_activity.py`, `account_supervisor.py`: evidence-based status and bounded background reconciliation with launch-gate rechecks. `test_account_supervisor.py` tests pending jobs, peer progress, stop/revocation and unknown outcomes.
- `web/reporting/collection.py`, `fleet_collection.py`, `attribution.py`: mode-bound Demo/Real reporting parity. `views.py`, `test_fleet_state_pages.py`, `web/portal/test_repair_pages_browser.py`: state pagination, kind filters, export coverage and browser tests. `web/billing/admin.py`, `test_admin_lists.py`: searchable maintenance accounting lists.
- `docs/product_local_repairs_20261109.md`: test evidence and limits. `docs/product_remaining_work.md`: current categorized checklist.

# Project file map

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
New file purposes: src/trading_app/p2/demo/account_adapter.py isolates native
account identity, workspace and authorization. account_authorization_client.py
implements the private TLS/HMAC grant callback. web/operations/native_authorization.py
checks exact durable approvals and writes grant audit; migration0010 creates those
tables. product_dispatch_access.py and product_native_authorization.py are read-only
operator CLI equivalents. Adapter/client, native authorization and gateway tests
exercise synthetic broker/account failures. docs/product_account_adapter.md is the
operator/acceptance guide. Existing entry_access.py, connection/recovery templates
and browser tests now expose separate entry/management and authorization status.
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

Files added/updated for this subset:

| File | Purpose |
|---|---|
| web/operations/interpretation.py | Account-scoped interpretation, atomic context/result commit, retry and fair tick |
| web/operations/interpretation_probe.py | Bounded hidden subprocess reusing existing channel grammar; no broker access |
| web/operations/models.py; migrations/0007,0008 | Binding, account context, immutable result history and attempt records |
| web/operations/management/commands/product_interpretation.py | Owner bind/step/tick/status/retry commands |
| web/operations/test_interpretation.py | Real interpreter sequence, isolation, wrong-link, failure and concurrency tests |
| web/accounts/mail_check.py; management/commands/product_email_check.py | SMTP authentication check without sending email |
| web/accounts/test_mail_check.py | No-send, error, permission, CSRF and MFA-status tests |
| web/accounts/management/commands/root_mfa.py | Nonsecret enrollment-status option |
| web/portal/views.py, urls.py, templates/portal/signal_inbox.html, email_check.html, fleet.html | Owner screens and shared-service actions |
| web/portal/static/portal/site.css; test_browser.py | Responsive diagnostics and actual Chromium journeys |
| docs/product_account_interpretation.md | Exact commands, capabilities, failure meanings, evidence and categorized remainder |
| web/.env.example | Gmail App Password source instructions; root broker presets untouched |

<!-- interpretation-20261103-end -->


<!-- signal-inbox-20261103-start -->
## November3 message inbox continuation

operations/signal_inbox.py: atomic ingestion, stable event keys, per-stream arrival
order, future-only routes, per-account replay claims/acknowledgements and fencing.
models.py + migrations/0006_signal_inbox.py: streams, immutable envelope evidence,
routes/audit changes, deliveries. product_signal_inbox command shares services
with portal/signal_inbox.html owner forms. test_signal_inbox.py exercises failure,
duplicate, wrong-target, edit/delete, sequence and300-account transport behavior.
This does not yet implement language interpretation or broker execution.
<!-- signal-inbox-20261103-end -->

<!-- enrollment-20261103-start -->
## November3 product continuation files

web/operations/windows_secrets.py: current-user DPAPI protection.
enrollment.py/enrollment_probe.py/provisioning_files.py/onboarding.py: scoped
credential enrollment, isolated login, file trust and bounded recovery.
entry_access.py: fresh subscription/worker/lease prerequisites, never risk approval.
operations/migrations/0005_broker_enrollment.py: encrypted enrollment/event tables.
portal/account_connection.html: customer enrollment and owner verification.
reporting/fleet_collection.py: fair multi-account read-only report ticks.
portal/fleet_reports.html: owner collection/status and CLI parity.
product_fleet_reports command and updated hidden reporting task: automatic
collection without trading. Focused tests plus351 full product tests passed.
<!-- enrollment-20261103-end -->

<!-- terminal-preparation-20261103-start -->
November3 Phase8.4e.1 additions:
- `web/operations/provisioning.py`: local template snapshot, safe file publication,
  durable capacity reservation, idempotent preparation and bounded queue selection.
- `web/operations/models.py` / migration0004: BrokerTerminalTemplate,
  TerminalPreparation and actor/source/cause event history.
- `web/operations/management/commands/product_provision.py`: owner CLI for the
  same preparation service used by the browser; never launches MT5.
- `web/portal/views.py::provisioning`, `urls.py`, `templates/portal/provisioning.html`
  and fleet navigation: responsive owner setup/status/command screen.
- `web/operations/test_provisioning.py` and new portal browser journey: file
  isolation, concurrency, capacity, failure/retry, access and responsive navigation.
- `web/config/settings.py::PROVISIONING_ROOT`: ignored local storage root, no
  new environment variable. `docs/product_terminal_preparation.md`: owner guide.
<!-- terminal-preparation-20261103-end -->

November3 terminal replacement: operations/controls.py::relocate_observer performs
fresh demo-identity verification and locked observer-path replacement;
operations/management/commands/product_fleet_relocate.py and portal owner form use
the same service. Tests cover wrong identity, active reads, repeat binding,
authorization and browser submission. No broker-order or login call is added.


November3: `web/operations/controls.py` shares active-root authorization,
idempotent account-observer operations and status/history between owner pages and
`management/commands/product_account_control.py`. Operations migration0003 adds
the enabled scheduling switch and immutable control receipts. `portal/views.py`,
`portal/urls.py`, `portal/templates/portal/account_operations.html`, `fleet.html`
and scoped CSS provide the responsive owner screen with server commands.
`operations/test_controls.py` and `portal/test_browser.py` cover commands,
concurrency/permissions and actual browser actions. `reporting/collection.py`
persists missing-executable waits; test_collection.py verifies recovery.
Run guide: docs/product_account_operations.md. No trading execution is added.


<!-- product-reporting-final-20261102-start -->
8.5d/e additions: web/reporting/collection.py (bounded locked reporting/cursors), attribution.py (account-bound execution provenance), reconciliation.py (coverage/accounting audit), models and migrations0005/0006 (CollectionProgress/DealAttribution), product_reporting_tick/product_report_attribute/product_report_audit commands, web/scripts/product_reporting_task.ps1 (independent Windows task), owner collector-status and trade/CSV allocation UI plus tests. Evidence: docs/product_reporting_automation_20261102.md.262product tests including15browser journeys;107+275simulated controller tests passed. Customer broker workers remain unimplemented.
<!-- product-reporting-final-20261102-end -->

<!-- whop-plan-20261102-start -->
docs/product_whop_payment_plan.md defines Whop selection, 8.4g.1–g.5 gates, calendar billing compatibility, verified events, tests and fee assumptions. docs/p2_product_platform_plan.md now marks manual USDT as optional and Whop as planned, not implemented. No runtime files changed.
<!-- whop-plan-20261102-end -->

<!-- product-controller-reports-20261102-start -->
web/reporting/controller_import.py: bounded stable source reads, sanitization, collect/import_workspace and atomic content-derived deduplication. reporting/management/commands/product_controller_collect.py: owner-only local CLI. reporting/models.py ControllerEvidence and migration 0004: append-only workspace evidence. reporting/views.py controller_workspace and config/urls.py: owner-private paginated API. portal/templates/portal/controller_evidence.html and portal/views.py/workspace.html: saved status/halt/recovery/history panel. reporting/test_controller_import.py and portal/test_browser.py: source/privacy/staleness/replay and browser tests. docs/product_controller_reporting_20261102.md: evidence, limits, commands and phase status.
Final product regression: 239 tests passed in 164.608 seconds, including 14 browser journeys.
<!-- product-controller-reports-20261102-end -->

<!-- product-broker-reports-20261102-start -->
New reporting files: web/reporting/mt 5_source.py (allowlisted MT5 read client, existing-terminal check, private capture); broker_import.py (strict validation/account binding/atomic import/owner reporting registration); models.py BrokerSnapshot + migrations 0002/0003; management/commands/product_report_collect.py (bounded subprocess + import) and product_report_import.py (trusted local import); test_broker_import.py (25 tests). Read-only API broker-snapshots in reporting/views.py/config/urls.py; portal broker_snapshots.html/views and browser test display captured balances/positions/history with stale labels. docs/product_broker_reporting_20261102.md contains actual capture/test evidence. No model/trading/risk code changed.
<!-- product-broker-reports-20261102-end -->

<!-- native-android-roadmap-20261102-start -->
docs/p2_product_platform_plan.md section10 now contains full lettered Phase8 status roadmap and native Android Studio direction (8.2e–g planned,8.8f device acceptance pending). No Android implementation files exist yet. Django website and HMAC worker files unchanged; docs/product_django_migration_20261102.md remains historical implementation/test evidence.
<!-- native-android-roadmap-20261102-end -->


<!-- product-django-final-20261102-start -->
## Django product migration files — 2026-11-02

- web/portal/views.py and forms.py: public/auth/workspace pages, strict form action map, existing API/service permission reuse; identity tokens held purpose-specifically in server sessions.
- web/portal/templates/portal/ and static/portal/: responsive server-rendered customer/root UI, homepage and CSS; no React runtime.
- web/portal/test_home.py, test_workspace.py, test_browser.py: backend and actual browser acceptance.
- web/worker_gateway/models.py and migrations/: worker assignments, encrypted credential records, durable nonces, security audit.
- web/worker_gateway/security.py: canonical HMAC signing, key lifecycle, scope/replay/expiry/rate checks.
- web/worker_gateway/api.py: optional private FastAPI GET commands and POST simulation; no real order endpoint.
- web/worker_gateway/management/commands/: trusted key provisioning/revocation/list and bounded nonce cleanup.
- web/worker_gateway/tests.py:19 tamper/replay/scope/fault/concurrency tests.
- web/scripts/test_product.py: product-only isolated PostgreSQL test execution.
- docs/product_django_migration_20261102.md:196-test acceptance and remaining gates; docs/product_worker_security.md: protocol/setup; docs/product_platform_commands.md: one-Django startup guide.
- frontend/ tracked source and old React browser suite retired; existing ignored build/dependency remnants are unused.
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

New files: web/billing/payment_models.py (immutable route/quote/claim evidence); payments.py (validation, locks, receipt settlement); payment_views.py (tenant/MFA/CSRF API and private QR); test_payments.py (19 backend/concurrency cases); migrations 0005/0006 (payments and USDT currency); frontend/src/PaymentWorkspace.tsx (owner/customer payment UI); docs/product_manual_payments.md (operator guide). Existing browser suite adds a full receipt journey.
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
## November 1: product-platform planning artifacts

- docs/p2_product_platform_plan.md: owner requirements, Django User/tenant/data
  architecture, packages/calendar/trials/extensions, root controls, phased gates,
  detailed browser/integration/failure test matrix and pending decisions.
- docs/ui/p2_product_dashboard_concept.html: self-contained static customer/root
  design preview with fictional data, role/navigation examples and inert action
  dialogs. Not authentication, reporting or trading runtime. Browser inspection
  blocked; basic static checks passed.

web/ paths in the plan are proposed only, not implemented source modules. P2
runtime and the other chat's ML files are unchanged by this planning task.
<!-- product-platform-20261101-end -->

## October 30: P1 S2 sequence training runner and CPU-budget evidence

- `src/trading_app/decision_episodes/sequence_models.py`: `make_tcn()` builds the
  frozen70,988parametercausal network; `train_tcn()`/`masked_loss()` perform FIT-only
  masked joint training; `predict_tcn()` batches forecasts; `LinearSequence` fits
  the simpler ordered comparator; `Calibration` fits CAL-only bands/probabilities;
  `runtime_smoke()` checks synthetic learning speed without market labels.
- `src/trading_app/decision_episodes/sequence_research.py`: `lock_experiment()`
  freezes sources/code/versions; `fold_inputs()` sharesFITpool/scales/masks;
  `run_experiment()` coordinates ninefits/72cells and persistence; `summarize()`/
  `checked_gate()` judge matched references; `inspect_experiment()` verifies final
  artifacts without unpickling; `experiment_status()` explains incomplete runs.
- `src/trading_app/services/market_prediction_sequence_research.py`: CLI `main()`
  exposes run,inspect,status,smoke. No broker/P2 functions or settings.
- `tests/test_market_prediction_sequence_research.py`:18offline tests, including
  real synthetic learning and fake-estimator end-to-end persistence; not gold results.
- `requirements-p1-sequence-cpu.txt`: nine pinned optional CPUdependencies, already
  installed without upgrading existing sharedpackages. No pyproject/.env changes.
- `docs/p1_sequence_forecast_training.md`: implementation, measuredpreflightstop,
  exact start/status/test commands and proposed budget-only next step. Activeplan,
  S1guide, sharedhandoff/commands/researchplan updated for S2.1done/S2.2incomplete.

Saved record under`data/research/xauusd/sequence_forecasts/icmarkets-xauusd-sequence-forecast-20261030-01`
contains request,state,runtime_preflight; no completedreport or market-trainedmodels.
Projection9448.43s exceeds7200s; no real outcomes opened. P2 untouched.

## October 30: P1 S1 ordered-candle inputs and frozen sequence experiment

- `src/trading_app/decision_episodes/sequence_windows.py`: `CandleIndex.push()`
  validates/deduplicates complete M5/H1 candles with past-only availability;
  `batch_windows()` creates bounded normalized OHLC/age/gap/mask tensors from
  compact banks. No fake price filling. `CONTRACT`/`EXPERIMENT` freeze inputs and
  S2 comparison/settings/limits before training, not an implemented neural model.
- `src/trading_app/decision_episodes/sequence_dataset.py`: `build_sequence_dataset()`
  binds audited parent/chart sources, joins exact timestamps and atomically saves
  monthly banks. `inspect_sequence_dataset()` checks manifest/hash/array semantics;
  `load_sequence_dataset()` loads compact banks without source/outcome access;
  `environment_preflight()` reads version/platform metadata without Torch import,
  installation, broker access or process management.
- `src/trading_app/services/market_prediction_sequences.py`: `main()` exposes
  `build`, `inspect`, `preflight`; safe failures and explicit NOT_TRAINED status.
- `tests/test_market_prediction_sequences.py`:31tests of normalization/order,
  gaps/masks/continuity, future exclusion, integrity, forbidden reads and failures.
- `docs/p1_sequence_forecast_experiment.md`: S1 measured outcome, boundedS1–S3,
  example, files/functions, instructions, limits and S2 next action.
- `docs/p1_market_prediction_plan.md`: adds approvedS follow-up; S1done,S2/S3left;
  preserves C3negative and conditionalPhase3–5. Shared handoff/commands/research
  plan updated too. No `.env.example`, P2, execution, collector or package changes.

Actual artifact:`data/features/xauusd/candle_sequences/icmarkets-xauusd-candle-sequences-20261030-01`
(ignored):35monthly indexedsequence NPZfiles plusrequest/report/manifest;199,353
rows,4.82MB. No targets/admission payloads or fitted model in this output.

## October 30: P1 C3 paired forecast comparison

- `src/trading_app/decision_episodes/context_research.py`: `lock_comparison`
  freezes source/code/experiment bindings; `append_context` joins34columns at
  identical parent timestamps; `configuration_schema` enables them only forWITH.
  `run_comparison` runs/resumes the fixed paired fits and simple baselines;
  `summarize_comparison` verifies the old control and measures/gates the results;
  `paired_delta` reports paired changes; `inspect_comparison` verifies saved
  hashes without source reload, model unpickling, training, MT5 or P2 access.
- `src/trading_app/services/market_prediction_context_research.py`: `main`
  exposes `run`/`inspect`, frozen input defaults and readable primary results.
- `tests/test_market_prediction_context_research.py`:24new tests for exact
  comparison scope, encoder exclusion/FIT isolation, a real synthetic tree fit,
  paired math/joining, reserved-path rejection, bindings, concurrent lock,
  incomplete budget state, resume, original-control parity and corruption.
- `docs/p1_context_forecast_comparison.md`: complete method, real results,
  metric explanations, phases, commands, stopping decision and failure meanings.
- Updated `p1_market_prediction_plan.md`, `p1_observed_context_dataset.md`, shared
  handoff/research plan/commands/file map; no environment or execution edits.
- Reused unchanged: `forecast_research.cell_inputs/save_cell/load_predictions`,
  `forecast_models.fit_model/Encoder`, `forecast_metrics.score/development_gate`,
  `forecast_recency.recent_baselines` (references only, not recency windows).
- Ignored output `data/research/xauusd/market_prediction_context/<research-id>/`:
  frozen request, run-state, per-cell predictions/metrics/models/FIT timestamps,
  hash manifests and aggregate report. Real90fits/63cells completed; no nominee.

## October 30: P1 C2 observed-candle context

- `src/trading_app/decision_episodes/observed_context.py`: `ObservedContext.push`
  accumulates real complete buckets across gaps; `values` calculates ten fields
  plus seven gap/span measures. `ContextStream.push` handles M5 checkpoint joins,
  complete-candle deduplication and missing/future/stale snapshot protection.
- `src/trading_app/decision_episodes/context_dataset.py`: `bind_inputs` ties the
  C1 audit to the exact parent/chart sources; `build_context_dataset` publishes
  immutable month-partitioned additional features; `inspect_context_dataset`
  checks hashes, counts and optionally all output arrays without reopening inputs.
- `src/trading_app/services/market_prediction_context.py`: build/inspect CLI.
- `tests/test_market_prediction_context.py`:30offline math, chronology, leakage,
  gap, immutable-output and no-outcome-access tests.
- `docs/p1_observed_context_dataset.md`: actual build/results, field semantics,
  functions, commands, limitations and C3 next step. Audit guide links forward.
- Active prediction plan and shared handoff/command/research docs: C2 complete,
  C3 paired experiment next. Original model, chart, P2 and `.env` code unchanged.

## Eight-day Telegram audit additions (October 29)

- `p2/signals/reviewed_language.py`: reviewed whole-clause normalization and scoped
  operations; preserves conditions/unknown text; provider sizing remains annotation.
- `p2/signals/evidence_audit.py`: compares all retained revisions with saved native,
  management and detail evidence; never treats a channel claim as a fill.
- `services/p2_message_evidence_audit.py`: offline frozen-snapshot report CLI and
  input hashes; no controller/broker imports or account operations.
- `tests/test_p2_reviewed_eight_days.py`: consecutive OPEN/EXTRA/details, hedge,
  exact close/stop/TP targeting, dependency boundaries and pending removal.
- `tests/test_p2_message_evidence_audit.py`: receipt coverage, revision accounting,
  explicit reply joins and safe HTML rendering.
- `tests/replay_p2_eight_day_smoke.py`: full retained daily text streams on synthetic
  quotes with fake accounts; no real-order or profitability evidence.
- `docs/p2_eight_day_message_audit.md`: findings, evidence limitations, remaining
  cases, phase mapping and reproducible commands.

Existing `entry_dependencies.check` recognizes independent short entries as
boundaries without releasing unconfirmed compound closes. `provisional.short_call`
routes additional+hedge clauses. `Engine.cancel_pending` checks explicit side,
and controller cancellation uses existing revision/delivery checks.

<!-- eight-day-audit-update-end -->

## October 29: P1 C1 context availability audit

- `src/trading_app/decision_episodes/context_audit.py`: `FrameAudit.push/report`
  count current/missing M30/H1 context and reconcile complete buckets/resets;
  `audit_context` verifies bound chart/matrix availability and atomically saves
  feature-only evidence; `inspect_audit` checks the small report without inputs.
- `src/trading_app/services/chart_context_audit.py`: `main` exposes run/inspect.
- `tests/test_chart_context_audit.py`:26synthetic/offline tests; no broker access.
- `docs/p1_chart_context_audit.md`: actual results, interpretation, file/function
  ownership, exact commands, failures and the bounded C1/C2/C3 follow-up.
- `docs/p1_market_prediction_plan.md`: closed Phase2 retained; C1 complete,
  C2 observed-bar context next, C3 one paired experiment, Phases3–5 conditional.
- Shared handoff/commands/research plan: synchronized P1 status, P2 notices preserved.

Relevant UNCHANGED functions: `chart_features.ChartState.push/snapshot` reset and
calculate indicators; `GraphFeatureStream` only exposes complete expected frames;
`forecast_features.chart_inputs` supplies the model feature mapping. No production
feature policy, forecasting experiment, P2 code or environment setting was changed.

## October 29: execution isolation and first-edited delivery

- `src/trading_app/p2/demo/protection_drift.py`: prior protection proof and exact TP-only warning contract; preserves original intent and SL risk.
- `native_broker.py` / `engine.py`: persist initial protection verification and carry explicit drift evidence through reconciliation.
- `controller.py` / `run_control.py`: pause execution without canceling the recorder; mark every failed-burst receipt; expose collection and warning status.
- `delivery.py`: first NEW events carrying an edit timestamp use the existing edit chronology and prior-snapshot checks.
- `health_timeline.py` / `acceptance.py`: report execution pause distinctly and exclude it from healthy acceptance.
- `tests/test_p2_execution_isolation.py`: drift, bad initial protection, fault continuation, burst duplicates, storage failure and actual delivery-shape sequences.
- `docs/p2_execution_isolation.md`: behavior, test scope, real read-only evidence and remaining limits.

<!-- execution-isolation-update-end -->

## October 29: rejected SLTP retry repair

- `src/trading_app/p2/demo/management_retry.py`: unchanged-position proof, explicit rejection allowlist and durable backoff.
- `management_execution.py` / `native_broker.py` in that directory: capture pre-send state, repeat full preflight, bounded native retry and automatic runner continuation.
- `workflow_execution.py` / `exit_conditions.py`: revisit rejected channel amendments within the original deadline, without reviving expired instructions.
- `tests/test_p2_management_retry.py`: fake rejection, confirmation, expiry and supersession regression tests.
- `tests/test_p2_controller_stream.py`: complete receive-loop continuation after SLTP failure.
- `docs/p2_management_retry.md`: incident explanation, behavior, tests, limits and operational handoff.


## October 25: P1 Phase 2.5 recency revision

- `src/trading_app/decision_episodes/forecast_recency.py`: `subtract_months` and
  `window_bounds` define UTC calendar windows; `recent_inputs` restricts FIT only;
  `recent_baselines` adds fair/recent-prevalence probability controls;
  `lock_revision` binds the existing dataset and original experiment;
  `run_revision` fits four fixed tree/window combinations and saves checkpoints;
  `assert_paired` checks identical validation timestamps/answers;
  `summarize_revision` compares references/original models and decides promotion
  or bounded-family closure; `inspect_revision` checks all saved artifacts.
- `src/trading_app/services/market_prediction_recency.py`: run/inspect CLI with
  explicit existing P1 sources; no Telegram, MT5, config or execution imports.
- `tests/test_market_prediction_recency.py`: 21 new offline tests covering
  calendar subtraction, purged admission, immutable CAL/VAL, scale leakage,
  reference arithmetic, source binding, budget/concurrency and no-refit reuse.
- `docs/p1_market_prediction_recency.md`: exact protocol, commands, functions,
  interpretation and real-result evidence. Original forecast files/artifacts are
  unchanged; their fitted model/math functions are reused, not silently revised.

## October 25: P1 forecast training and evaluation

- `decision_episodes/forecast_models.py`: `Encoder.fit/transform` learn FIT-only
  input transforms; `fit_model` fits Ridge/logistic or boosted regressors/classifier
  and CAL-only adjustment; `ForecastModel.predict` returns direction probability
  and endpoint/up/down quantiles; `baseline_forecasts` makes simple comparisons.
- `decision_episodes/forecast_metrics.py`: `score` computes direction/error/band
  metrics; `conditions` defines past-only subgroups; `weekly_difference_ci`
  resamples calendar-week blocks; `development_gate` applies frozen criteria.
- `decision_episodes/forecast_research.py`: `lock_request` freezes input/code/spec;
  `load_data` verifies development-only matrices; `cell_inputs` defines FIT/CAL/VAL
  slices; `run_research` runs bounded resumable comparisons; `save_cell` persists
  predictions/models; `summarize` reports all candidates; `inspect_research`
  verifies saved evidence without fitting or unpickling models.
- `services/market_prediction_research.py`: run/inspect command; no MT5/P2 access.
  The above module paths are relative to `src/trading_app/`.
- `tests/test_market_prediction_research.py`:25 offline tests for arithmetic,
  training/calibration isolation, encodings, chronology, frozen settings, file
  integrity, concurrency and completed-run no-refit behavior.
- `docs/p1_market_prediction_research.md`: teaching guide, frozen criteria,
  exact commands, verified real scores, limitations and proposed Phase2.5.
- `docs/p1_market_prediction_plan.md`: Phase1 and2.1–2.4 complete; one bounded
  recency revision next; final evaluation/rolling forecasts/trading still pending.
  Shared handoff/commands/research plan record this evidence. No .env change.

## October 25: P1 prediction-first data assembly

- `src/trading_app/decision_episodes/forecast_features.py`: `feature_schema`,
  `chart_inputs`, `setup_inputs` define969 inputs and causal as-of joins; labels
  have no route into these input-building functions.
- `src/trading_app/decision_episodes/forecast_dataset.py`: `checked_rows` validates
  bound component payloads; `targets` converts price-only answers; `admit` prevents
  horizon overlap across roles; `build_forecast_dataset` publishes separate
  monthly feature/target/admission matrices; `inspect_forecast_dataset` verifies.
- `src/trading_app/services/market_prediction_dataset.py`: build/inspect CLI;
  explicit defaults for existing P1 components, never a terminal/Telegram reader.
- `tests/test_market_prediction_dataset.py`: synthetic/manual math, source
  isolation, missingness, leakage/chronology, corruption, persistence and CLI tests.
- `docs/p1_market_prediction_plan.md`: active finite prediction-first phases,
  relation to September roadmap, experiment budget and final-test limitations.
- `docs/p1_market_prediction_dataset.md`: data schema, commands, teaching/results.

## October 24: Windows Task Scheduler integration

- `services/p2_exit_holdout_task.py`: project-specific task name/XML, current-user
  least-privilege installation, ownership verification, lifecycle commands and
  hidden worker with two rotating local logs.
- `services/p2_exit_holdout_auto.py`: research scheduler metadata supports Windows
  tasks and clears the former Codex automation id.
- `services/p2_exit_holdout.py`: Windows-aware status/presentation only; sealed
  research evaluator remains unchanged.
- `tests/test_p2_exit_holdout_task.py`: 14 task-definition/ownership/lifecycle tests.
- `docs/p2_exit_holdout_auto.md`: canonical Windows collector instructions.
- Ignored holdout workspace `windows_task.xml`, `windows_task.log`,
  `windows_task.previous.log`: local definition and bounded console logs.
- `data/p2/holdout_windows_task_tests.log`: 194-test regression result.

## October 24: automatic holdout collection

- `src/trading_app/services/p2_exit_holdout_auto.py`: exact-path MT5 process check,
  bounded singleton tick and separate research enable/disable/status controls.
- `src/trading_app/services/p2_exit_holdout.py`: optional worker process-presence
  recheck; scheduler status and presentation overlay preserving frozen evaluator.
- `tests/test_p2_exit_holdout_auto.py`: 14 offline auto-collection/isolation tests.
- `docs/p2_exit_holdout_auto.md`: schedule requirements, status/disable commands,
  actual collection results and phase placement.
- Ignored holdout workspace `automation.json` and `automation_status.json`: local
  research-only control and last tick. `data/p2/holdout_auto_tests.log`: 180 tests.

## October 24: Phase 4.2 collection operations

- `src/trading_app/services/p2_exit_holdout.py`: `operational_status` reports
  backlog/readiness without native calls; `save_attempt` persists sanitized
  diagnostics; `download` checks demo health before spawning and preserves worker
  causes, checkpoints and isolation on failure/interrupt/timeout.
- `tests/test_p2_exit_holdout_operations.py`: 13 offline orchestration scenarios,
  including failed launch, retry, timeout, interrupt, changing demo health, budget
  exhaustion and no evaluation/native call from status.
- `docs/p2_exit_holdout_operations.md`: result, limitations and operator commands.
- Ignored `data/p2/research/exit_holdout_v2/collection_attempt.json`: last operational
  attempt, separate from sealed research inputs. `data/p2/holdout_operations_tests.log`
  records the 166-test regression result. Report remains under reports/exit_holdout.

## October 23: finite three-group capacity

`p2/demo/group_capacity.py` now stages a finite count and refuses to replace an
adopted policy under a running controller. `services/p2_group_capacity.py` accepts
`--max-groups` (default 3). `native_groups.py`, `group_reservations.py`, and
`controller.py` enforce/report that count while retaining existing funding checks.
`tests/test_p2_three_groups.py` tests three groups, fourth rejection, slot release,
partial groups, repeated EXTRA and safe replacement of an unadopted policy.


## October 23: capacity and deleted-source binding

- `p2/demo/group_capacity.py`: signed count-only policy staging and idempotent
  next-session reservation generation, preserving active/pending/unknown exposure.
- `services/p2_group_capacity.py`: no-order staging command.
- `p2/demo/group_reservations.py`, `native_groups.py`, `concurrency.py`: optional
  no-count-cap mode while preserving risk/margin/ownership controls.
- `p2/demo/workflow_binding.py`, `workflow_execution.py`: native-owned deleted
  source identity, exact replies/baskets and conditional exits without deleted text.
- `p2/demo/entry_context.py`, `provisional.py`, `linked_entries.py`: deletion
  chronology barriers and separation of management identity from entry inference.
- `p2/demo/controller.py`: deletion-safe executed validation proof and capacity status.
- `tests/test_p2_group_capacity_deleted.py`: full sequence, migration, manual
  exclusion, ambiguity, funding and staging tests.
- `docs/p2_group_capacity_deleted_linking.md`: scope, results, commands and limits.


`p2/demo/engine.py::verified_unsent_partial` verifies known partial ownership and
unsent proof before concurrent admission; it does not change the group cap.
`tests/test_p2_partial_admission.py` tests consecutive/EXTRA entries, group limits,
restart, targeted closes, uncertain first fills and hidden second attempts.
`docs/p2_partial_admission.md` documents behavior and remaining linking limitations.


`p2/demo/engine.py` now retains confirmed slippage as a warning and continues
second-allocation validation. `tests/test_p2_slippage_continuation.py` covers the
observed 0.119 case, full controller lifecycle, funding changes, acknowledgement
loss and legacy partial records. `docs/p2_slippage_continuation.md` records behavior,
testing and restart requirements. No risk-setting file changed.


## Manual coexistence additions

- `p2/demo/manual_exposure.py`: signed policy validation; classify manual tickets
  without adopting them; broker-derived gross risk and margin observations.
- `services/p2_manual_trades.py`: no-order, locked, account-bound policy enablement.
- `p2/demo/account_movements.py`: reconcile verified manual trade events during runs.
- `p2/demo/native_groups.py`, `group_reservations.py`, `equity_stop.py`,
  `amendment_risk.py`: include manual exposure in existing funding/stop checks.
- `p2/demo/native_broker.py`, `engine.py`, `run_control.py`, `controller.py`:
  pre-send funding rechecks, recovery isolation and manual exposure status.
- `tests/test_p2_manual_exposure.py`: controller, pending, ownership, funding,
  manual history and no-order activation regression tests.
- `docs/p2_manual_trade_coexistence.md`: behavior, limits, commands and results.


## Owned-exposure restart recovery

- `src/trading_app/p2/demo/run_control.py`: recover_owned_exposure verifies
  existing positions/pending orders before clearing a halt without submitting.
- `tests/test_p2_open_recovery.py`: overlap, management after recovery, pending
  activation, duplicate prevention, ownership/protection and uncertainty checks.
- `docs/p2_open_position_recovery.md`: failure explanation, commands and results.
- `docs/p2_project_start_commands.md`: revised recovery instructions.


## Stale-quote recovery files

- `p2/demo/quote_guard.py`: read-only bounded retry and snapshot-age validation.
- `p2/demo/provisional.py`: refresh after parent/context resolution before OPEN/EXTRA preview.
- `p2/demo/engine.py`: preflight and unsent-allocation retry with original deadlines.
- `p2/demo/controller.py`: persist preflight rejection evidence in decision diagnostics.
- `tests/test_p2_stale_preflight.py`: full streams, overlap, management and failure cases.
- `docs/p2_stale_quote_retry.md`: behaviour, test commands/results and activation limits.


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


## October 23: reserved holdout acquisition/evaluator (Phase 4.2)

- `src/trading_app/p2/exit_holdout.py`: frozen source/model binding, isolated
  register/inspect/collect, fixed label assembly, criteria verdict, single-use
  evaluate and report publishing. No model refits or order adapters.
- `src/trading_app/services/p2_exit_holdout.py`: CLI, finite read-only MT5 child,
  demo-health guard, timeout limited to its own process.
- `tests/test_p2_exit_holdout.py`: 23 synthetic collection/integrity/evaluation tests.
- `docs/p2_exit_holdout.md`: measured results, commands, limitations, phase map.
- Ignored `data/p2/research/exit_holdout_v2/`: fixed registration, collection
  checkpoints/pages, eventual evaluation receipt/result.
- Ignored `data/p2/reports/exit_holdout/`: local HTML/JSON status/result.

Tooling complete; actual future acquisition/evaluation pending. No new fits, risk
changes, environment variables or scheduler. Existing runtime files unchanged.

## October 23: bounded offline model fitting (Phase4.1)

- `src/trading_app/p2/exit_training.py`: durable fixed-slot `build`, `fit_one`,
  JSON-state `predict`, validation `choose`, first-close `compare`, paired
  date-cluster summaries and `publish`. No trading adapter imported.
- `src/trading_app/services/p2_exit_training.py`: offline run/status and diagnostics.
- `tests/test_p2_exit_training.py`:18synthetic budget, interrupt, cache, leakage,
  shared-cohort, cost/runner arithmetic and artifact-integrity tests.
- `docs/p2_exit_training.md`: actual fit results, limitations, commands/phase map.
- Ignored `data/p2/research/exit_training_v2/`: fit ledger, JSON model states,
  selection seal, predictions, policy decisions and final report.
- Ignored `data/p2/reports/exit_training/`: HTML/JSON owner report.

Twelve fits completed; no model promoted. Phase4.2 future acquisition/evaluation
is next. Runtime/risk/broker presets unchanged; original frozen registration
files are preserved. No additional dependencies or environment variables.

## October 23: frozen exit experiment (Phase 3.2)

- `docs/p2_exit_experiment_protocol.json`: fixed features, two families/twelve fit
  slots, selection, cost stresses and future evaluation rules.
- `src/trading_app/p2/exit_experiment.py`: source/hash/chronology audits, copied
  split-preserving dataset (`assemble`), immutable `register`/`verify`, report
  `publish`; no broker/Telegram/fitting clients.
- `src/trading_app/services/p2_exit_experiment.py`: register/status CLI.
- `tests/test_p2_exit_experiment.py`:17 synthetic integrity/leakage/isolation tests.
- `docs/p2_exit_experiment.md`: measured results, limitations, commands, phase map.
- Ignored `data/p2/research/exit_experiment_v2/`: frozen manifest/digest, protocol,
  fit plan and row copies. Ignored `data/p2/reports/exit_experiment/`: HTML/JSON.

Phase3.2 registration complete; Phase4.1 bounded training is next. New experiment
has zero fits and no execution eligibility. Existing demo code/settings unchanged.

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


## October 22: plan-only MetaApi sequencing

`docs/p2_delivery_roadmap.md` and `docs/p2_plan.md` now specify completion of the
local ten-day demo acceptance before Phase 7 MetaApi integration and separate
migration testing. No adapter, runtime function or command was added. Current
ML preparation evidence is in `docs/p2_exit_extension.md`; the earlier closed
model experiment is in `docs/p2_exit_baselines.md`. Remaining linking/entry-stop
repairs are planned but wait for a subsequent owner implementation request.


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


## P2 October21: remaining workflow repair files

- p2/demo/workflow_execution.py: causal latest-entry binding and frozen management reply aliases.
- p2/demo/native_broker.py: current verified pending-fill ownership in snapshots.
- p2/demo/engine.py: proven-unsent invalid limits skip without halting; explicit exhausted quote reason.
- p2/signals/workflow.py and workflow_phrases.py: explicit entry-stop directive and approved AROUND ENTRY semantics.
- tests/p2_replay_pending.py: fake pending placement/activation/cancellation/expiry API.
- tests/test_p2_remaining_workflow.py and test_p2_pending_sequences.py:18 new controller cases.
- tests/replay_p2_channel_sequence.py and replay_p2_week_sequence.py: pending/diagnostic flags and source-publication timing.
- docs/p2_remaining_workflow_fixes.md:252-test and780-message results, remaining cases and commands.
No new production settings or .env variables.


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

## October 20: tie-order invariance research

- `src/trading_app/p2/exit_ties.py`: sufficient tie certificate and separately
  versioned path math; frozen input/split bindings and original-label checks.
- `src/trading_app/services/p2_exit_ties.py`: offline dataset/report command.
- `docs/p2_exit_ties_protocol.json`: frozen rules; no sorting/quote selection.
- `tests/test_p2_exit_ties.py`:14 tests, including exhaustive small-group orderings.
- `docs/p2_exit_ties.md`: result, finite next data block, commands and phase status.
- `data/p2/reports/exit_ties/`:ignored binding, separate decisions/outcomes/episodes,
  group diagnostics and JSON/HTML report.281 resolved comparisons; no profit claim.

## October 20: repeated lifecycle and fault verification

- `tests/test_p2_reliability_sequences.py`: five native-fake integration tests;
  repeated40-allocation lifecycle, history fallback/retry, monitoring recovery,
  durable uncertain-fill halt, restart and duplicate prevention.
- `tests/test_p2_acceptance_matrix.py`: corrected obsolete expected report version.
- `docs/p2_reliability_verification.md`: actual1,512-test result, covered scenarios,
  harness limitations, commands, operational limits and next phase.
- `data/p2/reliability_verified_summary.json`: ignored per-discovery coverage summary
  referencing five local test logs. No real broker calls; runtime code unchanged.

## October 20: Phase 3.2 activity split and censor diagnosis

- `src/trading_app/p2/exit_activity.py`: frozen availability-only partitions,
  verified snapshot input, first path-defect diagnosis, JSON/HTML report.
- `src/trading_app/services/p2_exit_activity.py`: offline CLI; no broker calls.
- `src/trading_app/p2/exit_capacity.py`: optional explicit partition boundaries;
  original default calendar split preserved.
- `docs/p2_exit_activity_protocol.json`: fixed activity split and sample floors.
- `tests/test_p2_exit_activity.py`: 8 focused tests, 31 with adjacent suites.
- `docs/p2_exit_activity.md`: actual results, phase status, commands and next step.
- `data/p2/reports/exit_activity/`: ignored binding/JSON/HTML artifacts. NOT_READY;
  53 same-millisecond quote conflicts and 3 gaps were first censor causes in
  56 flagged episodes. No prediction/financial conclusion follows.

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

Changed demo/provisional.py (short_call,parent,handle): explicit hedge admission and durable HOLD. demo/linked_entries.py direction_conflict: separates retained side from entry side. demo/entry_dependencies.py check: honors confirmed revocation of unsent conditional exits. demo/controller.py status exposes EXPLICIT_HEDGE_V1. acceptance_matrix.py and provisional/linked-entry tests cover the sequence. Source paths are under src/trading_app/p2/.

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

Changed: signals/workflow.py understand (NOW/AGAIN); signals/workflow_phrases.py reviewed_clause (bounded lead-ins); demo/acceptance_matrix.py (four new cases); tests/test_p2_weekly_workflow.py (language negatives); tests/test_p2_provisional.py (native fake full sequence and simultaneous-group cap). All source modules are under src/trading_app/p2/.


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

## October 20: prospective exit capacity

- `p2/exit_capacity.py::audit`:fixed chronological whole-setup partitions, embargo,
  causal join checks and per-stage independent resolved counts;no label-sign selection.
- `build/render`:verify existing snapshot hashes, report calendar-source coverage,
  censored population and shortfalls;write private HTML/JSON without fitting.
- `services/p2_exit_capacity.py`:offline report command,no broker/Telegram calls.
- `docs/p2_exit_capacity_protocol.json`:frozen exploratory floors/partitions/limits.
- `tests/test_p2_exit_capacity.py`:11 focused population/leakage/integrity tests.
- `docs/p2_exit_capacity.md`:actual completed acquisition,results,commands,next step.

## October 20: pinned prospective operational window

- `services/p2_demo_acceptance.py::begin_window/checked_window`: signed prospective
  start bound to account/settings/policy/release; repeat-safe, no reset/backdating.
- `build_once(..., current=True)`: separate report/observations, legacy preserved;
  current-release status checks and receipt-based selection.
- `p2/demo/acceptance.py::summarize`: optional receipt window and explicit legacy
  exposure checks; account-wide integrity validation remains.
- `tests/test_p2_acceptance_window.py`:15 tests for boundaries, repeats, restart,
  legacy preservation, exposure/faults, identity changes, tamper and read races.
- `docs/p2_current_observation_window.md`: actual start, commands and limitations.

## October 20: first-signal observation reporting

- `p2/demo/acceptance.py::inline_validation_ready`: strictly recognizes version-5
  inline waiting; counts observation without manufacturing enabled orders/fills.
- `p2/demo/health_timeline.py::observe`: distinct READY_FOR_SIGNAL_VALIDATION state.
- `services/p2_demo_acceptance.py`: shows readiness versus enabled orders and excludes
  controller snapshots with a different settings digest from healthy samples.
- `tests/test_p2_demo_acceptance.py`, `tests/test_p2_health_timeline.py`: readiness,
  version/staleness/blocker checks, transitions and read-only persistence tests.
- `docs/p2_observation_readiness_20261020.md`: implementation and actual evidence.

## October 19: same-signal validation and execution

- `p2/demo/coordinator.py::ShadowRecorder.check_rows`: shared read-only validation
  on persisted receipts; standalone shadow mode still sends no orders.
- `p2/demo/controller.py::persist_ready`: validate then execute the same eligible
  signal; persist complete batches before checking conflicting edits. Preserve
  validation evidence separately from the immutable final execution decision.
- `services/p2_demo_run.py`: accurate first-signal startup banner.
- `tests/test_p2_first_signal.py`: nine startup/failure/duplicate/restart cases.
  Updated controller, pending-native, migration and matrix-version assertions.
- `p2/demo/acceptance_matrix.py`: workflow-acceptance-5, including startup cases.
- [p2_first_signal_completion_20261019.md](p2_first_signal_completion_20261019.md):
  correction, test evidence, limits and phase status. The operator guide remains
  the single start/status/stop/restart reference. No new config keys.

## October 19: close-entry dependency and approved sizing migration

- `src/trading_app/p2/signals/compound.py::parts`: reviewed close prefix and a
  complete entry envelope, preserving original source identity.
- `src/trading_app/p2/demo/entry_dependencies.py::check`: confirms frozen required
  close targets from broker evidence before the next linked entry; no retry.
- `src/trading_app/p2/demo/settings_migration.py::migrate/rollback/guard`: flat-account
  read-only validation, signed backup/fence, current-binding migration with historical
  requests unchanged. Original halt preserved; no orders or trading start.
- `services/p2_demo_workflow.py`: configure-approved command under exclusive locks.
- `demo/controller.py`, `services/p2_demo_run.py`, parser/workflow: sequence integration,
  lot status, partial-migration startup fence; existing native sender remains sole sender.
- `tests/test_p2_entry_dependencies.py` (16) and `test_p2_settings_migration.py` (8):
  sequence, failure, duplicate/restart, settings/backup recovery, new-lot controller checks.
- Existing fixed acceptance matrix now 110 cases. Current instructions:
  [p2_demo_operator_guide.md](p2_demo_operator_guide.md); complete changes/results:
  [p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md).
- Ignored runtime `data/p2/demo/settings_migration.json`: signed transaction containing
  exact pre-change backups; never delete to bypass a migration or commit to Git.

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

New runtime files: `src/trading_app/p2/demo/linked_entries.py` (owned parent
resolution), `demo/workflow_activation.py` under the same P2 root (read-only proposal,
publish-last migration/current acceptance gate), `src/trading_app/services/p2_demo_workflow.py`
(bounded prepare/adopt/status), and `src/trading_app/services/p2_workflow_week_acceptance.py`
(full saved-message fake execution). New tests: `test_p2_linked_entries.py` and
`test_p2_workflow_activation.py`. Existing workflow/controller/engine/reservations/
concurrency/correction/acceptance files updated; full function map in the record.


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

New `p2/demo/concurrency.py` loads signed independent-group policies; engine,
native broker/groups and reservations enforce concurrent admission. Controller
status exposes effective group limit; session/recovery inspection load the policy.
New `tests/test_p2_concurrent_groups.py` covers18 integration/fault scenarios.
Module paths are under `src/trading_app/`; the record above maps each function.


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

New `src/trading_app/p2/demo/recovery_inspection.py`: isolated recovery checks,
source integrity, read-only native wrapper and safe diagnostic fields. Updated
`services/p2_demo_account.py` adds bounded inspection/status commands; new
`tests/test_p2_recovery_inspection.py` covers preservation, blockers and cleanup.
Runtime report: `data/p2/reports/demo_recovery_inspection.json` (ignored).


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

Updated files: `p2/demo/acceptance_matrix.py` defines the fixed matrix, limits and
HTML traces; `services/p2_workflow_acceptance.py` gathers worker step traces;
`tests/test_p2_acceptance_sequences.py` covers three additional combined workflows;
`tests/test_p2_acceptance_matrix.py` checks inventory/version/escaping. Paths for
runtime modules are under `src/trading_app/`. The new implementation record above
contains command evidence and phase completion boundaries.


## October 19: actual-entry exit files

- `p2/signals/workflow_phrases.py::reviewed_clause`: distinguishes AT from AROUND;
  `workflow.py` now exposes grammar4.
- `p2/demo/exit_conditions.py::check_entry_quote`: fresh executable bid/ask versus
  frozen native fill; WAITING_CODES covers entry triggers and numeric bands.
- `p2/demo/workflow_binding.py::bind`: allows explicit actual-entry close conditions.
- `p2/demo/management_execution.py::prepare`: validates frozen fill, checks quote
  before/after preflight; no change to native submission/approval gates.
- `p2/demo/workflow_execution.py`: polls/cancels/reports both kinds of unsent trigger.
- `services/p2_workflow_replay.py`: exit-condition counts and their limitations.
- `tests/test_p2_entry_exits.py`: 18 fake-native sequence/fault tests.
- `docs/p2_entry_exits_20261019.md`: results, functions, commands and phase table.

## October 19 follow-up: corrected entry integration

- `src/trading_app/p2/demo/corrected_entries.py`: derive/prepare validate exact
  correction sources; verify_saved checks durable provenance; restore_idea rebuilds
  causal runtime references, including skipped ideas, without inventing ownership.
- `p2/demo/controller.py::execute_entry`: common ordinary/corrected execution path;
  `persist_ready` routes corrections and records their journal outcomes.
- `p2/demo/engine.py::execute`: persists correction lineage before native send.
- `p2/demo/workflow_execution.py::context` and `workflow_binding.py::capture`:
  reconstruct corrected ideas and verify source lineage before owned binding.
- `p2/signals/workflow.py::entry_mode`: shared bounded hedge-context rule; derived
  ideas invalidated on correction revision/removal.
- `services/p2_workflow_replay.py::render`: runtime support vs historical review note.
- `tests/test_p2_corrected_entries.py`:26 new fake-native sequence/fault tests.
- `docs/p2_corrected_entries_20261019.md`: outcome,343-test pass,weekly replay,
  commands, failure meanings, limits and phase/subphase status.

## October 19 P2 file/function additions

- `src/trading_app/p2/demo/exit_conditions.py`: bounds/check_quote validate exact
  exit bands and fresh executable bid/ask; no tolerance inference.
- `src/trading_app/p2/demo/workflow_binding.py`: permit explicit valid bands only.
- `src/trading_app/p2/demo/workflow_execution.py`: execute_plan/poll_conditions
  freeze targets, persist unsent waits, retry within original deadline and cancel
  on revision/restart/supersession; existing idempotent native sender retained.
- `src/trading_app/p2/demo/management_execution.py`: prepare checks range before
  and after native preflight. `controller.py::status` polls only while healthy.
- `src/trading_app/p2/signals/corrections.py`: propose_stop_correction reparses an
  exact-reply SL fix to a rejected original; review-only with both source revisions.
- `src/trading_app/p2/signals/workflow.py`: grammar3, rejected source retention,
  derived proposal invalidation/removal; no corrected initial-order execution.
- `src/trading_app/services/p2_workflow_replay.py`: displays/counts correction proposals.
- `tests/test_p2_exit_conditions.py`: 21 invented-message/fake-broker tests.
- `docs/p2_conditional_exits_20261019.md`: this slice, 317 affected tests, weekly
  replay results, commands, remaining limits and full phase/subphase table.

## October 18 weekly-sequence repair files

- `p2/signals/workflow_phrases.py::reviewed_clause`: full-clause management variants,
  annotations, preserved conditions and non-executing add/hedge intent.
- `p2/signals/workflow.py`: grammar version2; entry-reference and fragment/correction links.
- `p2/demo/workflow_execution.py::process`: fresh two-part close-to-allocation dependency.
- `p2/demo/workflow_binding.py::bind`: explicit unresolved price-condition blockers.
- `p2/demo/engine.py::confirmation_problem`: missing-stop/mismatched-protection diagnosis.
- `p2/demo/controller.py`: fragment routing and grammar/cause visibility.
- `services/p2_workflow_replay.py`: grammar-version metadata in existing offline report.
- `tests/test_p2_weekly_workflow.py`: 17 new fake/invented sequence regressions.
- `docs/p2_weekly_sequence_repairs_20261018.md`: capabilities, limits,296-test results,
  full 780-post replay and remaining phase work. Private source/labels stay ignored.

## October 18 VIP weekly workflow review

- `docs/p2_weekly_workflow_review_20261018.md`: full-week message frequency,
  overlapping ideas, interpretation gaps, stale execution evidence and next scope.
- Ignored `data/p2/reports/week_workflow_20261012_16/{index.html,report.json}`:
  all accessible October12–16 text/captions, reviewed tags and retained live decisions.
- Ignored `data/p2/analyze_week_workflow_20261018.py`: one-off offline reproduction
  against the saved private history; no broker operations or supported new CLI.

## October 15 P2 cumulative-loss removal

- `src/trading_app/p2/demo/{engine,native_checks,native_broker,pending,run_control}.py`:
  remove historical-loss entry/recovery gates, preserve pair risk/margin/identity.
- `src/trading_app/p2/demo/controller.py`: signal-risk-4 status labels historical
  loss accounting as reporting only and exposes the unchanged combined pair cap.
- `src/trading_app/services/p2_account_report.py`: next-run versus loaded-policy display.
- `tests/test_p2_loss_gate_removal.py`: native-shaped market/pending, recovery,
  preserved loss history and restart regressions; no actual broker calls.
- `docs/p2_loss_gate_removal_20261015.md`: implementation, scope, tests and restart.

## P2 shutdown repair files — 9 October 2026

- `p2/storage/cache_cleanup.py`: bounded Windows sharing-lock retries, durable
  pending cleanup and safe exact-path logs for fixed cache filenames.
- `p2/storage/{live_report_cache,report_cache}.py`: shared cleanup and retry integration.
- `p2/demo/engine.py`: separate known protected fill identity from adverse slippage;
  track explicit partial execution through closure without resending the skipped leg.
- `p2/demo/native_groups.py`: release the unused reservation only with no-send proof.
- `p2/recorder.py`, `p2/demo/controller.py`: cleanup retry/status, fill warnings,
  first-cause preservation and `resilient-execution-3` version.
- Services `p2_account_report.py`, `p2_day_report.py`, `p2_exit_comparison.py`:
  warning visibility and refusal to serve/rebuild affected pending-cleanup caches.
- `tests/test_p2_cache_cleanup.py` plus demo/controller/management regression tests:
  real Windows lock, source redaction, restart and continued signal handling.
- `docs/p2_shutdown_repairs_20261009.md`: incident evidence, limits and test commands.

Python paths above are relative to `src/trading_app/` unless prefixed by tests/docs.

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

## Automatic prospective daily review - 26 September 2026

- `src/trading_app/p2/demo/exit_review.py`: mutually exclusive signal cohorts,
  Bangladesh receipt-day accounting, actual net versus matched gross summaries,
  missing-evidence reasons, saved heartbeat validation and escaped report section.
- `src/trading_app/services/p2_exit_comparison.py`: incorporates daily review and
  saved controller health; excludes future receipts. No broker/order calls.
- `tests/test_p2_exit_review.py`:10 new cases; comparison suite adds one future
  receipt regression.35 focused tests passed this turn; no full-suite rerun.

Output remains `data/p2/reports/exit_comparison/index.html` and report.json;
existing privacy invalidation/retention covers the added review. Guide:
[p2_live_exit_comparison.md](p2_live_exit_comparison.md). Phase2.2 reporting slice;
next remains actual Monday collection/review, with no new implementation gate.

## Prospective TP1 exit comparison files - 26 September 2026

- `src/trading_app/p2/demo/exit_comparison.py`: read-only bounded ticks, optional
  native deal timestamps, matched-fill TP1 simulation, gaps/restarts/first-event chronology.
- `p2/demo/native_broker.py`: optional verified fill/close metadata, order requests unchanged.
- `p2/demo/controller.py`: periodic observer outside incoming-order path; status/errors.
- `p2/storage/journal.py`: source-attached comparison persists under deletion/expiry.
- `p2/storage/live_report_cache.py`: managed comparison report invalidation.
- `services/p2_demo_run.py`: automatic attachment and report refresh; same start command.
- `services/p2_exit_comparison.py`: read-only report/CLI, actual versus shadow gross,
  paired totals, UTC receipt/fill/exit times, incomplete/skipped rows.
- `services/p2_account_report.py`: new navigation link.
- `tests/test_p2_exit_comparison.py`:24 synthetic cases, including optional failure
  isolation/no additional orders. Full P2 suite880 passed.
- [p2_live_exit_comparison.md](p2_live_exit_comparison.md): operator guide, tests,
  evidence limitations, full phases/subphases. Abbreviated paths are under src/trading_app.

Private output: `data/p2/reports/exit_comparison/`; derived source state remains in
ignored journal.jsonl. Phase2.1/2.2 observation slice; no actual new trade outcome,
no ML, .env edits or P1 changes. Next: actual Monday comparisons/acceptance evidence.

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

## Replacement implementation files — 25 September 2026

- `src/trading_app/p2/demo/replacement.py`: pure qualified opposite/losing decision,
  projected closing costs and normal new-entry preview.
- `p2/demo/engine.py`: durable close-confirm-flat-revalidate-open transaction;
  duplicate and interrupted reversal protection.
- `p2/demo/native_broker.py`: exact owned position-ticket close, durable intent,
  signed policy/account checks, read-only history confirmation, never blind resend.
- `p2/demo/controller.py`, `run_control.py`: selected mode/status and checked flat
  recovery without replaying the interrupted incoming signal.
- `services/p2_demo_run.py`: signed `adopt-replacement` next-run policy, no connection.
- `p2/demo/signal_audit.py`, `services/p2_account_report.py`,
  `services/p2_demo_acceptance.py`: replacement diagnostics, transaction state and
  configured versus running policy in reports.
- `tests/test_p2_replacement.py`: 27 synthetic native-shape fault/lifecycle tests.
- [p2_replacement_demo.md](p2_replacement_demo.md): exact procedure, operator/test
  commands, evidence limits and complete phase status. All abbreviated code paths
  above are under `src/trading_app/`.

Private runtime replacement approval/engine/native ledgers stay under ignored
`data/p2/demo/owner_demo/`. Full P2 suite:856 passed; no native order sent this task.
This completes the replacement implementation slice of Phase2.1; actual demo
verification and Phase2.2 acceptance remain. No P1 or environment changes.

## VIP full chronology and combined policies — 25 September 2026

- `src/trading_app/p2/shadow/vip_timeline.py`: explicit reply resolution,
  delayed historical provider SL/close requests, server-exit chronology, overlaps.
- `src/trading_app/services/p2_vip_timeline.py`:144 saved-data joint comparisons;
  unknown-management validity checks; per-signal/policy HTML and JSON.
- `src/trading_app/p2/storage/live_report_cache.py`: privacy/retention invalidation
  now includes `vip_timeline`; private publication uses existing recorder lock.
- `tests/test_p2_vip_timeline.py`:15 new chronology, identity, privacy, HTML tests.
- `docs/p2_vip_timeline_protocol.json`: pre-run comparison scope.
- `docs/p2_vip_timeline_analysis.md`: full measured results, commands and phases.
- Ignored `data/p2/reports/vip_timeline/{index.html,report.json,binding.json}`:
 144 summaries,48 detailed10s policy ledgers,513 inspectable signal timelines.
No live trading-engine, parser, .env, dependency, P1 or model changes.

## Full-cohort exit decision study — 25 September 2026

- `src/trading_app/p2/shadow/tp_exit.py`: completed-bar context, causal TP1 features,
  frozen close/hold rules, reaction/server-exit race, paired totals/bins/readiness.
- `src/trading_app/services/p2_tp_exit.py`: saved-input runner, 30 full-cohort policy
  comparisons and aggregate HTML/JSON under ignored `data/p2/reports/tp_exit/`.
- `tests/test_p2_tp_exit.py`: 17 timing, causal feature, uncertainty and report tests.
- `docs/p2_tp_exit_protocol.json`: frozen descriptive hypotheses and bounded ML scope.
- `docs/p2_tp_exit_analysis.md`: actual results, commands, limits and full phase table.
No trading code, raw training export, model weights or new runtime config keys.

## VIP funded comparison — 25 September 2026

- `src/trading_app/p2/shadow/vip_funded.py`: fixed-lot funded event replay, current
  equity SL threshold, loss/margin/reserve gates, opposite and TP1-only alternatives.
- `src/trading_app/services/p2_vip_funded.py`: saved input validation, 90 scenarios,
  aggregate HTML/JSON; no broker/session API calls or execution changes.
- `tests/test_p2_vip_funded.py`: 20 new funded/pending/reversal/chronology tests.
- `docs/p2_vip_funded_protocol.md`: finite comparison frozen before results.
- `docs/p2_vip_funded_analysis.md`: inspected outcomes, commands, limits and full
  phase/subphase accounting. Ignored output `data/p2/reports/vip_funded/` contains
  aggregate report/summary only, not source messages or individual signal exports.

## Complete VIP comparison files — 25 September 2026

- `p2/shadow/vip_opportunities.py`: independent price paths and causal portfolio
  events, pending reservations, opposite replacement and mark-to-market drawdown.
- `services/p2_vip_complete.py`: saved-input runner; independent diagnostics,
  six rules at three delays, monthly/cost/quality checks and aggregate HTML/JSON.
  Both paths above are below `src/trading_app/`.
- `tests/test_p2_vip_opportunities.py` and `tests/test_p2_vip_complete_report.py`:
  17 targeted tests, including 30 seeded path comparisons with existing simulation.
- `docs/p2_vip_complete_protocol.md`: frozen finite comparison/admission rules.
- `docs/p2_vip_complete_analysis.md`: measured results, qualifications and commands.
- Ignored `data/p2/reports/vip_complete/`: aggregate summary and report. Detailed
  private exports use existing source-managed `vip_study` only with writer lock.
No execution module, configuration or P1 change.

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

## VIP USE DOUBLE LOTSIZE and planned tiers — 24 September 2026

Parser 1.4.1 in p2/signals/parser.py adds this owner-reported VIP suffix as metadata
only. test_p2_vip_provider.py checks all 3 suffixes and unchanged 0.01+0.01 execution.
docs/p2_equity_sizing_plan.md records requested equity tiers, per-allocation totals,
implementation assumptions and bounded Phase 2 scope. No tier executor/config yet.
59 focused tests passed; no P1/.env changes.

## VIP/free same-window comparison — 24 September 2026

- src/trading_app/services/p2_provider_comparison.py: bounded cohort, report-only
  sizing-suffix normalization, equal-policy per-provider replay, independent
  outcomes, quote-gap annotations and private HTML/JSON; reuses existing price
  collection/simulation. No order API or execution-setting edits.
- src/trading_app/p2/storage/live_report_cache.py: invalidates this derived report
  on source changes/deletion/retention alongside existing managed reports.
- tests/test_p2_provider_comparison.py:8tests;39focused related tests passed.
- docs/p2_provider_comparison.md: measured results, assumptions and commands.
- Ignored data/p2/market/provider_comparison: saved quote arrays/metadata;
  data/p2/reports/provider_comparison: source-bound report/index/binding.

## VIP provider support — 24 September 2026

- src/trading_app/p2/signals/parser.py: gold-explicit-1.4.0 adds distinct VIP profile;
  unnumbered first TP requires explicit TP2, ambiguity/duplicates stay rejected;
  reviewed DOUBLE LOT suffix is recorded without controlling size. Free profile
  unchanged; existing engine/protocol/ledger reused.
- tests/test_p2_vip_provider.py:9 synthetic tests cover forms, safety, channel
  identity and migration with existing account proof; history cannot become orders.
- .env.example: supported aliases documented; both broker blocks preserved.
  Ignored .env changed only P2_CHANNELS to local VIP mapping.
- docs/p2_vip_switch.md: commands, inspected sample/results and unsupported updates.
- Ignored data/p2/reports/vip_onboarding_summary.json: aggregate source-format
  verification; raw observations/parses stay in retention-managed journal.

## Phase 2 detailed health history — 24 September 2026

- src/trading_app/p2/demo/health_timeline.py: observe classifies saved health,
  add_observation retains minute samples and intervening transitions within a
  50,000 observation bound, summarize_health groups samples and explicit unknown
  gaps without inferring uptime. Account/message content is not copied.
- src/trading_app/services/p2_demo_acceptance.py: persists additive
  health_observations in existing observations.json, renders latest100 groups/gaps
  on the existing page; full timeline remains in report.json. Old healthy counts
  and acceptance criteria remain intact. No broker calls or executor writes.
- tests/test_p2_health_timeline.py:8 tests of category/transition/clock/gap/privacy/
  grouping/bounds and old-file migration, HTML escaping and unchanged execution
  files. Existing28 acceptance tests also passed.
- docs/p2_health_history.md: purpose, measured results, limits and exact commands.

## MT5 account-response recovery — 24 September 2026

- src/trading_app/p2/shadow/quote_capture.py: AccountInfoUnavailable distinguishes
  missing response from wrong identity; check_identity returns the validated
  response and preserves the bound login across outages.
- src/trading_app/p2/demo/native_checks.py and native_broker.py: use validated
  account responses for account facts, equity/loss calculations and initial binding.
- src/trading_app/p2/demo/controller.py: pause_broker/status retry monitoring with
  entries disabled; persist preserves outage receipts/skip decisions without
  later replay. Genuine identity faults and uncertain submissions remain halted.
- tests/test_p2_broker_recovery.py: nine fake-MT5 recovery/identity/order-boundary
  regression tests. Full final P2 suite717 passed.
- docs/p2_demo_operator_guide.md: current recovery meaning, one-instance restart
  steps and WAITING_FOR_MT5 interpretation. No new runtime config keys.

## P2 per-signal execution evidence — 24 September 2026

- `p2/demo/signal_audit.py`: `signal_detail()` builds private chronological rows;
  `realized()` checks verified closed signed broker amounts; safe reason explanations.
- `p2/demo/acceptance.py`: `summarize()` includes timeline for the same retained
  selected initial signals used by existing counts; no additional journal writes.
- `services/p2_demo_acceptance.py`: `render()` adds escaped Dhaka-time decision/
  receipt/execution table; existing single-run/watch commands unchanged.
- `tests/test_p2_demo_acceptance.py`: now 28 tests including timeline, partial and
  pending states, later confirmation, privacy, negative delay and redaction.
- `docs/p2_signal_decision_timeline.md`: actual findings, function purposes, exact
  commands and limits. Ignored acceptance JSON/HTML updated, no new runtime service.

## P2 causal research inputs — 24 September 2026

- `docs/p2_ml_protocol_v2.json`: separate coverage-based split dates and explicit
  causal-input contract; v1 untouched, sample/cost/model criteria retained.
- `src/trading_app/p2/causal_inputs.py`: `minute_bars()` source-time M1 aggregation;
  `FeatureStream.push()` causal features and nonoverlapping original candidates;
  `source_bars()` hashed read, `readiness()` sample bounds, `build()`/`inspect()`
  immutable protocol/source/output bindings and offline persisted dataset.
- `src/trading_app/services/p2_causal_inputs.py`: offline build/inspect CLI and
  content-free diagnostics; no execution/training or broker connection.
- `tests/test_p2_causal_inputs.py`: 15 causality, chronology, bound, integrity,
  missing-label and file-build tests.
- `docs/p2_causal_inputs.md`: actual results, limits, commands and ML closeout.
- Ignored `data/p2/research/hold_replace_v2/`: protocol/manifest plus three split
  `.inputs.jsonl.gz` files; 93,054 records with no labels or model outcomes.
- Ignored `.secrets/p2/causal_inputs.lock`: independent build singleton only.

## P2 independent calendar-price acquisition — 23 September 2026

- `src/trading_app/p2/independent_history.py`: `registered()` checks frozen bounds;
  `claim()` consumes one job; `page_quality()` audits unsorted bid/ask ticks;
  `collect()` commits pages/receipts/hashes/checkpoints; `inspect()` verifies files.
- `src/trading_app/services/p2_independent_history.py`: read-only Exness adapter,
  own-worker timeout/interrupt supervision, download-once and offline inspect CLI.
- `src/trading_app/p2/ml_preparation.py`: recognizes independent acquisition metadata
  and explicitly reports the empty frozen training split without approving training.
- `tests/test_p2_independent_history.py`: 15 resource, chronology, persistence,
  ambiguity, hash, adapter and supervisor regressions; preparation tests now 14.
- `docs/p2_independent_history.md`: actual download/verification results, commands,
  source limitations, finite ML closeout and next work.
- Ignored `data/p2/market/independent_v1/manifest.json` plus 1,460 `.npz` pages:
  21,214,949 broker bid/ask ticks, actual receipts and quality/checkpoint evidence.
- Ignored `.secrets/p2/independent_history.lock`: download singleton only;
  no execution lock/ledger or Telegram files changed.

## P2 bounded ML preparation — 23 September 2026

- `docs/p2_ml_protocol.json`: frozen broker-only question, independent setup/features,
  labels/costs, fixed dates, sample requirements, fit budget and promotion criteria.
- `src/trading_app/p2/ml_preparation.py`: `read_metadata()` bounds reads;
  `inventory()` classifies known P2 metadata without reading ticks/messages/outcomes;
  `prepare()` binds an immutable protocol and writes NOT_READY with missing evidence.
- `src/trading_app/services/p2_ml_preparation.py`: offline CLI, aggregate output and
  content-free error diagnostics. No broker connection or training API.
- `tests/test_p2_ml_preparation.py`: 12 provenance, privacy, persistence, corruption,
  resource-bound, interval, protocol-budget and input-preservation tests.
- `docs/p2_ml_preparation.md`: result, experiment explanation, commands and boundaries.
- Ignored `data/p2/reports/ml_preparation/{protocol.json,report.json}`: registration
  and metadata/readiness report; `.secrets/p2/ml_preparation.lock`: own writer lock.

## P2 operational observation/reporting — 23 September 2026

- `p2/demo/acceptance.py`: pure `healthy_sample`, `add_sample`, `summarize`; observed
  dates/minutes, decision coverage, exact ledger mappings, completed pair counts,
  cost totals, separate legacy results and conservative readiness status.
- `services/p2_demo_acceptance.py`: read-only consistent file snapshots, signed
  phase binding, bounded race retry, JSON/HTML publication, optional 60 s watcher;
  no broker connection, Telegram writes, order APIs or execution-process locks.
- `tests/test_p2_demo_acceptance.py`: 21 counting, integrity, costs, retention,
  redaction, file-read isolation, race, phase binding and watcher-stop regressions.
- `docs/p2_demo_acceptance.md`: owner runbook, real findings, limitations and next step.
- Ignored `data/p2/reports/acceptance/{observations.json,report.json,index.html}`:
  de-identified heartbeat/account samples, current source-derived aggregates/page.
- Ignored `.secrets/p2/acceptance_report.lock` / `acceptance_watch.lock`: independent
  report writer/watcher singleton. No change to demo/process/quotes locks.

## P1 repeated levels and setup states — 22 September 2026

- `src/trading_app/decision_episodes/setup_states.py`: `cluster_levels()` groups
  confirmed pivots using confirmation-time V; `separated_touches()` counts visits
  with spacing/departure; `LevelEvidence.update()` reconstructs asof zone/channel
  history; `SetupMachine.step()` evaluates one side/family; `SetupFrame.push()`
  handles24 independent states and gap resets; `SetupStream.push()` complete frames.
- `src/trading_app/decision_episodes/setup_dataset.py`: `build_setup_dataset()`
  verifies existing bound source, streams immutable monthly setup snapshots and
  reports transitions/missingness; `inspect_setup_dataset()` verifies artifacts.
- `src/trading_app/services/decision_episode_setup_dataset.py`: `main()` build/
  inspect CLI with readable side/family counts and first chronological examples.
- `tests/test_decision_episode_setups.py`:34 synthetic setup/third-touch/causality/
  mirrored-side/precedence/gap/immutability/failure tests.
- `docs/p1_setup_component.md`: formulas, explanation, commands, inspected results.
- `docs/p1_delivery_roadmap.md`: updated Phase1.1–1.2 progress;1.3 outcomes next.

Ignored output root:`data/features/xauusd/decision_episode_setups/`, with monthly
`YYYY-MM.setups.jsonl.gz`, `quality_report.json`, `manifest.json`. One frame row
contains24 states, both scales and sides; composite key checkpoint+timeframe.
No outcome labels, learned score, P&L or automatic execution are supplied here.

## P1 Phase1.1 chart runtime component — 22 September 2026

- `src/trading_app/decision_episodes/chart_features.py`: `Bar` validation;
  `FrameAggregator.push()` complete causal OHLC buckets; `ChartState.push()`
  indicator updates and delayed pivot confirmation; `snapshot()` raw/structure/
  channel-line/RSI-divergence values; `GraphFeatureStream.push()` broad M5 rows.
  No repeated-zone count/setup-state/label implementation is claimed here.
- `src/trading_app/decision_episodes/chart_dataset.py`: `source_chunks()` verifies
  bound M1 metadata/payloads; `iter_bars()` validates records/chronology;
  `build_chart_dataset()` immutable monthly feature-only shards and quality;
  `inspect_chart_dataset()` report/hash verification without raw source reads.
- `src/trading_app/services/decision_episode_chart_dataset.py`: `main()` CLI
  build/inspect, explicit partial/nontraining status, safe errors.
- `tests/test_decision_episode_chart.py`:24 synthetic math/causality/source/
  persistence/failure tests; no real MT5 or P2 needed.
- `docs/p1_chart_component.md`: real result, limitations, commands and examples.
- `docs/p1_delivery_roadmap.md`: six-phase finite plan, subphases and stopping rules.

Generated ignored directory:`data/features/xauusd/decision_episode_chart/` holds
monthly `YYYY-MM.features.jsonl.gz`, `folds.json` (intervals only, not admission),
`quality_report.json`, `manifest.json`. Never treat partial features as model-ready.

## P1 decision-episode build protocol — 22 September 2026

- `decision_episodes/__init__.py`: isolated offline P1 package, no MT5/P2 imports.
- `decision_episodes/specification.py`: `builder_specification()` freezes causal
  graph/setup formulas, label/fidelity rules, schemas, quality and ablations.
- `decision_episodes/protocol.py`: `development_folds()`, `build_protocol()` and
  `validate_protocol()` construct and validate the source-bound chronological lock.
- `decision_episodes/artifacts.py`: `bind_capacity_evidence()` checks only metadata;
  `write_protocol()`/`load_protocol()` implement atomic immutable publication/readback.
- `services/lock_decision_episode_build_protocol.py`: `lock_build_protocol()` and
  `main()` expose offline lock/inspect; no `.env`, trading or P2 dependencies.
- `tests/test_decision_episode_build_protocol.py`:16 offline chronology, provenance,
  tamper, atomic-write, identity and no-payload-access tests.
- `docs/p1_decision_episode_build_protocol.md`: actual artifact/result, plain-English
  purpose, complete file/function map, commands and next builder task.

Code paths above are relative to `src/trading_app/`. Existing P1/P2 code was not
modified. Shared notices describe coordination; no P2 runtime files were touched.

## Quote-refresh and rejection evidence — 22 September 2026

- `p2/demo/quote_guard.py`: bounded current-quote reads and DecisionRejected numeric
  diagnostics; no history substitution, order retry or freshness-limit increase.
- `native_checks.py` / `native_broker.py`: approved execution age, late quote refresh
  after slow account/history queries; stale monitoring stays read-only/nontradable.
- `engine.py`: numeric quote/distance rejection details and post-wait signal deadline.
- `controller.py`: attaches whitelisted quote evidence to source-bound demo_decision;
  journal retention/deletion governs it. `coordinator.py`: rehearsal age binding.
- `tests/test_p2_quote_refresh.py`:8 staleness, recovery, latency, deadline,
  disconnection, duplicate-send and diagnostic-persistence tests.
- `docs/p2_quote_refresh_repair.md`: incident evidence, uncertainty and restart steps.
- Ignored `data/p2/reports/missed_signal_quotes_20260922.json`: two bounded read-only
  broker-history windows, explicitly not the original runtime quote or fill evidence.

## Native pending lifecycle — 22 September 2026

- `p2/demo/pending.py`: fixed PENDING_V1 geometry, native LIMIT request construction,
  combined broker risk/margin checks and evidence predicates; no sends.
- `p2/demo/engine.py`: pending reservation, eligible unfilled replacement, durable
  cancellation and restart states; fills block replacement.
- `p2/demo/native_broker.py`: exact-ticket live/history evidence, bounded late-fill
  lookup, protected pending placement and durable REMOVE; no blind retries.
- `p2/demo/native_checks.py`, `coordinator.py`: read-only LIMIT rehearsal checks.
- `p2/demo/controller.py`: fresh linked cancellation, policy/count status; no reversal.
- `p2/demo/run_control.py`: verified terminal pending/partial recovery without reset.
- `services/p2_demo_run.py`: signed additive pending policy activation on owner startup.
- `services/p2_pending_check.py`: bounded read-only broker capability command; no ledger writes/orders.
- `services/p2_account_report.py`: pending policy/count displayed in existing account page.
- `tests/test_p2_pending_native.py`:31 native-shaped/controller/lifecycle/failure regressions.
- `docs/p2_native_pending.md`: current instructions, findings, failures and Phase2 next step.
- Ignored `data/p2/demo/owner_demo/pending_approval.json`: signed policy, existing settings
  binding; `data/p2/reports/pending_check.json`: sanitized read-only capability report.

## Pending-entry replay files — 22 September 2026

Under `src/trading_app/`:
- `p2/shadow/day_audit.py`: optional pending reservation/activation/expiry/cancel
  state in the shared offline replay; existing default market-only policy retained.
- `p2/shadow/pending_study.py`: fixed near/far x1h/4h grid and independent cases.
- `services/p2_pending_study.py`: retained-cohort inventory plus saved-data CLI.
- `services/p2_day_audit.py`: linked-cancel chronology and pending comparison tables
  in the existing source-bound report, with existing deletion/retention guards.
Other files: `tests/test_p2_pending_study.py` (16 regressions) and
`docs/p2_pending_entry_plan.md` (results, proposal, commands, next native package).

## Finite roadmap — 21 September 2026

`docs/p2_delivery_roadmap.md` defines nine delivery phases, separate operational
and ML completion points, bounded model fits/observation windows, phase exit
criteria, parallel hosting progression, and the P1 findings handoff. Existing
operator commands remain unchanged; this is a documentation-only update.

## Automatic daily report files — 21 September 2026

- `services/p2_day_report.py` (under `src/trading_app/`): separate read-only
  loopback HTTP page, automatic refresh worker, date rollover, safe errors and
  retained-source validation; no execution or Telegram collection endpoints.
- `services/p2_day_audit.py`: reusable `build` without the controller lock,
  incremental history overlap replacement, dynamic receipt counts/outcome summary.
  Existing `run` still publishes a one-off static report with its original lock.
- `tests/test_p2_day_report.py`:11 additional HTTP, privacy, rollover, failure,
  lock-isolation, outcome-count and incremental-collection regressions.
- `docs/p2_automatic_report.md`: owner commands, capabilities/limits and checks.
- Ignored `.secrets/p2/day_report.lock` and `day_audit.lock`: reporter singleton
  and analysis/cache ownership; independent of demo/recorder process.lock.

## Daily audit files — 21 September 2026

- `src/trading_app/p2/shadow/day_audit.py`: `simulate` reuses deterministic risk
  checks for chronological hypothetical portfolios; `pending_paths` separates
  pending-entry quote touches from unsupported executable orders.
- `src/trading_app/services/p2_day_audit.py`: read-only journal snapshot, retained
  signal selection, bounded MT5 history download, scenario replay and HTML charts.
- `src/trading_app/p2/storage/live_report_cache.py`: also invalidates the daily
  report on source changes/deletion; embedded charts share report lifetime.
- `tests/test_p2_day_audit.py`: 15 chronology, timing, policy and privacy regressions.
- `docs/p2_daily_audit.md`: measured 21 September findings, assumptions, commands
  and the next pending-entry comparison/parallel research plan.
- Ignored `data/p2/market/day_audit/YYYY-MM-DD/`: broker ticks and collection metadata.
- Ignored `data/p2/reports/day_audit/`: report.json, source binding and index.html
  with eight embedded charts; no separate image survives privacy invalidation.

## Fill-confirmation repair — 21 September 2026

Source paths below are under src/trading_app/:
- p2/demo/native_broker.py: exact-order bounded history fallback, verified position
  lookup, read-only confirmation retries, preserved initial lookup diagnostics.
- p2/demo/run_control.py: closed partial-pair recovery with exact ledger mapping,
  no missing-leg resend, preserved losses and updated account metrics.
- p2/demo/engine.py: preserve reviewed PARTIAL_PAIR_CLOSED settlement on restart.
- services/p2_demo_run.py: recovered financial status and actionable halt message.
- tests/test_p2_fill_confirmation.py: nine failure/recovery regressions; existing
  native fixture supports documented interval and keyword history signatures.

## Parser suffix and durable diagnostics — 18 September 2026

- p2/signals/parser.py: reviewed DOUBLE LOTSIZE suffix metadata; fixed owner lots unchanged.
- p2/storage/diagnostics.py: content-free independent append-only per-process error logs,
  runtime file/operation and causal OS details, rotation and stderr fallback.
- p2/storage/journal.py: atomic_json annotates/logs file errors; status_json tolerates
  exhausted PermissionError only for display snapshots, never financial commits.
- p2/recorder.py: operation/error history, optional unlimited reconnects with bounded
  backoff and reset on recovery. p2/demo/run_control.py selects that policy for continuous.
- p2/demo/controller.py: status-only writes, reconnect visibility and fault logging.
- services/p2_demo_run.py: session/command/report errors use persistent diagnostics.
- tests/test_p2_diagnostics.py plus parser/recorder/controller regression: seven new
  cases; full546 pass. Source modules are under src/trading_app/.

## Windows atomic replacement fix — 18 September 2026

`src/trading_app/p2/storage/journal.py`: replace_with_retry() preserves atomic
JSON commits through transient Windows PermissionError; bounded retry, no target
delete/truncate and no swallowed permanent fault. `services/p2_demo_run.py` under
src/trading_app: precise relative stack locations and numeric OS/Windows codes.
`tests/test_p2_atomic_replace.py`: transient/permanent/nonpermission fault tests
and real Win32 file-handle sharing denial/release. Four new tests; full P2 539 pass.

## Startup exception diagnostics — 18 September 2026

`services/p2_demo_run.py` (under src/trading_app): failure_diagnostics() records
exception class and repository-relative stack locations, excluding exception text
and locals. `tests/test_p2_demo_controller.py` checks locations/type are available
without leaking private error text or temporary paths. Twenty controller tests
passed. Operator guide explains generic P2_DEMO_SHADOW_FAILED and checked recovery.

## Opposite-signal review artifacts — 18 September 2026

- `docs/p2_opposite_signal_review.md`: evidence, conditional four-case comparison,
  unchanged execution policy and commands.
- Ignored `data/p2/reports/opposite_signals/`: HTML/JSON and source binding from
  the bounded saved-data analysis; no new service/collection command added.
- `src/trading_app/p2/storage/live_report_cache.py`: invalidates that report on
  source changes/privacy deletion.
- `tests/test_p2_opposite_report_privacy.py`: two passing invalidation tests.

No order-closing/reversal functions or changed execution settings in this task.

## Continuous demo files — 18 September 2026

- `src/trading_app/p2/demo/run_control.py`: cooperative async supervisor and
  conservative read-only, flat-account recovery; preserves uncertain-order halts.
- `services/p2_demo_run.py`: default continuous launcher, stop request, resume,
  Ctrl+C cleanup, watchdog and periodic report rebuild (under src/trading_app).
- `p2/demo/controller.py`: optional session deadline, bounded per-signal permits,
  stop guards, accurate eligibility status and retained per-revision decisions.
- `p2/demo/engine.py`, `native_broker.py`, `native_checks.py`: monitoring can use
  stale quotes while order entry still requires fresh quotes (under src/trading_app).
- `p2/storage/journal.py`: first demo decision retained with deletable source.
- `services/p2_account_report.py`: duration/heartbeat/stop/eligibility display;
  newer account inspection wins over an older controller snapshot.
- `tests/test_p2_demo_continuous.py`: 16 fake-native/supervisor/recovery tests.
- `docs/p2_demo_operator_guide.md`: current owner start/stop/report/Monday guide.
- Ignored `data/p2/demo/owner_demo/stop_request.json`: graceful stop request;
  `data/p2/reports/demo_restart.json`: latest checked-recovery result.

No Windows autostart, VPS or multi-account execution added. No .env edits.

## Entry-distance comparison files — 18 September 2026

- `p2/shadow/entry_distance.py`: flat/percentage grid, midpoint conversion,
  exact first-attempt acceptance-mask reuse, extra-entry outcome summaries.
- `p2/shadow/entry_delay.py`: records simulated/possible entry presence.
- `services/p2_entry_delay.py`: `--entry-grid --delay 60` and six-cap HTML/JSON.
- `p2/storage/live_report_cache.py`: privacy/source invalidation for this report.
- `tests/test_p2_entry_distance.py`: nine offline tests, including direct replay
  equivalence and complete fake service/report generation.
- `docs/p2_entry_distance_comparison.md`: experiment, measured results, commands.
- Ignored `data/p2/reports/entry_distance/`: saved report, HTML and source binding.

Python module paths above are relative to `src/trading_app/`. No trading settings
changed. 21 focused entry tests passed; the real comparison has 127/139 sources.

## Delivery/revision correction files — 18 September 2026

p2/shadow/entry_delay.py and services/p2_entry_delay.py: six fixed delay audit,
prior barrier diagnostics, immutable retained-cohort validation and local report.
storage/live_report_cache.py: delay report privacy invalidation. demo/engine.py:
separate publication/processing deadlines. demo/coordinator.py conflicting_revision:
parsed contract equality; controller.py: uses equality for proof/execution.
telegram_gateway/telethon_source.py: reconnect source-time boundary. p2_demo_run.py:
guarded timing-only migration before any execution; preserves signed approval and
account/loss anchor. p2_demo.py/p2_account_report.py: corrected default/labels.
test_p2_entry_delay.py and demo/recorder tests cover minute-delayed entry, ambiguity,
privacy, equivalent/changed edits, backlog, processing age and migration guards.
[Measured results](p2_entry_delay_correction.md).

## Approved demo controller files — 18 September 2026

p2/demo/controller.py: signed consent, account binding, retained fresh-rehearsal
proof, durable execution engine dispatch, periodic reconciliation and status.
services/p2_demo_run.py: approve/run/status/stop, single-writer locks, bounded
worker/watchdog and report refresh. native_broker.py: rechecks controller guard
before native sends. native_checks.py: bounded real-time wait for small future
quote timestamps; original clocks retained, no negative age accepted.
p2_account_report.py: approved settings, controller heartbeat/mode/attempts/costs.
tests/test_p2_demo_controller.py: 17 synthetic controller/fault/clock tests;
test_p2_account_report.py adds approval/controller escaping test. Full P2: 494 pass.
[Operational guide](p2_demo_controller.md). Existing P1 files remain untouched.

## Native demo adapter files - 18 September 2026

p2/demo/native_broker.py: explicit disarmed demo adapter, permit/account/intent
checks, at-most-once send attempts, stable position/deal evidence, persistent loss
budget. engine.py: carries source expiry and prepares both native request plans.
services/p2_demo_account.py: bounded read-only inspection and scoped reconciliation.
p2_account_report.py: observed balance and tracked signed cost fields.
tests/test_p2_native_broker.py: 21 fake-native lifecycle/failure/inspection tests;
recorder AST guard permits order_send only inside the explicit demo adapter.
[p2_native_demo.md](p2_native_demo.md): current commands, evidence and remaining work.

## Local owner report page - 18 September 2026

services/p2_account_report.py: saved() bounds JSON input; render() whitelists and
escapes display fields; build() writes the local HTML atomically under a report
lock. tests/test_p2_account_report.py: missing/invalid inputs, escaping/private
field exclusion and repeated generation. docs/p2_account_report.md: page commands
and limitations. Future account isolation/billing boundaries documented in
 deployment_and_multiuser_plan.md; neither is implemented by this page.

## Native request checks and live coordinator - 18 September 2026

p2/demo/native_checks.py: native read-only account/quote/exposure snapshot and
combined margin/SL-risk calculations plus two order_check calls. demo/coordinator.py:
ShadowRecorder links new live receipts to candidate/plans and saves decisions.
storage/journal.py save_demo_check: first decision retained/scrubbed with its source.
services/p2_demo_shadow.py: bounded foreground run/status, writer locks and watchdog.
tests/test_p2_demo_shadow.py: native/arrival/privacy fault fixtures. Guide:
[p2_demo_shadow.md](p2_demo_shadow.md). Actual submission remains unimplemented.

## P2 demo-core files — 17 September 2026

p2/demo/engine.py: freshness, deterministic risk, durable intent, duplicate and
restart reconciliation, persistent stop. demo/fake.py: invented broker faults.
services/p2_demo.py: unapproved proposal and bounded read-only MT5 preflight.
tests/test_p2_demo.py: fifteen tests. Native submission/coordinator remain pending.
[Functions, evidence and commands](p2_demo_core.md).

## Fixed Exness stop-study files — 17 September 2026

p2/shadow/stop_study.py selects, collects and compares fixed signal windows;
stop_study_report.py renders the managed timing table. services/p2_stop_study.py
adds freeze/collect/report with bounded workers and source guards. Historical
replay adds an explicit stop policy; live_report_cache scrubs study reports.
tests/test_p2_stop_study.py adds eleven tests. [Guide](p2_stop_study.md).

## Exness historical batches — 16 September 2026

p2/shadow/exness_history.py reads bounded batches, preserves actual receipt and
raw conflicts, summarizes dates/quality and verifies stored hashes.
services/p2_exness_check.py selects count/range and bounded historical dates;
tests/test_p2_exness_history.py adds seven tests. Raw batches remain ignored under
data/p2/market/exness_probes. [Guide and evidence](p2_exness_history.md).

## P2 additions (6 September 2026)

All P2 domain code is under `src/trading_app/p2/`, within the existing package.

| File | Responsibility |
| --- | --- |
| `docs/p2_plan.md` | Agreed architecture, phases, provider policy, data terms, future deployment/integration. |
| `docs/p2_handoff.md` | Exact current state, P1 checkpoint, tests, run instructions and recorder acceptance. |
| `docs/p2_start_prompt.md` | Complete copyable continuation prompt for the new P2 chat. |
| `p2/__init__.py` | Package scope; imports have no connection side effects. |
| `p2/schemas.py` | `MessageObservation`, `CaptureMode`, `MessageEventKind`; identity and timestamp validation. |
| `p2/collection.py` | `read_allowed_batch()` filters explicit chat IDs and retains revisions in order. |
| `p2/telegram_gateway/__init__.py` | Adapter namespace; no real adapter installed. |
| `p2/telegram_gateway/interface.py` | `TelegramObservationSource.poll()` receive-only batch interface. |
| `p2/telegram_gateway/fake.py` | `FakeTelegramSource.poll()` supplies a finite synthetic batch. |
| `p2/storage/__init__.py` | Reserved persistence package; no journal/checkpoint implementation yet. |
| `p2/signals/__init__.py` | Reserved deterministic parser/lifecycle package. |
| `p2/shadow/__init__.py` | Reserved broker-price replay/provider-report package. |
| `src/trading_app/services/p2_selftest.py` | `run_selftest()`/`main()` run the offline example. |
| `tests/test_p2_scaffold.py` | Seven behavioral tests without MT5/Telegram. |
| `.gitignore` | Adds `.secrets/`, session files and TDLib directory protection. |

`p2/...` paths in this table are relative to `src/trading_app/`. Existing shared
MT5/data/research modules are unchanged. Runtime P2 paths are planned under
ignored `data/p2/` and `.secrets/p2/`; no private content is tracked.

This document explains what each project file is responsible for. It should be
updated whenever new modules, scripts, tests, or operational files are added.

### `docs/current_project_handoff.md`

The continuation document for a new chat. It records the objective, safety
limits, architecture, completed implementations, verified versus pending
artifacts, important functions, working-tree state, current operator action,
and exact next implementation.

Generated folders such as `venv/`, `data/`, `logs/`, `__pycache__/`, and build
artifacts are intentionally excluded from this map.

## Root files

### `AGENTS.md`

Codex operating instructions for this repository. It defines the project goal,
safety rules, implementation order, and guardrails such as no live trading, no
paid data, no secrets in Git, and XAUUSD-first development.

### `README.md`

General project-facing introduction. This file is user-maintained right now and
was not changed by the MT5 recorder implementation.

### `.env.example`

Safe example configuration file. It shows which local settings can be placed in
`.env`, including:

- collection mode;
- canonical symbol;
- broker-specific symbol;
- broker name/server labels;
- local data/log directories;
- read-only MT5 enable flag;
- optional MT5 terminal path;
- stale-tick threshold.

It must not contain broker login credentials, account numbers, passwords, API
tokens, or investor passwords.

### `.gitignore`

Keeps local-only files out of Git, including virtual environments, `.env`, data,
logs, databases, model artifacts, and MT5 runtime files.

### `pyproject.toml`

Python package configuration. It defines the package name, Python version,
package layout, test settings, lint settings, and optional dependencies.

Relevant optional dependency groups:

- `dev`: test/lint tools;
- `mt5`: the `MetaTrader5` Python package for read-only local terminal access;
- `ml`: NumPy for the auditable offline logistic baseline.

## Documentation files

### `docs/trading_system_blueprint.tex`

Authoritative product and engineering specification for the trading system.
Implementation choices should follow this document unless the user approves a
design change.

### `docs/trading_system_blueprint.pdf`

Rendered PDF version of the blueprint.

### `docs/trading_system_blueprint.aux`

LaTeX-generated auxiliary file for the blueprint.

### `docs/trading_system_blueprint.out`

LaTeX-generated outline/bookmark metadata for the blueprint.

### `docs/trading_system_blueprint.toc`

LaTeX-generated table-of-contents file for the blueprint.

### `docs/trading_system_blueprint.synctex.gz`

LaTeX-generated source synchronization file.

### `docs/codex_setup.md`

Local Codex/Windows setup notes. This file is user-maintained right now and was
not changed by the MT5 recorder implementation.

### `docs/deployment_and_multiuser_plan.md`

Planning document for future deployment and multi-user operation. This is not
active implementation yet.

### `docs/project_layout_and_git.md`

Repository layout and Git workflow planning document.

### `docs/project_file_map.md`

This file. It explains the purpose of each tracked project file.

### `docs/project_commands.md`

Command reference for setup, tests, config checks, MT5 recorder usage, saved
data inspection, and Git status checks.

### `docs/xauusd_research_plan.md`

Current plain-language XAUUSD research plan. It records that the five one-hour
mean-reversion experiment is engineering-only, retires its narrow prospective
protocol as a promotion gate, preserves mean reversion as a properly scaled
baseline/feature family, and defines the two-year-first/five-year-capable data,
walk-forward, simple-ML, tick-confirmation, news, shadow, and demo sequence.

## Python package: `src/trading_app/`

### `src/trading_app/__init__.py`

Marks `trading_app` as the main Python package and exposes basic package
metadata.

### `src/trading_app/config.py`

Loads and validates local configuration from `.env` and environment variables.

Key objects:

- `AppMode`: allowed safe operating modes.
- `Settings`: validated config object.
- `HistoryOffsetMode`: selects fixed historical normalization or ICMarkets
  GMT+2/GMT+3 US-daylight-saving normalization;
- `load_settings()`: reads `.env` and returns `Settings`.

Important behavior:

- only demo account type is allowed;
- credentials are not modeled;
- `TRADE_AI_ALLOW_REAL_MT5=true` enables only read-only MT5 data collection;
- `TRADE_AI_MT5_MAX_TICK_AGE_SECONDS` controls stale-tick rejection.
- `TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS` normalizes a broker's historical
  server clock to canonical UTC. Current measured values are `3` for ICMarkets
  and `0` for Exness.

### `src/trading_app/schemas.py`

Typed data contracts shared across the project.

Key objects:

- `CanonicalSymbol`: currently defines `XAUUSD`, `BTCUSD`, and `ETHUSD`, but
  implementation is still XAUUSD-first;
- `SymbolSpecification`: broker-observed contract/symbol settings;
- `MarketTick`: bid/ask tick with event and local arrival timestamps;
- `SourceTimestampStatus`: whether the source timestamp is trusted, missing, or
  adjusted because it was in the future;
- `SpreadObservation`: calculated spread and tick age;
- `BrokerScorecardRow`: one broker measurement row;
- `DecisionLog`: future auditable model/rule decision shell with no execution
  authority.

### `src/trading_app/api/__init__.py`

Reserved package for a future API layer. No FastAPI or dashboard is implemented
yet.

### `src/trading_app/core/__init__.py`

Reserved package for future core trading logic such as deterministic risk rules,
signal types, and decision contracts. No trading execution is implemented here.

### `src/trading_app/services/__init__.py`

Service-layer package marker. Services coordinate configuration, gateways,
storage, and workflows.

### `src/trading_app/services/mt5_recorder.py`

One-shot read-only XAUUSD MT5 recorder.

Key objects/functions:

- `RecorderResult`: output path, spread summary, and collection run ID for one
  saved observation;
- `RecorderLoopSummary`: attempts/written/failure counters from a controlled
  recorder loop, including the collection run ID;
- `XAUUSDSnapshotRecorder.collect_once()`: reads symbol info and latest tick,
  calculates spread, and appends one JSONL observation;
- `build_real_xauusd_gateway()`: creates the real read-only MT5 gateway from
  settings;
- `run_once()`: executes one safe XAUUSD collection cycle;
- `run_loop()`: executes repeated read-only XAUUSD collection with a fixed
  interval, optional sample limit, safe failure counters, and graceful Ctrl+C
  handling;
- `_build_collection_run_id()`: creates an auto run ID from start time, broker,
  symbol, and collection mode when `--run-id` is not supplied;
- `main()`: command-line entrypoint used by
  `python -m trading_app.services.mt5_recorder --once` and
  `python -m trading_app.services.mt5_recorder --loop`.

Important behavior:

- XAUUSD only;
- demo-only;
- writes to `data/raw/mt5/xauusd/YYYY-MM-DD.jsonl`;
- saves `collection_run_id`, `collection_mode`, and `collection_started_at` in
  each new row;
- supports explicit `--run-id` for clean broker comparisons;
- loop mode can stop after `--samples N` or when the user presses Ctrl+C;
- loop mode counts safe sample failures without submitting trades;
- does not submit orders;
- does not contain buy/sell/close/modify functions.

## MT5 gateway package

### `src/trading_app/mt5_gateway/__init__.py`

Exports the read-only gateway interfaces, fake gateway, real gateway, and safe
MT5 error types.

### `src/trading_app/mt5_gateway/interface.py`

Defines the minimal read-only gateway protocol.

Key object:

- `MT5MarketDataGateway`

Methods:

- `get_symbol_specification()`;
- `get_latest_tick()`.

Order submission is intentionally absent.

### `src/trading_app/mt5_gateway/fake.py`

Deterministic in-memory fake MT5 gateway for tests and local development.

Key object:

- `FakeMT5Gateway`

It returns configured symbol specifications and ticks. It has no order methods.

### `src/trading_app/mt5_gateway/real.py`

Isolated read-only adapter around the local `MetaTrader5` Python package.

Key objects/functions:

- `MT5ReadOnlyGateway.initialize()`: connects to the local MT5 terminal;
- `MT5ReadOnlyGateway.close()`: closes the MT5 module connection;
- `MT5ReadOnlyGateway.get_symbol_specification()`: reads broker symbol settings;
- `MT5ReadOnlyGateway.get_latest_tick()`: reads latest bid/ask and rejects stale
  ticks;
- `_tick_source_event_time()`: converts raw MT5 `time_msc` / `time` fields into
  a source timestamp when available;
- `_trusted_event_time()`: chooses the event timestamp used by the app. If MT5
  reports a future broker/server timestamp, the app records the raw source time
  but uses local receive time as the trusted event time;
- `_tick_source_time_raw()`: saves raw MT5 timestamp fields for later auditing;
- `MT5UnavailableError`: MT5 terminal/package unavailable;
- `MT5DemoAccountRequiredError`: MT5 reported a non-demo account;
- `MT5SymbolMissingError`: configured broker symbol is missing/unselectable;
- `MT5StaleTickError`: latest tick is older than the configured threshold.

Important behavior:

- imports `MetaTrader5` lazily;
- supports only XAUUSD for the real reader;
- verifies demo account if account info is available;
- preserves raw MT5 timestamp fields in saved rows;
- avoids trusting future MT5/server timestamps as canonical event time;
- does not expose `order_send` or any order-management method.

## Broker scorecard package

### `src/trading_app/broker_scorecard/__init__.py`

Public exports for broker scorecard helpers.

### `src/trading_app/broker_scorecard/collector.py`

Builds one broker scorecard row from a read-only gateway.

Key object:

- `BrokerScorecardCollector`

It reads symbol specification and latest tick through the gateway, calculates a
spread observation, and produces a `BrokerScorecardRow`.

### `src/trading_app/broker_scorecard/models.py`

Small scorecard-facing model export module.

### `src/trading_app/broker_scorecard/report.py`

Spread summary/report helpers.

Key objects/functions:

- `SpreadSummary`;
- `MT5SpreadRecord`;
- `BrokerSpreadReport`;
- `summarize_spreads()`;
- `load_mt5_spread_records()`;
- `filter_records_by_received_time()`;
- `filter_records_by_run_id()`;
- `has_real_broker_labels()`;
- `summarize_mt5_spread_records()`;
- `summarize_mt5_jsonl()`.

The JSONL report helpers read saved MT5 recorder rows and summarize spreads by
broker/server/symbol. They can filter by received-at time, filter by
`collection_run_id`, group by run, and exclude old placeholder broker labels.
They do not connect to MT5 and do not place trades.

### `src/trading_app/services/broker_scorecard_report.py`

Command-line broker comparison report for saved XAUUSD MT5 JSONL observations.

Key objects/functions:

- `main()`: command-line entrypoint used by
  `python -m trading_app.services.broker_scorecard_report`;
- `format_report_table()`: formats spread summary rows as a plain text table;
- `format_symbol_details()`: formats latest symbol specification details;

Important behavior:

- reads local JSONL files only;
- compares brokers by saved spread observations;
- can include symbol specification details;
- can exclude placeholder rows from early setup tests;
- can filter by received-at time window with `--from` and `--to`;
- can filter with `--run-id`;
- can group with `--by-run`;
- does not connect to MT5;
- does not submit orders.

## Data storage package

### `src/trading_app/data_storage/__init__.py`

Public exports for storage path helpers.

### `src/trading_app/data_storage/paths.py`

Defines local storage paths.

Key object:

- `StoragePaths`

Important paths:

- `raw`;
- `normalized`;
- `scorecards`.

### `src/trading_app/data_storage/quality.py`

Data-quality summaries for saved read-only MT5 observations.

Key objects/functions:

- `MT5DataQualityReport`: one quality summary per broker/server/symbol, or per
  broker/server/symbol/run when grouped by run;
- `summarize_mt5_record_quality()`: computes sample counts, estimated missing
  samples, gap stats, duplicate timestamps, timestamp status counts, max tick
  age, source-time offset, and spread min/max. It can also group by
  `collection_run_id`.

Important behavior:

- works from already-saved JSONL records;
- does not connect to MT5;
- does not place trades;
- helps decide whether a broker comparison window is clean enough to trust.

### `src/trading_app/services/data_quality_report.py`

Command-line data-quality report for saved XAUUSD MT5 JSONL observations.

Key objects/functions:

- `main()`: command-line entrypoint used by
  `python -m trading_app.services.data_quality_report`;
- `format_quality_table()`: formats quality summaries as a plain text table.

Important behavior:

- reads local JSONL files only;
- supports `--exclude-unlabeled`;
- supports `--from` and `--to` received-at time filters;
- supports `--run-id`;
- supports `--by-run`;
- supports `--expected-interval-seconds`;
- reports collection gaps and timestamp quality;
- does not connect to MT5;
- does not submit orders.

## Tests

### `tests/__init__.py`

Marks the tests directory as a Python package.

### `tests/fixtures.py`

Reusable fake XAUUSD symbol specification and fake XAUUSD tick fixtures.

### `tests/test_config.py`

Tests safe configuration loading and validation.

Coverage includes:

- safe defaults;
- environment overrides;
- read-only real MT5 flag;
- demo-only account type;
- positive stale-tick threshold.

### `tests/test_schemas.py`

Tests shared schema validation and spread calculation.

Coverage includes:

- crossed-market rejection;
- timezone-aware timestamp requirement;
- spread points using broker point size.

### `tests/test_fake_mt5_gateway.py`

Tests the in-memory fake MT5 gateway.

Coverage includes:

- configured fake responses;
- unknown symbol errors;
- no order submission method.

### `tests/test_real_mt5_gateway.py`

Tests the real MT5 gateway using a mocked MT5 module.

Coverage includes:

- initialization failure;
- non-demo account rejection;
- missing symbol rejection;
- stale tick rejection;
- future source timestamp adjustment;
- XAUUSD-only restriction;
- no `order_send` method.

These tests do not require the real MT5 terminal.

### `tests/test_mt5_recorder.py`

Tests the one-shot XAUUSD recorder using fake gateway responses.

Coverage includes:

- writing a JSONL observation;
- saving collection run metadata;
- collecting multiple loop samples;
- preserving one run ID across loop rows;
- continuing after safe loop sample failures;
- returning a graceful Ctrl+C summary;
- XAUUSD-only guard;
- requiring explicit read-only MT5 enable flag when using the real gateway.

### `tests/test_broker_scorecard.py`

Tests broker scorecard collection and spread summary logic.

Coverage includes:

- building rows from fake MT5 responses;
- demo-only scorecard guard;
- required spread percentiles.

### `tests/test_broker_scorecard_report.py`

Tests JSONL broker comparison reports from fake saved rows.

Coverage includes:

- grouping by broker/server/symbol;
- spread summary values;
- summary table formatting;
- symbol detail table formatting;
- filtering placeholder broker labels;
- filtering by received-at time window;
- filtering and grouping by collection run ID.

### `tests/test_data_quality_report.py`

Tests data-quality summaries from fake saved MT5 JSONL rows.

Coverage includes:

- expected-vs-observed sample counts;
- missing sample estimates;
- gap detection;
- timestamp status counts;
- max tick age;
- max source-time offset;
- quality table formatting;
- grouping quality reports by collection run ID.

## Historical XAUUSD collection files

### `src/trading_app/schemas.py`

New historical schemas:

- `HistoricalMarketTick` represents one broker tick downloaded from an MT5
  historical range. Its `retrieved_at` field is explicitly the later download
  time, not the original live arrival time.
- `MarketBar` represents one validated broker OHLC bar with timeframe, UTC start
  time, tick volume, broker spread points, and real volume.

### `src/trading_app/mt5_gateway/interface.py`

The read-only gateway contract now also defines:

- `get_ticks_range()` for a start-inclusive, end-exclusive tick window;
- `get_bars_range()` for a matching OHLC bar window.

There are still no order, position, or account-mutation methods.

### `src/trading_app/mt5_gateway/real.py`

New read-only functions:

- `MT5ReadOnlyGateway.get_ticks_range()` calls MT5 `copy_ticks_range` with
  `COPY_TICKS_ALL`, applies the configured historical clock offset, and
  converts rows into canonical-UTC `HistoricalMarketTick` objects;
- `MT5ReadOnlyGateway.get_bars_range()` calls MT5 `copy_rates_range` for M1 bars
  with the same offset and converts rows into canonical-UTC `MarketBar` objects;
- `icmarkets_us_dst_history_offset()` applies ICMarkets GMT+2/GMT+3 seasonal
  server time using the documented US daylight-saving boundaries;
- `_validated_history_range()` requires timezone-aware ordered timestamps;
- `_historical_tick_from_row()` and `_bar_from_row()` validate raw MT5 rows;
- `MT5HistoryUnavailableError` reports missing/failed history safely.

No order API was added.

### `src/trading_app/mt5_gateway/fake.py`

`FakeMT5Gateway.get_ticks_range()` and `get_bars_range()` return deterministic
in-memory history for tests without MT5 or broker access.

### `src/trading_app/data_storage/history.py`

Historical storage and analysis functions:

- `summarize_historical_data()` calculates tick/bar coverage, gap counts,
  duplicate tick rows, and spread p50/p90/p99/maximum;
- `write_historical_run()` atomically writes `ticks.jsonl`, `bars_m1.jsonl`, and
  `manifest.json` into a unique immutable run directory and records the applied
  historical clock offset;
- `load_historical_manifests()` reads saved manifests for later comparison;
- `HistoricalQualitySummary` and `HistoricalRunManifest` carry typed results.

An existing run ID is never overwritten.

### `src/trading_app/data_storage/bar_history.py`

Large bars-only dataset storage and quality contracts:

- `summarize_bar_chunk()` detects duplicate timestamps, source ordering
  regressions, rows outside the requested range, and observed gaps without
  pretending to know closed-market minutes;
- `prepare_dataset_request()` creates one immutable request contract and rejects
  reuse of a dataset ID with different dates, broker, offset, or chunk size;
- `write_bar_chunk()` atomically stores sorted native M1 JSONL rows, symbol
  specification, quality metadata, and a SHA-256 content hash;
- `load_bar_chunk_result()` verifies the saved file and hash before a resumable
  run skips it;
- `write_summary_report()` writes immutable availability probes and refreshable
  derived collection-progress reports;
- `BarHistorySummary` reports coverage, counts, statuses, and a conservative
  JSONL storage estimate.

No tick or order interface is present in this module.

### `src/trading_app/data_storage/derived_bars.py`

Hash-verified source loading and immutable derived-bar storage:

- `discover_m1_chunk_manifests()` finds ordered source chunks under one dataset;
- `load_verified_m1_chunk()` verifies source quality, JSONL SHA-256, row count,
  provenance fields, and typed M1 values;
- `prepare_derivation_request()` locks the source request hash, target
  timeframes, alignment, missing-bucket policy, and spread aggregation policy;
- `write_derived_chunk()` atomically stores target timeframes plus hashes and
  completeness counts;
- `verify_existing_derived_chunk()` prevents resume from skipping stale,
  missing, or modified outputs.

### `src/trading_app/data_storage/derived_quality.py`

Dataset-level derived-bar quality gate:

- `audit_derived_bar_dataset()` verifies source-request provenance, all source
  and derived hashes, source/derived chunk parity, per-file row counts, UTC
  alignment, chronology, duplicate timestamps, and complete M1 source counts;
- `TimeframeQuality` reports per-timeframe bar/incomplete counts, completeness
  ratio, coverage bounds, and every structural failure counter;
- `write_derived_quality_report()` atomically refreshes the reproducible JSON
  audit beside the immutable derived dataset.

### `src/trading_app/research/bar_resampling.py`

Pure deterministic transformation logic:

- `SUPPORTED_TIMEFRAMES` defines M3, M5, M10, M15, M30, M45, H1, and H4;
- `resample_complete_m1_bars()` groups M1 rows into UTC-epoch-aligned buckets,
  writes only buckets containing every expected minute, and reports incomplete
  buckets/source rows;
- `_aggregate()` uses first open, maximum high, minimum low, last close, summed
  volume, and maximum source spread points;
- `DerivedMarketBar` records exact source/expected M1 counts.

D1 is deliberately excluded until broker session and holiday completeness is
defined.

### `src/trading_app/research/native_bar_comparison.py`

Read-only native timeframe verification logic:

- `NATIVE_TIMEFRAME_MINUTES` lists MT5-native comparison timeframes;
- `compare_native_bars_to_m1()` groups canonical M1 rows inside each native
  bar interval and compares open, high, low, and close exactly;
- `NativeBarMatch` records each bar's real contributing M1 count and individual
  OHLC checks;
- `NativeTimeframeComparison` reports observed UTC opening boundaries and an
  `OK`, `REVIEW`, or `BLOCKED` state.

The comparison does not assume that a metals D1 bar has 1,440 tradable M1
minutes. Daily rollover closures and holidays are measured first and become
inputs to the later session calendar.

### `src/trading_app/research/session_resampling.py`

- `resample_icmarkets_session_bars()` groups M1 rows on broker-local H4/D1
  boundaries with the seasonal GMT+2/GMT+3 offset;
- `_expected_active_interval()` excludes the measured broker-local
  00:00-01:00 rollover closure from expected trading minutes;
- `SessionDerivedBar` records expected, observed, and missing active minutes;
- bars exceeding the declared tolerance or lacking session-edge coverage are
  rejected, not filled;
- `_aggregate()` calculates OHLC/volume only from observed M1 rows.

### `src/trading_app/data_storage/session_bars.py`

`write_session_bar_dataset()` atomically stores H4/D1 JSONL files, SHA-256
hashes, source/audit provenance, quality counts, and the declared tolerance.
Existing derivation IDs cannot be overwritten.

### `src/trading_app/research/path_labels.py`

Leakage-safe future-path label calculations:

- `M1BarSeries.from_bars()` converts verified M1 prices to compact exact
  integer-tick arrays for a multi-year build;
- `generate_horizon_path_labels()` emits one checkpoint label for 2, 5, 10,
  15, 30, 60, 240, or 1,440 minutes;
- `_long_label()` uses estimated ask entry and bid exit; `_short_label()` uses
  bid entry and estimated ask exit;
- labels include after-spread/slippage/commission return, MFE, MAE, timing, and
  `GOOD_LONG`, `GOOD_SHORT`, or `NO_EDGE`;
- `_gap_kind()` permits the measured daily rollover while weekend, unexpected
  gap, closure-time endpoint, and right-edge paths are censored;
- future extrema use monotonic queues, so the full build is linear per horizon.

These are bar-level screening labels. They cannot determine tick order inside
one M1 candle and are explicitly marked for later tick confirmation.

### `src/trading_app/data_storage/path_labels.py`

`write_path_label_dataset()` writes deterministic gzip JSONL files per horizon,
SHA-256 hashes, censor/action counts, cost assumptions, limitations, and source
manifest provenance. Dataset IDs are immutable.

### `src/trading_app/services/mt5_history_recorder.py`

Command-line historical collector:

- `collect_historical_xauusd()` initializes the read-only gateway, requests the
  exact tick and M1 windows, computes quality, writes the immutable run, and
  closes the owned gateway;
- `_validated_window()` enforces UTC-safe minute boundaries and a 24-hour limit;
- `main()` provides `--from`, `--to`, and required `--run-id` options.

### `src/trading_app/services/mt5_history_report.py`

- `main()` recursively loads saved historical manifests;
- `format_history_table()` prints comparable broker coverage and spread metrics.

### `tests/test_mt5_history_recorder.py`

Tests fake historical tick/bar collection, exact persisted files, immutable run
IDs, and the 24-hour safety limit.

### `tests/test_mt5_history_report.py`

Tests loading and formatting historical manifest comparisons.

### `tests/fixtures.py`

Adds deterministic `xauusd_historical_tick()` and `xauusd_m1_bar()` fixtures.

## Offline event-driven simulator files

### `src/trading_app/simulator/__init__.py`

Public imports for the offline simulator. This package has no MT5 gateway or
broker dependency.

### `src/trading_app/simulator/models.py`

Typed simulator inputs and outputs:

- `TradePlan`: hypothetical side, signal time, volume, stop/target distances,
  and latency; it carries no execution authority;
- `SimulationCosts`: slippage, commission, and maximum trusted quote gap;
- `SimulationResult`: auditable fill, exit, P&L, MFE/MAE, latency, and status;
- `TradeSide`, `SimulationStatus`, and `ExitReason`: explicit state enums.

### `src/trading_app/simulator/loader.py`

- `load_replay_dataset()` loads one immutable normalized history manifest and
  its `ticks.jsonl` file;
- rejects legacy history without UTC-normalization metadata;
- verifies run ID, broker symbol, XAUUSD scope, tick ordering, and broker symbol
  specification;
- `ReplayDataset` keeps source-run provenance attached to every simulation.

### `src/trading_app/simulator/engine.py`

`simulate_trade()` replays one plan through historical quotes in timestamp order:

- long entry uses ask; short entry uses bid;
- long exit/stop/target uses bid; short uses ask;
- latency delays entry until the first eligible quote;
- adverse slippage is applied and rounded to broker tick size;
- volume, tick size, symbol trade state, and stop level are validated;
- gross P&L uses broker tick size and tick value;
- commission is deducted explicitly;
- gap-through-stop uses the quote actually available after the gap;
- paths crossing an excessive data gap are censored without fabricated P&L;
- open positions at the final quote close with `END_OF_DATA`.

The engine does not connect to MT5 and contains no order-submission function.

### `src/trading_app/services/simulator_replay.py`

Offline command-line orchestration:

- parses one explicit hypothetical plan and cost assumptions;
- loads normalized history;
- calls `simulate_trade()`;
- writes an immutable JSON result under `data/simulations/xauusd/`;
- refuses to overwrite an existing simulation ID.

### `tests/test_simulator_engine.py`

Hand-calculated accounting tests for long/short executable-side fills, target,
gap-through-stop, latency, commission, volume-step rejection, and data-gap
censoring.

### `tests/test_simulator_loader.py`

Tests normalized history loading and rejection of legacy unnormalized runs.

### `tests/test_simulator_replay.py`

Tests the offline CLI result artifact and immutable simulation IDs.

## Offline batch simulation files

### `src/trading_app/simulator/plans.py`

`load_trade_plans()` loads explicit hypothetical plans from JSONL, validates
their typed fields and unique IDs, attaches the selected source run, and orders
them chronologically.

### `src/trading_app/simulator/batch.py`

- `simulate_batch()` independently replays every plan under each declared cost
  multiplier;
- `summarize_batch_results()` calculates completed/censored/no-fill counts,
  wins/losses, exit counts, total net P&L, expectancy, profit factor, sequential
  result-curve drawdown, and average MFE/MAE;
- `BatchSimulationReport` preserves all per-plan results for audit;
- cost stress multiplies slippage and commission while preserving the actual
  historical bid/ask spread.

This is not yet a capital-aware portfolio simulator and does not resolve
overlapping positions.

### `src/trading_app/services/simulator_batch.py`

Offline batch command-line service:

- loads one normalized MT5 history run and a JSONL plan file;
- runs default `1x`, `1.5x`, and `2x` cost scenarios;
- prints a compact metrics table;
- writes an immutable full JSON report under
  `data/simulations/xauusd/batches/`;
- never connects to MT5 and never sends orders.

### `examples/xauusd_batch_plans.jsonl`

Five arbitrary alternating-side plans for exercising accounting and reporting
against the selected ICMarkets normalized history. They are smoke-test inputs,
not a strategy and not evidence of profitability.

### `tests/test_simulator_batch.py`

Hand-calculated aggregate metric and cost-stress tests.

### `tests/test_simulator_plans.py`

Tests JSONL plan loading, chronological ordering, and duplicate-ID rejection.

### `tests/test_simulator_batch_cli.py`

Tests immutable batch report output and `1x`/`1.5x`/`2x` scenarios.

## Deterministic baseline research files

### `src/trading_app/simulator/loader.py`

`ReplayDataset` now includes normalized M1 bars. `_load_bars()` verifies the
manifest run ID, broker symbol, chronological ordering, and typed OHLC fields.

### `src/trading_app/simulator/baselines.py`

- `BaselineName` defines `NO_TRADE`, `TREND`, `MEAN_REVERSION`, and `BREAKOUT`;
- `BaselineConfig` stores fixed lookback, cadence, volume, stop/target, and
  latency assumptions;
- `generate_baseline_plans()` creates timestamped plans from completed M1 bars;
- `_is_contiguous()` rejects feature windows that cross a missing minute;
- signals are timestamped at bar completion, preventing use of unfinished or
  future bar values.

### `src/trading_app/simulator/batch.py`

`summarize_batch_results()` now supports an empty result set so `NO_TRADE` is a
real zero-plan, zero-return reference instead of a fabricated transaction.

### `src/trading_app/services/baseline_research.py`

Offline baseline research command:

- loads normalized ticks and M1 bars;
- generates all four deterministic baselines;
- evaluates each through the event-driven simulator;
- repeats evaluation at `1x`, `1.5x`, and `2x` costs;
- prints baseline comparison metrics;
- writes an immutable full report under `data/simulations/xauusd/baselines/`;
- never connects to MT5 and never sends orders.

### `tests/test_simulator_baselines.py`

Tests after-close signal timing, trend direction, opposite breakout/mean-
reversion behavior, no-trade behavior, and rejection of missing-bar windows.

### `tests/test_baseline_research.py`

Tests the complete offline CLI report, all baseline names, JSON serialization,
and immutable research IDs.

## Multi-day historical backfill files

### `src/trading_app/services/mt5_history_backfill.py`

- `run_history_backfill()` downloads one fixed UTC session for every date in an
  inclusive range using the existing read-only historical collector;
- each date is stored as a separate immutable run with a deterministic ID;
- one real gateway connection is reused safely across the requested dates;
- weekends are skipped by default;
- existing runs are reported and never overwritten;
- a failed/holiday/missing date is reported without preventing later dates;
- `BackfillWindowResult` records per-date status, path, and safe error;
- `BackfillSummary` reports written, existing, weekend, and failed counts;
- requests are limited to 31 calendar days and same-day UTC sessions.

This service only calls historical market-data methods. It has no order or
position-management capability.

### `src/trading_app/services/mt5_bar_history.py`

Current bulk bars-only command:

- `probe_m1_bar_history()` requests native M1 history in calendar chunks and
  saves an immutable availability/quality report without saving market bars;
- `collect_m1_bar_history()` writes resumable immutable M1 chunks and never
  requests ticks;
- `_validate_request()` enforces demo/XAUUSD scope, broker labels, completed UTC
  dates, safe IDs, a six-year maximum request, and bounded chunk sizes;
- `main()` exposes `probe` and `collect` subcommands and prints progress for each
  chunk.

The module cannot derive larger timeframes, create ML features, train models, or
place orders yet.

### `src/trading_app/services/mt5_native_bar_audit.py`

- `run_native_bar_audit()` verifies that the active `.env` broker identity
  matches the saved M1 dataset, loads hash-verified M1 chunks, reads native H4
  and D1 bars from MT5, and writes an immutable comparison report;
- `_load_m1_range()` obtains comparison rows only through the existing
  hash-verifying source loader;
- `_format_table()` prints native counts, exact OHLC matches, observed source
  counts, UTC starts, and state;
- the report explicitly records that order execution and ML training are off.

This service reads historical bars only. It has no order, position, model, or
prediction functions.

### `src/trading_app/services/session_bar_derivation.py`

- `derive_session_bars()` requires a hash-verified M1 source and matching
  successful native H4/D1 audit;
- `_iter_verified_m1()` streams source chunks through the hash verifier;
- `_load_valid_audit()` rejects source/broker mismatches, unsafe flags, or a
  non-OK native comparison;
- `main()` writes one immutable dataset and prints accepted/rejected counts.

This is an offline transformation with no MT5 connection or order functions.

### `src/trading_app/services/path_label_dataset.py`

- `build_path_label_dataset()` validates ICMarkets/XAUUSD provenance and stable
  point, tick-size, and tick-value specifications;
- loads all M1 chunks through the existing hash verifier;
- constructs eight compressed horizon files with declared spread, slippage,
  and commission treatment;
- records that order execution and ML training are disabled;
- `_format_results()` reports complete and censored counts by horizon.

It creates supervised targets but does not create features, folds, models, or
trading decisions.

### `src/trading_app/research/features.py`

Past-only M1 feature generation for completed XAUUSD checkpoints.

Key objects/functions:

- `M1FeatureSeries.from_bars()` converts hash-verified M1 bars into compact
  arrays after validating one symbol, M1 timeframe, increasing timestamps, and
  price/tick-size alignment;
- `feature_names()` returns the stable ordered feature list for the selected
  rolling windows;
- `generate_m1_feature_rows()` yields one row per completed M1 bar using only
  that completed bar and older bars.

Current feature families include candle shape, rolling returns, rolling average
distance, range position, distance from rolling high/low, rolling range,
realized absolute return, spread/activity averages, and UTC/ICMarkets local
session fields.

Rows are marked `DEGRADED` when a rolling window lacks enough contiguous past
M1 history. Missing values are stored as `null`; prices are not invented.

### `src/trading_app/data_storage/features.py`

Immutable compressed storage for feature datasets.

Key function:

- `write_feature_dataset()` writes `request.json`, `features.jsonl.gz`, and
  `manifest.json` atomically, records row counts, quality counts, missing
  feature reasons, feature names, and SHA-256 hashes.

Existing feature dataset IDs are never overwritten.

### `src/trading_app/services/feature_dataset.py`

Offline command-line feature builder.

Key objects/functions:

- `build_m1_feature_dataset()` validates active ICMarkets/XAUUSD demo settings,
  validates source dataset provenance, loads all M1 chunks through the existing
  hash verifier, builds point-in-time feature rows, and writes one immutable
  feature dataset under `data/features/xauusd/m1_checkpoint_features/`;
- `main()` exposes the command used as
  `python -m trading_app.services.feature_dataset`.

This service does not connect to MT5, train models, generate forecasts, or place
orders.

### `src/trading_app/research/barrier_labels.py`

Past-defined first-barrier labels for XAUUSD M1 checkpoints.

Key objects/functions:

- `BarrierCandidate` defines one stop/target geometry from past M1 range;
- `DEFAULT_BARRIER_CANDIDATES` currently includes a 15-minute and a 60-minute
  volatility-based candidate;
- `generate_barrier_label_rows()` yields long/short stop-first, target-first,
  timeout, ambiguous, or invalid outcomes for each completed checkpoint and
  candidate.

Important behavior:

- geometry is calculated from past completed M1 bars only;
- entry is the next contiguous M1 open using executable-side approximation;
- a bar touching both stop and target is marked `AMBIGUOUS_SAME_BAR`;
- missing history and future gaps are censored rather than filled.

### `src/trading_app/data_storage/barrier_labels.py`

Immutable compressed storage for first-barrier label datasets.

Key function:

- `write_barrier_label_dataset()` writes `request.json`,
  `barrier_labels.jsonl.gz`, and `manifest.json` atomically, with row counts,
  censor counts, outcome counts, best-action counts, and SHA-256 hashes.

Existing barrier-label dataset IDs are never overwritten.

### `src/trading_app/services/barrier_label_dataset.py`

Offline command-line barrier-label builder.

Key objects/functions:

- `build_barrier_label_dataset()` validates active ICMarkets/XAUUSD demo
  settings, validates source dataset provenance, loads M1 chunks through the
  existing hash verifier, applies the default barrier candidates, and writes one
  immutable compressed barrier-label dataset;
- `main()` exposes the command used as
  `python -m trading_app.services.barrier_label_dataset`.

This service does not connect to MT5, train models, generate predictions, or
place orders.

### `src/trading_app/research/dataset_folds.py`

Leakage-controlled chronological split rules:

- `ChronologicalSplitConfig` declares the 60% training, 15% validation, 15%
  test, and 10% final holdout fractions;
- `calculate_chronological_boundaries()` calculates stable elapsed-time split
  boundaries from the first and last feature checkpoints;
- `assign_purged_split()` assigns a checkpoint or purges it when its declared
  maximum future-label horizon reaches the next split.

### `src/trading_app/data_storage/model_dataset.py`

`write_model_dataset()` atomically writes immutable gzip JSONL files for
training, validation, test, and holdout, plus `request.json` and
`manifest.json`. The manifest records file hashes, time ranges, candidate and
target counts, and quality-filter counts.

### `src/trading_app/services/model_dataset.py`

Offline model-dataset preparation:

- `build_model_dataset()` verifies feature/label hashes and common M1
  provenance, calculates chronological boundaries, joins by checkpoint,
  applies quality filters and boundary purging, then writes four splits;
- `_joined_rows()` performs the streaming join without loading the complete
  two-year compressed datasets into memory;
- `_load_artifact()` verifies each input data-file SHA-256 hash;
- `_validate_provenance()` refuses to combine different source histories;
- `main()` exposes `python -m trading_app.services.model_dataset`.

This service prepares model input but does not fit, select, calibrate, or run a
model and cannot place orders.

### `src/trading_app/research/logistic_baseline.py`

Auditable NumPy implementation of the first trained three-action baseline:

- `fit_standardizer()` calculates feature mean and standard deviation from
  TRAIN only;
- `train_logistic_model()` fits L2-regularized multinomial logistic regression
  with deterministic Adam passes over compressed TRAIN rows;
- `LogisticModel.predict_proba()` returns GOOD_LONG, GOOD_SHORT, and NO_EDGE
  probabilities;
- `evaluate_model()` calculates confusion, accuracy, macro-F1, log loss,
  multiclass Brier score, action coverage, and after-cost label-utility
  screening metrics;
- `evaluate_constant_action()` supplies NO_TRADE and train-majority references.

All training/evaluation readers require both long and short `net_price_ticks`.
Rows with one ambiguous/unknown side are excluded consistently and counted, so
the evaluator can score every action the classifier might predict.

Candidate geometry is included as a one-hot input. Label utility and its
sequential drawdown are explicitly marked as overlapping-label screening—not
portfolio P&L or an execution backtest.

### `src/trading_app/data_storage/model_artifacts.py`

`write_logistic_artifact()` atomically writes an immutable `model.npz`,
`request.json`, `report.json`, and hash manifest. The artifact records that
orders are disabled and the holdout file was not opened.

### `src/trading_app/services/logistic_baseline_research.py`

Offline first-model workflow:

- `run_logistic_baseline_research()` verifies only TRAIN/VALIDATION/TEST hashes,
  fits preprocessing and models on TRAIN, selects L2/abstention threshold on
  VALIDATION, evaluates the frozen selection once on TEST, and never opens
  HOLDOUT;
- `_selection_key()` chooses validation label utility first, then macro-F1 and
  lower log loss;
- `_verified_split()` rejects changed or missing input files;
- `main()` exposes
  `python -m trading_app.services.logistic_baseline_research`.

This is genuine ML training, but only an offline bar-label screening baseline.
It cannot place orders, generate an approved strategy, or establish portfolio
profitability.

### `src/trading_app/research/geometry_continuation.py`

Pure measurement logic for the fixed-barrier geometry and continuation audit:

- `training_volatility_thresholds()` defines LOW/MEDIUM/HIGH regimes from
  TRAIN-only 60-minute average range values;
- `build_geometry_continuation_report()` measures stop/target/cost ratios,
  stop-vs-M1-noise ratios, first-barrier outcomes, event timing, continuation
  beyond fixed targets, conservative pre-target adverse movement, and path
  behavior by candidate/horizon/session/volatility;
- compact `NumericSummary`, `PathAggregate`, and `ContinuationAggregate`
  objects avoid loading the full multi-year dataset into Python object lists.

Continuation is counted only when the path label's MFE timestamp is later than
the target event. Results are M1-bar diagnostics, not execution P&L.

### `src/trading_app/data_storage/diagnostic_reports.py`

`write_diagnostic_report()` atomically writes immutable `request.json`,
`report.json`, and `manifest.json` with SHA-256 hashes and explicit no-order,
no-training, and no-HOLDOUT flags.

### `src/trading_app/services/geometry_continuation_audit.py`

Offline audit orchestration:

- `run_geometry_continuation_audit()` verifies model/path/barrier provenance,
  opens only TRAIN/VALIDATION/TEST, verifies 60/240/1,440-minute path files,
  excludes horizons reaching HOLDOUT, and writes the immutable report;
- `_joined_development_paths()` performs a chronological streaming many-
  candidate-to-one-path join without opening `holdout.jsonl.gz`;
- `main()` exposes
  `python -m trading_app.services.geometry_continuation_audit`.

This service does not connect to MT5, train a model, or place trades.

### `src/trading_app/research/position_lifecycle_protocol.py`

Pure construction and validation of the dynamic-position research rules:

- `PositionLifecycleProtocolConfig` validates entry/decision cadence, maximum
  hold, fixed utility horizons, and wider volatility-scaled stop candidates;
- `build_position_lifecycle_protocol()` verifies the geometry audit bundle and
  its model/path/barrier manifests, imports executable cost assumptions, and
  defines neutral entries, repeated state, HOLD/CLOSE/INDIFFERENT/CENSORED
  labels, censoring, split purging, and no-HOLDOUT safety;
- `validate_position_lifecycle_protocol()` rejects edited hashes, unsafe splits,
  enabled execution/training, or hindsight-best exit labels;
- `protocol_sha256()` provides deterministic payload identity.

The protocol specifies future dataset behavior. It does not generate examples,
train a model, connect to MT5, or place orders.

### `src/trading_app/data_storage/lifecycle_protocols.py`

- `write_position_lifecycle_protocol()` atomically writes one immutable
  `protocol.json` and hashed `manifest.json` bundle and refuses overwrite;
- `load_position_lifecycle_protocol()` verifies both the saved file hash and
  the protocol's internal payload hash before returning it.

### `src/trading_app/services/lock_position_lifecycle_protocol.py`

`main()` exposes
`python -m trading_app.services.lock_position_lifecycle_protocol`. It binds the
default 60-minute entry cohort, five-minute decisions, 240-minute maximum hold,
5/15/60-minute utility labels, and 1.5x/2.0x past-range stop candidates to the
verified real audit. It writes no model and opens no HOLDOUT split.

### `tests/test_position_lifecycle_protocol.py`

Tests source/report tamper detection, cost-derived indifference margin, safe
defaults, HOLDOUT isolation, immutable writes, protocol tamper detection,
cadence validation, and duplicate CLI failure.

### `src/trading_app/research/position_lifecycle.py`

Pure repeated-position row generation from the locked protocol:

- `FeatureCheckpoint` stores only quality and stop-geometry metadata while rows
  reference the full immutable feature source by timestamp;
- `LifecycleBuildStats` accumulates entries, terminations, labels, and censoring;
- `generate_position_lifecycle_rows()` creates hourly long/short cohorts for the
  two locked stops and emits surviving state every five minutes;
- `_scan_position_path()` uses long bid exits and short ask approximations,
  recorded spread, slippage, commission, fixed protective stops, gap censoring,
  and observed-to-date MFE/MAE;
- `_lifecycle_label()` compares close-now with a fixed future close or earlier
  stop for 5/15/60 minutes and prevents max-hold/split crossing.

No hindsight-best exit, model fitting, MT5 connection, or order method exists.

### `src/trading_app/data_storage/position_lifecycle.py`

`write_position_lifecycle_dataset()` atomically writes compressed
TRAIN/VALIDATION/TEST files, SHA-256 hashes, `request.json`, `manifest.json`, and
`quality_report.json`. It refuses overwrite and never creates HOLDOUT output.

### `src/trading_app/services/position_lifecycle_dataset.py`

- `build_position_lifecycle_dataset()` verifies the locked protocol, geometry
  audit, model/path/barrier/feature manifests, raw M1 request, and every source
  chunk manifest before generating rows;
- `_load_feature_checkpoints()` opens only development timestamps and retains a
  compact five-minute reference index;
- `_development_bars()` excludes bars at/after the declared HOLDOUT boundary;
- `main()` exposes `python -m trading_app.services.position_lifecycle_dataset`.

### `tests/test_position_lifecycle_dataset.py`

Tests rising-path HOLD labels, short executable-side stop/CLOSE labels,
chronological split censoring, prevention of cross-split position states,
immutable compressed files, quality counts, and safety flags.

### `src/trading_app/research/lifecycle_logistic.py`

Pure binary lifecycle model machinery:

- `LifecycleMatrix` carries numeric state values, horizon labels, after-cost
  HOLD-minus-CLOSE utility, and side/stop/month groups;
- `fit_binary_standardizer()` fits mean/scale on clear TRAIN labels only;
- `train_binary_lifecycle_model()` uses deterministic chronological mini-batch
  Adam with L2 regularization;
- `evaluate_lifecycle_model()` applies symmetric HOLD/CLOSE confidence with an
  ABSTAIN region and reports calibration, macro-F1, coverage, incremental
  utility, and side/stop/month stability;
- `lifecycle_references()` reports ALWAYS_CLOSE, ALWAYS_HOLD, and a diagnostic
  hindsight upper bound that is explicitly forbidden as a training target.

### `src/trading_app/data_storage/lifecycle_model_artifacts.py`

`write_lifecycle_logistic_artifact()` atomically stores three horizon models,
TRAIN-only preprocessing, thresholds, report/request JSON, NPZ weights, and
SHA-256 hashes. It refuses overwrite and records no-HOLDOUT/no-order flags.

### `src/trading_app/services/lifecycle_logistic_research.py`

- `_load_feature_index()` verifies and loads only pre-HOLDOUT OK feature rows;
- `_load_lifecycle_matrix()` joins immutable entry/current feature snapshots
  with normalized observed position state and 5/15/60-minute labels;
- `run_lifecycle_logistic_research()` trains on TRAIN, selects L2/confidence on
  VALIDATION, evaluates the frozen winner once on TEST, reports feature drift,
  and never opens HOLDOUT;
- `main()` exposes `python -m trading_app.services.lifecycle_logistic_research`.

The real models are rejected because TEST incremental utility is negative at
all horizons. They cannot place trades or advance to policy replay.

### `tests/test_lifecycle_logistic_research.py`

Builds a synthetic hash-bound lifecycle/feature source, trains all three
horizons, verifies immutable model output and subgroup metrics, and places an
invalid HOLDOUT file beside the development splits to prove it is never opened.

## Point-in-time external macro context

### `src/trading_app/macro_data/schemas.py`

Defines `MacroSeriesDefinition`, `MacroObservation`, and `AvailabilityBasis`.
`APPROVED_FRED_SERIES` allowlists only `DTWEXBGS`, `DGS2`, `DGS10`, and
`DFII10` and records their official source/release/frequency/units metadata.

### `src/trading_app/macro_data/interface.py`

`MacroDataGateway` is the read-only provider boundary. It contains only
`fetch_series()` and has no order, broker, or mutation operation.

### `src/trading_app/macro_data/fred.py`

- `FredCsvGateway.fetch_series()` downloads official FRED graph CSV for an
  allowlisted series;
- `_parse_csv()` skips declared missing values, rejects malformed chronology,
  and assigns `available_at=retrieved_at` because latest-vintage CSV does not
  prove the original publication timestamp;
- `_download()` uses the Python standard library, so no paid dependency or API
  key is required.

### `src/trading_app/macro_data/fake.py`

`FakeMacroGateway` supplies deterministic values for tests without internet.

### `src/trading_app/macro_data/asof.py`

`resolve_as_of()` enforces both economic observation date and actual
availability timestamp. A historical value downloaded today cannot appear in
yesterday's feature row.

### `src/trading_app/data_storage/macro_snapshots.py`

- `write_macro_snapshot()` atomically writes request, JSONL observations,
  quality report, manifest, and SHA-256 records and refuses ID reuse;
- `load_macro_snapshot()` verifies every hash and row count before returning
  observations.

### `src/trading_app/services/fred_macro_collect.py`

- `collect_fred_macro_snapshot()` fetches all requested approved series at one
  UTC retrieval instant and persists source metadata/safety flags;
- `main()` exposes `python -m trading_app.services.fred_macro_collect`.

### `src/trading_app/services/macro_asof_audit.py`

- `run_macro_asof_audit()` hash-verifies macro and lifecycle inputs, reads only
  TRAIN/VALIDATION/TEST, and writes an immutable availability report;
- `_audit_checkpoints()` compares strict `available_at` coverage with an unsafe
  date-only counterfactual so leakage is visible rather than hidden;
- `_strict_coverage_mask()` processes retrieval/publication events
  chronologically;
- `main()` exposes `python -m trading_app.services.macro_asof_audit`.

### `tests/test_macro_data.py`

Tests FRED CSV parsing, allowlisting, missing values, retrieval-time
availability, immutable snapshots, hashes, and no historical backdating.

### `tests/test_macro_asof_audit.py`

Proves that a January 1 value retrieved January 3 is blocked from a January 2
checkpoint even though an unsafe observation-date-only join would expose it.
It also verifies no HOLDOUT access, no training, and immutable audit IDs.

### `src/trading_app/macro_data/fred_api.py`

- `FredVintageGateway.fetch_series()` requests official API v1 observations by
  real-time period (`output_type=1`), paginates to the declared count, and
  rejects unfinished real-time dates;
- `_parse_vintage_rows()` converts each initial/revised version into a typed
  observation available at next-day UTC and assigns a stable revision ID;
- `_get_json()` uses the standard library and turns HTTP/network/JSON failures
  into sanitized `FredApiError` messages that contain no key or keyed URL.

### `src/trading_app/services/fred_vintage_collect.py`

- `collect_fred_vintage_snapshot()` gathers the four approved series and writes
  an immutable request that records API use but never the credential;
- `main()` loads the key from local `.env`, requires an explicit completed
  real-time end date, and exposes
  `python -m trading_app.services.fred_vintage_collect`.

### `tests/test_fred_vintage_data.py`

Tests pagination, next-day publication safety, invisibility of revisions before
availability, error redaction, immutable storage, revision counts, and explicit
no-HOLDOUT/no-training flags. All provider responses are mocked.

## Macro checkpoint feature dataset

### `src/trading_app/research/macro_features.py`

- `MACRO_FEATURE_NAMES` fixes the 18-feature schema;
- `_SeriesState.advance()` applies new/revised values only after their proven
  conservative availability time;
- `_SeriesState.latest_history()` returns the most recent six released
  observations known at a checkpoint;
- `generate_macro_feature_rows()` calculates each series level, one/five
  release changes, information age, Treasury slope, and nominal-real spread,
  while recording exact source revision provenance.

### `src/trading_app/data_storage/macro_features.py`

`write_macro_feature_dataset()` atomically writes immutable compressed
TRAIN/VALIDATION/TEST files, quality/age statistics, source hashes, and explicit
no-HOLDOUT/no-training/no-order flags.

### `src/trading_app/services/macro_feature_dataset.py`

- `build_macro_feature_dataset()` verifies the snapshot, lifecycle splits, and
  audit hashes and requires 100% strict coverage before generating features;
- `_load_unique_checkpoints()` deduplicates repeated lifecycle states to one
  macro row per timestamp and verifies each split hash;
- `main()` exposes `python -m trading_app.services.macro_feature_dataset`.

### `tests/test_macro_feature_dataset.py`

Tests that a revised dollar value is invisible before its availability time,
verifies hand-calculated changes and curve spreads, and exercises the complete
immutable hash-bound service without HOLDOUT or model training.

## Paired macro lifecycle logistic experiment

### `src/trading_app/services/lifecycle_logistic_research.py`

The original price-only service remains backward compatible and now supports a
strict optional paired context:

- `_load_macro_feature_index()` verifies the immutable macro feature schema,
  request/split hashes, chronology, counts, finite values, and safety flags;
- `_load_lifecycle_matrix()` appends the current checkpoint's 18 macro values
  only when the optional index is supplied;
- `_paired_comparison()` verifies that the price-only artifact used the same
  lifecycle manifest and exact training/search configuration, then calculates
  validation and TEST utility deltas;
- `run_lifecycle_logistic_research()` records `PRICE_ONLY` or
  `PRICE_PLUS_POINT_IN_TIME_FRED_MACRO` and keeps HOLDOUT sealed.

### `src/trading_app/services/lifecycle_macro_logistic_research.py`

Command-line wrapper for the mandatory paired experiment. It requires the
lifecycle dataset, macro feature dataset, immutable price-only artifact, and a
new research ID; prints horizon TEST deltas and explicitly records that no
automatic promotion is allowed.

### `tests/test_lifecycle_logistic_research.py`

Now also creates a synthetic point-in-time macro feature source, compares it
with a price-only artifact, verifies exactly 18 added features, and rejects any
attempt to change the paired hyperparameter grid.

## Broker-neutral ICMarkets/Exness research profiles

### `src/trading_app/research/broker_profiles.py`

- `BrokerResearchProfile` binds broker/symbol identity, history normalization,
  broker-local offset, scheduled-gap classifier, and documented rollover policy;
- `research_profile_for()` fails closed unless settings exactly match reviewed
  ICMarkets XAUUSD or Exness XAUUSDm assumptions;
- `icmarkets_gap_classifier()` preserves the existing seasonal broker-midnight
  behavior;
- `exness_gap_classifier()` recognizes measured summer/winter daily maintenance,
  weekend closures, and unexpected gaps separately;
- `utc_history_offset()` supplies the measured Exness zero offset.

### `src/trading_app/research/features.py`

`generate_m1_feature_rows()` now accepts a broker-local offset resolver while
retaining the established default for existing ICMarkets callers.

### `src/trading_app/research/path_labels.py`

`M1BarSeries.from_bars()` accepts a reviewed gap classifier. Censoring now uses
the recorded scheduled-gap prefix rather than hardcoded ICMarkets local-hour
fallbacks, making the invariant broker-neutral.

### Feature and label services

`feature_dataset.py`, `path_label_dataset.py`, and `barrier_label_dataset.py`
now select and persist an explicit broker profile, validate the source's actual
offset mode/hours, and pass broker-specific time/gap behavior to pure research
code. Cost-aware Exness commands remain operator-blocked pending commission.

### `tests/test_broker_research_profiles.py`

Tests exact Exness profile acceptance, wrong-offset rejection, summer/winter
daily breaks, weekend classification, unexpected data gaps, and support across
all three downstream service guards.

### `src/trading_app/services/bar_history_resample.py`

Offline command that processes the saved M1 dataset chunk by chunk:

- `derive_bar_history()` verifies source chunks, rejects non-contiguous source
  requests, derives selected timeframes, writes immutable artifacts, and resumes
  safely;
- `main()` accepts the source dataset root, immutable derivation ID, and
  comma-separated target timeframes.

It never connects to MT5 and cannot train or trade.

### `src/trading_app/services/bar_history_quality_report.py`

Offline CLI that runs the complete derived dataset quality gate, prints a
per-timeframe table, writes `quality_report.json`, and exits nonzero when the
dataset is blocked.

### `tests/test_mt5_history_backfill.py`

Tests multi-date writes, deterministic unique run IDs, repeated-run skipping,
weekend skipping without a broker request, and continuation after one missing
history window—all with fake MT5 data.

### `tests/test_mt5_bar_history.py`

Uses fake MT5 bars to test five-year-style availability probing, unavailable
chunks, bars-only collection, immutable resume, changed-request rejection,
duplicate/out-of-order blocking, current/future-date rejection, storage
estimates, and saved-file hash tamper detection. It requires no real terminal.

### `tests/test_bar_resampling.py`

Tests hand-calculated UTC M5 OHLC/volume/spread aggregation, missing-M1 bucket
rejection, and deliberate D1 deferral.

### `tests/test_bar_history_resample.py`

Tests the complete immutable source-load/derive/resume workflow, changed
derivation rejection, output counts, and blocked-source refusal using fake M1
history only.

### `tests/test_bar_history_quality_report.py`

Tests successful alignment/count/hash/completeness auditing, table/report output,
and rejection of a deliberately modified derived JSONL file.

### `tests/test_mt5_native_bar_audit.py`

Tests exact H4 aggregation, OHLC mismatch detection, observed native
boundaries, immutable report writing, and explicit no-order/no-ML flags using
fake MT5 responses.

### `tests/test_session_bar_derivation.py`

Tests summer/winter broker-midnight boundaries, rollover handling,
missing-minute rejection, hash-bound provenance, immutable output, and
no-order/no-ML flags.

### `tests/test_path_label_dataset.py`

Tests hand-calculated long/short executable-side accounting, MFE/MAE, future
horizon isolation, weekend censoring, scheduled-rollover handling, compressed
storage, immutability, and explicit no-training/no-order flags.

### `tests/test_feature_dataset.py`

Tests past-only feature generation and immutable storage.

Coverage includes:

- changing a future bar cannot change a previous feature row;
- missing contiguous history degrades rolling-window features instead of filling
  fake values;
- compressed feature dataset writing;
- immutable dataset IDs;
- explicit no-training/no-order flags.

### `tests/test_barrier_label_dataset.py`

Tests first-barrier label accounting and immutable storage.

Coverage includes:

- long target-first and short stop-first accounting;
- same-bar stop/target ambiguity handling;
- missing past-window censoring;
- compressed barrier-label dataset writing;
- immutable dataset IDs;
- explicit no-training/no-order flags.

### `tests/test_model_dataset.py`

Tests chronological boundary assignment, future-label overlap purging,
feature/label provenance rejection, quality filtering, four split files,
immutable dataset IDs, and explicit no-training/no-order flags.

### `tests/test_logistic_baseline_research.py`

Tests train-only preprocessing, deterministic logistic fitting, one-sided
unknown-utility filtering, validation candidate selection, test reporting,
immutable artifacts, no-order flags, and the no-holdout guarantee. The test
deliberately corrupts the holdout gzip file; training still succeeds, proving
that the service does not open it.

### `tests/test_geometry_continuation_audit.py`

Tests exact cost/target ratios, post-target continuation, immutable output,
source joining, no-training/no-order flags, and the no-HOLDOUT guarantee. Its
HOLDOUT gzip is deliberately corrupted; the audit still succeeds because that
file is never opened.

## Chronological multi-run baseline files

### `src/trading_app/simulator/loader.py`

`ReplayDataset` now preserves requested start/end timestamps and the manifest's
missing-bar estimate so multi-run selection can enforce completeness and
chronology.

### `src/trading_app/simulator/multi_run.py`

- `discover_replay_datasets()` finds manifests by exact run-ID prefix, loads
  normalized ticks/bars, requires complete bars, validates broker symbol
  compatibility, sorts runs chronologically, and rejects overlaps;
- `evaluate_multi_run_baselines()` generates the same fixed baselines separately
  for each run, preserves chronological result order, and produces both per-run
  and aggregate cost-stress summaries;
- `RunBaselineEvaluation` stores one baseline/day result;
- `MultiRunBaselineEvaluation` stores all days plus aggregate scenarios;
- `MultiRunBaselineReport` records selected run IDs and complete provenance.

### `src/trading_app/services/multi_run_baseline_research.py`

Offline command-line service that:

- selects the clean ICMarkets runs by prefix;
- prints selected run IDs;
- prints aggregate `1x`/`1.5x`/`2x` results;
- prints base-cost daily results;
- saves an immutable full JSON report under
  `data/simulations/xauusd/multi_run_baselines/`;
- never connects to MT5 and never sends orders.

### `tests/test_simulator_multi_run.py`

Tests prefix discovery, chronological ordering, complete-bar enforcement,
multi-day aggregation, and the no-trade reference.

### `tests/test_multi_run_baseline_research.py`

Tests the complete CLI report, selected-run provenance, table output path, and
immutable research IDs.

## Engineering walk-forward files

### `src/trading_app/simulator/walk_forward.py`

- `WalkForwardConfig` declares minimum training, validation, test, and selection
  cost assumptions;
- `build_walk_forward_report()` constructs expanding chronological folds;
- `_select_baseline()` sees training runs only and selects the highest training
  expectancy at the declared cost multiplier;
- `NO_TRADE` scores zero and therefore wins whenever every active baseline has
  negative training expectancy;
- validation and test summaries are calculated only after selection and cannot
  influence the selected baseline;
- `WalkForwardFold` records exact run IDs and train/validation/test metrics.

### `src/trading_app/services/walk_forward_research.py`

Offline engineering command that:

- discovers the clean multi-day runs;
- recreates fixed baseline results;
- selects using training data at stressed costs;
- reports validation and test performance separately;
- writes an immutable JSON report under `data/simulations/xauusd/walk_forward/`;
- explicitly marks the current report as not having an untouched final holdout.

### `tests/test_simulator_walk_forward.py`

Includes a direct leakage test: an active baseline receives a very large profit
only on the test run while all active baselines lose in training. Selection must
still choose `NO_TRADE`, proving the test result cannot leak into selection.

### `tests/test_walk_forward_research.py`

Tests the complete five-run fold, immutable output, and explicit
`untouched_final_holdout=false` audit flag.

## Prospective research protocol files

### `src/trading_app/simulator/baselines.py`

`generate_baseline_plans()` now rejects signals at or beyond the dataset end.
This removes unobservable right-edge plans that previously produced `NO_FILL`
at exactly `10:00`.

### `src/trading_app/research/__init__.py`

Public imports for research-governance helpers.

### `src/trading_app/research/protocol.py`

- `build_prospective_protocol()` reads the engineering walk-forward report and
  freezes the selected fixed baseline, development cutoff, source runs, complete
  geometry/cost assumptions, failed test result, future holdout prefix, and
  minimum holdout size;
- the protocol explicitly disables ML training, demo execution, and live
  trading;
- `write_locked_protocol()` refuses to overwrite an existing protocol ID;
- `load_and_verify_protocol()` recomputes the protocol hash and rejects modified
  content;
- both the source walk-forward report and protocol receive SHA-256 audit hashes.

### `src/trading_app/services/lock_research_protocol.py`

Command-line service that creates one immutable prospective protocol under
`data/research_protocols/xauusd/`. It does not connect to MT5, train a model, or
place orders.

### `tests/test_research_protocol.py`

Tests frozen rule/cutoff/safety fields and detects post-lock content tampering.

### `tests/test_lock_research_protocol.py`

Tests the complete command and immutable protocol IDs.

## Prospective holdout collection and evaluation files

These files remain tested and auditable, but their current narrow mean-reversion
protocol is retired as a strategy-promotion gate. They are not the active next
step; see `docs/xauusd_research_plan.md`.

### `src/trading_app/research/holdout.py`

Protocol-enforced orchestration for genuinely new data:

- `run_protocol_holdout_collection()` verifies the locked safety flags, local
  ICMarkets/XAUUSD demo settings, protocol creation time, development cutoff,
  and completed session time before calling the existing read-only historical
  backfill;
- `_source_session()` reads the hash-verified walk-forward report and derives
  the unchanged `09:00`-`10:00` UTC session;
- `_prospective_cutoff()` uses the later of the development cutoff and protocol
  creation timestamp, preventing already-seen pre-lock data from being relabeled
  as prospective;
- `evaluate_prospective_holdout()` requires at least five matching complete
  runs, then evaluates only the locked baseline at the locked stressed cost;
- `ProspectiveRunEvaluation` and `ProspectiveHoldoutReport` preserve per-session
  and aggregate results with exact protocol provenance.

This module cannot submit orders and does not fit or train a model.

### `src/trading_app/services/prospective_holdout_collect.py`

- `main()` loads and verifies the immutable protocol, reads `.env`, invokes
  `run_protocol_holdout_collection()`, and prints each date's safe status;
- the command derives the broker, prefix, and session from the lock instead of
  letting them be changed at the command line.

### `src/trading_app/services/prospective_holdout_evaluate.py`

- `main()` discovers only complete runs with the locked prefix, invokes the
  frozen-rule evaluator, and prints the aggregate holdout result;
- `_write_report()` writes one immutable JSON artifact under
  `data/simulations/xauusd/prospective_holdout/`;
- the artifact explicitly records `rule_changes_allowed=false` and
  `ml_training_performed=false`.

### `src/trading_app/research/__init__.py`

Exports the protocol and prospective holdout types/functions as the public
research-governance interface.

### `tests/test_research_holdout.py`

Uses fake MT5 history and synthetic replay datasets to test duplicate-safe
collection, broker matching, post-lock timing, completed-session checks, exact
session matching, five-run gating, and frozen-rule/frozen-cost evaluation.

### `tests/test_prospective_holdout_evaluate.py`

Tests immutable prospective report writing and explicit no-ML/no-rule-change
audit fields.

## Exness Standard pricing safety and comparable research artifacts

### `src/trading_app/research/broker_profiles.py`

- `BrokerResearchProfile.account_pricing_type` records the reviewed pricing
  interpretation separately from the demo/real environment type;
- `expected_commission_per_lot_per_side` is `0` for Exness `XAUUSDm` Standard
  pricing and remains operator-declared for the current ICMarkets profile;
- `validate_declared_commission()` rejects a cost argument that conflicts with
  a reviewed profile, preventing accidental reuse of ICMarkets commission.

### `src/trading_app/services/path_label_dataset.py`

`build_path_label_dataset()` validates declared commission before reading the
source and persists `account_pricing_type` in the immutable request.

### `src/trading_app/services/barrier_label_dataset.py`

`build_barrier_label_dataset()` applies the same pricing guard and provenance
field before generating fixed-barrier comparison labels.

### `tests/test_broker_research_profiles.py`

Tests prove that Exness `XAUUSDm` accepts zero separate commission and rejects
`3.50`, while retaining the broker timing/gap tests.

## ICMarkets Standard/Raw pricing separation

### `src/trading_app/config.py`

- `BrokerPricingType` distinguishes `STANDARD`, `RAW_SPREAD`, and an unsafe
  `UNSPECIFIED` default;
- `Settings.broker_pricing_type` loads
  `TRADE_AI_BROKER_PRICING_TYPE` independently of demo/real account mode.

### `src/trading_app/research/broker_profiles.py`

- `research_profile_for()` attaches zero commission to ICMarkets Standard and
  `3.50` per lot per side to the currently reviewed USD Raw Spread assumption;
- `validate_declared_commission()` refuses cost-aware labeling when pricing is
  unspecified or when the declared commission conflicts with the pricing tier.

### `src/trading_app/services/mt5_bar_history.py`

`collect_m1_bar_history()` now stores `broker_pricing_type` in every new source
request so future Standard and Raw histories cannot silently share provenance.

### `src/trading_app/services/path_label_dataset.py`

`build_path_label_dataset()` records whether pricing came from the source
request or an explicit operator confirmation for a legacy immutable source.

### `src/trading_app/services/barrier_label_dataset.py`

`build_barrier_label_dataset()` records the same pricing provenance before
writing cost-aware fixed-barrier labels.

### `tests/test_config.py`

Tests typed pricing configuration and proves it remains separate from `demo`.

### `tests/test_broker_research_profiles.py`

Tests Standard/Raw commission mismatch rejection and unspecified fail-closed
behavior.

## Gradient-boosted lifecycle research

### `src/trading_app/research/lifecycle_logistic.py`

`evaluate_lifecycle_probabilities()` exposes the same classification,
abstention, calibration, subgroup, and incremental-utility metrics to linear
and tree models. This prevents metric drift between model families.

### `src/trading_app/services/lifecycle_boosted_research.py`

- `BoostedTreeConfig` defines the small predeclared complexity choices;
- `run_lifecycle_boosted_research()` verifies lifecycle/macro/reference hashes,
  opens TRAIN/VALIDATION/TEST only, fits one model per horizon, selects on
  VALIDATION, evaluates TEST once, and writes the paired comparison;
- `_hold_probabilities()` validates binary class ordering before evaluation;
- `_reference_report()` rejects mismatched or HOLDOUT-contaminated references;
- `_paired_comparison()` compares the tree against `ALWAYS_CLOSE`, corrected
  price logistic, and corrected macro logistic;
- `_stability()` reports side, stop, and positive-month consistency;
- internal random early stopping is disabled so chronology is not replaced by
  a random validation subset.

### `src/trading_app/data_storage/lifecycle_boosted_artifacts.py`

`write_lifecycle_boosted_artifact()` atomically writes request/report files and
the three local joblib models, records hashes, and marks HOLDOUT/orders false.
Joblib files must only be loaded after hash verification and must never come
from an untrusted source.

### `tests/test_lifecycle_boosted_research.py`

Runs a complete synthetic price/macro/tree experiment, uses a deliberately
invalid HOLDOUT sentinel, checks immutable IDs, and verifies safety flags.

### `pyproject.toml`

Declares NumPy and scikit-learn 1.9 as runtime dependencies so editable install
provides the model runtime without manual `PYTHONPATH` or separate ML installs.

## MT5 tick-history availability measurement

### `src/trading_app/services/mt5_tick_history_probe.py`

- `probe_tick_history()` validates ICMarkets Standard provenance, samples up
  to three completed weekday windows per calendar chunk, and writes one
  immutable metrics report without storing bulk ticks;
- `_probe_window()` distinguishes unavailable history from real gateway/data
  failures;
- `_summarize_window()` measures tick count, ordering, same-timestamp events,
  maximum quote gap, and p50/p90/p99 spread points;
- `_sample_starts()` spreads samples across each chunk instead of treating one
  weekend/holiday window as proof that a whole month is unavailable;
- `_report_payload()` records broker/pricing/time normalization, density,
  approximate uncompressed storage, safety flags, and a content hash;
- `main()` exposes `python -m trading_app.services.mt5_tick_history_probe` and
  never calls bars, positions, orders, or model code.

### `tests/test_mt5_tick_history_probe.py`

Uses a date-aware fake gateway to prove available/unavailable chunk handling,
sample-only behavior, immutable IDs, metrics, no bulk storage, and rejection of
Raw pricing while the Standard probe is active.

### `src/trading_app/services/mt5_tick_time_audit.py`

`audit_tick_time_normalization()` compares seasonal broker-time and native UTC
ticks against M1 OHLC. `_ohlc_match()` aggregates minute tick bids, while
`_summarize()` applies the predeclared evidence gate before bulk collection.

### `src/trading_app/services/mt5_tick_history_collect.py`

`collect_tick_history()` verifies Standard-demo and timestamp-audit provenance,
then writes resumable UTC-day chunks. `_read_verified_audit()` rejects edited,
inconclusive, stale, or broker-mismatched evidence.

### `src/trading_app/data_storage/tick_history.py`

`prepare_tick_dataset()` locks the request; `summarize_ticks()` measures
chronology/gaps/spreads; `write_tick_chunk()` atomically writes gzip JSONL and
hashes; `verify_existing_chunk()` checks both hashes before resume skips it.

### `tests/test_mt5_tick_time_audit.py` and `tests/test_mt5_tick_history_collect.py`

Fake responses test timestamp selection, gzip output, weekends, resume,
immutable provenance, tamper rejection, and absence of order calls.

### `src/trading_app/services/tick_m1_fidelity_audit.py`

- `run_tick_m1_fidelity_audit()` hash-verifies ticks, M1 bars, and existing
  barrier labels, then writes one immutable no-HOLDOUT report;
- `_load_bars()` reads only M1 chunks overlapping tick coverage and rejects
  non-OK quality or changed hashes;
- `_load_ambiguous_cases()` extracts only M1 same-bar ambiguities and maps the
  reported event minute without using later information;
- `_scan_ticks()` streams 40 million rows rather than loading them in memory,
  compares bid and actual ask OHLC, measures constant-spread errors, and records
  first executable barrier touches;
- `_resolution_report()` reports target-first, stop-first, tied, and
  unreproduced outcomes by candidate and side;
- `_counter_quantile()` calculates spread percentiles from compact counts.

### `tests/test_tick_m1_fidelity_audit.py`

Builds synthetic immutable tick/M1/label inputs and proves that tick order
resolves an M1 same-bar ambiguity, bid/ask OHLC is measured, IDs are immutable,
and HOLDOUT/training/orders remain false.

### `src/trading_app/services/tick_correction_dataset.py`

- `build_tick_correction_dataset()` verifies the tick, fidelity, barrier,
  lifecycle, and protocol hashes and enforces the locked HOLDOUT cutoff;
- `_load_quote_minutes()` streams verified ticks into exact bid/ask minute
  paths without retaining millions of tick objects;
- `_build_barrier_corrections()` preserves past-defined distance geometry but
  replaces approximated entries/exits with executable tick sides;
- `_resolve_pending_touches()` performs a second streaming pass so first
  target/stop order and adverse stop gaps use actual ticks;
- `_build_lifecycle_positions()` reconstructs existing development positions
  with real ask entries and protective stops;
- `_finalize_lifecycle()` recalculates CLOSE/HOLD utility, censors states that
  real ticks stopped earlier, and reports transitions by horizon/side/stop/
  spread regime;
- `_finalize_barriers()` writes outcome, best-action, and utility transitions
  by side, candidate, and entry-spread regime;
- `_write_dataset()` atomically persists deterministic gzip rows and a manifest
  containing hashes and false HOLDOUT/training/order flags.

### `tests/test_tick_correction_dataset.py`

Tests executable ask entry, tick-ordered barrier resolution, adverse stop
handling, lifecycle censoring after an earlier real stop, deterministic
artifact safety flags, and immutable output behavior.

### `src/trading_app/research/multifidelity_protocol.py`

- `build_multifidelity_protocol()` records the owner-authorized retirement of
  the rejected protocol, separates M1 feature and tick-label roles, freezes
  development/embargo/HOLDOUT chronology, and defines monthly walk-forward
  windows and allowed/forbidden next steps;
- `validate_multifidelity_protocol()` verifies the internal payload hash,
  prospective chronology, sealed HOLDOUT, forbidden M1-only execution labels,
  and false training/order flags.

### `src/trading_app/data_storage/multifidelity_protocols.py`

- `write_multifidelity_protocol()` atomically writes an immutable protocol
  bundle and manifest hash;
- `load_multifidelity_protocol()` checks both the manifest file hash and the
  protocol's internal content hash before returning it.

### `src/trading_app/services/lock_multifidelity_protocol.py`

- `lock_multifidelity_protocol()` inventories every source and writes the
  generation-two protocol without reading future labels;
- `_m1_inventory()` verifies all 34 quality-OK bar chunks and 999,527 bars;
- `_tick_inventory()` verifies all 64 compressed tick chunks and 40,117,559
  ticks;
- `_fidelity_inventory()` and `_correction_inventory()` verify the evidence
  that justifies strict data roles;
- `_retired_protocol_inventory()` preserves the old protocol hash and marks it
  ineligible for promotion;
- `_validate_common_provenance()` prevents broker, symbol, pricing, or timestamp
  normalization mixing.

### `tests/test_multifidelity_protocol.py`

Tests owner-authorized boundary reset, prospective chronology, strict M1/tick
roles, immutable storage, tamper detection, broker mixing rejection, and false
HOLDOUT/training/order flags.

### `src/trading_app/services/generation2_development_dataset.py`

- `build_generation2_development_dataset()` verifies the generation-two
  protocol and bound M1/tick requests, calculates only needed five-minute
  features, builds tick labels, and writes no model;
- `_development_features()` streams the complete 34-month M1 series but keeps
  only April--July five-minute checkpoints and past-only feature values;
- `_fold_roles()` assigns April/May/June chronology and excludes any label whose
  future horizon crosses a fold boundary;
- `_build_barrier_cases()` uses past M1 average ranges for geometry and real
  ask/bid ticks for entry and exit truth;
- `_barrier_side()` censors missing tick minutes instead of inventing paths;
- `_build_positions()` creates model-free hourly LONG/SHORT cohorts with 1.5x
  and 2x past-range protective stops;
- `_iter_lifecycle_rows()` emits five-minute states and 5/15/60-minute
  HOLD-versus-CLOSE labels using real executable sides and exact stop touches;
- `_write_dataset()` stores features, barrier labels, lifecycle labels, quality,
  request, manifest, hashes, and false HOLDOUT/training/order flags atomically.

### `tests/test_generation2_development_dataset.py`

Tests chronological fold assignment and boundary purge, real ask entry and
ordered bid exit, lifecycle feature references, tick-close utility, three-file
hash manifests, and sealed HOLDOUT/training/order flags.

### `src/trading_app/services/generation2_lifecycle_baseline.py`

- `run_generation2_lifecycle_baseline()` hash-checks the generation-two source,
  trains fixed logistic models for 5/15/60 minutes in both chronological folds,
  and reports validation utility without opening HOLDOUT;
- `_load_features()` accepts only quality-OK five-minute feature rows;
- `_load_matrices()` joins lifecycle timestamps to features and obeys each
  horizon's stored TRAIN/VALIDATION/EXCLUDED role;
- `_lifecycle_vector()` combines entry and current M1 context with side, stop,
  elapsed time, unrealized result, MFE, MAE, and stop distance known at that
  checkpoint;
- `main()` prints accuracy for context but makes `ALWAYS_CLOSE`-relative tick
  utility and the promotion decision explicit.

### `src/trading_app/data_storage/generation2_model_artifacts.py`

`write_generation2_lifecycle_artifact()` atomically saves all six models,
TRAIN-only means/scales, request, report, and file hashes. It refuses unsafe IDs
or a pre-existing artifact and records training true, HOLDOUT false, orders
false.

### `tests/test_generation2_lifecycle_baseline.py`

Creates April/May/June synthetic rows, proves both walk-forward folds and all
three horizons train, verifies immutable output and safety flags, and leaves a
deliberately invalid HOLDOUT file that the command must not open.

The same test file now also builds a synthetic point-in-time macro snapshot and
proves that the paired run uses identical model settings, persists a distinct
macro artifact, keeps HOLDOUT/orders disabled, and rejects a mismatched epoch
count rather than allowing an unfair comparison.

### `src/trading_app/services/generation2_macro_lifecycle_baseline.py`

`main()` is the dedicated paired macro command. It calls the shared
generation-two trainer with a verified local FRED snapshot and price-only
reference, then prints macro utility, price-only utility, and the delta for
every fold/horizon.

### Generation-two macro additions in
`src/trading_app/services/generation2_lifecycle_baseline.py`

- `_load_macro_features()` applies existing revision-aware `available_at`
  logic to every lifecycle checkpoint and refuses missing coverage;
- `_load_matrices()` can append the state-time macro vector without changing
  lifecycle membership;
- `_paired_price_only_comparison()` hash-checks the reference, requires exact
  training settings, and reports aggregate and LONG/SHORT deltas;
- `run_generation2_lifecycle_baseline()` writes either price-only or paired
  macro reports through the same training/evaluation path.

### Generation-two macro support in
`src/trading_app/data_storage/generation2_model_artifacts.py`

`write_generation2_lifecycle_artifact()` accepts only the declared price-only
or price-plus-macro source type and retains atomic files, hashes, sealed
HOLDOUT, and disabled-order guarantees.

### `src/trading_app/services/generation2_lifecycle_robustness.py`

- `run_generation2_lifecycle_robustness()` verifies the development dataset,
  frozen price/macro artifacts, and local macro snapshot before scoring;
- `_load_frozen_artifact()` restores each fold's saved 60-minute weights,
  bias, mean, scale, and threshold only after checking every artifact hash;
- `_first_position_records()` selects the first validation state once per
  hypothetical position and does not substitute later states when it is
  censored or lacks a quality-OK feature;
- `_probability()` reproduces frozen HOLD probabilities without fitting;
- `_summarize()` aggregates utility by month, day, side, and stop candidate,
  recalculates without partial July and the best day, and measures top absolute
  position/day contribution shares;
- `_interpret()` applies fixed mean, no-July, paired-improvement, positive-day,
  and concentration checks.

### `tests/test_generation2_lifecycle_robustness.py`

Builds synthetic generation-two price and macro models, runs the frozen audit,
proves one validation decision per position, checks no-July output and safety
flags, and verifies immutable audit IDs.

### `src/trading_app/data_storage/diagnostic_reports.py`

`write_diagnostic_report()` now permits the declared generation-two robustness
source while preserving its existing atomic request/report/manifest hashes and
false HOLDOUT/training/order flags.

### `src/trading_app/research/generation2_entry.py`

- `EntryMatrix`, `EntryStandardizer`, and `EntryModel` define the three-action
  entry research data and softmax model;
- `fit_entry_standardizer()` calculates preprocessing from TRAIN only;
- `train_entry_model()` performs deterministic chronological Adam training;
- `evaluate_entry_model()` applies the fixed confidence-to-NO_TRADE rule and
  reports utility, coverage, classification, month, and predicted-side metrics;
- `entry_references()` calculates NO_TRADE, always-LONG, always-SHORT, and
  non-tradable hindsight-oracle references.

### `src/trading_app/services/generation2_entry_baseline.py`

- `run_generation2_entry_baseline()` trains each fold/candidate combination and
  applies positivity, best-constant, and month-stability gates;
- `_load_entry_matrices()` joins only quality-OK M1 features to complete
  bid/ask tick outcomes and preserves stored chronology;
- `_target_action()` catches disagreement between saved `best_action` and
  executable LONG/SHORT net ticks;
- `main()` prints utility and no-skill references for all four experiments.

### `src/trading_app/data_storage/generation2_entry_artifacts.py`

`write_generation2_entry_artifact()` atomically persists all four models,
TRAIN-only mean/scale arrays, reports, requests, and hashes with false
HOLDOUT/order flags.

### `tests/test_generation2_entry_baseline.py`

Creates synthetic April/May/June tick-utility labels for both candidates,
trains both folds, verifies references and immutable IDs, and confirms no
HOLDOUT or order path is enabled.

### Boosted support in `src/trading_app/research/generation2_entry.py`

`evaluate_entry_probabilities()` applies the same threshold, classification,
coverage, utility, action, and month metrics to probabilities from logistic or
another model family. This prevents the tree from receiving easier scoring.

### `src/trading_app/services/generation2_entry_boosted.py`

- `EntryBoostedConfig` freezes one small tree configuration;
- `run_generation2_entry_boosted()` trains one tree per fold/candidate on the
  same matrices as logistic and requires positivity, best-constant, logistic,
  and month-stability gates;
- `_load_logistic_reference()` hash-checks the exact paired artifact and
  rejects dataset, candidate, threshold, or HOLDOUT mismatch;
- `main()` prints tree utility, logistic utility, and paired delta.

### `src/trading_app/data_storage/generation2_entry_boosted_artifacts.py`

`write_generation2_entry_boosted_artifact()` stores the four project-created
trees with joblib, plus immutable request/report/model hashes and false
HOLDOUT/order flags. Joblib files are trusted only after local hash validation.

### `tests/test_generation2_entry_boosted.py`

Builds the synthetic logistic reference, trains a tiny fixed tree for tests,
verifies all paired fold/candidate results, model persistence, immutable IDs,
and sealed HOLDOUT/orders.

### `src/trading_app/services/prospective_tick_collection.py`

- `collect_prospective_ticks()` loads and verifies the generation-two protocol,
  active ICMarkets Standard settings, and timestamp audit before appending only
  completed prospective UTC days;
- `build_prospective_tick_status()` verifies each compressed chunk and reports
  operational collection progress without loading labels or models;
- `_validate_protocol_settings()` prevents broker/server/symbol/pricing mixing;
- `_validate_dates()` rejects dates before 6 July and the unfinished current or
  future UTC day;
- `_quality_state()` marks out-of-order or outside-day ticks blocked while
  preserving gap/duplicate/spread measurements;
- `_validate_collection_request()` verifies the appendable root request and
  protocol hashes plus false label/scoring/HOLDOUT/order flags;
- `main()` provides separate `collect` and `status` commands.

The service reuses `data_storage/tick_history.py` for deterministic gzip rows,
daily immutable manifests, data hashes, chronology, duplicates, quote gaps and
spread percentiles. It does not contain an order API.

### `tests/test_prospective_tick_collection.py`

Uses fake historical ticks to prove appendable 6/7 July daily chunks, hash-
verified resume skips, operational-only status fields, no utility/profit
exposure, and safe rejection of pre-HOLDOUT or unfinished dates.

## Local generated-data cleanup note

The raw Exness M1 archive remains available. Three reproducible derived Exness
directories were removed on 4 July 2026 to recover about 1.1 GB after E: reached
6 MB free: `exness-xauusdm-m1-features-full-01`,
`exness-xauusdm-path-labels-full-01`, and
`exness-xauusdm-model-ready-full-01`. They are not source code and can be
recreated from the retained raw archive.

### `src/trading_app/services/mt5_bar_history.py`

The existing collector was reused to create
`icmarkets-xauusd-standard-m1-full-01`; its earlier pricing-type enhancement
ensures this 34-month source cannot be silently confused with Raw Spread data.

<!-- management-unsent-20261030-start -->
## October 30: unsent SL/TP repair files

- p2/demo/management_execution.py:check_send_time distinguishes pre-send expiry
  and stale quote; automatic runner can retry a proven unsent check.
- p2/demo/native_broker.py:records NOT_SENT proof before continuing, bounded
  refresh attempts, preserves uncertain sends and original risk/deadline checks.
- p2/demo/management_retry.py:revalidates ownership and supersession for no-send
  records as well as explicit broker rejections.
- p2/demo/provisional.py:records both detail-allocation outcomes and preserves
  aliases after a known-unsent timing rejection.
- tests/test_p2_management_unsent.py:12 native adapter timing/failure tests.
- tests/test_p2_management_unsent_stream.py:9 full-controller BUY/SELL streams.
- docs/p2_management_unsent_recovery.md:behavior,184 distinct test results,
  unchanged settings, saved-incident recovery and deployment limitations.

Runtime paths above are under src/trading_app. Private test evidence remains
under data/p2/reports/management_unsent_20261030, outside Git.
<!-- management-unsent-20261030-end -->

portal/account_register_fields.html supplies the shared modal form. portal/account_register.html, account_steps.html, account_readiness.html, account_credentials_form.html and account_setup.js implement browser-based registration, staged connection and in-place results. operations/enrollment.py returns the reason for declined verification without changing its eligibility checks.

portal/packages.html, billing_editor.html, packages.css and packages.js implement the owner's billing tabs, paged catalogue and task-specific editors. payment_quotes.html, payment_receipts.html and payment_routes.html share the existing payment displays with the subscription page.

Owner demo components (November 6): p2_owner_console.py controls the original Exness process, p2_owner_evidence.py reads private journal evidence, portal/legacy_console.py exposes the owner screen, operations/publisher_setup.py validates publish-only credentials, and product_demo_console_acceptance.md records their acceptance boundaries.

Product account code map (Nov 7) — Account activation, host supervision and terminal preparation live in web/operations/automation.py, managed_host.py and terminal_activation.py; web/trading/lot_rules.py and account_removal.py handle per-account edits and deletion. web/scripts/demo_pair_acceptance.py runs isolated signed demo sequences. See [acceptance](product_account_self_service.md).

Telegram product, November 7 — web/operations/enrollment_probe.py verifies mode, identity, permissions and symbol capabilities. approval_renewal.py extends an explicitly delegated existing approval under its account key. publisher_setup.py selects reviewed channels. web/operations/management/commands/product_broker_policy.py publishes an owner-reviewed broker policy. src/trading_app/p2/demo/product_source.py binds product quotes to a verified gold contract. account_messages.py freezes decision evidence for portal/templates/portal/signal_history.html. Product database migrations operations/0023–0025 and trading/0005 store decisions, capabilities, renewal delegation and provisional identities.

Shared base onboarding — web/operations/provisioning.py pins the base and creates private account folders. automation.py selects reviewed policies. enrollment.py verifies server/login identity across broker labels. mt5_directory.py searches the signed terminal's company directory. enrollment_probe.py handles fresh/retried connections. web/scripts/demo_pair_acceptance.py and shared_base_browser.py exercise real terminal setup from Chromium in a disposable database.
Dispatch timing uses web/operations/terminal_resources.py, the product_terminal_resources command and account_messages.py for first native attempt evidence.

### November 7 local acceptance and lost-reply fix
- `web/scripts/demo_pair_acceptance.py`: fresh shared-base execution preflight, isolated two-role worker recovery, lifecycle testing and flat-only terminal cleanup.
- `web/scripts/demo_acceptance_probe.py`: read-only exact-demo identity, exposure, permissions and clock-correct quote check; cannot send orders.
- `tests/test_demo_acceptance_probe.py`: wrong identity/mode, stale/invalid quote, exposure and permission regression coverage.
- `src/trading_app/p2/demo/native_broker.py`: confirms exact management effects after a missing send response before deciding whether to halt; no blind resend.
- `tests/test_p2_account_controller.py`: eight BUY/SELL restart, EXTRA/details, SL/close and failure-sequence variants.
- `web/operations/terminal_resources.py`: bounded timing summary that excludes invalid legacy timestamps.
- `docs/product_local_acceptance_20261107.md`: current real-demo evidence and explicit remaining acceptance gates.

## November 7 — shared execution and automatic rollover files

- `web/operations/account_mode.py`: exact registered Demo/Real enrollment code.
- `web/operations/credential_rollover.py`: lease-bound successor key issuance, immutable manifest replacement, lost-response retry and predecessor retirement.
- `web/worker_gateway/migrations/0003_credential_rollover.py`: key predecessor and handover timestamp schema.
- `web/operations/runtime_lease.py`, `web/worker_gateway/api.py`: pass the authenticated key identity into rollover; retain policy/scope checks.
- `src/trading_app/p2/demo/account_runtime.py`, `account_launcher.py`, `account_emergency.py`: adopt the successor in normal and closure-only workers.
- `account_adapter.py`, `product_source.py`, `engine.py`, `native_broker.py`, `group_reservations.py`: shared mode-bound broker execution; legacy demo commands remain demo-only.
- `tests/test_p2_account_modes.py`, `tests/test_p2_account_terminal_mode.py`, `web/operations/test_credential_rollover.py`: shared execution/failure tests, permission-mode checks and concurrent key handover.
- `docs/product_shared_execution_20261107.md`: outcome, final validation, commands and remaining acceptance by category.


## November 8 — clean-base acceptance record

- `docs/product_clean_base_acceptance_20261108.md`: completed stale-reference cleanup, unchanged-policy proof, executed test commands/results and explicit remaining owner/customer panel acceptance. Private reset evidence and database backups stay outside Git.


## November 8 — cold terminal startup and status checks

- `web/operations/enrollment_probe.py`: bounded protected startup, dated terminal journals and vendor update handover/deferral shared with permission activation.
- `web/operations/trading_terminal_probe.py`: exact-account cold activation, protected credentials across permission restart and sanitized startup diagnostics; no order submission.
- `tests/test_p2_account_terminal_startup.py`: cold/restart/failure/exposure/journal/update regressions. `test_p2_account_terminal_mode.py` also checks that existing-terminal initialize receives no blind login credentials.
- `web/operations/account_activity.py` and `test_activity_clock.py`: compare heartbeat timestamps against read completion; preserve future/stale, pause and lease rejection.
- `docs/product_clean_base_acceptance_20261108.md`: actual three-account owner/customer panel results, limits, commands and remaining whole-tree recovery work. Private evidence and encrypted test fixture remain under ignored data/product_platform.


## November 8 — account process recovery files

- `web/operations/managed_host.py`: scheduler-owned startup on Windows, advisory-lock host ownership and heartbeat during bounded recovery.
- `web/scripts/product_host_recovery.ps1`, `product_task_hidden.py`, and `web/operations/management/commands/product_managed_host.py`: hidden, unlimited-lifetime host task; starts only for committed activated-account intent.
- `web/operations/automation.py`: saves activation intent before asking Windows to start the host.
- `web/operations/account_supervisor.py` and `account_auto_recovery.py`: owned-child failure diagnostics, bounded reconciliation/restart, fresh-observer gating and healthy-run retry reset. Temporary child output is discarded after extracting a bounded safe code.
- `web/operations/terminal_activation.py` and `trading_terminal_probe.py`: exact approved terminal restoration with protected login and empty chart profile; no order submission.
- `web/operations/fleet.py`: recovery requests a fresh read without stealing an in-progress observer lease.
- Recovery tests: `test_account_supervisor.py`, `test_account_auto_recovery.py`, `test_managed_host_recovery.py`, `tests/test_p2_account_terminal_startup.py`, `web/scripts/test_product_task_hidden.py`.
- `docs/product_recovery_20261108.md`: fault-test outcomes, limitations, panel instructions, commands and remaining phases. Private actual-account evidence stays under ignored `data/product_platform/acceptance/recovery_20261108/`.

2026-11-19 — 8.4f · web/trading/exness_report.py signs read-only report requests. web/trading/partner_verification.py binds full client UUIDs to profiles. Migration 0009 preserves existing worker continuity. web/trading/test_partner_verification.py covers claims, retries, permissions and concurrency. [Phase 8.4f runbook](product_exness_partner_verification.md)

2026-11-19 — 8.4f / 8.7: web/operations/readiness.py contains the bounded owner partner-report check; the product_readiness command and /help/exness/ POST view use the same service. web/portal/static/portal/partner_readiness.js displays the result inline. [Verification runbook](product_exness_partner_verification.md) The existing `src/trading_app/p2/signals/evidence_audit.py` JSON/HTML report now joins receipt, preparation, native send count and confirmation-to-deadline timing by exact revision and allocation. Missing evidence stays unknown.

2026-11-19 — Local 8.6g / 8.8c: `src/trading_app/services/p2_amendment_latency.py` summarizes UTC windows, `p2/signals/evidence_audit.py` links native intents, `p2/demo/provisional.py` records preparation and preview durations, and `tests/test_p2_amendment_latency.py` checks coverage and denominators. [Amendment timing runbook](product_amendment_latency.md)

2026-11-21 — `web/portal/static/portal/panel_actions.css` styles labelled panel actions; `account_controls.html` groups per-account actions; the owner trial link in `account_access_status.py` opens the inline extension form in `web/billing/templates/billing/customer.html`, submitted through `web/billing/portal.py` using audited trial extension and revision checks.

2026-11-21 — `web/portal/templates/portal/extension_dialog.html` provides the shared owner dialog. `web/portal/static/portal/extension_dialog.js` handles focus, dismissal, scoped save and feedback. `extension_dialog.css` provides entrance, exit, backdrop and reduced-motion styles.

2026-11-21 - Owner package actions: `web/billing/commercial.py` validates, serializes and audits catalogue actions; `web/billing/portal.py` and `billing/package_action.html` implement owner-only confirmation. `portal/packages.html`, `portal/packages.js` and `portal/packages.css` expose the controls and update the filtered catalogue. `product_billing.py` provides the equivalent command.

2026-11-21 - `web/billing/forms.py` defines separate trial, monthly grace, and profit-sharing forms. `web/billing/portal.py` scopes each owner settings route. `web/billing/templates/billing/settings.html` and `web/billing/static/billing/plan-settings.css` present each task, current terms, keyboard switch and feedback. `web/billing/commercial.py` merges the submitted policy fields under a database lock.

2026-11-21 - The populated Plans list is rendered by `web/portal/templates/portal/packages.html`; `web/portal/static/portal/packages.css` controls its desktop table, narrow card layout and filters. `web/portal/test_browser.py` verifies actual column and action alignment.

2026-11-21 - web/billing/catalogue.py owns authenticated offer comparison, confirmed purchases and the owner sales inbox. billing/offers.html and billing/sales.html render those journeys. billing.0017 introduces fixed monthly pricing and sales requests. trading.0010 distinguishes the original Exness claim from other profiles presenting the same verified identity. web/trading/partner_verification.py checks for outstanding original-profile dues.

8.4f / 8.3: web/operations/enrollment_probe.py records broker permission alongside authenticated identity. web/operations/enrollment.py runs the partner check after real login proof. web/operations/automation.py rechecks a restricted login before execution setup, and web/portal/recovery_feedback.py explains broker-disabled trading.

8.4f / 8.3: web/portal/views.py rejects a newly proved conflict during Add account. web/trading/account_removal.py discards that new registration while preserving the cross-profile identity link.

- `web/billing/catalogue.py` and `web/billing/templates/billing/offer_cards.html` serve public and panel offers, sign-in handoff and the owner preview.
- `web/billing/account_choices.py` allocates trading slots under the subscription lock and delivers queued activation requests on the assigned host. `web/billing/test_account_choices.py` covers duplicate receipts, queued recovery and competing slot reservations.

- `web/scripts/check_paid_host_connection.py` checks a test receipt against real read-only Exness evidence in a disposable local database. `web/operations/management/commands/product_managed_host.py` handles paid starts from idle Windows hosts and `web/operations/managed_host.py` checks new paid starts while managing existing workers.

2026-11-23 · Account deletion. `web/trading/account_removal.py` validates and commits removal. `web/operations/terminal_cleanup.py` scopes process and folder cleanup to the assigned Windows slot. `operations.0027_terminal_cleanup` persists retries. `product_account_delete` shares the panel checks. `web/operations/test_terminal_cleanup.py` covers slot release, file locks, isolation and recovery. [Runbook](product_account_self_service.md#terminal-cleanup-and-retry).
