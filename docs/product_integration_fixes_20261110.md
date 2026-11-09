# Existing trading fixes in the multi-account workers — November 10, 2026

This work belongs to **8.6c.3c / 8.6e–f / 8.8c**, not a new phase. The original trading code was not discarded: `AccountController` subclasses `DemoController`, and `AccountNativeBroker` subclasses `NativeBroker`. Each account adds identity, policy, lease and fresh request-bound authorization around that shared code. However, inheritance alone did not prove correct integration. This session found and repaired four runtime gaps, a diagnostic helper defect and a readiness display defect.

## Repairs

1. **Manual positions:** product workers now use their verified account binding instead of expecting the old single-owner approval file. Manual exposure still consumes risk/margin. Unknown stops and foreign EA exposure remain blocked; channel management cannot adopt or modify manual tickets.
2. **Rejected EXTRA targeting:** an unexecuted short EXTRA is a new entry boundary, not an alias for its parent. Replies containing details or close/SL/TP instructions cannot modify the older trade when that EXTRA was rejected.
3. **New entries after closure:** an unsent standalone close with an unresolved reference no longer blocks the next independent entry after every prior attempted order has broker-verified closed history and a fresh snapshot confirms no positions or pending orders. Missing positions alone, uncertain sends, and compound close-before-entry instructions do not qualify.
4. **Burst authorization:** the shared 120-requests/minute credential counter could be exhausted by heartbeat, receipt and authorization traffic during an ordinary multi-message sequence. Persistent, transaction-serialized budgets now apply separately to each authenticated scope, still at 120/minute each. HMAC verification, nonce replay protection, scope/account ownership, lease checks and per-send authorization remain mandatory. Migration `worker_gateway.0004_requestbudget` was applied locally.
5. **Diagnostic startup:** the read-only acceptance probe now checks for an existing exact terminal process before calling MT5 initialize. Previously, that call could launch a stopped terminal without its protected startup credentials. Cleanup can now select one exact test account, and also refuses to launch a missing terminal.

6. **Readiness display:** the collector publishes positive integer stream IDs, but the account status reader discarded them because it expected strings. It now compares the actual integer IDs against reviewed routes and still rejects stale, future, failed or mismatched publisher observations.

No risk parameters, equity tiers, account lot overrides, SL policies, margin/group limits, or ML files were changed. No new `.env` variables are needed. The internal isolated gateway port is assigned by the test runner; it is not a deployment setting.

## Coverage of the earlier fixes

| Earlier fix family | Path retained by product workers | Evidence in this session |
|---|---|---|
| First eligible OPEN, provisional protection, later details, EXTRA/hedges | Shared controller/provisional/workflow and native groups | Product receipt-to-native regression; actual two-broker OPEN/EXTRA/details sequence |
| Consecutive and overlapping groups, frozen requests, deleted sources | Shared engine, entry context, group and ownership ledgers | Product sequences and native regression; actual Exness overlap, IC margin rejection |
| Close TP1, runner SL at actual entry, close TP2, numeric precision | Shared management execution, broker-price normalization and runner monitoring | Product regression with float-tail fills; actual closes and explicit SL/TP changes; actual entry-stop attempt was broker-distance blocked |
| Unsent quote refresh/retry, expired management, both allocations | Shared quote and management retry/unsent paths | Product receipt sequence plus historical native regression; no blind resend |
| Conditional closes at entry or better and price ranges | Shared conditional execution and existing publication deadline | Product test waits 50 seconds before the entry condition becomes true; reviewed-language regression |
| Pending orders/cancellation, restart deduplication | Shared pending engine behind account-bound adapter | Product adapter and native pending regression; no new actual pending-order fill claimed |
| Reconciliation, deposits/manual P&L, costs and history clocks | Shared account movement/history reconciliation | Account tests; closed test deals registered and original accounts reconciled read-only |
| Protection mismatch, uncertain outcomes, one-account isolation | Shared evidence and management gates plus per-account process/lease | Failure-injection tests and actual one-worker-at-a-time recovery without stopping its peer |
| Reviewed Telegram spelling/phrases and entry/close dependencies | Same parser/grammar used by AccountController | Historical reviewed-language suites rerun; this is not a replay certification of every old message |

