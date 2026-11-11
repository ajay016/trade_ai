# Normal channel audit and stale-detail preview repair — November 12, 2026

Existing phases **8.6c.3c / 8.6e–f / 8.8c**, **8.5e**, **8.6g**, and **2.1–2.2**. No new phases, risk/lot settings, environment variables, database migrations or ML work.

## Implemented and tested

- Later-detail preparation now retries stale quote reads before an SL/TP amendment is submitted. The original receipt/publication deadline, account authorization, identity, position ownership and risk checks remain required. Retries are bounded; an expired message does not gain another execution window.
- Only the read-only snapshot and preview enter the new retry loop. Native send/uncertain-result recovery remains in the existing native adapter. Rejected risk checks are not retried or bypassed. Retry evidence records that no native send occurred.
- The private message audit distinguishes a saved detail link from confirmed protection updates. A blocked, unfinished, missing-allocation or superseded-close result is not labelled as both SL/TP updates confirmed.
- Corrected an older regression-test mock to accept the existing management authorization argument. Production authorization was not changed for that test repair.

**122 test executions passed:** 60 provisional/full-stream/audit checks, 44 product-controller/management checks, and 18 equivalent controller checks under simulated real-account identity. No real-money account was used. The new stream cases cover both allocations, expiry, consecutive OPEN/EXTRA signals, overlapping groups, later TP/SL instructions and exact closes. Product tests verify fresh grants, parent-position isolation, one amendment send per allocation and unchanged protection after a margin rejection. Existing lost-response/restart tests verify uncertain actions are not duplicated.

The previously committed function was also exercised in memory against a fake broker: a raw stale preview left the batch PARTIAL_OR_BLOCKED with no outcomes and zero management sends. The updated implementation completes the corresponding sequence. An initial test invocation lacked the fixture import path; corrected commands below were used. The first broader run exposed the outdated mock; the final rerun passed.

## Actual channel evidence

Frozen at **00:53:15 Dhaka / 18:53:15 UTC November 11**, with independently hashed sources (not an atomic cross-ledger transaction): 52 retained messages / 79 revisions, including 25 actionable messages per account.

| Actual recorded sequence | Owner Exness | Owner IC Markets | Customer Exness |
|---|---|---|---|
| First OPEN, 18:03 UTC | Both allocations filled | Both allocations filled | Both allocations filled |
| Later details, 18:31 UTC | Both updates confirmed | Both updates confirmed | Blocked by existing aggregate-margin check |
| Move SL to entry, 18:41 UTC | Both confirmed | Both confirmed | Both confirmed |
| Second OPEN, 18:52 UTC | Both allocations filled | Both allocations filled | Both allocations filled |
| Later details, 18:53 UTC | Both updates confirmed | Stale read-only preview; no update sent | Both updates confirmed |

These two OPEN messages produced **12 recorded allocations across three accounts**. The other 20 actionable records per account have earlier blocked decisions, principally session/old-edit exclusions and details whose original call did not execute. This is not a claim that the whole day was flawless or that those historical decisions were repaired retroactively.

The stale IC Markets preview is the reproduced defect repaired here. A read-only position check confirmed that its newer pair retained provisional SL/TP, while the other accounts had the newer channel levels. The old expired details are not replayed during reload. The customer margin rejection is retained as a rejection under the unchanged policy, not hidden as a successful update.

## Reports and evidence limits — 8.5e / 2.1–2.2

Refreshed all three exact-account broker reports and reran existing verified attribution. No broker orders were sent. **21 older Exness trade rows still lack origin evidence, and four older Exness signal pairs still lack missing-target evidence.** IC Markets and customer unknown-origin counts remain zero. Missing historical proof is not filled by assuming a trade was manual or automated.

Private evidence stays under `data/product_platform/acceptance/normal_channel_20261112/`, `historical_report_refresh_20261112.json`, and the `details_*_20261112` logs/artifacts. Do not publish channel text, account identifiers or raw broker records.

## Normal panel use

1. Open **Accounts** and inspect each card's current status.
2. Open **Signal history** for a specific account to see the received message, decision and allocation evidence.
3. Open **Trades & reports** for broker history and TP1/TP2 outcomes. A processed message is not proof that an order filled.
4. If an activated account needs recovery, use its highlighted **Resume trading** button. Current Listening status is separate from an old incident.
5. **Operations → Local resource measurements** shows observation progress and coverage. Its Start/Stop controls do not start or stop trading.

## Verification commands

