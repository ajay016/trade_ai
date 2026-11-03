# Prepare separate customer terminals — Phase 8.4e.1

Open the repository folder in VS Code and select `web/.venv/Scripts/python.exe`.
This is a local Windows-node file preparation service, not a trading controller.
It does not launch MT5, log in, copy saved account credentials, or send orders.

## Owner screen

Start the website, sign in as your owner and open **Controllers → Prepare account
terminals**, or http://localhost:8000/controllers/provisioning/.

1. Approve `terminal64.exe` from a trusted broker installation for an existing
   read-only host. Only that executable is copied, never its directory/profile.
2. Choose an unassigned demo account and matching broker template, then **Prepare
   terminal files**. Or use **Prepare next queued account** for automatic selection.
3. Check **Preparation status**. `PREPARED_AWAITING_VERIFIED_LOGIN` means files
   are ready, but the slot is disabled. It does **not** mean connected or trading.
4. Each button has its equivalent server command. Refresh/status are read-only.

The current implementation requires an owner-approved executable snapshot per
broker/host. Its SHA-256 detects changed bytes; it does not certify publisher
authenticity. Do not import untrusted downloads. No upload or password field exists.

## Website and schema commands

Run from the repository root in PowerShell; no activation or npm command needed:

```powershell
cd "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver
```

Open http://localhost:8000/. Ctrl+C in that website terminal stops only Django;
repeat `runserver` to restart it. Do not run another server if port8000 is occupied.

## Template and preparation commands

These examples use the owner's existing host and actual broker installation
paths. Import is idempotent for the same bytes and broker; a changed executable
requires a separately reviewed version upgrade rather than silently replacing it.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_provision template --owner platformowner --host local-pc --broker Exness --terminal-path "E:\Software\MetaTrader5 Apps\exness_demo_1\terminal64.exe"
.\web\.venv\Scripts\python.exe web/manage.py product_provision template --owner platformowner --host local-pc --broker "IC Markets" --terminal-path "E:\Software\MetaTrader5 Apps\icmarket__demo_1\terminal64.exe"
.\web\.venv\Scripts\python.exe web/manage.py product_provision status --owner platformowner
```

Template import returns `TEMPLATE_PINNED` and its UUID. For a **new, unassigned**
registered demo account, replace `ACCOUNT_UUID` and `TEMPLATE_UUID` below with
the IDs shown in the owner screens/command output:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_provision prepare --owner platformowner --account ACCOUNT_UUID --template TEMPLATE_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_provision tick --owner platformowner --host local-pc
.\web\.venv\Scripts\python.exe web/manage.py product_provision status --owner platformowner --account ACCOUNT_UUID
```

`tick` selects at most one eligible queued account. No new scheduled task is
installed or enabled by this feature. Existing observers and reporting tasks
continue their existing jobs; they do not perform these preparations automatically.
Already connected Exness/IC Markets accounts cannot be replaced here.

## Results and failures

| Result | Meaning / action |
|---|---|
| `PREPARED_AWAITING_VERIFIED_LOGIN` | Reserved isolated directory and executable; slot disabled until the next login/verification implementation |
| `NO_PENDING_PREPARATION` | No eligible queued account, or failed preparations are in backoff |
| `WAITING_CAPACITY` | Host's configured account-slot capacity is full; no files or extra slots allocated |
| `PREPARATION_FAILED_RETRYABLE` | Reservation retained. Check local disk/permissions and pinned template integrity; retry the same preparation. No files overwritten and no terminal launched |
| Account already has a terminal | Use the verified replacement workflow, not new preparation |
| Template already pinned to different bytes | Existing snapshot is immutable; do not bypass by overwriting its files |

Preparations reserve the same host capacity as existing slots. This is separate
from trading risk/lot/group settings, which are unchanged. A failed reservation
continues to occupy its slot; it is not automatically recycled into another account.
Per-account failures back off before queued retries, allowing other accounts to
be selected. Retry history includes actor, source and timestamps.

Private files: `data/product_platform/terminal_provisioning/`. UUID paths avoid
customer usernames and broker account numbers in directory names. Templates and
account executables are separate copies; profile data is never cloned. Do not
manually start these prepared executables: portable launch, broker resources,
credential isolation and verified identity are part of 8.4e.2. The local storage
directory needs a restricted service-user ACL on the server. A forced process
termination may leave an unused staging file; it is never launched or consumed.

## Tests

November3 verification:12 preparation tests plus1 Chromium journey passed in the
targeted run; final full product suite **319 tests passed in206.469s**. The first
full run exposed a preparation-history query bug; corrected and reran the full
suite. Mobile390px screenshot inspected;390/768/1440px browser checks passed.
This validates file preparation and application behavior, not a newly launched
MT5 process or customer trading.

Operator actions: private45-table product backup created and restore-verified;
operations0004 applied; actual installed Exness/IC Markets executables both showed
Valid MetaQuotes signatures and were copied into pinned private snapshots. No
new account slot was prepared because the two existing accounts are already
assigned. Existing observers were READ_ONLY_READY with0failures at10:49UTC.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_provisioning portal.test_browser.TemplateBrowserTests.test_owner_terminal_preparation_and_customer_isolation
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

The first command tests parallel reservations, duplicate retries, capacity,
cross-broker rejection, inactive/live accounts, tampering, interruption recovery,
permissions/MFA/CSRF and a Chromium journey at390/768/1440px. The second runs the
complete product suite. Both use the isolated PostgreSQL test cluster on55438,
not the product database on5432. Fixture executables are never launched.

If the test cluster is stopped, start the existing cluster (do not initialize it):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
```

## What remains

- **Local PC:** 8.4e.1 preparation is implemented; 8.4e.2 secure credential
  enrollment, owner verification, portable process startup, broker resource
  initialization, account isolation and scheduled onboarding remain. Then
  8.4f/8.6c.3 real Telegram dispatch and subscription checks; 8.6d.2/e/f real
  trading controls, close-all and order-aware recovery; 8.8c actual demo acceptance.
- **Live server:** 8.6g measured capacity; 8.7 service identity, ACLs, private
  authenticated node transport, deployment, alerts, backups and recovery;8.8d
  server acceptance. Local file copying does not prove any of these.
- **Payment + email:** Whop plus crypto remain selected; production payment
  setup waits for domain/hosting. Secondary-email SMTP still needs configuration.
- **Separate/deferred:** ML in the other chat; MetaApi and native Android deferred.

Current continuation: secure enrollment/connection code is now implemented; see product_secure_enrollment.md. Fresh managed-terminal real login acceptance remains outstanding.