Some old tests simulated a lost response **after** already writing fully verifiable broker results, but still expected a halt. Those fixtures now distinguish genuinely unconfirmed results from exact broker readback. Tests require no duplicate send in both cases and continued execution only after confirmation.

## Actual demo tests

All synthetic instructions were delivered through isolated product PostgreSQL databases, their own HTTPS gateway and account workers. They were not inserted into the real Telegram stream. Fresh terminals were cloned from the configured MT5 Base beneath the approved installation root. Existing approved broker policies were copied unchanged except for the isolated transport address and synthetic stream routing.

| Run | IC Markets | Exness | Result |
|---|---|---|---|
| Initial sequence and worker recovery | Two 0.02-lot allocations closed | Two 0.04-lot allocations closed | Both worker termination/recovery drills passed independently; customer disable/reactivate preserved the peer |
| First extended sequence | Two allocations closed; EXTRA margin-blocked | Four allocations closed | Exposed rejected-EXTRA retargeting and closed-account dependency bugs; failed acceptance, both ended flat |
| After linking fixes | Four allocations closed | Six entries; final close left one allocation | Exposed shared gateway quota exhaustion; exact test-only cleanup closed the residual position; failed acceptance |
| Final extended sequence | Four 0.02-lot allocations closed | Six 0.04-lot allocations closed | All 11 messages acknowledged by both workers; admitted trades closed and final read-only reconciliation showed zero positions/pending orders on both |

The final sequence was OPEN SELL → EXTRA SELL → later details → TP2 change → SL change → deliberately wrong-reference close → close TP1/move SL to entry → close TP2 → close original group → new BUY → close new group.

IC Markets' EXTRA remained rejected by **the existing margin limit**. Its later details and management messages correctly left the original pair untouched. Exness accepted EXTRA and confirmed the linked TP and SL changes. The explicit move-to-entry request encountered `P2_MANAGEMENT_STOP_DISTANCE` at the current quote; this did not pause the worker and subsequent closes/new entries succeeded. This is not proof of a successful real-broker break-even amendment. The successful precision/break-even case is covered in the injected-broker product sequence.

Across the four runs, broker-verified closed test evidence contains 24 IC Markets deal tickets and 36 Exness deal tickets: 12 and 18 allocations respectively. These were registered against the original exact demo identities for balance reconciliation. This includes the failed runs and cleanup, not just the successful run. Test trading consumed demo balance and is not a profitability experiment.

Private artifacts remain under `data/product_platform/acceptance/`:

- `acceptance_demo_20261109_185054_73310d`: initial sequence/recovery.
- `acceptance_demo_20261109_185615_d3fe4e`: reproduced linking/dependency failures.
- `acceptance_demo_20261109_190218_575309`: quota failure and verified cleanup.
- `acceptance_demo_20261109_190902_005ccb`: final passed sequence.

## Automated verification

- 408 tests passed: account adapters/controllers/receipts/runtime, Demo/Real injected paths, reconciliation/costs, terminal startup, full streams, management, precision/retry/expiry, pending, provisional, groups and manual exposure.
- 91 tests passed: historical reviewed language, execution isolation, conditional exits, re-entry, explicit stops and entry/quote checks. Includes one cleanup-scoping test.
- 40 PostgreSQL tests passed: gateway security, replay/concurrency, per-scope budgets and acceptance isolation.
- 65 PostgreSQL tests passed: native authorization, live receipt delivery, supervisor, host recovery and acceptance isolation.
- Nine focused helper tests passed: eight read-only preflight tests and the cleanup-scoping test (the latter is also in the 91-test run).
- Five readiness tests passed, including actual collector integer IDs and stale/future/mismatched routes.
- Schema drift check passed. Counts above overlap where suites were rerun; they are not a claimed distinct total.

