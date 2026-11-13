# Trial, monthly, profit-sharing and manual-payment plan

Updated November 13, 2026 from the owner's confirmed requirements. **Planning only: none of the additions below is claimed implemented or tested.** Existing billing features are retained and extended. This amendment supersedes conflicting older billing descriptions, not trading/risk/ML specifications. Phase numbers are existing project phases; numbered steps below are an implementation order, not a new phase series.

## Confirmed rules

### Trials and monthly packages

- Signup offers a trial or a selected paid package. A submitted payment claim alone never grants paid access.
- The administrator sets the global trial duration and can extend/change an individual customer's trial. A trial permits **one activated account**; additional accounts cannot open new trades. This replaces older descriptions allowing multiple trial slots. Existing paid-subscription history prevents a fresh trial.
- Admin-owned accounts remain subscription-exempt. Role assignment must remain privileged; this is not a customer-selectable exemption.
- Monthly packages remain administrator-defined, with per-account and bundle pricing, currency and account allowance. A bundle costs the same for any account count within its allowance; additional bundles follow the configured price.
- Monthly dates remain calendar anniversaries at the same time, with existing month-end handling. Keep the previously agreed default one-day grace, configurable extensions/maximum, late-payment and remaining-service rules. Do not apply the profit-sharing six-hour deadline to monthly renewals.
- Preserve the agreed examples: October 12 08:00 start, November 12 08:00 renewal; payment on November 20 within approved extension ends December 12 08:00. After suspension, payment on December 1 resumes the agreed remaining 15 days until December 16 08:00.
- Monthly cancellation stops renewal, while access continues until the paid cycle ends.

### One profit-sharing package

- One profit-sharing package has an administrator-set **one-time lifetime joining fee**, not a monthly subscription charge. Store enrollment/payment dates without creating monthly renewal invoices for this package.
- Administrator sets the global share percentage and may override it per customer. Administrator also sets this package's maximum account allowance.
- Administrator sets the minimum daily profit **amount**, e.g. **USD 10**, not 10%. Charge only when the customer's qualifying daily net profit is **strictly greater** than this amount. Exactly USD 10 incurs no charge when the threshold is USD 10.
- The share percentage applies to the **whole qualifying daily net profit**, not only the amount above the threshold.
- Aggregate across the customer's accounts. Include same-day gains and losses; **do not carry losses from earlier days forward**.
- Daily window is UTC 00:00 inclusive to next UTC 00:00 exclusive. Each fully closed position is counted separately, not the TP1/TP2 group. Positions still open wait until their final closure day.
- Use actual attributable system-trade results, including broker commission, swap and fees. A manual closure of a system-opened position still counts. Separately manually opened trades, deposits and withdrawals do not count as system-trading profit.
- Daily payment is due at UTC 06:00 after the daily cutoff. Unpaid dues disable new trading entries; existing positions must continue to receive protection/closing management. Settlement, including an authorized manual payment, restores eligibility; provide the administrator an explicit payment-and-activation action.
- Profit-sharing cancellation stops new entries, continues management of open positions, and leaves final profit dues payable. Switching to monthly requires clearing outstanding dues and paying for the monthly package; its cycle starts at that monthly payment time.

Illustration only: at a 20% share and USD 10 threshold, a day with +40 and -15 nets USD 25 and owes USD 5. A previous day's loss does not reduce that USD 25. A day netting USD 10 or less owes zero. The rate is configurable, not fixed at 20%.

### Manual payment for every charge

- The administrator can record monthly-cycle payments, the lifetime joining fee and daily profit-share payments.
- Record the invoice/cycle, actual payment date and time, amount, currency, method, reference, and optional notes/evidence. Keep payment time separate from the time the administrator records it.
- Show unpaid, partially paid and paid amounts clearly. Customer payment submissions are evidence awaiting review, not confirmed settlement.
- Record who confirmed or corrected a payment and why; prevent duplicate settlement and duplicate access extensions. Corrections use auditable reversals/adjustments rather than deleting financial history.

## Planned calculation and access design

These are engineering proposals for implementing the confirmed rules, not claims about current runtime behavior.

1. Reconcile broker deals into individual positions. For a fully closed position, total its realized profit and all attributable signed commissions, swaps and fees exactly once, including entry costs. Assign its total to its final-close day. Hold partial-reduction results until final closure, without charging them twice.
2. Verify position completeness, bot origin, customer ownership, closing time and currency before charging. Keep supporting deal references and coverage checks in the daily report. Existing unknown historical rows do not become guessed invoices.
3. Balance/equity snapshots are reconciliation checks only. Deposits, withdrawals and floating P&L make snapshot differences unsuitable as an automatic replacement for missing trade evidence.
4. Freeze each day's rate, threshold, package terms and calculation version. Make changes prospective; preserve prior bills and audit late broker-history corrections. Begin billing at enrollment under the new terms, with no automatic historical backcharging.
5. Use decimal currency arithmetic with explicit rounding. Do not add different account currencies directly or silently equate USD and USDT. Mixed-currency billing needs a documented conversion source/time and stored rates; otherwise show calculation pending for review.
6. Missing evidence produces a visible pending calculation, not a guessed debt or automatic overdue block. Proposed fairness rule: a system-delayed bill gets a fresh six-hour payment window from issuance, rather than immediate retroactive suspension. Finalize this exception in 8.3g before enforcement.
7. Payment restoration must not override a customer's deliberate disable, broker restriction, risk check or unrelated halt. Restore only accounts eligible and intended to run; show the exact reason when another condition prevents activation. Admin accounts retain their subscription exemption.
8. Trial/capacity changes block excess new entries without abandoning existing positions. Let the customer choose the one trial account; if more than one was previously active, show the selection explicitly and record the resulting changes.
9. Proposed lifetime interpretation: retain proof of the paid joining fee if a customer later returns to the same profit-sharing package. Confirm rejoining/refund terms in existing 8.3g; do not silently charge the lifetime fee again.

