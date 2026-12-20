November 17 — [MT5 update-recovery repair and exact test/status/reload commands](product_mt5_update_recovery_20261117.md). Both affected workers recovered after the authorized reload. Use Accounts → status / Signal history; do not replay missed messages or repeat recovery while Listening. No new environment variables.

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

## Account expiry — November 16

Normal UI: **Accounts → card notice → Renew permission & resume**, or the billing action for trial/payment expiry. The admin's customer billing action opens that customer's billing record. No command is necessary. Optional existing CLI equivalent (substitute values and reuse the UUID when retrying an uncertain response):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_automation resume --user USERNAME --account ACCOUNT_UUID --request-id REQUEST_UUID
```

[Tests, limitations and exact environment setup](product_account_expiry_ui_20261116.md). No new `.env` variables. Automatic renewal stays subject to its existing explicit opt-in; this repair does not change risk settings or activate accounts itself.

November 13 — [Real-account activation recovery repair](product_real_activation_recovery_20261113.md): same Accounts activation button, readable errors, corrected demo/real recovery and manual-position first start. See the report for exact no-order diagnostic and regression commands. No new environment variables.

November 13 — [Verification feedback and controls repair](product_verification_feedback_20261113.md) contains the exact isolated enrollment/browser test commands (30 passing tests). Normal UI: refresh Accounts → account → Connect account. No command or service restart is needed for these presentation fixes. No new .env variables.

November 12 — [Conditional-sizing verification](product_channel_sizing_check_20261112.md): 53 passing checks and 12 exact-equity sizing assertions. Existing read-only `web/scripts/check_channel_sizing_evidence.py --account ACCOUNT_UUID` now shows broker balance/equity and per-allocation sizing using account overrides. It sends no orders. Gateway reloaded and all four active workers recovered; no user restart required. Actual multiplied-order acceptance remains separate. No new environment variables.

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

[Exact test commands and limitations](product_partial_manual_reduction_20261110.md#operator-use). Normal controls: [Accounts](http://127.0.0.1:8000/accounts/) and the explicit customer/fleet view.

November 10, 22:24 Dhaka — existing 8.6e–f / 8.8c: [broker disconnect and SL-to-entry acceptance](product_broker_disconnect_entry_stop_20261110.md). Repaired persistent terminal/account-info recovery; exact identity still required, unknown execution effects still blocked. Actual Exness and IC Markets terminal disconnect/automatic reconnect passed without duplicate orders or peer interruption. Resting-order worker recovery passed. Follow-up SELL pair proved TP1 close, SL exactly at entry (IC 4027.10; Exness 4026.898), then TP2 close. 222 automated tests passed. All three original workers restored to Listening for signals; publisher alive; risk hashes and lot overrides/revisions unchanged. Demo functional-test net -26.59 USD. No new environment variables or migrations. ML untouched. Longer actual internet/broker-server outage and uncertain native-response acceptance, partial manual reductions, historical audits and sustained capacity remain. Earlier runtime observations below are historical.

Normal controls: [Accounts](http://127.0.0.1:8000/accounts/) → each account's status, Signal history and Reports. Customer accounts use the explicit customer/fleet view. [Exact regression and opt-in demo-test commands](product_broker_disconnect_entry_stop_20261110.md#panel-and-operator-reference) include `--terminal-recovery --setup-only` (no order instructions) and `--entry-stop-only --entry-stop-side SELL` (one bounded demo pair per broker). These are developer acceptance tools, not startup commands; source workers must be stopped/flat and verified test evidence reconciled before restoration.

Final November 10 check, 18:02:13 Dhaka: the tested fix is loaded into a new managed host; all three original workers are Listening for signals, publisher alive, all accounts flat. Saved risk hashes and lot overrides/revisions are unchanged.

November 10 continuation: [extended outage repair and test results](product_extended_recovery_20261110.md). The three-minute isolated gateway test reproduced a restart-budget defect, then passed on both Exness and IC Markets after repair. Known gateway outages now wait 60 seconds between read-only recovery attempts without consuming the crash budget; uncertain broker effects still block. No test orders were sent. Risk/lot rules and ML unchanged; no new environment variables.

Normal controls remain in [Accounts](http://127.0.0.1:8000/accounts/). [No-order recovery tests and commands](product_extended_recovery_20261110.md#panel-use-and-optional-operator-commands) include the explicit `--setup-only --gateway-outage-seconds 180` acceptance mode. This is not a normal startup command; stop only the participating flat source workers first, then reconcile and restore afterward. Customer processes are separate from the isolated test.

November 10, 16:26:42 Dhaka: [manual trading, cashflow and natural-fill recovery](product_cashflow_natural_acceptance_20261110.md). All three account workers are Listening for signals with the tested cashflow fix loaded; final broker checks found no open positions or pending orders. Risk/lot settings unchanged. Actual natural fills and 30-second isolated gateway recovery passed on both brokers; favorable-price SL-to-entry remains unproven. No new environment variables. Earlier runtime observations below are historical.

Normal operation remains through [Accounts](http://127.0.0.1:8000/accounts/): status, Signal history, Reports and existing activation controls. [Regression and opt-in demo acceptance commands](product_cashflow_natural_acceptance_20261110.md#optional-operator-verification-commands) are documented separately; the natural-fill script sends demo orders and is not a startup command. It requires the participating owner workers stopped and accounts flat, with verified test evidence import and read-only reconciliation before restoring original workers.

November 10, 15:44 Dhaka: [ordinal targeting and actual pending replacement](product_ordinal_replacement_20261110.md). All three workers are Listening for signals with tested code loaded. Exness and IC Markets pending replacement, old-reference isolation and final cancellation passed; no filled trades or realized P&L in this test. Risk/lot settings and ML unchanged. No new environment variables.

November 10, 15:08 Dhaka: [actual broker results and recovered workers](product_recovery_pending_acceptance_20261110.md). Both Exness halts were reconciled; all three workers are Listening for signals with tested code loaded. Both brokers passed pending placement/cancellation, independent worker recovery and subsequent market-pair TP1/TP2 closes. Break-even was not demonstrated in that run. All accounts were flat; risk/lot rules unchanged. No new environment variables. Earlier dated runtime observations below are historical.

November 10, 13:10 Dhaka: [new pending/targeting/recovery fixes and verification commands](product_pending_target_recovery_20261110.md). Code tested but not loaded into existing workers. IC Markets was Listening; both Exness workers needed reconciliation. No orders sent or services restarted in this continuation. No new environment variables. Earlier reload notes below describe earlier checks.

November 10: [loaded fix, corrected reports, migrations and exact verification commands](product_reload_reporting_20261110.md). Reporting migrations0008/0009 applied locally; workers already reloaded. No new .env variables.

November 10 / existing Phase 8.6g: **Operations -> Local resource measurements -> Start observation** now records bounded CPU/RAM windows with progress, coverage, gaps and stop controls, without trading actions. [Panel steps, equivalent commands and test results](product_resource_observation_20261110.md). No new environment variables.

November 9 reporting: **Trades & reports → TP1 / TP2 outcomes / Signal outcomes**. View/export from the panel; no trading commands are needed. [Outcome meanings, migration and isolated test commands](product_execution_outcomes_20261109.md). No new environment variables.

## November 9 — MFA recovery and isolated repair tests

Normal flow: `/profile/` → **Security and backup codes**. Generate codes using password + a fresh authenticator code. Lost device: `/login/` → email/password → **Use a backup code** → replacement authenticator setup. Password reset does not bypass MFA. Codes are displayed once.

Optional operator equivalent: `.\web\.venv\Scripts\python.exe web/manage.py product_mfa_codes --username platformowner`. It prompts privately; never put passwords/codes in command arguments.

Run product verification sequentially: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py`. It uses the isolated PostgreSQL test database, not the operational DB. See [repair record](product_local_repairs_20261109.md) for focused commands and results. No new environment variables.

