# Management receipt repair — 30 September 2026

## TP2 follow-up - 30 September 2026, 14:59 Dhaka

Inspected actual saved VIP TP2 close receipt at 14:56:03.945 Dhaka. Wording was
understood as CLOSE allocation 2, but decision P2_MANAGEMENT_PRE_SESSION_OR_REVISED
blocked it because an identical EDIT arrived 32 microseconds later. Controller
status still showed started_at 08:31:35 UTC: the existing process had not loaded
repair 11a5441. This is the same revision-guard defect, not language ambiguity.
At the 08:59:33 UTC snapshot one runner was open, SL at entry4201.969, TP4186.
No close or restart was issued by the agent; no claim about subsequent exposure.
Added a specific TP2-after-confirmed-TP1 fake regression with NEW+identical EDIT
and repeat delivery: all26 management execution tests passed in7.464s. Earlier
100-test repair result remains separate. No additional runtime change needed.
Owner must restart once to load11a5441; restart does not replay the old TP2 close.
That existing position requires an explicit owner decision/manual close if an
immediate exit is wanted. Do not silently reroute stale messages into orders.
Phase2 dynamic operational acceptance remains pending. Research plan unchanged.

## Observed incident (Dhaka time)

The active controller received the VIP original signal at 14:39:07 and opened two
0.01-lot SELL allocations at 4201.969. At 14:42:19 it received an explicit TP1 close.
The parser correctly interpreted CLOSE allocation 1. A near-simultaneous EDIT had
identical text and reply metadata, but the controller rejected the original as
P2_MANAGEMENT_PRE_SESSION_OR_REVISED solely because another revision existed.
At 14:42:36 the separate instruction "Move SL back to entry" was received but its
wording was unsupported. These were actual missed management instructions.

Saved broker evidence inspected at about 14:51 shows TP1 subsequently closed by its
broker target at 14:51:01.635, price 4197, realized +$4.97. At 14:51:01.816 the
controller confirmed runner SL 4201.969 (actual entry), retaining TP2 4186.
The remaining 0.01-lot TP2 position was open at that snapshot. This later successful
transition does not excuse the earlier missed close. It is not a claim about the
position after that snapshot. No manual broker connection or order was made by
this investigation; these observations come from the running controller's ledger.

## Repair

- `signals/management.py::conflicting_management_revision`: exact content,
  publication time, reply, media and group identity must agree across revisions.
  A metadata-only edit no longer suppresses the original live NEW instruction.
  Actual content/link changes and deletion/redaction still block. EDIT events
  themselves remain ineligible; stale/history/pre-session guards remain.
- `signals/management.py::interpret` version management-review-1.1 recognises the
  complete phrase "Move SL back to entry". Conditional/negated wording still fails.
- `demo/controller.py::persist` uses the new conflict check for management only.
  Initial orders, pending cancellation, sizing and risk rules are unchanged.
- Management tests cover batched original/identical edit, changed text/link/time,
  edit-only input, tombstones, repeated delivery and the newly observed SL wording.

No .env edits or new dependencies. Both broker example blocks remain unchanged.
No old instruction is replayed. No bot stop/start, manual close or SL change was
performed by the agent. Existing running Python must restart to load the repair.

## Verification and owner commands

Before repair, two new regression cases failed with zero management calls. After
repair, all 100 targeted management/controller/native tests passed in 15.823s. Offline inspection of both saved original messages now returns
INTERPRETED with no conflicting revision; original historical decisions are kept.
Fake tests establish these behaviours, not error-free broker operation.

Already run, no need to repeat:

```powershell
python -c "import unittest; patterns=['test_p2_management*.py','test_p2_demo_controller.py','test_p2_native_broker.py']; suite=unittest.TestSuite(unittest.defaultTestLoader.discover('tests',pattern=p) for p in patterns); result=unittest.TextTestRunner(verbosity=1).run(suite); raise SystemExit(not result.wasSuccessful())"
```

To load the repair: press Ctrl+C in the current trading terminal and wait for its
prompt. This does not close the remaining position. Do not run two controllers.
From the repository with the existing venv interpreter selected in VS Code:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In a second terminal:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_management_audit
Start-Process ".\data\p2\reports\management_audit\index.html"
```

Check a recent heartbeat, no last_error, CHANNEL_MANAGEMENT_V1 and runner policy
ENTRY_AFTER_CONFIRMED_TP1_CLOSE. If a genuine saved halt appears, inspect its cause;
do not delete ledgers/halt files or force flat-only recovery with an open trade.
The old close is never redirected to TP2. A fresh applicable TP2 instruction can
manage the runner after restart, subject to the existing guards.

## Plan

This repairs Phase 2.3b/c management delivery and execution routing; Phase 2.3d
runner protection worked in the observed broker event. Phase 2.1–2.2 operational
acceptance remains pending, now including real NEW+EDIT receipts. Phase 4 bounded
exit-model comparison remains the research next step; this repair adds no ML.
