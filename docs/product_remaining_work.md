# Current product checklist — November 5, 2026

Current continuation and full UI requirements: [product_local_completion.md](product_local_completion.md).
Owner has reported MFA completed and authorized controlled demo tests. Earlier
NOT_ENROLLED / zero-terminal observations below are historical, not fresh status.

This is the current concise checklist. Older dated checkpoints remain historical.
**The multi-customer product is not yet ready for unattended customer trading.**
The existing owner demo controller is separate and was not restarted or modified
by a product command during this continuation.

## Local PC

### Implemented and tested in this continuation

| Phase/subphase | Completed component | What this means |
|---|---|---|
| 8.6e, local execution path | Owner Close all UI/CLI, signed per-effect grants, durable native close/cancel and broker-history confirmation | Covers manual + bot demo exposure; real acceptance remains |
| 8.6f, local recovery/closure components | Read-only unknown-close proof, independent closure-only worker for stopped accounts, bounded same-host recovery after supervisor loss | Command-specific leases prevent normal trading; unresolved evidence blocks replacement; no PID adoption or unknown-send retry |
| 8.6g, resource-measurement component | Owner CPU/RAM/handle measurement screen, bounded OS-only sampler and equivalent CLI | Actual sample found zero MT5 processes; no capacity approval or trading-latency claim |
| 8.6c.3b / 8.4f | Exact account policy review, read-only prepare, approval/export/revoke screen and CLI | No defaults, no automatic policy migration; full manifest changes block launch |
| 8.6d.2 | Read-only reconciliation / resume check and durable result | Verifies saved execution evidence, preserves open trades, retires an orphan record only after OS-lock and broker checks; leaves stopped |
| 8.5e, bot attribution portion | Customer-specific ledger-to-broker deal links and report filters | Matching identity/tickets/position/side/volume prove a bot link; unmatched rows stay unknown |

Existing local components remain: Django/PostgreSQL/custom User, responsive
customer/owner pages, subscription/trial/calendar accounting, capacity placement,
read-only account observers, scoped HMAC transport, account-native adapter,
serial message execution, isolated process supervision and owner lifecycle requests.
Local tests are not real broker acceptance or production acceptance.

### Left

Full UI redesign rollout remains tracked in [product_local_completion.md](product_local_completion.md); shared navigation/components, primary SQL tables, broker catalogue and hosting setup are implemented, but remaining operational/payment lists and final visual acceptance are not complete.

| Phase/subphase | Remaining work | Dependency / status |
|---|---|---|
| 8.1c / 8.4e.2 | Completed November 5: MFA confirmed, both existing terminals adopted and protected credentials verified | Both DEMO_LOGIN_VERIFIED, zero orders; no duplicate accounts/files |
| 8.6c.3b / 8.4f actual activation | Configure exact per-account policy, dedicated scoped credentials, trusted HTTPS and a separate Telegram collector session | Zero product configurations/active approvals; native/live flags intentionally remain false |
| 8.6e / 8.6f acceptance | Real broker acceptance of closure-only workers, unknown-send reconciliation and same-host recovery | Local components implemented; product activation, controlled broker tests and actual Windows reboot/service tests remain. Unknown outcomes without broker proof stay blocked. See product_emergency_recovery.md |
| 8.5e remaining | Real customer attribution acceptance and additional evidence for unknown/manual rows | No manual origin is inferred from an unmatched bot ledger |
| 8.6c.3c / 8.8c | Real multi-account demo sequences, management, partial fills, failures and lifecycle acceptance | Requires completed controls, configured accounts and an authorized test window |
| 8.6g remaining | Sustained loaded-terminal measurements and signal-to-submit latency per Windows node | November5 sample found 2 running MT5 terminals (~134/139 MiB RSS). Sustained measurements still require configured account workers and test signals; this sample is not capacity proof |
| 2.1–2.2 | Telegram operational trading-day/message audit | Separate acceptance evidence; product tests do not add trading days |

## Live server

### Completed locally

Host/slot registry, capacity-aware placement, account isolation, foreground
supervisor, signed-request interface, local backup/restore and readiness tests.
Windows MT5 hosting remains selected; customers are assigned to available node
capacity rather than requiring one purchased server per customer.

### Left

- **8.7c–f:** Windows VPS provisioning/service identity, private network/TLS,
  secret protection, release deployment, monitoring/alerts, backups and recovery.
- **8.8d–e:** real server acceptance including Windows reboot/logoff, isolation,
  account load, failure recovery and external end-to-end operations.
- Finalize hosting/domain. No server has been provisioned by this continuation.

## Payment + email

### Completed locally

Subscription/trial/grace/capacity accounting, manual crypto-payment workflow,
email configuration/diagnostics and owner/customer screens.

### Left

- **8.4d / 8.4g:** Whop approval/integration, real payment callbacks and crypto
  receiving/payment verification acceptance after domain/hosting are finalized.
- **8.3g:** production billing scheduling and final commercial payment terms.
- **8.1d / 8.8b:** actual email delivery/recovery acceptance; SMTP configuration
  alone is not proof that messages are delivered. November4 recheck returned
  SMTP_CONNECTION_FAILED, with zero emails sent.

## Separate / deferred

ML belongs to the other chat and is untouched. MetaApi remains deferred. A future
native Android app is separate from the responsive Django website.

Commands: [product_account_configuration.md](product_account_configuration.md),
[product_account_runtime.md](product_account_runtime.md),
[product_platform_commands.md](product_platform_commands.md).

Latest local evidence: **513 integrated product tests passed (282.797s)**,
**120 account tests passed (31.610s)** and **32 final focused recovery/UI checks
passed (7.153s)** after the final failure-code reporting change. Suites overlap;
do not sum. Includes real Chromium phone/tablet/desktop navigation and inspected
resource-screen screenshots. Additive migrations0019/0020 applied after a verified
76-table/55-migration backup restore. Native/live product flags remain false;
zero configurations, active approvals, running requests and closure-only requests.
Owner MFA was rechecked: NOT_ENROLLED. The real OS sample found zero terminals.
No customer trading acceptance is claimed. No demo controller, risk, environment
or ML changes were made. Next: complete account setup, then authorized real
multi-account/recovery tests and sustained load/latency measurements. Those cannot
be completed by simulated tests or silently activating the disabled product.