Run from the project directory. These tests use temporary fixtures and fake broker effects:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_management_unsent_stream.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_provisional.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_message_evidence_audit.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_account_controller.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_management_retry.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_management_unsent.py -v
.\venv\Scripts\python.exe -c "import sys,unittest;sys.path.insert(0,'tests');unittest.main(module=None,argv=['unittest','test_p2_account_modes.RealModeControllerTests','-v'])"
```

Rebuild one frozen private audit (replace ACCOUNT_UUID with a folder in the snapshot; this command does not access MT5 or the database):

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_message_evidence_audit --snapshot-dir data/product_platform/acceptance/normal_channel_20261112 --account-id ACCOUNT_UUID --dates 2026-11-11 2026-11-12
```

Read-only observation equivalent:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_resource_observation status --owner platformowner --run e3fe6291-9992-4298-be9b-27ea201a0383
```

No new .env variables are required; both broker examples remain unchanged. Project start instructions remain in [product_project_start_commands.md](product_project_start_commands.md).

## Loaded-worker verification — 8.6e–f / 8.8c

Used the existing owner-approved reload authority and the standard account restart service, one account at a time. At **01:05:58 Dhaka**, all three replacement workers were **Listening for signals**; the host and publisher stayed running. Before/after exact-identity reads confirm **all six open positions preserved**, including tickets, side, volume, entry, SL and TP; zero pending orders. Native entry-attempt keys/counts, risk-policy hashes and account lot rules/revisions were unchanged. No historical message was replayed as an order. No test entry, close or protection amendment was requested on the brokers during this continuation.

Private proof: `details_reload_proof_20261112.json`, `details_positions_reload_before.json`, `details_positions_after.json`, `details_reload_20261112.json`, and `recovery_20261108/details_*.json`. The fix is loaded for future messages; this does not retroactively apply the expired IC Markets details.

## Completed and left in the established categories

| Category / existing phase | Completed this turn | Still left |
|---|---|---|
| Local PC — 8.6c.3c / 8.6e–f / 8.8c | Reproduced, repaired, tested and loaded stale-detail preview retry. All three workers listening, positions preserved. | Observe subsequent natural channel activity with the loaded fix; a deliberately injected stale-read event passed in simulation, not a forced broker test. |
| Local PC — 8.5e / 2.1–2.2 | Per-account retained-message audit and refreshed broker attribution; linking and applied updates distinguished. | 21 older Exness rows/four older pairs remain evidence-limited. Earlier retained day coverage is not certification of flawless operation. |
| Local PC — 8.6g | Bounded CPU/RAM observation with three active terminals. | Representative larger-fleet load before stating capacity for 100–300 accounts. |
| Live server — 8.7c–f / 8.8d–e | Existing local deployment/recovery code retained. | Selected-host deployment, security, backup/restore, alerts, reboot/logoff and capacity acceptance. |
| Payment + email — 8.4d/g / 8.3g | Existing local flows retained. | Production Whop/crypto, billing and email acceptance after host/domain decisions. |

**Next:** continue 8.8c evidence review of new channel messages, then 8.6g representative capacity acceptance. No additional known code repair remains from the reproduced preview defect. Historical missing evidence cannot be recreated by guessing. MetaApi/native Android remain deferred; ML stays with the other chat.

## Completed resource observation — 8.6g

Fifteen minutes ending **01:07:17 Dhaka**: **60/60 samples**, zero missing slots/failures/empty samples, three terminals throughout, no terminal process-set changes. Peak sampled terminal working-set memory was **63.26 MiB**; peak combined terminal CPU was **9.553% of machine capacity**, p95 **8.061%**. The probes sampled 153.89 seconds in total across the window; they are not continuous tracing. Working-set memory can be paged and does not represent provisioned memory or whole-application memory.

A separate bounded last-24-hour delivery summary found 443 records, zero unfinished and zero clock exclusions; only 10 records had eligible entry-attempt timestamps. Receipt-to-first-entry-attempt p50 **4.338s**, p95 **5.941s**. These are not broker fill latency or an 800-account benchmark. No capacity/risk setting was raised. This supports the current three-terminal observation only, not 100–300-account host capacity.

## Source map

- `src/trading_app/p2/demo/provisional.py`: deadline-bound read-only details snapshot/preview retry; native sending remains separate.
- `src/trading_app/p2/demo/quote_guard.py`: shared read-only retry contract, now documented for entry and management preparation.
- `src/trading_app/p2/signals/evidence_audit.py`: per-allocation detail-result classification.
- `tests/test_p2_management_unsent_stream.py`, `test_p2_account_controller.py`, `test_p2_management_retry.py`, `test_p2_message_evidence_audit.py`: full sequences, product grants/targeting, rejection/expiry and audit accuracy.
