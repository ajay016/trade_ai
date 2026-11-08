# Clean-base account acceptance — November 8, 2026

## Final panel acceptance — 16:11 UTC

**All three new demo accounts are activated and listening for signals.** This is verified onboarding/activation, not market-open fill acceptance or a declaration that the whole product is finished.

| Account role | Broker | Actual result |
|---|---|---|
| Owner | Exness | Separate terminal created from MT5 Base, demo identity and permissions verified; active worker |
| Owner | IC Markets | Separate terminal created from MT5 Base, demo identity and permissions verified; active worker |
| Test customer | Exness | Separate terminal created from MT5 Base, customer MFA and one-account trial used; active worker |

All three were registered, supplied with protected credentials, verified and initially activated through the real panel. No previously logged-in terminal was reused. Their executable hashes match the pinned base. The owner's accounts have no subscription. The synthetic customer uses a private, inactive-catalogue test package and a seven-day, one-account trial ending November 15; no payment was taken. Its email was deliberately marked verified as an audited local fixture, so this does not prove signup email delivery. The test login/MFA fixture is now current-user DPAPI-encrypted; no plaintext fixture remains.

Actual browser checks also confirmed:

- Customer sees only its own account; an owner's account URL returns `Account access denied`.
- Registering the customer's broker identity under the owner returns `Account identity is already registered`.
- A second customer registration returns `All subscribed account slots are already in use`.
- Customer screens omit owner commands; owner cards expose the three account controls.

### Bugs fixed during acceptance

- Permission setup now keeps the temporary encrypted login configuration and recognized first-run update deferral active until the exact terminal is inspected. Cold activation carries the approved credentials; attaching to an already-running terminal still checks identity before login.
- Startup waits for the actual `launched with` journal marker, not the earlier config-parsing marker. It reads dated terminal journals rather than accidentally selecting `metaeditor.log`, and recognizes a bounded vendor update handover. Unexpected exits remain failures.
- Startup failures retain specific sanitized error codes. Identity, executable hash/signature, account mode, exposure and broker-permission checks remain in place.
- Account-card heartbeat freshness is measured after reading the heartbeat. A heartbeat written during the request no longer falsely appears to be in the future. Stale/future evidence, missing leases and paused execution still prevent a listening status.

### Final tests and observed limits

- **11 native startup/mode tests passed** (0.403s): cold start, protected credentials, permission restart, open-exposure refusal, failed-start cleanup, journal selection/update handover, Demo/Real identity checks. MT5 is mocked in these tests; no real-money order was placed.
- **63 PostgreSQL product tests passed** (21.463s): provisioning, enrollment and account configuration, on the disposable test database.
- **4 status/browser tests passed** (9.861s): concurrent heartbeat publication, stale/future evidence, pause/lease checks and customer account-card browser flow.
- Actual panel/broker acceptance observed three independent terminals, three active worker leases and a healthy Telegram publisher. Final private evidence records **zero submission attempts, zero fills**, unchanged preset hashes and unchanged default lot rules. No `.env` or ML changes.

**Recovery gap discovered:** stopping the development web-server execution session also terminated its spawned host/worker process tree. The scheduled host recovery returned; owner Exness reconciled and resumed automatically. IC Markets and customer Exness remained blocked on stale broker observations/terminal connectivity. They were explicitly fenced, their terminal connections restored through the existing protected activation service, and their workers reactivated. The unresponsive IC test terminal required stopping its exact process after verifying an inactive worker, expired lease and zero sends. No broker position was closed. All three finally returned to listening. Do not claim unattended whole-machine/whole-process-tree recovery has passed.

| Category | Phase | Completed now / still left |
|---|---|---|
| Local PC | 8.4f / 8.6c.3b | Clean-base owner/customer registration, terminal creation, identity verification, entitlement checks and activation passed on three actual demo accounts. |
| Local PC | 8.6f | **Next implementation:** separate execution-host lifetime from the development web process and complete protected cold-terminal restoration plus fresh observation before worker recovery. Repeat a full process-tree/reboot recovery test. |
| Local PC | 8.6c.3c / 8.8c | Fresh-market signal → fills → SL/TP/close acceptance on these newly registered accounts is still left. No test fills were forced against the closed market. |
| Local PC | 8.5e / 8.6g / 2.1–2.2 | Historical attribution, sustained loaded capacity and the trading-day/message audit remain separate. |
| Live server | 8.7–8.8 | Windows service deployment, reboot/logoff recovery, monitoring and production acceptance remain. |
| Payment + email | 8.3–8.4 / 8.7 | Whop/crypto production settlement and domain/email delivery acceptance remain. |

