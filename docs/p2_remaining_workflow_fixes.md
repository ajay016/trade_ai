# Remaining workflow fixes - October 21, 2026

## Scope and changes

Phase 2.3f controller sequence verification and corrections. No real controller
start/stop/restart, real orders, account recovery, risk settings or .env changes.

- Pending limit quote race: saved message 16949 became non-resting between
  initial planning and the first allocation recheck. The first complete replay
  halted with zero submissions for that message and blocked 156 subsequent rows.
  The engine now settles a proven-unsent invalid limit instead of halting. If
  allocation 1 was already accepted, it remains protected/monitored and the
  unsent allocation 2 is recorded; unknown sends still halt. Two new controller
  regressions reproduce first/second-allocation races and later continuation.
- Latest-entry management binding: an unscoped close/SL/TP directive can follow
  the newest owned entry or its details alias while another group stays open.
  A newer rejected, revised, unfilled or closed entry remains a barrier; the
  system does not choose an older position just because it is still open.
  Explicit replies and side/basket directives retain their own targeting.
- Reply chains retain the exact persisted management target. A reply to an
  executed unscoped TP1 close can close that same group's TP2; edits cannot
  restore the old alias or redirect to another group. No old action is replayed.
- Pending fill ownership: NativeBroker.snapshot now identifies a filled pending
  position using verified current deal/position evidence, even before the
  durable position-id cache is refreshed. This fixes the reproduced rejection
  P2_GROUP_ACCOUNT_OR_EXPOSURE_UNVERIFIED on the following overlapping entry.
  Unknown fills and unowned exposure still block execution.
- Owner explicitly selected actual entry or better for CLOSE AROUND ENTRY.
  It now uses the existing bid/ask crossing trigger and existing lifetime,
  restart, freshness and no-duplicate rules. No loss tolerance was introduced.
- TP HIT (unspecified target) no longer blocks a separate explicit MOVE SL TO
  ENTRY instruction. The claim does not create a fill or close a position;
  the directive applies to the linked owned open allocations after preflight.
- Exhausted quote retries now report P2_DEMO_QUOTE_RETRY_EXHAUSTED. The three
  attempts, slippage/entry bounds, lot schedule and SL20/skip30 rules are unchanged.

## Investigation

Saved message 16269, replayed with its complete preceding context through 16270,
exhausted three proven-unsent quote checks. Requested/checked SELL bids:
4167.433 -> 4167.250; 4167.288 -> 4167.426; 4167.426 -> 4167.627.
All returned P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED; no native order was sent.
An isolated replay starting at this message filled after retries, demonstrating
that timing/context matters. This is not evidence to increase the retry budget.
The original complete-prefix diagnostic is saved in data/p2/week_prefix_diagnostic.json.

Message 16191 followed two open SELL groups and was blocked as ambiguous even
though the latest entry 16190 supplied the context. The regression now closes
only that group's TP1 and moves only its runner's SL; the earlier group survives.
Message 16174's EXTRA originally had no open parent because the preceding LIMIT
was not executed by the old fixture. Message 16204 followed a newer rejected
entry and must not attach to older surviving exposure.

## Reviewed remaining references and wording

These are not permission to target an unrelated surviving trade:

- 16174: the prior LIMIT is modeled now; EXTRA can bind to its filled parent.
- 16190/16191: the full replay has older exposure as well; the existing stale
  multi-parent context rule rejects 16190, so 16191 cannot silently manage an
  older trade. The separate capacity-available sequence tests the valid case.
- 16204, 16324, 16515 and 16891 follow newer rejected entry calls. Subsequent
  management cannot redirect to older surviving allocations.
- 16314 has multiple possible BUY hedge parents; 16319 has no accepted SELL
  parent. The software does not pick an arbitrary hedge parent.
- 16446, 16460 and 16527 have no open parent in the replay.
- 16952 follows the unsent limit 16949, so there is no accepted SELL parent.
  16994 follows malformed BUY details and a stale correction; no BUY parent
  opened. Neither EXTRA can create a parent retrospectively.
- 16867 follows an opposite-side LIMIT; the existing latest-entry barrier
  prevents implicit reassignment to an older BUY group.
- 16775 says SELL but has BUY-shaped targets/stop. Its reply 16777 cannot be
  attached to an earlier BUY by guessing that SELL was a typo.
- Four early annotation rows have no controller decision, and initial LIMIT
  16141 is rejected because no fresh saved quote is available at that time.
  This is a source-coverage limitation, not proof of a live broker failure.
- 16145 (entry-conditional TP change without an allocation) and 17016 (incomplete
  numeric entry band) still require a precise rule. Bare AROUND ENTRY is now
  supported using the owner's actual-entry-or-better choice.
