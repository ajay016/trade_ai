# NOWPayments and billing completion — November 14, 2026

## Current rollout plan · November 26

External sandbox evidence: a USD 25 hosted invoice displayed USDT BSC and delivered a signed notification through ngrok using the invoice callback URL. TradeHum returned HTTP 200 and fetched the matching sandbox receipt. The simulator returned finished with zero actually paid, which correctly resulted in review. Independent production settlement and the two-account manual test remain open.

Local implementation: new hosted invoices bind one USDT network. Select allowed networks in `WEB_NOWPAYMENTS_USDT_NETWORKS` (comma-separated `usdtbsc`, `usdttrc20`, `usdterc20`; local default BEP20). One network keeps Pay now direct. Multiple networks show a selection first. A fresh minimum check runs before reserving a checkout. A quote below the minimum offers manual payment. Legacy checkouts without a recorded network require receipt review. Migration 0023 was applied locally. Provider-hosted currency selection and an external signed sandbox callback still need merchant acceptance.

- [x] Review the merchant dashboard, hosted invoices and signed payment notifications. The existing checkout and provider suites passed 28 local tests with simulated provider responses.
- [x] Restrict new invoice requests and settlement to the selected USDT network and offer manual collection when the amount is below the provider minimum.
- [ ] Verify the actual hosted checkout enforces the selected network. Use direct payment creation if the merchant's hosted checkout allows customers to switch to another currency.
- [x] Exercise a provider-generated hosted sandbox payment through ngrok and verify its callback, matching receipt and zero operational credit.
- [ ] Verify a positive fully funded provider receipt and customer/owner panel results end to end. Duplicate delivery has local regression coverage.
- [ ] Before production, configure the live HTTPS domain and matching merchant credentials, verify the selected networks and callback delivery, and reconcile an authorized live receipt against its TradeHum invoice.
- [ ] **Separate open test — two-account manual payment (8.3 / 8.6 / 8.8c).** Wait for a second customer MT5 account under the owner's Exness affiliation with broker permission for automated trading. From an off state on both eligible accounts, record one manual package payment covering two seats. Verify both cards show Listening for signals, each account has a fresh worker heartbeat and exactly one worker start, and neither requires an Activate click. Place no real test trades. Gateway sandbox results do not close this item.

The sections below record the November 14 implementation.

## Scope and status

NOWPayments is the current crypto provider. Whop/cards are deferred by the owner. This work uses existing phases 8.3b–g, 8.4b–d/f/g, 8.5d–e, 8.2b–c and 8.8a,c; it does not introduce another phase series.

Implemented: hosted crypto checkout; signed callbacks followed by independent provider receipt lookup; durable checkout reuse and uncertain-result handling; duplicate and out-of-order receipt protection; monthly, lifetime joining and daily-profit invoices; partial-manual plus remaining crypto payment; separate sandbox evidence that cannot grant operational paid access; customer/owner payment status screens; owner payment-reference reconciliation; explicit selected-account activation after payment; daily catch-up and rotating evidence rechecks; statement correction reviews; verified external refund records and optional billing holds; package transitions with final-dues checks and lifetime membership retained; billing email outbox and explicit resend; separate Windows billing scheduler controls.

No trading process restart, broker order, operational lot/risk edit or ML change is part of this work. Paid activation exists as an explicit panel action and was tested with the execution service mocked, never against the owner's live workers.

## Normal screen navigation

