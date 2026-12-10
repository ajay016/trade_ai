# Local account activation and acceptance

## MT5 login verification feedback

### Automatic Exness partner verification (customer real accounts, phase 8.4f)

Choose **Accounts → Add account**, enter the exact Exness server, MT5 login and trading password, then select **Connect account**. A successful MT5 login starts the signed partner lookup in the same registration flow. The registration result, account card and connection page explain the outcome.

| Result | What happens next |
| --- | --- |
| MT5 rejected the login | Confirm the login, server and trading password with Exness. Partner identity cannot be established from a rejected login. |
| Account not listed under our Exness partner | The completed report omitted this MT5 login. Confirm the referral for this particular trading account with Exness. The assigned Windows host rechecks automatically. |
| Verification temporarily unavailable | A complete, consistent report could not be read. The host retries automatically. |
| Account recovery required | The Exness client already belongs to another SignalDesk profile. Recover the original profile or contact support. |
| Exness partner verified | The partner requirement passed. Activation still checks the subscription and broker permissions. |

Retries use the existing managed-host service or its scheduled idle pass, consider one eligible account per pass, and wait at least five minutes between background attempts for an account. The queue survives restart in PostgreSQL. Existing running hosts pick up the retry code on their next load. The registration lookup runs immediately in the updated web application. Existing pending records are classified from fresh evidence. No environment variable or migration is required.

Open **Accounts → View connection**. Saving replacement credentials records them. Click **Verify real account (no orders)** or the demo verification button to check them with the broker. **Refresh connection status** reads the latest result and preserves the explanation. Connection history shows each check in plain language.

A broker login rejection means the broker declined the submitted login, trading password and server combination. The broker response does not identify an individual incorrect field. Confirm the exact server in the broker's account details and enter the MT5 trading password in the panel. A terminal connection failure means the connection could not be established. A rejected saved terminal session has a separate message if the new credentials could not be submitted. Only a dedicated, unassigned, never-verified portable terminal can retry its first login with the supplied credentials.

**November 23 local check (8.4f / 8.8c).** In the isolated customer workspace the assigned real terminal and an independent fresh terminal both received a broker login rejection. The customer browser displayed the rejection after reloading the page and clicking Refresh. No order was sent. Customer payment followed by automatic startup still requires a successful, trading-permitted broker login.

To repeat the focused PostgreSQL and Chromium tests from the project directory:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_existing_enrollment operations.test_account_onboarding portal.test_browser.TemplateBrowserTests.test_secure_demo_enrollment_customer_and_owner_flow portal.test_browser.TemplateBrowserTests.test_verified_cooldown_feedback_demo_real_owner_customer portal.test_browser.TemplateBrowserTests.test_customer_partner_check_unlocks_activation_on_same_page --keepdb
```

## Use the panel

1. Open **http://127.0.0.1:8000/accounts/** and sign in with your product email, password and authenticator. Choose **Add account**, **Demo**, the matching broker/server and the MT5 login.
2. Choose **Connect account**. Enter that account’s MT5 login and password. **Save protected credentials** provisions its terminal from the reviewed broker template. Verify the connection on this page, or let activation perform the check.
3. Choose **Activate trading** on its card, detail or connection screen. Wait for **Listening for signals**. An activation request alone does not prove the worker has connected. This button can enable demo orders. Each activated account independently receives the channel message, applies its own policy and gets its own broker result.
4. **Lot rules** shows USD equity floors and the volume of each target. Two targets at 0.02 lots mean 0.04 lots in total. Add, change or remove rows while the worker is disabled. Missing recommended rows fall back to the existing default. Changes require confirmation. **Reset defaults** restores the original schedule for that account only.
5. **Disable automation** stops that account’s worker. Its broker positions, pending orders and protective orders stay at the broker. To remove the account, choose **Delete account**, enter its exact label and confirm. An approved trading account requires a fresh broker check showing zero positions and pending orders. SignalDesk removes its registration, saved credentials, reports and routes. It closes the dedicated MT5 process, removes the provisioned folder and releases the Windows slot. See [terminal cleanup and retry](#terminal-cleanup-and-retry).
6. The owner uses **Operations** for controller status, message decisions, rejection reasons, recovery and emergency **Close all**. Customers have their own account controls and reports. Operator commands are confined to owner screens or the operator documentation.

Active superusers, including additional administrator partners, do not need subscriptions for their own MT5 accounts. Customer accounts require trial or paid capacity. Trials default to one account; the owner can set another allowance. Live-account registration is available for reporting. Broker order execution here is demo-only.

## Terminal cleanup and retry

The panel attempts cleanup after the database commits the deletion when it runs on the assigned Windows machine. If the host is offline or Windows has a file locked, the Accounts page shows **Deleting terminal**. The slot stays reserved until the folder is gone. The Windows host processes due cleanups while supervising other accounts and at its next scheduled run, including after sign-in with all trading workers stopped. Refresh Accounts to see the result. If the message says ownership needs review, the operator should check the slot assignment and configured provisioning root.

Only a SignalDesk-provisioned folder for that exact account is eligible. A manually installed terminal adopted for observation remains on disk. The base installation, shared broker templates, other customers' folders, billing history and unpaid invoices are retained. Automatic deletion applies to registrations removed with this version. Pre-existing orphan folders have no deletion record and are not swept.

The trusted owner CLI uses the same label confirmation and broker checks as the panel. Run from the project directory, substituting the actual account UUID and label.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_delete --owner platformowner --account ACCOUNT_UUID --confirm-label "Exact account label"
```