- A PARTIAL_OR_BLOCKED label may include a non-executing TP-hit claim alongside
  a successful directive. For example 16355's move-to-entry is ALREADY_PROTECTED;
  its TP boast remains CONTEXT_OR_DEPENDENCY_ONLY. Inspect operation reasons,
  not just that label, when counting failed management actions.

## Test method

All broker/Telegram APIs are fake, using disposable journals. The saved weekly
messages/prices are private local inputs. New fake pending API models resting
BUY/SELL limits, activation, cancellation and expiration; expiry wins at its
exact time. Fills occur at the requested limit, not broker-observed execution.
This remains workflow testing, not profitability analysis.

The test harness now preserves shifted source publication time separately from
assumed receipt/processing time. The older harness stamped source publication
at processing time; consequently old/new replay counts are not a controlled
profit or latency comparison. Latest retrieved edits, assumed receipts,
event-driven bulk monitoring and omitted fsync remain limitations. Replaced
intermediate runs do not count as completed evidence.

## Results

The initial 250-test batch passed; the full replay then exposed the pending
quote race above. Two new regressions passed after the repair.
Final affected batch: **252 distinct tests passed, zero failures/errors**,
including the pending-race repair.
This includes nine management-binding regressions, nine pending lifecycle
sequences, quote-race/unknown-acknowledgement tests and complete controller
streams. Test evidence: data/p2/remaining_workflow_tests.json and .log.

Final full saved-week replay: **780 messages, 1,228,458 loaded ticks, zero halted
message rows and final halted=false**. 128 fake allocation submissions comprise
114 market allocations and 14 pending orders; six pending orders filled and eight
expired. 100 message-time management requests were observed. These counts are
not profitable trades, confirmed management changes, or real broker executions.

The first 623 message outcomes/submission counts match the failing replay.
At message 16949 the invalid limit is now skipped with no send and no halt.
The old run blocked 156 subsequent messages; the fixed run continued and accepted
14 later simulated allocations. The failing artifact remains under
quote_retry_week_pending_before_race_fix for comparison.

Not every instruction was executed: nine EXTRA/hedge messages still lack a
unique eligible parent; one additional EXTRA context is stale; eight entry
messages reach the unchanged group limit. 84 management messages carry the broad
PARTIAL_OR_BLOCKED label, which includes context-only claims alongside successful
actions. Two conditional/incomplete instructions still require policy. Original
OPEN 16269 still exhausts the unchanged three quote checks, with no send/no halt.
The report retains each message, request and reason; summary.json contains counts.

Final report: data/p2/reports/quote_retry_week_pending_diagnostic/index.html.
All new tests and replay requests used fake APIs. Actual orders sent: zero.

## Files and commands

Runtime: p2/demo/workflow_execution.py, p2/demo/native_broker.py,
p2/demo/engine.py, p2/signals/workflow.py and workflow_phrases.py.
Tests: test_p2_remaining_workflow.py, test_p2_pending_sequences.py,
p2_replay_pending.py; existing replay, quote-retry and entry-exit tests updated.
The private diagnostic JSON retains positions before each message, ownership
links, management plans and native check outcomes.

Open this repository in VS Code and select venv/Scripts/python.exe. Run:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p test_p2_remaining_workflow.py -v
python -m unittest discover -s tests -p test_p2_pending_sequences.py -v
python -m unittest discover -s tests -p test_p2_quote_retry.py -v
python tests/replay_p2_week_sequence.py --fast-storage --pending --diagnostics
Start-Process ".\data\p2\reports\quote_retry_week_pending_diagnostic\index.html"
```

For a status check only (does not start trading):

```powershell
python -m trading_app.services.p2_demo_run status
```

No start, stop, resume, migration or order command was run in this task. The
owner must approve a process reload before these fixes are used by an already
running controller. Do not delete any halt, ledger or approval files.

Tests should finish with OK. The replay must complete all 780 messages and show
halted=false; inspect individual blocked outcomes as well. Missing private
source files or PAGE_HASH_CHANGED are input errors, not trading failures.
P2_DEMO_QUOTE_RETRY_EXHAUSTED means no additional attempt was permitted by the
existing retry budget, not a controller crash. An unknown order acknowledgement
still requires reconciliation rather than a blind resend.

## Next and phase status

This repairs confirmed defects within Phase 2.3f; it does not complete the ten-day
2.1-2.2 operational acceptance or prove every future message executable. Phase
3.2 causal-data/protocol research remains independent; evaluated model comparison
is the later Phase 4 gate. No ML was trained or activated.
Reloading the running process requires the owner's requested approval; these
changes cannot hot-patch an already running Python process.
