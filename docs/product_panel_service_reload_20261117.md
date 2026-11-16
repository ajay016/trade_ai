# Panel service reload and prominent account warnings — November 17, 2026

Existing phases 8.2b–c / 8.6e–f / 8.8c. This supersedes the Windows-restart instruction in the earlier recovery-message report.

## What changed

Account recovery problems are now full-width alert panels above the controls: warm red background, contrasting border, alert icon, bold **Trading needs attention** heading and readable explanation. Recovery progress is amber; listening is green. Expired access/payment notices keep their existing payment actions rather than being replaced by recovery advice. The palette elsewhere is unchanged. Owner/customer and demo/real accounts use the same component. No raw diagnostic code is added to customer copy.

Owners now have **Operations → Reload trading services**, also available through **Manage Windows hosting → Load trading fixes without restarting Windows**. The action applies only to the enabled local Windows host. A confirmation explains the interruption for all active accounts, preservation of broker-side SL/TP, and possible resumption of new signals. It runs asynchronously with visible progress/errors; no page reload. Customers cannot access this host operation and continue to use their own account's Resume trading control.

The existing Windows task identity, installed runner path and recorded owner must match. A named mutex and 60-second repeat guard prevent overlapping reload clicks. The script stops the specific scheduled task and its verified Python descendants using retained process handles and creation-time checks. It does not use an image-name-wide kill and does not terminate MT5/native descendants. It refuses to start a replacement when stopping the captured Python tree is unconfirmed. Existing lease/OS-lock/reconciliation checks remain responsible for safe account recovery and uncertain broker results; no ledger, halt, configuration, activation or risk rule is erased. Request/stop/start/failure stages are recorded in the local `host-reload-<host-id>.jsonl` history.

Windows Task Scheduler alone did not stop the dummy Python child during the first test; this was fixed before delivery. Microsoft documents [Stop-ScheduledTask](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/stop-scheduledtask) as stopping the task, not proof that every child has exited. The retained-handle cleanup and explicit exit checks address the tested child-process behavior.

## Owner steps

1. Keep Windows running. Open the website and refresh once with Ctrl+F5. If the website itself is stopped, start the Django website using the existing project startup instructions; this is separate from trading services.
2. Sign in as the owner with your email, password and Authy code.
3. Open **Operations → Reload trading services**, or [open Windows hosting at the reload section](http://127.0.0.1:8000/controllers/hosts/#reload-services).
4. Click **Reload trading services · [your machine name]**. Read the interruption notice, check its confirmation box and choose **Confirm service reload** once. This is host-wide: channel management briefly pauses, existing broker-side protection remains, and already-activated accounts may trade new signals once recovered. It does not intentionally close positions or activate disabled accounts.
5. After the start-request confirmation, click **Check account status**. A service-start request is not proof that any account is listening.
6. On **Ajay Real 1**, wait if Recovering; if still needing attention, click **Resume trading** once. If already Listening for signals, no action is needed. The account display refreshes every 15 seconds.
7. Use **Signal history** and **Reports** for subsequent fresh signals. Do not replay earlier missed signals. Leave expired demo accounts disabled unless you want them activated separately.

If the reload cannot be confirmed, the panel displays the failure and tells you to check account status. It does not report successful trading. If requested again within a minute, it asks you to wait and check Accounts. Do not click repeatedly or delete account records.

## Validation and limits

- 25 isolated Django/unit/Chromium tests passed: access control, explicit confirmation, wrong host/disabled host rejection, timeout and failure feedback, repeat feedback, owner/customer demo/real alert presentation, 1440/768/390 layouts, resume progress/failure/listening, expiry/payment notices.
- Windows integration test used an isolated dummy project and uniquely named temporary scheduled task: wrong owner rejected before stopping; old Python parent and child exited; harmless native process preserved; replacement dummy tree started; repeat request refused. Test task removed afterward. No product accounts were loaded by this test.
- Desktop and mobile alert screenshots inspected. Generated screenshots remain under `data/product_platform/browser/recovery-explanation/`.
- No operational host reload, account resume, real/demo orders, risk changes or ML work performed in this task. Actual real-account readiness must be observed after the owner runs the action. No new `.env` variables or migrations.

## Operator and test commands

Optional equivalent, from the project directory; affects all active accounts assigned to the selected local host:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_managed_host --host HOST_UUID --owner platformowner --reload-services --confirm-interruption
```

It invokes the same authorization and reload service as the panel. `HOST_UUID` is the selected registered Windows host identifier, not an account or terminal login. Normal use should be through the panel.

Isolated regression command (no broker orders/services):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_host_reload operations.test_account_messages operations.test_activity_clock portal.test_browser.TemplateBrowserTests.test_failed_recovery_card_explains_action_for_owner_and_customer portal.test_browser.TemplateBrowserTests.test_customer_resumes_from_card_without_configuration_or_reload portal.test_browser.TemplateBrowserTests.test_owner_service_reload_confirmation_and_feedback_without_navigation portal.test_browser.TemplateBrowserTests.test_access_expiry_and_payment_cards_desktop_tablet_mobile portal.test_browser.TemplateBrowserTests.test_account_card_readable_recovery_status_desktop_tablet_mobile --keepdb
```

Opt-in Windows dummy-task integration test (creates/removes only a uniquely named test task and harmless dummy processes; requires task-management permission):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/verify_host_reload_windows.py
```

Local PC: this implementation/testing complete; operational use left to the owner as requested. Live server and payment/email work unchanged. ML untouched.