November 9 current instructions: [broker onboarding, personal/customer workspaces, server equivalents and tests](product_broker_onboarding_20261109.md). Admins add broker names on Accounts; users type their account server/login/password. Prior dated setup restrictions below are historical. No new .env variables or trading start required for these UI repairs.

Account credentials, without displaying secrets: `.\web\.venv\Scripts\python.exe web/manage.py product_account_credential create --owner platformowner --account ACCOUNT_UUID` (repeat safely reuses a dedicated active key); replace create with list for read-only status. Same button: account configuration → Create or reuse account credential.

Current short start/status guide: [product_project_start_commands.md](product_project_start_commands.md).
November5: Accounts → **Account setup centre**, or `/controllers/setup/`.
Read-only equivalent: `.\web\.venv\Scripts\python.exe web/manage.py product_setup_status --owner platformowner --page 1`.
Append `--search Exness` to filter. It does not start terminals or trading.

Sign-in uses **email + password → separate authenticator verification** for both customers and owners. No code field appears on the initial screen. First-time users set up their authenticator after entering valid credentials; enrolled users enter their code on the second screen. Existing passwords and accounts are preserved. Use `/login/` for the product and `/admin/` for owner administration. Internal usernames remain for management commands such as `changepassword platformowner`.

Authentication regression test (isolated PostgreSQL): ` .\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts portal.test_home tests.test_browser_foundation`

