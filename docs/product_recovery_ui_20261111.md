# Recovery check feedback and navigation — November 11, 2026

Existing phases: **8.2 / 8.6e–f**. This is a repair to the owner recovery interface, not a new phase or proof that an operational account has recovered.

## Completed

- Recovery submits in place with a disabled button and visible checking message, followed by readable success or failure. It does not reload the page.
- A returned recovery failure is no longer displayed as a successful request. Unknown exception details are sanitized; diagnostic codes are available in collapsed owner details.
- Account trading controls now have a prominent **Check recovery** link. The recovery page has **Trading controls** and **Back to trading controls** links.
- Session expiry, interrupted responses and timeouts show explicit feedback. The browser does not automatically retry an uncertain request.
- The existing recovery service, account authorization and CSRF protection remain in use. No recovery, start, stop or restart command was sent to an operational account for this UI test.

## How to use

1. Sign in as the owner and open the account's **Trading controls**.
2. Refresh once with **Ctrl+F5** to load the updated script.
3. Choose **Check recovery**, then **Check recovery — no orders**.
4. Wait for the result in the same panel. A failed check means the account has not recovered; read its explanation.
5. Choose **Back to trading controls**. A passed check does not itself start trading.

## Verification

Saved test log: `data/product_platform/acceptance/recovery_ui_20261111.log` (private, ignored).

**10 tests passed**: seven focused backend tests and three browser regressions. Browser coverage includes failure/success feedback, no full reload, progress/disabled state, return navigation, expired sessions and horizontal-layout checks at 390, 768 and 1440 pixels. Backend coverage includes customer denial, CSRF rejection, sanitized exceptions and the no-JavaScript fallback. Broker responses in these UI tests are simulated; no demo or real trades were sent.

Run from the repository folder in PowerShell:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_recovery_feedback portal.test_browser.TemplateBrowserTests.test_recovery_inline_feedback_navigation_and_responsive_layout portal.test_browser.TemplateBrowserTests.test_account_configuration_navigation_upload_errors_and_scope portal.test_browser.TemplateBrowserTests.test_account_runtime_requests_and_commands
```

This uses the isolated product test database, not operational account records. Expected summary: `Ran 10 tests` and `OK`. The optional equivalent recovery CLI remains documented in the owner configuration page and product commands guide; normal use is through the screen.

## Still left

- **Local PC:** investigate and verify the underlying account startup/grant failure separately. The last inspected startup observation was `ACCOUNT_PORTABLE_START_NOT_CONFIRMED`; this UI repair does not establish current account readiness. Other pages' raw diagnostic labels are outside this focused repair.
- **Live server:** existing deployment, security, recovery and capacity acceptance remain unchanged.
- **Payment + email:** existing production payment/domain and sender acceptance remain unchanged.

No new environment variables, migrations, risk changes or ML changes.
