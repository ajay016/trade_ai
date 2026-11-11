# MT5 update startup recovery — November 12, 2026

Existing phases **8.6e–f / 8.8c**, with account-status presentation under **8.2**. No new phases.

## Problem and repair

All three activated demo accounts were blocked with `ACCOUNT_PORTABLE_START_NOT_CONFIRMED`. The managed host and Telegram publisher were alive but had zero account workers. Their saved worker PIDs were historical, not running workers.

The November 11 MT5 journals show update handoffs during cold startup. Two terminals recorded their final launch about 23 seconds after startup; the application stopped waiting at 22 seconds. A config-parsed message is not final launch confirmation. The timeout also left recovery permanently blocked instead of scheduling another check.

- Keep the encrypted startup config available up to 45 seconds **only after an update handoff naming that exact config and terminal folder is observed**. Ordinary startup retains the 22-second limit. Readiness still requires the actual terminal-launch marker and subsequent identity, path, signature and broker checks.
- Known startup-confirmation and connection failures receive paced, read-only recovery checks. Previously blocked records with those specific codes can requeue only while the same active intent/revision remains. They cannot bypass a user stop, wrong-account detection, unresolved orders, approval checks or process locks.
- Account cards now explain the current problem in readable text. A stale failed-worker file cannot override the current startup observation. Unknown codes get a generic recovery instruction instead of raw internal text in the card.
- Status messages wrap within mobile/tablet cards. Trading controls explain the distinction between bounded crash retries and paced connection retries.

## Tests

- **88 passed:** startup handoff, supervisor, automatic recovery and enrollment suites. Includes late successor launch, bounded waiting, wrong-config handoff, old blocked-state recovery, repeated retries without duplicate worker launch, stop and identity blockers.
- **11 passed:** mocked native terminal startup tests, including shared demo/real identity paths, encrypted-config lifetime and preserving open exposure. No real-money orders.
- **17 passed:** readable status, activity freshness, recovery feedback and browser recovery navigation.
- **2 passed:** customer account-card status at 1440/768/390 pixels and owner runtime controls. The first run exposed status text overflow; wrapping was fixed and the rerun passed. A further single-test run captures full-page screenshots for review.

These are 118 passing test executions across the listed suites, plus the repeated visual check; they do not prove every possible future broker behavior.

## Actual recovery result

After explicit user approval to recover all three demo accounts, the idle managed host was reloaded with tested code. Its scheduled supervisor recovered the existing activated accounts without direct edits to their risk settings, desired states or ledgers.

At **00:00:51 Dhaka, November 12**:

| Account | Verified state |
|---|---|
| Owner Exness demo | Listening for signals |
| Owner IC Markets demo | Listening for signals |
| Customer Exness demo | Listening for signals |

Publisher alive, three account workers; same worker PIDs at the follow-up. Read-only exact broker identity checks found zero positions and zero pending orders on each account. Risk-policy hashes and per-account lot settings matched the pre-repair snapshot. Entry-attempt counts stayed **29 / 21 / 36** respectively: recovery did not resend entries. No test order was submitted in this repair; activated accounts remain eligible for new channel signals.

Private evidence stays under ignored `data/product_platform/acceptance/`: `recovery_20261108/startup_repair_*.json`, `startup_repair_positions.json`, the four startup test logs, and screenshots under `data/product_platform/browser/recovery-status/`. No credentials are included in this document.

## Use the panel

Open **Accounts** to see your own account status. For a customer's account, use **Customers → View accounts**. The badge must say **Listening for signals**; an activated button alone is not readiness proof. Open **Signal history** to inspect that account's accepted/rejected messages, and **Trades & reports** for collected broker deals. Owner **Trading controls → Check recovery** remains available; it shows an in-place result and does not itself start trading.

Refresh once with **Ctrl+F5** for the updated status script/styles. No new environment variables or migrations are required. Existing IC Markets/Exness configuration, risk settings and ML remain unchanged.

## Optional operator/test reference

From the repository folder in PowerShell:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_startup_handoff operations.test_account_supervisor operations.test_account_auto_recovery operations.test_enrollment
.\venv\Scripts\python.exe -m unittest tests.test_p2_account_terminal_startup -v
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_messages operations.test_activity_clock portal.test_recovery_feedback portal.test_browser.TemplateBrowserTests.test_recovery_inline_feedback_navigation_and_responsive_layout
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_browser.TemplateBrowserTests.test_account_card_readable_recovery_status_desktop_tablet_mobile portal.test_browser.TemplateBrowserTests.test_account_runtime_requests_and_commands
```

Product tests use the isolated PostgreSQL cluster, not operational account records. Native tests mock broker calls. Expect `OK`. Existing `product_managed_host --host HOST_UUID --owner OWNER --check` checks/starts the host for already-activated accounts and can resume demo execution; it is not a read-only diagnostic and is not needed for normal panel operation.

## Remaining work, without moving the local finish line

- **Local PC:** this reproduced startup defect is repaired and actual three-account recovery passed. Verify continued natural channel operation after the reload. Other pages' raw diagnostic/status presentation still needs review; this change covers account health cards and the recovery path, not every signal-history label. Older missing trade/message evidence and larger-fleet capacity remain acceptance limits, not missing new local features.
- **Live server:** previously deferred Windows deployment, security, backup/restore and deployed load/recovery acceptance.
- **Payment + email:** previously deferred production Whop/crypto, billing scheduling and sender/domain delivery acceptance.

Next local implementation: finish readable signal-history/incident feedback under the existing UI phase, retaining detailed owner diagnostics and exact recorded broker evidence. Do not treat this recovery result as production or large-fleet acceptance.
