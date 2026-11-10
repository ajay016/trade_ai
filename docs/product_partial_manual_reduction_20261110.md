# Partial manual reductions — November 10, 2026

Existing phases: **8.6e–f / 8.8c**, with report correction under **8.5e**. No new product phase.

## Repair

Previously, the native adapter required every open position to retain its original volume. A legitimate manual partial close therefore looked like unresolved exposure. The adapter now proves the original full opening deal, all closing deals and the positive remaining position volume against the same account/position identity. The original order request remains immutable.

Management, workflow targeting and risk/margin reservation use the verified remaining volume. A rejected/unsent management retry may refresh only a proven volume reduction; ticket, direction, entry and protection must still match. Accepted conditional closes retain their original entry target and deadline, then close only the remainder. Missing/conflicting history, increased volume and uncertain opening partial fills are not treated as safe reductions.

Reports show a verified partial exit as **open**, not completed or unexplained. Final trade profit is calculated only after all original volume is closed; individual realized deal accounting remains available.

## Verification

- Native/product tests cover repeated reductions, restart, repeated receipts, overlapping OPEN/EXTRA, later details, SL-to-entry, target-specific closes, rejected stop retries, conditional closes, lost close acknowledgements, malformed evidence and increased volume. Both demo and simulated real-account identities use the same implementation; no real-money orders were sent.
- Reporting tests cover partial/open/final states, unchanged imports and a remainder that conflicts with history.
- A regression test inherited a different starting SL but asserted a hard-coded value. It now checks preservation of the actual original stops. This was a test defect, not a changed stop policy.
- Actual Exness owner demo: at 17:36:43 UTC, one 0.03-lot allocation was reduced by 0.01 to **0.02 lot**. Broker confirmed one closing deal, with **USD -0.01** realized net. Existing SL/TP were preserved. The worker recognized the history and remained running, with 24 original entry attempts and no new entry.
- Restart then recovered the exact remainder without a duplicate entry. The remaining TP1 volume subsequently hit broker TP naturally. This exposed a second bug: TP completion recognized only a single closing deal. Repaired final-deal TP recognition (including missing-time/tied-deal negative tests). After tested reload, the owner Exness worker automatically moved TP2 SL to its **4017.748** entry, confirmed by broker retcode 10009. TP2 TP remained **4000**; original entry attempts remained 24. This is actual demo evidence, not just a simulation.
- Other accounts also completed TP1 during testing. Their existing runner protection continued; the customer runner was subsequently observed closed. Those executions are separate from the single intentional USD -0.01 manual-reduction test.
- IC Markets' current positions are 0.01 lot, the minimum allowed; a valid partial close cannot leave a positive broker-sized remainder. Lot rules were not increased to manufacture a test.

Tests: **14 focused partial-reduction scenarios**, **141 + 113 + 62 controller/native/management regression executions**, **23 reporting tests**, and **3 demo-test sizing predicates** passed. The suites overlap; these numbers are not a unique-test total. The 113-test suite passed again after fixing its inherited starting-SL assertion. The same actual demo test command was rejected before submission after the allocation closed; it did not resend.

Final check November 10, 23:44:31 Dhaka: all three demo workers are Listening for signals with the tested fixes loaded; publisher alive. Broker check at 23:43 showed all accounts flat with zero pending orders. Risk-policy hashes and per-account lot overrides/revisions match the pre-test snapshot. Entry-attempt counts stayed 24 Exness, 16 IC Markets, 32 customer: no duplicate entries. No new environment variables or migrations. ML unchanged. Final reload/recovery evidence is recorded in the current project handoff and private acceptance snapshots. Broker account/ticket details stay under ignored `data/product_platform/acceptance/`.

## Operator use

Normal operation remains in **Accounts → account → status / Signal history / Reports**. A manual reduction in MT5 is detected automatically by the worker. There is no new daily command or environment setting. A closed portion is never automatically reopened to restore the original volume.

Developer checks from the project directory:

```powershell
$env:PYTHONPATH='src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest test_p2_partial_manual test_demo_manual_reduction
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting.test_outcomes
```

`PYTHONPATH` adds the local source/test helper directories for that terminal. These tests use simulated brokers and an isolated PostgreSQL database, not customer orders.

Explicit demo acceptance helper (not a normal trading command):

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_manual_reduction.py --run-demo --account ACCOUNT_UUID --position EXACT_POSITION_ID --reduce-lots 0.01 --request-id NEW_UUID
```

This **sends one demo closing order** after exact account/history/volume checks. It requires an already-running, verified demo terminal and a ledger-owned open allocation. It preserves a positive remainder and SL/TP. A durable attempt prevents reuse of the request ID; an uncertain result is inspected, never resent. Never change the request ID merely to retry an uncertain result.

## Left

- **Local PC, 8.6e–f / 8.8c:** broker-server/internet outage acceptance and deliberately uncertain native-order-response acceptance; IC Markets partial-close evidence when normal configured sizing yields a position larger than its minimum lot.
- **Local PC, 8.5e / 2.1–2.2:** unresolved legacy reporting evidence and retained channel-message/trading-day audit.
- **Local PC, 8.6g:** representative sustained busy-market capacity and dispatch-delay measurements.
- **Live server, 8.7c–f / 8.8d–e:** selected Windows host, deployment/security/backup/reboot/recovery and load acceptance.
- **Payment + email, 8.4d/g / 8.3g:** Whop/crypto production acceptance and production email/billing scheduling after host/domain selection.

Risk settings, recommended/custom lot rules and ML are unchanged. No migration or `.env.example` variable is needed.
