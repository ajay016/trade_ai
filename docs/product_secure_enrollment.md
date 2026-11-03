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
