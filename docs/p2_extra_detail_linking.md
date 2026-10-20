# October 20: EXTRA and later-detail linking

## Linking rule implemented

`entry_context.latest` finds the last entry-bearing message in the same provider
and channel, using only messages received by the current observation. Publication
order and channel message IDs order same-second posts. Conflicting edits remain
blocking; future observations cannot select a target.

`provisional.parent` now resolves an unscoped EXTRA against that source's owned
original trade, including a previous detail message's alias. An explicit reply
takes priority. A newer rejected entry is a barrier, never permission to use an
older surviving position. With multiple plausible parents, implicit selection
uses the existing 300-second workflow context window. An older unique parent
still supports a fresh EXTRA; the freshness requirement applies to resolving
ambiguity, not to the age of an otherwise unique open position.

`provisional.detail_target` now binds an unscoped complete price message to the
latest short call. Two unconsumed calls no longer automatically make the details
ambiguous. Details for an accepted EXTRA modify **only that EXTRA's allocations**.
An explicit reply to the parent or an existing detail alias targets that trade.
The saved target mapping survives restart and prevents duplicate processing.

If the latest call was not executed, its details are recorded as
`P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED`: no older trade is amended, and the
details do not silently create a replacement entry. If that call's positions
have already closed, the result is `PROVISIONAL_DETAILS_NO_OPEN_ALLOCATIONS`.

## Actual channel sequence inspected

Saved VIP messages on October 20:

| Message | Dhaka time | Text/role |
|---|---|---|
| 17508/17509 | 20:30:15 / 20:30:27 | Older OPEN and its SELL details |
| 17521 | 20:38:28 | OPEN NEW GOLD SELLS |
| 17522 | 20:38:39 | OPEN EXTRA GOLD SELLSSS |
| 17523/17524 | 20:38:45 / 20:38:48 | Encouragement, not another entry |
| 17525 | 20:39:16 | SELL 4146-4147; TP1 4143, TP2 4130, SL 4160 |

The existing full saved-data replay uses 35 messages and 17,664 broker ticks.
After this fix:

- 17522 changes from ambiguous parent to `P2_GROUP_COUNT_LIMIT`: its parent is
  now identified as 17521, but two groups already occupy the saved capacity.
- 17525 changes from ambiguous details to `P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED`.
  Its EXTRA was not opened. Neither older group is silently modified.
- The replay still has eight simulated allocations and no controller halt.
  No extra trade is claimed merely because linking improved.

A separate replay starts with an empty simulated account at 17521 and uses the
same subsequent saved messages and broker ticks. This checks the accepted path
when capacity is available; it is a counterfactual, not actual account history.
The original full replay and its results remain separate.

Both replays use latest retrieved message versions, assumed 0.5-second receipt
delay and fake fills/margin. They test workflow behaviour, not strategy profits
or reconstruction of original edits/receipt timing.

## Executed results

491 distinct tests passed: 489 broad execution regressions plus 16 final focused
linking tests, with overlapping tests counted once. The broad suite includes the
15 supervised receive-loop cases. The separate nine-message capacity-available
replay opened four simulated allocations and confirmed two detail amendments on
the EXTRA, with no halt. The full 35-message replay retained eight allocations
and no halt. Saved JSON results and both HTML tables were inspected.

Read-only status retained the prior STOPPED/READY_TO_START snapshot and unchanged
settings digest. No start, stop, migration, recovery or order command was run.

## Verification and wrong-target protection

`tests/test_p2_entry_linking.py` covers actual reviewed wording/order with invented
prices, plus explicit older-parent replies, detail aliases, multiple unconsumed
calls, unknown replies, wrong sides, cross-channel replies, rejected newer calls,
future observations, changed sources, closed targets, same-second posts,
unique older parents, stale ambiguous context and lost amendment acknowledgements.

`tests/test_p2_controller_stream.py` also drives OPEN -> EXTRA -> unscoped details ->
close through the details reply -> next entry through the production receive loop
and supervisor. It checks that the parent's protection is unchanged.

The existing provisional test was updated: latest-EXTRA details now intentionally
select the child instead of rejecting both unconsumed calls as ambiguous.
No group limit, lot sizing, SL/TP policy, risk setting, approval or `.env` value
was changed. No Telegram connection, MT5 connection, trading start or real order
is needed for these saved-data tests.

## Commands

Open the repository in VS Code and select `venv\Scripts\python.exe`.

```powershell
.\venv\Scripts\Activate.ps1

# Offline linking and wrong-target regression tests.
python -m unittest discover -s tests -p test_p2_entry_linking.py -v

# Offline receive-loop/supervisor sequence tests.
python -m unittest discover -s tests -p test_p2_controller_stream.py -v

# Replay the saved full channel sequence, without connecting or trading.
python tests/replay_p2_channel_sequence.py --messages data/p2/incident_sequence_20261020.json --ticks data/p2/incident_ticks_20261020.npz --output data/p2/entry_linking_replay.json

# Optional read-only check of the owner's saved controller status.
python -m trading_app.services.p2_demo_run status
```

Successful tests end with `OK`. A capacity rejection in the historical replay is
expected under the unchanged two-group setting. The tests/replays were run and
their saved results inspected; repeating them is optional.

Report: `data/p2/reports/entry_linking/index.html`.
Inputs/outputs stay private and out of Git.

## Limits and next plan

This fixes Phase 2.3b/c contextual linking and adds Phase 2.3f verification.
An unknown reply, conflicting edit, missing owned parent or stale ambiguous
context still cannot authorize guessing. Unscoped details apply to the latest
call, not automatically to both parent and EXTRA; an explicit reply or basket
instruction is required to target a different trade or multiple trades.

Next: observe this behaviour during the owner-started demo run and inspect any
new wording or linking rejection with its full message sequence. Phase 2.1-2.2
operational acceptance and separate Phase 3 research remain. Passing this slice
does not certify every possible channel message.
