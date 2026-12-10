# Billing phases 9 and 10 · 27 November 2026

## Subscription audit follow-up

| Scenario | Evidence from this follow-up |
| --- | --- |
| Existing Portfolio checkout | A read-only NOWPayments sandbox lookup matched the local provider invoice and returned `finished`, `actually_paid=0`, `usdtbsc`. The USD 150 invoice has no settlement and the checkout has no tester grant. The billing projection labels it **Sandbox payment unfunded**. |
| Transfer lifecycle | A disposable customer in Chromium opened My billing, the invoice and checkout after independently fetched fixture receipts for waiting, failed, expired, confirming, confirmed, sending, partial, insufficient finished, fully funded finished, duplicate finished and refunded transfers. The test checks paid state and credited receipt count at each step. |
| Multiple transfer references | Refreshing a failed or expired reference on the same hosted invoice preserves another transfer's in-flight status. The checkout handoff checks receipt evidence even for an older checkout marked ready. A later failed attempt also leaves a credited refund visible for reconciliation. All 22 focused browser, checkout and navigation regressions passed after this fix. |
| Sandbox access | Separate customer and owner Chromium sessions exercised a zero-received checkout for an enrolled tester, explicit owner simulation, test receipt, ending the test term and opening a new renewal checkout. The service tests cover revoked or missing enrollment and fully funded test receipts. |
| Monthly changes | Browser tests cover current-cycle upgrade calculations, early same-plan renewal, and a paid downgrade across the actual scheduler boundary using a controlled clock. Additional cases cover cancelling and returning to the same package, and changing to an equal-price, equal-capacity package. The new invoice starts at the paid boundary in both cases. |
| Settlement and access integrity | Product regressions cover signed notification plus receipt lookup, duplicate settlement, minimum amount, network mismatch, manual receipts, adjustments, trials, discounts, overdue daily profit, access expiry and paid account allowance. Browser tests use independent owner and customer sessions. |
| Manual wallet claim | The unpaid customer signs in to My billing, submits the reference on the wallet quote, and gains access only after owner receipt approval. The old browser setup expected Overview here and timed out. The updated journey passed independently. |
| Renewal in grace | The browser shows **Grace** for access, **Awaiting payment** for the renewal invoice, and a working link to review and pay it. The test checks the persisted invoice is unpaid. The obsolete lowercase access label and generic Unpaid expectation were replaced with assertions on these distinct states. |

Production-path transfers in the automated suite use provider fixtures. The read-only sandbox lookup above concerns a real sandbox receipt. The live two-account listener check still requires two eligible partner-affiliated MT5 accounts. Production money movement, delivery of production billing email and deployed-server acceptance are separate.

The billing and identity run passed **374 tests** together. The full eight-app run after the multiple-transfer fix discovered **1,244 tests**: **1,243 passed, zero failed and one opt-in Windows test skipped** in 1,069.888 seconds. That Windows test passed separately on a disposable portable MT5 installation. An intermittent locked Chromium debug log in an earlier run also received a bounded cleanup retry, and the browser restart test passed independently.

Logs: `data/subscription-audit-billing-final.log`, `data/subscription-audit-complete.log`, `data/subscription-audit-optin.log`, and `data/subscription-audit-session.log`. Browser screenshots of an enrolled test customer at 390 and 1440 pixels are in `data/product_platform/browser/customer-billing/unfunded-390.png` and `unfunded-1440.png`.

## Final test results

| Suite | Passed | Failed | Skipped | Runtime |
| --- | ---: | ---: | ---: | ---: |
| Django product, all eight labels, serial PostgreSQL run with Windows terminal acceptance enabled | 1,232 | 0 | 0 | 24 min 48 sec |
| Native test discovery | 3,398 | 0 | 0 | 23 min 23 sec |

The first parallel product run exposed a nondeterministic enrollment test. It searched a serialized timestamp for the three digits of a fixture login. A timestamp ending in those digits triggered a false alarm. The corrected test checks the permitted event fields, exact event code and timestamp type. The separate browser fixture now retains an independent, valid session for each user. Both were exercised again in the complete passing run. Local logs are in `data/billing-phase-work/phase9-10-product-serial.log` and `phase9-10-native.log`.

## Phase 9 · Security and browser checks

