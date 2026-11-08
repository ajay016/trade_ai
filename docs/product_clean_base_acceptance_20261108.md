# Clean-base account acceptance — November 8, 2026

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
