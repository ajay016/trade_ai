# Product platform local acceptance - November 1, 2026

**Local checkpoint passed. Customer launch and broker execution are NOT ready.**

## Evidence actually run

- 107 PostgreSQL-backed tests passed in 129.6 seconds: 94 backend/integration and
  13 Chromium browser journeys. Fixtures and fake broker only.
- Five frontend unit tests passed; TypeScript/production build passed.
- npm audit: zero vulnerabilities; pip check: no broken requirements.
- Django migration drift check: no changes detected.
- Capacitor Android asset sync passed. No native app build/device test was run.
- Actual isolated product DB backup/restore matched 26 table counts and 27
  migration records; the disposable restore DB was removed.
- Readiness command reported zero pending migrations and release_ready=false.

## Working locally

| Product area | Evidence and limit |
|---|---|
| 8.1 foundation | PostgreSQL, custom accounts.User, session/CSRF, root/tenant isolation; production identity hardening remains |
| 8.2 web UI | Phone bottom navigation, tablet list/detail, desktop sidebar, filters and landscape navigation; native gates remain |
| 8.3 billing core | Versioned packages, exact calendar periods, trials, grace, extensions and remaining-service renewals; no real payment |
| 8.4 capacity | Active entitlement, request/account deduplication and concurrent slot limits; metadata registration only |
| 8.5 reports | Currency-separated accounting/CSV, cashflow separation and stale-aware diagnostic history; synthetic ingestion only |
| 8.6 operations | Root simulation intent/history, leases, fencing epochs and unknown-result reconciliation; no real execution bridge |
| 8.7 recovery | Signed local logical backup/restore and release-blocker diagnostics; no production hosting/alerts/off-site backup |
| 8.8 local checkpoint | Cross-module trial/account/report/payment-fixture/operation-fixture lifecycle and browser journeys; not full release acceptance |

Browser coverage includes 360/390/768/1024/1440 widths plus 720x420, 844x390 and
1366x600 landscape/short screens; real session login/logout, expired session,
customer/root navigation, cross-user denial, account capacity, billing grants,
reports/export, diagnostics, operation history and readiness. Short desktop
navigation now scrolls rather than clipping root links. Screenshots/traces are
under frontend/test-results and contain synthetic identities/figures only.

## Failures found and fixed during this implementation

Accessible names on tablet navigation and selectors; fixture setup before the
Playwright event loop; root admin import order; expired-trial extension retry;
calendar wall-time preservation through DST; browser locator scoped to one
expanded account; and a test-only database mock that broke teardown. Failed runs
were not counted as passes; fixes were rerun before moving forward.

## Remaining release gates

Root MFA, verified email and password recovery; external payment provider and
signed webhooks; authenticated broker ownership/credentials and actual workers;
per-send entitlement/fencing plus real start/restart/close-all acceptance; complete
broker/report reconciliation; production deployment/TLS, encrypted off-site
backups, secrets recovery and alerts; Android/iOS native authentication/device
checks; separate operational trading acceptance. Payment country/currency/provider
question is pending. Native SDK/device and macOS tooling are not configured.

No demo controller was started, stopped, resumed, restarted or reconciled in this
implementation. No risk setting, broker approval, execution ledger or ML file was
changed. The new web environment and product DB are separate from the trading app.

Commands: product_platform_commands.md. Current continuation: current_project_handoff.md.

## Follow-up: owner MFA hardening

Later cumulative run: 121 tests passed in 162.9 seconds, including 14 browser
journeys. Root TOTP, encryption, replay/rate controls, admin protection and audited
reset are now implemented. Owner enrollment remains an operator step. Fresh
restore verified 28 tables and 28 migrations. Customer email verification and
password recovery are still open; earlier MFA-not-implemented entries above
are superseded by this follow-up, not by a production-release claim.
