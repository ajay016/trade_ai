# Team management for TradeHum

## Use the owner dashboard

These links apply once the team branch has been merged, migrated and released. The primary owner is the oldest Django superuser by numeric ID. An inactive primary owner does not pass control to another login. Existing superusers keep their previous permissions outside team management. Use a new email for each delegated administrator.

1. [Sign in](https://tradehum.com/login/) as the primary owner. Open **Workspace settings → [Team management](https://tradehum.com/workspace/team/)**.
2. Choose **Invite administrator**, enter their name and a dedicated email address, then select **Send invitation**. Never share the owner password or authenticator. A pending invitation reserves the address. No feature access is granted yet.
3. On **Permissions**, search for a feature or choose a section. Set **No access**, **Read only** or **Read & write**. Only features with a supported action offer the third option. Check the description for exactly what it allows. The action applies across this workspace, including existing customer data. Review the additional confirmation for new sensitive grants and choose **Save changes**.
4. The person opens the invitation in a signed-out browser, pastes the separate code, sets a password and signs in using their own email. They set up their authenticator and enter the current six-digit code. The single-use invitation expires after 24 hours. **Resend invitation** invalidates the old code. Never forward an invitation to another administrator.
5. The [team workspace](https://tradehum.com/workspace/team/desk/) shows only shared features. Each change has a review screen. Team members use separate, limited views and cannot open unrestricted owner URLs, Django admin, customer self-service or other APIs. They can manage their own sign-in security.
6. To change access in either direction, find the person, open **Permissions**, adjust any selection and save again. An open team page checks for changes every 15 seconds while visible and when brought back into view. Every new server request checks the current grant. A write that has already acquired the membership lock can finish before a downgrade commits. Completed actions and previously viewed information cannot be recalled.
7. Open **Activity history** to review the operator, time, feature, record ID and permission changes. The team log identifies the actual administrator. Legacy operational logs can name the authorizing owner. The history covers successful sign-ins, membership events and accepted actions. It is not a record of every page view or unsuccessful request.
8. **Suspend access** invalidates sessions and pending codes. **Restore access** preserves saved permissions and requires fresh sign-in or a new invitation. To permanently remove all grants, set every shared feature to **No access**, save and suspend. Membership and audit history are retained.

## Access boundaries

For a support administrator, start with **Customers → Read only** and optionally **Sales enquiries → Read & write**. Leave Windows hosting and trading operations at **No access** unless explicitly needed. Granting customer access does not authorize trading, account deletion or refunds.

| Area | Separate write permissions | Read-only information |
| --- | --- | --- |
| Customer management | Customer display names, complimentary and sandbox access, trial decisions, sales enquiry reviews, unused login deletion | Each permission can be granted for viewing alone |
| Windows hosting | Existing machine names and limits, pause or resume new assignments | Capacity notices, setup requests, slots, releases, provisioning, resource observations |
| Trading operations | Customer account removal requests, broker availability, new-entry controls, close open positions | Masked account details, deals, operations, events, processes, report collection |
| Plans & billing | Monthly terms and package availability, refund records, monthly grace and trial settings | Subscriptions and invoices |
| Workspace & delivery | Notification recipients and channels, website policy text, help and video links | Notification viewers see enabled channels only |

A close request covers open manual and automated positions across **demo and real accounts**. It leaves pending orders in place. Stopping new entries leaves existing positions open. Refund recording is for an already completed external refund. It does not move funds. Customer deletion requires an unused login without linked records. Trading account removal uses the existing asynchronous cleanup process. Check its status separately. No access to pairing keys, server credentials, private login secrets, raw account passwords or team administration is delegated. New features stay unavailable until reviewed and registered.

## Local verification

Open the **tradehum-team** worktree in VS Code. Choose **Python → Select Interpreter** and select the installed web interpreter in the sibling checkout. From a PowerShell terminal in the worktree root, use these commands with the existing disposable database created for this branch. The port setting below is specific to this worktree. The temporary Python path loads this worktree's modules first.

```powershell
$py = (Resolve-Path '..\trade_ai\web\.venv\Scripts\python.exe').Path
$env:TRADEHUM_TEST_CLUSTER_PORT = '45463'
$env:PYTHONPATH = "$PWD\web;$PWD;$PWD\src"
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PLAYWRIGHT_BROWSERS_PATH = "$env:LOCALAPPDATA\ms-playwright"
$env:PYTHONUTF8 = '1'
& $py web\scripts\local_postgres.py start --bin E:\Software\PostgreSQL18\bin
& $py web\manage.py check
& $py web\manage.py makemigrations --check --dry-run
& $py web\scripts\test_product.py team --keepdb
& $py web\scripts\local_postgres.py stop --bin E:\Software\PostgreSQL18\bin
```

The checks should report no issues and no missing migrations. The test command creates a separate test database, uses in-memory email and runs the owner and administrator in two Chromium sessions. Expect **OK**. Expected denial tests exercise 403 responses. Browser screenshots are under the ignored `data/product_platform/browser/team` directory. The start and stop commands are for the isolated cluster only. Skip start if it is already running. The existing full-suite runner also includes team by default.

For a wider local regression check, run the following in the same disposable test shell before stopping the test cluster. The worker enrollment fixtures need a key. The temporary key is generated in memory for this shell only. Never run this block in a shell used for real workers. A missing test key will cause four enrollment checks to fail. Use the serial runner on Windows if a parallel test process cannot return a traceback.

```powershell
$env:WEB_WORKER_ENCRYPTION_KEY = (& $py -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')
& $py web\scripts\test_product.py team operations.test_worker_release portal.test_browser.TemplateBrowserTests.test_report_navigation_spacing portal.test_browser.TemplateBrowserTests.test_interrupted_activation_checks_status_without_reposting billing.test_crypto_browser --keepdb --verbosity 2
& $py web\scripts\test_product.py portal.test_browser.TemplateBrowserTests.test_populated_page_inventory_visual_audit --keepdb
```

The first command generates the disposable key. The next two exercise access changes alongside worker and billing checks, then check the populated page inventory. Look for **OK** and an empty `data/product_platform/browser/full-ui-audit/issues.json` array. Close that PowerShell session after stopping the test cluster.

For an installed environment after merging, use its normal web interpreter and the correct database. Review the pending migration list, apply the additive team migration before starting the updated site, collect static assets, then use the site's normal web service restart procedure.

```sh
python web/manage.py migrate --plan
python web/manage.py migrate team
python web/manage.py collectstatic --noinput
python web/manage.py check
```

No team-specific environment variables are required. Invitations depend on the existing identity mail configuration, public HTTPS origin, sender and TLS SMTP settings. Team sign-in requires the existing MFA encryption key. Do not change a working key or copy production secrets into the test worktree. A delivery failure leaves the login disabled. Correct mail configuration and resend. A stale-editor warning means another change was saved first. Review the latest permissions before submitting again.

After deployment, verify with a private test address, in separate browser profiles. Grant read access to terminal limits, upgrade to write and open the review form without submitting. Downgrade again in the owner profile. Confirm the old form cannot write. Suspend the login, confirm the session loses access, then review the history. No live trading or payment action is needed for this check.

## Optional operator commands

Run only from a trusted application shell with access to the intended database. Use the same primary owner and the specific member ID from the list. The examples use a placeholder address. Each mutation advances the revision when it changes state. Refresh it with **show** before the next command. **invite**, **resend** and restoring a pending invitation can send email.

```powershell
$owner = 'owner@example.test'
python web/manage.py team_access features --owner $owner
python web/manage.py team_access list --owner $owner --page 1
python web/manage.py team_access invite --owner $owner --email 'admin@example.test' --name 'Alex Morgan'
$member = 'MEMBERSHIP_UUID'
python web/manage.py team_access show --owner $owner --member $member
python web/manage.py team_access resend --owner $owner --member $member --revision 1
python web/manage.py team_access set --owner $owner --member $member --revision 2 --grant limits=read --grant enquiries=write
python web/manage.py team_access set --owner $owner --member $member --revision 3 --grant limits=write --confirm-sensitive
python web/manage.py team_access set --owner $owner --member $member --revision 4 --grant limits=read --grant enquiries=none
python web/manage.py team_access suspend --owner $owner --member $member --revision 5
python web/manage.py team_access resume --owner $owner --member $member --revision 6
python web/manage.py team_access history --owner $owner --member $member --page 1
```

Commands use the same membership and audit services. **set** preserves unmentioned settings. The CLI prints the member ID, status and revision. It never prints an invitation code. A shell operator already has privileged database access. Never give a team member server shell access as a substitute for a delegated login.
