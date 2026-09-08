# P2 signal lifecycle: local operating guide

9 September update: the first offline bid/ask replay slice is implemented; see
[p2_shadow_replay.md](p2_shadow_replay.md) for current results/commands. It refreshes
parsing/lifecycle automatically, shares the writer lock, and stores its disposable
private projection inside lifecycle.shadow_replay. All execution stays disabled.
A lifecycle-only rebuild replaces that replay cache; rerun shadow replay to restore it.

Implemented 9 September 2026, Asia/Dhaka. Parser gold-explicit-1.2.0;
lifecycle provider-lifecycle-1.0.0. This records provider instructions and claims.
It is not a position ledger, price simulator or execution service.

## What changed and why

Previously the parser extracted isolated messages. The lifecycle now identifies
which supported update belongs to which signal, when the relationship was
available, and whether it can be recorded without guessing.

Agent reviewed representative actual saved updates with the owner's continuing
authorization. A recurring complete form claims TP1 and TP2, reports pips and
requests moving SL to entry. Parser recognizes that full form and a few reviewed
single-target/SL/close forms. It does not accept arbitrary prose because a keyword
occurs. Reported pips and double-lot wording do not become our profits or sizing.
Tests use invented prices/examples, not copied recorded trade messages.

Explicit native replies can link directly to a signal or through supported update
messages. Provider/chat namespaces remain separate. A mentioned entry price is
only a consistency check after a reply link; it never selects a trade. Global
close instructions, missing replies, unparsed parents and contradictory context
remain unresolved. No 'latest signal' or 'nearest price' fallback exists.

## Replay and states

Each source revision has a lifecycle event with its source reference, source
revision time, actual receipt, reconstructed availability, dependencies, action
and result/reason. Multiple edits remain one signal identity. Complete newer
snapshots can update SL/TP terms; a side/entry identity change requires review.
An edited update that was previously applied requires review rather than silently
undoing the earlier instruction. Unparsed signal edits also require review.

- TRACKING: retained provider instruction state; no actual open trade implied.
- PROVIDER_CANCELLED: provider cancellation recorded.
- PROVIDER_CLOSE_REQUESTED: provider asks to close; no close fill implied.
- EXPLICITLY_EXPIRED: an explicit provider expiry was reached at replay horizon.
- NEEDS_REVIEW: ambiguous/conflicting edits; further updates are blocked.

TP claims accumulate as claims, not executable-price hits. A compound message is
validated completely before any component is applied. A claimed target must exist
on the referenced signal. TP1 alone does not automatically trigger a policy move.
MOVE_SL_TO_ENTRY records ACTUAL_FILL_ENTRY_REQUESTED with a null numeric stop:
our actual fill price is unknown. A later numeric SL update records the requested
level; broker validity and risk approval are separate future checks. Moving SL
to entry does not guarantee breakeven after costs.

Replay defaults to the last retained revision's first receipt, not today's wall
clock. --as-of accepts an aware timestamp for a bounded availability view or an
explicit expiry check. Source publication/edit timestamps do not substitute for
local receipt. A later-retrieved parent can resolve a pending child only from the
later availability time. A parent revision newer than the update cannot supply
historical instructions. Equal-time ambiguities and late stale revisions/updates
are held unresolved. Chains are bounded at 32 links and cycles are rejected.

This is SOURCE_RECEIPT_REPLAY_NOT_ORIGINAL_DECISION: today's parser/lifecycle
processing is not claimed to have occurred when the historical message was sent
or received. Computation time is separately recorded. Deleted/unavailable history
cannot be reconstructed; --as-of cannot recover content already removed for privacy.
Every source, event, state and snapshot remains execution_eligible=false.

## Actual verification and conclusions

Agent ran the commands below and inspected actual saved files. Local real data:

- 200 retained historical revisions, 12 distinct valid signal messages.
- 9 compound update messages linked and applied to provider states. Nine signals
  now record TP claims and an actual-entry SL request; three retain numeric SL.
- 21 APPLIED events = 12 initial signals plus 9 updates; all 12 states TRACKING.
- 78 UNRESOLVED: 39 media, 29 unsupported signal formats, 4 missing reply targets,
  3 unparsed parents, 2 ambiguous global close requests, 1 invalid initial geometry.
- 101 IGNORED means no supported instruction pattern, not human-proven irrelevance.
- Repeated run: snapshot_written=false, parse_results_written=0; no duplication.
- Saved-file verification checks all 200 source hashes and events plus 12 signal
  references and dependency receipt/source chronology. Existing history checkpoint
  remains unchanged. Agent inspected sample linked event timestamps, stop modes,
  the real aggregate report and the saved synthetic final state.

The 110 P2 tests passed in the recorded verification run. They cover reviewed
update forms, ordinary commentary, reply chains/cycles, delayed parents/as-of,
future parent revisions, stale updates, edited messages, terminal states, target
consistency, explicit expiry, provider scope, durable replay, cache invalidation,
torn writes/compaction failure, locking and safe reports. One intermediate test
incorrectly flagged the harmless source_revisions_checked count label as an ID;
the check now tests the actual private identifier key. Final suite passed.

The saved synthetic selftest uses one invented signal, compound claim/entry-stop
request, reply-chain close and orphan cancellation. It verifies the resulting
provider close-requested state, the unresolved orphan, durable replay, repeat
write suppression and removal of the cross-message view during provider purge.
Real deletions/purge were not deliberately triggered on the owner's data.

