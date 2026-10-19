# Corrected entries with durable trade ownership — 19 October 2026

This continues Phase 2.3a–d. It supersedes the previous update's runtime
"corrections are review-only" limitation. Historical replay proposals remain
review-only. No MT5/Telegram connection, trading start/stop, broker order,
saved-halt reset, risk/sizing/approval change or ML training occurred this turn.
P1 and pre-existing work were preserved. No .env or dependency edits are needed;
both ICMarkets and commented Exness examples remain intact.

## Outcome

An initially rejected price-geometry signal can now be repaired by an explicit
SL correction replying directly to that signal. The full original envelope is
reparsed after changing only its SL field. A valid corrected contract passes
through the SAME account, consent, rehearsal, exposure, price-distance, spread,
margin, sizing, risk, broker-preflight and two-allocation execution path.

The original must have been rejected for INVALID_PRICE_GEOMETRY during the same
healthy execution session. Both posts must be live, unedited NEW observations
within existing freshness limits. Backfill, rehearsal/outage/halted originals,
unknown references, changed messages, bad remaining fields and hedge context do
not gain entry permission. There is no newly chosen price tolerance or timeout.
In particular, the original receipt's processing deadline is NOT reset by the
correction. Corrections outside that window are skipped; longer-lived correction
waiting is not enabled by this change.

The original signal key remains the execution identity. Both source revision
references and the derived contract digest are persisted before the first send.
Raw messages and their timestamps are never overwritten. A repeated correction
cannot open a second pair or reopen the same signal after settlement. Later
explicit SL amendments take the management path for the existing trade.

Subsequent TP1/TP2 closes can refer to the original signal or its correction.
Owned binding verifies the retained two-source provenance and native position
evidence. Runtime context also remembers valid but skipped corrected ideas: a
newer skipped idea must not redirect its unlinked close onto an older owned pair.
Missing/changed source evidence blocks binding instead of guessing a trade.

## What was tested, and what was not

343 affected tests passed in 53.508 seconds, including 26 new tests. The successful
fake-broker lifecycle was: reject bad original → receive exact fresh SL correction
→ open two protected allocations → early TP1 close → move runner SL to entry →
TP2 close. Controller recreation retained the corrected trade's management link.

Fault/negative checks include original publication and receipt expiry, duplicate
corrections, settled identity, backfill, pre-session input, changed source or
correction, invalid TP geometry, no rehearsal proof, risk and entry distance,
active exposure, hedge intent, later SL amendment, skipped newer idea, missing
source, causal context before correction, broker rejection and uncertain first
send without resubmission. An initial fixture failure was corrected to recreate
the controller when simulating absent rehearsal proof; no runtime proof check
was loosened. Final aggregate: zero failures/errors.

All 780 saved Oct12–16 posts were replayed again: 128 reviewed expectations
passed, zero failed; 652 unlabelled messages are NOT claimed as correct. There
are still 70 valid initial ideas, one historical correction proposal, unresolved
references, and zero orders. The earlier SL4163 correction remains a historical
review artifact. This replay does not invent original receipt times or fills.

These tests prove the specified software behaviors against fakes/known cases.
No broker acceptance, new P/L result, unseen-language accuracy or profitability
claim is made. Current account exposure was not queried. The previously saved
partial-fill/missing-stop discrepancy still needs separate reconciliation.

## Files and functions

- `p2/demo/corrected_entries.py`: `derive` creates a provenance-bound in-memory
  envelope; `prepare` applies source/session restrictions; `verify_saved` rebuilds
  the accepted contract before binding; `restore_idea` restores causal context.
- `p2/demo/controller.py::execute_entry`: shared ordinary/corrected entry route;
  `persist_ready` records correction outcomes on the correction's journal row.
- `p2/demo/engine.py::execute`: persists two-source lineage before native effects.
- `p2/demo/workflow_execution.py::context`: restores corrected channel references
  at correction availability in the retained message sequence.
- `p2/demo/workflow_binding.py::capture`: verifies corrected lineage alongside
  existing owned-position checks; no fake "parsed original" is saved.
- `p2/signals/workflow.py::entry_mode`: same hedge context for both entry routes;
  edits/removals invalidate runtime ideas derived from the correction.
- `services/p2_workflow_replay.py::render`: distinguishes implemented runtime
  correction support from non-executing historical proposals in the report.
- `tests/test_p2_corrected_entries.py`: 26 invented-message/fake-native tests.

## Commands and success/failure interpretation

Open this repository in VS Code. Select `venv\Scripts\python.exe` as interpreter.
No install, .env change or PYTHONPATH is needed. Already run (repeating optional):

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_corrected_entries.py"
.\venv\Scripts\python.exe -m trading_app.services.p2_workflow_replay --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_20261018.json
```

The final 26 tests were included in the 343-test aggregate (controller, native,
management, workflow, recovery and loss-gate suites). Aggregate ran outside the
sandbox because of the previously observed Windows async-test sandbox limitation;
all brokers were fake. No whole-repository test pass is claimed.
Expected isolated test output: 26 tests, OK. Replay:780/128 passed/0 failed/0 orders.
Replay needs the private retained source and labels; tests do not.

Optional display and saved-status commands, not trading commands:

```powershell
Start-Process ".\data\p2\reports\workflow_replay\index.html"
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run status
```

`CORRECTED_ENTRY_OPEN_PAIR` means the fake-tested/native execution path confirmed
both allocations; inspect the persisted ledger for actual evidence. A
`P2_CORRECTION_STALE_SOURCE` means a source or receipt exceeded its EXISTING limit.
`P2_CORRECTION_SOURCE_CHANGED` means the evidence changed. `...FRESH_SOURCES_REQUIRED`
rejects backfill/edits/pre-session input; `...ORIGINAL_NOT_REJECTED_THIS_SESSION`
rejects attempts to revive an original from rehearsal/outage/halt. Normal risk,
distance, exposure and broker errors retain their existing meanings.

Complete start/status/stop/flat-shutdown/recovery instructions remain in
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). None of those execution or
recovery commands was run here. No automatic restart is scheduled. Existing halt
and broker-protection evidence must be reconciled before any operational restart.

## Phases and next step

| Phase/subphase | Status |
|---|---|
| 1.1–1.2 pending orders | Previously implemented; unchanged |
| 2.3a–b interpretation/linkage | Exact-reply SL correction entry/ownership added; ambiguous and incomplete messages remain |
| 2.3c–d management/runner | Corrected-trade lifecycle fake-tested; vague/long-lived conditional exits and broker verification remain |
| 2.3e–f group limits/acceptance | Existing single-pair controls and offline checks; hedge/add-on concurrency still disabled |
| 2.1–2.2 monitoring/reporting | Implemented; actual dynamic-demo operational acceptance pending |
| 3.1–3.2 chronology/data | Prior acquisition/assembly implemented; no coverage refresh this turn |
| 4.1–4.2 ML comparison | Prior bounded comparison complete without deployable edge; no new fits |
| 5.1–5.2 ML recommendations/shadow | Not activated |
| 6.1–6.2 ML demo | Pending evidence/approval |
| 7.1–7.2 hosting | Pending operational acceptance |
| 8.1–8.3 multi-user/accounting | Pending |
| 9.1–9.2 live release/deployment | Not approved/started |

Next remains Phase2.3c–f: define and test the unresolved conditional-exit lifetime
and entry-relative tolerance rules against full sequences, without silently
loosening approved limits; then complete sequence execution acceptance. Separately
reconcile the saved broker fault before restarting. ML remains a later evaluated
decision component, not a substitute for explicit instruction linkage/execution.
