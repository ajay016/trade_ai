# Phase 8.6e–f / 8.8c — lost pending-order replies

## Implementation

The native adapter now saves the exact pending request before calling MT5. If the reply disappears, it searches current orders and broker-adjusted order history for one matching correlation, side, symbol, volume, protection, expiry and submission time. The existing pending/fill/history checks must then confirm its actual state. Recovery never submits a replacement merely because the reply is missing.

Both allocations, later fills, repeated reconciliation and worker restart use the original tickets. Missing history, conflicting matches, altered protection, partial/unknown evidence and legacy attempts without the saved contract remain unresolved; they are not blindly retried. Demo and real account identities share this code. Real-money orders were not tested or sent.

The tests exposed two timing gaps, also repaired:
- If allocation one fills before allocation two and the existing exposure check refuses the second, retain the protected first trade and explicitly record the second as unsent. Do not halt or weaken the risk check.
- If a pending order is conclusively canceled, expired or closed before reply recovery, settle that result and preserve/cancel any surviving allocation correctly. Later reconciliation must not recreate a halt for the already-proven terminal outcome.

## Automated results

Final combined regression command: **129 tests passed**. It covers lost and empty replies, both allocations, delayed history, immediate fills, cancellation/expiry races, repeated reconciliation, consecutive signals, wrong targets, pending fills followed by TP1 close/SL-to-entry/TP2 close, partial manual reductions, and existing open-recovery behavior. Product sequences use both demo and simulated real identities; this is not actual live-account acceptance. An additional 52 disposable-PostgreSQL supervisor/recovery tests passed earlier in this turn. Overlapping focused reruns are not added to these totals.

An unprivileged rerun initially failed because Windows denied writes to the redirected temporary directory. The same tests passed with normal writable temporary files; this was an execution-environment failure, not suppressed test failures.

## Actual demo acceptance

Both Exness and IC Markets actual sequences and independent broker-history audits have now passed. The original IC Markets funding blocker below was resolved by the owner top-up; see the follow-up results. The test deliberately hides the returned native response **after MT5 processes the request**. Private diagnostic replies are not available to runtime recovery.

The initial two-broker run recovered two Exness pending placements and canceled both, including a hidden cancellation response. IC Markets sent no order: its USD 38.25 equity failed the unchanged combined-margin check. This is a blocked acceptance result, not a passed IC Markets test. The owner was asked to replenish demo funds; no lot or risk setting was changed.

A first single-broker retry exposed a test-harness assumption that two delivery acknowledgements must exist. That harness count was changed to the actual participating account count. Its two Exness pending orders were canceled and flatness independently verified before another run. This timeout is retained as a failed test attempt, not reported as a pass.

Before isolated testing, the owner explicitly approved closing four existing owner demo positions and then an additional Exness position that arrived before worker shutdown. These five closes are separate from the pending-order test. Customer positions were not closed, and no global Close all command was used. The scoped test-close helper initially rejected IC Markets' unsupported FOK fill policy before sending; it then used the broker-advertised IOC policy. Operational close code was not changed by that helper correction.

### Broker results and retained evidence

| Actual check | Exness | IC Markets |
|---|---|---|
| Both pending placement replies withheld | Recovered original tickets | Recovered original tickets after top-up |
| Forced worker exit/recovery with orders resting | Same two tickets after recovery, no replacement orders | Same two tickets after recovery, no replacement orders |
| Wrong reference, consecutive second pair, old reference | Correct pair isolation, four placements all canceled | Correct pair isolation, four placements all canceled |
| Cancellation response withheld | Broker cancellation reconciled without duplicate removal | Broker cancellation reconciled without duplicate removal |
| Independent history, including follow-up | 8 expected = 8 actual pending orders; 0 duplicates; 0 fills | 4 expected = 4 actual pending orders; 0 duplicates; 0 fills |
| Pending test net | USD 0 | USD 0 |

Exness remained at its existing 0.03 lots per allocation. The successful sequence placed four orders; the other four came from the two earlier failed/incomplete harness runs and were all canceled. The final runner initially exited nonzero **after the successful sequence and reconciliation**, because its diagnostic coverage assertion accepted `PLACED` (10008) only. Actual Exness returns valid `DONE` (10009) for these resting pending orders. The coverage check now permits both, still requires four unique tickets, no entry deal and a matching successful cancellation. Eleven acceptance-predicate tests passed, and the corrected predicate revalidated the retained sequence and broker-history audit without placing more orders. This diagnostic correction did not loosen runtime evidence checks. Peer interruption was not part of the single-broker isolated run; the unrelated operational customer worker remained active during all isolated sequences.

Private run directories:
- `acceptance_demo_20261110_185014_f3986c`: IC margin rejection; two Exness orders recovered and canceled.
- `acceptance_demo_20261110_185234_a822a3`: single-broker harness count timeout; two Exness orders canceled.
- `acceptance_demo_20261110_185439_1068c6`: full Exness sequence, worker restart, two pairs, exact cancellation; `final-validation.json` records corrected coverage validation and the combined eight-order independent history audit. Native fault receipts are private and inaccessible to the runtime recovery path.

