## Current November 7 — shared Demo/Real pipeline

The product now supports both registered modes through one execution path, with automatic scoped worker-key rollover. [Current implementation, test results and remaining acceptance](product_shared_execution_20261107.md) supersede older demo-only/missing-rollover descriptions below. Risk settings and ML are unchanged; no real-money trade or regular controller restart was performed.

## Current November 4 — stopped-account closure and same-host recovery

The new `product_account_runtime close_only` request dispatches a separate
close-only worker for an already-authorized owner Close all command. It cannot
start ordinary trading, consume signals or modify SL/TP. Same-host process loss
can recover only after read-only broker proof and OS exclusion. See
[complete commands and limitations](product_emergency_recovery.md).

## Previous November 4 continuation — owner closure and bounded recovery

Local8.6e now connects owner Close all UI/CLI to signed per-effect grants and the
account-native close/cancel executor. It includes manual and bot demo exposure;
history and fresh flat counts are required.8.6f now supports observed gateway-loss
recovery after read-only reconciliation, bounded to three attempts per revision.
Unknown sends, orphan processes, stopped-account emergency dispatch and real
broker acceptance remain. See [closure guide](product_close_all.md),
[recovery guide](product_automatic_recovery.md) and [current checklist](product_remaining_work.md).
No actual trading or supervisor was started/restarted; all risk settings unchanged.

## November 4 final local continuation — tested configuration, recovery and attribution

**Multi-customer trading is not yet fully ready.** Current categorized plan:
[product_remaining_work.md](product_remaining_work.md). Commands/screens:
[product_account_configuration.md](product_account_configuration.md).

Completed local components in this turn:
-8.6c.3b/8.4f: immutable exact-policy manifests, owner stage/review/prepare/approve/
export/revoke screen and CLI; full-manifest supervisor validation; no default risk
policy or actual approval created.
-8.6d.2: read-only reconciliation/resume check, including open allocations and
uncertain outcomes; OS account/terminal locks plus a send-denying MT5 wrapper;
retire orphan record only after evidence passes; leave stopped. Preserve explicit
worker.stop, unknown outcomes and all immutable attempts. No automatic failover claim.
-8.5e bot-provenance portion: customer ledger identity/ticket/position/side/volume
matching; verified bot origin and allocation on reports; unknown is not manual.
Managed root-owned accounts also use their product ledger, not the legacy owner ledger.

Final integrated product suite: **475 passed in259.172s**, isolated PostgreSQL55438
and Chromium. Root account adapter/runtime/recovery suite: **94 passed in37.062s**.
All existing shared-recovery caller modules: **192 passed in131.693s**. Suites
overlap; do not sum. Final configuration/diagnostic focused suite:36passed7.172s.
Reporting92passed9.655s plus the real customer-report filter/isolation browser
journey passed; these are included in the final integrated suite. No real MT5
order or demo start/restart was performed. An initial sandbox temp-directory
failure was rerun with approved test permissions; failing fixture email/route/
identity setup was corrected before the green final runs.

Backup product_20261104T110338_6d4d191f950c491bb4a5958f419a2f22.dump was restored
and verified (71tables,51migrations) before additive migrations0015/0016 were applied
to local product5432. No uncreated migrations; Django checks and CLI help passed.
Post-migration read-only check: native_grants=false,live_signals=false,
0enabled_approvals,0configurations,0process_records,0running_requests.
Owner platformowner MFA: NOT_ENROLLED. SMTP recheck: SMTP_CONNECTION_FAILED,
0emails sent. No .env/.env.example/risk/scheduler changes; ICMarkets and Exness
presets preserved. No ML files edited. No real customer ledger/capture was imported.

Next implementation:8.6e real broker-confirmed Close all;8.6f automatic
order-aware recovery/failover; actual activation and8.6c.3c/8.8c multi-account
acceptance;8.5e real evidence/unknown rows;8.6g measured capacity. Live-server and
payment/email dependencies are in the three-category checklist. Local unit tests
do not complete real trading-day, customer-demo or production acceptance.

# Product account processes and owner requests — November 4, 2026

## Outcome and scope

Local PC **8.6c.3b / 8.4f** now has an explicit account process launcher,
authenticated renewable execution leases, a serial message pump and a separate
Telegram publisher with a durable outbox. **8.6d.2** now has owner start/stop/restart
intent controls and matching CLI commands. These are implemented components,
not completed customer-demo acceptance or automatic host provisioning.

No actual account was activated. No collector, customer execution worker or
legacy demo controller was started/restarted. No risk configuration, saved
approval, root .env, broker preset or ML code was changed.