## Implementation order — Local PC

All rows below are **planned additions/extensions**, not a reversal of previously completed features. Extend the established phases without adding a new phase series.

| Order | Existing phase/subphase | Work and completion gate |
|---|---|---|
| 1 | **8.3a, 8.3c / 8.4a** | Versioned monthly/profit-sharing package terms, one lifetime fee, global/customer share rates and money threshold; trial signup/default and individual duration; one active trial account and package capacities. Test migrations, admin exemption, prior-paid trial exclusion and concurrent capacity changes. |
| 2 | **8.3b–g / 8.4c** | Extend invoices and manual settlement to all three charge types; calendar renewals, actual payment dates, cancellation and package switching. Finalize the listed commercial exceptions under 8.3g. Test duplicates, partial payment, permissions, late payment and existing grace/date examples. |
| 3 | **8.5b, 8.5d–e / 8.3f** | Reconciled daily profit ledger and customer-level invoice generation. Test midnight boundaries, individual position closures, partial reductions, signed fees, same-day losses, no previous-day carry, missing/late history and reruns without duplicate charges. |
| 4 | **8.4f / 8.6c** | Apply trial/package/account eligibility and the daily deadline to each account's new entries. Test 06:00 suspension, payment restoration, desired disabled state, open-position management and tenant isolation. Preserve every existing lot/SL/equity rule. |
| 5 | **8.2b–c / 8.8a, 8.8c** | Complete customer/admin screens and end-to-end acceptance: signup to trial/payment, daily report to invoice, record payment to restored eligibility. Test populated/empty/error states, browser navigation and desktop/tablet/mobile. Demo acceptance is separate from unit/browser evidence; never infer real-money execution approval. |

Each step includes its own focused unit/integration tests, documentation and screen verification where applicable before moving to the next step. Shared user-facing screens should be built with the corresponding service, not postponed until all backend steps are complete. Step 5 is the final integrated review.

## Screens and navigation

- **Admin → Plans & payments:** monthly packages; the single profit-sharing package; one-time fee; share percentage; minimum daily profit amount; account allowances; trial settings.
- **Admin → Customers → customer → Billing:** current plan/trial, individual trial extension and share override, daily profit breakdown, invoices, **Record payment**, and explicit **Record payment and activate** when eligible.
- **Customer signup / Plans & payments:** choose trial or package; see price, account allowance, lifetime fee or monthly term, daily percentage/threshold and due-time explanation before enrolling.
- **Customer Billing:** only their invoices, closed-position profit calculation, payment status and instructions. Explain any activation block in plain language. No server commands or other customers' records.
- Retain the current palette and responsive panel design. Use compact forms, clear loading/success/error feedback, server-side table filters/pagination and 10 default rows.
- Document optional owner command equivalents only when implemented. Normal operation remains available through screens.

## Live server

| Existing phase/subphase | Work left for this billing addition |
|---|---|
| **8.7c–f** | Deploy database migrations, durable UTC daily calculation/deadline jobs, retries, monitoring, email alerts and backup/recovery. Test a scheduler outage across midnight/06:00 and recover without duplicate invoices or lost protection. |
| **8.8d–e** | Verify deployed concurrency, customer isolation, payment/access recovery and release readiness. Local tests alone do not prove production acceptance. |

## Payment + email

| Existing phase/subphase | Work left |
|---|---|
| **8.4b–d / 8.4g.1–g.5** | Retain manual crypto receipt review; integrate Whop only after eligibility and actual support for monthly, one-time and daily-payment flows are verified. Do not assume a stored card permits automatic daily collection. Domain/hosting/provider setup remain dependencies. |
| **8.3g / 8.8b** | Final payment/refund/rejoining and delayed-invoice terms; test actual receipts and invoice/reminder/overdue/settled emails. Existing successful signup email delivery does not prove these new billing emails. |

## Required acceptance examples

- Trial: default/individual duration; only one active account even under simultaneous activation; paid customer cannot obtain another trial; admin exemption.
- Monthly: month ends/leap years, cancellation at paid end, late payment within grace and remaining-service resumption; package/bundle capacity; payment backdating cannot bypass invoice rules.
- Profit: USD 9.99, 10.00 and 10.01; rate override; two customers with overlapping account timestamps; same-day net loss; previous-day loss; TP1 today/TP2 tomorrow; partial closure; entry/exit fees; manual closure of a bot position; independent manual positions; withdrawals/deposits; foreign currencies; missing/deferred/corrected evidence.
- Payments: all three charge types, duplicate references and concurrent confirmations, partial payments, unauthorized settlement, audit history and payment versus record timestamps.
- Access: deadline boundary, job/web-server downtime, payment recovery without duplicate orders, deliberately disabled account stays disabled, no forced closure solely for unpaid billing, unchanged trading risk rules.
- Browser: owner/customer signup and billing journeys, narrow/mobile layouts, clear blocked/pending explanations, tenant isolation and no customer command exposure.

## Status, scope and next step

- Completed in this update: requirement consolidation and mapping to existing phases only.
- Next implementation: **Local PC 8.3a / 8.3c / 8.4a**, after the owner reviews this plan.
- Existing monthly/trial/payment infrastructure is reused; the new profit-sharing rules are not yet implemented. No new application or broker tests were run for this planning update.
- No new environment variables are needed for these business settings; store them in the admin-managed database. Existing Whop/SMTP configuration remains separate.
- No trading processes, risk settings, accounts, payments or ML changed. Existing historical-audit, fleet-capacity and deployment verification limits remain separate; this plan does not erase them.
