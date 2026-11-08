# Phase 8.6f — independent Windows host and automatic account recovery

## Problem and implementation

The execution host could inherit the development web server's process lifetime. Closing that web process could also terminate its gateway, publisher and account workers. The old recovery task launched a short checker rather than owning the long-running host. Cold recovery also required a fresh broker observation before restoring the terminal that would provide that observation.

Windows Task Scheduler now directly owns the hidden long-running host. It has no execution time limit, ignores overlapping starts, and checks already-activated account intent on its minute/logon triggers. Activation commits that intent before asking Windows to start the host. There is no fallback that silently attaches the host to the web process.

After an unexpected worker/host exit, each account waits for its old lease to expire. Recovery validates its approved configuration, credentials, terminal identity and binding; restores its own managed terminal when absent; obtains a read-only broker/ledger reconciliation; and requires a fresh independent broker observation before starting a replacement worker. An observer already reading is allowed to finish without stealing its lease. Recovery does not replay orders or erase ledgers.

Cold restoration uses the approved account's protected temporary login configuration and an empty chart profile. The probe sends no orders. Previously approved trading permissions are restored; arbitrary EAs from a desktop profile are not enabled. Demo and Real use the same code; this acceptance used Demo only.

A separate host heartbeat continues during bounded broker connection work. Retry attempts remain bounded during a crash loop, but reset after five minutes of continuously observed healthy execution with the correct account/epoch, a fresh heartbeat and an active lease. Historical successful recoveries therefore do not permanently exhaust the retry budget.

An additional startup gap appeared during a planned deployment: owner Exness exited before producing its first heartbeat. The old launcher discarded its error output, so the exact original error cannot be established retrospectively. The supervisor now extracts only a bounded safe code from its own child's temporary output and then deletes that buffer. A startup gateway failure or an interrupted child without a final report enters bounded read-only recovery; unknown broker effects still block restart. A heartbeat published during the health check is compared against the read-completion time to avoid delaying healthy-budget reset.

Risk policies, lot defaults/overrides, subscription rules and ML are unchanged. No new `.env` variables are needed; both broker examples remain intact.

## Actual demo acceptance

Three existing, activated accounts participated: owner's Exness, owner's IC Markets, and the test customer's Exness. All were flat before fault injection. Private timestamped evidence is under `data/product_platform/acceptance/recovery_20261108/`; it is not committed.

| Fault | Observed result |
|---|---|
| Terminate old host and its worker process tree | Windows started the replacement host; all three accounts returned to listening without manual activation. Observed within 86 seconds. |
| Terminate the product web server | All three worker PIDs stayed unchanged and heartbeats advanced. The dashboard was restarted separately; trading did not depend on it. |
| Terminate scheduled host/workers and close all three exact managed MT5 terminals | All three terminals reopened and authenticated from protected saved credentials. Each account reconciled and returned to listening without manual login. Observed within 153 seconds. |
| Terminate only IC Markets worker | Replacement worker returned to listening; both Exness worker PIDs stayed unchanged with fresh heartbeats. Observed within 89 seconds. |
| Repeat host-tree termination on final build | All three accounts recovered again without manual activation. Observed within 70 seconds. |
| Terminate owner Exness worker on final build | Replaced automatically within 55 seconds; IC Markets/customer Exness retained their worker PIDs and fresh heartbeats. |
| Terminate IC Markets and customer Exness workers together on final build | Both replaced automatically within 100 seconds; owner Exness retained its worker PID and remained listening. |
| Sustained healthy execution after the final failures | All three retry counters reset automatically to zero; no direct counter/database adjustment was used. |

**Final verification at 17:48:35 UTC on November 8: all three accounts Listening for signals, three fresh leases, publisher active, unchanged policy hashes and lot settings, zero order attempts/fills, zero open positions and zero pending orders.** The actual-evidence assertion script returned `RECOVERY_ACCEPTANCE_PASSED`. Accounts remain activated and the dashboard is available at `http://127.0.0.1:8000/`.

The final build was tested again after two planned code-deployment maintenance cycles. Those planned Disable/Activate operations are not counted as automatic recovery successes. Intentional Disable stopped all workers and the idle host, and the scheduler did not reactivate disabled accounts.