Current stopped-account closure / recovery commands: [product_emergency_recovery.md](product_emergency_recovery.md).
Read-only local CPU/memory screen and CLI: [product_terminal_resources.md](product_terminal_resources.md).
Current owner Close all commands: [product_close_all.md](product_close_all.md).
Bounded gateway-loss recovery/status: [product_automatic_recovery.md](product_automatic_recovery.md).
The Close all request can close real demo exposure; its status command is read-only.

Customer provenance after capture import: `.\web\.venv\Scripts\python.exe web/manage.py product_report_attribute --product-account --owner platformowner --account ACCOUNT_UUID --file "PRIVATE_BROKER_CAPTURE.json"`. Current phase checklist: [product_remaining_work.md](product_remaining_work.md).

Current owner configuration / recovery commands: [product_account_configuration.md](product_account_configuration.md). No trading start or settings migration is implied.

# Start, stop and test the Django product

**November 4 current checkpoint:** [Account runtime and owner commands](product_account_runtime.md).
Account start/stop/restart requests, host supervisor and observed process status
are now implemented. Actual customer trading activation/acceptance is still
pending; older checkpoint notes below describe their state when written.
The website remains one Django project: `.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000`.
New read-only status: `.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID`.

Live queue status/tests: [product_live_message_transport.md](product_live_message_transport.md). Read-only: `.\web\.venv\Scripts\python.exe web/manage.py product_live_signals status --owner platformowner --account ACCOUNT_UUID`.

Account controller/session integration and isolated test commands: [product_account_controller.md](product_account_controller.md). Customer trading activation remains unavailable.

Account-native adapter and per-send authorization checkpoint:
[product_account_adapter.md](product_account_adapter.md). New read-only commands:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_dispatch_access --user platformowner --account ACCOUNT_UUID --operation management
.\web\.venv\Scripts\python.exe web/manage.py product_native_authorization status --owner platformowner --account ACCOUNT_UUID
```

Replace ACCOUNT_UUID with the UUID in the product account page URL. These commands
cannot activate trading. The HMAC native-grant transport is separately disabled;
no actual .env flag, account approval or risk policy was changed. Do not enable it
as a substitute for the unfinished message-to-order worker integration.


Submission recovery record screen/CLI and tests: [product_submission_recovery.md](product_submission_recovery.md). Rehearsal only; actual sending is not connected.

Account interpretation and email checks: [product_account_interpretation.md](product_account_interpretation.md).
From the repository root:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py root_mfa platformowner --status
.\web\.venv\Scripts\python.exe web/manage.py product_email_check
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open Controllers → Email connection check, or Message delivery rehearsal.
Ctrl+C stops the Django website only; repeat runserver to start it again.
Email check sends no mail. November 3 authentication still closes unexpectedly;
real email delivery is not accepted. Use a Google App Password from
https://myaccount.google.com/apppasswords after enabling 2-Step Verification;
put the 16 characters without spaces in WEB_EMAIL_PASSWORD in web/.env.
Never paste this password into chat. The existing risk settings and broker
presets require no changes. Full replay/interpretation commands and tests are
in the linked guide; no new background task is installed.


Owner message delivery rehearsal and exact commands: [product_message_inbox.md](product_message_inbox.md). Replay transport only; it does not trade.

Secure demo enrollment: **Accounts → account → Secure demo connection**.
[product_secure_enrollment.md](product_secure_enrollment.md) documents credential
prompts, connection verification and the separate bounded onboarding/recovery loop.
No real trading is enabled by enrollment.

Terminal preparation (8.4e.1): **Controllers → Prepare account terminals**.
See [product_terminal_preparation.md](product_terminal_preparation.md) for the
matching `product_provision template/prepare/tick/status` commands and tests.
This prepares files and disabled capacity reservations; it cannot start MT5 or trade.

Owner observer buttons and matching server commands are now documented in
[product_account_operations.md](product_account_operations.md). Go to Controllers
→ Status, controls & server commands. This is read-only observation; actual
trading buttons remain pending8.6d.2/e. No broker credentials are needed for the
owner command interface.

<!-- whop-plan-20261102-start -->
Whop is the preferred planned payment provider; merchant approval and integration are pending. There are no Whop setup, webhook or renewal commands yet. Current manual-payment commands do not activate card subscriptions. See product_whop_payment_plan.md. Website commands below remain unchanged; no environment edits or service restart are needed for this plan update.
<!-- whop-plan-20261102-end -->

Open the repository in VS Code. Select **web/.venv/Scripts/python.exe** as the Python interpreter. These commands manage the product website only. They do not start, stop or alter demo trading.

## Start the website

Automatic owner reporting is now installed independently as the Windows task
`TradeAI-Product-Reporting`. It runs once a minute while signed in; MT5 and
PostgreSQL must be available. The demo controller is not required. See the
reporting section at the end for status, manual collection and disable commands.

In a VS Code PowerShell terminal:

```powershell
cd "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py runserver
```

Open **http://localhost:8000/**. This is the homepage. Use **Sign in** or **Create account**. No React, npm, Vite or second frontend server is required.

- Customer dashboard: http://localhost:8000/overview/
- Owner dashboard: the same sign-in/dashboard, using your owner login and authenticator code.
- Django administration: http://localhost:8000/admin/
- Read-only web health: http://localhost:8000/api/v1/health/

Keep that terminal open. **Ctrl+C stops the website.** Run the same command again to restart it. It does not close broker trades or stop the trading controller. If port8000 is already in use, open the URL first: your website may already be running. Do not terminate unrelated Python processes.

## PostgreSQL and initial setup

Your product uses **PostgreSQL on port5432**, configured in the private **web/.env** file. Keep its existing database name/user/password. PostgreSQL must be running before Django starts. Two projects can share a PostgreSQL server while using separate databases.

For an existing checkout/environment, apply updated dependencies and schema before starting:

```powershell
.\web\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py check
```

Expected: migrations applied or no migrations to apply; system check reports no issues. The custom authentication model is **accounts.User**. No SQLite fallback exists.

For a fresh machine only: create the environment with `python -m venv web/.venv`, install the requirements, create a separate PostgreSQL database, and edit **web/.env** using **web/.env.example**. Generate private Django, fingerprint and MFA encryption keys; never use the example placeholders. Do not overwrite an existing .env. The root .env belongs to the trading application and is unchanged.

## Owner login and MFA

Run these once if you have not created your owner account. Enter credentials privately in your terminal:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py createsuperuser --username platformowner
.\web\.venv\Scripts\python.exe web/manage.py root_mfa platformowner
```

