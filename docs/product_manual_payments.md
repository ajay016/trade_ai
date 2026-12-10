# Manual Binance / USDT payments (Phase 8.4)

The owner selected Binance Pay and USDT wallet transfers. TEC20 is interpreted
as TRC20 (TRON). This is manual receipt verification, not a Binance API integration.
No real receiving route has been configured by Codex and no real payment was sent.
The UK company/payment-provider plan remains a later integration.

## Owner setup

Start the product using product_platform_commands.md and sign in with owner MFA.
Open Packages. New packages default to USDT; existing USD packages retain their
terms. Bundle/per-account pricing and subscription/grace rules are unchanged.

1. Under Create receiving instructions, select USDT wallet transfer or Binance Pay.
2. For a wallet choose BEP20/BNB Smart Chain, TRC20/TRON, ERC20/Ethereum,
   Arbitrum One, Polygon PoS or Solana. Copy the USDT receiving address for that
   exact network from your own Binance account. Presets alone do not establish
   current account/network availability. Address validation checks format only.
3. For Binance Pay, enter your receiving UID/Pay ID. Optionally paste the original
   HTTPS Binance Pay receive/share link to display its QR. No blockchain network
   is selected for Binance Pay. Do not paste credentials, API secrets or private keys.
4. Check the confirmation only after checking the receiving details yourself.
   Each route is immutable; publish a new route and retire the old one to change it.
   Retirement disables new payment QR display and preserves historical records.
5. Create an invoice for the customer, package and number of account slots.
   For an existing monthly subscription, use the renewal invoice to extend the same package or the package-change invoice to prepay a downgrade. Verify the receipt against that invoice. The receipt date records when payment arrived. The invoice period shows when the purchased service begins.
6. Publish a USDT quote for each receiving route you want that customer to use.
   Set an explicit expiry. USDT invoices require the exact invoiced USDT amount.
   A USD invoice requires an explicit USDT quote; there is no assumed exchange rate.

All owner date inputs are explicitly labelled UTC and stored as aware timestamps.
The quote retains its amount, route, receiving details and validity period.
Customer Subscription shows only that customer's quotes and claims.

## Customer payment and owner review

The customer opens Subscription, selects an available quote, checks the method,
network, address/ID and amount, then pays outside this application. A wallet QR
encodes the displayed address only; it does not select a chain/token or fill in
an amount. Binance Pay QR uses the original owner-provided receive/share link.
The owner must test the actual QR with the appropriate wallet/Binance app before
launch; browser image rendering is not that acceptance test.

The customer submits a transaction reference or Binance Pay transaction ID.
This creates a pending claim and does not extend access. No screenshot upload or
customer-controlled paid flag can settle an invoice.

Under Receipt reviews, the owner checks the actual credited transaction in
Binance, then records verified reference, credited USDT, receipt time and reason.
Approval requires explicit confirmation of USDT, network, destination, amount
and receipt. Below-quote amounts cannot be approved. Verified receipt time must
be within the quote's original window and not in the future; review may occur
later. Superseded/expired quotes remain reviewable for earlier transfers.

Approval atomically settles the invoice and applies the existing calendar/grace/
remaining-service rules using the verified receipt time. Repeating an identical
approval cannot extend access again. One receipt cannot settle two invoices in
the same payment method/network; wallet hash case and an optional 0x prefix are
normalized (Solana references remain case-sensitive). One transaction receipt is
allocated to one invoice; split/multi-invoice payments need separate handling.
Rejection changes no entitlement and permits a corrected customer submission.
Overpayments are recorded but do not automatically buy extra days or issue refunds.

## What is not implemented

No automatic chain watcher, Binance balance lookup, deposit confirmation count,
merchant API, card checkout, recurring debit, withdrawal, refund, split-payment
aggregation, late-quote override or real-payment acceptance test. Owner review is
trusted verification, not cryptographic proof supplied by this application.
Real destinations and QR scanning must be verified by the owner before use.
The payment flow grants only product-platform entitlement; the actual broker
worker bridge is still disconnected. Existing demo trading and risk settings
are untouched. No customer can start/stop broker trades from these screens.

## Code and tests

- web/billing/payment_models.py: immutable routes/quotes and review evidence.
- web/billing/payments.py: route validation, invoice/quote creation, receipt review
  and atomic settlement with duplicate protection.
- web/billing/payment_views.py: scoped APIs and locally generated private QR SVG.
- web/billing/test_payments.py: amount/time/auth/duplicate/concurrency boundaries.
- web/portal/templates/portal/payments.html and forms.py: owner setup/review and customer submission.
- web/portal/test_browser.py: synthetic owner/customer payment journey.

From the repository root, with the isolated product PostgreSQL cluster running
(browser tests allocate their own ports):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_payments portal.test_browser.TemplateBrowserTests.test_payment_setup_customer_claim_and_owner_receipt
```

Success ends in OK. Wrong amount, receipt time, reused receipt or changed approval
returns a validation error and leaves access unchanged. A foreign quote returns
404. Missing owner MFA returns 401. An expired/retired QR returns 409; obtain a new
quote before paying. Audit history remains available rather than deleting errors.

[Binance deposit guidance](https://www.binance.com/en-PH/support/faq/detail/115003764971)
requires matching the sending and receiving network. No network fee or availability
is promised by this implementation. QR generation follows the
[python-qrcode project](https://github.com/lincolnloop/python-qrcode).

Current Django-template evidence is in product_django_migration_20261102.md. The payment subset has 19 backend tests plus one real browser journey using synthetic receipts. The previous 167-test React checkpoint is historical; React and its build/sync commands were removed. Real Binance receipt/QR acceptance remains pending.
