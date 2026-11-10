# Phase 8.6e–f / 8.8c — extended outages and lost native replies

## Repair

Market entry previously recorded its send intent before MT5, but required the returned order ticket to find the fill. If MT5 filled the order and its response disappeared, it correctly avoided a second send but could not recover that entry automatically.

New market entries persist their exact correlation/protection contract before submission. Recovery requires one matching broker history order (unique journal comment, symbol, side, volume, SL/TP, bounded broker-adjusted timestamp and filled state), followed by the existing opening-deal, position, volume and protection checks. The response is never replaced by a guessed latest position. Repeated reconciliation reads history without sending orders.

Conflicting/missing evidence remains unresolved. No returned result is not proof that nothing happened. Legacy attempts without the saved contract, broker-rewritten comments and lost pending-placement replies are not automatically adopted by this new market-entry recovery path. Existing pending-ticket recovery remains unchanged. Both demo and real identities use the same implementation; this acceptance sends demo orders only.

## Verification

Automated checks cover lost/empty entry responses, delayed history, a fill closed before recovery, repeated reconciliation, duplicate correlation, wrong contract, missing protection and mismatched deals. Full product sequences cover fifteen-minute simulated native-read loss, a manual close while unavailable, later management and a fresh signal. Supervisor tests exercise fifteen offline recovery checks without exhausting the crash budget or launching repeatedly.

Actual demo acceptance, November 10 UTC / November 11 Dhaka:

| Check | Exness | IC Markets |
|---|---|---|
| 180-second injected native-account read outage | Automatically recovered; peer continued; zero orders during outage | Automatically recovered; peer continued; zero orders during outage |
| Full OPEN/EXTRA/details/SL/TP/wrong-target/close/consecutive sequence | Six entries, all closed | Four entries, all closed; EXTRA rejected by unchanged margin check |
| Standalone lost entry, amendment and close responses | All three real native effects confirmed after replies were hidden; two entries closed | All three real native effects confirmed after replies were hidden; two entries closed |
| Independent broker-history duplicate audit, both runs | Eight expected = eight actual entries; zero duplicates | Six expected = six actual entries; zero duplicates |
| Functional-test realized net | USD -23.84 | USD -4.50 |

Total demo-test net **USD -28.34**. Lot sizes remained 0.03 per Exness allocation and 0.01 per IC Markets allocation. These were deliberately short functional tests, not a profitability evaluation. The deliberately excessive lot-size wording in the synthetic OPEN message did not override the saved sizing policy.

The first sequence did not exercise IC Markets' amendment response because EXTRA was correctly rejected. That gap was identified, and the smaller second run explicitly verified entry/amendment/close response loss on both brokers. Wrong-target and skipped-EXTRA management messages did not alter another trade. An unfavorable SL-to-entry request in the full sequence was rejected for stop distance; this run does not claim a new positive entry-SL test (the previous actual broker test already provides that evidence).

Tests passed: 15 focused lost-response and demo/real-identity outage sequence cases; 75 controller/pending/partial-reduction regression executions; 75 native/runtime/identity/recovery checks; 52 disposable-PostgreSQL supervisor/recovery tests; four independent history-audit predicates. Suites overlap, so these are not a unique-test total. An initial regression command named a nonexistent partial-reduction module; the corrected suite passed. No test failure was suppressed.

Private evidence: `acceptance_demo_20261110_175533_d2a113` (outages/full sequence), `acceptance_demo_20261110_180435_d7ab41` (all three lost-response types on both brokers). Each workspace's `history-audit.json` was calculated from actual broker deal history, including a check for additional unrecorded bot entries. The operational records received only verified closed-test evidence so normal reconciliation can explain the balance changes.

The acceptance-only worker deliberately withholds native replies **after the real demo API call**, so runtime recovery cannot read the returned ticket. Its private diagnostic ticket is for auditing only. It also withholds native account reads for 180 seconds; this is an injected MT5 bridge outage, not an actual internet/firewall interruption. Each broker is tested separately and its peer must continue. No fault injection is installed in normal workers.

## Commands and use

Normal operation: Accounts → account status / Signal history / Reports. No new button, daily command or environment variable is needed. A proven lost response recovers automatically; unproven execution remains visible for reconciliation.

Developer regression commands from the project directory:

```powershell
$env:PYTHONPATH='src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest test_p2_lost_entry test_p2_product_failure_sequences test_p2_broker_recovery test_p2_partial_manual test_p2_pending_native
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_account_supervisor operations.test_account_auto_recovery
```

`PYTHONPATH` makes the project, test fixtures and acceptance helpers available to this terminal's Python process. Automated regression commands do not send broker orders.

Opt-in developer acceptance below **sends demo orders**. Both enrolled owner source workers must first be stopped and flat; it uses a separate PostgreSQL database and synthetic stream, leaving the unrelated customer worker alone. Preserve the generated run directory and import its verified closed test evidence before resuming the original workers.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --full-sequence --lost-responses --broker-read-outage-seconds 180
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --lost-responses
.\web\.venv\Scripts\python.exe web/manage.py product_demo_test_evidence --owner platformowner --run <generated-acceptance-run>
```

An acceptance timeout is a failed/incomplete test, never a pass. Inspect broker exposure before cleanup; do not rerun against residual positions or erase journals. The test preserves policy values, per-account lot rules and ML.

## What remains

- **Local PC — 8.6e–f / 8.8c:** an actual extended broker/network disconnection still needs acceptance. This process does not have Windows administrator rights for a per-terminal firewall test; no machine-wide network interruption was attempted. Terminal shutdown/reconnect was verified previously, and native-read loss was verified here; neither is mislabelled as a real network outage. Lost pending-placement replies and brokers that rewrite/remove correlation evidence remain fail-closed until uniquely proven. IC Markets partial reduction still needs a naturally larger position than its current minimum lot.
- **Local PC — 8.5e / 2.1–2.2 / 8.6g:** unresolved historical attribution and retained Telegram-day audit; sustained representative resource/dispatch capacity measurement.
- **Live server — 8.7c–f / 8.8d–e:** chosen-host deployment, service permissions, security, backup/restore, reboot recovery and deployed load acceptance.
- **Payment + email — 8.4d/g / 8.3g:** production Whop/crypto, domain/hosting-dependent scheduling and production email acceptance.

No new phases, environment variables or migrations. Existing IC Markets/Exness environment examples remain unchanged. Risk settings and ML are unchanged.

## Final operational check

November 11, **00:08:57 Dhaka** (November 10 18:08:57 UTC): all three regular demo workers were **Listening for signals**, with fresh processes loading the tested fix; publisher alive. Both owner accounts were flat. The customer had received a new genuine channel pair while the isolated tests ran; its two positions were preserved exactly across the subsequent worker reload (tickets, volume, entry, SL and TP). Original entry totals were 24 owner Exness, 16 IC Markets and 34 customer (32 before plus the two genuine channel entries), with no restart-created entry. Saved risk-policy hashes and per-account lot overrides/revisions matched the pre-test snapshot. Private evidence: `uncertainty_final_proof.json` and before/after snapshots. No real-money orders were placed.
