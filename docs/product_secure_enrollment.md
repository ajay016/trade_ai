# Secure local account enrollment — 8.4e.2

Implemented local Windows-user-protected credential enrollment, managed-terminal
login verification and bounded onboarding/recovery.351 product tests passed,
including Chromium and real DPAPI encryption with synthetic credentials. Four separate hidden-launcher tests also passed.
No real broker credentials were collected by the agent, no fresh real terminal
was launched, and no trading controller or risk setting was changed.

## Screen

Sign in at http://localhost:8000/. Open **Accounts → an account → Secure demo
connection**. For a newly prepared terminal, the customer can submit the matching
account number and password. Values are not redisplayed. Production requires
HTTPS; loopback HTTP is allowed only in local debug mode. Other customers cannot
see the page. The owner can **Connect and verify demo account**; customers cannot
launch that operation themselves. A running onboarding node can process saved
enrollments automatically.

Your two existing manually installed observer terminals are unchanged. This flow
currently applies only to accounts prepared by8.4e.1. It is not permission to
switch either existing terminal to a different account.

## Commands

Open the repository in VS Code; select `web/.venv/Scripts/python.exe`. Run in a
PowerShell terminal from the repository root. Replace ACCOUNT_UUID with the
product account identifier, not a broker account number.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_enrollment enroll --user platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_enrollment status --user platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_enrollment connect --user platformowner --account ACCOUNT_UUID
```

`enroll` prompts without echo for the account number/password; never place them
in command arguments. `status` is read-only. `connect` may start only the dedicated
prepared terminal and authenticate the matching DEMO account; it sends no orders.
All commands share the screen's service and audit history. CLI assumes trusted
server access; `--user` is an audit/authorization identity, not browser login.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_onboarding tick --owner platformowner --host local-pc
.\web\.venv\Scripts\python.exe web/manage.py product_onboarding run --owner platformowner --host local-pc
```

`tick` prepares at most one queued account and checks/reconnects at most one
enrolled account. `run` repeats bounded ticks. Ctrl+C stops this loop only; it does
not close terminals or positions. Repeat `run` to restart the loop. No onboarding
Windows task has been installed. Keep the existing observation worker running
separately for regular account snapshots. Healthy fresh observations avoid
unnecessary repeated logins. Wrong identity/credentials are blocked for review;
connection failures back off and do not stop other accounts.

## Outcomes and boundaries

- `CREDENTIALS_ENROLLED`: encrypted locally for this Windows user/account/host/
  credential version; not yet broker verified.
- `DEMO_LOGIN_VERIFIED`: broker access, server/login fingerprint, DEMO environment
  and portable data-folder checks passed. Enables its read-only observer only.
- `BROKER_LOGIN_REJECTED`: broker rejected authentication; enter corrected
  credentials. Other connection failures retry with bounded backoff.
- `PORTABLE_PATH_MISMATCH`, `IDENTITY_MISMATCH`, `NOT_DEMO`: blocked. No account
  switching or trading is attempted to make the check pass.
- `WINDOWS_SECRET_UNAVAILABLE`: current service user cannot decrypt; re-enroll
  under the correct node identity. Database restoration alone does not restore
  Windows-user DPAPI keys.
- `TERMINAL_BUILD_CHANGED` / signature failures: require reviewed executable
  upgrade; no automatic executable replacement or bypass.
- `NOT_DUE_OR_BLOCKED`: another check is active, backoff applies or review needed.

Passwords are DPAPI ciphertext in PostgreSQL. Only ciphertext travels to the
isolated worker; plaintext is decrypted in that worker. No passwords in argv,
environment or generated INI files. The generated configuration disables EAs and
requests that MT5 not retain passwords. Actual broker bootstrap, persistence and
fresh-login behavior still require acceptance with a newly prepared real demo
account. Possession of working credentials proves account access, not legal KYC
ownership. Read-only/investor access does not prove trading permission.

This local adapter assumes Django and the account node share the same Windows
service identity. Multi-host secret delivery, server ACLs and disaster recovery
remain8.7 work. No claim of customer trading readiness follows from these tests.

### Adding Windows execution hosts

The proposed production layout uses one public panel and PostgreSQL database. The main server owns customer identity, billing, paid allowances, capacity reservations and signal collection. Each Windows execution host runs a versioned worker service and isolated MT5 installations for the accounts assigned to it.

For each additional host, the intended onboarding sequence is to issue a unique machine identity, install the worker and approved broker template, and connect the worker to the main server over authenticated TLS. Verify its heartbeat, a demo account's full signal path and recovery after a reboot before enabling its measured slot limit. Keep billing credentials on the main server. An existing account stays on its assigned host unless explicitly migrated with its old worker fenced.