The second command is an optional server-side owner enrollment method and prints a private authenticator setup key. Add it to your authenticator app; do not share it. Alternatively, sign in with email and password and follow the setup screen. Both customers and owners complete authenticator verification on a separate screen. A code cannot be reused.

Lost-device recovery is a trusted server operator action, audited and invalidating prior owner MFA sessions:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py root_mfa platformowner --confirm-reset --reason "Owner replaced a lost authenticator"
```

## Customer signup, subscriptions and payments

Signup, email verification and password reset are implemented. **Real email delivery is disabled until you configure your mail service.** Edit only web/.env: WEB_IDENTITY_EMAIL_ENABLED, WEB_PUBLIC_URL, WEB_EMAIL_HOST, WEB_EMAIL_PORT, WEB_EMAIL_USER, WEB_EMAIL_PASSWORD, WEB_EMAIL_USE_TLS and WEB_FROM_EMAIL. Local public URL is http://localhost:8000; production needs HTTPS and tested TLS email delivery. Missing email configuration shows an explicit unavailable message. Do not disable verification to launch onboarding.

Owner navigation:

- **Packages:** publish packages, Binance Pay/USDT receiving instructions, invoices and quotes; review claimed payments.
- **Customers:** grant trials, inspect subscriptions and approve extensions.
- **Django admin → Billing policy:** default trial length, grace and extension limits.
- **Controllers / Incidents:** stored observations and command history. Real broker controls are intentionally disconnected.

Customer navigation: Accounts, Trades & reports, Subscription, Notifications, Profile and Help. Reports show imported broker captures; they remain empty until collection/import succeeds. Registering account metadata does not start trading. Dates in owner forms are explicitly **UTC**. Manual payment setup: [product_manual_payments.md](product_manual_payments.md).

A customer's payment claim never activates access. The owner must independently verify the receipt before approval. Receiving addresses/Pay ID belong in the private owner UI, never .env, Git or chat.

## Run automated tests

Tests use a **separate disposable PostgreSQL database on port55438**. Your website continues using5432. The isolated local test cluster already exists on this machine. Start it if stopped, then run one test suite at a time:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py status --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe -m playwright install chromium
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

Skip `start` if status says running. The test helper sets database variables only inside its child process; it does not edit .env. It creates/drops **test_product_templates**, not your product or trading database. Chromium is needed for actual browser navigation tests. Browser servers use temporary ports; your port8000 website can stay open.

Useful smaller suites:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal
.\web\.venv\Scripts\python.exe web/scripts/test_product.py worker_gateway
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_payments portal.test_browser.TemplateBrowserTests.test_payment_setup_customer_claim_and_owner_receipt
```