- Sign in at `/login/`. Owner: **Plans & payments -> Billing settings** (`/packages/settings/`) sets trial days and publishes monthly/profit-sharing terms.
- Customer: signup can select a trial or package; verified email completes enrollment. **My billing** (`/billing/`) shows invoices, daily statements and **Pay with crypto**.
- **Pay with crypto -> Continue to crypto payment -> Open secure crypto checkout**. Customer chooses the coin/network at NOWPayments. Returning to the website does not confirm payment. **Check payment status** shows verified results without reloading the page.
- Owner: **Customers -> customer Billing & payments -> Record payment** for externally received manual payments. Paid invoices offer **Review and activate customer accounts**. Select and explicitly authorize accounts; no other customer's account can be selected.
- Owner can open an invoice's **Crypto checkout and receipt status**, enter its NOWPayments payment ID, and independently check a missing notification. A creation timeout never creates another invoice automatically.
- **My billing -> Change or resume package**. Monthly access continues until its paid end. Leaving profit sharing stops new entries and waits for all final closed-position statements and dues. The new monthly cycle starts at its verified payment time. A returning lifetime member keeps the original purchased profit-sharing terms and is not charged another joining fee.
- Owner: **Billing processing** (`/billing/processing/`) -> **Enable automatic billing -> Apply schedule action**. Windows runs the project's billing tick every minute and at logon, windowlessly, while that Windows user is signed in. **Check schedule status**, **Disable automatic billing**, and **Process billing now** are separate actions. Trading services are untouched.
- That page also shows recent runs, correction reviews and billing-email status/resend. A missing evidence page remains pending, not a guessed debt. Changed unpaid statements are paused for review. A paid statement is never overwritten: an increase creates a separate correction invoice; a decrease requires verified refund evidence.
- **Record verified refund** records money already refunded externally. It does not send money. Optional billing hold stops new-entry eligibility only; owner can release it from the package-change screen with a reason. Existing positions remain managed.

## Environment configuration

Only `web/.env.example` changed. Broker variables and the root trading `.env` were not changed.

| Variable | Values / purpose |
|---|---|
| `WEB_NOWPAYMENTS_ENABLED` | `0` (default), `1` after configuration |
| `WEB_NOWPAYMENTS_ENVIRONMENT` | `sandbox` (default), `production` |
| `WEB_NOWPAYMENTS_API_KEY` | Secret key from the corresponding NOWPayments merchant environment; blank in example |
| `WEB_NOWPAYMENTS_IPN_SECRET` | Secret IPN key from that environment's payment-notification settings; blank in example |
| `WEB_BILLING_EMAIL_ENABLED` | `0` (default), `1` to send billing emails using existing `WEB_EMAIL_*` settings |
| Existing `WEB_PUBLIC_URL` | Public HTTPS website origin, e.g. `https://trading.example.com`; localhost cannot receive provider callbacks |

Also configure existing `WEB_ALLOWED_HOSTS` and `WEB_CSRF_TRUSTED_ORIGINS` for the chosen domain. Keep all secrets in `web/.env`, never in chat or Git. Sandbox and production keys must not be mixed. Sandbox receipts cannot activate an operational subscription.

NOWPayments callback endpoint: `https://YOUR-DOMAIN/payments/nowpayments/ipn/`. The application supplies it when creating an invoice. Configure payout wallet/allowed coins in NOWPayments itself; customers must follow that checkout's exact network and deposit instructions. No wallet private key is needed by this application. Monthly crypto invoices are paid each cycle; this does not automatically debit a customer's wallet.

## Optional equivalent commands

Run from `E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai`. Open this folder in VS Code; select `web\.venv\Scripts\python.exe` for Django. The panel is the normal operating interface; replace uppercase example IDs before using optional commands.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
.\web\.venv\Scripts\python.exe web/manage.py billing_tick
.\web\.venv\Scripts\python.exe web/manage.py billing_worker --interval 60
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner schedule --operation Install
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner schedule --operation Status
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner schedule --operation Disable
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner crypto-checkout --invoice INVOICE_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner crypto-check --checkout CHECKOUT_UUID --payment-id PROVIDER_PAYMENT_ID
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner change-package --subscription SUBSCRIPTION_UUID --package PACKAGE_UUID --slots 4
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner prepare-change --change CHANGE_ID
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner accept-correction --review REVIEW_ID --reason 'Verified corrected broker history'
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner refund --invoice INVOICE_UUID --amount 5.00 --reference REFUND_REFERENCE --reason 'Verified external refund' --refunded-at '2026-11-14T08:00:00+00:00' --confirmed
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner release-hold --subscription SUBSCRIPTION_UUID --reason 'Refund review completed'
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner email-retry --notice NOTICE_ID
```

`billing_tick` is one bounded catch-up run; `billing_worker` is a separate continuous process (Ctrl+C stops only that billing process). Windows scheduling runs `billing_tick`, so the console loop is not also needed. Successful runs report zero orders/payments sent and show counts of calculated/pending statements. A review status means evidence or processing needs attention. Provider timeouts remain uncertain until checked; they never justify sending a second payment blindly.

Explicit account activation equivalent (may start automated trading; never part of payment callbacks):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_billing_operations --owner platformowner activate-paid-accounts --invoice INVOICE_UUID --account ACCOUNT_UUID --confirmed
```