## What it does

- Account and terminal locks precede MT5 initialization. The account launcher
  never calls broker login or switches accounts. Each account retains private
  ledgers and exact approved settings/feature digests.
- A manifest must include every risk field and feature flag. There is no
  fallback to the owner-demo environment or a new default risk policy.
- Startup/renewal uses authenticated HTTPS and a separate `runtime.lease` scope.
  Expired epochs cannot renew themselves. Policy, terminal, enrollment, current
  observer health and owner approval are checked. Each actual native send still
  needs its own short request-bound grant and deterministic risk checks.
- The worker monitors owned positions even with an empty message queue, including
  the existing TP1 runner protection/conditional-close behavior. It drains queued
  messages without artificial per-message sleep. Original timing rules remain.
- A gateway interruption backs off at most five consecutive attempts. It does
  not clear an engine halt or blindly resend an order. Delivery after a lost
  acknowledgement reuses the durable account journal.
- The publisher saves original timestamps and a stable receipt UUID before
  publishing. Network/restart retries reuse that UUID. Edits, deletion and
  redaction tombstones are supported. Pending text is removed when superseded by
  a deletion/redaction. An outbox is bounded to 1,000 pending events and refuses
  channel-route changes. The durable product receipt store remains PostgreSQL;
  the local JSON outbox is a transport spool, not a second product database.
- Owner web/CLI requests share one permission/validation/audit service. Stop and
  restart expire the old lease. No request clears native evidence or a saved halt.
  Customers cannot use these controls. A request is not a process acknowledgement.

## What it cannot claim yet

The host supervisor now consumes desired-state requests, starts one child per
approved account, observes its process handle and waits for exit before restart.
The supervisor must itself be explicitly configured and started. No actual
supervisor or customer account was activated in this implementation.
Read-only reconciliation/resume-check now exists on Review account configuration
with matching CLI; see product_account_configuration.md. Broker-confirmed Close all
remains unimplemented in the product. Legacy demo recovery remains separate. Real account policy activation, managed-terminal acceptance, a separate
collector login, trusted TLS and scoped credentials are still required before
real multi-account acceptance. No real order outcome is established by these tests.

The supervisor uses a PostgreSQL host lock and existing host capacity/concurrency
limits. It passes credentials through child stdin, not argv or inherited web/DB
secrets. A dedicated credential must have exactly one account and only native
authorization, signal consumption and runtime lease scopes. Old active leases
are never stolen. A stale read-only observation or busy lease is retried before
launch; no process has been started in those retry cases. A child's unknown exit
does not trigger an unlimited restart loop. A lost supervisor cannot adopt or
kill a saved PID; it records ORPHANED until process/broker reconciliation is built
and completed. This remains part of8.6f. Host shutdown revokes owned leases and
does not close broker positions.

An account runtime status saying RUNNING is process evidence only. Consult its
controller report for execution readiness. Gateway failure and stale reports
must not appear as confirmed readiness. An active database lease is also not a
broker connection/fill guarantee. Failed or unknown broker operations remain in
their ledgers. A stopped worker leaves positions and pending orders at the broker.

## Website and owner controls

Open the repository in VS Code; select `web/.venv/Scripts/python.exe` for Django.
From PowerShell:

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py migrate --noinput
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open http://localhost:8000/ and sign in as owner. Controllers → Message delivery
rehearsal → account's Submission recovery records → **Account trading worker**.
The page shows account scope, desired state, lease expiry, request history and
equivalent CLI commands. Ctrl+C stops the website only; repeating runserver starts
it again. Migrations0013/0014 add three product tables and activate no workers.

