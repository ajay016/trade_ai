# Pending-order integration and recovery â€” November 10, 2026

Work belongs to existing **8.6c.3c / 8.6eâ€“f / 8.8c**, with measurement evidence for **8.6g**. No new phase, risk-policy change, environment variable or ML work.

## Implemented

- Fixed shared `NativeBroker.cancel`: a lost cancellation response now triggers bounded read-only broker evidence checks. Exact verified canceled/expired history or an exact verified racing fill allows continuation. Uncertain/PENDING evidence still raises `P2_DEMO_CANCEL_UNCONFIRMED`; the durable cancellation marker prevents resending REMOVE. Demo and Real account adapters reuse this same method; no real-money orders were sent.
- Added product receipt â†’ account session â†’ controller â†’ native-grant regression for pending placement, duplicate receipt, wrong-target cancellation, both allocations, fill, overlapping market trade, TP1 close/SL-to-entry/TP2 close, expiry, process/session reconstruction and lost cancellation response. Rules/digests remain fixed throughout.
- Added opt-in `--pending-sequence` to the isolated demo runner. It checks both pending tickets before and after one-worker-at-a-time recovery, checks wrong-reference cancellation isolation, verifies cancellation/history, then tests the next market pair. It waits at most 60 seconds for a favorable executable quote before attempting break-even. It records CONFIRMED versus NOT_CONFIRMED from actual remaining position identity and SL, not from message acknowledgement. A successful pending/cancel run does not by itself certify break-even.
- Added opt-in read-only exposure/quote inspection to the demo probe. It preserves ACCOUNT_NOT_FLAT while exposing quote freshness, exact position protection and broker stop/freeze distances. It never starts a missing terminal or sends orders.
- A failed bounded scenario attempts cleanup only through its own receipt targets. Unknown exposure is retained with evidence rather than claiming flatness or deleting a ledger.

## Tests and findings

The new lost-response product test initially failed with `P2_DEMO_SHADOW_FAILED`: the broker had canceled the pending order, but the exception escaped before evidence readback. The shared cancellation repair removes that unnecessary halt. A separate test preserves a verified racing fill rather than closing it to manufacture cancellation. Genuinely unconfirmed cancellation remains blocked and never blindly retried.

Final regression: **119 native/product-message/adapter tests passed** in 147.318 seconds and **67 isolated PostgreSQL product tests passed** in 22.713 seconds. The latter covers authorization, live receipt delivery, supervisor/recovery and acceptance isolation. Python compilation and diff whitespace checks passed. Earlier focused runs: 82 pending/native/adapter tests passed before adding restart/lost-response coverage; the expanded suite exposed the defect; 45 focused tests then passed after the repair. These are not additive distinct totals.

No browser layout was changed or tested in this backend task. Normal operation remains **Accounts â†’ View connection / Signal history**, with owner status/recovery under **Operations**.

## Actual broker and runtime observations

At 01:45 Dhaka on November 10 (approximately), read-only inspection found one open position on **each** of the three operating demo accounts and no pending orders. The isolated order runner requires its selected accounts to be flat and their source workers stopped. It was not run against those occupied identities. No test orders, closures, risk changes or worker restarts were performed this turn. The new native cancellation code is saved and tested but is not loaded by the already running worker processes; load it at the next coordinated reload/test window.

At 01:53:43 Dhaka all three workers still reported **Listening for signals**, with the same process IDs as before this turn. The shared host and publisher remained healthy. These observations are time-specific and do not promise admission of every future signal.

**8.6g resource observation:** November 10, 01:48:11â€“01:53:11 Dhaka; 300 seconds, 15-second sampling slots. All 20/20 slots captured; zero failures/missing slots. Four MT5 terminal processes were observed, including one unregistered/isolated terminal. The three managed terminal process identities remained unchanged; the fourth process changed once. Combined terminal RSS peaked at 497,946,624 bytes (~475 MiB), machine-normalized sampled CPU peaked at 12.881%, sampled p95 10.609%. Minimum available RAM was 10,912,059,392 bytes. Actual probe intervals totaled 55.37 seconds across the window: this is sampled, not continuous CPU recording. Concurrent regression tests were running on the PC. This does not establish production server capacity.

Saved last-day dispatch summary at inspection: 461 deliveries, 30 native entry-attempt timing samples, p50 2,192.8 ms and p95 3,946.6 ms from receipt to first native attempt. This is not signal-publication-to-fill latency or a controlled stress benchmark. Four in-flight deliveries at the first summary were complete on the follow-up query; no unfinished last-day deliveries remained at that later check.

Private evidence: `data/product_platform/acceptance/pending_*_20261110.log`, resource observation `8c792d28-082c-48b0-b990-8cf13cab5ccf`, and before/after snapshots in `acceptance/recovery_20261108/`. Private account evidence stays local.

## Commands

Normal customer operation requires no test command. In VS Code, open the project folder; use its native venv for native tests and web venv for product tests. PowerShell:

```powershell
cd 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_product_pending_sequences test_p2_pending_native test_p2_pending_sequences test_p2_account_adapter test_demo_pending_acceptance test_demo_acceptance_probe
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_demo_pending_acceptance operations.test_demo_acceptance_isolation operations.test_native_authorization operations.test_live_signals operations.test_account_supervisor operations.test_managed_host_recovery
```

PYTHONPATH makes source and test fixtures importable in this terminal. These commands use injected broker effects/isolated PostgreSQL, not orders. Run product DB suites one at a time. Success is `OK`; a test failure is not acceptance.

Only during an authorized flat/stopped-owner-account test window, the following command is **order-enabled on the two enrolled demo identities**, with a separate database/gateway and cloned terminal folders:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --base-terminal 'E:\Software\MetaTrader5 Apps\MT5 Base\terminal64.exe' --pending-sequence
```

It does not force favorable market movement or change lot/margin/SL rules to obtain a pass. Inspect recorded break-even evidence separately from pending cancellation/recovery. It is not a normal trading start command. No migration or new `.env` values are required.

## Remaining original phases

**Local PC:** actual pending-order placement/cancellation/recovery run and natural fill lifecycle, successful broker-valid break-even amendment and longer disconnect/uncertain-outcome acceptance (8.6c.3c / 8.6eâ€“f / 8.8c); missing-history attribution (8.5e), trading-day/message audit (2.1â€“2.2), sustained controlled load/capacity measurements (8.6g). The new cancellation fix needs a coordinated worker reload. The live-order test is waiting for the selected accounts to be flat, not for another implementation phase.

**Live server:** selected-host deployment/security/identity, reboot/logoff/recovery, backups, alerts and deployed load acceptance (8.7câ€“f / 8.8dâ€“e).

**Payment + email:** production Whop/crypto, billing scheduling and sender/delivery acceptance after domain and hosting (8.4d/g / 8.3g).

ML remains separate; MetaApi/native Android remain deferred.