Open **http://127.0.0.1:8000/accounts/**, sign in with the owner email/password/MFA, and inspect each card. These three accounts are already activated; do not run the old single-account controller alongside them. **Signal history** shows accepted/rejected decisions and reasons; **Reports** shows captured broker activity. **Disable automation** stops that account's worker, not its broker positions. Use the literal `127.0.0.1` address: another local project was observed answering `localhost:8000` after the web restart.

Additional regression commands:

```powershell
.\venv\Scripts\python.exe -m unittest tests.test_p2_account_terminal_startup tests.test_p2_account_terminal_mode
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_account_configuration operations.test_provisioning
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_activity_clock portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete
```

Private results/screenshots: `data/product_platform/acceptance/clean_base_20261108/`. The first owner screenshot precedes the heartbeat-display fix; `customer-final.png` is the final reauthenticated customer check. The following sections retain the earlier reset checkpoint for chronology.

## Completed setup

- The owner removed the old broker installations and generated terminal folders; only `E:\Software\MetaTrader5 Apps\MT5 Base` remained.
- The preceding reset removed the two old product accounts after both brokers confirmed no open positions or pending orders. The owner user, broker directory and reviewed policies were retained.
- Created a fresh private PostgreSQL backup before this cleanup. Removed two unused broker-specific template records and their duplicate presets only after verifying exact equality with the retained shared-base presets. No risk values changed.
- Rebuilt the shared executable snapshot from `MT5 Base\terminal64.exe` through the existing authorized provisioning command. Its SHA-256 and size match the retained approved binary. This rebuild copies the executable and broker directory, not a logged-in account profile. No old account terminal was reused.
- Verified: one shared template with valid files, zero product trading accounts, zero terminal slots and zero runtime controls. The Exness and IC Markets policy hashes are unchanged.
- No broker account was created or activated during this checkpoint. No order was sent. ML and environment files were untouched.

## Tests

- **92 passed**, 19.252 seconds: provisioning, enrollment, database identity uniqueness, account lifecycle, configuration, recovery and credential rollover.
- **6 browser tests passed**, 39.633 seconds: shared-base registration, customer account cards/lot fields/deletion, owner/customer connection flow, capacity rejection, runtime controls and broker/server selection.
- These tests used disposable PostgreSQL on port 55438 and synthetic broker responses. They do not prove that the three supplied demo logins have connected or activated after the reset.

## Remaining and dependencies

| Category | Phase | Remaining |
|---|---|---|
| Local PC | 8.4f / 8.6c.3b | Owner must sign in and complete MFA in the in-app browser. Then add the owner's Exness and IC Markets demo accounts through the real panel; verify independent terminal creation, permissions and activation. |
| Local PC | 8.4f / 8.6c.3b | Create a customer test user and add the separately supplied Exness demo. The operational catalogue currently has no package or billing policy; customer activation needs a legitimate trial entitlement. Admin-owned accounts remain subscription-exempt. |
| Local PC | 8.6c.3c / 8.8c | Capture actual per-account identities, worker heartbeats and activation outcomes. Market-open order acceptance remains distinct from file provisioning and simulated tests. |
| Live server | 8.7–8.8 | Deploy and verify Windows hosting, service identity, recovery, capacity and production acceptance; this cleanup does not complete deployment. |
| Payment + email | 8.3–8.4 / 8.7 | Whop/crypto production settlement and domain/email delivery acceptance remain separate. |

The next action is authenticated panel acceptance, not another implementation approval. Do not bypass owner MFA or report accounts as listening before observing their workers.

## Panel and operator reference

Open <http://127.0.0.1:8000/login/> and complete owner sign-in/MFA. Normal account setup remains **Accounts → Add account → Demo → broker/server/login → Connect account → save MT5 password → verify → Activate trading**. The broker verification and activation results must be checked separately.

Equivalent base-registration command (already run; no need to repeat):

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py product_provision template --owner platformowner --host local-pc --broker '*' --terminal-path 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe'
```

Success is `TEMPLATE_PINNED`; it creates no account, starts no terminal and sends no orders. `local-pc` is this machine's existing registered identifier, not a customer-entered broker server.

Regression commands:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_provisioning operations.test_enrollment trading.test_account_lifecycle trading.tests operations.test_account_configuration operations.test_account_auto_recovery operations.test_credential_rollover
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_owner_registers_shared_mt5_base_from_panel portal.test_browser.TemplateBrowserTests.test_customer_account_cards_lot_rules_and_delete portal.test_browser.TemplateBrowserTests.test_secure_demo_enrollment_customer_and_owner_flow portal.test_browser.TemplateBrowserTests.test_customer_register_account_and_capacity_failure portal.test_browser.TemplateBrowserTests.test_account_runtime_requests_and_commands portal.test_browser.TemplateBrowserTests.test_broker_catalogue_owner_edit_and_customer_search
```

Both must end in `OK`. Private cleanup evidence is under `data/product_platform/clean_base_setup_20261108.json`; credentials and account identifiers are excluded from this tracked document.
