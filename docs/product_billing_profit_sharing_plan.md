## November 16 — billing-access implementation result

The UI-first [billing-access implementation and test report](product_billing_access_completion_20261116.md) completes the local scope in the saved billing-access plan: readable notices, provider-independent invoices, manual settlement navigation, renewal-bill fallback and integrated multi-account authorization tests. Gateway selection/activation and real external-payment acceptance remain separate. No new phase numbers, commercial-policy changes or environment variables.

## November 16 — payment-independent billing and access UI

Current owner direction supersedes the prior NOWPayments-first activation priority: gateway choice is unconfirmed. Finish the local subscription/payment/access flow using isolated manual/verified-receipt tests; retain existing provider adapters without enabling them. [Saved phased implementation plan](product_billing_access_plan_20261116.md): existing 8.2b–c, 8.3b–g, 8.4c–f, 8.6c and 8.8a,c. UI first, then provider-independent invoice navigation, customer-wide access/restoration tests, and combined acceptance. Risk, trading-process and ML settings remain unchanged.

## November 15 - provider portability amendment (existing 8.4b-d/g)

NOWPayments remains the only implemented/active crypto adapter. Cryptomus is a possible later replacement or additional adapter, pending owner confirmation; Whop is deferred. Separate provider API/signature handling from invoice/access rules. Pin each checkout to its original provider/environment, namespace external references, retain old receipt processing when new-checkout routing changes, and reject unsupported providers. Test a second synthetic adapter without claiming Cryptomus integration or contacting it. Keep trading, risk and ML unchanged.

# Trial, monthly, profit-sharing and manual-payment plan

## Current priority — NOWPayments first

November 14 owner direction: implement NOWPayments hosted crypto checkout now; defer Whop/card checkout. Continue existing 8.4b–d / 8.4g payment subphases, then the remaining local billing integration and acceptance work. Keep manual payments available for all invoice types. No trading-process, risk-setting or ML changes belong to this work.

Local acceptance must cover signed notifications, independent provider verification, duplicate/out-of-order events, incomplete payments, checkout timeouts, manual-payment races and tenant isolation. Provider credentials and a public HTTPS callback are required for external acceptance; simulated tests do not count as real provider acceptance. Returning from checkout never confirms payment. Crypto monthly invoices are paid each cycle; this integration does not debit a customer's wallet automatically.

Updated November 14, 2026. **Implementation is in progress; the status below distinguishes completed components from remaining work.** Existing billing features are retained and extended. This amendment supersedes conflicting older billing descriptions, not trading/risk/ML specifications. Phase numbers are existing project phases; numbered steps below are an implementation order, not a new phase series.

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

The design below is implemented locally as described in the current status section; external payment and deployment acceptance remain separate.

1. Reconcile broker deals into individual positions. For a fully closed position, total its realized profit and all attributable signed commissions, swaps and fees exactly once, including entry costs. Assign its total to its final-close day. Hold partial-reduction results until final closure, without charging them twice.
2. Verify position completeness, bot origin, customer ownership, closing time and currency before charging. Keep supporting deal references and coverage checks in the daily report. Existing unknown historical rows do not become guessed invoices.
3. Balance/equity snapshots are reconciliation checks only. Deposits, withdrawals and floating P&L make snapshot differences unsuitable as an automatic replacement for missing trade evidence.
4. Freeze each day's rate, threshold, package terms and calculation version. Make changes prospective; preserve prior bills and audit late broker-history corrections. Begin billing at enrollment under the new terms, with no automatic historical backcharging.
5. Use decimal currency arithmetic with explicit rounding. Do not add different account currencies directly or silently equate USD and USDT. Mixed-currency billing needs a documented conversion source/time and stored rates; otherwise show calculation pending for review.
6. Missing evidence produces a visible pending calculation, not a guessed debt or automatic overdue block. Implemented fairness rule: if evidence arrives at or after the normal 06:00 deadline, the bill gets six hours from issuance. Its actual deadline is displayed. On-time processing keeps 06:00 UTC; missing evidence creates no debt. Final commercial terms and rollout acceptance remain in 8.3g.
7. Payment restoration must not override a customer's deliberate disable, broker restriction, risk check or unrelated halt. Restore only accounts eligible and intended to run; show the exact reason when another condition prevents activation. Admin accounts retain their subscription exemption.
8. Trial/capacity changes block excess new entries without abandoning existing positions. Let the customer choose the one trial account; if more than one was previously active, show the selection explicitly and record the resulting changes.
9. Implemented lifetime interpretation: retain proof of the paid joining fee if a customer later returns to the same profit-sharing package. Confirm rejoining/refund terms in existing 8.3g; do not silently charge the lifetime fee again.

