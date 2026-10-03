# Workflow acceptance matrix — 3 October 2026

**Phase 2.3f offline acceptance package implemented and run.** This closes the
finite fake-broker matrix for the current single-pair policy and supported direct
management workflow. It does not declare complete support for every channel
message, operational acceptance, profitability or readiness for real money.

## What was built and why

- `src/trading_app/p2/demo/acceptance_matrix.py`: fixed 33-scenario contract,
  test-to-requirement mapping, fail-closed summary and escaped HTML report. It
  separates supported workflows, protective checks and explicitly unsupported
  requests. Two unsupported cases are displayed as guard verification, not feature
  implementation. Missing/duplicate/changed/failed rows cannot pass the matrix.
- `src/trading_app/services/p2_workflow_acceptance.py`: one repeatable command
  executes the fixed matrix in a subprocess against repository test fixtures.
  Native MT5/Telethon imports and outgoing socket connections/name resolution are
  blocked in the worker. Tests use invented messages and temporary broker journals.
  The command requires this source checkout; tests are not an installed production
  dependency and no PYTHONPATH or package installation is needed.
- `tests/test_p2_acceptance_sequences.py`: three new complete sequences:
  early TP1 close + runner SL + reconstructed execution objects + TP2 close +
  duplicate delivery; wrong reply followed by correct close/numeric SL/TP2 close;
  unsupported conditional context followed by an explicit applicable whole close.
- `tests/test_p2_acceptance_matrix.py`: eight tests for result completeness,
  unsupported labeling, no execution promotion, HTML escaping, offline restrictions,
  source fingerprints, stale-success invalidation and worker/source-change failure.

The command hashes P2 source and test fixtures before/after execution. Changed
inputs produce failure rather than mixed-version success. It publishes RUNNING
before starting, so an interrupted rerun does not leave an old PASS displayed.
Report is saved, not live: rerun after code changes. It sends no orders, starts no
controller, changes no approval and does not inspect the current real account.

## Actual results

**33/33 scenario checks passed**, including the three new sequences, plus
**8/8 report-integrity tests passed**. This is 41 distinct checks in this turn;
repeat runs are not counted again. The previous 209-test regression run was not
repeated unnecessarily. Matrix cases reuse 30 selected existing integration tests.

The saved `report.json` was inspected and verified against the current source
fingerprint. It contains 33 distinct test IDs, `OFFLINE_ACCEPTANCE_PASSED`,
`unsupported_cases: 2`, `operational_acceptance: PENDING`, `actual_orders_sent: 0`
and `execution_eligible: false`.

Covered workflows include market pair reservation, pending entry/fill/expiry/cancel,
TP1 close and entry-stop dependency, TP2 close, SELL-side geometry, side selection,
numeric SL correction, duplicate receipt/restart, lost acknowledgement and partial
pair recovery. Guards cover wrong/changed references, stop widening, stale/backfilled
instructions, revoked management approval, disk failure, uncertain attempts,
account outages, operator stop and continuous operation beyond one hour.
Replacement tests exercise enabled and disabled policy variants using synthetic
settings; they do not inspect or change the owner's currently signed setting.

Two explicit unsupported cases remain:

1. Simultaneous provider hedge: no new hedge or accidental opposite replacement.
2. Future-price conditional continuation: context is retained but no deferred
   price-triggered close is activated.

Add-on execution also remains disabled; it is not enabled by this report and has
no claim of a separately accepted provider add-on interpretation.

Conclusion: the documented workflows/guards now have one repeatable offline
acceptance result. This is useful for detecting regressions economically instead
of recreating a report manually. There is no new P/L result and the earlier
513-signal findings are unchanged. Fake broker evidence cannot establish actual
broker fills, unforeseen wording coverage, latency or uninterrupted real operation.

No production execution code, .env, .env.example, size/risk limits, approvals or
real ledgers changed in this turn. ICMarkets and commented Exness blocks and all
unrelated P1 work are preserved. No new Telegram/MT5 data or ML training was used.

