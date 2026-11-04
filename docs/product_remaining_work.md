# Current product checklist — November 4, 2026

This is the current concise checklist. Older dated checkpoints remain historical.
**The multi-customer product is not yet ready for unattended customer trading.**
The existing owner demo controller is separate and was not restarted or modified
by a product command during this continuation.

## Local PC

### Implemented and tested in this continuation

| Phase/subphase | Completed component | What this means |
|---|---|---|
| 8.6c.3b / 8.4f | Exact account policy review, read-only prepare, approval/export/revoke screen and CLI | No defaults, no automatic policy migration; full manifest changes block launch |
| 8.6d.2 | Read-only reconciliation / resume check and durable result | Verifies saved execution evidence, preserves open trades, retires an orphan record only after OS-lock and broker checks; leaves stopped |
| 8.5e, bot attribution portion | Customer-specific ledger-to-broker deal links and report filters | Matching identity/tickets/position/side/volume prove a bot link; unmatched rows stay unknown |

Existing local components remain: Django/PostgreSQL/custom User, responsive
customer/owner pages, subscription/trial/calendar accounting, capacity placement,
read-only account observers, scoped HMAC transport, account-native adapter,
serial message execution, isolated process supervision and owner lifecycle requests.
Local tests are not real broker acceptance or production acceptance.

### Left

| Phase/subphase | Remaining work | Dependency / status |
|---|---|---|
| 8.1c / 8.4e.2 | Owner MFA and fresh prepared-terminal enrollment/persistence acceptance | platformowner status is NOT_ENROLLED; real managed installations still need acceptance |
| 8.6c.3b / 8.4f actual activation | Configure exact per-account policy, dedicated scoped credentials, trusted HTTPS and a separate Telegram collector session | Zero product configurations/active approvals; native/live flags intentionally remain false |
| **8.6e — next implementation** | Real owner Close all: block new entries, close/cancel the requested account exposures and verify every broker result | Code/integration work still left; current simulated close controls do not do this |
| 8.6f | Bounded order-aware automatic restart/failover, uncertain-send resolution and host-loss recovery | Code/acceptance still left; a read-only resume check is not automatic failover |
| 8.5e remaining | Real customer attribution acceptance and additional evidence for unknown/manual rows | No manual origin is inferred from an unmatched bot ledger |
| 8.6c.3c / 8.8c | Real multi-account demo sequences, management, partial fills, failures and lifecycle acceptance | Requires completed controls, configured accounts and an authorized test window |
| 8.6g | Measure real MT5 CPU/RAM, concurrency and signal-to-submit latency per Windows node | Synthetic hundreds-of-account scheduling is not proof of real broker capacity |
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

Final local evidence:475 product tests passed,94 account/runtime/recovery tests passed,192 existing recovery regression tests passed (overlapping suites). No real customer trading acceptance is claimed. Additive migrations0015/0016 applied after backup verification.
