# Product platform local acceptance - November 1, 2026

> Historical React-era checkpoint. Current Django-template implementation and test evidence: [product_django_migration_20261102.md](product_django_migration_20261102.md). Do not use the retired frontend commands below.

**Local product checkpoint PASSED. The full Phase 8 customer release is NOT complete.**
Demo trading, risk settings and ML were not changed or operated during this work.

## Final evidence actually run

- 167 tests passed in 218.146 seconds: 150 backend/integration checks and 17
  Chromium browser journeys, against isolated PostgreSQL test data.
- Five frontend unit tests passed; TypeScript and production build passed.
- npm audit found zero vulnerabilities; pip check found no broken requirements.
- Django migration drift check found no changes; local schema has zero pending migrations.
- Capacitor Android asset sync passed. No Android/iOS native build/device test ran.
- Fresh private product DB backup/restore passed: 31 table row counts and 31
  migration records matched. The disposable restore database was removed.
- billing_tick ran on the local product database: zero due subscriptions, zero
  invoices issued, zero payments and zero orders. It completed successfully.
- product_readiness explicitly reported release_ready:false and execution_connected:false.
- Phone and desktop screenshots were visually inspected; figures are clearly
  marked fictional. Integrated browser preview navigation and coded Chromium
  journeys were both used during development.

Earlier checkpoints of 107, 121 and 147 tests are superseded by this final run.
The first 147-test cumulative run failed one admin browser check; it was fixed
and the entire suite rerun. Failed runs are not reported as successful acceptance.

## Phase and subphase status

| Phase | Implemented and tested locally | Still required |
|---|---|---|
| 8.1 | Separate Django/PostgreSQL app; custom accounts.User; tenant isolation; session/CSRF; throttling; owner MFA; customer verification/recovery | Real owner enrollment and email-delivery acceptance |
| 8.2 | React phone/tablet/desktop shell, adaptive navigation, filters, master/detail, customer/root workflows; Capacitor asset scaffold | Native authentication, SDK/device acceptance and remaining integration-backed UI |
| 8.3 | Versioned per-account/bundle pricing, calendar billing, trials, extensions, grace, invoices and bounded renewal maintenance | Final payment terms and deployment scheduling/monitoring |
| 8.4 | Entitlement checks, race-safe slot enforcement, idempotent account metadata registration; owner-verified Binance Pay/USDT quotes and receipts | Actual receiving details/QR/receipt acceptance, refunds/proration, broker ownership and worker enforcement; automatic provider deferred |
| 8.5 | Per-account accounting rows/CSV, currency and cashflow separation, stale-aware controller observations and incident history | Authenticated real ingestion, broker-to-report reconciliation and production retention/correction workflows |
| 8.6 | Durable root simulation commands, account leases, takeover/unknown-result handling and fault-isolation tests | Real execution bridge, per-send entitlement/fencing, actual close-all/start/resume/restart acceptance |
| 8.7 | Root MFA, identity recovery code, local signed backup/restore, release diagnostics | Hosting/TLS, real mail/alerts, restricted production DB role, encrypted off-site backups, secret recovery, operational jobs |
| 8.8 | Integrated local lifecycle, 17 browser journeys and regression checkpoint | Real payment/worker/native/staging acceptance and separate trading operational gate |

A fake close-all test is not permission or evidence that this web app can close
real positions. Root controls remain disabled in the UI. The existing Telegram
engine and its operational trading acceptance were not recertified here.

## Browser and failure coverage

Browser journeys cover 360/390/768/1024/1440 widths, phone/tablet/desktop and short
landscape screens; customer/root navigation; login/logout and expired sessions;
MFA/admin; signup/verification/reset; account capacity; package/trial/extension
workflows; renewal/grace invoices; reports/CSV; tenant denial; incident history;
operation history; and readiness. Screenshots/traces are ignored files under
frontend/test-results and contain synthetic identities only.

Backend scenarios include calendar/DST boundaries, exact expiry, late payment
remaining-service accounting, paid-user trial denial, duplicate/concurrent
payments and capacity requests, renewal races, stale observations, report scope,
OTP replay/lockouts, CSRF, rejected identity links, command lease takeover,
lost acknowledgements, unknown outcomes and one-account failure isolation.

## Failures found and fixed

- Early browser setup/accessibility selectors and root-admin initialization.
- Expired-trial extension retry and calendar wall-time drift around DST.
- Delayed renewal creation incorrectly backdating grace access. Only actual
  available intervals now reduce remaining service after suspension.
- Global no-referrer policy broke admin HTML form CSRF validation. Django uses
  same-origin referrers; token-bearing React pages retain no-referrer and fetch
  submission. Admin, MFA and customer recovery browser checks all pass together.
- Test fixture/mock isolation and short-screen root navigation.

The admin referrer fix follows the compatibility guidance in
[Django's SecurityMiddleware documentation](https://docs.djangoproject.com/en/5.2/ref/middleware/#referrer-policy).
No CSRF, tenant, MFA or risk protection was disabled in the real configuration.

## Next implementation and external dependencies

Continue Phase 8.4 with a verified payment adapter after the owner supplies the
merchant/business country, billing currency and payment provider. Mail service
configuration is needed for real customer verification/recovery. Production
hosting/budget and native tooling are needed for their respective acceptance.
The real broker bridge stays separate from this product prototype and follows
the existing trading/MetaApi plan; it was not connected while the owner slept.
No paid service, public deployment, external email or real broker action occurred.

The product environment is web/.venv, with private config in web/.env. The root
trading environment and ICMarkets/Exness presets are unchanged. Real owner login
has not been created; only synthetic test users were used. Follow
product_platform_commands.md for owner creation/MFA, startup, tests and recovery.
All implementation changes were committed in small scoped commits; unrelated
working-tree changes from the ML chat were preserved.

Final cleanup: temporary product web/frontend servers were stopped, and the isolated product PostgreSQL cluster was stopped after testing. Use the documented product start commands to preview it. No trading process was stopped.

## Manual payment acceptance extension

Added 19 backend/concurrency tests and one owner/customer Chromium journey. Tests cover no access from a submitted claim, owner/MFA/CSRF authorization, tenant isolation, explicit USDT amounts, receipt time windows, retired/expired QR access, immutable quotes, rejected corrections, overpayment accounting, duplicate and concurrent receipt settlement, and native USDT package quotes. The complete payment journey also checks customer and owner 390px layouts.

Development caught and fixed missing form labels, a confirmation-reset race and a long select overflowing the phone screen; test role switching was corrected to sign out explicitly. The final successful runs include these fixes. Customer and owner screenshots under frontend/test-results/payment-*-390.png were inspected; destinations and receipts are synthetic.

No real Binance transfer, receiving address verification, native wallet QR scan or automatic balance check occurred. Payment creation and verification remain owner-operated. Product readiness remains false. See product_manual_payments.md for setup and remaining boundaries.
