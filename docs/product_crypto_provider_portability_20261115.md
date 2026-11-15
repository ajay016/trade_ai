# Crypto provider portability - November 15, 2026

## Decision and scope

Existing payment phases **8.4b-d/g**, with local acceptance in **8.8a,c**. NOWPayments stays implemented and selected. Cryptomus is only a future candidate, awaiting confirmation; Whop remains deferred. No new phase series. This is a provider boundary improvement, not a change to subscription, trial, profit-sharing, lot/risk or ML rules.

## Implemented architecture

- `web/billing/crypto.py` owns invoice locking, amounts, ownership, durable checkout reuse, receipt matching, duplicate protection and settlement. The same service serves panel and operator commands.
- `web/billing/payment_providers.py` defines the adapter contract and a fixed server-owned registry. Only NOWPayments is registered. Unsupported names fail visibly; there is no silent fallback or dynamic import from customer input.
- `web/billing/nowpayments.py` owns NOWPayments URLs, credentials, invoice requests, receipt translation and signature verification. Its former public helper imports remain compatible.
- Each checkout permanently records its provider and environment. Changing the new-checkout default does not redirect existing checkouts or their callbacks. Keep the old provider credentials available while its checkouts remain outstanding.
- Provider invoice/payment IDs and callback digests are unique within provider + environment. Different providers can use the same external ID without conflicting or crediting another invoice.
- One invoice retains one checkout. The system does not automatically create a second provider checkout for an uncertain/open payment. An eventual cross-provider retry feature must first prove the old attempt is retired without funds; it is deliberately not implied here.
- Callback authentication stays provider-specific, then shared processing rejects a checkout/provider mismatch and independently retrieves the receipt. A browser return alone grants no access. Sandbox money cannot grant production access.
- Migration 0016 identifies existing checkouts as NOWPayments and copies their environment to existing payment/event rows before applying the new uniqueness constraints. No financial history is deleted.

## Normal operation and configuration

Navigation stays **My billing -> invoice -> Pay with crypto**. Owner receipt checks and billing processing remain unchanged. No customer needs a provider setting or a command.

New optional variable in `web/.env.example`:

```dotenv
WEB_CRYPTO_PROVIDER=nowpayments
```

The default is `nowpayments`; that is the only supported production value today. Do not set `cryptomus` yet. Existing `WEB_NOWPAYMENTS_*`, public HTTPS URL and merchant setup requirements remain unchanged. No secrets added and no actual `.env` change required.

Optional operator commands from the project folder:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing --keepdb
.\web\.venv\Scripts\python.exe web/scripts/test_product.py billing.test_payment_providers --keepdb
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py makemigrations --check --dry-run
.\web\.venv\Scripts\python.exe web/manage.py migrate billing
```

The test wrapper uses isolated PostgreSQL 55438, synthetic providers and test email; no real payment or trading calls. Open the project folder in VS Code and select `web/.venv/Scripts/python.exe` for Django work. Existing panel startup and payment CLI commands remain in [the billing operating guide](product_nowpayments_billing_20261114.md).

## Verification

- Full isolated billing suite: **135 tests passed** in 82.454 seconds, including existing browser journeys at desktop/tablet/mobile widths and concurrent callback/checkout tests.
- Final focused provider suite: **7 tests passed** in 0.336 seconds, including the added backfill test. These overlap the full suite and are not summed as unique tests.
- Verified default switching preserves old checkout/receipt routing; duplicate external IDs across providers do not collide; cross-provider callbacks and wrong amounts are rejected; unsupported Cryptomus selection fails closed; old receipt environments are preserved.
- Django system check passed; no missing migrations. Applied billing migration 0016 successfully after creating the 104-table backup `data/product_platform/backups/product_20261115T092254_547d6b0ce827460eb27695bc9f985fdd.dump` (SHA-256 `d9e53ec9819a7a3c73cb9083a3a0ba60134807bafeaae907a6b2bd887bc592a0`).
- Tests initially could not connect because the isolated test PostgreSQL cluster was stopped; started only that test cluster on 55438, then all tests passed. No trading service restart.
- No actual NOWPayments or Cryptomus network call/payment was made. This verifies the adapter boundary, not either provider's external acceptance.

## Remaining work

- **Local PC / 8.4b-d/g:** provider separation implemented; a synthetic second adapter verifies replacement/coexistence without pretending to implement Cryptomus.
- **Payment + email / 8.4b-d/g, 8.8b:** NOWPayments merchant keys, public HTTPS callback and actual provider acceptance remain external. If Cryptomus is confirmed, inspect its official API, implement/test its adapter and callback route, then configure credentials and routing. Its statuses/signature/API must not be guessed from NOWPayments. Whop is deferred.
- **Live server / 8.7c-f, 8.8d-e:** hosting, HTTPS and deployed payment/job/recovery acceptance remain as previously planned.

Trading processes, risk settings and ML unchanged. No external payments were performed.
