Current continuation: [Phase 8.5e execution outcomes](product_execution_outcomes_20261109.md) implements the reporting contract below. See [the current checklist](product_remaining_work.md) for completed/remaining work under the original phase numbers. Earlier repair labels in this dated record are historical defect-group labels, not extra product phases.

# Local repairs — November 9 continuation

## Boundaries

Risk settings, account activation, trading processes and ML are unchanged. Tests use the isolated PostgreSQL cluster, synthetic broker data and test users. No broker orders, account recovery commands or worker restarts are part of this continuation.

## Completed checkpoints

| Repair / phase | Implementation | Verification |
|---|---|---|
| L1b.2 / 8.1, 8.2 | Profile → Security generates ten hashed, user-bound, single-use backup codes after password + fresh TOTP. Password + backup code revokes old panel sessions, binds a five-minute replacement enrollment, and requires a new authenticator before access. Remaining old codes expire after successful recovery. An interrupted recovery can use another unused code. | 72 account tests passed. Three browser tests passed, including owner/customer recovery, invalid input, QR enrollment, one-time code display and 390/768/1440 layouts. Screenshots inspected; final responsive heading adjustment is included in the final regression. |
| L2a / 8.4f | New registrations reserve server + numeric login globally, independent of broker label, user or selected mode. Reservation lasts 15 minutes. Broker proof wins over an unverified reservation; a verified identity cannot be stolen. Legacy verified aliases remain protected. | 59 trading/enrollment/onboarding tests passed, including concurrent cross-owner requests, aliases, leading zeros, expiry, idempotence and verified conflicts. |
| L2b / 8.5e, 8.6c.3c | Product report collection and ledger attribution support both Demo and Real. Account/mode/binding validation remains mandatory; legacy owner-demo attribution stays demo-only. Verified Real account pages display entry checks. | 97 reporting/browser tests passed using synthetic captures. No real account contacted and no real-money trading tested. |

Additional implemented checkpoints:

| Repair / phase | Implementation | Verification |
|---|---|---|
| L3a / 8.6d–f, 8.2 | Shared per-account activity contract distinguishes desired state, process/lease, exact account/epoch heartbeat, publisher routes, stale evidence and separate per-signal eligibility. Removed misleading fixed “not connected” labels. | State/API regressions, including future/malformed timestamps, wrong account/epoch and publisher gaps. |
| L3b / 8.6f, 8.8c | Recovery uses bounded background jobs instead of blocking the supervisor on terminal/broker IPC. Existing host concurrency also bounds pending recovery jobs. Completion rechecks intent/revision, approval and freshness; stop/revocation still prevents launch. No blind retries of unproved orders. | Targeted scheduler regression recorded below. The existing running host is not restarted and therefore has not been claimed to load this change. |
| A10 / 2.3, 8.8c | Corrected obsolete test expectations for broker-confirmed close/SL/details effects; added unproved-timeout coverage. No native execution logic or risk policy was changed. | Full native regression: 137/137 passed in 304.291s. |
| L4a / 8.5e, 8.6g | Separate account-state pagination/search and owner-only searchable fleet options, default 10 rows. | 301-account fixture, last page/last option, customer isolation and bounded query checks; browser navigation. |
| L4b partial / 8.5e, 8.2 | Trade-deal/cashflow filters; coverage timestamps in CSV; clear accounting-row terminology; searchable customer-aware maintenance billing lists; formatted access times. | Reporting and maintenance tests plus responsive report browser checks. Completed position/allocation and channel outcome views remain implementation work. |

### Final regression evidence

- Full product suite: **697/697 passed in 753.967s**, log `data/product_platform/local_repairs_full_suite.log`. Includes account recovery/concurrency, trading uniqueness/concurrency, reporting parity, role boundaries and browser suites. This run preceded the final background-supervisor change, which has its own subsequent focused regression below.
- Final focused regression after the scheduler/status changes: **86/86 passed in 25.328s**, log `data/product_platform/recovery_scheduler_final.log`. Covers MFA service/CLI/concurrency, slow recovery with healthy-peer progress and entry authorization, stop/revocation, failed/uncertain recovery, executor failure, job bounds, and populated report/browser filters. Earlier focused attempts exposed two synthetic-fixture mistakes (missing host binding and revision mismatch), corrected before this pass; the safe implementation correctly refused those malformed recovery states. A generic intent-change status was also made explicit.
- Native controller suite: **137/137 passed in 304.291s**, log `data/product_platform/native_repair_regression.log`. Fake broker only; no operational controller, account balance or risk setting changed. A sandbox-only attempt encountered temporary-directory permissions; the permitted rerun passed.
- Initial checkpoint runs: 72 account, 59 identity/onboarding, 97 reporting/browser and 233 combined tests passed. These overlap the full suite and must not be added as unique test counts.
- Browser artifacts: `data/product_platform/browser/mfa_recovery/` and `data/product_platform/browser/repair_pages/`. Owner/customer recovery at 390/768/1440, state last-page/search and report filtering. Screenshots contain disposable fixture users/codes only, not operational credentials.
- Migration drift check: no model changes detected beyond the two committed migrations. A permitted read-only history check confirmed both migrations applied, with no model drift. No further operational migration is required by the scheduler/UI changes.