Conclusion: the recorder/parser now supports a causal, inspectable instruction
timeline on this saved sample. No win rate, fill, P&L or profitability is proven.
Real new-message/edit/delete stream behavior remains unverified from a live post;
the earlier timed network test was connected but idle. No collection or MT5
connection was started in this task.

## Commands and conflicts

Open the existing repository in VS Code; select venv\Scripts\python.exe with
Python: Select Interpreter. Open PowerShell at repository root:

```powershell
.\venv\Scripts\Activate.ps1
```

No new dependency, editable install or .env edits required. .env.example keeps
ICMarkets and the commented Exness block unchanged. Existing P2_RETENTION_DAYS
is used for cleanup; no new timeout/risk configuration has been invented.

**Already run by the agent; no need to repeat now:**

```powershell
python -m unittest discover -s tests -p "test_p2_*.py" -q
python -m trading_app.services.p2_lifecycle_selftest
python -m trading_app.services.p2_lifecycle --provider fxtradingvision
```

Agent used the explicit existing venv interpreter. Tests should end OK. Selftest
prints P2_LIFECYCLE_SYNTHETIC_OK and writes lifecycle_selftest.json with invented
state/events. Lifecycle prints P2_LIFECYCLE_OK and P2_SAVED_LIFECYCLE_VERIFIED.
It enforces retention, refreshes parses automatically, rebuilds/saves the view,
reopens durable bytes and verifies them, then writes an aggregate summary.
There is no need to run p2_parse first. Its separate parser_summary.json is only
refreshed by p2_parse; lifecycle_summary.json is authoritative for this command.

**Optional saved-output inspection, safe while other commands run:**

```powershell
Get-Content .\data\p2\reports\lifecycle_summary.json
Get-Content .\data\p2\reports\lifecycle_selftest.json
python -m trading_app.services.p2_recorder status
```

First file has real-data aggregate counters only; second has synthetic example
state/events. Status describes the collector's last heartbeat, not lifecycle
progress. No background collector is left running.

**Optional future data collection; choose one collector command:**

```powershell
python -m trading_app.services.p2_recorder history --pages 1
python -m trading_app.services.p2_recorder record --history-pages 0 --seconds 60
python -m trading_app.services.p2_recorder record --history-pages 0
```

history advances the older-history cursor by at most one page per provider;
repeating fetches more history. Timed record performs recent-head recovery and
listens for 60 seconds, then STOPPED is normal. Untimed record keeps the terminal
busy until Ctrl+C. --history-pages 0 still performs bounded recent-head recovery.
Stop collection, then run p2_lifecycle to refresh the instruction timeline.

**Conflict:** login/history/record/parse/lifecycle/maintain/purge share the same
single-writer lock. P2_ALREADY_RUNNING means stop the other writer first. Status,
file-reading commands and synthetic tests do not conflict with collection.

For an explicit historical cutoff (optional; not needed for current verification):

```powershell
python -m trading_app.services.p2_lifecycle --provider fxtradingvision --as-of "2026-09-07T19:17:00+00:00"
```

It writes the current cached view at that cutoff; rerun without --as-of to restore
the latest retained-receipt view. No backdated trading eligibility is granted.
P2_AS_OF_INVALID or P2_AS_OF_REQUIRES_TIMEZONE means fix the timestamp syntax.

Offline cleanup while recording is stopped:

```powershell
python -m trading_app.services.p2_recorder maintain
```

It removes expired data and invalidates dependent views. Inactive chats do not
collect or clean data. Deliberate provider removal is still purge-provider; see
[p2_recorder.md](p2_recorder.md). Do not run real purge as a verification test.

## Files, persistence and failures

- signals/updates.py: full-match reviewed compound and contextual update forms.
- signals/parser.py: version 1.2.0, structured operation lists for compound updates.
- signals/lifecycle.py: build_lifecycle resolves references and replays events;
  summarize emits counters; verify_saved_lifecycle checks durable references/hashes.
- storage/journal.py: source_fingerprint/save_lifecycle and dependency invalidation.
  One latest projection is stored inside the existing private raw journal; events
  do not duplicate raw message bodies. Source or parse changes invalidate the
  entire projection and compact the journal, protecting cross-message privacy.
- services/p2_lifecycle.py: locked offline CLI, retention/parse/replay/verification.
- services/p2_lifecycle_selftest.py: invented persisted replay and purge checks.
- tests/test_p2_lifecycle.py: 27 additional regression tests; 110 total P2 tests.

The lifecycle object in ignored data/p2/raw/journal.jsonl contains private signal
fields/references and separate computed_at. It is a rebuildable view, not a new
PostgreSQL decision database or an immutable original-decision record. Any change
to source/parse dependencies, including deletion, expiry or purge, invalidates
it. Aggregated reports are timestamped historical summaries and are not live
inventories; they contain no raw message bodies/price fields/IDs. Backups and
forensic erasure limits remain as documented for the recorder.

P2_NO_RECORDED_DATA means record bounded history first. P2_UNKNOWN_PROVIDER or
P2_PROVIDER_BLOCKED means the alias is absent or privacy-blocked. P2_PARSE_REQUIRED
is an API caller error; the CLI refreshes parses automatically. Journal corruption,
source mismatch or P2_LIFECYCLE_VERIFICATION_FAILED must be investigated locally;
the command will not claim success or print private exception contents.

## Next part

BUILD_P2_BID_ASK_SHADOW_REPLAY: evaluate entry availability and signal paths with
ICMarkets bid/ask data, explicit costs and the agreed two-allocation reference.
Unresolved updates and missing price/history evidence must stay visible. No
orders, automatic P1 join, paid API, deployment or P2 ML training is enabled.
P1 remains paused with LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL saved.
