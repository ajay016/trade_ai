# P2 explicit entry-stop instructions and unresolved references

Phase 2.3b/c/f corrective maintenance, October 22, 2026. This change follows the
deferred message-linking / move-SL-to-entry review. It is not predictive ML.

## What changed

An explicit `Move SL to entry` instruction following a provider's `TP1 hit`
claim now applies to the linked trade's still-open allocations. The claim does
not prove that our TP1 closed, and does not create a prerequisite that it must
close first. If both allocations remain open, both receive the explicit stop
instruction; if only the runner remains, only it is targeted. Native stop/freeze,
price precision, ownership and non-worsening checks still apply. A TP claim alone
does not close trades or move stops.

`Close TP1 ... move SL to entry` keeps its real sequencing dependency: confirm
the owned TP1 close, then protect TP2. A rejected/uncertain close cannot unlock
the runner amendment. Automatic protection after a broker-confirmed TP1 closure
is unchanged. Unsupported conditional wording remains non-executable; this repair
does not turn an unrecognised condition into an immediate command.

Exact replies, later-details aliases, latest-entry barriers and group ownership
are preserved. Missing references never fall back to an unrelated surviving trade.
Frozen operation diagnostics now include `source_reason` so an unavailable reply
can be distinguished from a latest entry that was not opened. Old frozen plans
are not rewritten or replayed.

## Investigated reference outcomes

The prior saved-day report contained a close replying to a message outside its
retrieved window, and an entry-stop instruction following an entry rejected by
the group limit. Neither provides permission to act on another trade. These
input/ownership gaps are not solved by guessing. Complete original context and
matching broker ownership would be needed for the former; the latter must stay
blocked. Private source messages, IDs, fills and audit results stay under ignored
`data/p2/` and are not committed.

## Files and tests

- `signals/management.py` and `signals/workflow.py`: distinguish provider claims
  from actual close dependencies; runtime grammar is `channel-workflow-9`.
- `demo/workflow_binding.py`: retain the precise source-link diagnostic.
- `demo/acceptance_matrix.py`: include the new controller sequences in acceptance.
- `tests/test_p2_explicit_entry_stop.py`: BUY/SELL, overlapping groups, older
  replies/details aliases, rejected newer entries, missing/changed replies,
  duplicate/restart idempotency, rejected close sequencing and subsequent entry.
- `tests/test_p2_management.py`: updated interpretation expectation.

The code paths above are under `src/trading_app/p2/`. No environment variables,
broker presets, lot sizes, stop policy, approvals or group limits changed.

## Run locally

Open the repository in VS Code and select `venv/Scripts/python.exe` using
**Python: Select Interpreter**. In its PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
# Fake-controller tests: no terminal connection or orders.
python -m unittest discover -s tests -p test_p2_explicit_entry_stop.py -v
# Read-only controller status.
python -m trading_app.services.p2_demo_run status
```

Tests should finish with `OK`. Missing replies/unowned targets remain blocked;
broker stop/freeze rejection means a recognised instruction could not legally
execute at that quote. Unknown post-send outcomes still require reconciliation.

The owner controls restarting the existing process to load the new parser.
This task does not stop, start, restart or submit real orders. Commands for a
deliberate later reload (not needed merely to run the tests):

```powershell
python -m trading_app.services.p2_demo_run stop
# Wait until the running terminal returns to its prompt; verify status.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In a second terminal:
python -m trading_app.services.p2_demo_run status
```

If a saved halt exists, inspect it and use read-only `resume` with the same
terminal path; start only after `P2_DEMO_RESTART_CHECK_PASSED`. Never delete the
halt/ledgers. Stop ends the controller, not broker positions or pending orders.
No reload replays old channel instructions on currently open trades.

The full private replay can be regenerated with saved inputs only:

```powershell
python tests/replay_p2_saved_day.py --messages data/p2/reports/message_review_20261021.json --ticks data/p2/audit_ticks_20261021.npz --output data/p2/reports/explicit_entry_stop_day --fast-storage --broker-float-residue
Start-Process ".\data\p2\reports\explicit_entry_stop_day\index.html"
```

Replay uses historical latest-known wording, assumed live receipts, saved quotes
and the legacy fixture's policy; its clock is rebased to the test epoch. It is
execution-sequence evidence, not actual account P&L or a new-policy profitability
backtest. It cannot recover unknown original edits or fill timing.

## Verification results

225 distinct selected tests passed across the initial run and focused rerun,
including nine new complete-controller regressions. The initial run had one
obsolete test expecting the removed TP1-claim dependency; it was replaced with
an assertion that both owned allocations receive entry protection while still
open. All 29 tests in that management suite then passed. The first sandbox test
attempt could not create writable temporary fixtures; tests ran successfully in
the host environment with fake brokers. This was not a controller failure.

The final offline acceptance matrix passed 179/179 cases, including the nine
new sequences. These overlap the focused tests; do not add the counts together
as unique tests. An earlier matrix worker run did not complete successfully;
the isolated rerun passed. Its worker blocks network, Telegram and MT5 imports.

The final source-matched saved-week run processed 780 messages with zero halted
rows. All 160 reviewed expectations passed; 620 messages remain unlabelled, so
this is not a claim of 100% interpretation accuracy. It used invented quotes and
fake orders. Matrix and weekly reports match the final source fingerprint.

The complete saved-day replay processed 165 messages and 206,577 ticks with
floating-point residue injection: 26 simulated allocations, 41 fake management
requests, zero halted rows and zero actual orders. The five previously blocked
explicit entry-stop messages each confirmed their linked amendments; no
WAITING_CONFIRMED_TP1_CLOSE outcomes remained in this replay. Changing exits
changes subsequent exposure, so allocation counts differ from the older replay.
The two unresolved references remain correctly blocked for the reasons above.
Claim-only clauses remain visible as context in the report and may make the
overall message label PARTIAL_OR_BLOCKED even when its amendments confirmed;
inspect the per-target CONFIRMED outcomes. No actual profit conclusion is drawn.

## Remaining plan

This closes the identified artificial TP1-confirmation dependency and makes the
remaining reference blocks explainable. Phase 2.1-2.2 ten-trading-day operational
acceptance remains. Phase 3.2 next freezes the ML experiment protocol; Phase 4
runs the bounded model comparison. No ML model controls demo trading. MetaApi
integration follows the ten-day local run with separate migration validation.
Broker interruptions, genuinely ambiguous messages and unowned trades remain
possible; this is not an error-free or all-message execution guarantee.
