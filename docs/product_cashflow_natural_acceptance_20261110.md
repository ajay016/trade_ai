# November 10 — manual trading, cashflow and natural-fill recovery

This continuation advances existing **8.6e–f / 8.8c**. Risk limits, account lot rules, the initial message-processing deadline and ML are unchanged. It does not create a new product phase.

## Implemented and tested

- Product workers automatically account for verified MT5 balance deposits/withdrawals while running. The operation must have explicit zero magic/order/position fields and must reconcile exactly against complete, immutable broker history. Missing history, unexplained amounts, unknown EA activity and ownership conflicts still block. Cashflow is separate from trading profit/loss; original balance anchors and accumulated losses are not reset.
- Product snapshots check history even when net balance change is zero. Offsetting manual wins/losses must not conceal gross realized losses.
- Existing manual positions remain separate from bot-owned positions. Their known stop risk and margin participate in the existing checks. A manual position without a known SL can block a new entry; it is not automatically closed or given a stop. Channel management does not adopt manual positions.
- Full manual closure of bot allocations is recognized through broker closing deals, including magic-zero manual exits. A following SL-to-entry, close or new signal still works in the tests. Missing position data alone is not closure proof. Partial manual volume reductions remain a reconciliation case; this continuation does not claim arbitrary manual modification support.
- First-time terminal IPC timeout now gets one retry against the same running executable. The retry does not blindly reapply startup credentials and still verifies terminal path, account identity and mode. Rejected credentials and a stopped process are not retried as success.
- The optional profiled-worker launcher preserves the worker's exit status. The standard `cProfile` command swallowed `SystemExit(1)` in the acceptance run, preventing the supervisor from recognizing a failed child. Ordinary unprofiled product launches did not use that wrapper.
- The natural-pending acceptance runner requires verified post-outage runtime heartbeats and leases before new management instructions. It attempts both exact-target cancellation and closure on cleanup and requires broker flatness, rather than treating a delivery acknowledgement as execution proof.

## Tests and evidence

- 227 native/controller/product regressions passed in 234.493 seconds after the cashflow change.
- 81 isolated PostgreSQL product tests passed: enrollment, existing terminal identity and supervisor/recovery launch behavior.
- 18 pending/restart and acceptance predicate tests passed, including simulated demo and real account identities. A stale queued instruction stays rejected after restart; a fresh instruction can manage the original naturally filled pending group, close it and accept the next signal.
- 22 runtime/profile/predicate tests passed; seven final cleanup/profile predicates passed. Suites overlap and should not be added as a count of unique tests.
- Final documented focused command passed **28 tests in 25.149 seconds** after all edits; this overlaps the suites above. A first restricted run could not create/remove temporary files and was rerun successfully with normal temporary-directory access.
- No real-money orders or actual withdrawals/deposits were performed. Cashflow and manual lifecycle checks used injected broker data. No UI changes or new browser review are claimed.

Private records stay in `data/product_platform/acceptance/`: `cashflow_natural_final_regression_20261110.log`, `worker_profile_enrollment_final_20261110.log`, `pending_restart_fresh_final_20261110.log`, `profile_runtime_final_20261110.log`, and the natural-pending run logs.

Actual broker observations:

1. Fresh IC Markets profile returned an initial IPC connection failure, while its terminal journal subsequently confirmed login and synchronization. No order was sent. This prompted the bounded first-attach retry.
2. SELL-limit pairs were accepted on both brokers, but did not fill in the bounded observation. The profiling exit-status bug prevented automatic test-worker recovery after gateway interruption. Both pairs were subsequently canceled through their exact test receipt; broker flatness was verified. P&L: zero.
3. BUY-limit pairs filled naturally on both brokers, two allocations each. Both workers recovered automatically with new lease epochs after a 30-second isolated gateway outage, without duplicate orders. A management receipt published before recovery completed was correctly rejected by the unchanged timing/session checks. Fresh exact-reference closes succeeded on all four positions. Realized demo P&L was **Exness -$16.74; IC Markets -$5.11**. This is execution evidence, not a profitability claim.