Read-only status:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID
```

The following record owner intent; a running configured host supervisor processes
that intent. They do not themselves launch a process. Use
only for the specific product account after configuration/activation acceptance:

```powershell
$runtimeRequest = [guid]::NewGuid().ToString()
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime start --owner platformowner --account ACCOUNT_UUID --request-id $runtimeRequest --reason "Start configured account worker"
$runtimeRequest = [guid]::NewGuid().ToString()
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime stop --owner platformowner --account ACCOUNT_UUID --request-id $runtimeRequest --reason "Stop account worker"
$runtimeRequest = [guid]::NewGuid().ToString()
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime restart --owner platformowner --account ACCOUNT_UUID --request-id $runtimeRequest --reason "Restart account worker"
```

`$runtimeRequest` is a unique request identifier, not a credential. Retry an
identical command with the same identifier; use a new identifier for a new action.
`PRODUCT_RUNTIME_NOT_ACTIVATED` is expected while transport flags are disabled.
`ACCOUNT_EXECUTION_APPROVAL_REQUIRED` means no valid explicit approval exists.
Do not enable flags or fabricate approvals to bypass unfinished acceptance.

## Host component commands (not an instruction to start trading now)

Use the root `venv/Scripts/python.exe`. An account-specific private manifest is
required. It contains version1, binding (account UUID, identity fingerprint,
terminal path), full AccountSettings including all AccountFeatures, matching
settings_digest, absolute private workspace, channel/provider mapping, retention
days, aware session expires_at, HTTPS origin, key_id and source_clock. No broker
password or HMAC secret belongs in this file. No actual manifest was generated.

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_account_worker validate --config "PRIVATE_ACCOUNT_MANIFEST.json"
.\venv\Scripts\python.exe -m trading_app.services.p2_account_worker status --config "PRIVATE_ACCOUNT_MANIFEST.json"
```

