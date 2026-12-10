# Read-only startup check - November 15, 2026, about 22:48 Dhaka

User observed one terminal after restart. No starts/stops/restarts, broker API calls, grants, settings or ML changes were made.

- One OS MT5 process: account Ajay Dmo 3. Its account worker is RUNNING with a fresh 16:48:22 UTC heartbeat and no last error.
- Exness demo, IC Markets demo and Customer Exness demo retain desired=running but have no running MT5 process. Their enabled account execution approvals expired respectively at 21:36:34, 21:39:16 and 21:45:56 Dhaka on November 15.
- Exness demo additionally retains an older read-only-recovery timeout; its last runtime state was FAILED / PRODUCT_GRANT_UNAVAILABLE. IC Markets' last runtime is STOPPED. Customer Exness retains an approval-required recovery block / PRODUCT_GRANT_UNAVAILABLE.
- Ajay Real 1 is desired=stopped from the account-card Disable action on November 13; no terminal start is expected for it.
- Managed-host scheduled task and host process are running; its LastTaskResult was nonzero while already running (not taken alone as a crash diagnosis). Product billing and reporting tasks returned 0.
- Supervisor source explicitly rejects expired account approvals before launching/recovering a worker. This accounts for the present three startup blocks; the older Exness timeout is additional unresolved evidence, not a fresh broker test.

Conclusion: not all activated demo accounts recovered. Next repair/operation under existing 8.6e-f should verify automatic account-approval renewal and reconcile the three affected demos, preserving positions, risk and the disabled real-account intent. Read-only check did not execute that recovery. Running process status is not proof of next-signal broker acceptance.