Final focused regression suite: **95 product/browser tests passed** (47.041 seconds), **12 native startup/mode tests passed**, and **6 hidden-task tests passed**. Django checks and migration-drift checks passed. PowerShell parsing and Python compilation passed. Earlier intermediate runs overlap these counts and are not added again.

## Use from the panel

Open **http://127.0.0.1:8000/accounts/** and sign in with email/password/MFA. The three accounts are already activated. Their cards should show **Listening for signals** after recovery completes. **Disable automation** remains an intentional stop and is not undone by automatic recovery. The owner Operations screens show process state, recovery events and diagnostic codes. Do not run the old single-account demo controller alongside these workers.

If the web server is unavailable, the dashboard cannot display updates, but the independently scheduled execution host continues. Restoring the dashboard does not require restarting trading.

The recovery task requires the configured Windows user session, PostgreSQL and broker/network access. This is verified local process recovery, not proof of unattended Windows reboot/logoff recovery. Wrong credentials, revoked approvals, changed account identity, unresolved order effects and exhausted rapid-crash retries remain visible blockers rather than blind resends.

Recovery times above are observed upper bounds from this run, not a latency guarantee. An outage can still miss a signal's eligibility window; recovery does not replay expired signals.

## Operator commands and regression tests

From the project folder (the panel remains the normal control interface):

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000 --noreload
```

The command above starts only the development website. In another terminal, this read-only query shows the Windows task state and confirms its unlimited lifetime:

```powershell
Get-ScheduledTask -TaskName 'SignalDesk-ManagedHost-*' | Select-Object TaskName,State,@{Name='ExecutionTimeLimit';Expression={$_.Settings.ExecutionTimeLimit}}
```

Expected while accounts are active: `Running`, limit `PT0S`. A task state alone is not broker readiness; check the account cards and current worker heartbeats too.

To reinstall the recovery task for a registered host, use its UUID shown in Operations (replace `HOST_UUID`):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_managed_host --host HOST_UUID --owner platformowner --recovery-task Install
.\web\.venv\Scripts\python.exe web/manage.py product_managed_host --host HOST_UUID --owner platformowner --recovery-task Status
```

The first command changes scheduling; the second only reports it. No reinstall is needed on this PC now. Do not disable the recovery task as a substitute for disabling accounts from the panel.

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_terminal*.py
.\web\.venv\Scripts\python.exe -m unittest discover -s web/scripts -p test_product_task_hidden.py
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_account_auto_recovery operations.test_managed_host_recovery operations.test_account_configuration operations.test_fleet operations.test_activity_clock portal.test_browser.TemplateBrowserTests.test_real_account_activation_uses_same_customer_controls_without_orders portal.test_browser.TemplateBrowserTests.test_account_runtime_requests_and_commands
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py makemigrations --check --dry-run
```

The native and scheduler tests use mocks; the product/browser suite uses disposable PostgreSQL, not operational customer records. They cover account/epoch binding, cold recovery with synthetic open exposure, active lease protection, unknown-close rejection, stop-during-recovery, bounded retries, healthy-budget reset and panel controls.

## Remaining by category

| Category | Phase | Status / remaining evidence |
|---|---|---|
| Local PC | 8.6f | This task fixes independent host lifetime and account/terminal process recovery. Actual reconnect with open positions and uncertain broker acknowledgements remains separate market-open evidence; unit tests do not substitute for it. |
| Local PC | 8.6c.3c / 8.8c | Fresh-market consecutive/overlapping Telegram sequences and correct per-account fills, closes and SL/TP updates on the newly registered accounts. |
| Local PC | 8.5e / 8.6g / 2.1–2.2 | Remaining historical attribution, sustained loaded capacity measurement and trading-day/message acceptance. |
| Live server | 8.7–8.8 | Windows deployment/session lifecycle, reboot/logoff recovery, monitoring and production acceptance. |
| Payment + email | 8.3–8.4 / 8.7 | Whop/crypto production settlement and domain/email delivery acceptance. |

The next local acceptance is market-open account sequence/recovery testing. No real-money trades were authorized or sent by this recovery test.
