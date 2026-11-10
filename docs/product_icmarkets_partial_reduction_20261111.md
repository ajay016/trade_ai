# IC Markets partial-reduction acceptance — November 11, 2026

Existing phases **8.6e–f / 8.8c**, with reporting regression under **8.5e**. No new product phase.

## Scope and implementation

Added an opt-in isolated acceptance scenario to the existing demo runner. It opens a pair through the actual product receipt/worker/gateway/native-order path, reduces exactly 0.01 lot from the first allocation using the existing guarded manual-reduction helper, rejects replay of that same manual request, kills the isolated worker and waits for automatic recovery. It verifies the two original position IDs, original immutable request volumes, actual remaining volumes, prices and SL/TP. Wrong-target close messages must leave both positions untouched. Correct TP1/TP2 closes must settle only the remaining volumes. A subsequent signal must open exactly one new pair, which is then closed.

The test is limited to one enrolled owner demo broker at a time, with its original worker stopped and account flat. Other operational accounts continue. Synthetic receipts are confined to a disposable database. No real-money orders, risk-policy edits or ML changes are permitted by this scenario.

Runtime partial-reduction handling was already implemented; this continuation supplies actual IC Markets evidence and reusable acceptance coverage. No operational runtime fix was required. The independent broker-history auditor did need a repair: partial reductions have multiple closing deals and no single aggregate `close` timestamp. It now reads through the audit instant while the original worker is stopped and the account is flat, verifies the exact complete deal set and detects any extra strategy entry. A missing partial closing deal remains a failure.

## Automated checks

- 23 focused partial/native/product/remainder-sizing/history-audit tests passed.
- 23 reporting tests passed on the isolated PostgreSQL test database, including partial/open/completed trade handling.
- The new predicate rejects extra/duplicate/missing positions, changed tickets, wrong remaining volume, altered peer volume and changed entry/SL/TP.

## Actual broker results

Run `acceptance_demo_20261110_193905_ed0a7b`, November 11 Dhaka (November 10 UTC), completed with exit 0.

| Check | Actual IC Markets result |
|---|---|
| Initial signal pair | Two 0.02-lot SELL allocations under unchanged equity rules |
| Manual reduction of allocation one | 0.02 → 0.01, broker confirmed; SL/TP unchanged; partial realized net +USD 0.07 |
| Same manual request repeated | Rejected from its durable existing attempt; no second reduction |
| Worker forcibly terminated and recovered | Same positions and original entry requests; 0.01 remainder and untouched 0.02 peer; no replacement entry |
| Wrong-target close | No position changed |
| Correct TP1/TP2 closes | Closed the remaining volumes and settled both allocations |
| Subsequent independent signal | One new BUY pair admitted and closed correctly |
| Independent broker-history audit | Four expected = four actual entries; nine exact broker deals; zero duplicates |
| Test P/L | **USD -2.42 total**, including the partial-close result |
| Final test exposure | Zero positions and zero pending orders |

The initial audit failed on the missing single-close timestamp; it was repaired and successfully rerun against the same retained broker evidence without repeating the trading sequence. Ten audit/sizing/remainder predicate tests passed after this repair, including multi-deal partial-exit and missing-deal rejection cases. These overlap the earlier focused tests and are not added as unique-test totals.

Private `result.json` records each receipt and recovery outcome; the workspace `history-audit.json` contains independently read broker totals. The manual-close proof and exact broker tickets remain under ignored local acceptance files. Verified closed-test evidence was registered against the original account so its balance change reconciles normally; no ledger or halt was deleted.

Both unrelated Exness workers retained their original process IDs and kept listening during this test. The original IC Markets worker was the only operational worker stopped. The unrelated customer positions were not closed. A successful isolated sequence does not complete the separate historical audit, physical network outage or sustained capacity acceptance.

Final check November 11 **01:43:17 Dhaka**: all three normal workers Listening, publisher alive. Both owner accounts flat, all accounts have zero pending orders. The customer's two positions and their SL/TP are exactly preserved; both Exness worker PIDs are unchanged. Saved risk-policy hashes and per-account lot rules/revisions match the pre-test snapshot. Private verification: `ic_partial_final_proof.json`.

## Operator use and test commands

Normal operation remains **Accounts → status / Signal history / Reports**. Manual partial reductions are detected automatically; the closed portion is not reopened. No new daily command or environment variable is needed.

Developer regression checks, from the project directory:

```powershell
$env:PYTHONPATH='src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest test_demo_manual_reduction test_p2_partial_manual test_demo_history_check
.\web\.venv\Scripts\python.exe web/scripts/test_product.py reporting.test_outcomes
```

`PYTHONPATH` adds project modules and test helpers for this PowerShell session. These commands use fixtures/disposable data and send no broker orders. `OK` confirms the suite passed.

The following opt-in acceptance **sends demo trades** and temporarily interrupts the isolated test worker. First stop only the enrolled source owner worker and verify flatness. Current configured sizing must allow a broker-sized positive remainder; never increase risk/lot rules to force a test.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --partial-reduction --acceptance-broker "IC Markets"
```

After success, independently audit the exact broker deals, register only verified closed-test evidence, reconcile the original worker and restore its prior running intent. Preserve the private run directory. A timeout or unexpected natural close does not prove the intended recovery scenario passed; verify exposure before any retry.

## Remaining work

- **Local PC — 8.6e–f / 8.8c:** physical extended broker/network-disconnect acceptance remains. Native-read injection, terminal restart and gateway outage tests are separate evidence; a selective firewall test needs suitable Windows permissions. Unknown/conflicting broker evidence must still remain unresolved rather than trigger a blind duplicate send.
- **Local PC — 8.5e / 2.1–2.2 / 8.6g:** remaining historical attribution, retained Telegram-message/trading-day audit and representative sustained resource/dispatch-capacity measurement.
- **Live server — 8.7c–f / 8.8d–e:** deployment, service permissions, security, backup/restore, reboot recovery and deployed capacity acceptance.
- **Payment + email — 8.4d/g / 8.3g:** production Whop/crypto, domain/hosting-dependent scheduling and email verification.

No environment variables or migrations were added. Existing broker examples and ML remain unchanged.
