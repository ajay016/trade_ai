# Zero-margin and recovery repair — November 16, 2026

Existing phases **8.6c / 8.6e–f / 8.8c**; no new phase. This follows the [missed-signal investigation](product_real_missed_signals_20261116.md).

## Implemented

- The shared demo/live adapter accepts finite broker-required margin of zero. Both `NativeGroups.amounts` and the durable reservation validator previously rejected zero. Missing, negative, boolean and nonfinite broker calculations still fail. Stop-loss risk, combined funding, lot rules, account identity, permissions and per-send grants remain enforced.
- Existing-account snapshots and reservation reconciliation accept valid signed equity/free-margin observations. A zero balance is not corrupt broker data. New entries explicitly reject equity at or below zero and negative free margin; positive funding still must cover the existing combined-risk checks. This does not create funds, forgive losses, reset ledgers or change settings.
- Read-only recovery timeouts and waiting for the first broker quote remain paced recovery states. Temporary lease/preparation/observer/host failures after reconciliation also wait rather than being reduced to a permanent generic block. Successful proof and all existing launch checks remain prerequisites.
- Specific validated recovery reasons retain their original code. Unexpected exceptions retain sanitized account ID, exception type and source location in the host log, without exception text, credentials or locals. Uncertain broker effects, identity failures and changed owner intent remain blocked.
- Signal-history labels explain nonpositive equity and negative free margin in ordinary language, with no promise to replay missed signals.

## Verification

Automated tests use injected MT5 modules for **both demo and live modes**, temporary ledgers and isolated PostgreSQL on **55438**. No actual broker orders, permission changes, missed-message replay, risk changes or ML changes were performed. A separate order-disabled real-account reconciliation was subsequently run, as described below; it refreshed local recovery evidence, without resuming the worker or changing product account controls.

Targeted cases cover both allocations at zero required margin; missing/negative/nonfinite calculations; insufficient funding despite zero required margin; OPEN → details → TP1/SL-to-entry → TP2 → next signal; EXTRA with child-specific details and close targeting; uncertain replies without duplicate submission; flat zero-equity reconciliation with no send; signed observations without allowing new entries; temporary recovery failures, peer isolation and exactly one relaunch after proof.

- New funding/zero-margin regression: **7 passed**. Combined funding/equity-tier/channel-sizing follow-up: **43 passed**, overlapping those 7.
- Isolated product recovery/evidence/presentation suite: **71 passed**; final supervisor/logging/presentation follow-up **57 passed**, overlapping the 71.
- Broad native/account regression: **304 passed in 381.099 seconds**. The initial run exposed a geometry-fixture compatibility issue (geometry-only snapshots omit margin); validation was kept at native admission and the entire suite rerun successfully. The final 304 include the new 7; do not add overlapping follow-ups to inflate coverage.
- Isolated PostgreSQL initially timed out because it had stopped uncleanly. Only the existing test cluster was started; it completed PostgreSQL crash recovery. Tests were never redirected to the operational database.

### Actual real-account read-only check

At **16:09:41 UTC / 22:09:41 Dhaka**, the existing approved real-account manifest was passed only to `read_only_command('reconcile', ...)`. The launcher wraps the broker module with `ReadOnlyModule`, which rejects order submission; no terminal-preparation/permission activation or worker launch was called. Result: **ACCOUNT_RECONCILED_START_SEPARATELY**, **orders_sent=0**, **one open position preserved**, **zero pending orders**, **zero unresolved owner closes**. The native submission ledger still has **zero tracked attempts**.

The recovery record reports **USD90.00 balance and USD89.75 equity**, superseding the earlier zero-balance observation in the diagnosis. The account changed between observations; this task did not audit or cause that balance change. A separate database read confirmed the worker still **BLOCKED / ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED** with **no active lease**. The successful check proves account reconciliation, not listening readiness or successful real-money order execution.

## Commands and normal operation

Run from the `trade_ai` project folder using its existing interpreters:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_zero_margin_recovery.py
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_account_auto_recovery operations.test_recovery_evidence portal.test_activity_copy --keepdb
```

The first command uses fake broker effects only. The second uses the isolated product test database and tests recovery scheduling, proof restrictions and readable messages. If that isolated database is stopped:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
```

The broader native/account regression uses the same fake-broker test fixtures:

```powershell
@'
import sys, unittest
sys.path.insert(0, 'tests')
names = ['test_p2_zero_margin_recovery', 'test_p2_native_groups',
         'test_p2_group_reservations', 'test_p2_group_quote_refresh',
         'test_p2_native_broker', 'test_p2_open_recovery',
         'test_p2_account_adapter', 'test_p2_account_controller',
         'test_p2_account_modes', 'test_p2_account_runtime',
         'test_p2_equity_sizing', 'test_p2_channel_sizing',
         'test_p2_pending_native', 'test_p2_monitor_transient_recovery']
result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromNames(names))
sys.exit(not result.wasSuccessful())
'@ | .\venv\Scripts\python.exe -
```

Normal UI remains **Accounts → account card → Signal history / Trading controls**. After a controlled deployment, **Resume trading** requests reconciliation and can resume listening for **new** eligible messages; it is not a no-orders test button. Do not press it merely to verify this repair while a no-real-trades restriction applies. A zero-equity account still cannot open a new trade.

## Completed versus remaining

- **Local PC:** code repair, synthetic/shared-mode tests and the actual order-disabled reconciliation above are complete. Running trading services were **not reloaded**, and the real worker was **not resumed**. Loading the changes and observing subsequent worker recovery remain separate. The final historical generic recovery event has no saved underlying exception; its exact original cause cannot be reconstructed. The observed zero-equity failure and newly tested retry/diagnostic defects are fixed, not a claim that every historical generic event had the same cause. Previously missed messages remain untouched.
- **Live server:** deploy and validate the same changes during controlled rollout; existing hosting/capacity/operational acceptance remains.
- **Payment + email:** unchanged; no integration or payment changes.

No migration, new environment variable, `.env` edit or new user setup is needed. Real-money order acceptance was deliberately not tested.