Expected: `OK`. The full current result is recorded in [product_django_migration_20261102.md](product_django_migration_20261102.md). Synthetic test screenshots are in data/product_platform/browser. No real trades or payments are sent.

Stop only the isolated test database when tests finish:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin "E:\Software\PostgreSQL18\bin"
```

This does not stop your PostgreSQL5432 server. Do not run the old local cluster `init` command over an existing .env.

## Maintenance and readiness

```powershell
.\web\.venv\Scripts\python.exe web/manage.py billing_tick --limit 100
.\web\.venv\Scripts\python.exe web/manage.py product_readiness
.\web\.venv\Scripts\python.exe web/manage.py makemigrations --check --dry-run
.\web\.venv\Scripts\python.exe -m pip check
```

`billing_tick` prepares monthly renewals from ten days before the paid end date and creates due renewal invoices, does not charge anyone or send orders. Success is BILLING_MAINTENANCE_COMPLETE with orders_sent:0. Production must schedule and monitor this job; no production scheduler was installed. `product_readiness` lists remaining release gates; **release_ready:false and execution_connected:false are expected**. Schema/dependency checks should report no changes/no broken requirements.

## Backup and verify recovery

The following variable holds backup metadata, not a password. This works with the configured local product database on5432 (or the isolated development database on55438):

```powershell
$productBackup = .\web\.venv\Scripts\python.exe web/manage.py product_backup create --bin "E:\Software\PostgreSQL18\bin" | ConvertFrom-Json
.\web\.venv\Scripts\python.exe web/manage.py product_backup verify --bin "E:\Software\PostgreSQL18\bin" --archive $productBackup.archive
```

Success: BACKUP_CREATED then RESTORE_CHECK_PASSED. Verification restores into a newly named disposable database, checks it and removes that temporary database. It never overwrites the source. Private archives/manifests remain in data/product_platform/backups. Keep encryption/signing secrets separately recoverable. These are local logical backups, not encrypted off-site production backups.

## Optional private FastAPI service

**Not needed to run the website. Disabled by default; simulation only.** It cannot place broker orders or control the existing demo controller. HMAC is for server-to-server requests; browser users continue using Django sessions/CSRF/MFA.

Read [product_worker_security.md](product_worker_security.md) before provisioning private worker keys or running the optional interface. There is no reason to enable it just to view the dashboard.

## Common failures

| Message | Meaning / action |
|---|---|
| Database connection refused | PostgreSQL at the configured host/port is stopped; start that database service. |
| Password authentication failed | Check web/.env credentials privately; do not change the trading .env. |
| Secret key configuration error | Set real private web keys; example placeholders are rejected. |
| Port8000 already in use | Open localhost:8000; an existing website process may already be serving it. |
| Email delivery unavailable | Configure/test SMTP before customer onboarding. |
| Owner MFA required / code rejected | Enroll owner authenticator; use a fresh code and correct system time. |
| CSRF403 | Reload the page and sign in through its normal origin; do not disable CSRF. |
| Blank trading reports | Run the read-only collector below for the intended registered account; check the report date range. |
| Test cluster unavailable | Start the isolated55438 test cluster; don't redirect tests into the product DB. |

The Django development server is for local use. Production hosting, TLS, mail, receiving-route acceptance, native app packaging and real worker integration remain deployment gates.

## Read your MT5 account into the dashboard — Phase 8.5

This is **read-only reporting**, not demo trading. It does not start/stop/resume the controller, place/modify/close orders, switch MT5 accounts or change risk settings. Collection is a single bounded run, not a scheduler or live feed.

1. Open the **MetaTrader 5 desktop application**, using the same account you normally view. This means the MT5 window, not a PowerShell trading command. Leave it connected; no broker password goes into the website or this command.
2. Your owner username is **platformowner**, created by you. If owner MFA has not been enrolled yet, run the following privately and add the displayed setup key to your authenticator app. Do not paste the key into chat:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py root_mfa platformowner
```

3. From the repository root, collect seven days and import them into your owner's reporting account:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_report_collect --register-owner-account --owner platformowner --broker Exness --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --days 7
```

This first registers a reporting-only owner account from the captured broker identity if it does not already exist. Repeats reuse the same account. It does not grant a subscription, bypass customer capacity or enable execution. Customer imports require a previously registered matching product account UUID instead of owner registration:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_report_collect --account PRODUCT_ACCOUNT_UUID --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --days 7
```