## Implementation order — Local PC

The rows below describe the complete requested addition. Some components now exist; see the explicit status below. This is not a reversal of previously completed features. Extend the established phases without adding a new phase series.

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
| **8.4b–d / 8.4g.1–g.5** | Use **NOWPayments for crypto now; Whop/cards later**. The NOWPayments application adapter and manual receipts are implemented. Merchant keys, public HTTPS, provider receipt acceptance and domain/hosting setup remain. Crypto customers pay each invoice; there is no automatic wallet debit. |
| **8.3g / 8.8b** | Final payment/refund/rejoining and delayed-invoice terms; test actual receipts and invoice/reminder/overdue/settled emails. Existing successful signup email delivery does not prove these new billing emails. |

## Required acceptance examples

- Trial: default/individual duration; only one active account even under simultaneous activation; paid customer cannot obtain another trial; admin exemption.
- Monthly: month ends/leap years, cancellation at paid end, late payment within grace and remaining-service resumption; package/bundle capacity; payment backdating cannot bypass invoice rules.
- Profit: USD 9.99, 10.00 and 10.01; rate override; two customers with overlapping account timestamps; same-day net loss; previous-day loss; TP1 today/TP2 tomorrow; partial closure; entry/exit fees; manual closure of a bot position; independent manual positions; withdrawals/deposits; foreign currencies; missing/deferred/corrected evidence.
- Payments: all three charge types, duplicate references and concurrent confirmations, partial payments, unauthorized settlement, audit history and payment versus record timestamps.
- Access: deadline boundary, job/web-server downtime, payment recovery without duplicate orders, deliberately disabled account stays disabled, no forced closure solely for unpaid billing, unchanged trading risk rules.
- Browser: owner/customer signup and billing journeys, narrow/mobile layouts, clear blocked/pending explanations, tenant isolation and no customer command exposure.

## Status - November 14 local billing completion

These statuses cover this billing addition's local implementation, not every deployment task in the parent phases. NOWPayments is first; Whop/cards are deferred.

| Existing phase | Completed locally | External acceptance left |
|---|---|---|
| 8.3a,c / 8.4a | Versioned monthly/profit terms; trial/package signup; verified-email enrollment; trial account allowance; administrator exemption; prospective customer rate overrides | Final deployed signup/capacity acceptance |
| 8.3b-g / 8.4c | Manual partial/full receipts; calendar and late-payment rules; cancellation; package switching with final-dues/pending-position checks at preparation and settlement; lifetime rejoining; verified refund records and billing holds | Final published commercial terms and actual payment/refund acceptance |
| 8.5b,d-e / 8.3f | Closed-position daily profit, strict threshold, frozen evidence/rates, missing evidence pending, automatic catch-up, correction reviews and separate adjustment invoices | Reconciliation against new production broker evidence; unknown historical evidence is not fabricated |
| 8.4b-d/g | NOWPayments checkout, signed callbacks plus independent receipt lookup, duplicate/concurrent payment protection, partial-manual/crypto balance, sandbox isolation and owner receipt checks | Merchant keys/public HTTPS callback and actual provider acceptance; Whop deferred |
| 8.4f / 8.6c | Fresh billing eligibility; overdue-entry restriction preserving position management; explicit selected-account activation after payment | This turn used mocked activation, not live workers; deployed billing/worker acceptance remains |
| 8.2b-c / 8.8a,c | Owner/customer payment, package-change, correction/refund, scheduler and email-status screens; desktop/tablet/mobile browser tests | Provider-hosted checkout and deployed end-to-end journeys |
| 8.7c (local portion) / 8.8b | Independent windowless Windows billing task installed and successful; catch-up and email outbox with explicit resend; database migrations applied after backup | Always-on live service/logout/restart testing; actual billing email delivery enabled and verified |

