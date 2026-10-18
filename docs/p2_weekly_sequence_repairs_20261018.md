# Weekly-sequence management repairs — 18 October 2026

This implements a corrective slice of existing Phase 2.3a–d, using the full
October 12–16 VIP sequence. It does not enable hedging, concurrent entries,
change risk settings, clear a saved halt, or start trading. P1 is untouched.

## What changed

- `p2/signals/workflow_phrases.py::reviewed_clause` adds reviewed full-clause
  variants for TP1/TP2 closes, side-specific closes/holds, numeric SL updates,
  corrections, additions, hedge context and conditional exits. Exact neutral
  annotations are accepted only alongside the relevant command. Unknown,
  negated or contradictory clauses still invalidate the message. No LLM calls.
- `p2/signals/workflow.py::understand` keeps explicit entry/price conditions as
  typed operations instead of turning them into immediate market closes.
  TP1-close plus SL-to-entry still scopes protection to allocation 2 after
  confirmed TP1 closure. An unspecified TP claim cannot prove TP1 closed.
- `WorkflowLedger._resolve` retains entry bounds for explicit price references
  (for example, keeping the BUY from a named entry running). It resolves only
  one matching idea. SL corrections and allocation fragments cannot cross an
  intervening directive or new entry. Older explicit replies remain authoritative.
- `p2/demo/workflow_execution.py::process` supports the two-message sequence
  “Close here” followed by a TP allocation. The first message alone now defers
  action; it must not close both allocations before the clarification arrives.
  Both halves must be fresh live observations in this session, with an unchanged
  unique referent. Existing per-action idempotence and broker confirmation apply.
- `p2/demo/workflow_binding.py::bind` explicitly blocks unsatisfied/unimplemented
  price or allocation conditions. Recognized “close around entry” and numeric
  exit ranges get `PRICE_OR_ALLOCATION_CONDITION_REQUIRES_POLICY`; no tolerance
  or future trigger is invented. This is recognition/reporting, not execution
  support for those conditions yet.
- `p2/demo/engine.py::confirmation_problem` saves specific missing-stop or
  mismatched-protection reasons on unresolved fills. Controller reconciliation
  reports these instead of hiding them behind only `P2_DEMO_HALTED`. The halt
  remains; no automatic repair order or approval change is introduced.
- Controller status now identifies `management_grammar_version:
  channel-workflow-2`. Durable workflow schema and existing settings digests
  remain unchanged. `p2_workflow_replay` records this grammar version as well.
- `tests/test_p2_weekly_workflow.py` adds invented-message/fake-broker regression
  sequences for these cases, including negative, stale/backfill, interruption,
  duplicate, ownership and missing-stop scenarios.

## Full-week result and its limits

Replayed all **780 accessible posts**, retaining source/edit ordering and separate
actual retrieval times. The original export and prior review remain unchanged.
The source-bound expectation file covers **128 manually reviewed management
posts**: **128 passed, zero failed**. Previously 40 of these were unsupported;
all 128 are now interpreted. This is known-case coverage, not unseen-language
accuracy, broker execution evidence or profitability evidence.

The full replay still contains 70 valid initial ideas, 177 interpreted posts,
525 unsupported posts and 8 empty/media posts. The 525 include promotions,
other unsupported chatter and invalid initial signals; they are not 525 missed
executable instructions. The 652 unlabelled posts are not counted as test passes.

Full-history source reconstruction has 67 ambiguous-context links and 15
unresolved-reply links (operation counts). No broker-position snapshot was
supplied. In particular, replies to invalid initial BUY/SL contracts do not
magically create valid owned trades. The Friday correction references its
earlier basket SL directive; it does not reopen the rejected initial entry.
Historical edits may obscure original wording, and deleted/media contents remain
unknown. No historical instruction was sent to a broker.

The reviewed set includes 10 entry-conditioned closes, one range-conditioned
close and one conditional TP amendment that are recognized but still blocked
pending their execution-policy/trigger implementation. Hedge/add-position intents
also remain context-only under unchanged entry/exposure limits.

Private replay: `data/p2/reports/workflow_replay/index.html` and `report.json`.
Private labels: `data/p2/reports/week_workflow_expectations_20261018.json`.
These contain channel-derived references and stay out of Git.

## Commands — no trading needed

Open this repository in VS Code and select `venv\Scripts\python.exe`. Use a
PowerShell terminal at the repository root. No install or .env edit is needed;
both broker examples in `.env.example` are unchanged.

These were already run. Repeating is optional:

```powershell
# New offline sequence and fake-broker regressions.
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_weekly_workflow.py"

# Full saved week with reviewed expectations: no Telegram/MT5 connection.
.\venv\Scripts\python.exe -m trading_app.services.p2_workflow_replay --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_20261018.json

# Open the generated report.
Start-Process ".\data\p2\reports\workflow_replay\index.html"
```

Expected replay output: messages 780, labelled_messages 128, passed 128,
failed 0, orders_sent 0. The source/labels are local ignored artifacts; a fresh
checkout does not include them. Expired/missing/mismatched source causes
`P2_WORKFLOW_REPLAY_FAILED`; do not bypass retention or relabel changed data
automatically. Tests use invented messages and fake brokers and work without
those private files. Normal start/status/stop/recovery instructions remain in
`docs/p2_demo_operator_guide.md`; no trading command was run in this task.

Final verification: **296 affected tests passed in 38.304 seconds**, including
17 new weekly-sequence tests. Suites cover workflow, binding/execution,
management/audit, demo engine/controller/continuous/acceptance/shadow, native
broker/groups, broker recovery and preserved loss-gate removal. All use fake
brokers. The separately rerun continuous suite also passed 16 tests.

The sandbox initially denied temporary-file access; rerunning with workspace-local
temporary files resolved it. A broader sandbox run stalled in the existing async
supervision test and was interrupted. That test passed outside the sandbox with
fake brokers. No full-repository test-suite or real-broker execution pass is claimed.

## What remains / next part

1. **2.3a–b:** uniquely link separate corrections to rejected initial contracts,
   then revalidate using original age/current quotes without replaying old entries.
   Do not guess between several possible trades. Price-conditioned exits also
   need explicit trigger/tolerance semantics and persistent reevaluation.
2. **2.3c–d:** resolve the actual saved partial-fill/protection discrepancy with
   read-only broker evidence before operational restart. A new specific error
   is not a repaired stop. Confirm end-to-end management/recovery with real demo
   events; do not clear uncertain-fill halts merely to keep collecting trades.
3. **2.3e–f:** bounded concurrent-group/add-on/hedge execution remains disabled
   under current limits. Existing scaffolding and fake tests are not operational
   acceptance. Any policy expansion must preserve explicit aggregate risk limits.
4. **2.1–2.2:** reporting exists; fresh operational acceptance is still pending.
   Later evaluated ML/P1 work is unchanged and cannot substitute for reliable
   message binding and order lifecycle handling.

Next implementation remains within the existing plan: complete causal correction
linkage and explicit conditional-exit handling, followed by guarded recovery and
full-sequence execution acceptance. Do not describe this slice as all problems
fixed or the system ready to follow every channel instruction.
