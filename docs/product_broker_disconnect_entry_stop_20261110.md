# November 10 — terminal disconnect and SL-to-entry acceptance

Existing phases **8.6e–f / 8.8c**, with the existing **8.6c.3c** signal sequence. No new product phase. Risk policies, account lot rules and ML are unchanged. All actual order tests use verified demo identities and an isolated product database.

## Repair

The initial operational check found the owner IC Markets and customer Exness workers failed with `P2_MT5_CONNECTION_FAILED`; their assigned terminal processes were absent. Owner Exness was listening. Both missing terminals were reconnected with their existing protected credentials using read-only preparation; all three broker accounts were confirmed flat before testing.

- Product broker identity checks now require a connected terminal. Cached account information is not sufficient evidence of connectivity.
- A sustained broker-read outage releases the worker session after 30 seconds so the host can reconnect the exact assigned terminal. Short interruptions retain the existing controller retry path. This does not clear uncertain execution results or resend an order.
- Confirmed terminal connection/account-info failures receive paced, read-only recovery at 60-second intervals instead of permanently ending the worker or consuming the unrelated crash budget.
- A still-unavailable IPC connection can be checked again. Wrong identity, credentials, unresolved broker effects, changed authorization and explicit Stop still prevent execution.
- The panel distinguishes `Waiting for MT5`, `Recovering connection` and `Listening for signals`.
- The opt-in acceptance runner can close each fresh isolated test terminal while flat and verify automatic recovery, a newer lease, peer continuity and unchanged order evidence. It refuses this fault option on existing operational terminals.
- The bounded pending/entry-stop acceptance observes prices for up to 180 seconds; it does not alter risk limits or force an invalid stop price.

## Automated checks

All passed, 222 tests across separate suites:

- 92 account runtime/adapter/mode/transient-monitor tests.
- 56 isolated PostgreSQL supervisor/recovery/status tests. The final supervisor and status subsets were rerun after the last assertions (41 and 5 tests; included in 56).
- 49 controller/message/failure/parity/pending-sequence tests.
- 13 acceptance evidence-predicate/sequence tests, including timeout handling and exact-reference cleanup.
- 12 terminal startup and account-mode tests.

Coverage includes cached identity during disconnect, short versus sustained outage, preservation of existing positions, no duplicate sends, paced offline retries, wrong-account refusal, unresolved-effect blocking and Stop precedence. Simulated real-account identities exercise the shared code; no real-money orders were sent.

## Actual demo evidence

The private run is `data/product_platform/acceptance/acceptance_demo_20261110_160811_63ed4a`; log `terminal_entry_stop_20261110.log`. Broker credentials and identifiers remain in ignored local evidence.

- Fresh IC Markets and Exness terminal setup from the base succeeded, with identity and flatness checks.
- Closing each isolated terminal caused its worker to recover automatically with lease epoch 2. The peer continued. Native attempts and gateway grant/delivery counts were unchanged; both brokers were flat; zero orders were sent during this fault stage.
- Both brokers accepted two pending allocations, ignored a wrong-reference cancellation, recovered their worker with the exact orders unchanged (epoch 3), and canceled both allocations using the correct reference.
- Both then filled the next market pair through product receipt → account worker → native authorization.

The first BUY pair had no eligible favorable price in its three-minute window. TP1 and TP2 closes both passed, but SL-to-entry was explicitly recorded NOT_CONFIRMED. The follow-up bounded SELL-only run (`acceptance_demo_20261110_162046_0bae5b`, log `entry_stop_sell_20261110.log`) confirmed both broker stops after `Close TP1 here and move SL to entry`, then confirmed the TP2 close.

| Actual broker result | IC Markets | Exness |
|---|---:|---:|
| Lot size per allocation under existing rules | 0.01 | 0.03 |
| Remaining SELL allocation entry | 4027.10 | 4026.898 |
| Broker-reported SL after instruction | 4027.10 | 4026.898 |
| TP1 and TP2 close | Confirmed | Confirmed |
| Final test positions / pending orders | 0 / 0 | 0 / 0 |
| First BUY test realized net USD | -8.36 | -25.15 |
| SELL verification realized net USD | +2.46 | +4.46 |

