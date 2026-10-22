# Executable quote refresh and contextual re-entry

## Outcome and scope

The earlier pre-send gate compared a fresh quote with an intermediate planned
quote and rejected movement over 0.10 price units. Three quick failures could
consume the signal without placing either allocation. New market requests now
carry their original channel entry bounds, validate the executable quote against
the existing 2-unit entry-distance rule, recompute protection and risk, check
broker funding and submit that checked quote. Changed capped SL requires a fresh
plan before submission. Account-wide reservations use the refreshed price too.

The existing 0.10 execution deviation, risk buffer and actual-fill slippage check
remain unchanged. Slippage is measured against the durable submitted price,
not an obsolete intermediate quote. Legacy records without original entry bounds
retain their old protection; they are not rewritten or resubmitted. LIMIT orders
retain their specified price and resting-order checks.

Only adapter-proven no-send failures can refresh an engine intent. Rechecks run
within the original publication/receipt deadline, with 0.1-second waits and a
100-iteration hard bound. A confirmed first allocation is never resent. An
expired/ineligible remainder is recorded as unsent while preserving the first
allocation. An ambiguous send, lost acknowledgement or unconfirmed fill still
requires reconciliation; it is not safe to blindly retry those.

Exact `ENTER AGAIN` is interpreted contextually. It uses an explicit same-channel
reply, or the latest preceding entry-bearing message, within the existing
five-minute context window. That source must contain a complete market contract.
Publication and arrival order, source revisions, current-session delivery and
ordinary entry gates are checked. It creates its own signal identity and two
allocations; it is not a resend of the previous instruction. Later replies manage
that identity. Group, lot, SL, margin and approval limits are unchanged.

This does not understand every possible re-entry paraphrase. It does not invent
contracts from a bare OPEN without subsequent details, infer missing replies,
or override unavailable/changed source context. Duplicate receipts do not create
extra allocations. The current controller must be owner-reloaded to use the fix;
there is no hot reload or replay of missed historical signals.

## Files

- `src/trading_app/p2/demo/engine.py`: original entry context, bounded proven-unsent
  retries and submitted-price slippage comparison.
- `src/trading_app/p2/demo/native_broker.py`: executable-price validation,
  refreshed reservation checks and durable submitted-price evidence.
- `src/trading_app/p2/demo/quote_guard.py`: typed no-send diagnostics.
- `src/trading_app/p2/demo/context_entry.py`: causal re-entry derivation and source verification.
- `src/trading_app/p2/demo/controller.py`: route re-entry through normal execution.
- `src/trading_app/p2/demo/provisional.py` and `workflow_binding.py`: restore and
  verify re-entry ownership for later management.
- `src/trading_app/p2/signals/workflow.py`: grammar10 re-entry recognition.
- `tests/test_p2_quote_retry.py`, `tests/test_p2_context_entry.py` and
  `src/trading_app/p2/demo/acceptance_matrix.py`: controller regression coverage.

No .env.example change: both existing broker presets remain as they were.
Private incident wording, timestamps and reports are not committed.

## Commands

Open this repository in VS Code. Use **Python: Select Interpreter** and select
`venv/Scripts/python.exe`. In the repository PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
# Offline tests. These cannot place actual broker orders.
python -m unittest discover -s tests -p test_p2_quote_retry.py -v
python -m unittest discover -s tests -p test_p2_context_entry.py -v
python -m trading_app.services.p2_workflow_acceptance
# Read-only status of the existing controller.
python -m trading_app.services.p2_demo_run status
```

Unittest success is `OK`; the matrix must report `OFFLINE_ACCEPTANCE_PASSED`.
The saved-week acceptance must also match the final source before the next start:

```powershell
python -m trading_app.services.p2_workflow_week_acceptance --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_20261022.json
```

For an owner-controlled reload, use this sequence, not two concurrent run commands:

```powershell
python -m trading_app.services.p2_demo_run stop
# Wait for the running terminal to return to its prompt.
python -m trading_app.services.p2_demo_run status
# Only if status reports a saved halt, reconcile before starting:
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# After recovery passes, or if no halt exists, start ONCE:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In a second terminal:
python -m trading_app.services.p2_demo_run status
```

A halt requires `P2_DEMO_RESTART_CHECK_PASSED` before start. If it remains blocked,
inspect its reported cause; do not delete ledgers or halt files. Verify a recent,
advancing heartbeat, no last error and connected state. Inline validation checks
the first eligible receipt and executes that same receipt when it passes.
Stopping the controller does not close broker positions or cancel pending orders.
This implementation task did not execute any stop, resume, run or broker-order command.

## Plan position

This repairs Phase 2.3b/c/f message routing, execution and regression acceptance.
Phase 2.1-2.2 still need ten trading days of operational evidence. Phase 3.2's
frozen ML experiment protocol can continue separately; Phase 4 bounded fitting
and evaluation follow. ML is not choosing or sending live demo orders here.
MetaApi migration remains after the ten-day evaluation, with its own tests.

## Verification

The targeted regression set contains 155 distinct tests across quote retries,
contextual re-entry, native submission, pending orders/sequences, entry linking,
equity-stop policy and first-signal validation. Failures encountered during
implementation were corrected and affected suites rerun successfully. The final
focused quote/context/equity retry run passed 42 tests; the additional inline
startup correction passed all 9 contextual tests. Two private incident sequences
using retained channel wording also passed with zero actual orders.

The expanded acceptance test worker has a bounded 240-second timeout (previously
120); timeout now reports P2_ACCEPTANCE_WORKER_TIMEOUT. This is a test-runner
limit and does not extend trading deadlines. Windows asyncio's stdlib internal
loopback socketpair is allowed; arbitrary loopback, external connections and
native client imports remain blocked. All 10 acceptance-tool tests passed,
including the explicit network-blocker regression. The equity sizing suite's
16 tests passed; insufficient margin settles an unsent entry with its reason
and still sends zero orders.

Saved-day replay: 165 messages and 206,577 saved ticks, 26 simulated allocations,
41 simulated management requests, zero halts. This uses historical latest-known
wording, assumed receipts and the legacy fixture policy; it is not actual account
P&L or a live-market validation of the new policy.

Saved-week replay: 780 messages, all 160 reviewed expectations passed, zero halts.
The remaining 620 messages have recorded decisions but no human accuracy verdict.
That replay uses synthetic entry-midpoint quotes and existing fixture limits;
it is sequence plumbing evidence, not profitability or complete NLP accuracy.

Fake execution proves the exercised sequences, not future broker availability, all language
variants, profitability or impossibility of crashes.

Final-source acceptance: 187/187 matrix cases passed (workflow-acceptance-12),
780-message week replay passed all160 reviewed expectations with zero halts.
The startup acceptance/source-digest check passed. Operational acceptance remains
pending; this is not an assertion that the owner-run process has loaded the fix.
