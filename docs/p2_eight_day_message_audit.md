# Eight-day Telegram execution audit — October 29

**This was not a clean operational pass. The report preserves misses and failures.**
Eight UTC activity dates: October 20, 21, 22, 23, 26, 27, 28 and 29. The refreshed read-only
snapshot was captured 2026-10-29 17:41:24 UTC (23:41:24 Dhaka); October 29 is
partial. Seven messages received during the work are included. Do not treat this
frozen report as the final close of that day. The original snapshot is retained locally.

Private, ignored report: `data/p2/reports/eight_day_audit/index.html` and `report.json`.
Every retained message has its text, revisions, publication/receipt times, reply,
saved controller decision, current offline interpretation, detail aliases and
associated native execution/management evidence. Filter by date, ID, wording or
reason. Private per-message review notes and all account/channel evidence remain
under that ignored directory, not in Git.

| UTC date | Retained messages | Actionable / needs review | Live receipt | History only | Filled allocations | Filled signal groups |
|---|---:|---:|---:|---:|---:|---:|
| Oct 20 | 156 | 58 | 29 | 29 | 3 | 2 |
| Oct 21 | 193 | 91 | 17 | 74 | 10 | 5 |
| Oct 22 | 292 | 112 | 31 | 81 | 13 | 7 |
| Oct 23 | 94 | 51 | 39 | 12 | 19 | 10 |
| Oct 26 | 255 | 64 | 52 | 12 | 24 | 12 |
| Oct 27 | 167 | 55 | 14 | 41 | 6 | 3 |
| Oct 28 | 154 | 47 | 26 | 21 | 12 | 6 |
| Oct 29, partial | 153 | 40 | 40 | 0 | 22 | 11 |
| Total | 1,464 | 518 | 248 | 270 | 109 | 56 |

There are 2,020 retained revisions. Actionable/review includes management, HOLD,
and explicit instructions lacking a safe interpretation; it does not mean 518
new trade signals. Fill counts use native fill date, not publication date. Four
filled groups lack a retained source in this selected message set; the report
lists their broker evidence without resurrecting deleted channel text.

Among actionable/review messages: 52 have native entry-attempt evidence, 51 have
management-event evidence, 30 have detail-link evidence, 44 were received but
not understood, 47 have saved blocking decisions, 24 lack a confirmed action
record, and 270 have no live receipt in the retained journal. These are evidence
categories, not a success/failure score. Some native attempts are partial; some
management events are blocked. Inspect each allocation/operation. No-live-receipt
does not establish the exact downtime cause or prove the message was absent.

## Repairs in this change

- Reviewed complete-clause variants for OPEN again/new/extra, observed spelling
  errors, hedge + retain-opposite wording, basket stop updates, close-at-entry
  variants, close-at-range, and explicit TP amendments with explanatory text.
- Additional-entry plus explicit hedge marker now reaches the hedge path instead
  of being interpreted only as context. Existing ownership, exposure, sizing and
  capacity checks still apply.
- A short OPEN/EXTRA is a new entry boundary. An unresolved full close still blocks
  its first replacement, but cannot poison every later independent short entry.
  A compound close-then-open is not incorrectly treated as a completed boundary.
- A replied-to instruction to remove the prior SELL LIMIT uses existing pending
  cancellation. A SELL cancellation cannot cancel a BUY pending group, even with
  a contradictory reply. Unknown replies, filled orders and stale receipts do
  not get blindly canceled. First-observed edit handling uses normal delivery
  and conflicting-revision guards rather than rejecting every edit timestamp.
- Successful amendments accompanied by TP claims/size annotations no longer
  falsely report PARTIAL_OR_BLOCKED. The annotations stay in the evidence; actual
  rejections, unresolved targets and unexecuted entry clauses still block.
- Offline evidence-audit CLI and repeatable fake-controller daily sequence test.

Seventy-five actionable/review messages have wording recognized by the new code
that was unsupported by the pre-change interpreter; 42 have live-receipt records.
This is not 75 recovered trades, and it does not establish that all passed risk,
timeliness, exact linking or broker checks. Size annotations never change lots.

The final received OPEN/details/TP1 sequence was also inspected: two native fills,
details updated, and ALREADY_PROTECTED on the remaining allocation. Its old
PARTIAL_OR_BLOCKED label came from the context-only TP claim, not an SL failure.