This backend task did not change or re-test page layouts. Native and broker tests exercised the same services used by the panel rather than substituting a UI acknowledgement for broker execution.

## Operational handoff

The two original owner workers were temporarily stopped for isolated testing. Their settings and account intent were saved. The unrelated customer worker continued during the broker sequences. It had four open positions immediately before the explicitly approved final service reload; no test instruction targeted them.

The user explicitly approved a brief reload of all three demo workers and their shared gateway while retaining open positions. Runtime state and before/after protection checks are recorded privately. At 2026-11-09 19:26:33 UTC (November 10, 01:26 Dhaka), all three accounts reported **Listening for signals**, the host was SERVING and the publisher was COLLECTING. None was execution-paused. Before/after reload snapshots match exactly: four customer positions retained the same tickets, volumes, entry prices, SL and TP; owner accounts remained flat. Risk policy hashes and account lot overrides/revisions also match. This is current readiness, not a promise that every future message qualifies for an order.

Normal operation remains through **Accounts → account card → Activate automation / View connection / Signal history**, and **Operations** for owner status and recovery. No acceptance command is required for normal trading.

## Operator/test commands

From the project directory in PowerShell:

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_product_fix_parity test_p2_entry_dependencies test_p2_entry_linking test_p2_provisional test_p2_management_execution
.\web\.venv\Scripts\python.exe web/scripts/test_product.py worker_gateway operations.test_demo_acceptance_isolation
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_native_authorization operations.test_live_signals operations.test_account_supervisor operations.test_managed_host_recovery operations.test_activity_clock
```

`PYTHONPATH` makes the source and shared test fixtures importable in that terminal. These commands do not place broker orders. Run product DB suites sequentially. Expected output: `OK`, not just a process that starts.

Migration on another deployment, before starting upgraded services:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate worker_gateway --noinput
```

The following is **order-enabled demo acceptance**, not a routine start command. It requires the selected two owner demo workers stopped and their accounts flat; it preserves other accounts and uses isolated product records:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe' --test-recovery
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe' --full-sequence
```

Final success requires all admitted test attempts CLOSED, broker reconciliation with zero remaining exposure, and process exit zero. A login or delivery acknowledgement alone is insufficient. A failure retains private evidence and any terminal with unverified exposure. `close_demo_acceptance_positions.py --run RUN_NAME --account TEST_ACCOUNT_UUID` can close only broker-verified orders belonging to that isolated run; it requires the native venv and an already running exact demo terminal. After verified closure, `web/manage.py product_demo_test_evidence --owner platformowner --run RUN_NAME` registers those closed deals for the original-account reconciliation. Never delete ledgers or reset risk settings to make a test pass.

## Still left

- **Local PC, 8.6c.3c / 8.6e–f / 8.8c:** actual pending-order lifecycle and successful broker-valid break-even amendment coverage remain; broad injected tests already pass. Longer reconnect/uncertain-outcome acceptance is separate from the successful process recovery drills.
- **Local PC, 8.5e / 2.1–2.2:** complete missing-history attribution and the retained Telegram operational-day/message audit. This session verifies code integration and controlled sequences, not every historical message's execution.
- **Local PC, 8.6g:** sustained busy-market capacity and latency measurements; no 100–300-account capacity claim from these demo tests.
- **Live server, 8.7c–f / 8.8d–e:** chosen-host security, service identity, deployment, reboot/recovery, backups, alerts and capacity acceptance.
- **Payment + email, 8.4d/g / 8.3g:** production Whop/crypto, billing scheduling and production sender/delivery after domain/hosting.

ML remains with the other chat. MetaApi and native Android remain deferred.
