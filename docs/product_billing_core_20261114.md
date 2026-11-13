# Billing implementation — November 14, 2026

This extends the approved billing plan within existing phases. **The entire billing addition is not complete.** No broker orders, payment collection, trading-process restart, risk-setting change or ML work was performed.

## Implemented components

- **8.3a, 8.3c / 8.4a:** versioned monthly and profit-sharing terms; one published active profit-sharing offer; global trial settings; trial/package selection during signup; selected trials begin after email verification; no new trial after paid history; one activated trial account; admin-owned accounts remain exempt. Paid bundles grant the full purchased bundle allowance. Existing individual trial extension services remain.
- **8.3b–g / 8.4c:** distinct monthly, lifetime joining and daily-profit invoices; partial/full administrator-verified manual receipts with actual receipt time, method, reference, notes and audit; duplicate references cannot extend access twice. An incorrect **unpaid partial** receipt can be voided with its history/reason retained. Paid-invoice refunds require a separate access-adjustment implementation and are deliberately rejected by this partial-receipt action.
- Trial customers can prepare their paid invoice from their billing screen. Preparing it does not grant paid access. Monthly cancellation retains the paid cycle and prevents new renewals; profit-sharing cancellation removes new-entry entitlement without closing positions.
- **8.5b, 8.5d–e / 8.3f:** daily customer-wide net from existing reconciled, fully closed bot positions, with signed costs; strict monetary threshold and whole-net percentage; open positions excluded; no prior-day loss carry. Independent manual trades/cashflows are not used as billing profit. Unknown attribution, incomplete history, incomplete position evidence or different currencies produce pending calculations, not guessed invoices. Positions opened before paid enrollment are not charged. Accounts added after a historical day do not invalidate that earlier day's coverage.
- Rate, threshold, currency and supporting position/deal evidence are retained for each calculation. Customer percentage changes after enrollment take effect next UTC day. Repeated calculation returns the existing result/invoice. This is not yet a correction engine for subsequently changed broker evidence.
- Normal daily due time is 06:00 UTC. A bill issued at/after that deadline receives six hours from issuance, displayed explicitly. A missing-evidence day creates no debt. Entry entitlement checks reject overdue daily invoices; a confirmed receipt restores billing eligibility without changing desired account activation, broker restrictions or risk rules. Root recovery remains available for position management after billing expiry.
- **8.2b–c / 8.8a,c:** responsive settings, selection, customer billing, receipt history and private position-detail pages; tenant scoping; server-side invoice/receipt/position pagination; inline save/error feedback for billing actions. Existing colours/sidebar retained. Customer pages contain no server commands.

## Use the screens

1. Sign in normally and complete owner MFA. Open **Plans & payments → Trial & profit-sharing settings** (`/packages/settings/`). Configure trial days and publish package terms. A new profit version retires the old public offer; existing subscriptions retain their agreed version.
2. Customers choose a trial/package during signup, verify email and sign in. Customers who already registered can use **My billing → Choose a package or trial** (`/billing/` → `/subscribe/`). No package/payment is created for existing users automatically.
3. **Customers → Billing & payments** opens that customer's invoices. A trial customer can use **Prepare payment invoice**. Choose **Record payment**, independently verify receipt, then supply amount, actual UTC payment time, method, reference and notes. Partial receipts do not grant paid access. Payment confirmation does not start a stopped worker.
4. On the same receipt page, **Receipt history → Correct this receipt** can void an unpaid partial receipt with a reason. Paid receipts cannot be erased through this action.
5. On a profit-sharing customer's billing page, choose a completed UTC day and **Calculate daily profit**. Click a day for its position breakdown. Missing evidence is shown as pending; no invoice is generated until it reconciles. **Automatic daily job installation is still left.**
6. Customer-rate changes, current rate, scheduled rate, actual invoice deadlines and cancellation status appear on the billing page. Currency conversion is not guessed: mismatched account/invoice currencies remain pending.

## Verification

Final regression run: **162 tests passed**, including billing, signup, account access, management recovery and focused Chromium journeys. An earlier 199-test wider run passed 194 tests and exposed five outdated browser expectations (two old multi-account trial fixtures and three raw-code/readable-label assertions); all five were corrected and passed in the 162-test rerun. A final single Chromium journey also passed after report-formatting changes and refreshed the screenshots. All account/payment fixtures in automated tests are synthetic, with brokers and worker execution disabled by the isolated test wrapper. Chromium navigates actual Django pages at desktop 1440, tablet 768 and phone 390 pixels, checks overflow/JavaScript errors, and verifies inline saves without page reloads.

