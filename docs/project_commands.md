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

# Project command reference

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

## P2 scaffold: commands available now (6 September 2026)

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

Current research direction: follow `docs/xauusd_research_plan.md`. The narrow
five-hour mean-reversion prospective experiment is retired as a promotion gate.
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
