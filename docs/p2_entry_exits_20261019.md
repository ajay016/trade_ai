# Actual-entry exit triggers — 19 October 2026

Phase 2.3c–d implementation, with Phase 2.3a interpretation and 2.3f offline tests.
No trading start/stop, MT5/Telegram connection, broker orders, saved-halt reset,
risk/sizing/approval changes or ML training. No .env/install change; both broker
examples remain intact. P1 and pre-existing work were preserved.

## Behavior implemented

The parser now distinguishes explicit `close at entry` from `close around entry`.
For an explicitly linked `at entry` close, each owned allocation uses its own
confirmed native fill price, not the advertised signal entry or the pair average:

- BUY: close when executable bid is at or above that fill.
- SELL: close when executable ask is at or below that fill.
- An already favorable quote qualifies immediately; equality is not required.

The allocation identity, ticket, volume and fill reference are frozen. The trigger
is checked before and after native preflight. This is a market-close trigger;
fills can slip under the existing deviation setting. It is not a guaranteed
fill-price order or a guarantee of zero net costs.

Out-of-condition allocations record `P2_MANAGEMENT_WAITING_ENTRY_EXIT`. The normal
healthy controller cycle polls only unsent triggers. Duplicate delivery never
repeats a submitted close. The existing deadline remains the earlier of source
publication + max_signal_age_seconds and actual receipt + max_processing_age_seconds.
It is NOT reset on each poll. No indefinite waiting or new timeout was introduced.
Restart, expiry, source changes and a superseding instruction cancel unsent waits.
Operator stop prevents polling; uncertain submissions retain existing halt rules.

`Around entry`, incomplete numeric bounds, ambiguous references and unknown
conditions still do not send. No arbitrary adverse tolerance was borrowed from
the entry-distance setting. Concurrent hedge/add-on execution remains disabled.
Numeric exit bands from the earlier implementation retain the same behavior.

## Evidence and limits

361 affected tests passed in 56.691 seconds, including 18 new tests. The broader
workflow, correction, management, native, controller and recovery tests used fake
brokers outside the sandbox to avoid the known Windows async-test sandbox issue.
No whole-repository pass or actual broker execution is claimed.

The new fake-native suite covers at/better quotes, actual versus advertised entry,
different allocation fills, SELL ask versus bid, price leaving the condition during
preflight, source revisions, deadline, restart, HOLD supersession, historical input,
healthy heartbeat, stop, ambiguous wording, stale quote, uncertain close response
and changed frozen fill.

The complete saved Oct12–16 sequence contains 780 posts. Of its close conditions,
5 explicitly say AT entry, 5 say AROUND entry (one has incomplete numeric bounds),
and 1 gives a complete numeric band. These are message counts, NOT executed trades.
All 128 reviewed checks pass; 652 messages remain unlabelled. There are still
70 valid initial ideas, one historical correction proposal and zero orders.

The previous expectation manifest is preserved. The five inspected explicit-AT
clauses (16555,16877,16919,16998,17090) have a versioned manifest distinguishing
`ENTRY_AT_OR_BETTER` from `ENTRY_EXIT_CONDITION`; no other expectations changed.
Source hash and timestamps are unchanged. This is known-case verification, not
unseen-language accuracy or profitability. Current broker exposure was not queried;
the saved partial-fill/missing-stop issue remains unreconciled.

## Changed functions and files

- `signals/workflow_phrases.py::reviewed_clause`: separate AT from AROUND without
  dropping conditions; `signals/workflow.py` advertises grammar4.
- `demo/exit_conditions.py::check_entry_quote`: compare fresh executable quote
  with positive frozen actual fill; `WAITING_CODES` supports both trigger types.
- `demo/workflow_binding.py::bind`: permit the explicit AT-entry condition only
  after normal trade/allocation binding.
- `demo/management_execution.py::prepare`: validate and recheck frozen fill and
  quote before native close intent; existing NativeBroker remains the sender.
- `demo/workflow_execution.py`: poll, supersede, expire and report both numeric
  bands and entry-price waits while retaining action idempotence.
- `services/p2_workflow_replay.py`: expose exit-condition counts and explain them.
- `tests/test_p2_entry_exits.py`: 18 invented-message/fake-native tests.

## Commands

In VS Code select `venv\Scripts\python.exe`, then use the repository-root terminal.
Already run; repeating is optional and does not connect MT5/Telegram:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_entry_exits.py"
.\venv\Scripts\python.exe -m trading_app.services.p2_workflow_replay --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_entry_exit_20261019.json
```

Success:18 tests OK; replay780 messages,128 passed,0 failed,0 orders, exit-condition
counts5/5/1. Replay needs retained private source/labels; fake tests do not. Using
the older expectation manifest reports five expected condition-name mismatches;
use the new version above. Missing/expired/hash-changed inputs fail explicitly.

Optional display/status commands (not trading):

```powershell
Start-Process ".\data\p2\reports\workflow_replay\index.html"
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run status
```

`WAITING_ENTRY_EXIT` means the executable quote has not met the frozen actual-entry
threshold. `P2_MANAGEMENT_EXPIRED` means its original deadline ended. Frozen-target
or source-change errors require inspection, not a broader tolerance or resend.
After expiry the existing broker SL/TP remains; the unsent close is no longer armed.

Complete start/status/stop/flat shutdown/recovery commands remain in
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). No execution or recovery
command was run here. The saved broker discrepancy still needs reconciliation
before restart; this code does not repair it or establish current account safety.

## Plan status and next implementation

| Phase/subphase | Status |
|---|---|
| 1.1–1.2 pending orders | Previously implemented; unchanged |
| 2.3a–b interpretation/linkage | Expanded with explicit AT-entry semantics; ambiguous messages remain |
| 2.3c–d management/runner | Actual-entry triggers implemented/fake-tested; around-entry tolerance and longer waiting remain undefined |
| 2.3e–f group controls/acceptance | Existing controls tested; integrated sequence acceptance remains, hedge/add-on concurrency disabled |
| 2.1–2.2 monitoring/reporting | Implemented; actual dynamic-demo operational acceptance pending |
| 3.1–3.2 chronology/data | Prior acquisition/assembly implemented; no coverage refresh |
| 4.1–4.2 ML comparison | Prior bounded experiment complete without deployable edge; no new fits |
| 5.1–5.2 ML recommendations/shadow | Not activated |
| 6.1–6.2 ML demo | Pending evidence/approval |
| 7.1–7.2 hosting | Pending operational acceptance |
| 8.1–8.3 multi-user/accounting | Pending |
| 9.1–9.2 live release/deployment | Not approved/started |

Next is Phase2.3f: integrated sequence execution acceptance across the supported
entry, correction, close, SL/TP amendment, wait, restart and failure paths, with
an explicit list of unsupported instructions. Undefined tolerances and extended
lifetimes remain separate policy choices; do not silently relax them. Actual
broker reconciliation/operational acceptance is separate from fake tests. ML is
still a later evaluated decision component, not an instruction execution repair.
