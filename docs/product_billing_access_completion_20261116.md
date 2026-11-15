# Billing access and payment navigation — November 16, 2026

Implements the saved [billing access plan](product_billing_access_plan_20261116.md), using existing phases rather than introducing new phase numbers.

## Local PC — completed scope

| Phase | What changed | Evidence |
|---|---|---|
| 8.2b–c / 8.4f | Customer-wide readable expiry/overdue notices; header, account-card, billing summary, invoice and daily-report payment links; responsive current-colour screens. | Chromium navigation at 1440, 820 and 390 pixels; populated invoices; owner/customer permission checks. |
| 8.3b–g / 8.4c–d | Provider-independent bill page with amount/remaining balance, UTC deadline, period, paid/partial/review status and manual settlement instructions. Monthly renewal fallback if scheduled billing has not prepared a bill. | Partial, duplicate, mixed verified-crypto/manual receipts; no GET payment mutation; tenant isolation; idempotent renewal; inline browser feedback without reload. |
| 8.4f / 8.6c | Integrated the existing subscription enforcement and settlement with new billing navigation. | Real application per-send authorization tested on synthetic multi-account fixtures: expiry and daily deadlines block entries; management/cancellation and lease renewal continue; all overdue dues must settle; disabled accounts stay stopped; admin exemption preserved. |
| 8.8a,c | Combined isolated acceptance and operator documentation. | Final run result recorded below. |

This is completion of the listed billing-access scope, not a claim that every production deployment or broker acceptance task is complete. No operational payments, subscriptions, account intent, terminal settings, risk rules, trading processes or ML files were changed. No external gateway was enabled and no order was sent. Tests used the disposable PostgreSQL database on port 55438, not the operating database on 5432.

## Normal screen flow

1. Sign in at `/login/`. A customer with an expired trial/monthly access or overdue daily profit bill sees a highlighted explanation on panel pages and account cards.
2. Click **Pay now** in the header, warning, account card, invoice list or daily report. **Subscription** in the sidebar opens `/billing/` with all outstanding amounts and deadlines.
3. The bill page shows the exact remaining amount and reference. While no gateway is configured, it explicitly says online payment is unavailable and directs the customer to arrange payment with the administrator. Clicking a button or claiming payment cannot confirm it.
4. Owner: **Customers → Billing & payments → Review bill → Record verified payment**. Record only money actually received, with its payment date, currency, method and unique reference. Reusing the same confirmed reference does not credit twice.
5. Partial payment leaves the bill outstanding. With two overdue daily bills, paying only one leaves new entries blocked. After all applicable dues are paid, intended-running healthy accounts regain eligibility for subsequent signals. Already-open positions stay managed; deliberately disabled accounts and unrelated controller/connection failures do not get silently enabled.
6. If a monthly renewal is due within 24 hours or expired but no unpaid bill exists, **Prepare renewal bill** creates it without leaving the page. It reuses the scheduled job's calendar/grace rules; repeated requests reuse the same invoice. It cannot clear a payment hold, bypass cancellation or mark anything paid.

Billing filters and numbered pagination run on the server. Outstanding totals are grouped by currency and include confirmed non-void manual receipts plus credited provider receipts; pending provider events are not money received. Read-only page views do not issue invoices.

## Tests and reproducible commands

From the repository folder in VS Code, using the product Python interpreter `web/.venv/Scripts/python.exe`:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing operations.test_entry_access operations.test_native_authorization operations.test_runtime_lease operations.test_account_access_status --keepdb
```

This verifies billing calculations, receipt verification, customer privacy, scheduling/provider regressions, browser forms and per-account entry/management authorization against isolated fixtures. It does not place test orders. Browser evidence: `data/product_platform/browser/billing-access-20261116/`. Desktop, tablet and mobile screenshots were visually inspected; narrow tables scroll within their container.

Optional owner CLI equivalent for the new renewal fallback (normal users use the button):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_billing --owner platformowner prepare-renewal --subscription SUBSCRIPTION_UUID
```

This writes an unpaid bill using the same audited service; it does not mark paid or send orders. `SUBSCRIPTION_UUID` must be the intended customer's subscription. A successful result contains `status: prepared`, the invoice identifier and `orders_sent: 0`. Cancelled, held or not-yet-due subscriptions return an explanation instead. Existing manual-payment CLI and project startup commands remain in [project commands](project_commands.md) and [platform commands](product_platform_commands.md).

## What remains

- **Local PC:** the billing-access UI and gateway-independent enforcement/settlement scope above is implemented. Current real account permission/trial failures are not repaired by these isolated tests; use the relevant account/subscription controls. Actual recovery or payment entry is separate from code completion.
- **Live server:** production hosting, billing scheduler supervision/alerts, public HTTPS, backups and deployed end-to-end acceptance remain deployment work under existing phases 8.7 / 8.8.
- **Payment + email:** select/confirm the provider and configure merchant credentials plus public callbacks, then test actual external payments and production email delivery. The NOWPayments adapter remains available but is not activated by this work; Whop and Cryptomus remain deferred/unconfirmed. A future verified receipt uses the existing settlement service.

No new environment variables, migrations or credentials are required for this change. Existing IC Markets and Exness example configuration remains intact. Risk settings and ML remain unchanged.

## Final validation

- Final combined command above: **190 tests passed in 121.113 seconds**, Django system checks clean.
- First combined run: 188 passed, one outdated crypto-browser link selector failed after the deliberate navigation change. Updated the test to follow Pay now → bill → secure payment, preserving provider and verified-settlement assertions; final rerun passed.
- Final screenshot review found Overview access-notice CSS was in the account-page-only stylesheet. Moved it into the shared panel stylesheet; an additional focused browser rerun passed (**1 test in 6.718 seconds**, overlapping the combined suite), checking title/message separation at all three widths. Reopened the resulting phone screenshot to confirm the fix visually.
- Earlier focused navigation tests: 10 passed; these overlap the final combined suite and are not extra distinct tests.
- Scoped `git diff --check -- web` clean. Existing unrelated shared-document EOF whitespace is not part of the staged change.
- Browser evidence is local isolated data. Real merchant configuration, real payments, real account recovery and deployed server acceptance are not claimed by these results.
