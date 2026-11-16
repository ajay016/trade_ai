# Startup diagnosis — November 16, 2026, 08:42 Dhaka

Read-only OS and database check. No trading starts/stops, permission renewals, payment changes, risk changes or ML work.

- Managed-host startup task/process is running. One terminal process corresponds to Ajay Dmo 3. Its account process observation is fresh/RUNNING; approval expires November 19. Process status alone is not next-signal acceptance.
- Owner Exness demo and IC Markets demo now have desired=stopped. Runtime control audit records web/account-card Disable actions by the platformowner session on November 16 at 00:04:05 and 00:04:32 Dhaka respectively. This supersedes the earlier November 15 snapshot showing desired=running. Both also retain expired app execution approvals from November 15 (21:36 and 21:39 Dhaka). Admin accounts are subscription-exempt; these are not payment expirations.
- Customer Exness demo remains desired=running but its trial expired November 15 at 21:39 Dhaka, and its app approval expired at 21:45. Restore customer entitlement first, then explicit permission renewal/resume.
- Ajay Real 1 remains deliberately stopped; leave it stopped unless the owner explicitly activates it.
- Both saved broker presets have renew_while_active=False. A one-time Activate/Renew resolves the current permission deadline but does not enable recurring renewal. Existing active renewal also operates before expiry; this check makes no automatic-recovery guarantee across expired/offline periods.
- Old process errors include Exness read-only recovery timeout and customer approval-required block. These are historical observations, not fresh broker reconnection results.

Normal recovery: owner Accounts → Exness demo / IC Markets demo → Activate trading. Current disabled intent means Resume is hidden correctly. Activation uses connection verification, approval and reconciliation before starting. For Customer Exness demo: Customers → target customer → Grant an extension (days/reason, enough to move the trial end into the future), or Billing & payments → actual paid package/verified payment; then View accounts → Renew permission & resume. Check for Listening for signals and a fresh heartbeat; review the displayed error if recovery fails. Do not mark unreceived money paid.

No broker test or actual recovery performed. This records diagnosis and operator navigation only.

## November 16 — real account activation checked, 08:58:54 Dhaka

Owner activated Ajay Real 1 through the panel. Read-only checks initially found waiting-for-worker/stale broker observation. Its assigned MT5 terminal then appeared without an assistant start/recovery action. At 02:58:47 UTC the observer reported READ_ONLY_READY and failures=0. Final 02:58:54 UTC status: Listening for signals, fresh heartbeat at 02:58:52, active lease, execution_connected=true, process RUNNING, last_error=null, attempts=0/fills=0. Approval enabled through November 20. Confirms current connection/publisher/worker readiness, not future fill acceptance. No assistant orders, account changes, risk changes or ML work.

