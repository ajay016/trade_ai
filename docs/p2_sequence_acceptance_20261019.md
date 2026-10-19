# Supported workflow sequence acceptance — 19 October 2026

## Outcome and scope

Phase **2.3f: offline acceptance for the currently supported workflow** is complete.
The existing acceptance command now runs 46 fixed checks and displays the steps
inside three new combined sequences. All 46 passed. This verifies supported code
paths together; it does not prove every channel phrase, broker reliability or
profitability. Actual operational acceptance under 2.1–2.2 remains pending.

No trading runtime behavior, risk limits, sizing, approvals or .env settings changed.
Both ICMarkets and commented Exness configuration examples remain untouched.
No MT5/Telegram connection, orders, controller start/stop, halt clearing or ML fit
was performed. Existing ledgers and unrelated P1 work were preserved. The saved
partial-fill/missing-stop discrepancy remains unreconciled; current account
exposure was not queried. This report is not evidence that the account is flat.

## What was built and tested

Three invented-message/fake-broker sequences add 17 visible expected/actual steps:

1. Entry pair, tighter SL, TP2 amendment, early TP1 close, restart, actual-entry
   runner close and duplicate delivery. A better existing SL is not moved backwards.
2. Numeric-range wait, superseding HOLD, original-deadline expiry, then fresh
   explicit TP1/TP2 closes. An expired trigger does not disable later valid messages.
3. Rejected initial geometry, exact-reply SL correction, TP2 amendment, restart,
   management through original/correction references and duplicate suppression.

The matrix also incorporates ten existing correction/entry-exit regression cases:
ownership, stale originals, uncertain sends, actual per-allocation fill, SELL ask,
preflight quote changes, restart cancellation and ambiguous-condition rejection.
The fake broker is an API/state fixture, not a market simulator or P/L backtest.

Three passing matrix cases are explicitly labelled **UNSUPPORTED — guard verified**.
They demonstrate rejection, not working hedge, conditional-continuation or
around-entry execution. Remaining limitations are separately listed in the report:
undefined AROUND ENTRY tolerance, no extended trigger lifetime, concurrent
hedges/add-ons disabled, ambiguous references, narrowly scoped corrections,
unverified real-broker operation, and no ML/hosting/multi-user/live approval.

## Files and functions

- `tests/test_p2_acceptance_sequences.py`: three combined tests; `step()` records
  expected/actual positions and management calls, with assertions.
- `src/trading_app/p2/demo/acceptance_matrix.py`: version 2, fixed case inventory,
  `summarize()` completeness contract and `render()` escaped sequence traces plus
  explicit limitation inventory.
- `src/trading_app/services/p2_workflow_acceptance.py`: worker retains test case
  instances to collect their traces after execution. Existing network/native-import
  blocking, source fingerprint and failure-report handling remain in place.
- `tests/test_p2_acceptance_matrix.py`: verifies version, limitation inventory and
  HTML escaping; unsupported-count assertion follows the fixed case inventory.

The benefit is one repeatable report that tests interactions after future changes,
instead of repeatedly assembling isolated test results manually.

## Commands and evidence

Open this repository in VS Code; select `venv\Scripts\python.exe`. From its terminal:

```powershell
.\venv\Scripts\Activate.ps1

# Optional local temporary directory, used in this turn's test runs.
New-Item -ItemType Directory -Force data/p2/test_temp | Out-Null
$env:TEMP = (Resolve-Path data/p2/test_temp).Path
$env:TMP = $env:TEMP

# ALREADY RUN: 15 acceptance/report tests passed, including four new tests.
python -m unittest discover -s tests -p "test_p2_acceptance*.py"

# ALREADY RUN: 46/46 fixed matrix checks passed; zero actual orders.
python -m trading_app.services.p2_workflow_acceptance

# OPTIONAL: open the saved report; does not start or connect trading.
Start-Process ".\data\p2\reports\workflow_acceptance\index.html"

# OPTIONAL: inspect saved controller status; not run during this implementation.
python -m trading_app.services.p2_demo_run status
```

The two test commands overlap: do not report 61 distinct tests. The 15-test suite
passed in 4.780 seconds. Inspected report generated at 2026-10-19 11:32:02 UTC:
`OFFLINE_ACCEPTANCE_PASSED`, 46 passed, three traced cases (6/5/6 steps), zero
failures, `actual_orders_sent=0`, `operational_acceptance=PENDING` and
`execution_eligible=false`. No whole-repository test pass is claimed.

Repeating these offline commands is optional; no need to rerun them now. They
need the source checkout and existing venv, not MT5 or Telegram credentials.
Missing/skipped/failed cases, worker failure or source changes during the run
prevent a passing report. Read the report's failure code rather than using an old
green page. It is a saved run, not a live status page. TEMP/TMP above apply only
to this terminal and child processes and keep test scratch data in ignored storage.

The saved 780-message weekly replay was not rerun here; its previous findings and
profit/loss conclusions did not change. Tests use invented messages, not new trades.

## Plan: done and left

| Phase/subphase | Current status |
|---|---|
| 1.1–1.2 pending orders | Previously implemented; no change this turn. |
| 2.3a–b interpretation/linkage | Implemented for reviewed supported scope; ambiguous references still block. |
| 2.3c–d management/runner | Supported corrections, closes, SL/TP amendments, exact bands and AT ENTRY implemented and fake-tested. Undefined AROUND ENTRY/extended waits remain out of scope. |
| 2.3e group controls | Existing controls implemented; concurrent hedge/add-on execution disabled. |
| **2.3f integrated acceptance** | **Supported-scope offline checkpoint completed this turn: 46/46.** |
| **2.1–2.2 monitoring/reporting** | Implemented; real operational acceptance remains. **Next planned work.** |
| 3.1–3.2 causal data | Prior chronology/acquisition assembly implemented; no new coverage here. |
| 4.1–4.2 bounded ML experiment | Prior experiment completed without a deployable edge; no new training. |
| 5.1–5.2 recommendations/shadow | ML recommendation activation remains pending evidence. |
| 6.1–6.2 ML demo | Pending evidence and approval. |
| 7.1–7.2 hosting | Pending operational acceptance. |
| 8.1–8.3 multiple users | Isolation/accounting acceptance remains pending. |
| 9.1–9.2 live release | Not approved or started. |

Next: inspect and reconcile the saved broker discrepancy read-only, retaining all
ledgers. Then observe supported dynamic management during an explicitly started
demo session and record real outcomes against 2.1–2.2 acceptance criteria. A green
offline matrix cannot clear that saved fault or authorize a restart. No new broad
parser/ML phase is required before testing the existing supported scope operationally.

The full start, status, stop and recovery procedures remain in
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). They were not executed here.
Do not launch a second controller or delete halt/ledger files. Stopping the
controller does not close existing positions or cancel broker pending orders.
