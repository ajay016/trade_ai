# P2 fixed Exness stop comparison — 17 September 2026

This implements Stage 2's fixed historical comparison. Stage 3 demo execution is
still unimplemented; there are no order-sending functions in this workflow.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Frozen experiment

Run: `20260916T180356Z-56750116`. Publication window: 18 June 2026 00:00 UTC
through 16 September 2026 00:00 UTC (exclusive): 90 days. Select up to 500
recognized initial signals in chronological publication order, first retained
revision per message, before retrieving outcome prices. The existing parser found
139 initial signals in 5,080 messages/5,084 revisions within those dates.
There were also 228 parsed compound updates, one SL amendment and one close;
2,379 revisions were irrelevant and 2,336 unparsed. Those unparsed messages are
not certified as non-signals. This is the recognized-format cohort, not an audited
claim to contain every signal ever published by the channel.

Backfill was stopped once it passed the requested dates. Retained journal:
6,953 revisions, publications 20 May–16 September. Extra messages outside the
frozen dates do not enter the study. They remain under existing local retention.
Old edits/deletions or missing history cannot be reconstructed. All 139 selected
initial snapshots have edit timestamps: delays are 0–4 seconds, median one second.
They activate at that retained edit time plus scenario latency, not an invented
original receipt. The selected publications span June 29 13:59:35 through
September 15 16:38:22 UTC; no recognized initial signal was selected in the
earlier part of the requested window.

Both policies use identical Exness XAUUSDm bid/ask paths, two equal allocations,
initial TP1/TP2 and SL, one-second delay, 0.10 price-unit adverse slippage, and
market entry on the first actionable quote with a 2.00 maximum fill deviation.
These are frozen exploratory assumptions, not chosen demo operating settings.
The window includes five minutes before publication and five hours after it.
Incomplete positions are unresolved, never forced closed or called losses.
Later provider updates are excluded equally to isolate the initial-level stop
comparison. This is not a reproduction of the provider's full discretionary trade
management. TP3/TP4, training and orders remain excluded.

A: keep original SL. B: move the remaining allocation to its actual entry after
TP1, subject to the same modeled delay. Historical broker acceptance is unknown.
A stop before TP1 applies to both allocations. A TP2 after a moved-stop exit is
credited only to the original-SL counterfactual if that path actually survives.

## Data and operational behavior

Count queries request at most 20,000 ticks. Pagination overlaps the final whole
second and deduplicates identical timestamp/bid/ask tuples; distinct quotes at the
same timestamp remain alternatives. A full non-advancing second is flagged rather
than skipped. Each page is hashed, saved, reopened and checked. Resume reuses
verified pages. Each signal worker has a 60-second deadline; a failed worker stops
further requests instead of retrying the entire cohort indefinitely.

Reports distinguish data gaps, ambiguous paths, no entries, open allocations and
completed paired outcomes. The declared quality threshold is 60 seconds between
quotes on the required path. Gaps after BOTH policies close do not erase those
completed paths. This threshold does not claim that all missing ticks are detected.
Real receipt time remains separate from historical event time.

Realized gross drawdown uses exit-time P&L on the matched completed subset. It is
not mark-to-market account drawdown. Observed overlapping allocations are censored
at the fixed cutoff and exclude unusable/ambiguous paths. Price-unit totals are
normalized to one combined exposure unit; they are not USD profit. Net account
profit remains unknown without complete cost/fill/risk modeling.

## Files and functions

- `p2/shadow/historical_replay.py`: explicit stop policy and provider-update switch;
  default behavior remains move-after-TP1. Avoids unnecessary branching on single
  quotes and stops processing after every alternative is terminal.
- `p2/shadow/stop_study.py`: frozen chronological selection, resumable count-page
  windows, quality inspection, paired policy results, timing and summary metrics.
- `services/p2_stop_study.py`: freeze/collect/report CLI, immutable hashed plan,
  source-change guard, bounded native workers and shared recorder/quote locks.
- `p2/shadow/stop_study_report.py`: escaped local timing table and JSON report.
- `p2/storage/live_report_cache.py`: extends source-dependent report cleanup to
  the stop-study report. Detailed results also live in the scrubbed journal;
  deletion/expiry removes derived prices and detached reports.
- `tests/test_p2_stop_study.py`: policy tradeoffs, stop chronology, selection,
  pagination/resume, same-second saturation, source-change and privacy tests.

## Commands

Open this folder in VS Code and select `venv\Scripts\python.exe`. No installation
or .env edit is needed. ICMarkets and commented Exness blocks remain unchanged.
The following experiment was ALREADY frozen; do not freeze a duplicate or restart
Telegram history merely to run the existing report.

