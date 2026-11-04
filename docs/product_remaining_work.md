# Current product checklist — November 4, 2026

This is the current concise checklist. Older dated checkpoints remain historical.
**The multi-customer product is not yet ready for unattended customer trading.**
The existing owner demo controller is separate and was not restarted or modified
by a product command during this continuation.

## Local PC

### Implemented and tested in this continuation

| Phase/subphase | Completed component | What this means |
|---|---|---|
| 8.6e, local execution path | Owner Close all UI/CLI, signed per-effect grants, durable native close/cancel and broker-history confirmation | Covers manual + bot demo exposure; real acceptance remains, stopped accounts stay pending |
| 8.6f, observed gateway-loss portion | Bounded read-only reconciliation before automatic respawn, with backoff and durable recovery events | Requires exact failure/epoch evidence; no orphan adoption or unknown-send retry |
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
| 8.6e | Real broker acceptance of owner Close all | UI/CLI, signed commands and native executor implemented; automated tests use injected brokers. Unconfigured/stopped accounts remain pending. See product_close_all.md |
| **8.6f — next remaining subset** | Unknown-send resolution, independent emergency-worker dispatch and host-loss recovery | Gateway-loss recovery is implemented/tested; other failures/orphans still require review. Real acceptance remains |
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

Latest local evidence:493 product tests passed (267.493s),112 account tests passed
(32.335s),29 final focused checks passed (4.174s; overlap, do not sum). Includes
real Chromium phone/tablet/desktop navigation. Additive migrations0017/0018 applied
after a73-table/53-migration backup restore check. Native/live product flags remain
false; zero configurations, active approvals, process records, running requests,
real Close all batches and recovery events. No real customer trading acceptance
is claimed. No demo controller, risk, environment or ML changes were made.