## Exact commands

Open the repository in VS Code, select `venv\Scripts\python.exe`, then PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
# ALREADY RUN; no need to repeat unchanged. Does not require MT5 running.
python -m trading_app.services.p2_workflow_acceptance
# Open the saved report without rerunning it:
Start-Process ".\data\p2\reports\workflow_acceptance\index.html"
# ALREADY RUN; optional report-integrity test repeat:
python -m unittest discover -s tests -p test_p2_acceptance_matrix.py -q
```

Expected: OFFLINE_ACCEPTANCE_PASSED, checked/passed 33, actual_orders_sent 0.
Report-integrity tests end OK with eight tests. Tests marked UNSUPPORTED — guard
verified mean the unsupported request correctly caused no execution.

Failure behavior: OFFLINE_ACCEPTANCE_FAILED exits with code 2. Per-test failure
details are in `data/p2/reports/workflow_acceptance/report.json`. Missing checkout
means run from this repository with its existing venv; source-changed means finish
editing before rerunning; worker failure/timeout leaves a failed report. RUNNING
after interruption is not PASS. A lock conflict means another matrix run owns the
report; wait for it instead of deleting locks. The command is bounded to 120 seconds
for the worker and creates no background monitoring task.

Existing operator commands, **not run by the agent this turn**:

```powershell
# ONE demo controller, only when you intend to run approved demo execution:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Another activated terminal: check or stop.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
# Refresh existing reports for subsequent observed demo review:
python -m trading_app.services.p2_management_audit
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

No restart is required for this report/test-only update. A running controller is
not modified. Do not start a duplicate. Stop/Ctrl+C does not close positions or
cancel pending orders. For an existing saved halt only, use read-only reconciliation:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Start only after P2_DEMO_RESTART_CHECK_PASSED. Never delete real ledgers/halt files.
Detailed operating guide: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Phases, completion and next step

| Phase/subphase | Status |
|---|---|
| 1.1–1.2 pending entries | Implemented, selected lifecycle checks in this matrix |
| 2.3a–b interpretation/binding | Implemented for supported forms; unseen wording unproven |
| 2.3c–d direct management/recovery | Implemented and selected full-sequence checks pass |
| 2.3e groups/risk | Single-pair reservation/native integration implemented; simultaneous hedge/add-on execution disabled |
| **2.3f sequence/fault acceptance** | **Finite offline package completed this turn: 33 checks pass with explicit unsupported dispositions** |
| **2.1–2.2 monitoring/reporting** | Tools implemented; **next operational step** is observed dynamic-demo reconciliation/acceptance |
| 3.1–3.2 ML dataset/preparation | Existing work preserved; readiness must reflect current dynamic-exit question, no new READY claim |
| 4.1–4.2 bounded ML evaluation | Pending readiness; two families/max 12 fits unchanged |
| 5.1–5.2 ML shadow; 6.1–6.2 optional ML demo | Pending/conditional |
| 7.1–7.2 hosting; 8.1–8.3 multi-user; 9.1–9.2 real release | Pending; real-money execution not authorized |

Next: use the existing controller/status/management/account reports to observe and
reconcile actual dynamic demo sequences under **2.1–2.2** when market and signals
are available. Distinguish RECEIVED, parsed/linked, attempted, broker-confirmed and
closed outcomes; report insufficient evidence honestly. The roadmap's existing
10 active-market-date/target 10 completed-pair operational criteria are not replaced
by this synthetic PASS. No further overlap experiment is required before observation.

The next development package after this operational repair branch is the existing
**3.1–3.2 causal exit dataset/readiness reconciliation** for pre-/post-TP1 decisions.
It can inspect saved eligible data while real observation accumulates; it must not
invent outcomes, declare training readiness or begin an unbounded model search.
Phase 4 fitting remains conditional on that readiness. Explicit applicable channel
instructions still do not wait for model predictions. P1's saved next step is unchanged.