Use the exact broker label used at registration. The source server/login/environment must match the account fingerprint; masked login digits alone are never sufficient. The command uses the existing root venv only for the MT5 read client and web/.venv for PostgreSQL import. It does not load the root trading .env or import the trading controller.

4. Open http://localhost:8000/login/ and enter the email saved on your owner account and its password, then complete authenticator verification. **Overview → Broker account reports** shows balance/equity, positions and capture time; **Trades & reports** shows the imported deal rows. Refresh the browser after collection. Captures older than two minutes are labelled stale; that label does not mean the trading controller failed.

Success: `REPORT_IMPORTED`, counts, `orders_sent:0`, `controller_changed:false`. A new capture can legitimately show `new_deals:0`. Re-importing the identical file returns `REPORT_ALREADY_IMPORTED`. Neither case duplicates trades or accounting rows.

- `WAITING_FOR_MT5`: the specified MT5 application is not running. Open it manually; the collector will not deliberately launch it.
- `MT5_DISCONNECTED` / `MT5_READ_FAILED`: check MT5 connectivity; no empty snapshot or partial history is saved as success.
- Owner not found: create the owner login using the earlier createsuperuser command.
- Account mismatch: check intended registered broker/server/account; do not switch accounts automatically or override the fingerprint.
- Unsupported broker accounting type / changed source identifier: import is refused atomically. Preserve the private source file for investigation; no controller halt is created.

For capture-only or re-importing a saved file:

```powershell
.\venv\Scripts\python.exe web/reporting/mt5_source.py --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --days 7
.\web\.venv\Scripts\python.exe web/manage.py product_report_import --file "FULL_PATH_FROM_CAPTURE_OUTPUT.json" --register-owner-account --owner platformowner --broker Exness
```

Capture files contain private account data and stay under ignored data/product_platform/broker_reports. Do not upload them or commit them. The importer accepts absolute paths or repository-relative paths. Capture windows are1–31days, maximum10,000 deals/1,000 open positions; shorten the window if exceeded. The report does not yet infer bot/manual origin or reconstruct complete TP1/TP2 signal trades.

Targeted verification (start the isolated55438 test database as described above):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting portal.test_browser.TemplateBrowserTests.test_broker_capture_readonly_reports_responsive_and_private
```

This checks import identity, overlap/replay, atomic rollback, accounting, stale snapshots, collector failure behavior and browser report visibility. Real validation/results: product_broker_reporting_20261102.md.


## Saved controller status and incidents — Phase 8.5c

Open this repository in VS Code and select `web/.venv/Scripts/python.exe`. The website remains one Django project; MT5 does not need to be open for this file-only import. Do not run a demo trading command for reporting.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_controller_collect --owner platformowner
```

Success: `CONTROLLER_REPORT_IMPORTED`, `source_rows`, `new_rows`, `warnings`, `orders_sent: 0`, `controller_changed: false`. Repeat runs add only new evidence. `new_rows: 0` is normal. This command ends automatically and does not start a background job.

Sign in at http://localhost:8000/login/, then open **Controllers** (http://localhost:8000/controllers/) or **Incidents** (http://localhost:8000/incidents/). The **Saved controller evidence** panel shows the last heartbeat/state/reason, saved halt flag, recovery result and paginated diagnostics. Refresh after each import. These legacy workspace logs are owner-only; they are not assigned to customer accounts. More than 30 seconds without a saved heartbeat means current status is unknown, not proof of a crash. A recent report is not independent proof that trading is ready. A recovery check does not start trading; retained halt reasons may predate the latest flag.

- `MISSING_STATUS`, `MISSING_HALT`, `MISSING_RECOVERY`: that source file is absent; other valid evidence may import. Missing evidence does not clear past incidents.
- `INCOMPLETE_LOG_TAIL`: the last log line is still being written. It is deferred; repeat later.
- Source changed during read: retry the reporting command after the writer settles. No partial database import.
- Malformed evidence / timestamp / bounds failure: preserve source files for investigation. Nothing is deleted and no controller halt is cleared.
- Owner required: use the active superuser username you created, not a customer login.

Sources are fixed to this repository's `data/p2/reports/demo_controller.json`, `demo_restart.json`, `data/p2/demo/owner_demo/engine.json` and selected controller operations in `data/p2/logs/errors-*.jsonl`. No credentials, message bodies, balances, order records or raw exception text are copied. Import limits: 512 log files, 32 MiB total, 50,000 log rows. Missing legacy information cannot be reconstructed by importing.

