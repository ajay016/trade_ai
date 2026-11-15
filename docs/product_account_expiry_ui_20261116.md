# Account expiry and payment notices — November 16, 2026

Existing phases: **8.2b–c** (account screens), **8.4f** (subscription visibility), **8.6e–f** (explicit recovery), **8.8c** (local acceptance). This is a repair within those phases, not a new phase series.

## Completed locally

- Account cards, account detail/connection controls and Overview distinguish expired app trading permission, withdrawn permission, expired trial/subscription, payment review, overdue payment, grace period, account allowance and inactive customer access.
- Notices render on the initial page, include readable UTC deadlines and role-appropriate billing actions. Account polling refreshes the notice without reloading the page. A healthy worker heartbeat cannot hide a billing block.
- Administrators inspecting customer accounts get the customer's billing screen, using its public identifier. Customers get their own billing screen; tenant visibility remains enforced.
- An activated account with expired permission offers **Renew permission & resume**. This explicit action extends only the expiry of the last approved manifest, under the account lock. It retains the exact risk settings, account, terminal, account key and worker credential. It records an audit event and then queues the existing reconciliation-before-restart workflow.
- Revoked permission, inactive approvers, changed identity/configuration, expired worker credentials and unpaid access are not renewed. Duplicate requests reuse the recorded result. Renewing permission is not proof that the account has recovered: watch for **Listening for signals**.
- Payment-blocked cards hide Resume and disable new activation, while leaving Disable automation available. Paying does not bypass connection/recovery checks or automatically enable an account intentionally disabled by its owner.
- Resume errors are readable, remain beside the button and do not reload the page.

## Operational inspection, not trading acceptance

Read-only inspection confirmed expired permission for the owner's Exness and IC Markets demo accounts. The test customer's Exness account has an expired trial as well, which takes precedence over worker/permission status. The other demo account and disabled real account had no subscription/permission expiry blocker at the check. That does not itself certify listening or broker readiness.

Both saved broker presets have `renew_while_active=False`. This change does **not** silently enable automatic renewal or alter the existing opt-in renewal policy. The explicit card renewal fixes the earlier need to disable/re-activate an account solely to refresh expired permission. Secure worker credentials that have themselves expired still require administrator connection review.

No operational database writes, permission extensions, payment records, worker restarts, account activation, broker orders, risk changes or ML changes were performed during this repair. No database migration or new `.env` variable is required.

## How to use the screens

1. Sign in and open **Accounts**. Administrators reviewing someone else should use **Customers → customer accounts**.
2. Read the coloured notice on the card. Its deadline is explicitly UTC.
3. **Trading permission expired:** on an activated account choose **Renew permission & resume**. Wait for the automatic checks and **Listening for signals**. A failure message means recovery has not passed.
4. **Trial expired / Subscription expired / Payment overdue:** choose the billing button. Customers can review/pay; administrators can review or record an actual received payment or apply an allowed extension. Return to Accounts afterward. Activate a disabled account, or resume an already activated account if its permission/worker also needs recovery.
5. **Customer access disabled / Permission withdrawn:** administrator review is required; paying or pressing Resume does not undo a withdrawal.

The existing operator CLI equivalent uses the same account-card service (substitute the username, account UUID and a stable request UUID; reuse that request UUID after an uncertain response). Normal operation does not require commands:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_automation resume --user USERNAME --account ACCOUNT_UUID --request-id REQUEST_UUID
```

## Verification

Combined isolated PostgreSQL/Chromium regression: **128 tests passed**. Covered permission renewal, idempotency, revoked/tampered/unpaid rejection, worker leases, credential rollover, account supervisor recovery, billing eligibility and account isolation. An existing peer-worker test incorrectly used a one-account trial for two active accounts; its fixture now uses paid two-account access. Production trial rules were not changed.

Earlier focused follow-up: **34 tests passed** after expiry-binding validation and mobile/error-feedback refinements (overlaps the final combined run). The final run also includes real-account-mode renewal and monthly invoices with no separate due_at field. The browser test deliberately exercises a rejected recovery and verifies that its readable error stays inline without navigation.

Chromium navigated owner/customer account cards for Demo and Real at **1440, 820 and 390 px**, verified notice/deadline/button visibility, billing navigation and restoration after payment, and saved screenshots in `data/product_platform/browser/access-expiry/`. Screenshots were visually inspected. Isolated synthetic fixtures never call MT5 or send orders.

Reproduce from the repository in VS Code with the `web/.venv` interpreter:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_access_status operations.test_account_configuration operations.test_activity_clock operations.test_runtime_controls operations.test_runtime_lease operations.test_credential_rollover operations.test_entry_access operations.test_account_supervisor portal.test_browser.TemplateBrowserTests.test_access_expiry_and_payment_cards_desktop_tablet_mobile --keepdb
```

This uses the disposable PostgreSQL cluster on port 55438, not the operational database. If that cluster is stopped:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
```

## Remaining scope

- **Local PC — existing 8.6e–f / 8.8c:** code and isolated tests completed for this repair. Actual renewal/recovery of the expired demo accounts remains an explicit operator action; trial/payment eligibility must be restored where applicable. No claim that these accounts recovered during UI work.
- **Live server:** deployment and live-server acceptance remain separate; no production service was deployed here.
- **Payment + email:** manual billing navigation is tested; external NOWPayments acceptance still requires merchant configuration/public HTTPS. Whop is deferred; Cryptomus remains a future adapter candidate. Unchanged by this repair.

Next operational step: open Accounts, review each notice, and use its action. Do not substitute a worker restart for settling expired billing access.