```powershell
.\venv\Scripts\Activate.ps1
# Already run: bounded backfill, stopped after passing the study dates.
python -m trading_app.services.p2_recorder history --pages 100
# Already run: immutable experiment selection.
python -m trading_app.services.p2_stop_study freeze --start 2026-06-18T00:00:00Z --end 2026-09-16T00:00:00Z --limit 500
# Collect/resume ONLY if the report has pending windows; reuses saved batches.
python -m trading_app.services.p2_stop_study collect --run-id 20260916T180356Z-56750116 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --max-signals 500
# Rebuild offline from verified saved pages; no broker or Telegram connection.
python -m trading_app.services.p2_stop_study report --run-id 20260916T180356Z-56750116
# View the existing local timing report without recomputing it.
Start-Process .\data\p2\reports\stop_study\index.html
# Automated P2 suite, already run by the agent.
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Do not run collect/report beside another recorder or quote writer. No process is
a service or a VPS deployment. Stop with Ctrl+C; completed pages survive.
P2_ALREADY_RUNNING means another writer owns the lock. P2_STUDY_SOURCE_CHANGED
means recorded data changed or expired: do not edit the fingerprint to bypass it.
A timeout is an incomplete download, not a losing signal. `pending: 0` means all
selected cases were evaluated, not that every case had complete usable prices.
The report is invalidated after source changes; rebuild only against the matching
retained source. Data, reports and sessions stay out of Git.

## Results and next step

Collection and the final offline report ALREADY ran successfully. All 139 windows
were evaluated: 655 verified batches, 1,608,582,518 bytes (~1.61 GB), and 11,564,076
in-window quote observations summed across signal windows. The latter includes
cross-window overlap and is NOT a globally unique tick count. Every saved batch
was reread/verified by the final report. The JSON contains 139 records; the HTML
contains 139 case rows plus its header. No process remains collecting.

| Final category | Cases |
| --- | ---: |
| Both policies reached TP1 and TP2 | 77 |
| Original SL survived to TP2; moved SL exited early | 12 |
| Original SL hit before TP1, under both policies | 9 |
| TP1 then original SL; moving SL reduced the loss | 1 |
| Open, no entry or ambiguous outcome | 33 |
| Insufficient price-path coverage | 7 |

The 99 completed, usable paired cases produced normalized gross price-unit totals
94.8530 keeping original SL versus 82.3885 moving after TP1: original SL ahead by
12.4645. At an ILLUSTRATIVE 0.01 lot EACH allocation (0.02 total) and the verified
100-ounce contract, this is $189.706 versus $164.777, before commission/swap and
without actual fill/broker-acceptance claims. This is a reporting conversion, not
approved position size. Observed bid/ask and declared 0.10 slippage are included.
The 40 other cases are not called losses, winners or included in those P&L totals.
Across all 139, 29 cases were rejected by the fixed entry-deviation cap and three
had unsupported entry/target structure; these overlap the quality categories.
There are also unresolved and same-timestamp alternative paths.

Realized gross drawdown on the same paired subset: 72.1780 versus 73.9120 normalized
price units (illustrative $144.356 versus $147.824). These omit intratrade equity
and incomplete paths. Observed peak exposure was six allocations/three signals;
this is not an approved risk limit or proof all overlap was captured.

Examples inspected from saved data:
- June 29, 14:44:02 UTC signal: TP1 +237.819 seconds; moved-stop exit +400.925
  seconds; original-SL path reached TP2 +2389.501 seconds. This directly confirms
  the owner's concern about stopping a survivor before its later TP2.
- July 7, 11:21:57 UTC signal: original SL before TP1 at +2863.432 seconds,
  under both policies. Earlier small samples did not establish universal success.
- June 29, 13:59:35 UTC signal: TP1 +86.719 seconds; original SL +945.443 seconds.
  Moving SL exited at +134.372 seconds and substantially reduced that loss.

The initial collection process used the earlier conservative whole-window quality
check and reported 83 paired completions. The final offline pass correctly checks
the necessary path through BOTH exits: gaps occurring after both exits cannot
change a completed result. That yields the final 99 above. Prices, frozen signals,
entry assumptions and stop rules did not change. This chronology correction is
covered by a targeted test; no outcome-driven parameter search was performed.

Conclusion: keep the original SL as the proposed first demo policy. The fixed
comparison is complete; do not add another historical tuning stage. It supports a
controlled demo experiment, not guaranteed profitability or real-money approval.
Next is Stage 3: implement demo-only orders/management with original SL, two equal
allocations, duplicate/restart protection, broker checks and stop switch. Present
exact combined lot/risk/exposure/loss-limit settings for owner approval; validate
one fresh shadow signal and fault cases, then inspect the first approved demo
order. There is no executable demo command yet. No extra ML/VPS/P1 dependency.

The recorder maintain command also ran after collection: zero expired messages;
it refreshed the stopped recorder status without changing the frozen source.
The final report was generated at 2026-09-16T18:28:08 UTC.
Automated checks: 417 P2 tests passed in 19.920 seconds, including eleven new
stop-study tests. Earlier targeted checks passed too. Software tests verify
implementation behavior, not signal profitability or actual broker execution.

A final targeted run passed all eleven stop-study tests after adding offline
progress output. Full-suite and actual broker evidence remain distinct.
