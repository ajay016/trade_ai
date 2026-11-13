## November 13 — billing requirements approved for planning, not implemented

[Trial, monthly, profit-sharing and manual-payment plan](product_billing_profit_sharing_plan.md) extends the payment scope to monthly cycles, a one-time lifetime profit-sharing joining fee and daily profit dues, all supporting manual settlement. Whop remains the intended provider, subject to actual approval and supported capabilities for each flow; no automatic daily debit is assumed. Existing phase 8.4g numbering is retained. No provider integration was changed.

# Whop payment integration plan

Decision: November 2, 2026. Owner selected Whop as the preferred provider for
automatic monthly card subscriptions. This document is a product Phase 8 plan,
not a completed payment integration or merchant approval. Django templates,
PostgreSQL and the existing custom User remain the product architecture.

## Scope and current status

- Existing package, trial, grace, extension, invoice and account-capacity logic:
  implemented locally; retain its rules and regression tests.
- Existing owner-verified Binance Pay/USDT workflow: retain as optional, with no
  automatic activation or removal of historical payment records.
- Whop checkout, provider credentials, notifications, automatic card renewal and
  production payment acceptance: **not implemented or configured**.
- Paddle is not the selected provider. emerchantpay is a possible alternative
  only after reviewing Whop's decision and obtaining owner agreement.
- Demo controller, order execution, risk settings and ML are outside this work.

## Subphases and completion gates

| Subphase | Work | Completion evidence | Status |
|---|---|---|---|
| 8.4g.1 | Merchant eligibility and integration contract | Written approval for automated signal execution; actual merchant/beneficial-owner countries, payout availability, fees/reserves, recurring terms and current API capabilities verified | Pending external approval |
| 8.4g.2 | Django provider adapter and hosted checkout | Owner maps versioned packages to provider plans; server creates tenant-bound checkout; customer sees correct price, currency, account allowance and renewal terms | Planned |
| 8.4g.3 | Verified events and payment reconciliation | Authenticated events, durable event journal, idempotent settlement and recovery; no activation from browser redirect or customer claim | Planned |
| 8.4g.4 | Monthly renewal and existing date-rule compatibility | Calendar anchors, late payments, trials, grace, cancellation, refunds/disputes and account capacity pass regression; actual provider limitations resolved explicitly | Planned |
| 8.4g.5 | Checkout and lifecycle acceptance | PostgreSQL concurrency tests and responsive browser journeys pass; provider test events exercised; evidence and operator guide published | Planned |
| 8.8b payment gate | Production payment acceptance | Approved merchant, live configuration, separately authorized real payment/renewal and reconciliation evidence | Pending; not satisfied by simulated tests |

Next payment implementation: **8.4g.1 capability/contract verification, then
8.4g.2 adapter and checkout in test mode**. No production activation until merchant
approval. Isolated adapter design and fake-provider tests can proceed while the
review is pending. Do not invent a sandbox, API event name or endpoint: verify
current Whop documentation first. Existing independent product work (8.5d–e
reporting, then account-worker integration) retains its sequence; payment work
can proceed alongside it without attaching to the demo controller.

## Required commercial behavior

1. The owner controls package prices and per-account/bundle capacity. Preserve
   immutable purchased terms; a later price edit must not silently rewrite an
   existing paid period. Persist provider customer/plan/payment/subscription IDs
   against verified tenant and invoice mappings.
2. Monthly means calendar anniversary at the agreed time, not a hardcoded 30-day
   interval. Preserve month-end/time-zone handling and existing date examples.
3. Preserve default/individual trials, no new trial after paid subscription,
   one-day default grace and configurable owner extensions. Provider retry status
   alone must not create extra access or extend a trial.
4. Preserve late-payment accounting: payment during grace retains its agreed
   anchor; after suspension, resume only remaining unused service time. Fifteen
   remaining days paid December 1 at 08:00 expire December 16 at 08:00. Confirm
   the subsequent renewal-anchor rule in final terms. Test Whop's support for
   adjusted billing dates before choosing its subscription configuration; do not
   silently replace this requirement with the provider's default cycle.
5. A trial/manual payment/provider subscription must not create two renewal
   charges or two extensions for the same invoice. Existing manual subscribers
   require an explicit migration/mapping and customer payment authorization.