The separately approved five existing-position closes realized closing net **Exness USD -62.66 / IC Markets USD -22.35**, total **USD -85.01**. These were existing channel positions, not fills of the pending-order test. Broker deal evidence is in `pending_reply_authorized_close_summary.json` and its exact private receipts. No risk/lot rule was altered to replenish or compensate for those losses.

### Final operational verification

November 11 **00:59:36 Dhaka** (November 10 18:59:36 UTC): all three normal workers were **Listening for signals**, with new processes loading the tested fix and the publisher alive. Both original owner accounts reconciled successfully and were restored to their prior running intent. The customer worker was reloaded after the isolated tests; its two positions, tickets, volumes, entries, SL and TP were exactly preserved across that reload. Owner accounts were flat, all accounts had zero pending orders. Saved policy hashes and per-account lot overrides/revisions matched the pre-test snapshot. Evidence: `pending_reply_final_proof.json`, final positions and before/after snapshots. No synthetic signal was inserted into the operational product stream.

## IC Markets funded follow-up — November 11, 2026

The owner added USD 200, bringing IC Markets equity to **USD 238.25**. Read-only reconciliation recognized the account balance; no manual ledger adjustment, risk override or lot-rule change was needed. The unchanged equity tiers selected **0.02 lots per allocation**.

Actual run `acceptance_demo_20261110_193222_76d882` completed successfully (exit 0): all four pending-placement replies and the first cancellation reply were deliberately hidden after the actual native calls. Both pending tickets survived forced worker termination and automatic recovery; wrong and old references did not cancel the second pair. All four orders finished canceled. An independent read of broker history found **4 expected / 4 actual pending orders, zero duplicates, zero fills and USD 0 test P/L**. The prior Exness sequence already passed; this completes actual pending-response acceptance on both brokers, not every remaining local test.

Only the flat IC Markets operational worker was temporarily stopped. Both Exness operational workers kept their original process IDs and continued listening during the isolated test. The customer's open positions were not closed. No runtime implementation changed during this follow-up and no existing unit suite was needlessly rerun: the actual broker acceptance exercised the previously tested commit `4afe2e6`. The funding blocker is closed.

Final follow-up check: November 11 **01:35:16 Dhaka** — all three operational workers Listening, publisher alive, owner accounts flat and zero pending orders on all accounts. Customer position tickets/volume/entry/SL/TP match the pre-test snapshot; both Exness process IDs are unchanged. Policy hashes and lot-rule overrides/revisions are unchanged. Private proof: `pending_ic_topup_final_proof.json`.

## Panel use and equivalent commands

Normal use remains Accounts → status / Signal history / Reports. No daily command or new configuration is needed for this recovery behavior. The account worker adopts an existing order only when exact broker evidence proves it.

From the project directory, developer regression commands (no broker orders):

```powershell
$env:PYTHONPATH='src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest test_p2_lost_pending test_p2_lost_entry test_p2_pending_native test_p2_product_lost_pending test_p2_product_pending_sequences test_p2_open_recovery test_p2_product_failure_sequences test_p2_partial_admission test_p2_partial_manual test_demo_history_check test_demo_pending_acceptance
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_account_auto_recovery
```

`PYTHONPATH` exposes project modules and test helpers to this PowerShell session. `OK` is the regression success result.

Opt-in developer acceptance below **sends demo pending orders**, on enrolled source owner accounts that must first be stopped and flat. It uses a disposable database and synthetic message stream, with no customer-worker interruption. A missing-margin rejection or timeout is not acceptance.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --lost-pending-responses
# Optional isolated broker scope when the other demo account is unavailable:
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --lost-pending-responses --acceptance-broker Exness
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --lost-pending-responses --acceptance-broker "IC Markets"
```

The bounded sequence requires four placements per participating broker: recovered pair, wrong-target rejection, worker restart retaining both tickets, cancellation, consecutive pair, old-target isolation and final cancellation. Broker-history auditing must also prove no additional orders or fills. Preserve the run directory. Verify flatness, reconcile original workers and restore their prior running intent afterward; never delete halts/ledgers to force a pass.

## Remaining work in existing phases

- **Local PC — 8.6e–f / 8.8c:** Lost pending-response acceptance is complete on both brokers. A physical extended broker/network outage still needs acceptance with suitable Windows permissions; prior native-read fault injection is not a physical network test. IC Markets partial-reduction acceptance remains; the top-up now selects 0.02 under the unchanged equity tiers, so a bounded test can retain a 0.01 remainder without a policy override. Missing or ambiguous broker evidence still needs reconciliation rather than duplicate-risk resending.
- **Local PC — 8.5e / 2.1–2.2 / 8.6g:** remaining historical attribution and Telegram message/day audit; sustained representative capacity measurement. These are not completed by this pending-order test.
- **Live server — 8.7c–f / 8.8d–e:** hosting-specific deployment, service permissions, security, backup/restore, reboot recovery and deployed capacity acceptance.
- **Payment + email — 8.4d/g / 8.3g:** production Whop/crypto, domain/hosting-dependent scheduling and email acceptance.

No new phases, environment variables or migrations. Existing Exness/IC Markets examples, risk/lot rules and ML are unchanged.
