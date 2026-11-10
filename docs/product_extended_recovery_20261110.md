# November 10 — extended outage and uncertain-response acceptance

This continues existing **8.6e–f / 8.8c**. It adds no product phase or risk-policy change. ML, lot rules and live-money trading are unchanged. The owner's planned account deletion and clean MT5 setup remain for tonight; no account, saved credential or terminal installation was deleted here.

## What was implemented

- **Fixed an actual long-outage recovery defect:** confirmed gateway failures were consuming the three-attempt crash budget, leaving accounts stopped after the gateway returned. They now wait 60 seconds between read-only recovery attempts without consuming that separate budget. Unknown crashes retain their existing bounded policy. Every relaunch still requires reconciliation, unchanged authorization and a new lease; ambiguous broker effects are not bypassed.
- **Accurate account status:** `Waiting for gateway` distinguishes that retry state, and a live worker with controller mode `WAITING_FOR_MT5` now displays `Waiting for MT5`, not `Listening for signals`.
- A bounded **90- or 180-second isolated gateway outage** option for the existing two-broker acceptance runner. This option requires `--setup-only`; it cannot silently become an order-placement scenario.
- Recovery proof requires the exact account, current lease epoch, a RUNNING report without error and a fresh heartbeat after gateway restoration. Stale, future-dated, wrong-account and wrong-epoch reports cannot count as recovery.
- No-order proof compares native attempts, gateway grant/delivery counts and actual broker flatness. A success label alone is not execution evidence.
- Full product receipt/controller/native regression sequences for lost SL/TP and close responses, duplicate deliveries, uncertain sends, a three-minute broker-read outage and a manual full allocation close during the outage. Both simulated demo and real identities use the same code. No real-money orders are involved.

No production trading strategy or risk behavior was changed. Production recovery/status handling was repaired, alongside acceptance automation and integration coverage.

## Tests

- Six new full-sequence tests passed in 10.626 seconds.
- Broader controller/pending/runtime/management regression: **91 tests passed in 54.685 seconds** (includes the six above and the initial two gateway-proof predicates).
- Final gateway-proof predicates: **three tests passed**, including the additional no-order evidence test. These counts overlap.
- **54 isolated PostgreSQL supervisor/recovery/status tests passed in 7.063 seconds**, including extended known-outage waiting, unknown-effect refusal and operator Stop precedence.

What the sequences establish:

1. A broker-applied SL/TP update with a lost reply is reconciled, not sent again. The same holds for confirmed closes. Later fresh signals continue.
2. A send with no provable effect remains uncertain, including after expiry. It is not relabeled as unsent and retried. Existing positions are preserved and further execution stays blocked pending proof.
3. During a simulated 183.6-second broker-read outage, no extra entries are sent. A manually closed full allocation is recognized after reconnect; fresh SL-to-entry and TP2-close instructions target the survivor, and the next signal works.

## Actual broker acceptance

The first 180-second isolated gateway outage reproduced the crash-budget defect on both brokers: three restart attempts were exhausted and the test timed out. No orders were sent. After the fix, the repeated 180-second outage **passed on Exness and IC Markets**. Both workers returned with authenticated lease epoch 2, unchanged native attempts and gateway grant/delivery counts, and verified flat broker accounts. The setup-only runner then stopped its own test workers cleanly. No demo balance was spent by these tests.

Private evidence: `data/product_platform/acceptance/extended_gateway_actual_20261110.log` (failed reproduction), `extended_gateway_fixed_actual_20261110.log` (passed repeat), `extended_recovery_regression_20261110.log`, `extended_supervisor_final_20261110.log`, and the isolated run `acceptance_demo_20261110_115450_82ddb3`.

**Loaded and verified at 18:02:13 Dhaka:** the original owner workers were reconciled, the customer worker was stopped gracefully, and the old host exited normally. A new managed host and all three original workers started with the tested supervisor code. All three reported **Listening for signals**; publisher alive, zero open positions and zero pending orders. Risk-policy hashes and every account's lot overrides/revisions matched the pre-test snapshot. No account records or terminal installations were removed. The independent customer worker continued through the isolated tests and paused only for this final host reload; it had no open positions at that check.

A gateway outage is a loss of the software's control connection, **not** proof of a broker's internet/server disconnection. Broker-read interruption and uncertain native results above are injected tests, not actual network manipulation. This turn adds actual longer-gateway recovery evidence; it does not claim a new actual SL-to-entry trade test.

## Panel use and optional operator commands

Normal status checks stay in [Accounts](http://127.0.0.1:8000/accounts/), with Signal history and Reports for each account. Customers' accounts are inspected from the explicit customer/fleet views. No new user button is required for these developer acceptance tests. Existing activation/recovery controls and their command equivalents remain unchanged.

From the repository in VS Code/PowerShell, the following tests send no broker orders. `PYTHONPATH` makes the source and test fixtures importable:

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_product_failure_sequences test_p2_product_pending_sequences test_p2_monitor_transient_recovery test_p2_account_runtime test_p2_management_execution test_p2_management_retry test_demo_gateway_recovery
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_account_auto_recovery operations.test_activity_clock
```

Expected result: `OK`. The next command is a bounded isolated **demo setup/recovery test**, not a normal startup command. Its source owner accounts must first be flat and their original workers stopped. It temporarily interrupts only the acceptance gateway, never the whole PC's network. Reconcile and restore the original workers afterward using the documented owner controls.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --setup-only --gateway-outage-seconds 180
```

`90` is the other allowed nonzero duration. The `--run-demo` flag authorizes this isolated demo harness; `--setup-only` returns before any signal publication. The implementation also checks unchanged attempt/grant/delivery evidence and broker flatness. No new `.env` variables or migrations are required; existing Exness and IC Markets examples stay intact.

## Remaining plan

**Local PC:** favorable-price actual SL-to-entry, broker/network disconnection and uncertain native-result acceptance, fresh-terminal retry verification (**8.6e–f / 8.8c**); historical attribution and message/trading-day audit (**8.5e / 2.1–2.2**); representative sustained capacity (**8.6g**). Partial manual volume reductions still require reconciliation. Clean account onboarding is reserved for the owner's planned manual test; this run does not replace it.

**Live server — 8.7c–f / 8.8d–e:** chosen Windows host/domain, deployment identity, network/security, backups, alerts and deployed recovery/load testing.

**Payment + email — 8.4d/g / 8.3g:** Whop/crypto production integration, billing scheduling and production sender/delivery acceptance after hosting/domain. ML remains separate; MetaApi and native Android are deferred.
