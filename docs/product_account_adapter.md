# Account-specific broker adapter and authorization — November 3, 2026

**Later continuation:** [product_account_controller.md](product_account_controller.md) connects the controller and adds exclusive sessions; the live feed/launcher and real acceptance still remain. The statements below describe the earlier adapter checkpoint.

**Local implementation checkpoint, not multi-customer trading activation.**
This work belongs to Local PC **8.6c.3b** and the send-authorization portion of
**8.4f**. Neither subphase's end-to-end broker acceptance is complete.

## What was built

- `src/trading_app/p2/demo/account_adapter.py`: Exness/ICMarkets account settings,
  exact terminal/account verification, private UUID-scoped native and engine
  ledgers, persistent identity/policy binding, and short request-bound grants.
  Existing NativeBroker entry, pending, close and SL/TP mechanisms are reused.
- Product accounts use their verified initial balance; the old owner-demo $100
  bootstrap remains in the legacy adapter. This does not alter lot sizes,
  maximum risk, equity sizing, SL rules or any saved owner settings.
- A per-adapter operation lock prevents overlapping threads from replacing or
  clearing each other's permit. Unknown sends remain durable and cannot be
  replayed merely because a worker restarts. Ledgers cannot adopt owner-demo scope.
- `web/operations/entry_access.py`: shared account/host/lease checks, with billing
  and the entry-stop latch applied to entries. Expired subscriptions do not by
  themselves prevent protecting or closing existing owned trades. Native ticket
  ownership, approval and risk checks are still mandatory.
- `web/operations/native_authorization.py`: internal grant service checks an
  explicit enabled approval, exact account/terminal/policy/credential version,
  owner authority, fresh prerequisites and worker lease. A grant expires within
  three seconds or earlier when the lease/approval expires. Grant/denial events
  retain hashes and codes, not credentials or raw channel messages.
- Additive migration `0010_account_send_authorization` stores approval bindings
  and grant events. No real approvals are seeded. There is no activation UI/CLI
  endpoint that starts orders in this checkpoint. A separately disabled private
  HMAC/TLS grant endpoint now exists; see below.
- Owner submission-recovery screen now shows authorization status/history.
  Secure account connection screens distinguish entry from management checks.
  Both diagnostics have equivalent read-only server commands.

## What it cannot do yet

The product message inbox still records rehearsal delivery/interpretation. It is
not connected to live Telegram arrival timestamps, the native adapter or a
running per-account worker. Authenticated grant transport is now implemented and
tested separately, but not enabled or connected to customer execution. The adapter
is exercised through an
injected MT5 module in tests; no installed MT5 was initialized or sent orders.
The private grant endpoint binds worker identity from HMAC credentials and account
scope from the signed URL. It rejects caller-selected worker IDs/clocks, stale
leases and ambiguous JSON. It cannot create an approval or broker order.

The new `GrantClient` uses certificate-verified HTTPS, request signatures, bounded
responses and no redirects or automatic retry. Both gateway flags remain disabled
unless explicitly configured. Only web/.env.example gains WEB_NATIVE_GRANTS_ENABLED=0;
no actual environment setting or credential was changed.

Remaining integration must preserve exact message-to-fill links, unchanged policy
snapshots, management approval, final send-time checks, durable order outcomes and
account fencing. Rehearsal intents cannot be promoted into broker fills. A
three-second grant alone is not proof of distributed host failover safety.

## Run locally

Open the repository in VS Code. For the website select
`web/.venv/Scripts/python.exe`; the broker-adapter tests use
`venv/Scripts/python.exe`. Explicit paths below avoid activation and PYTHONPATH.

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py migrate --noinput
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open http://localhost:8000/ and sign in. **Controllers → Message delivery rehearsal
→ account Submission recovery records** shows native authorization evidence.
**Accounts → account → Secure demo connection** shows separate entry/management
checks. Ctrl+C stops the website; repeat runserver to restart only the website.