Applied additive migrations: `accounts.0004_mfarecoverycode` and `trading.0007_account_identity_claim`. Existing authenticator secrets, verified trading identities and risk policies were not rewritten. Old unverified drafts are not retroactively claimed; broker verification retains its global uniqueness checks.

## Normal panel steps

1. Sign in and complete MFA. Click your profile at the top right → **Security and backup codes**.
2. Enter your password and a fresh authenticator code. Click **Generate backup codes**. Save the displayed codes privately; leaving the page hides them permanently.
3. If the authenticator is lost: sign in with email/password → **Use a backup code** → enter one saved code → scan the replacement QR → verify → generate a new code set.
4. Other panel sessions lose access when recovery starts. Trading workers do not use these browser sessions and are not restarted or stopped.

Without an authenticator or previously generated backup codes, self-service recovery is unavailable. Password reset does not bypass MFA. Security notifications use the existing identity-email configuration; disabled/failed delivery is recorded in security activity. No real email was sent by these tests.

## Commands

From the repository folder in PowerShell (normal account operations remain available in the panel):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate --noinput
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Only start the web server if one is not already running. These are web-project commands, not trading-controller start commands.

Optional console equivalent of backup-code generation; prompts privately for password and fresh TOTP, never put them in command arguments:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_mfa_codes --username platformowner
```

Isolated verification (run sequentially, since runners share a disposable test database):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts
.\web\.venv\Scripts\python.exe web/scripts/test_product.py trading operations.test_enrollment operations.test_account_onboarding
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting portal.test_mfa_recovery_browser portal.test_auth_design
```

`OK` is the test-suite success marker. PostgreSQL 55438 is the isolated test cluster; the configured product database is separate. No new `.env` variables are required. Existing MFA encryption and identity-email settings are reused; broker examples remain unchanged.

## Remaining by category

### Local PC

- **Next implementation: L4b / 8.5e** — evidence-backed completed-position/allocation and channel-signal outcome views. Current reports show accounting rows, not completed trades. Investigate private unknown attribution only where evidence supports a match; do not classify unknown as manual or bot by guesswork.
- **L5 / 8.6c.3c, 8.6e–f, 8.8c** — controlled multi-account broker/failure acceptance. Requires a suitable trading test window; not performed under this turn's no-interruption boundary.
- **L6 / 8.6g, 2.1–2.2** — sustained loaded-terminal capacity/dispatch measurements and the retained Telegram trading-day/message audit. Product tests do not finish the trading audit.

### Live server

- 8.7c–f / 8.8d–e: Windows hosting, service identity, TLS/private networking, backup/restore, alerts, reboot/recovery and deployed acceptance. Hosting/domain needed.

### Payment + email

- 8.4d/g, 8.3g: Whop and crypto production acceptance and billing scheduling after domain/hosting.
- Production sender/delivery acceptance; local email configuration is separate from deployed delivery proof.

ML remains with the other chat. MetaApi and native Android remain deferred. This document does not claim full local or production acceptance.

## Native regression command

`PYTHONPATH` below temporarily tells this PowerShell session where the project's source and test modules are. The suite uses fake broker fixtures and does not start trading.

```powershell
$env:PYTHONPATH = 'src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_account_runtime test_p2_account_controller test_p2_product_broker_modes test_p2_controller_stream test_p2_entry_linking test_p2_management_unsent test_p2_management_unsent_stream test_p2_management_retry test_p2_management_precision test_p2_quote_retry
```

## L4b next implementation contract

This is still code work, not a market-open-only blocker:

1. Persist account-bound completion evidence separately from immutable broker deal rows. Require verified ledger/account/position/ticket binding, entry/exit volume reconciliation, commissions/swap/fees and a closed-position proof. Partial histories, reversals, missing entry rows and uncertain sends remain incomplete.
2. Expose paginated position/allocation outcomes separately from accounting rows, with the report's requested window and evidence coverage. Account + position is the identity; a matching broker ticket on a different account is not a match.
3. Build a separate signal outcome view from the expected allocation/attempt set and confirmed outcomes. One TP1 deal cannot imply the whole signal completed or won. Never infer unknown-origin rows to complete a group.
4. Test partial fills/closes, TP1 before TP2, changed targets, entry outside the selected window, missing history, mixed currencies and cross-customer/cross-broker ticket collisions. Test populated mobile/tablet/desktop navigation before marking this repair complete.

No actual broker or historical attribution was changed in this continuation.

Final focused command (isolated DB; sequential with other product tests):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts.test_recovery operations.test_account_supervisor operations.test_account_auto_recovery operations.test_managed_host_recovery operations.test_entry_access operations.test_activity_clock operations.test_native_authorization portal.test_repair_pages_browser
```

Outcome: all final targeted checks passed. No new `.env` variables; existing IC Markets/Exness examples unchanged. Full local acceptance is not claimed: L4b implementation and L5/L6 acceptance remain as listed above.
