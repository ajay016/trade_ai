# VIP workflow review: 12–16 October 2026

Reviewed on 18 October. This is an evidence review, not a runtime implementation
or a profitability backtest. All times below are Asia/Dhaka (UTC+6).

## Coverage and method

Retrieved 9 bounded pages through the existing authorized VIP user session,
crossing the start of the requested week. The export contains 780 accessible
unique posts published from Monday 12 October 02:39:08 through Friday 16 October
23:58:23. Read every available text/caption; 8 posts have no text/caption and their
media contents were not inspected. Historical retrieval on October 18 cannot
recover deleted messages or guarantee original pre-edit wording/receipt times.

Private source: `data/p2/reports/week_messages_20261012_16.json`.
Private report: `data/p2/reports/week_workflow_20261012_16/index.html` and
`report.json`. These contain channel content and stay ignored by Git.
One-off offline analysis: `data/p2/analyze_week_workflow_20261018.py`.
Source SHA256: `f36911eec0913af1359791a1e5f24d88d57aed92b96eb71ad74d641fdd644039`.

Labels were assigned after reading messages, with explicit IDs for close/add/SL
correction/hold/hedge categories and inspection of all SL-to-entry matches.
Counts describe identified management categories, not every conversational
preparation, limit-activation prompt or claimed outcome. A TP-hit claim alone
does not establish a broker fill or closed position. Source corrections remain
separate posts, not retroactive fixes to an earlier snapshot.

| Day | Accessible posts | Initial signal posts | Identified management posts |
|---|---:|---:|---:|
| Mon 12 Oct | 101 | 12 | 26 |
| Tue 13 Oct | 108 | 15 | 22 |
| Wed 14 Oct | 132 | 20 | 28 |
| Thu 15 Oct | 259 | 17 | 23 |
| Fri 16 Oct | 180 | 15 | 29 |
| Total | 780 | 79 | 128 |

The 128 distinct management posts include overlapping categories: 61 SL-to-entry,
31 explicit close/exit, 19 add-position, 16 numeric SL/amendment/correction,
5 keep-open, 1 explicit hedge, 1 TP amendment, 1 allocation fragment and
1 implied TP1 close. Only 54 have explicit reply links; 74 do not.
Of 127 management posts with a preceding tagged trading post on the same day,
23 followed that post within 60 seconds and 60 within 5 minutes; median 371
seconds. This measures proximity to the preceding signal/management post,
not a claim that every management-to-management interval is that short.

## Concrete overlapping sequences

- Monday: SELL ideas 16241 (19:07:49) and 16246 (20:08:22) later receive separate
  TP1 and TP2 instructions. Their TP2 close messages 16256 and 16257 arrive at
  20:17:29 and 20:17:38: only nine seconds apart, targeting different ideas.
- Tuesday: three limit ideas 16301–16303 arrive between 02:42:21 and 02:44:01
  (100 seconds). Post 16304 explicitly asks followers to place all three.
- Tuesday: BUY 16311 is followed at 15:27:48 by 16314 explicitly retaining BUYs
  while hedging with SELLs. SELL 16315 follows one minute later. At 15:55:17 the
  channel closes the replied BUY around entry, then at 15:55:35 keeps SELLs open.
  Replacing the BUY with a SELL would not implement the requested hedge.
- Thursday: BUY 16876 receives an early close-around-entry message 16877 after
  a reported near miss of TP. Later BUY 16889 receives another early exit,
  16891. Waiting only for fixed target/stop prices misses these instructions.
- Friday: the channel corrects SL through 17037–17039, then introduces BUY
  17040 while older BUY ideas 17030 and 17035 still have channel management.
  From 19:35:24 through 19:40:50 it separately manages TP1, TP2 and entry closes
  for those three ideas. These are channel lifecycle statements, not proof that
  our account held all three.
- Friday: BUY 17089 at 21:16:27 receives close-at-entry 17090 at 21:20:40,
  only 4 minutes 13 seconds later, without an intervening TP1 claim.

## What existing code and saved execution evidence show

Offline interpretation of the 128 reviewed management posts: 88 INTERPRETED,
40 UNSUPPORTED. Interpretation is not proof of correct ownership binding,
broker submission or confirmation. Examples of unsupported phrases include
close-around-entry variants, fragmented corrections and the explicit hedge.
Initial parser: 70/79 parsed; 8 invalid price geometry and 1 unsupported header.
Do not call all 79 executable signals or silently repair erroneous stops/targets.

The last saved controller status is FAILED at Friday 19:19:53, signal-risk-4,
P2_DEMO_HALTED, with one position at that old snapshot. Its heartbeat is stale.
This review did not query current broker positions, so current exposure is unknown.
Saved native submissions for the week contain three allocations: a Friday pair
on 16995 cached CLOSED (+2.94 and +8.57), and the first allocation on 17040.
The latter has a saved adverse fill difference of 0.171 and an unresolved partial
pair. Its cached broker evidence has SL=0.0, while the original request has
SL=4147 and TP=4164. That discrepancy needs broker reconciliation; this review
does not establish its cause or current protection. The controller halted before
the 19:35–19:40 close instructions. Do not report +11.51 as complete weekly P/L.
The retained native management ledger contains no confirmed management actions
dated October 12–16; absence here is not evidence about manual MT5 actions.

## Conclusion and next implementation

The owner's structural concern is supported: this channel manages several ideas,
two allocations per idea, additions, corrections and occasional explicit hedges.
One-active-pair execution and narrow phrase recognition do not faithfully follow
that workflow. This review does not prove copying every instruction profitable.
Some numeric SL changes widen exposure and need aggregate risk checks.

Next concrete corrective slice belongs to existing Phase 2.3a–d: use these
reviewed sequences to cover correction/amendment and close wording, retain
causal source chains, bind each action to its owned idea/allocation, and verify
idempotent broker action/reconciliation. First reconcile the saved partial fill
and protection discrepancy; do not replay old entries or closes automatically.
Then Phase 2.3e/f must exercise bounded concurrent ideas and explicit hedges
under aggregate exposure/margin limits, with full-sequence acceptance. Existing
scaffolding/tests do not constitute operational acceptance (2.1–2.2).
ML remains a separate evaluated decision aid. It is not required to justify
following an explicit applicable close, and cannot repair a halted controller.
P1's research work and next step remain untouched.

## Work performed and validation

Ran read-only saved-status/journal/ledger inspection, authorized bounded history
retrieval, and the offline report script. Checked unique message IDs, daily sums,
128 interpretation totals, all example references, and every SL-to-entry match.
No runtime edits, runtime regression tests, account setting changes, broker
connection, orders, closes, controller restart, model training or .env edits.

To open the already generated local report from the repository terminal:

```powershell
Start-Process ".\data\p2\reports\week_workflow_20261012_16\index.html"
```

Optional offline regeneration (already run; no need to repeat):

```powershell
.\venv\Scripts\python.exe .\data\p2\analyze_week_workflow_20261018.py
```

This one-off helper and its source are local ignored artifacts, not a newly
supported application CLI or a command to start trading.