**Local PC:** the requested billing/NOWPayments application code and local tests are complete. Ambiguous receipts, disputed/refunded payments and missing broker evidence require review intentionally. They are not silently treated as paid.

**Live server - 8.7c-f / 8.8d-e:** deploy HTTPS, always-on jobs, monitoring, backup/recovery and end-to-end acceptance. Local Task Scheduler runs while its Windows user is signed in; it does not prove logged-out service operation.

**Payment + email - 8.4b-d/g / 8.8b:** supply NOWPayments environment-specific merchant/IPN keys and public HTTPS origin; verify sandbox notifications, then an explicitly approved production receipt/refund. Billing email sending defaults off pending delivery acceptance. Whop is deferred.

**Immediate next step:** configure the external NOWPayments environment and verify its real callback/receipt flow. No new phase series is introduced.

See [the completed implementation and operating guide](product_nowpayments_billing_20261114.md) for final test counts, screens, commands, migrations, scheduler evidence and environment variables. Risk settings, trading processes and ML were unchanged.

## Local PC — package onboarding and upgrade acceptance, November 21

- [x] **8.4f / 8.3 — Paid signup and real-account onboarding.** Collect payment for the selected package. Paid customers register real Exness accounts after signup. Trial and administrator registrations retain their existing account-type choices. The MT5 verifier checks the broker-reported mode. The partner lookup runs after MT5 login proof.
- [x] **8.4f / 8.3 — Duplicate profile and outstanding dues.** A conflicting Exness Client ID is retained independently of individual trading accounts. An unpaid original daily profit invoice blocks further account additions and trading activation on the duplicate profile. The original customer retains their payment window. The new profile can sign in and recover the original profile. Payment of the original bill lifts the debt restriction; the original identity claim still applies. Package receipts remain on the purchasing profile.
- [x] **8.3 / 8.4 — Fixed monthly tiers.** In Plans & payments → Create monthly plan or Edit package, choose **Pricing model → Fixed account limit** and enter the maximum and price. Existing repeating bundles retain their published terms. In Accounts → Add account, **Compare account upgrades** displays offers for the next account count; confirmation starts the existing billing workflow.
- [x] **8.2 / 8.3 — Trial conversion.** The customer panel's **Choose a package** button works during and after the trial. Customers can compare monthly and lifetime profit-sharing terms before confirming a selection. Sign-in and private reports remain accessible.
- [x] **8.2 / 8.3 — Custom package enquiries.** Signed-in customers choose **Contact sales** on the offers page. **Plans & payments → Sales enquiries** is the default destination. Owners can follow up using the customer's profile email and mark the enquiry reviewed.
- [x] **8.2 / 8.3 — Owner plan screens.** Separate trial, monthly and profit-sharing forms.

**Broker acceptance.** Separate read-only portable terminals confirmed both Exness modes. A demo login submitted as real returned NOT_REAL. The original empty real login was absent from the partner report. The later two-account acceptance below covers the full referred-customer journey.

**Local regression results.** The broad run passed 324 of 325 tests. The manual receipt browser test matched two status messages after saving. Its corrected success-message selector passed in the 70-test follow-up. After the final at-capacity registration prompt was added, all 62 onboarding, billing, partner and related browser tests passed. These runs overlap.

**Live server / Payment + email.** The existing production deployment, merchant callback/receipt and delivery acceptance items above remain. No new environment variables.

**8.4f / 8.3 live identity and duplicate-debt acceptance — passed locally.** Two separate customer sessions submitted two unfunded real MT5 accounts through Add account. MT5 authenticated both and the signed partner report identified one full Exness Client ID. The original profile verified. Activate trading rechecked its broker permissions and reported trading disabled. The second profile saw an account-recovery message on activation and could add neither a real account nor a demo account. Its USD 110 test payment stayed paid while the original USD 150 daily invoice stayed unpaid. Billing records were isolated in PostgreSQL and rolled back. Zero execution approvals, running trade workers or orders resulted. No deposit was required.

**November 22 — first Add account submission.** The same referred real pair now reproduces an inline rejection as soon as the second customer submits the conflicting MT5 login. The test confirmed no additional account or terminal slot, blocked activation on a pre-existing account on the second profile, and checked both invoice balances again. No trading activation click is needed to discover or display the debt restriction.
