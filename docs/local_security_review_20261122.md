# Local security review · November 22, 2026

## Release decision

Hold shared Windows hosting until the file permissions below are corrected and verified under a separate, ordinary Windows user. The findings establish exposure. They do not establish that anyone accessed accounts or altered a trade.

## Findings and acceptance criteria

| Priority | Observed on the local PC | Repair and verification |
|---|---|---|
| High · Windows application permissions | The web environment file, trading environment file, Django entry point, managed host code and test database bootstrap credential inherit Modify for Authenticated Users. Ordinary Users also have read access. These are Windows principals, separate from SignalDesk customer roles. | Give application deployment access to the deployment identity and administrators. Give the runtime identity read access to installed code and the specific secrets it needs, and write access only to its state. Verify parent, file, and effective rights. Rotate exposed credentials with a recovery plan for encrypted data. |
| High · MT5 installation permissions | The managed terminal root grants Everyone full control. All 24 terminal executables inspected under its account directory have an allow rule granting Everyone write access. This is a file count. | Restrict the managed tree to the intended provisioning and runtime identities. Verify the installed binaries using a trusted source before restoring trust. Confirm that an ordinary different Windows user cannot modify them and that the intended worker can still connect. |
| Dependency remediation | OSV matched the installed and pinned web dependency cryptography 47.0.0 to four GitHub advisories, with additional alias records. The check covered the 33 public pins in the web requirements file. It did not establish that an application request can reach any affected operation. | Stage a supported patched Windows build in a separate environment. Retest existing encrypted MFA and worker keys, partner signing and gateway TLS before rollout. See the [upstream release notes](https://cryptography.io/en/latest/changelog/) and [upstream Windows wheel advisory](https://github.com/pyca/cryptography/security/advisories/GHSA-537c-gmf6-5ccf). |
| Business rule · real-customer identity | The legacy migration left already-running accounts outside its backfill. Blank partner status passes the partner prerequisite for new entries. A read-only database count found zero customer real Exness accounts with blank status. New customer registrations receive a pending status. | Require explicit verification for new entries on customer real accounts, including older records. Keep broker protection and closing available for existing positions. Test administrator exemptions and demo accounts separately. |
| Network configuration to verify | PostgreSQL listens on all IPv4 and IPv6 interfaces on 5432. The disposable database and worker gateway listeners were loopback-only. Docker and WSL owned the observed port 8000 listeners. Local Django configuration enables debug mode. | Review required database clients, firewall and PostgreSQL access rules before restricting this shared service. Verify production Django settings and actual public ingress on the deployed host. Listener inspection alone cannot establish external reachability. |

Broker passwords were previously shared in chat. Change any still-valid passwords through the broker and update the stored connection in a planned maintenance window. Restrict the local file permissions before introducing replacement secrets.

## Remediation of the dependency and Exness findings

The web dependency pin is now `cryptography==50.0.2`. OSV returned zero advisory matches for all 33 updated web pins at the time of the follow-up check. The staged Windows build read a synthetic Fernet secret and an encrypted signing key created with 47.0.0, verified the old signature, loaded the existing local gateway TLS bundle and successfully signed a read-only Exness Partner API request.

Customer real Exness accounts with an empty partner status are now treated as pending by the panel, the activation check and the per-entry worker authorization. The connection screen offers a retry after MT5 verifies the real login. Existing management and close operations still require their ordinary protective authorization. See [the verification flow](product_exness_partner_verification.md).

Deploy the updated web requirements with the application code. Long-running web and gateway processes load the changes at their next normal service reload. There are no new environment variables or database migrations for these two fixes. Windows file permissions and deployment network controls are separate open findings.

From the `trade_ai` directory, install and verify the web dependencies during deployment:

```powershell
.\web\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
.\web\.venv\Scripts\python.exe -m pip check
.\web\.venv\Scripts\python.exe -c "import cryptography; print(cryptography.__version__)"
```

The expected version for this release is 50.0.2. The new authorization regression uses an already-running synthetic customer worker with a valid MT5 connection. A blank partner status denies an entry grant and accepts otherwise authorized management, cancellation and close grants. A verified status restores entry eligibility.

The staged release passed 214 tests on the disposable PostgreSQL database. After installation, 57 overlapping partner, native authorization, MFA, gateway and TLS tests passed again. Repeat the installed-build check with the local test database running:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py trading.test_partner_verification operations.test_native_authorization operations.test_gateway_tls accounts.test_mfa worker_gateway.tests --keepdb
```

## Assessment scope

The review used source inspection, existing regression suites on disposable PostgreSQL, Windows file permission and listener inspection, Django deployment settings checks and a public dependency advisory lookup. The database inspection of operational records returned only an aggregate count. No broker orders or production payment callbacks were part of this assessment.

The production perimeter, Windows service identities on the future server, hosted payment confirmation, production email delivery, and independent external penetration testing remain open. This report contains no breach determination or production security certification.

## Verification results

The first suite passed 286 tests and the second passed 48. The 334 tests include functional regressions as well as security controls. They covered email verification, MFA and recovery, owner and customer isolation, account caps, duplicate receipts, payment notification validation, worker authorization, request replay protection, signed grants, report and CSV visibility, and browser recovery flows. Django's deployment check with debug disabled passed. The dependency consistency check also passed. The separate advisory check identified the dependency finding above.

From the `trade_ai` directory, with the disposable PostgreSQL cluster available, the two regression commands are:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing.test_account_choices billing.test_customer_access_cycle billing.test_payments billing.test_nowpayments billing.tests trading.tests trading.test_identity_claims trading.test_partner_verification reporting.tests operations.test_account_access_status operations.test_entry_access operations.test_native_authorization worker_gateway --keepdb
.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_customer_workspaces portal.test_mfa_recovery_browser reporting.test_outcomes operations.test_gateway_tls operations.test_runtime_controls --keepdb
```