Validate checks shape/digest only; it does not validate actual approval/connection.
For a later authorized setup, `prepare` connects the specified demo terminal and
creates its private identity/ledger binding without sending orders. `run` may
send approved demo orders. Both need privately injected process environment
variables `PRODUCT_ACCOUNT_IDENTITY_SECRET` (the existing product fingerprint key)
and `PRODUCT_WORKER_HMAC_SECRET` (the account worker's scoped credential). Do not
paste secrets into chat or commands/history. Run uses the same module/options as
above with action `run`; Ctrl+C ends that foreground worker, not broker positions.
Never delete a saved halt or ledger to make run succeed.

The following is the future explicit execution-host command, **not needed to run
the website and not executed in this implementation**. It may launch approved
demo workers; it requires enabled transport, a verified managed account, a fresh
read-only observer, a valid exact-policy approval and an existing private manifest
named `ACCOUNT_UUID.json` for each account. Configurations and credentials are not
generated by this command and no risk policy is inferred:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_supervisor --host HOST_UUID --config-dir "ABSOLUTE_PRIVATE_CONFIG_DIRECTORY"
```

Ctrl+C fences its owned workers and exits the supervisor; it does not liquidate
positions or cancel pending orders. Process observations and freshness appear on
the owner account-worker page and `product_account_runtime status`. An orphaned
record or existing trading halt must not be deleted to make restart work.

The separate collector uses `data/product_platform/telegram_collector/telegram.session`,
not the existing demo session. Its route file maps exact Telegram channel IDs to
product stream IDs; its credential has `signals.publish` and channel assignments,
not account/native permissions. It requires `PRODUCT_PUBLISHER_HMAC_SECRET` in the
process environment and the existing P2 receive-only configuration:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_product_collector validate --routes "PRIVATE_ROUTES.json" --origin "https://WORKER_HOST" --key-id KEY_UUID
```

The corresponding `run` action is for later collector activation only. A separate
authenticated session must already exist. It refuses missing login or a saved
collector stop marker. Ctrl+C disconnects the collector and preserves its pending
outbox. A process crash before a received update is persisted can still leave a
gap; reconnecting must never relabel historical messages as fresh trading entries.

No .env edits are needed to use the website/status page. Existing ICMarkets and
Exness presets remain unchanged. Native authorizations and live routes remain
disabled unless explicitly configured by the owner.

## Test commands

Earlier runtime checkpoint results (superseded by the final continuation summary above):

- Full product suite: **448 passed in312.891s**, using isolated PostgreSQL and
  real Chromium navigation. The earlier437-test run passed before the host
  supervisor was added; it is superseded, not added to this total.
- Final focused suite after Start-versus-Restart, process-observation isolation
  and PostgreSQL supervisor-exclusion hardening: **35 passed in9.631s**.
- Root account adapter/controller/session/transport/runtime/publisher suite:
  **59 passed in33.017s**. These include OPEN → EXTRA → later details → TP1 close/
  move-to-entry → TP2 close, lost acknowledgements and wrong-account cases against
  injected broker boundaries. No real broker order was placed.
- Browser control-page tests exercise navigation, form results, denied customer
  access and390/768/1440px layouts. PostgreSQL concurrency tests use separate
  connections to prove only one host supervisor can own its advisory lock.
- Product backup:68tables/49migrations restored and verified before0013/0014.
  Post-migration checks: native/live flagsFalse;0 enabled approvals,0 runtime
  requests,0 process records,0 live routes. Django checks and migration consistency
  passed. The website schema is ready; actual customer trading is not activated.

The suites overlap. Process fault tests use fake child handles; they are not an
MT5 capacity measurement or evidence of deployed Windows-service recovery.
No time-based trading acceptance day is earned by these tests.

```powershell
Push-Location tests
..\venv\Scripts\python.exe -m unittest test_p2_account_adapter test_p2_account_controller test_p2_account_session test_p2_account_authorization_client test_p2_account_messages test_p2_account_runtime test_p2_account_publisher
Pop-Location
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

Push-Location enters the tests folder; Pop-Location returns. The first selection
uses temporary account ledgers and injected MT5/Telegram boundaries. Product
tests use disposable PostgreSQL55438 and Chromium, never product5432 or real
broker orders. Success is `OK`; don't add overlapping suite counts.

Initial new tests exposed an unclear route-change error, Django lazy-user
handling and missing browser feedback; all were corrected before the final run.
Lifecycle review also separated Start on an active worker from Restart, and
isolated a single process-observation failure from other account workers.
The sandbox initially denied temporary-file and local-database access; tests were
then run with the required local test permissions. The isolated test cluster was
started; no trading process was restarted.

## Remaining work

**Local PC:** finish8.6c.3b/8.4f policy activation/configuration workflow;
finish8.6d.2 reconciliation/resume (start/stop/restart requests, host process
coordination and observation are now implemented but not real-broker accepted);
8.6e broker-confirmed close-all;8.6f order-aware crash/failover recovery;
8.5e reporting attribution;8.6c.3c/8.8c real multi-account demo acceptance;
8.6g measured MT5 capacity. Owner MFA and fresh prepared-terminal login acceptance
are external checks, not reasons to skip independent implementation.

**Live server:**8.7c–f and8.8d–e hosting, Windows service identity, TLS, startup,
alerts, backup/recovery and deployed capacity/failover tests.

**Payment + email:**8.4d/g Whop and crypto after domain/hosting/merchant setup;
8.3g final commercial terms;8.1/8.7 successful email delivery remains unverified.
MetaApi/native Android deferred. ML remains exclusively in the other chat.

## Files added and changed

| File | Purpose |
|---|---|
| `src/trading_app/p2/demo/account_runtime.py` | Serial receive/monitor loop and authenticated lease renewal |
| `src/trading_app/p2/demo/account_launcher.py` | Strict account manifest, exclusive session and explicit MT5 binding |
| `src/trading_app/p2/demo/account_publisher.py` | Durable independent Telegram publication outbox |
| `src/trading_app/services/p2_account_worker.py` | Account validate/prepare/run/status command; private stdin credentials |
| `src/trading_app/services/p2_product_collector.py` | Separate product collector CLI/session; never legacy demo session |
| `web/operations/runtime_lease.py` | Server checks before issuing/renewing an account epoch |
| `web/operations/runtime_controls.py` | Shared owner web/CLI lifecycle requests, lease revocation and status |
| `web/operations/account_supervisor.py` | Host exclusion, bounded account child processes, isolated configuration and credentials |
| `web/operations/management/commands/product_account_runtime.py` | Matching owner status/start/stop/restart commands |
| `web/operations/management/commands/product_account_supervisor.py` | Explicit foreground execution-host supervisor command |
| `web/operations/models.py`, migrations0013/0014 | Desired state, audit requests and actual process observations |
| `web/worker_gateway/api.py`, `security.py` | TLS/HMAC runtime-lease endpoint and dedicated scope |
| `web/portal/views.py`, `urls.py`, `templates/portal/account_runtime.html` | Owner worker-control screen, process evidence and matching commands |
| `web/operations/native_authorization.py` | Fresh desired-state check before each native grant |
| `web/operations/live_signals.py`, `account_messages.py` | Redaction tombstone transport/translation |
| Root runtime/publisher and product runtime/lease/supervisor/browser test files | Simulated failures, isolation, process fencing and real Chromium navigation |


### Separate product Telegram login

An explicit login-only command now exists; it uses only the private product session,
hidden local prompts and the collector lock. It disconnects on success/failure and
does not start collection or trading:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_product_collector login
```

Enter your phone number, the Telegram login code and your Telegram two-step
password if requested, in that terminal only. Success is
PRODUCT_COLLECTOR_LOGIN_READY_NOT_STARTED. The Message inbox screen shows these
steps. This interactive login has NOT been performed by the agent; no Telegram
code was requested. Eight mocked collector/login/outbox tests passed. Actual
login is the remaining operator input; do not copy the old controller session.