Screenshots are local and ignored under `data/product_platform/browser/billing-20261114/`. They include settings, customer billing, payment history and populated daily-position details. Existing panel-browser regression tests are separate from broker acceptance.

Database changes are additive billing migrations 0007–0010. A product backup was created before migration. Migrations **0007, 0008, 0009 and 0010 applied successfully** to the local product database. Django system checks passed and the migration-drift check reported no changes. Backup: `data/product_platform/backups/product_20261113T200248_3bb2a491805e43158ee74fce2886f90e.dump` (private/ignored). No actual customer's plan, receipt, invoice or trading configuration was created by a test.

## Optional operator equivalents

Normal operation uses the screens above. From the `trade_ai` project folder in PowerShell, the existing web virtual environment is used:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
.\web\.venv\Scripts\python.exe web/manage.py product_billing --help
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner policy --trial-days 7 --trial-enabled yes --grace-days 1 --max-extension-days 15
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner publish-package --name "Profit sharing" --version 1 --billing-type profit_share --mode bundle --price 50 --currency USD --bundle-size 4 --share-percent 20 --minimum-profit 10
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner prepare-invoice --subscription SUBSCRIPTION_UUID --slots 4
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner customer-rate --subscription SUBSCRIPTION_UUID --rate 25
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner calculate-day --subscription SUBSCRIPTION_UUID --day 2026-11-14
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner payment --invoice INVOICE_UUID --amount 20 --currency USD --paid-at "2026-11-15T05:00:00+00:00" --method bank --reference "YOUR_UNIQUE_VERIFIED_RECEIPT" --note "Verified receipt" --confirmed
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner void-partial-receipt --receipt RECEIPT_ID --reason "Recorded in error; no payment received"
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner cancel --subscription SUBSCRIPTION_UUID
```

These are examples, **not commands to run in bulk**. Use the actual IDs, agreed prices and verified payment time/amount. `--rate default` restores the package percentage on the next UTC day after enrollment. `calculate-day` requires a completed UTC day. Payment output `recorded` means the receipt was saved; only a fully settled invoice grants its paid entitlement. No command sends broker orders or collects money.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing accounts.test_identity trading.tests portal.test_workspace portal.test_browser operations.test_entry_access operations.test_runtime_controls --keepdb
.\web\.venv\Scripts\python.exe web/manage.py makemigrations --check --dry-run
```

The first command runs isolated PostgreSQL/unit/Chromium regressions, including denied-access cases whose expected 400/403 responses appear in logs. The second checks that model changes have matching migrations. Neither is a broker trading test.

## Still left, using existing phase IDs

**Local PC**

- **8.3b–g / 8.4c:** package switching with final profit dues, lifetime rejoining, paid-payment reversals/refunds and access adjustments. These remain implementation work, not merely market-open tests.
- **8.3f / 8.5d–e:** automatic daily scheduling/catch-up and late/corrected evidence adjustments; full reporting-to-billing pipeline acceptance. Current owner day calculation is available but a completed result is not automatically repriced.
- **8.4f / 8.6c / 8.8c:** full billing-to-worker acceptance, including concurrent activation and explicit payment-and-activate behaviour without overriding a deliberate disable. Current tests do not claim real broker acceptance.
- **8.2 / 8.8a,c:** integrated browser acceptance for those remaining flows. No new phase series.

**Live server** — **8.7c–f / 8.8d–e:** deploy jobs, monitor delays, alerts, backup/recovery, deployed isolation and acceptance.

**Payment + email** — **8.4b–d / 8.4g.1–g.5 / 8.8b:** Whop for cards; NOWPayments for crypto; provider onboarding/credentials/domain, verified webhooks/real receipts and billing notifications. Existing signup SMTP is retained, but no new billing emails were sent.

**Next:** finish package transitions and auditable paid-payment corrections under 8.3b–g / 8.4c, then automatic daily processing under 8.3f. These local items do not require new user input. External provider setup is a separate dependency.

**Environment:** no new `.env` variables. Trial/package/share settings are database settings; existing Exness, ICMarkets, SMTP and Whop examples remain unchanged.