Existing settings/manual-payment equivalents remain in [the billing core guide](product_billing_core_20261114.md).

## Test commands and evidence

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing accounts.test_identity trading operations.test_entry_access operations.test_runtime_controls operations.test_native_authorization --keepdb
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py makemigrations --check --dry-run
```

The wrapper uses the isolated PostgreSQL cluster on 55438, not operational 5432; it disables real payment/email/trading services. Provider responses and explicit activation are mocked. Chromium browser tests exercise the actual Django pages at 1440, 768 and 390 pixels and save private local screenshots under `data/product_platform/browser/nowpayments-20261114/`. The final regression result is recorded below; earlier focused runs are not summed into that count. Development tests found and fixed a PostgreSQL nullable-join lock error, a template encoding error, the windowless scheduled-process output failure, and a pending-order package-change gap. The final suite also checks simultaneous checkout clicks/callbacks, tenant isolation, no-order sandbox receipts, payment timing, partial manual receipts, lost responses and late broker corrections.

## Remaining categories

**Local PC:** application implementation, local regression, migrations and billing scheduler acceptance are complete for this addition. No real NOWPayments keys or public HTTPS origin are configured; provider receipt acceptance cannot be completed locally without them. Ambiguous transfers, disputed receipts and incomplete broker history intentionally require evidence/review; the code does not fabricate confirmations.

**Live server — 8.7c–f / 8.8d–e:** deploy website and always-on billing service, HTTPS, backups, monitoring and restart/downtime acceptance. The local Windows task runs while its Windows user is signed in; it is not evidence that a server service runs after logout.

**Payment + email — 8.4b–d/g / 8.8b:** connect NOWPayments merchant keys and public callback; verify real sandbox callbacks and an explicitly approved small production payment/refund; verify billing emails with the configured sender/domain. Whop/cards are deferred. No external payment was taken by these tests.

## Provider references

- [Official invoice and payment API](https://nowpayments.zendesk.com/hc/en-us/articles/21345824322717-API-and-endpoint-description)
- [Official IPN signature instructions](https://nowpayments.zendesk.com/hc/en-us/articles/21395546303389-IPN-and-how-to-setup)
- [Official API documentation](https://documenter.getpostman.com/view/7907941/S1a32n38)

## Operational changes and verification

- Before migrations, created `data/product_platform/backups/product_20261113T205810_0911616db0af49139913d92af69e1f50.dump` (94 tables; SHA-256 `d60263d0d367567003e5beaf8b9c27c92b2c7a9673c0b2e08e2d0ef1da3a185b`).
- Applied billing migrations 0011-0015 to the local product database. Django checks pass; no missing migrations.
- Installed `SignalDesk-Product-Billing`, limited current-user task, every minute and at logon. Latest verified state Ready, enabled, LastTaskResult 0. Its wrapper `web/scripts/product_billing_hidden.py` captures output without flashing a console.
- Actual task acceptance recorded zero orders, payment transfers or emails sent, and zero billing errors. No paid profit-sharing subscriptions existed in that check. Synthetic tests, rather than actual customer charges, exercise daily invoicing.
- Final regression: 211 tests passed in 116.653 seconds, including PostgreSQL concurrency tests and Chromium flows at 1440/768/390 pixels. Browser screenshots are local private test artifacts, not production payment proof.
- A provider `finished` receipt's valid `updated_at` supplies its recorded payment time; if absent, the first independently verified time is used and that basis is retained. Future/invalid times require review. Payment completion times from provider acceptance must be checked before production rollout.
- No NOWPayments keys/public HTTPS origin were configured and no external crypto payment or refund was performed. Billing email delivery remains disabled; the outbox and resend tests used the test email backend.
