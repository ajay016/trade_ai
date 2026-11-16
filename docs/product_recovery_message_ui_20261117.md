# Account recovery explanation and owner steps — November 17, 2026

Existing phases 8.2b–c / 8.6e–f / 8.8c; no new phase.

## Implemented and tested

- A blocked automatic recovery now says: “Trading is stopped because automatic recovery failed. Choose Resume trading to check the connection and existing trades again. Trading resumes only after the checks pass.”
- Current recovery progress takes precedence over old worker failures. Unknown failures give an action without exposing private error text. This explains the known recovery state; it does not invent a missing underlying broker diagnosis.
- The immediate status poll no longer erases the accepted Resume request. Its acknowledgement remains alongside the latest recorded status until progress is observed. A later failure remains visible and retryable; success requires Listening for signals.
- Account details point to Resume trading on the account card.
- 15 isolated unit/browser tests passed. The resume browser test was extended and rerun successfully for pending, failed, then listening states. Browser checks cover owner/customer views, demo/real labels and 1440/768/390 widths, with no horizontal overflow. Desktop/mobile screenshots reviewed. Simulated account status and recovery service only; these are not broker execution acceptance tests.
- Windows startup task was read and is Running. No task settings, processes, trading permissions, risk settings, ML or account records were changed. No orders or replay. No new environment variables or migrations.

## Steps for the owner

1. Save work, then use Windows **Start → Power → Restart** to load the previously tested background worker/gateway fixes. Restarting only the website does not reload those processes. This briefly interrupts channel-driven management for every running account; existing broker-side SL/TP remain at the broker. The enabled startup task can recover already-activated accounts after Windows login, so eligible new signals can trade once recovery succeeds.
2. Sign back into Windows. Allow the existing automatic startup task to begin; do not reinstall MT5 or launch duplicate controllers.
3. If the website is not running, open the project in VS Code, open its terminal and run:

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

4. Open http://127.0.0.1:8000/login/, sign in with your owner email/password and Authy code. Open **Accounts**, then refresh once with **Ctrl+F5** to load the updated browser script.
5. Find **Ajay Real 1**. If it already says **Listening for signals**, no further recovery action is needed. If it says **Recovering…**, wait. If it still says **Needs attention**, click **Resume trading** once. This checks the account and can resume real trading after checks pass; it is not merely a read-only status button.
6. Watch the confirmation and status, which refresh in place every 15 seconds. Success is **Listening for signals**, not just “Real login verified.” If recovery fails, read the new message and record it; do not delete account/ledger records or repeatedly click Resume.
7. For the next fresh channel signal, use that card's **Signal history** for the recorded action/rejection reason and **Reports** for recorded deals. Listening does not guarantee every signal passes the unchanged risk checks. Do not replay the earlier missed entries.
8. Leave the expired demo accounts alone unless you want to enable their automation too. Their **Activate trading** action is separate from the real account's recovery.

These steps were documented, not executed on the operational real account in this task.

## Regression commands

Run from the project directory; the wrapper uses the isolated PostgreSQL test database and disables real integrations:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_messages operations.test_activity_clock portal.test_browser.TemplateBrowserTests.test_failed_recovery_card_explains_action_for_owner_and_customer portal.test_browser.TemplateBrowserTests.test_customer_resumes_from_card_without_configuration_or_reload --keepdb
```

Checks message priority/privacy, account-state interpretation, responsive owner/customer demo/real screens, and asynchronous resume feedback. Screenshots: `data/product_platform/browser/recovery-explanation/` (ignored generated artifacts).

## Scope and remaining work

Local PC: this UI repair is complete and tested. The prior worker repair still requires loading into running services and a fresh operational recovery result; the owner requested to do this personally. No claim that the real account has resumed. Live server and payment/email: unchanged. ML: untouched.
