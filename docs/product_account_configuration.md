## Current November 7 — shared Demo/Real pipeline

The product now supports both registered modes through one execution path, with automatic scoped worker-key rollover. [Current implementation, test results and remaining acceptance](product_shared_execution_20261107.md) supersede older demo-only/missing-rollover descriptions below. Risk settings and ML are unchanged; no real-money trade or regular controller restart was performed.

November5 update: owner MFA and both broker enrollments are verified. Both actual
account manifests passed ACCOUNT_PREPARED_NO_ORDERS; activation remains unfinished.
The configuration screen now has **Create or reuse account credential**. Equivalent:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_credential create --owner platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_credential list --owner platformowner --account ACCOUNT_UUID
```

The secret stays encrypted on the server and is never printed. A missing
WEB_WORKER_ENCRYPTION_KEY must be initialized before creating the first credential;
never replace a key protecting existing credentials. Each account credential has
only native.authorize, signals.consume and runtime.lease. Creation does not grant
an execution approval or start a worker. Manifests now include the explicit boolean
`features.multiple_linked_children`; it never removes max_active_groups. Existing
registered IC Markets identity spelling is preserved with its native profile.
Older checkpoints below describe their state when written; consult
product_remaining_work.md for current status.

# Account configuration and read-only recovery — November 4, 2026

## What changed

Local PC **8.6c.3b / 8.4f** now includes an owner configuration workflow:
stage an immutable manifest, inspect its exact policy, check the assigned terminal
without orders, approve the reviewed fingerprint, export, and revoke. Each action
has a matching CLI and durable PostgreSQL history. No missing risk setting or
feature flag receives a default. Broker enrollment alone never activates trading.

Local PC **8.6d.2** now includes a read-only reconciliation / resume check. It
checks the account's private native and engine ledgers against broker evidence,
preserves open positions, refuses uncertain orders, and leaves trading stopped.
Account/terminal OS locks exclude another product writer. The MT5 module wrapper
refuses order_send and order_check throughout preparation/recovery. Only proven
recovery can retire an orphaned process record; a saved PID is not proof.

These are implemented local components, not actual multi-customer demo acceptance.
No real account configuration, approval, risk policy or trading restart was applied
in this task. ML and existing owner demo settings remain untouched.

## Website

Open the repository in VS Code. Use web/.venv/Scripts/python.exe for Django.
Run from the repository root:

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py migrate --noinput
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open http://localhost:8000/. Sign in as owner, then Controllers → Message delivery
rehearsal → account evidence → Account trading worker → Review account configuration.
The direct URL is /controllers/accounts/ACCOUNT_UUID/configuration/.
The page works at phone/tablet/desktop widths. Customers cannot access these controls.
Ctrl+C stops the website only. Repeat runserver to start it again.

## Configuration prerequisites

The managed account must have verified demo enrollment, an assigned enabled
terminal slot, a dedicated active worker credential, and a complete explicit
account manifest. It must be stopped with no active lease. Approval additionally
requires fresh observer/host health. No process is automatically stopped to make
a check pass. Existing risk settings must be copied exactly from the intended
reviewed account policy; this workflow does not invent or migrate them.

The manifest contains version 1, binding (account UUID, identity_fingerprint,
terminal_path), the complete AccountSettings including every AccountFeatures
field, settings_digest, workspace, providers, retention_days, expires_at, origin,
key_id and source_clock. The root worker's validate action checks the actual
schema. No password, broker login or HMAC secret belongs in the manifest.
The workspace must be this installation's absolute
`data/product_platform/account_runtime/workspaces` path. Exports go to
`data/product_platform/account_runtime/configs/ACCOUNT_UUID.json`.
Expiry must be timezone-aware and no later than the credential expiry.

The account credential must have exactly one account, no channel assignments,
and exactly native.authorize, signals.consume and runtime.lease scopes. Use the
existing worker_key provisioning CLI privately; never paste its secret into chat,
URLs, manifests or process arguments. The supervisor and read-only checks decrypt
it internally and pass it through child stdin. The gateway must use trusted HTTPS.
These prerequisites are not automatically enabled by the website.

## Exact equivalent commands

Replace ACCOUNT_UUID with the product account UUID (shown in its URL), CONFIG_UUID
with the staged configuration ID, and REVIEWED_DIGEST with the fingerprint after
reviewing the settings. OWNER below is the existing platformowner login.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration list --owner platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration stage --owner platformowner --account ACCOUNT_UUID --file "PRIVATE_ACCOUNT_MANIFEST.json"
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration prepare --owner platformowner --account ACCOUNT_UUID --configuration CONFIG_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration approve --owner platformowner --account ACCOUNT_UUID --configuration CONFIG_UUID --reviewed-digest REVIEWED_DIGEST
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration export --owner platformowner --account ACCOUNT_UUID --configuration CONFIG_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration reconcile --owner platformowner --account ACCOUNT_UUID --configuration CONFIG_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_configuration revoke --owner platformowner --account ACCOUNT_UUID --configuration CONFIG_UUID
```

