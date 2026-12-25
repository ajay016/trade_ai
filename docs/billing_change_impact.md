## P2 · Individual trial deadlines

**Rule and callers.** Three primary-owner screens share one editor. Customers and customer Billing replace their trial days form. Free trials adds actions on Active and Expired rows. The POST API and owner CLI both call `billing.trial_schedule.adjust` after owner checks. Two previous callers, direct extension by days and approval of a customer extension request, still call `extend_trial`. All four paths record changes through `save_change`. New writes preserve the start, require an internal reason, distinguish earlier and later UTC times, and require confirmation to end immediately. Only unpaid trials are adjustable. The new editor checks the revision after locking. No automatic weekend adjustments.

**Access and data.** Existing customers see the revised deadline through their normal subscription and package views. Existing paid grace, joining fees and payment settlement are unchanged. Immediate end runs the trial expiry check for one owner. Terminal release requires worker confirmation where a terminal is assigned. Independent team and complimentary access remains subject to its existing rules. Scheduled deadlines use the existing expiry and capacity jobs. No backfill or historical mail. Migration 0049 links each new change notice to one audit, retaining previous request-based notices. The communications job uses the saved timestamps, rechecks the address and never includes the reason.

**Verification.** Billing, directory and trial-request regressions plus schedule, CLI, authorization, concurrent edits, rollback, capacity, retry and Chromium tests ran locally. See [exact checks](project_commands.md#p2--individual-trial-deadlines). Real inbox receipt and deployed customer and worker status remain live acceptance checks.

## 19 December · Trial and subscription emails before advertising

Three identity send sites cover registration, link requests and owner-assisted verification. Only pending signup verification adds next steps. Two trial request callers (package choice and owner grant) and three runtime decision callers (review screen, CLI and owner grant) share the same transaction. Approval remains the only trial reservation and start event. A pending customer receipt goes through the existing trial outbox independently of optional owner alerts.

Both plan writers (reconciliation and approved distribution) queue paid waiting and access messages through the capacity outbox. A shortage can resolve even when nobody opened Add account. Overlapping signup, package and add-account waits collapse into one access invitation. Delivery checks the active customer, address, entitlement, newly submitted accounts and usable reservations. Submitted logins follow their setup result. The capacity and communications jobs continue to run separately.

Five screens reviewed across registration, Packages, Add account, Free trials and Capacity alerts & reservations. The latter two display mail status. No new tables or retroactive receipts. Existing open paid shortages qualify on resolution. Existing reservations, trial periods, billing dates, payment rules and trading permissions remain unchanged. [Rehearsal and checks](project_commands.md#customer-emails-before-advertising).

## 18 December · Delayed receipt and open subscription tabs

A selected first package follows its outstanding invoice, including a replacement after withdrawal. Current access follows `Subscription.active_package()`, including prepaid boundaries. Package cards disable the relevant action. Subscription shows the last applicable receipt separately from the next price. Customer and owner detail share the display. Five customer screens read the same scoped progress endpoint through `payment_watch.js` (Packages, Subscription, package change, invoice and existing checkout). The payment result uses its own read-only view. Hidden pages pause checks and recheck on return.

The existing `changes` job checks up to six uncredited production NOWPayments references with a signed event in the last day and no check in the past 30 seconds. It skips paid invoices, reviews, sandbox and unidentified attempts. The adapter reads the provider receipt with a short timeout. The existing order, amount, currency, network, time and credit checks still apply. A newer verification wins under the existing locks. No browser action or return URL can grant access by reporting a status. See [tests and rollout](project_commands.md).

## Standalone checkout and receipts

- Two existing views consume the same invoice summary. Customer package selection, renewal, upgrade and invoice payment lead to checkout. The provider return and status refresh show the verified result. The customer and authorized owner see the same invoice with role-specific navigation. No other customer may read it.
- The invoice shows the issued package and price, discount, period, applicable credits and balance. Upgrade summaries use the saved rate, remaining days, charge and unused credit. The invoice detail screen retains the full calculation. Trading-day fees link to the trade details. Sandbox credits and fully covered invoices keep their distinct labels.
- The explicit method form starts without a selection. Client controls and the server block an empty selection for a new NOWPayments checkout. Only a still-available posted network can stay selected after a validation error. The [provider allows selection after redirect](https://nowpayments.io/blog/how-to-add-crypto-payments-faster-with-the-nowpayments-node-js-sdk). TradeHum supplies the code to validate the minimum and match the receipt. Direct pay with one available method and previously issued hosted links retain their existing behavior.
- The payment rules remain in `crypto.checkout`, `crypto.verify_payment`, `commercial.payment_balance`, `presentation.invoice_rows` and `presentation.payment_outcome`. The network selector still sends a single supported method. No change to existing invoices, provider secrets, settlement, notifications, background jobs or trading.
- `test_crypto_browser.py` covers the discounted invoice, responsive layouts, keyboard-accessible payment choices, success after a pending return, failures, printing and restricted access. `test_commercial_browser.py` checks billing journeys and leaves checkout before using dashboard actions. See [test commands](project_commands.md#standalone-checkout-and-receipts).

## 17 December · Owner NOWPayments settings

Two read-only callers, the owner page and `product_billing_operations nowpayments-status`, use `merchant_status`. One new owner screen shows merchant API availability, allowed USD methods and minimums, the configured callback URL and previous delivery and credit times. No new customer screen or background job. The page and customer checkout share `supported_methods`, the minimum quote logic and the callback route. Only the dashboard controls currency selection. No data migration, payment, credential change or change to settlement rules.

`billing.test_nowpayments` covers owner access, command parity, missing configuration, provider failure, currency selection, IPN history, receipt verification and repeated deliveries for each supported method. `billing.test_crypto_browser` checks automatic loading, manual refresh and responsive layout. A real production payment still requires independent receipt and credit checks.

## 17 December · Merchant payment methods

The owner selects coins under NOWPayments → Settings → Coins. The merchant list can contain coins used by other products. `billing.nowpayments.enabled_networks` filters the current environment's `GET /merchant/coins` response to supported methods for the invoice currency. A failed, malformed or empty selection blocks new online checkout and leaves manual billing available. A single option is submitted by code to prevent a switch to another network between display and submission.

Customer and owner invoice checkout pages use `billing.crypto_views.payment`. Direct payment and selected-network submission call `billing.crypto.checkout` and recheck the choice before quoting a minimum or creating a record. Existing provider invoices keep their original payment method. Signed callbacks, independent receipt verification, recurring jobs and stored data are unchanged. No migration is required. Run the [billing tests](project_commands.md#nowpayments-production-review) for currency changes, unsupported coins, unavailable methods, receipts, browser behaviour and sandbox credit.

## 14 December · Checkout and owner queues

The owner chooses a registered profile under **Customer management → Customer access**. `CustomerAccessGrant.tester` follows the customer ID. Migration 0040 binds matches and marks unmatched sandbox invitations inactive. Deleting the customer through Django deletes the associated tester memberships. The separate complimentary list still allows invitations. Enrollment alone never pays a bill.

Three callers enter `settle_test_checkout`. The Customer access POST and `product_billing_operations simulate-sandbox` share `simulation_candidates`, a locked membership check, invoice validation and one audit record. Either can act after late enrollment or re-enrollment. The provider callback in `crypto.py` still requires its original tester grant and a verified fully funded sandbox receipt. Already verified, simulated, real, held and conflicting receipts are excluded from manual simulation. Test credit can grant package access and queue account activation. It never counts as cash.

Check the owner list, the customer billing summary, the invoice and hosted checkout. The customer feedback reuses native form submission and partner confirmation. Owner-only queue counts share pending trials and open account additions with the existing queues. No change to payment provider credentials, job scheduling or placement. Run the [local checks](project_commands.md#14-december--checkout-and-owner-queues).

## 13 December · Main PC background processing

Four account actions cross the Linux and native Windows boundary on this PC. Add account and Update connection stage encrypted details. Verify again requests a read-only Windows check. Activate trading uses a generation-checked request after the verification and access checks. The assigned host rechecks eligibility. The three screens are Accounts, Add account and View connection. The native billing task handles local setup, the assigned supervisor handles activation, and Celery handles remote setup and result notifications. Staging an already assigned account creates no capacity-shortage notice. No data migration or payment settlement change. See `operations.test_enrollment`, `operations.test_group_placement`, `billing.test_account_choices` and [handoff](current_project_handoff.md#13-december--main-pc-compose-startup).

The development-only scheduler decision in `billing.background` applies to four paths, namely execution, wake requests, owner retry and status. Three consumers read status, namely the owner billing operations screen, the management command and the Windows billing task. The seven existing job definitions, customer-facing forms, payment rules, production configuration and stored choices are unchanged. Local credential setup runs on Windows. Remote setup stays with the capacity worker. `billing.test_background` covers handoff and explicit controls. `operations.test_group_placement` checks mixed native and remote work. See [startup verification](current_project_handoff.md#13-december--main-pc-compose-startup).

## 13 December · Single-server admission

The placement rule belongs to `operations.placement`. Three paths use it for new paid reservations, trial decisions and the owner's next registration. Five consumers of `booking_plan` cover automatic reconciliation, the dashboard, approved distribution, the owner's registration preview and trial choices. Two entry points each for paid distribution and trial approval share the same validated services through the owner panel and management commands. The Add account form also submits a registration-specific choice for owners without a subscription.

**P1** preserves signup, checkout and confirmed payment, including a customer whose entire package must wait. Existing running terminals require controlled transfer. Prior paid commitments are retained if an upgrade must wait. Future account selections take effect under the existing retention policy. Trial expiry and paid conversion remain lifecycle decisions.

**P2** queues owner email and configured Telegram messages for a distribution, including a link to its frozen server quantities. Existing customer readiness, trial approval and verification delivery rules remain separate. Queued setup does not grant trading authority. **P3** needs staging, actual message delivery and physical worker confirmation. See the [impact map](project_file_map.md) and [test results](current_project_handoff.md).

## 12 December · Central scheduler rollout

All seven job groups use the same domain services under a database-backed choice of scheduler. Checkout validation, invoice amounts, discount snapshots and subscription access are still decided by the billing transaction. Paid seat shortages and host arrivals can wake the capacity job in that transaction. Trial, capacity and setup email claims are committed before contacting the provider. The processing panel and CLI expose interrupted deliveries for an audited retry. See [job ownership, recovery and tests](celery_operations.md).

## 11 December · Owner-approved free trials

Catalogue and signup create a pending request. An owner decision atomically starts the trial, reserves the selected host and queues the customer's approval email. The billing tick handles deliveries and expiry. Verified paid settlement takes precedence in the queue. Paid checkout, existing active trials, and retained grants remain covered by lifecycle tests. See the [fleet register](windows_fleet_fix_register.md#free-trial-requests-and-owner-approval) for assignment and physical acceptance.

## 11 December · Paid capacity during server changes

Two transfer entry points share the owner service, through the server account detail and the CLI. Handover rechecks billing access before it exposes a broker credential or changes the active worker. The destination holds one physical slot through verification or rollback. Transfers preserve invoices and package dates. Reconciliation resolves a previously paid customer's outstanding account-capacity notice after access ends. Cross-host tests exercise refund with and without revocation, monthly and profit-share cancellation, grace and ready-email eligibility. Physical delivery and broker acceptance are tracked in the [Windows fleet register](windows_fleet_fix_register.md).

## 11 December · A paid package changes to a smaller allowance

The customer can save account preferences while the decrease is pending. The billing transaction records the final accounts when the new package takes effect, including return to a prepaid smaller package. Existing selected, running accounts among those retained continue to be eligible. Renewal preserves a retained account’s active selection and pending retry even if the customer has additional saved logins. Keeping a stopped account reserves hosting. The customer still controls activation. Excess saved accounts keep their identity and history. Pending setup stops, unused bookings are released and installed places remain occupied until shutdown is confirmed. A paid account with managed positions or pending orders waits for a verified flat observation. An unused private preparation has a separate check for the absence of verified management and in-flight work. Expired free trials retain their unconditional access cutoff. See [implementation and acceptance](windows_fleet_fix_register.md).

## 10 December · Paid package capacity and trial expiry

Verified settlement determines paid entitlement. Allocation reads the existing allowance, admits paid submissions before uncommitted allowances and retains committed seats. The billing tick handles saved setup requests and expired trials. See [Windows fleet implementation and verification](windows_fleet_fix_register.md).

## Checkout partner notice timing

The shared customer panel loads the Exness notice and registers its submit/click handlers before rendering payment controls. The shared Pay now form and both checkout controls (network form and hosted checkout link) use the invoice path as the acknowledgement key. Browser coverage includes the first click after login, dismissal, per-invoice acknowledgement and a new tab. See the [Linux acceptance run](linux_central_phase1.md).

## Hosted payment return and account counts

NOWPayments supplies two browser return URLs for each new invoice. Both open the invoice result. Cancellation adds a navigation hint. The result reads the same verified receipt and invoice balance as My billing. Existing hosted links can still return to the local checkout. The login and MFA flows preserve the invoice destination and enforce invoice ownership on return. Background settlement and the IPN endpoint remain the source of payment evidence.

The customer Accounts directory and the owner's customer-specific Accounts directory count all registrations for that customer. Slots left uses the current registration entitlement, including trial and complimentary access, with a lower bound of zero. Filtering or paging the directory does not change these totals. An open registration modal refreshes the counts when it refreshes the directory.

## Monthly renewal and active package selection

Three catalogue screens (home, pricing and panel packages) use `Subscription.active_catalogue_key`. It follows the published package family across edits and a prepaid switch across its effective date. The public selection link and the locked panel POST check the same identity. Manage allowance changes, cancellation and resumption from Subscription. Before first payment, the card links to its existing checkout.

`Subscription.RENEWAL_NOTICE_DAYS` supplies both the 10-day reminder and the billing job's default lead time. The scheduled command checks the current period under a lock, skips holds and unresolved invoices, and reuses existing renewal terms. The public base template, panel navigation and My billing display the paid-through date and days left independently of payment progress for signed-in customers. Customers can prepay earlier from Subscription. Manual, verified gateway and authorized sandbox settlements use the invoice period rules. Test a partial receipt, repeated submission, paid-term boundary, cancellation, scheduled switch and first sandbox month when changing any of these paths.

## Owner package removal

Two write entry points, the owner confirmation and product_billing command, share manage_package. It deletes unused versions and records package_removed when a version must be retained. Migration 0034 adds removed_at and enforces inactive status on removed rows. Existing versions keep their status. The owner register requests the package API with plan_state=removed for its historical view. The active-offer selectors used by public pricing, signup and customer packages exclude removed versions. Invoice, subscription, pending change and lifetime references retain their original version. Tests cover both deletion paths, duplicate removal, entitlements, receipts, owner/customer permissions and the browser dialog.

## Billing acceptance · November 27

Invoice receipts have two sources, confirmed manual payments and credited gateway payments. `billing.presentation.confirmed_receipts` feeds the one invoice-detail view. The shared invoice charge template labels sandbox credit on two routes, the invoice and checkout. Check mixed receipts, provider references, test settlement, totals, and both customer and owner permissions when editing these projections. No schema or settlement job changes. See the [acceptance evidence](billing_acceptance_20261127.md).

# Billing and trading access change map

## Package discounts

The owner sets the percentage, occasion and inclusive last UTC day on a priced package version. Discount edits apply to new invoices for that version. Base price, allowance and daily share edits update the catalogue offer and preserve the terms of existing agreements. The free trial and Enterprise enquiry have no catalogue charge to discount.

| Path | Pricing rule |
| --- | --- |
| First monthly purchase or first joining fee | Price the unit on the issue date. Round the discounted unit to cents, half up, then multiply by the number of units. A fully covered invoice records zero due and uses the existing settlement workflow. |
| Renewal or prepaid downgrade | Both the issue date and the start of the purchased cycle must fall on or before the last offer day. Early payment cannot stack discounted months beyond expiry. An already-issued invoice retains its quote. |
| Upgrade | Compare base package tiers and allowances to decide timing. Prorate the discounted target rate, then credit the unused portion of the actual settled price. Applied credit is capped at the prorated charge. |
| Checkout, receipts, refunds and statements | The invoice stores the original unit and total, discounted unit and total, savings, occasion, percentage and cutoff. Payment adapters use the invoice balance. The daily performance fee remains governed by the agreed share rate and profit threshold. |

Three invoice creation sites carry the snapshot: monthly and joining invoices in `billing/services.py`, and package changes in `billing/transitions.py`. The public home and pricing pages, panel offers and owner preview share the price component in `billing/package_price.html`. Owner forms, catalogue JSON, billing summaries, invoice detail, checkout and print are secondary consumers. The renewal job calls the same issuance service. Historical invoices have a null discount snapshot. Tests live in `billing/test_package_discounts.py`.

## Local subscription release checks

| Phase | What to verify |
| --- | --- |
| 1. Classify the selection | The same monthly plan and allowance opens renewal. A higher-priced monthly plan with at least the current allowance is eligible for an immediate upgrade in the same currency. Lower-priced monthly plans can be prepaid for the next term. Cross-currency and profit-sharing changes retain their separate eligibility rules. |
| 2. Calculate the charge | Use the actual paid service period, including partial days, and the settled invoice that covers the quote. A second upgrade uses the full-cycle value established by the first upgrade. Missing or inconsistent payment evidence requires review. |
| 3. Issue the invoice | Save both rounded lines and the exact remaining time fraction. A repeat selection returns the open change. An expired quote with payment activity requires reconciliation. |
| 4. Verify payment | Partial payment leaves the current allowance in place. Confirmed full settlement applies the change once. Verify duplicate callbacks, a changed account allowance, expired quotes, and changed source coverage. |
| 5. Preserve future service | An early same-plan payment appends service. A prepaid downgrade keeps the current allowance until the paid boundary. If a customer upgrades after prepaying, the package they already bought for the next period resumes at its boundary. |
| 6. Surface renewal | Check one instant before and at ten days remaining. Show the end date and renewal action across the panel. Reusing a renewal form for a period already paid must return the original invoice. |
| 7. Review the customer UI | Inspect the package selection, change review, invoice, printable breakdown, checkout, settled receipt and remaining balance. The browser regression exercises the upgrade journey at 390px and 1440px. |
| 8. Release and regress | Apply billing migrations through 0030 before serving the application. Run the full product suite with the isolated test runner and keep external sandbox, production settlement and real worker acceptance separately identified. |

| Follow-up phase | Open acceptance on the current build |
| --- | --- |
| 9. Security and browser audit | Record the customer A, customer B and owner results at desktop and mobile widths. Verify invoice and receipt ownership, owner-only controls, CSRF, server-calculated prices and credits, signed and independently verified payments, and safe checkout returns. Verify concurrent submissions and duplicate notifications against invoice, credit and activation counts. Record fixes and regression results. |
| 10. End-to-end acceptance and documentation | Run the full relevant suite on the final build and record signup, expiry, resubscription, renewal, upgrade, downgrade, HTTPS ngrok checkout, receipt and access results. Distinguish a provider-confirmed funded settlement from an explicit owner simulation. Update the change map and deployment steps, and update the environment example if configuration changes. The enrolled-customer sandbox pilot's Phase 5 supplies external evidence here. |

## Monthly upgrade invoice

Migration 0030 covers early monthly invoices that have a settled manual receipt but no recorded issue time. It attributes a first purchase only when the original selection predates service, a single matching receipt covers the full amount, and the historical package price, currency and seat count agree. A later free seat grant leaves the purchased credit intact. Ambiguous rows remain available for owner review. Run `billing.test_legacy_upgrade_terms` for this case.

Before checkout, show the old and new package names, account allowances, currency, actual price paid for this cycle, new full-cycle price, cycle start and end, and the time of the quote. Show elapsed time and time remaining, including partial days. Use the actual cycle length.

For a 1–31 May cycle (end exclusive) with a change at midnight on 11 May, 10 days have elapsed and 20 of 30 remain. If the customer paid USD 100 and the new plan costs USD 150, display the used portion (USD 33.33) as information. The billable lines are USD 150 × 20/30 = USD 100.00 for the new plan and minus USD 100 × 20/30 = USD 66.67 for unused credit. The invoice total is USD 33.33. Deduct any payments already credited to this specific invoice to show the balance due. The previously paid USD 100 must not also appear as a payment toward the upgrade invoice.

Persist the calculation at issuance, including the time basis, receipt basis, allowance and rounded monetary lines. Use one breakdown for change review, customer and owner invoice detail, checkout, print and the settled receipt. Later catalogue edits and elapsed time must not change an issued invoice. Identify the original invoice and distinguish next-cycle prepayments from current-cycle credit. The renewal date stays visible. Acceptance includes checking that the displayed lines add up exactly to the stored invoice total and that posted payments reconcile to its balance.

Billing migration 0029 stores the issued terms on the invoice. A superseded invoice retains its amount, dates and reference. Its withdrawn state permits a replacement charge for the same period. One open change and the subscription lock serialize checkout preparation. Customer and owner invoice details, print and checkout use `billing/invoice_charges.html` and `billing/upgrade_breakdown.html`. Change review includes the same breakdown. Credits come from settled service, including the value carried forward into a subsequent upgrade. A legacy record without an attributable receipt waits for billing verification. A refund or changed coverage can require receipt reconciliation.

The quote is valid until the current service period ends. An untouched, expired quote is withdrawn on preparation or the billing tick. A quote with a checkout, manual receipt or payment quote needs reconciliation. The customer can cancel an untouched change and renew the existing plan. The next paid period retains its purchased terms when the customer upgrades only the active cycle. Worker authorization enforces the effective allowance across the boundary before scheduled allocation catches up.

Change impact covers two selection handlers (catalogue and direct change), three reminder surfaces (Overview/shared notice, Subscription and current package card), review, invoice, print and checkout. Pricing is owned by `billing/proration.py`, preparation and settlement by `billing/transitions.py`, renewal issuance and entitlement by `billing/services.py`, and receipt handling by the existing payment adapters. Run `billing.test_upgrades`, `billing.test_prepaid_cycles`, `billing.test_nowpayments`, `billing.test_billing_navigation` and the Chromium upgrade checkout test when changing these paths.

See the [26 November audit and integration-point counts](trading_billing_audit_20261126.md) for hosted and manual quotes, overdue profit corrections and worker close evidence.

An unpaid invoice, permission to open new trades, and evidence that a worker is running answer three separate questions. Verify each for the same customer and billing period. A customer may sign in and review invoices and history after trading access expires.

| When a change touches | Authoritative code under `web/` | Other places to check | Regression coverage |
| --- | --- | --- | --- |
| Package feature descriptions | `billing/rich_text.py`, `billing/commercial.py`, `PackageVersion.description` and the two policy copy fields | Five owner entry points (monthly creation, profit publication, published package edit, trial settings, Enterprise card). Three reader routes (homepage, pricing, panel offers including owner preview). Older offers show standard features. No worker or payment job reads card text. | `billing.test_card_descriptions`, `billing.test_commercial_browser`, `billing.test_website_policies` |
| A package price, account allowance or upgrade | `billing/models.py` (`PackageVersion.cost`), `billing/commercial.py`, `billing/transitions.py` | Public and panel catalogues, owner allowance editor, subscription history, account registration, capacity selection, invoice pricing snapshots | `billing.test_prepaid_cycles`, `billing.test_account_choices`, `billing.test_public_pages` |
| Issuing or cancelling an invoice | `billing/services.py`, `billing/commercial.py`, `billing/transitions.py` | Existing rows, scheduled billing jobs, the published amount, the remaining balance, lookup by direct invoice URL, notified invoices and original-profile debt checks | `billing.test_billing_navigation`, `billing.test_prepaid_cycles`, `billing.test_billing_completion` |
| Showing a balance or a payment action | `billing/presentation.py`, `billing/portal.py`, `billing/crypto_views.py` | Panel header and banner, customer and owner billing summaries, invoice filters, invoice detail and print, checkout, owner invoice register, profit-sharing offer, subscription and quote APIs | `billing.test_billing_navigation`, `billing.test_commercial_browser`, `billing.test_crypto_browser` |
| Collecting or verifying money | `billing/payments.py`, `billing/commercial.py`, `billing/crypto.py`, `billing/services.py` | The customer's checkout and payment claim, owner quotes/manual receipts, delayed callbacks, partial payments, duplicate settlement, sandbox isolation, email outbox | `billing.test_nowpayments`, `billing.test_payment_providers`, `billing.test_billing_delivery` |
| Starting or stopping access | `billing/services.py: entitlement`, `operations/entry_access.py: subscription_access`, `billing/account_choices.py` | New account, activation, recovery, runtime lease and native dispatch authorization, periodic enforcement, account cards, broker and affiliation checks | `operations.test_entry_access`, `billing.test_account_choices`, `billing.test_prepaid_cycles` |

## Checks at a billing boundary

1. Check an active paid period before, at and after its end. An early renewal appears separately from current charges. Only an eligible non-cancelled renewal can grant its recorded grace interval.
2. Check a switch from monthly to profit sharing after an early renewal was issued. The customer keeps the paid term. The unused renewal closes when it has no payment trail. Its original price stays visible in history, its collectible balance is zero, and direct checkout, quotes and settlement must reject it.
3. Check real money separately. A receipt, checkout, or quote may require reconciliation. Never erase payment evidence when changing plans. An overdue daily profit charge survives a package-change request.
4. Check allowance and execution separately. An owner can grant a different slot count with an audit record. Broker permissions, affiliation, automation intent and live worker readiness still apply to each account.
5. For each future rule change, record the callers and screens actually affected, migration or backfill, tests and observed result in the handoff. Update this map when a consumer is introduced. Record any untested path explicitly.

## Seasonal card artwork

The package's existing dated quote determines both its price and seasonal presentation, including the selected billing period for a renewal or downgrade. The three shared template callers cover four views (home, pricing, customer, owner preview). Trial, Enterprise, expired offers and ordinary prices use regular styling. A live promotion keeps its catalogue name, currency, percentage, term, editor content, controls and form action. Artists can replace the decorative files without editing prices. Billing migration 0033 maps legacy Eid offers to Other and removes Eid from new owner selections. Historical invoice snapshots retain the original reason. The conditional stylesheet has no worker, payment adapter or billing job callers.

## Editing a catalogue package

Monthly and profit-sharing editors use a USD-only currency selector. The creation API, owner screens and billing CLI validate the price currency on the server. The owner catalogue shows one record per offer. Its edit link uses the catalogue identity. Checkout and subscription records use the exact terms agreed at purchase.

An unused offer is updated in place. When billing history refers to an offer, changing its base terms keeps the prior record privately for those agreements. Price, currency and invoice foreign keys on existing invoices are preserved. Migration 0035 groups earlier edits and republishes legacy USDT catalogue prices at the same numeric USD amount. NOWPayments settlement networks are configured independently.

Exercise both forms, edit an offer twice via the original link, and compare the issued invoice with the revised public price. Run the catalogue, commercial billing, card copy, checkout and browser regressions when either identity or currency handling changes.

### Invoice deadline and first payment
The initial monthly purchase grants access only after settlement. Its access cutoff equals its start timestamp. Joining fees and immediate package changes can also have this shape. The shared deadline query in `billing/presentation.py` gives those purchases no payment deadline unless one was explicitly issued. Renewals keep their access or grace deadline. Profit invoices and prorated upgrades keep their stated due dates. The invoice register, billing summary and banner, invoice document and crypto checkout all consume this projection. Enrolled sandbox testers and production customers see the same deadline rules. Gateway receipt review and subscription settlement use their own recorded evidence.

For unpaid invoices, provider checkout review feeds the invoice badge, review filter, customer billing summary, header action and document link. The customer opens the existing checkout with a GET. On an enrolled sandbox checkout the receipt includes the amount the provider reported. Owner simulation remains in Customer access. Zero reported funds do not grant payment credit.

First-payment settings use the existing non-withdrawn monthly or joining invoice, independently of invoice-list filters. The customer and owner billing pages share the identity card and settings. Initial checkout review, trial access and actual paid-term expiry require distinct display tests. Payment verification and trading eligibility continue to use the existing services.

First-invoice display and entry points. billing.presentation.first_payment_invoice identifies an outstanding monthly or joining invoice even when a package version has since been edited. subscription_display supplies a billing label while preserving the access decision. Check My billing, owner customer billing and directory, subscription API, public home and pricing, panel packages, and the sign-in landing destination. Checkout status links use the issued invoice ID; eligibility and settlement still use verified evidence. The billing reminder uses the ten-day renewal window. The payment configuration indicator checks the configured adapter locally without querying the provider.

When a customer switches before paying for the first package, use the open payment-state package change invoice for the pending name, billing type, slots and checkout link. Keep entitlement tied to the subscription until settlement. Four direct callers of first_payment_invoice cover billing, API and owner directory, catalogue and sign-in, and account registration. Withdrawal keeps the old invoice in history with zero remaining.

## Payment progress and prepaid package changes · 27 November

The checkout verifier records provider evidence. The invoice projection in `web/billing/presentation.py` reads that evidence for six surfaces: billing overview, invoice register, invoice document, hosted checkout screen, panel header, and account-registration gate. The customer and owner views share the projection. The overview and register link to status while a transfer is in progress. The checkout POST also checks progress before redirecting to the provider. A failed or expired unfunded attempt can reopen the hosted checkout. A refund report preserves the original credited receipt and requires billing reconciliation.

The local sandbox can return a finished receipt with zero received. Check current tester eligibility in Customer access before simulating a payment. The owner can now select a registered tester after checkout. Migration 0040 leaves invoices and checkout records intact.

For multiple provider references on one invoice, `CryptoPayment.IN_FLIGHT` is shared by receipt reconciliation and the status projection. A failed or expired attempt cannot reopen payment during another transfer or mask a credited refund. Check both the hosted-link GET and direct Pay POST with historical ready-state checkouts when changing this rule.

For monthly changes, check both selection routes (offers and subscription settings), the saved change invoice, the settlement path, and the scheduler at the paid boundary. A same-rate, same-capacity switch or return after cancellation can be prepaid. The catalogue prices that next term at its start. Prorated upgrades retain the existing cycle end.

Regression coverage is in `test_crypto_browser.py`, `test_commercial_browser.py`, `test_prepaid_cycles.py`, `test_nowpayments.py`, and `test_billing_navigation.py`.
### Payment when Windows hosting is full

Accept payment for any package size. Subscription terms and the verified-receipt rules still apply. Allocate available seats on settlement, keep existing reservations, and track the missing allowance per customer. The customer sees the capacity message on an account registration attempt. Account admission, capacity reconciliation, the owner capacity panel, hosted checkout, manual quotes and the verification inbox are the relevant change surfaces. Fleet expansion adds host capacity to the same database. Remote terminal provisioning requires a separately deployed Windows worker and host-specific credential handling.

## 13 December · Customer admission and owner alerts

- A paid package can wait for a server before a customer enters an MT5 login. Rejection of that login leaves the package, payment and package-level reservation unchanged. The account API and the panel both call `trading.services.create_draft_account`. Two older paths, changing a mismatched demo draft to real and dispatch of unproven queued submissions, also check affiliation. Existing verified accounts retain their claims. An unsigned assertion cannot add someone to another profile's overdue-payment history.
- Both owner notification producers (capacity incidents and trial requests) use the same recipients. Each Telegram destination is a private user ID with a separate delivery. Both outboxes recheck recipients before sending or retrying. Customer activation, setup and accounting mail keep their own gates. The operation log stores only counts and switches. Changing settings can queue an existing open shortage for a newly added recipient. Sending a test deliberately contacts all saved recipients for that method. See [private Telegram alerts](project_commands.md#private-telegram-alerts).
- Local migrations are `operations.0045` and `trading.0011`. Existing email delivery defaults to enabled. There is no customer deletion migration. The requested local sandbox reset was a separate one-time operation.

## 16 December · Optional native Bitcoin

The legacy USDT allowlist still accepts only TRC20, BEP20 and ERC20 codes. Native BTC requires a separate flag and a USD invoice. The shared checkout and operator CLI use the same validation. Older checkout records retain their recorded method. A different currency or a short receipt cannot settle the bill. No subscription, tester, notification or automatic trading rule changes. See [project commands](project_commands.md) for checkout and callback tests.

## Team accounts and paid slots

An active, verified team member may add one real, affiliated Exness login alongside purchased capacity. Existing paid records stay assigned to their package. A second free allowance cannot be stacked. The new account stays subject to ordinary partner, profile ownership, payment hold, MT5 and execution checks. A pending invitation grants nothing. See [the team guide](team_management.md).

Registration checks the role again while allocating capacity. Only a submitted account can enter the placement queue. The marker stays with that login for its lifetime, including while suspended. Suspension blocks new entries for that login and preserves personal paid access. Paid allocation, invoice activation, renewal, downgrade, trial cleanup and daily profit evidence exclude marked accounts. Existing invoices and provider settings are unchanged. Owner-managed sandbox enrollment remains available for verified team customers. The separate manual free list excludes team memberships.