Website start (only if not already running):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver
```

Ctrl+C in that website terminal stops the website only; repeat `runserver` to restart it. It does not stop/resume/restart demo trading. No new environment variables are required.

Tests use the separate disposable database, not the product database on port 5432:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting.test_controller_import portal.test_browser.TemplateBrowserTests.test_saved_controller_evidence_owner_navigation_and_stale_status
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin "E:\Software\PostgreSQL18\bin"
```

The targeted command verifies privacy, replay, failure handling, stale status and browser navigation; the full command runs all product regressions. This stop command stops only the isolated test database.


## Automatic product reporting — Phase 8.5d

Installed task: **TradeAI-Product-Reporting**. It runs every minute while you are
signed in and awake. It reads the already running MT5 account; it does not start,
stop or resume trading. No Codex usage is required for scheduled runs.

Check its Windows status and latest collection output:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File web/scripts/product_reporting_task.ps1 -Action Status
Get-Content data/product_platform/reporting-task.log -Tail 5
```

Success: LastTaskResult0 and CAUGHT_UP or NOT_DUE. WAITING_FOR_MT5 means open the
existing terminal and wait for the next minute. CATCHING_UP means bounded history
pages are still being imported. COLLECTOR_BUSY means another reporting tick owns
the lock. COLLECTION_FAILED preserves the previous checkpoint; inspect the owner
Controllers page and rerun the manual report collector for the specific reason.
None of these states indicate whether demo trading is running.

Disable or remove **only reporting**:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File web/scripts/product_reporting_task.ps1 -Action Disable
# Optional: remove the task, retaining reports and collection checkpoints.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File web/scripts/product_reporting_task.ps1 -Action Remove
```

Reinstall/re-enable using the existing private configuration (no credentials):

```powershell
$reportingConfig = Get-Content data/product_platform/reporting-task.json -Raw | ConvertFrom-Json
powershell.exe -NoProfile -ExecutionPolicy Bypass -File web/scripts/product_reporting_task.ps1 -Action Install -Account $reportingConfig.account -Owner $reportingConfig.owner -TerminalPath $reportingConfig.terminal
```

The temporary `$reportingConfig` variable holds the product account UUID, owner
username and terminal path. It does not hold a broker password. ExecutionPolicy
Bypass applies only to this launched PowerShell process, not Windows globally.
First-time setup on a different PC requires owner reporting registration first;
use the returned product UUID with Install. Never reuse another customer's UUID.

Run one bounded tick manually using the same saved configuration:

```powershell
$reportingConfig = Get-Content data/product_platform/reporting-task.json -Raw | ConvertFrom-Json
.\web\.venv\Scripts\python.exe web/manage.py product_reporting_tick --account $reportingConfig.account --owner $reportingConfig.owner --terminal-path $reportingConfig.terminal
```

## Attribution and captured-history audit — Phase 8.5e

Automatic reporting attempts owner-demo attribution after each successful import.
For a specific private capture, first import it, then verify its execution links:

```powershell
# Replace CAPTURE.json with the actual private capture filename.
.\web\.venv\Scripts\python.exe web/manage.py product_report_attribute --account $reportingConfig.account --owner $reportingConfig.owner --file "data/product_platform/broker_reports/CAPTURE.json"
.\web\.venv\Scripts\python.exe web/manage.py product_report_audit --account $reportingConfig.account --start "2026-10-01T20:51:29.173419+00:00" --end "2026-11-01T20:51:29.173419+00:00"
```

Use the desired timezone-aware start/end dates. ATTRIBUTION_VERIFIED reports new
bot links; repeats add0. Unmatched rows remain unknown. COVERED_ACCOUNTING_MATCHED
means imported capture coverage and accounting agree; it is not proof every
Telegram message was acted on. No command above sends orders.

Test the new reporting subphases in the isolated PostgreSQL test database:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting portal.test_browser
```

This checks imports, attribution, coverage, concurrency/recovery, privacy and
browser navigation. The existing full regression command remains
`.\web\.venv\Scripts\python.exe web/scripts/test_product.py`.

Multi-account reporting screen and task commands: [product_multi_account_reporting.md](product_multi_account_reporting.md). Existing task now uses fleet mode for all bound accounts.


## Existing installed terminal setup (8.4e.2)
Use Controllers → Terminal preparation → **Use an already installed account terminal**, then Accounts → **Connect account**. Existing files/account/report identity are preserved. The existing terminal must be running on its matching demo account. No orders are sent.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_provision adopt --owner platformowner --account ACCOUNT_UUID --template TEMPLATE_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_enrollment enroll --user platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_enrollment connect --user platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_enrollment status --user platformowner --account ACCOUNT_UUID
```
Enrollment prompts secretly; never put a password on the command line. Success: `DEMO_LOGIN_VERIFIED`. Both current Exness/IC Markets demo connections passed on November 5. A connection check does not activate a trading worker.