Copy the account UUID from the account page URL. Replace `ACCOUNT_UUID` below;
`platformowner` is the existing owner username. These commands cannot send orders:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_dispatch_access --user platformowner --account ACCOUNT_UUID --operation entry
.\web\.venv\Scripts\python.exe web/manage.py product_dispatch_access --user platformowner --account ACCOUNT_UUID --operation management
.\web\.venv\Scripts\python.exe web/manage.py product_native_authorization status --owner platformowner --account ACCOUNT_UUID
```

`orders_enabled:false`, `NOT_CONNECTED`, no recorded approval and
`EXECUTION_LEASE_REQUIRED` are expected while the native worker is not wired.
Do not invent a lease UUID/epoch to remove that diagnostic. An enabled database
record by itself is not readiness and cannot start a worker.

Existing owner-demo start/status/stop/recovery commands remain in
[p2_project_start_commands.md](p2_project_start_commands.md). They manage the
separate existing Telegram controller, not product customer workers. No such
command was run during this implementation. No `.env` changes are required;
both ICMarkets and commented Exness presets remain unchanged.

## Test locally

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_adapter.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_authorization_client.py
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py status --bin "E:\Software\PostgreSQL18\bin"
# Only if the isolated test cluster is stopped:
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_native_authorization operations.test_entry_access worker_gateway
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

Expected: unittest/Django `OK`. Tests use synthetic accounts and injected broker
effects. Product tests use disposable PostgreSQL on55438, not product5432.
Browser tests navigate Django using Chromium at390/768/1440px. Connection timeout
means the isolated database is unavailable; it does not indicate a trading halt.
`PRODUCT_WORKSPACE_BINDING_CHANGED` means a different account/policy/terminal tried
to reuse a private ledger. Preserve it and investigate; do not delete the ledger.
An unknown native acknowledgement requires reconciliation, never blind retry.

Results: **409 full product tests passed** in248.287s; final46 focused
prerequisite/authorization/gateway/browser tests passed25.691s. **180 trading
regression tests passed** in102.082s; final15 adapter tests passed4.603s and four
grant-client tests passed0.010s. These suites overlap; do not add the counts.
The regression run exposed one obsolete edit-rejection test, corrected to test
invalid edit chronology while retaining existing valid fresh-edit behavior.
No runtime edit policy was changed. Native gateway failures persist sanitized
reason codes so the owner can distinguish approval, lease and entitlement issues.

Operator actions: isolated PostgreSQL55438 started after shutdown;61-table
product backup restored successfully into a disposable DB; migration0010 applied
to product5432. System/schema checks passed. Actual authorization table counts
remain0 approvals/0 grant events; NATIVE_GRANTS_ENABLED remainsFalse. No real
broker orders, controller changes, risk changes, SMTP sends or ML work occurred.

To reproduce the180-test trading regression selection from the repository root:

```powershell
Push-Location tests
..\venv\Scripts\python.exe -m unittest test_p2_account_adapter test_p2_native_broker test_p2_demo test_p2_management_execution test_p2_pending_native test_p2_native_groups test_p2_controller_stream test_p2_entry_linking
Pop-Location
```

Push-Location enters the test folder so unittest can resolve the test modules;
Pop-Location returns to the repository folder. All broker effects are injected.

## Completed and remaining by category

### Local PC

Completed locally:8.1/8.2 Django/User/PostgreSQL/template foundation;8.3 billing
rules;8.4e.1 preparation;8.4e.2 enrollment code;8.5 reporting and8.5d fleet
collection;8.6c.1 placement;8.6c.2 read-only isolated workers;8.6c.3a message
inbox;8.6d.1 observer controls. Earlier acceptance caveats still apply.

This checkpoint completes the native adapter and internal authorization component
tests within8.6c.3b/8.4f, not the whole subphases.

Still needs implementation:8.6c.3b/8.4f wiring the implemented authenticated grant transport into the account worker,
explicit policy activation, durable live message-to-order coordination and
fill/management binding;8.6d.2 actual trading lifecycle screen/CLI controls;
8.6e broker-confirmed close-all;8.6f order-aware worker/host recovery.
8.5e also needs customer-worker attribution and evidence for historically unknown
deals; do not invent links for the12 previously unresolved rows.
Then8.6c.3c/8.8c require real multi-account demo acceptance, and8.6g needs measured
MT5 capacity in addition to the existing synthetic scheduling tests. These coding
items are not waiting for another implementation request.

External local acceptance: owner phone MFA enrollment and login verification of
newly prepared managed terminals. Existing observers passing is separate evidence.
Telegram trading-day audit remains a separate operational acceptance record.

### Live server

8.7c–f: hosting, restricted Windows service identity, remote authentication/TLS,
startup/logoff/reboot, secrets, alerts, off-site backup and recovery acceptance.
8.6g/8.8d–e: actual host capacity and deployed end-to-end/failover acceptance.
Requires the chosen server/domain; local synthetic tests do not certify300 MT5s.

### Payment + email

8.3g: finalize remaining commercial/refund/proration terms.
8.4d/g: Whop and crypto production setup/real payment acceptance wait for domain,
hosting and merchant setup.8.1/8.7 email: Gmail configuration exists, but the last
SMTP authentication probe disconnected; actual mail delivery remains unverified.
No new SMTP attempt or email was sent in this checkpoint.

MetaApi and native Android are deferred. ML remains separate and untouched.
