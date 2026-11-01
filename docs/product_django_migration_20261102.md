# Django-template migration and private worker acceptance

> Roadmap update: the owner subsequently selected native Android Studio development, replacing the Capacitor direction mentioned in this migration snapshot. Current scope/status: product plan section10; Android implementation has not started.

**The local Django website is ready to open at http://localhost:8000/. The whole commercial trading service is not yet production-ready.** The website and private API remain disconnected from broker execution. Demo trading, root risk configuration and the other chat's ML files were not modified.

This report supersedes the React-era UI/startup instructions. Earlier test counts are historical checkpoints, not cumulative totals to add together.

## What was implemented, in order

| Phase/subphase | Implementation and local evidence | Still open |
|---|---|---|
| 8.1 | Existing Django/PostgreSQL/custom `User`, tenant permissions, owner MFA and identity flows preserved; token links now redirect to clean URLs with tokens held in server-side sessions | Actual owner enrollment, real SMTP delivery acceptance |
| 8.2a | Public homepage, published packages, FAQ, sign-in/signup/recovery navigation | Public launch copy/terms approval |
| 8.2b | Customer overview, account registration/detail, reports/CSV, subscription/extensions, payment claims, profile and notifications | Real account/report feed; profile editing was not part of the prior implementation |
| 8.2c | Owner customer search, trials/extensions, package versions, receiving routes, invoice/quote creation, receipt review, incident/operation history and readiness | Real broker operations remain disconnected |
| 8.2d | React/Vite tracked source retired after Django workflow parity; one website server; phone bottom navigation, tablet/desktop layouts | Native authentication and Capacitor/device acceptance; old React asset sync does not carry over |
| 8.3 | Calendar subscription/trial/grace/extension/remaining-service rules and bounded invoice maintenance retained and regression-tested | Production scheduling/alerting and finalized commercial terms |
| 8.4 | Capacity and duplicate-account rules; manual Binance Pay/USDT wallet receipt flow preserved with owner-only verification | Actual receiving routes/QR tests, real receipts, broker ownership verification and worker entitlement enforcement; automatic payment provider deferred |
| 8.5 | Tenant-scoped reports/CSV, stored observations and incident details retained | Actual broker ingestion/reconciliation |
| 8.6 | Private HMAC FastAPI boundary: account scopes, encrypted credentials, expiry/revocation, persistent nonces, body integrity, rate limits, simulated concurrent-account work | Real broker adapter, operational integration and deployment security acceptance |
| 8.7 | Updated startup commands, PostgreSQL5432 backup/restore drill, dependency/schema/static checks and accurate readiness output | Hosting/TLS, encrypted off-site recovery, alerts, private network deployment |
| 8.8 | Full local PostgreSQL suite and real browser navigation passed | Staging/native/real-payment/multi-account broker acceptance |

Existing P2 demo acceptance and Phase7 MetaApi migration retain their prior gates; these product tests do not complete them. ML remains with the other chat.

## Final test evidence

Final command:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

**196 tests passed in 189.941 seconds.** This includes 12 browser journeys and 19 HMAC/worker security tests. The suite ran against the disposable `test_product_templates` PostgreSQL database on55438. The user's website uses its existing PostgreSQL database on5432. The test database was removed normally after completion.

Browser evidence covers phone widths360/390, tablet768/1024, desktop1440 and landscape844, actual session navigation, back/refresh, account capacity errors, cross-user rejection, report filters/CSV, package/trial/extension creation, manual-payment review, stale heartbeat display, owner MFA/session expiry, signup/verification/password recovery and renewal/grace display. Synthetic data only. Screenshots remain private under `data/product_platform/browser/`.

The integrated in-app browser also verified the actual running website at localhost8000: homepage → Sign in → Create account. No real registration, payment, owner credential or broker action was submitted through that check.

Failures found and fixed during migration:

- HTML selects needed explicit accessible names for reliable navigation.
- Page session checks needed an internal GET when called from a POST form.
- Duplicate test-user emails and test browser/ORM threading needed fixture isolation.
- GET logout is rejected; POST-only logout and CSRF-protected forms preserve the existing security boundary.
- Password-reset/verification bearer tokens previously remained in rendered URLs; they now redirect before HTML is rendered, remain purpose-separated in server sessions and are removed on successful consumption. An invalid password can retry the valid session flow; posting a token for another purpose does not bypass it.
- Local backup guards previously only allowed the isolated55438 cluster; they now support the owner's named local5432 product DB without allowing arbitrary/remote destinations.

Negative tests intentionally produce403/404/429 and rejected-host output. These are expected security assertions, not unresolved test failures. Starlette emits a TestClient/httpx deprecation warning; tests pass, but future dependency maintenance should address that warning before a library upgrade.

## Operator checks actually run

- Product migration applied: new worker gateway tables only; no risk or broker schema modified.
- `manage.py check`: no issues.
- `manage.py makemigrations --check --dry-run`: no changes.
- `python -m pip check`: no broken requirements.
- `manage.py collectstatic --noinput`: succeeded.
- Private product backup created and restored into a fresh disposable database: **36 tables, 32 migration records matched; RESTORE_CHECK_PASSED; temporary database removed**.
- Backup basename: `product_20261101T180354_4cf0666c29e74e3a906ff9bf41bde1f3.dump`. Timestamp is UTC; local report date is November2. Archive and signed manifest stay in ignored private storage.
- `product_readiness`: PostgreSQL/schema passed; **release_ready=false, execution_connected=false**. The remaining owner/mail/payment/worker/hosting/native gates are intentional and listed accurately.

The pre-migration backup was also retained. No existing live product data was overwritten. Existing user website and PostgreSQL5432 processes were left running. The isolated test cluster is independent.

## Files and commands

- `web/portal/`: Django views, allowlisted form adapters, templates, responsive CSS and browser/backend tests.
- `web/worker_gateway/`: HMAC security, credential/nonces/audit schema, FastAPI simulated endpoints, provisioning/cleanup commands and fault/concurrency tests.
- `web/config/settings.py`, `web/.env.example`: port8000 website defaults, PostgreSQL5432 default and disabled-by-default private worker settings. Actual web/.env was preserved; root .env/.env.example broker presets were untouched.
- `web/scripts/test_product.py`: isolated PostgreSQL test runner.
- `web/operations/backup.py`: named local product backup/restore guard.
- Retired `frontend/` tracked source and React-only browser test; ignored local dependency/build remnants are not part of the application.
- [Startup, stop, restart, test and recovery commands](product_platform_commands.md).
- [HMAC protocol and optional service commands](product_worker_security.md).
- [Manual payment setup](product_manual_payments.md).
- [Current phase plan](p2_product_platform_plan.md).

## Next implementation and boundaries

The next product integration is an isolated, account-scoped broker worker/report-ingestion bridge with entitlement checks (8.4–8.6). It must be validated against separate controlled account fixtures before any authorized connection to a real/demo broker. This run deliberately does not attach to the current demo controller. Models do not send orders.

The project cannot be called a finished commercial service until real email, owner onboarding, receiving-route verification, deployment/security/recovery and worker/account acceptance are completed. A modern website or HMAC test pass cannot establish trading profitability, broker reliability or production security. The next external setup needs the owner's actual domain/hosting/mail configuration and private receiving instructions; none were fabricated or exposed.