6. Define cancellation, refunds, disputes, proration and provider outages before
   activation. No automatic refund or unexplained access removal is assumed.
   Subscription expiry is not an instruction to close broker positions; preserve
   existing position-protection policy and independent worker checks.

## Security and failure handling

- Hosted checkout; do not store card details. Keep credentials in ignored local
  environment/secrets storage, never browser JavaScript or repository files.
- Use Whop's documented webhook verification scheme against the raw request;
  the private FastAPI worker HMAC contract is a separate protocol.
- Check event identity, environment, merchant, customer, plan, currency, amount
  and invoice relationship. Use database uniqueness and atomic transitions.
- Persist verified events before acknowledgment; process retries, duplicates,
  out-of-order notifications and concurrent manual/provider settlement safely.
- Reconcile missing events through authenticated provider reads. An ambiguous
  timeout must not cause a second payment or a fabricated paid state. Keep
  redacted owner diagnostics and tenant-isolated customer payment history.
- Whop payment events change product billing state only; models, webhook handlers
  and browser requests do not directly send broker orders.

## Test matrix

Backend/PostgreSQL: invalid/missing signatures; tampered body; replay; wrong
merchant/environment/tenant/amount/currency; unpaid/partial/failed payment;
duplicate and out-of-order events; concurrent settlement; network timeout and
recovery; canceled renewal; refund/dispute; renewal invoice mapping; month-end,
time-zone, grace and post-suspension examples; trial eligibility; bundle limits;
price-version changes; manual-to-provider migration without double charging.

Browser: owner package mapping; customer checkout/cancel/return; success redirect
before confirmed event remains pending; verified payment updates access and
invoice once; renewal/cancellation/error display; tenant access rejection;
owner MFA boundaries; keyboard navigation and phone/tablet/desktop layouts.
Use provider test mode where available and local fake-provider cases for failures.
Tests must not place broker orders or touch the running trading controller.

Publish separate evidence for code implemented, fake tests, provider test-mode
tests, and real payment acceptance. No application/browser tests were run for
this documentation-only decision. No Whop run/setup command exists yet; add
verified commands and `.env.example` placeholders when the adapter is built.

## Research basis and fee assumptions

### API capability checkpoint — November 2 implementation session

The previously indexed create-plan documentation now redirects to the Variants
reference. It documents `billing_period` as a number of days (30 described as
monthly), and says renewal variants cannot enable multiple quantity. Therefore
do not assume either exact calendar-anniversary billing or multiple recurring
units is implemented by simply sending a quantity/30-day interval. Preserve the
owner's calendar and bundle rules; confirm the approved merchant API version,
date adjustment and price/slot mapping before activating checkout.8.4g.1 has
research evidence but still lacks merchant acceptance and a verified contract;
8.4g.2–g.5 remain unimplemented. No Whop request, account application or charge
was sent. Sources: [Variant reference](https://docs.whop.com/api-reference/beta/variants/variant)
and [developer entry point](https://docs.whop.com/).

Checked November 2, 2026; verify again before implementation/contracting.
Whop markets trading communities/tools, but this is not blanket acceptance of
automatic MT5 trading. Its financial-services restrictions and merchant review
still apply. Request approval using the actual product description, not an
education-only description: monthly software subscription that reads Telegram
signals and opens/modifies/closes trades in customers' own broker accounts,
without holding their trading funds.

Published domestic card processing is 2.7% + $0.30, with billing +0.5% when
enabled, international cards +1.5%, and currency conversion +1%. A $200 domestic
payment with billing therefore costs $6.70 before other fees. Tax/remittance,
orchestration, fraud/disputes and payout charges may add costs; crypto payouts
are published at 5% + $1. These are planning estimates, not a merchant quotation.
Confirm country-specific settlement and total fees; do not change customer
package prices or assume USDT equals USD because of this provider selection.

- [Trading-community offering](https://whop.com/blog/start-a-trading-community/)
- [Eligibility and restricted businesses](https://whop.com/prohibited-products-and-services/)
- [Published pricing](https://whop.com/network/pricing/)
- [Developer documentation to verify before coding](https://docs.whop.com/)
