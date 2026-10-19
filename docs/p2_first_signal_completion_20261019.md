# P2 Phase 2.3f — first-signal startup correction

**READY TO START DEMO TRADING for the supported signal workflow — Phase 2.3f is complete.**
Start only after saved-fault recovery returns P2_DEMO_RESTART_CHECK_PASSED.
The first eligible signal now validates and can execute in the same cycle.
Actual demo observation (2.1–2.2) remains; this is not a profitability claim.

ACTUALLY RUN: 463/463 affected regression tests passed (98.516s); fixed acceptance
119/119 passed; retained Oct12–16 replay processed780 messages,128/128 reviewed
expectations passed,652 unlabelled,0 halt rows. Counts overlap. Fake brokers and
invented quotes/receipts only; no actual orders or new trading-outcome conclusion.

## Behavior and purpose

The controller previously returned immediately after a successful request rehearsal.
It therefore deliberately missed that signal. It now validates the first eligible
fresh signal and continues through normal execution checks for that same receipt.
A later signal is not required simply to leave rehearsal mode.

All arrivals in a batch are persisted before validation, so a conflicting edit in
that batch invalidates the earlier contract. Rows are validated in sequence; a
failed row is not replayed when a later row passes. Original source/receipt times
are preserved. Execution obtains current account/quote facts and still applies
freshness, risk, margin, exposure, consent and stop checks. Validation PASS is not
a promise of execution if conditions change before sending.

Validation evidence stays in `demo_shadow`; the immutable `demo_decision` now
records the final execution/rejection outcome instead of an intermediate PASS.
The independently runnable read-only shadow recorder still never sends orders.

## Important changed files/functions

- `p2/demo/coordinator.py::ShadowRecorder.check_rows`: reusable no-order validation
  of already persisted rows, also used by the separate read-only shadow recorder.
- `p2/demo/controller.py::DemoController.persist_ready`: sequential inline validation,
  signed account/settings proof, then the ordinary execution/management paths;
  no history replay or new sender. Controller status version is `signal-risk-5`.
- `services/p2_demo_run.py`: startup banner explicitly says the first eligible
  signal can execute after inline validation.
- `tests/test_p2_first_signal.py`: direct startup, rejection, changed-price,
  stale-time, stop, uncertain-send, conflicting-edit and duplicate/restart tests.
- Existing controller and sizing-migration tests now assert same-signal execution.
  Fixture-only `rehearse()` seeds a genuine read-only validation for tests of
  later-session behavior, without accidentally executing a setup trade.
- `p2/demo/acceptance_matrix.py`: includes startup regressions in the fixed gate.
- Operator guide, roadmap, P2/shared handoffs, command reference, file map and
  research plan: corrected readiness and exact operating instructions.

## Scope and limits

No real orders, trading start, production resume, broker connection, halt clearing,
risk-setting changes, sizing changes or ML training were performed in this turn.
The approved sizing remains 0.02 per target (0.04 per signal), with the existing
2-group capacity and USD50 aggregate gross-risk cap. No .env or .env.example edits
are needed; both broker configuration blocks remain unchanged. P1 is untouched.

Supported channel closes, SL/TP modifications, linked hedges/add-ons, concurrent
entries and close-before-replacement sequencing use their existing tested paths.
Ambiguous/unsupported wording and unsafe requests still reject. This is not a
claim to understand every channel message or that all signals can be traded.

A crash between durable receipt/proof and sending can still miss a signal:
restart does not retroactively execute saved receipts. An uncertain broker reply
remains a reconciliation halt, never an excuse to send a possible duplicate.
No guarantee of uninterrupted operation or profitability follows from fake tests.

## Phases and next step

| Phase/subphase | Status / remaining work |
|---|---|
| 1.1–1.2 | Pending-order lifecycle implemented. |
| 2.3a–d | Supported interpretation, trade/allocation binding and guarded management implemented. |
| 2.3e | Concurrent/linked entries, close-before-entry and approved sizing configured previously. |
| 2.3f | Complete: first-signal correction, 463 regression tests and 119 fixed checks passed. |
| 2.1–2.2 | Next: owner starts demo; observe actual receipts, fills, management, skips, reconnects and reports. Operational acceptance remains. |
| 3.1–3.2 | Causal exit dataset/experiment quality work remains. |
| 4.1–4.2 | Earlier bounded ML evaluation produced no deployable edge; further evaluated research is separate. |
| 5–6 | Conditional model recommendation/shadow/demo promotion remains. |
| 7 / 8 / 9 | Hosting / multi-user / separately approved real-money readiness remain. |

The next activity is already in the plan: observed signal-driven demo operation,
not another implementation phase inserted before the owner can start.

## Run and test

Use [p2_demo_operator_guide.md](p2_demo_operator_guide.md) for all start, status,
stop, recovery and report commands. Open the project in VS Code and select the
existing `venv\Scripts\python.exe` interpreter. Do not repeat the already applied
settings migration. Saved halt recovery remains required before starting if halted.

Focused offline verification:

```powershell
python -m unittest discover -s tests -p "test_p2_first_signal.py"
python -m unittest discover -s tests -p "test_p2_demo_controller.py"
python -m unittest discover -s tests -p "test_p2_settings_migration.py"
python -m trading_app.services.p2_workflow_acceptance
python -m trading_app.services.p2_workflow_week_acceptance --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_entry_exit_20261019.json
```

The retained-week check uses invented quotes/receipts and does not calculate P/L.
It cannot certify unlabelled message comprehension. Its source is subject to
retention expiry; an expired source must not be silently reused.

## Final evidence actually run and inspected

- Focused startup 9/9, controller28/28 and migration8/8 tests passed.
- Final affected suite463/463 passed in98.516seconds, including pending startup,
  standalone read-only shadow, management, concurrency and recovery regressions.
- Fixed matrix119/119 passed (`workflow-acceptance-5`).
- Retained-week replay:780messages,128/128 reviewed expectations,652unlabelled,
  zero halt rows,4fake entry calls and2fake management calls. It retained the
  previous week outcomes; it is not proof that all780 were understood correctly.
- Current source fingerprint in both engineering reports:
  `868801e54dfdbb8eb1c6d4534093b0038054f8d13eb278fe8467b1485335529b`.
- Earlier test attempts encountered sandbox temp permissions/asyncio restrictions;
  the completed run used the existing interpreter outside the sandbox with
  temporary test files under ignored `data/p2/test_temp`. Two old test assertions
  (first pending signal sends nothing, old matrix version) were corrected before
  the final all-pass run. No runtime safeguard was disabled to make tests pass.
- No new live broker/account health check occurred; earlier account snapshots
  remain historical. Production resume/start were NOT run.

The optional exact full regression rerun used in this turn is saved locally as
`data/p2/test_workflow_final.py` (ignored test helper), invoked with:

```powershell
$env:TEMP=(Resolve-Path data/p2/test_temp).Path
$env:TMP=$env:TEMP
python data/p2/test_workflow_final.py
```

TEMP/TMP redirect only this terminal's temporary test files into the workspace;
these are not trading configuration settings. The helper deduplicates the affected
P2 test modules and bounds execution at180seconds. Tests/counts above overlap;
do not sum them into a claim of independent trading evidence. No need to rerun
these already completed tests before the owner's normal recovery/start commands.