Prepare success: ACCOUNT_PREPARED_NO_ORDERS. The check is valid for approval for
five minutes. Approve success: APPROVED_START_SEPARATELY. Export writes exactly
the approved manifest; the supervisor rejects a changed full fingerprint.
Reconcile success: ACCOUNT_RECONCILED_START_SEPARATELY, with broker position/order
counts. It neither starts the worker nor resends missing allocations. An explicit
worker.stop file remains preserved. Revocation disables future grants for that
configuration; it does not close trades.

Failures:
- ACCOUNT_MUST_BE_STOPPED: a running request, lease or observed process prevents
  configuration work. Reconciliation permits stale process records only after
  the desired state is stopped and the lease has expired; OS locks must also pass.
- ACCOUNT_PREPARATION_BUSY: another bounded check owns this account. Wait for its
  result. Start/restart is rejected during that check.
- ACCOUNT_CONFIG_BINDING_INVALID: account, broker/server, terminal, workspace,
  credential scope or expiry is inconsistent. Correct the reviewed manifest.
- CONFIGURATION_CHANGED / ACCOUNT_MANIFEST_REVIEW_REQUIRED: the full fingerprint
  changed or was never reviewed. Do not fabricate an approval hash.
- FRESH_PREPARATION_REQUIRED: run another read-only check before approval.
- ACCOUNT_READ_ONLY_CHECK_TIMEOUT: the bounded subprocess did not finish. No
  orders are allowed by that subprocess. Inspect the terminal/host and retry.
- P2_* recovery codes: broker/ledger evidence remains unresolved. The saved halt
  remains; inspect the specific code. Never delete the ledger to force a start.

## Starting and stopping account workers later

The website and the account worker are separate processes. The owner runtime
buttons and commands in [product_account_runtime.md](product_account_runtime.md)
record desired state; a configured host supervisor processes them. Approval alone
does not start anything. Start/restart never implies a passed reconciliation.
After recovery, a separate explicit Start request is needed. Stop ends worker
activity, not open positions. Actual Close all integration remains 8.6e.

The existing single-owner demo run instructions remain in
[p2_project_start_commands.md](p2_project_start_commands.md). They do not activate
these product customer workers. Do not run demo start commands merely to test
this configuration screen.