## Broker catalogue and hosting screens (November 5)
Owner: Accounts → Manage brokers, or Operations → Manage Windows hosting.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_brokers list --owner platformowner
.\web\.venv\Scripts\python.exe web/manage.py product_brokers save --owner platformowner --broker "BROKER" --server "EXACT-SERVER" --environment demo
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup list --owner platformowner
.\web\.venv\Scripts\python.exe web/manage.py product_host_setup save --owner platformowner --name windows-node-2 --label "Windows server 2" --capacity 1 --concurrency 1
```
Catalogue entries are registration choices, not trading permissions. Hosting registration does not buy/install/connect a server. Existing host limits cannot silently change through name editing.

UI and setup regression tests (isolated PostgreSQL, no orders):
```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_tables portal.test_browser trading.test_catalogue operations.test_existing_enrollment operations.test_host_setup
```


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
Keep web/.env and the encrypted key directory private.

### Local gateway certificate renewal

The local gateway uses 30-day HTTPS certificates. The renewal implementation checks the certificate at startup and once per hour while serving. At seven days remaining it issues a replacement. Workers read the managed `ca.pem` path on each new connection. Renewal keeps the encrypted leaf key and publishes the old and new public signing certificates together before replacing the leaf. A new handshake can use the replacement while established connections finish on the existing context. Both an expired leaf and an expired local authority can be recovered when the PC starts. A wrong key or damaged trust file requires attention.

Use **Windows hosting → Windows terminal limits → Worker connection** for certificate status. Use `product_gateway_tls status` to validate the files in PowerShell. The isolated acceptance suite exercises concurrent attempts, interrupted publication, expiry recovery, a real TLS connection across renewal and rejection of untrusted or wrong-host connections.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_gateway_tls operations.test_managed_host_recovery --keepdb
```

Do not reuse this localhost certificate for a public/live Windows node.

### Package catalogue and account allocation

Customers choose **Packages** in the panel. Owners open **Plans & payments > Customer preview**. Run the following from the `trade_ai` directory on deployment or to repeat isolated QA.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

In a separate terminal, with the disposable PostgreSQL cluster running:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_account_choices billing.test_commercial billing.test_commercial_browser billing.test_customer_access_cycle accounts.test_identity trading.tests --keepdb
```

The existing Windows host recovery check consumes queued starts. No additional environment setting or customer command is needed.

### Repeat the paid activation check on Windows

From `trade_ai`, run the billing and host regression tests against the disposable PostgreSQL cluster. Keep that test database for the second command.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_account_choices billing.test_customer_access_cycle billing.test_commercial_browser operations.test_account_access_status operations.test_account_supervisor --keepdb
.\web\.venv\Scripts\python.exe web/scripts/check_paid_host_connection.py
```

The second command is an operator test. Use an authorized real Exness test login included in the configured partner report. Enter its MT5 server, login and password at the hidden prompt, separated by spaces. It requires the existing local test cluster on port 55438, the configured partner credentials and the local MT5 Base installation. It submits the customer registration, records a test payment, invokes the scheduled host path with execution disabled, checks the customer card, rolls back the test database changes and closes its temporary terminal. A successful result reports the broker permission, the card label and the retained retry. The test does not demonstrate a running worker or send orders.
## Windows hosting capacity

From `trade_ai`, apply the migration and backfill existing paid customers before opening checkout:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py reconcile_windows_capacity
```

The second command reports available slots, reservations and open alerts. A zero available count means the next customer may sign up but cannot book more slots than the fleet can cover. Use **Operations → Capacity alerts & reservations** to review requests. Add or resize a prepared Windows host to clear a real shortage.

The existing `billing_worker` service drains alerts. Supervising this service in production is required for delivery and automatic reconciliation. Active owners with email addresses receive alerts when enabled. Enter extra emails and up to 20 private Telegram user IDs under **Notification settings**. Put the BotFather token in the private web and billing environment as `WEB_CAPACITY_TELEGRAM_BOT_TOKEN` and restart both processes when changing it. Follow the [private alert checklist](project_commands.md#private-telegram-alerts). Failed deliveries retry independently with backoff up to one hour. An accepted email means SMTP accepted the message.

Run the capacity regression tests against the disposable PostgreSQL cluster:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_capacity_reservations --parallel 1
```