Combined demo test net: **-26.59 USD**, across eight closed allocations. This is a functional verification cost, not a profitability result. Four pending allocations were also placed and canceled without fills. Broker history verified all test closes. A separate final read confirmed the customer account was flat too.

**Final operational check, November 10 at 22:24:02 Dhaka:** all three original accounts report Listening for signals; publisher alive, managed host has three workers. Verified closed test evidence was registered and read-only reconciliation passed before restoration. The customer worker paused briefly for the final host reload; no positions were closed by that reload. Saved risk-policy hashes and each account's lot overrides/revisions exactly match the initial snapshot. ML files were not changed by this work.

A terminal shutdown exercises loss of the MT5 connection and cold terminal recovery. It is **not** a claim that the broker's remote server or the PC's internet connection was deliberately disconnected. No machine-wide network or firewall settings were changed.

## Panel and operator reference

Normal operation remains in [Accounts](http://127.0.0.1:8000/accounts/): inspect each account's status, Signal history, Reports and existing activation/recovery controls. Customer accounts remain in their explicit customer/fleet view. No new environment variables or migrations; existing Exness and IC Markets examples remain intact.

From the project directory, these checks send no broker orders:

```powershell
$env:PYTHONPATH='src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest test_p2_account_runtime test_p2_account_adapter test_p2_account_modes test_p2_monitor_transient_recovery test_p2_account_controller test_p2_account_messages test_p2_product_failure_sequences test_p2_product_fix_parity test_p2_product_pending_sequences test_demo_gateway_recovery test_demo_pending_acceptance test_demo_natural_pending_acceptance test_p2_account_terminal_startup test_p2_account_terminal_mode
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_account_auto_recovery operations.test_activity_clock
```

`PYTHONPATH` allows Python to import the repository source and test fixtures. Expected result: `OK`.

The following is an explicitly authorized **demo order test**, not a normal startup command. Participating source owner workers must be stopped and their accounts flat; the helper enforces both. It creates fresh isolated account terminals beneath the configured installation root, preserves risk policy, records receipts and closes only test-owned allocations. It never publishes synthetic messages into the operational Telegram stream.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe' --terminal-recovery --pending-sequence
```

For terminal recovery with no order instructions, replace `--pending-sequence` with `--setup-only`. Import verified closed test evidence and reconcile original workers before restoring them. Do not delete halts or ledgers. The existing owner controls and equivalent commands in `product_platform_commands.md` remain the operational interface.


For the bounded entry-stop-only test, with flat source accounts and stopped source workers:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --entry-stop-only --entry-stop-side SELL
```

`BUY` is also supported. One pair per broker only; a non-favorable timeout is not counted as an SL-to-entry pass. Exact-reference cleanup runs after an interrupted assertion. This test uses demo balance.

## What remains in the existing plan

**Local PC — 8.6e–f / 8.8c:** actual SL-to-entry and terminal-disconnect/cold-reconnect acceptance are now demonstrated on both brokers. Extended real internet/broker-server unavailability and deliberately lost native-order responses still lack actual fault-injection acceptance; corresponding simulated tests pass. Partial manual volume reductions remain a reconciliation case. **8.5e / 2.1–2.2:** finish historical attribution and retained Telegram message/trading-day audit. **8.6g:** sustained busy-market capacity and dispatch latency, beyond small-terminal samples. The owner's planned manual account removal/re-addition remains their separate end-user check; no accounts or installations were deleted here.

**Live server — 8.7c–f / 8.8d–e:** chosen Windows host/domain, service identity, TLS/networking, backups/restore, alerts and deployed load/recovery acceptance.

**Payment + email — 8.4d/g / 8.3g:** Whop/crypto production integration, billing scheduling and production email delivery after hosting/domain. ML remains separate; MetaApi and native Android deferred.