| Control | Evidence |
| --- | --- |
| Customer isolation | Chromium used three independent sessions at 390 and 1440 pixels. Each customer could read their own invoice and checkout. Both routes returned 404 for the other customer. The owner could read both. The browser regression makes 24 route and role checks. |
| Owner privileges and CSRF | Customer access management, simulated settlement, manual receipt review and customer-only requests are covered by the payment and pilot tests. Django CSRF middleware protects the forms. The separate POST-only IPN route authenticates the notification signature and fetches the provider receipt independently. |
| Prices and upgrade credits | Checkout uses the stored invoice balance. Upgrade quotes use the settled invoice for the current cycle, actual time remaining, recorded refunds and the target package price. Discount expiry after issue cannot change the charge sent to the gateway. |
| Payment confirmation | The checkout return is read-only. Coverage includes invalid signatures, mismatched invoice or network, zero or partial payment and an independent provider lookup failure. |
| Duplicate and concurrent submissions | PostgreSQL regressions exercise two simultaneous checkout submissions, concurrent verified receipts, repeated notifications, duplicate allocation and renewal maintenance. Results are checked against persisted checkout, credit, subscription and allocation records. |

The invoice receipt table omitted credited gateway payments when manual and crypto payments covered the same invoice. It now merges confirmed receipts from both sources, shows the provider reference and lists the latest ten in timestamp order. A second issue labeled a simulated subscription credit as cash received. The invoice and checkout now label it **Sandbox credit applied**. Both changes are read-only. No pricing, balance, entitlement, database schema or broker execution rule changed.

## Phase 10 · Subscription acceptance

| Journey | Evidence |
| --- | --- |
| Signup and first purchase | Disposable signup, email verification, pilot membership and first subscription are covered by the local pilot suite. Verification email used a test outbox. |
| Renewal, upgrade and downgrade | Local regressions cover the ten-day reminder, prepayment of the next calendar cycle, remaining-time charge and unused credit, partial and repeated payments, a future paid downgrade, and application at the period boundary. |
| Discounted gateway checkout | A disposable QA customer used password and authenticator verification locally. A private USD 40 test plan with a 25% Black Friday promotion produced a USD 30 invoice ending in `479cf2ba`. Chromium opened the official hosted NOWPayments sandbox and displayed USDT on BSC. |
| Callback | The existing HTTPS ngrok endpoint forwarded the provider notification to the local panel. TradeHum stored one signed event and independently fetched a finished receipt reporting zero actually paid. The checkout went to review, the invoice had USD 30 outstanding and entitlement remained expired. |
| Simulated payment and expiry | The owner explicitly applied the pilot simulation. The same invoice showed a sandbox credit and zero outstanding. Access became paid and returned to expired when the test period ended. The local pilot suite also verifies resubscription after expiry. |

Authentication stayed local throughout the external test. The tunnel carried the provider callback. Signing into TradeHum over ngrok was outside this run after automatic approval review rejected sending a session cookie through the tunnel. The successful checkout and two setup attempts used disposable local profiles with zero broker accounts. Their logins are disabled, their tester grants ended, their private packages archived and their subscriptions cancelled. The billing records remain for audit.

A second, isolated run followed one customer across five invoices with a controlled clock. The first USD 40 month cost USD 30 on sale. Halfway through, the USD 80 tier cost USD 40 for the remaining time, less USD 15 of unused credit. Paying USD 25 increased the allowance immediately and preserved the original end date. The customer prepaid a USD 40 downgrade and retained the higher allowance until the boundary. A renewal nine days before expiry appended another month. Ending the test period removed paid access, and resubscribing restored it. Each simulated payment was submitted twice. The result was five settled test invoices and zero cash receipts. The hosted provider response in this five-invoice run was a fixture.

Django system checks, applied migration checks and model-drift checks passed on the local panel.

## Repeat the local checks

From the `trade_ai` project directory on the Windows test host, use the isolated product runner. It points at the disposable PostgreSQL cluster on port 55438. The optional terminal acceptance uses a temporary credential-free portable installation and requires the serial test database.

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = 'C:/Users/ajayg/AppData/Local/ms-playwright'
$env:SIGNALDESK_TEST_MT5_BASE = 'E:/Software/MetaTrader5 Apps/MT5 Base/terminal64.exe'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --keepdb
$env:PYTHONPATH = 'src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest discover -s tests -q
```

## Release boundaries

The two named pilot customers were not used for this disposable run. The separate two-account payment and listener test still needs a second partner-affiliated, trading-enabled Exness account. Production deployment, funded payment reconciliation on the enabled networks and delivery of real email require go-live acceptance. This invoice display change requires the web code and templates to be deployed together. No migration or new environment variable is required.