Central capacity accounting already handles multiple eligible hosts. A repeatable remote worker installer, host-bound credential delivery and end-to-end acceptance across independently running Windows machines remain deployment work. Registering a database host record by itself does not perform those steps.

### December 3 discussion points for the later deployment plan

- Keep one public website, customer database, billing system, Telegram collector and interpretation service. Support a main server with zero terminals. Size execution capacity by concurrent MT5 accounts, including owner accounts and paid reservations. Model 50 customers with mixed package sizes and growth beyond that. Ten slots per Windows host is a load-test target.
- Accept payment at every capacity level. Keep existing reservations, reserve additional seats for paid allowances as space appears, and show the shortage when the customer attempts to add an account. Include the existing owner-panel, email and Telegram notifications. Decide explicitly how waiting time affects the paid term.
- Evidence so far covers reservation reconciliation with two host records in one test database. Use the owner's second Windows computer on the same LAN as the first physical remote-worker acceptance environment. Give each host its own identity. Today's gateway listens on loopback and its certificate covers localhost. Test a private authenticated endpoint, assigned demo account, signal and broker outcome, disconnection and reboot recovery, and isolation across hosts.
- Proposed onboarding: a versioned Windows installer, expiring single-use enrollment token, outbound authenticated connection, host identity, verified MT5 template, startup and update automation. Admit measured slots only after readiness checks. Distinguish leasing the VPS from installing the agent. Evaluate provider provisioning automation separately and keep capacity headroom before customers have to wait.
- The assigned Windows worker needs the MT5 login, broker server and trading password. Design authenticated encrypted delivery to that host, local protection under the worker identity, rotation and revocation. Existing Windows DPAPI ciphertext normally cannot be decrypted on another machine. Design migration of existing accounts and their execution journals with old-worker fencing and broker reconciliation before the new worker acts.
- The owner selected native Linux for the main production server. Define the Linux release, Python and PostgreSQL versions, service commands, settings, permissions and HTTPS interface there first. Mirror those choices in local Docker on Windows for development and integration tests. Keep MT5 and its account workers native on Windows.
- One physical Windows PC can host the Linux test services in Docker and a native Windows demo worker. Once remote enrollment, a reachable TLS gateway and host-specific credential delivery exist, exercise the real network interface between them using isolated test data. Keep worker communication independent of shared folders, direct database access and Docker-specific hostnames.
- For a physical LAN test, keep the central test services on PC 1 and put a worker on PC 2. Two independently identified Windows workers can then exercise assignment, disconnection, reboot recovery and migration. Virtual machines can also supply independent OS identities. Verify native Linux service startup and boot recovery on a full Linux VM or staging VPS, and measure simultaneous account load on the intended Windows hosting tier.
- Benchmark the existing PostgreSQL per-account delivery ledger and parallel workers during simultaneous signals, including tail latency, retries, and both trade legs. Consider Celery with one broker for asynchronous central jobs, or a notification mechanism to wake workers if polling is the bottleneck. Preserve original deadlines, account ownership and duplicate-order protection.

These are inputs to the owner's requested future plan. Physical LAN acceptance, a production VPS rollout, unattended worker enrollment and broker selection for any new queue are still open.

## Test

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment portal.test_browser.TemplateBrowserTests.test_secure_demo_enrollment_customer_and_owner_flow
```

Checks secrecy, customer isolation, HTTPS/CSRF, DPAPI tampering, slot/identity
binding, lease expiry, stale-result fencing, observer pause preservation,
broker-rejection handling, transient recovery, signature/hash guards, and browser
navigation. Brokers are fixtures; real Windows encryption uses synthetic values.

Engineering references: [Microsoft DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata),
[MT5 portable/configuration startup](https://www.metatrader5.com/en/terminal/help/start_advanced/start),
[MT5 Python initialization](https://www.mql5.com/en/docs/python_metatrader5/mt5initialize_py).

Next Local PC work:8.4f account-specific subscription/capacity checks, followed
by8.6c.3 actual Telegram execution integration. Live server and Payment+email
dependencies remain separately tracked in windows_mt5_fleet_plan.md.

## Entry prerequisites (8.4f local subset)

The connection screen now shows current subscription/trial/grace access, account capacity, connection freshness and execution-lease issues. Run `product_entry_access --user platformowner --account ACCOUNT_UUID` through manage.py for the same read-only check. No result enables orders. The future account adapter must recheck immediately before each allocation and separately apply unchanged risk/broker rules. The legacy controller is not wired to this service.
