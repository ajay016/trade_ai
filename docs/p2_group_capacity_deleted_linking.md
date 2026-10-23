# Three-group capacity and deleted-source management

Latest owner request, October 23, 2026: **three signal groups**, normally six trades.
This supersedes the earlier unlimited-count request. Retain equity/risk checks and
deleted-message repairs; do not restart the controller.

Current three-group update: **68 offline tests passed**. Saved policy returned
`P2_GROUP_COUNT_LIMIT_STAGED` with `max_groups: 3`, effective `NEXT_SESSION`.
No restart or orders; existing settings and base approvals remain unchanged.
Run `python -m unittest discover -s tests -p test_p2_three_groups.py -v` to test
the current cap. The earlier 315-test result below covers the deleted-source work.

## What changed

- The old limit counted **signal groups**, normally two allocations each. Two groups
  normally meant four automated trades. A partial group also occupied one slot.
- A signed `EQUITY_RISK_GROUP_CAPACITY_V1` sidecar sets the numerical group cap to three
  on the next session. Repeated explicit linked entries are no longer rejected solely
  because an original already has a child. Direction, ownership and parent checks remain.
- A new reservation generation copies every old group/leg and snapshot, including
  pending/unknown exposure. Adoption is idempotent; it does not reset history, approvals,
  halt state, risk usage, or broker exposure. The old ledger remains preserved.
- Equity tiers, equity90/SL32, temporary SL20/TP1 5/TP2 10, quote/entry-distance checks,
  free margin, gross risk accounting and manual exposure rules are unchanged.
- Deleted Telegram source text is never restored. Exact native requests and deletion
  tombstones identify owned allocations. Unrelated later details can proceed; fresh
  exact replies/reply chains and explicit side/basket instructions can manage those
  verified allocations. Unscoped instructions cannot fall back to an older survivor.
- Deleting an executed validation source no longer disables management: its signed
  proof must match this account/settings and a verified native fill or closed history.
  Unsent rehearsal, privacy removal, altered sources and unknown ownership do not qualify.
- Manual trades are included in funding but excluded from all management targets.

## Use

Open the repository in VS Code and select `venv/Scripts/python.exe`.
These commands use the activated virtual environment.

```powershell
# Stage the three-group limit only: no stop/start or orders.
python -m trading_app.services.p2_group_capacity --max-groups 3

# Read the running process status.
python -m trading_app.services.p2_demo_run status
```

The staging success code is `P2_GROUP_COUNT_LIMIT_STAGED`, effective `NEXT_SESSION`.
On an operator-controlled restart, ordinary `run` (or read-only `resume` if a halt
requires it) adopts the staged policy. Status then shows `max_active_groups: 3`
and `group_capacity_policy: COUNT_LIMITED`. Three groups normally mean six
automated trades; a partial or pending group also occupies a slot. A currently running old session still reports its old limit.

See [p2_project_start_commands.md](p2_project_start_commands.md) for stop, resume,
start and status. No restart was performed by this implementation.

## Tests and practical limits

`tests/test_p2_group_capacity_deleted.py` exercises three/four simultaneous groups,
OPEN/EXTRA/later details, deletion, SL/TP amendments, TP1 close and runner protection,
TP2 close, duplicates, wrong/cross-channel replies, manual exclusion, conditional
exits, chronology barriers, insufficient funding and migration without orders.
The production receive loop/supervisor and native adapter run against fake transports
and broker responses. Incident wording and sequence structure are reproduced with
synthetic prices/accounts; this is not a claimed replay of exact historical fills.

```powershell
python -m unittest discover -s tests -p test_p2_group_capacity_deleted.py -v
```

Success is `OK` with no failures/errors. The broader verification log is local at
`data/p2/capacity_deleted_complete.log`: **315 tests passed**, zero failures/errors.
The additional staging-isolation regression also passed. The policy was actually
staged with zero orders and unchanged settings/approval hashes. The original
controller session remained CONNECTED_IDLE with max2; restart remains the owner's action.

Not every message becomes an order. Unknown ownership/submission, insufficient funds,
stale/out-of-range prices, invalid broker stops and ambiguous targets can still block.
A fourth group is rejected until a slot frees; it is not queued or automatically replayed.
An old missed signal is not replayed. Deleted text cannot supply a new entry contract;
ambiguous details referring implicitly to a deleted newest entry remain blocked.
Fresh explicit close/SL/TP instructions use owned allocation identity instead.
No real orders were sent in testing. Passing simulation does not guarantee all broker
or network failures; ten trading days of operational acceptance remain separate.

## Plan

Phase 2.3e/f execution reliability maintenance. Deploy on the owner's next restart,
then verify status and collect operational evidence. Continue Phase 3 offline ML
without changing the trading controller. Complete the ten trading days before
MetaApi integration and its separate migration acceptance.