## Tests and limits

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_configuration operations.test_account_supervisor operations.test_runtime_controls portal.test_browser.TemplateBrowserTests.test_account_configuration_navigation_upload_errors_and_scope
Push-Location tests
..\venv\Scripts\python.exe -m unittest test_p2_account_runtime test_p2_broker_recovery test_p2_open_recovery test_p2_recovery_inspection
Pop-Location
```

Django tests use disposable PostgreSQL port55438; the product uses5432. Broker
boundaries and child processes are fixtures, not real orders. Real Chromium tests
exercise forms, permission denial and responsive navigation. The root suite checks
open/flat/unknown exposure recovery, preserved stop markers and refusal of accidental
native sends. The legacy recovery entry point keeps its existing consent check.

Migration0015 adds two audit/configuration tables and a full-manifest fingerprint
on approvals. Migration0016 adds recovery result storage. Neither enables trading.
Old approvals without a full-manifest review will not launch through the supervisor.

Remaining local work: 8.6e broker-confirmed Close all; 8.6f bounded order-aware
restart/failover automation; 8.5e bot/manual deal attribution; 8.6c.3c/8.8c real
multi-account acceptance; 8.6g measured MT5 capacity. Credential/TLS/collector-session
and exact account policy setup are prerequisites for actual activation. General
risk-policy migration of an existing bound workspace is not part of this change.

## Customer deal provenance — 8.5e continuation

Product account report collection now checks that account UUID's own binding and
native ledger. It no longer selects the legacy owner ledger just because an
account belongs to the owner. Stored deal values remain append-only. A bot
provenance sidecar requires matching capture identity, product scope, derived
ledger key, settings digest, ticket, position, allocation, side, symbol and volume.
Unmatched/unverified deals remain unknown, not manual. Reports and CSV filters
use the verified bot link and preserve customer isolation.

From the existing Controllers → Report collection screen, collecting an assigned
account now attempts this attribution after successful accounting import. Missing
provenance does not discard the broker report or its collection cursor.
Standalone equivalent after importing a saved capture:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_report_attribute --product-account --owner platformowner --account ACCOUNT_UUID --file "PRIVATE_BROKER_CAPTURE.json"
```

This command reads the fixed account workspace. It does not connect MT5, send an
order, or change the controller. Without --product-account the existing command
retains its restricted legacy-owner behavior. View Trades & reports (/trades/)
and select Bot / Unknown. Real customer attribution acceptance is still pending.

## Final verification and actual state

- **475 product tests passed in259.172s**, with PostgreSQL55438 and Chromium.
- **94 account/runtime/recovery tests passed in37.062s**.
- **192 existing shared-recovery regression tests passed in131.693s**.
- Suites overlap; these are not additive and no real orders were sent.
- Additive migrations0015/0016 applied to product5432 after a71-table/51-migration
  backup restore check passed. Migration consistency and Django checks passed.
- No product configuration, active approval, process record or running request
  exists. Native/live flags remain false. No risk or environment settings changed.
- platformowner MFA is NOT_ENROLLED. SMTP check is SMTP_CONNECTION_FAILED and
  sent zero emails. Actual customer activation and external acceptance remain.

The complete completed/remaining categories are in
[product_remaining_work.md](product_remaining_work.md).


## Local HTTPS transport checkpoint

8.6c.3b transport setup now supports an explicitly configured private CA. Account
workers still require certificate and hostname validation; there is no insecure
fallback and no machine-wide trust installation. The local gateway binds only
127.0.0.1:8443, ignores proxy headers and leaves all execution switches unchanged.
The leaf private key is encrypted with the existing product encryption key. The
CA signing key is not retained. Certificates expire after 30 days; renewal is
currently a stopped-service operator task, not automatic rotation.

Owner Hosting now shows certificate configuration and a create button, with
matching product_gateway_tls init/status/serve commands. A configured certificate
is not a running gateway. Actual local handshake tests rejected an untrusted
certificate and accepted the explicit CA, then returned GATEWAY_DISABLED as
expected. The temporary gateway test process was stopped afterward; no account
worker or legacy demo controller was started, stopped or restarted.

Fresh setup inventory: both existing demo accounts have 4/7 recorded steps:
terminal assignment, verified connection, dedicated credential and staged config.
Subscription, execution approval and message route are not yet configured.
The separate product Telegram session still requires its own interactive login;
the existing demo session is not copied or taken over. These remain actual local
activation/acceptance work. Risk fields and ML are unchanged.
