# Billing navigation and automatic access — implementation plan

November 16, 2026 (Asia/Dhaka). Approved scope: plan first, then implement and test in this turn. Gateway selection is **unconfirmed**. Retain the existing adapter code, but do not enable/configure a provider or accept invented payments in the operational database. No changes to risk rules, ML or running trading services.

## Local PC

| Order | Existing phase | Implementation | Completion test |
|---|---|---|---|
| 1 | 8.2b–c / 8.4f | Modern billing summary and persistent customer notification; prominent Pay now links from the header, notification, account cards, invoice list and daily profit report. Distinguish monthly renewal, trial expiry, daily profit dues, payment review and grace periods. | Owner/customer desktop, tablet and phone navigation; direct invoice links; no inaccessible actions or raw backend codes. |
| 2 | 8.3b–g / 8.4c–d | A provider-independent invoice/payment page showing amount, remaining balance, cycle/day, deadline, paid/partial/review status and clear payment instructions. Reuse administrator manual settlement now. Keep future gateway checkout behind the existing provider adapter and configuration. | Full, partial, duplicate and rejected payments; invoice ownership; no customer self-confirmation; disabled gateway remains clearly unavailable. |
| 3 | 8.4f / 8.6c | Verify customer-wide enforcement at every new-entry authorization: monthly expiry after granted grace, or any overdue daily profit invoice, blocks all the customer's new entries. Payment restores eligibility only after every applicable overdue debt is settled. Existing positions remain managed. Explicitly disabled accounts, unrelated recovery failures and admin exemptions retain their existing behavior. | Multi-account expiry/payment boundary tests using simulated broker authorization; continued management; no automatic re-enable of user-disabled accounts; other customers unaffected. Repair any gaps found. |
| 4 | 8.8a,c | Run combined regression and real-browser navigation, inspect responsive screenshots, update handoff/commands/file map and record exact limits. | Tests pass; no operational payment, subscription, risk, account-intent or broker-order mutation. |

The UI uses "New trading paused" / "Inactive for new trades" for billing suspension. It must not claim the account was deleted, the customer's login disabled, or the worker stopped. Workers may continue protective management. Payment clears the billing block dynamically; it must not replay signals missed while unpaid. Existing intended-running workers can accept subsequent eligible signals after all checks pass. New or deliberately disabled accounts still require activation.

## Preserved commercial rules

- Admin-owned accounts are subscription-exempt; customers cannot assign this role themselves.
- Trial duration is administrator-controlled; one trial account may be active. Prior paid history prevents another trial.
- Monthly calendar anniversaries, one-day default grace and approved extensions/remaining-service rules remain unchanged.
- Profit sharing has one lifetime joining fee; daily charges aggregate fully closed system positions across the customer, include same-day losses and costs, exclude manual-origin trades/deposits/withdrawals, and apply the configured percentage to the entire daily profit only above the configured money threshold.
- Daily dues normally expire at 06:00 UTC; existing late-evidence fairness and exact invoice deadlines remain. Missing evidence is not invented debt.
- Manual payments require privileged confirmation of an actual received amount, currency, date and reference. Partial payment does not settle the invoice; duplicate confirmation does not grant twice.
- No payment form, browser redirect or customer claim is proof of payment. Tests simulate confirmed receipts only in the isolated test database.

## Live server

Deployment, scheduled billing operation, alert delivery and real broker recovery acceptance remain separate. This turn does not restart trading workers or deploy server infrastructure.

## Payment + email

Finish payment-independent invoices, manual confirmation and access transitions locally. Gateway selection, credentials, domain/HTTPS callbacks and actual external-payment acceptance wait for the owner. The future adapter submits verified receipts into the same settlement service; it must not duplicate subscription/account rules. Existing NOWPayments code is retained, not newly activated. Whop and Cryptomus remain deferred/unconfirmed.

## Progress

- Plan saved before implementation. Steps 1–4 pending at creation; completion evidence will be appended after each gate.

### Completion — November 16

All four steps are complete for the bounded local billing-access scope. Added provider-independent bill navigation, responsive readable notices, verified-balance totals, missing-renewal preparation and integrated customer-wide access tests. Final combined suite: **190 passed in 121.113 seconds**. A subsequent shared Overview notice CSS fix passed its focused responsive browser test (**1 test, 6.718 seconds**, overlapping coverage). Django checks and scoped whitespace checks passed. Desktop/tablet/mobile screenshots inspected.

The first combined run had one stale crypto-browser selector; its test now traverses **Pay now → bill → Continue to secure payment**, retaining the mocked checkout/receipt assertions. [Full evidence, UI navigation, commands and remaining categories](product_billing_access_completion_20261116.md). Live deployment and actual external-payment acceptance remain as stated above. No gateway or operational billing/trading state was activated.