4. The corrected-readiness BUY-limit run again filled both allocations on each broker naturally. Both workers recovered with lease epoch 2 after the isolated gateway outage; order identities stayed unchanged. No suitable simultaneous favorable quote occurred during the 180-second observation, so no SL-to-entry success is claimed. Exact-reference closes confirmed all four positions closed. Realized demo P&L: **Exness -$11.38; IC Markets -$4.02**.

**Total actual demo P&L for this continuation: Exness -$28.12; IC Markets -$9.13; combined -$37.25.** These tests exercise order execution and recovery, not a trading strategy's returns. The customer account was not used for test orders.

Closed test evidence was imported through the existing verified-evidence service before read-only reconciliation of the original workers. At **16:26:42 Dhaka on November 10**, all three original account workers reported **Listening for signals**, the host was SERVING and the publisher was alive. The final broker check found all three accounts flat with zero pending orders. Saved risk-policy hashes and account lot overrides/revisions exactly matched the pre-test snapshot. The customer worker was reloaded without closing or modifying any positions (it was flat at the pre-reload check).

The bounded fresh-terminal retry has automated test coverage; the new retry itself was not rerun against a newly created broker terminal in this continuation. The successful broker runs reused verified existing terminals. Actual favorable-price SL-to-entry remains outstanding rather than being inferred from simulated tests.

## Normal panel use

Use [Accounts](http://127.0.0.1:8000/accounts/) for each account's status, Signal history and Reports. A manual close should appear as a broker-observed close; a withdrawal is cashflow, not trading loss. The account's new equity is used by the existing sizing and entry checks. Unknown evidence remains visible as a recovery/reconciliation reason.

Owner **Close all** is a distinct explicit action that includes manual exposure. Routine channel closes and stopping a worker do not mean Close all.

No new `.env` values or migrations are required. Existing Exness and IC Markets configuration examples are preserved. Startup and panel-control instructions remain in [product_project_start_commands.md](product_project_start_commands.md).

## Optional operator verification commands

From the repository in VS Code/PowerShell, `PYTHONPATH` makes source and test fixtures importable:

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_product_cashflow test_p2_product_pending_sequences test_p2_worker_profile test_demo_natural_pending_acceptance
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_enrollment operations.test_existing_enrollment operations.test_account_supervisor
```

Expected result: `OK`. These commands do not send broker orders. Product tests use the separate local PostgreSQL test cluster, not the operational database.

The following is an order-enabled **demo acceptance test**, not a startup command. It requires the two approved owner demo accounts flat and their normal workers stopped. The separate customer worker is not included. It leaves owner restoration as a separate verified operation:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --natural-pending --natural-side BUY
```

`--natural-side SELL` selects a SELL-limit test instead. Each run places at most one pending pair per broker using unchanged lot/risk checks, interrupts only its isolated gateway for 30 seconds, waits up to 180 seconds after recovery for market evidence, then cancels/closes its exact test receipt. A successful cleanup does **not** imply a natural fill or successful entry stop; inspect the explicit coverage fields. Test trades can lose demo balance. Closed test deals must be registered with the existing `product_demo_test_evidence` command before reconciling/restoring the original workers.

## Remaining categories

**Local PC:** favorable-price SL-to-entry broker evidence, longer broker/network outages and uncertain-result acceptance, and fresh-terminal retry verification (**8.6e–f / 8.8c**); historical missing/unknown trade attribution and trading-day/message audit (**8.5e / 2.1–2.2**); sustained representative terminal capacity/dispatch measurements (**8.6g**). Partial manual volume changes remain outside the verified full-close path. Gateway interruption is not proof of every broker/network outage.

**Live server — 8.7c–f / 8.8d–e:** selected Windows host/domain, service identity, TLS/private networking, backups/restore, alerts and deployed reboot/logoff/load acceptance.

**Payment + email — 8.4d/g / 8.3g:** Whop/crypto production integration and acceptance, billing scheduling, and production sender/delivery setup after hosting/domain. ML remains with the other chat; MetaApi and native Android remain deferred.
