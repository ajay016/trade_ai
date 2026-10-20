# Saved channel sequence execution test — October 21, 2026

## Why this was run

The prior 240-test repair suite proved specific constructed failure boundaries,
including the incident wording/prices. It did not establish full saved-week
controller behavior. The owner requested broader evidence from the actual saved
channel sequences. This task tests those sequences without starting, stopping,
restarting or sending orders through the real demo controller.

## Sources and method

- Complete accessible VIP history: October 12 02:39:08 through October 16
  23:58:23 Dhaka, 780 messages. Includes commentary/media, not just trade entries.
- The earlier independent review identifies 79 full signal posts and 128 unique
  management posts. Those counts describe source content, not executed trades.
- 1,228,458 saved broker ticks assembled from the original and extension manifests;
  every loaded page hash verified, chronology checked and page order retained.
- Separate October 20 incident: 35 messages and 17,664 saved broker ticks.
- Production parser, controller, engine, native adapter, management and reservation
  code run with disposable journals and fake broker/Telegram APIs. Initial fake
  balance is $438.55 and starts flat; earlier positions/context outside the saved
  window are not reconstructed. The disposable fixture uses the equity-sizing,
  SL20/skip30 and two-group policies with test management approval enabled.
  It does not validate the current live process configuration or account state.
  No real account settings were changed.
- Messages use latest retrieved text with assumed 0.5-second receipt delay. This
  does not reconstruct original edits or original live receipt history.
- Pending-order activation is not modeled by this replay fixture (pending policy
  is disabled). Existing pending-order unit/lifecycle tests are separate evidence.
- Fake fills use request quotes; stops/targets use first crossing saved ticks;
  margin is an assumed $10 per position. This is workflow testing, not a profit
  backtest or proof of actual broker execution.
- The bulk weekly run disables fsync only inside the disposable test process and
  omits redundant healthy heartbeat writes. All messages and ticks up to the last event are processed;
  status runs at each message and after quote-triggered closes, with five-second
  monitoring for waiting exit instructions. Healthy no-op polls are omitted. Storage-failure/recovery coverage comes from the separate repair tests.
  A timing comparison against normal monitoring did NOT give identical individual
  outcomes, so accelerated and normal runs are distinct timing scenarios, not
  interchangeable evidence.

## Harness verification

Five focused harness tests passed. They cover: contiguous/structured tick inputs produced
identical full results, and an injected native pre-send rejection preserved the
entry -> later details -> close sequence; event-driven monitoring preserves a
constant-quote sequence and still polls waiting exits. A regression also proves
that nested quote reads cannot replay already-consumed older ticks. That was a
test-harness defect: the outer tick loop now skips ticks consumed by an inner
quote read, and asserts monotonically advancing tick indices. All final incident
and week results were regenerated after this correction. Loading archive columns per
tick was profiled as a bottleneck; columns are now materialized once without
changing their values or order. Early slow weekly attempts were interrupted,
not counted as completed tests; only the final full report counts.

## Results

| Completed run | Messages | Simulated allocations | Message-time management requests | Halted rows |
| --- | ---: | ---: | ---: | ---: |
| October 12-16 bulk replay | 780 | 114 | 94 | 0 |
| October 20 normal replay | 35 | 8 | 8 | 0 |
| October 20 injected no-send replay | 35 | 8 | 9 | 0 |

The injected run exercised four final pre-send rejections, one per first
allocation, and continued through later details and following messages. The
normal and injected runs had the same top-level outcome counts, but individual
management eligibility differed with timing; they are not identical executions.
Five focused harness tests passed. Earlier interrupted runs and a failing first
draft chronology test are not counted as passes; the corrected test and all
final replays completed. The prior runtime repair suite's 240 tests are separate
previous-turn evidence, not tests rerun in this task.

Weekly execution: 50 provisional pairs + 7 full-signal pairs; 38 later-details
updates. The replay consumed 1,228,456 of 1,228,458 loaded ticks; the final two
buffer ticks were beyond the last event. It skipped 144 already-consumed indices
from nested quote reads, preventing chronology rewind. Every message had
halted=false, and the process completed successfully.

### Remaining limitations demonstrated by the week

Of the 128 independently tagged management posts: 91 were partial/blocked,
12 processed, 9 opened provisional pairs, 10 rejected for missing/ambiguous
parents, 2 waiting, 1 group-capacity rejection, 1 stale correction, 1 context-only,
and 1 had no execution outcome before initial validation. Partial/blocked is
not synonymous with total failure: a compound instruction may execute one part.

Target/component reasons include 31 unresolved source references, 26 no-owned-
allocation results, 15 waiting for confirmed TP1 closure, 7 price/allocation
conditions requiring policy, 7 stop-distance and 7 risk-increase rejections.
These are component counts, not distinct trades. Some arise because the replay
starts flat or earlier entries were rejected; linkage must be inspected against
that simulated state before declaring a parser bug.

Message 16269 (OPEN GOLD SELLS) still returned PROVISIONAL_UNSENT_QUOTE_MOVED
with no allocation. The bulk report does not include per-attempt quote traces,
so it does not establish whether a different retry budget would help; do not
change the existing limit based on this result. The bounded retry repair does
not promise fills after every quote movement.

The first full post was BUY LIMIT (16141), rejected in rehearsal because pending
execution is disabled in this fixture; the following breakeven post (16142)
had no execution outcome. This replay does not certify pending activation.
The 526 NOT_PARSED_INITIAL_SIGNAL rows include commentary/media; they are not
526 demonstrated missed trades.

**Conclusion: the saved stream completed without a controller halt. Full
instruction-execution acceptance did not pass.** Next execution work is a
bounded review of unresolved references/conditions using each simulated trade
state, plus a separate pending-enabled sequence. Do not loosen risk settings or
label all blocked messages successful. No new profitability conclusion or ML
result was produced.

No claim is made that unparsed commentary is a missed trade, or that a blocked
management instruction is successful just because the controller stays running.
The report retains each message, its decision, allocations, management actions,
open-position count and halt flag.

## Run and inspect

Open the repository in VS Code and select venv/Scripts/python.exe. PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
# Full saved-week workflow replay, fake external APIs only.
python tests/replay_p2_week_sequence.py --fast-storage
# Verify the replay harness, including chronology and waiting exits.
python -m unittest discover -s tests -p test_p2_saved_sequence_replay.py -v
# Saved incident at normal monitoring/storage settings.
python tests/replay_p2_week_sequence.py --incident
# Same incident, inject a final no-send rejection once per first order.
python tests/replay_p2_week_sequence.py --incident --inject-no-send
Start-Process ".\data\p2\reports\quote_retry_week\index.html"
Start-Process ".\data\p2\reports\quote_retry_incident_stress\index.html"
```

Output lives in the separate quote_retry_week / quote_retry_incident /
quote_retry_incident_stress report folders. The final JSON contains every
message outcome; inspect halted and skip reasons, not just process exit code.
No terminal or Telegram session is opened by these commands. Missing source or
manifest files mean the private saved dataset is unavailable locally.
PAGE_HASH_CHANGED means a saved page no longer matches its manifest; do not
ignore it. A halted=true row is a controller failure boundary to investigate;
a block reason is not automatically a crash or an executed instruction.
The five focused tests should end with Ran 5 tests and OK.

## Plan and limits

This is Phase 2.3f saved-sequence execution verification, not ML work or ten-day
operational acceptance. The quote repair is committed in deab2bf but the running
controller was not restarted by this task. Its activation still requires the
owner's requested controlled restart. Phase 2.1-2.2's operational record and the
Phase 3.2 research protocol remain separate. Risk settings and .env stay intact.