For deployment, apply the additive queue migration and load the updated web and managed-host code. The existing Windows host recovery task must be enabled for unattended retries. On the local interactive Windows setup it runs while the service user is signed in.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate operations 0027
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_cleanup trading.test_account_lifecycle --keepdb
```

The tests use disposable PostgreSQL and temporary account folders. The optional Windows acceptance test copies the base executable into a new temporary folder beside the base installation, opens it in portable mode without a broker login, then exercises the normal scheduled cleanup. The following variable applies only to this test session.

```powershell
$env:SIGNALDESK_TEST_MT5_BASE = 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_terminal_cleanup.TerminalCleanupTests.test_running_disposable_mt5 --keepdb
Remove-Item Env:\SIGNALDESK_TEST_MT5_BASE
```

On November 23, 2026, all 73 targeted tests passed, including the customer browser flow. On Windows, deleting the disposable account stopped its running MT5 copy. A file held open by the test kept the cleanup pending and the slot reserved. After the lock was released, a fresh scheduled-host process recovered the job from PostgreSQL, removed the remaining folder and released the slot. The test advanced the retry timestamp and restarted the host process without rebooting Windows. Separate assertions verified preservation of the shared template, base executable, a sibling account and its files, and a USD 150 unpaid invoice. Operations migration 0027 was applied on the local product database. Existing trading hosts load background retry support at their next normal start.

## Local PC

**8.4f / 8.6c.3b** — Reviewed broker templates, enrollment, account-specific policy, routes, activation and independently fenced workers are available for Exness and IC Markets. Installations are confined to `E:\Software\MetaTrader5 Apps`. Each managed account gets its own terminal. Host capacity bounds resident workers; check concurrency limits how many new workers start in one pass. Verification uses the broker-specific server catalogue and checks terminal identity. First-time credentials use an encrypted temporary startup file when required. A stopped, verified-flat terminal may be prepared automatically. Broker prohibitions and unknown exposure block preparation.

**8.6c.3c / 8.8c** — On November 6 UTC, controlled messages entered the product’s normal delivery and broker execution paths for an unsubscribed owner and a trial customer. Both the existing terminals and newly provisioned installations returned two confirmed fills and two confirmed closures per broker. In the final fresh-install run, Exness used 0.04 lots per target, IC Markets 0.02. Both returned zero open positions and zero pending orders. These were synthetic channel messages and actual broker demo orders. The service retained the approved volume despite an instruction suggesting larger lots. An entry-stop change still requires the broker to accept that price.

The first fresh-install run caught a denied unsent TP2 close during a background observation. A scoped test-only cleanup flattened that allocation. The fix retries only when it has positive proof of no send, within the original instruction’s deadline, and rechecks permission before sending. The repeat sequence closed all four positions normally. Both disposable account registrations were then deleted, re-added, verified and brought online again without publishing a trade instruction. The original product registrations were preserved. Their read-only recovery matched the test deal evidence and verified both flat.

**8.6d–f** — Scoped controls, lease/heartbeat display, broker history and the windowless Windows recovery task are implemented. Under **Operations → Windows hosting**, use **Enable recovery**, **Check status** or **Disable recovery** on the local machine. The task checks once per minute while its Windows user is signed in. An inactive account stays inactive. Ambiguous broker sends require reconciliation; recovery must not blindly resubmit them. Normal activation may require refreshing an expired approval.

**Recovery exercise** — The test terminated the known Exness worker process while both accounts were active in an isolated test database. The supervisor verified the broker state, started one replacement Exness worker with a new lease epoch, and IC Markets kept the same running worker. No trade instructions were published during this exercise. The actual Windows recovery task ran with both original accounts disabled and recorded `ALL_ACCOUNTS_DISABLED`.

**Test results** — The Django suite passed 596 tests, including Chromium browser journeys. A focused controller suite passed 495 tests. Additional targeted runs covered the updated customer verification screen, mobile lot editor, deletion, worker recovery, authorization and windowless task startup. In the final two-account order run, publication-to-attempt times for TP1/TP2 were 3.52/4.41 seconds at Exness and 1.30/2.67 seconds at IC Markets. Both rejected an immediate move to entry on minimum stop distance; both later closed TP2. These timings describe this one message, not a throughput or latency guarantee.

**Still open** — 2.1–2.2 clean operational Telegram-day/message acceptance, 8.5e unattributed history without matching evidence, and 8.6g sustained capacity measurements beyond two terminals. A bounded controlled sequence cannot establish a 10-day pass or a 100–300-terminal capacity figure.

## Live server

**8.7 / 8.8** — Provision Windows hosts, deploy the gateway and database, configure service identities, TLS, monitoring and recovery after real reboot/logoff. Run the same two-account acceptance against the deployment and measure capacity before adding users. MetaApi remains deferred.

## Payment + email

Commercial Whop and crypto payment verification, production email delivery, domain setup and end-to-end paid renewal acceptance depend on the deployment. They are separate from local demo account activation.

## November 7 follow-up

Customers can select a listed server or type their exact broker server. Registration reserves their own plan capacity. Read-only MT5 login proof binds the identity. A verified Real account remains read-only. Each eligible demo account has its own **Signal history** with delivery state and broker evidence captured at processing. The account must have a current lease, worker heartbeat, reviewed routes and a healthy subscribed Telegram publisher before the card can show **Listening for signals**. See the [current outstanding acceptance](product_remaining_work.md#november-7-customer-onboarding-and-worker-evidence--current-checklist).

## One shared, signed-out MT5 base — verified November 7

Chromium tested the owner and customer through the actual registration and credential forms. The base directory supplied neither account's login. The first attempt exposed a rejected server-family name and a terminal that could not attach before broker discovery. SignalDesk now searches the exact server through MT5's company directory, defers a recognized startup update on its own child and verifies the actual login/server/mode. A read-only binding guard prevents the same server and login being enrolled twice under different broker labels. Each eligible demo account must pass its own terminal permissions and balance reconciliation.

Final private run `acceptance_demo_20261106_215543_0b8c1a`: Exness owner and IC Markets customer both recorded DEMO_LOGIN_VERIFIED and ACCOUNT_RECONCILED_START_SEPARATELY, zero positions, zero pending orders and zero sends. Clicking Activate returned the expected execution-disabled message. This exercise did not run controllers. See [commands and panel paths](product_project_start_commands.md#one-mt5-installation-for-multiple-accounts).


Final verification run `acceptance_demo_20261106_222222_df0172` checked each portable executable against MT5 Base and confirmed that no account login database existed before first verification. Both browser roles passed login, guarded activation and signal-history navigation. Both broker reconciliations passed with zero positions, pending orders and sends. Test terminals were closed afterward.

The final Django/PostgreSQL suite passed 619 tests in 676.948 seconds, including Chromium. The separate controller suite passed 132 tests. A further three-account synthetic sequence exercised a rejected SL update, another account's successful update, a customer joining midstream and exact close targeting. A close published before the slower accounts filled was recorded as POSITION_OPENED_AFTER_INSTRUCTION. A fresh close after their fills closed the targeted allocations. No earlier command was applied to a position it predated. Operational records and test results are private under data/product_platform/acceptance.


## Windows terminal slots

As the owner, open **Accounts → Windows terminal slots**. Under **Your machines**, the first number is reserved capacity and the second is the limit. Choose **Edit terminal limit** to change it. The inventory below identifies the customer, account, Windows process, requested automation and reservation. A newly prepared account can hold a slot before its first connection.

**Disable automation** stops that account’s worker. Once its in-flight worker and read-only checks finish, SignalDesk closes its private MT5 process and releases the slot. The installation and saved account settings stay available. **Activate trading** reserves capacity again before the usual entitlement, identity and broker checks. If all slots are reserved, another account must release one or the owner must change the machine limit. **Delete account** removes the private installation after the existing broker-exposure checks. A locked folder stays queued for cleanup. The MT5 base and adopted installations have separate ownership and are protected.