Earlier repairs remain relevant: floating-point price-step normalization, safe
no-send quote retries, explicit EXTRA after a skipped parent, guarded SLTP retries,
five-minute accepted conditional exits, edited NEW first receipt handling, and
execution isolation that preserves Telegram recording. See the linked existing
documents in the handoff. These fixes do not erase historical misses.

## What remains

The private review lists 15 specific messages needing further treatment or a
clear rejection. Remaining engineering includes pending-order contract replacement,
compound SL amendment plus a new entry in the same message, priced additional
entries inside commentary, and exact ordinal/multiple-price trade references.
Directionless/conditional fragments and retrospective “out at entry” wording
must not select an arbitrary trade. One provider BUY contract has invalid SL
geometry; guessing its intended price is not a bug fix. Retaining a pending order
does not silently extend the approved expiry.

An explicitly replied close-at-entry with explanatory text was missed on October
26, and the referenced two allocations later closed negative. The audit links
that evidence; it does not claim the losses would certainly have been avoided
without proving a timely executable quote at the required price.

Complete Telegram server history, deleted/media-only instructions, missing old
decision records and cross-ledger atomicity are not certified. Snapshots were read
independently while the controller ran. Missing evidence is not a pass. Formal
ten-day operational acceptance remains open; failed days remain test evidence.

## Verification completed

466 distinct automated tests passed: a 463-test broad run plus 115 affected tests
rerun after the reporting repair, including 3 newly added cases. The audit renderer
was also rechecked 5/5. Initial test failures are retained in local regression logs;
the short-entry boundary regression they exposed was repaired before the passing
runs. Full test IDs/results: `data/p2/reports/eight_day_audit/final_verified.json`.

All 1,464 retained messages were processed in the eight daily fake-controller
streams. Six streams had no execution halt. Two correctly blocked further orders
after invented sparse quote jumps made the fake account equity negative; both
continued recording subsequent messages. These are expected account guards, not
claims that the actual account lost that money or that every historical trade
would now succeed. No real test orders. This is not exhaustive coverage of every
possible wording, broker failure or timing interleaving.

Final inspected saved status at 17:40:25 UTC: CONNECTED_IDLE, heartbeat 0.9 seconds,
execution_paused=false, last_error=null, same started_at and same settings digest,
one open allocation. These are that snapshot's facts, not a future health promise.

## Run and test

Open this repository in VS Code and select `venv/Scripts/python.exe`. From its
PowerShell terminal, without activating a new trading session:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_message_evidence_audit --snapshot-dir data/p2/reports/eight_day_audit --dates 2026-10-20 2026-10-21 2026-10-22 2026-10-23 2026-10-26 2026-10-27 2026-10-28 2026-10-29
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_reviewed_eight_days.py -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_message_evidence_audit.py -v
.\venv\Scripts\python.exe tests/replay_p2_eight_day_smoke.py --snapshot-dir data/p2/reports/eight_day_audit
.\venv\Scripts\python.exe -m trading_app.services.p2_demo_run status
```

The audit command reads frozen local files and writes only the local report.
Missing snapshot files mean evidence is unavailable; do not fabricate empty ledgers.
Unit tests should end `OK`. The sequence test uses retained message wording with
synthetic quotes and isolated fake accounts, including three-group/equity-stop
policy checks. It is not a profitability backtest or a native demo execution.
Its guard-triggered negative-equity scenarios must not be called software crashes
or suppressed to obtain a green result. Report actual outcomes separately.

No `.env.example` change is needed; ICMarkets/Exness presets remain untouched.
Risk settings, approvals, existing positions and the running controller were not
changed. The running process still reports grammar 10 / parser 1.4.3; new files
are grammar 11 / parser 1.4.4 and load only after an owner-authorized restart.
Do not restart automatically. Normal start/stop/recovery instructions remain in
[p2_project_start_commands.md](p2_project_start_commands.md).

Phase mapping: Phase 2.3a/b/c/f repair and evidence work; Phase 2.1–2.2 operational
acceptance remains. ML is owned by the other chat. MetaApi migration follows the
ten-day acceptance and has its own migration tests. No whole-phase pass claimed.
