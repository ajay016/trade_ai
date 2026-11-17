# MT5 update handover and worker recovery — November 17, 2026

Existing phases **8.6e–f / 8.8c**. This repairs the incident in
[the missed-signal diagnosis](product_mt5_update_missed_signal_20261117.md).

## Repair

Managed terminal cold recovery now goes directly through the existing journal-aware
startup wait. The prior PID-only check raised an error as soon as MT5's original
process exited, before the handler could recognize its vendor update successor.
That prematurely removed the encrypted temporary login file. The wait retains the
file during the exact-config/path update handover (maximum 45 seconds), and cleanup
still runs on success or failure. Launch-file signature/hash and exact account,
server, mode and exposure checks remain mandatory before recovery succeeds.

The supervisor now retries startup-process exits at the existing 60-second pace,
including previously saved startup-failure blocks on unchanged active accounts.
Retries only run order-disabled recovery; they do not authorize direct sends,
override disabled accounts, bypass identity/build checks or resend uncertain orders.
Customer messages describe the startup failure and automatic recheck in plain language.

No risk-policy, lot-rule, subscription, ML or environment-variable change.

## Tests

- **17 native startup/mode tests passed**. The new integrated test calls both the
  real `prepare_terminal` orchestration and journal-aware `wait_config`, simulating
  an exited original process, a delayed successor and a missing successor in both
  demo/live modes. It verifies config lifetime, bounded timeout, cleanup, preserved
  exposure, launch-file revalidation and no order sends.
- **90 isolated PostgreSQL tests passed**: startup handoff, abandoned update,
  supervisor, read-only recovery, activation and readable status. Added tests cover
  legacy blocks, paced retries, one replacement worker only, stop intent, identity,
  build, credential and unresolved-effect failures.
- **19 simulated account-controller tests passed**, including a new recovery
  backlog test: old OPEN, EXTRA and SL-update messages cause no new order or
  management sends; existing positions remain unchanged; a fresh EXTRA still works.
- Total for these three disjoint runs: **126 tests**. No broker test orders.
  The first product-suite attempt could not connect because the isolated test
  cluster was stopped. Started only that existing cluster on port 55438, waited
  for its startup recovery, then reran successfully. Product DB remains on 5432.

## Operational recovery

The two original managed terminal processes were verified by exact executable path,
PID and creation time before closing only those stuck application processes.
Their IPC interfaces were unavailable, so no pre-recovery live-position snapshot
could be claimed. No broker close/modify/order action was used.

The restored, approved connections passed order-disabled reconciliation:

| Account | Reconciled UTC | Open positions | Pending orders | Orders sent |
|---|---|---:|---:|---:|
| Ajay Real 1 | 06:58:24 | 0 | 0 | 0 |
| Ajay Dmo 3 | 06:58:34 | 0 | 0 | 0 |

The owner-authorized service reload was requested through the same operation used
by the panel. Independent worker readiness and missed-message outcomes must be
confirmed after startup; the reload acknowledgement alone is not proof of recovery.
Private evidence is under `data/product_platform/acceptance/mt5_update_recovery_20261117/`.

### Final verification, 13:01 Dhaka

Both **Ajay Real 1** and **Ajay Dmo 3** report **Listening for signals**, fresh
heartbeats, active account leases and confirmed execution connections. The new
supervisor automatically requeued both legacy startup-failure blocks, reconciled
them and launched one worker per account. No manual account activation was needed.

Messages 21120 and 21121 (including their edits) now have completed delivery records
with explicit pre-session rejection outcomes and empty order/management actions.
Delivery-processing attempts are not broker-order attempts: real broker entry
attempts/fills remain **0/0**, demo attempts/fills remain **36/36**. No missed order
was replayed and no real or demo test order was placed. This procedure issued no
position-close or SL/TP-modification requests; the first successful reconciliation
found both accounts already flat. Exact saved risk digests, lot overrides, lot
revisions and conditional-lot settings match the pre-recovery baseline.

## Panel steps and equivalent commands

Normal use: **Accounts → account card → status / Signal history**. Readiness is
**Listening for signals**. Automatic startup recovery requires no repeated clicks.
For a manual account recovery, use **Resume trading** once and wait for its result.
To load future service fixes without rebooting Windows, owners use
**Operations → Reload trading services** and confirm the brief interruption.
Do not replay old channel messages or delete halts/ledgers.

Operator equivalent for an explicitly authorized service reload:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_managed_host --host HOST_UUID --owner platformowner --reload-services --confirm-interruption
```

Read-only account status:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID
```

Regression commands, from the project root:

```powershell
.\venv\Scripts\python.exe -m unittest tests.test_p2_account_terminal_startup tests.test_p2_account_terminal_mode -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_controller.py -q
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_startup_handoff operations.test_terminal_update_recovery operations.test_account_supervisor operations.test_account_auto_recovery operations.test_account_messages operations.test_terminal_activation --keepdb
```

**Local PC:** bounded update/startup recovery repair and regression complete;
operational readiness is recorded separately below. A future vendor update with a
changed executable hash remains subject to the existing build-review guard; this
repair does not trust arbitrary updated binaries. **Live server:** deployed
acceptance remains separate. **Payment + email:** unchanged. No new phase or `.env` variable.
