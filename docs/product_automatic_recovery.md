# Account recovery — Phase 8.6f local subset

Current implementation also covers **same-host supervisor loss**, read-only
unknown-close proof and independent closure-only workers. See
[current recovery guide](product_emergency_recovery.md). The dated validation
below is the previous checkpoint, not the latest result.

Validation November4:493 full product tests passed, including recovery regressions
and Chromium navigation.112 account tests and29 final focused checks also passed
(overlap). Actual product recovery-event/process counts remain zero; no real
worker or demo controller was restarted. Migration0018 applied after backup/restore.

The product supervisor must already be explicitly running. For a gateway-loss
exit it must own the exited child handle and observe nonzero exit. The private runtime report must say FAILED /
PRODUCT_GRANT_UNAVAILABLE, match the current account/lease epoch and be at most
60 seconds old. Missing or invalid evidence cannot authorize recovery.

Backoff is 15/30/60 seconds, at most three recoveries per owner request revision.
Each requires expiry of the old lease, fresh host/broker observations, unchanged
reviewed manifest, active approval and dedicated credentials. The attempt is saved
before read-only IPC. Account/terminal locks exclude another writer. Exact broker
reconciliation proof must match account/key/policy and report zero orders sent.
Unresolved owner Close all effects block recovery.

Every launch gate and owner requested state is checked again after reconciliation.
Stop, restart, revoked approval and changed configuration prevent outdated launches.
Failed proof blocks automatic retries. Same-host orphan recovery additionally
requires unchanged requested state/revision and exclusive account/terminal locks
in the read-only process. A new supervisor never adopts a saved PID or guesses
whether an unknown process sent an order.

## Screen and commands

Owner **Controllers → account → trading worker** shows recovery count, next check
and durable event history. Equivalent read-only status:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID
```

The supervisor command is unchanged. It **can start approved demo workers** and is
not a status check. It was not run during implementation.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_supervisor --host HOST_UUID --config-dir "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai\data\product_platform\account_runtime\configs"
```

Start/stop/restart: [product_account_runtime.md](product_account_runtime.md).
Configuration/resume check: [product_account_configuration.md](product_account_configuration.md).
No new environment variables, policy defaults or risk settings were introduced.

## Tests

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_auto_recovery operations.test_account_supervisor
```

`OK` verifies synthetic child exits, backoff/budget, stale/wrong-account/epoch
reports, exact read-only evidence, unresolved close journals, changed manifests,
operator stop during recovery and supervisor loss. No real orders or restarts.

## Remaining categories

- **Local PC — 8.6f:** real broker/recovery acceptance; missing broker proof stays
  unresolved rather than being guessed. **8.6e / 8.6c.3c / 8.8c:** real multiple
  account acceptance. **8.6g:** actual terminal capacity/latency measurement.
- **Live server — 8.7c–f / 8.8d–e:** Windows services, reboot/logoff, infrastructure
  monitoring, backups and deployed recovery/load acceptance.
- **Payment + email:** Whop/crypto/domain and SMTP delivery acceptance. ML belongs
  to the other chat; no ML or existing demo controller changed.

Files: `account_auto_recovery.py`, `account_supervisor.py`, AccountProcess recovery
fields/AccountRecoveryEvent and migration0018; runtime status/UI and tests.
