# P2 chronology, interpretation and next implementation

Latest implementation update, 10 September: the automatic signal-path report is
now built and verified (267 tests); see [p2_signal_report.md](p2_signal_report.md).
Next implementation is account-cost evidence, then broker/risk constraints and
prospective shadow. Older next-report statements below record the earlier plan.
The separate future research/training boundaries remain unchanged.

Owner clarification and saved-data visual review, 10 September 2026.

## What is concluded

For the five selected signals in run 20260910T103112Z-598a3155, the saved
touch-market scenario (one-second declared delay, 0.10 adverse slippage per fill,
unknown fees, two equal allocations) completes entry -> TP1 -> remaining SL moved
to entry -> TP2 for every case. No simulated SL exit interrupts those paths.
This is a definite result for that dataset/scenario. It is not actual execution,
a population win rate, or a promise of future profitability. Saying profitability
is unproven does not mean the system has been shown to be unprofitable.

Each completed signal earns 4.30 gross price units; the sum is 21.50. A hypothetical
full initial-SL exit BEFORE TP1, under the same declared slippage and equal-weight
exposure, would lose respectively 27.20, 25.20, 23.20, 26.20 and 27.20 price units.
Those losses DID NOT occur in the sampled paths. One such loss could exceed the
five observed gross wins combined. This payoff asymmetry, the small exploratory
sample, missing historical receipts/edits and unmeasured costs/execution explain
why a positive sample result is not a final account-profitability finding.

## What was tracked, and the actual timestamps

These five signals were reconstructed using broker tick history downloaded later:
five minutes before through five hours after publication, 535466 distinct quotes.
Source timestamps and actual later retrieval receipts stay separate. This was not
live receipt-time collection of those signals. No new collection or orders ran
during this visual review.

Publication below is Dhaka (UTC+6). Durations are rounded to the nearest second
and measured FROM PUBLICATION, not from entry. The private JSON retains exact UTC
event timestamps, including milliseconds and the survivor-stop change.

| Case | Side | Publication (Dhaka) | Entry after | TP1 after | TP2 after |
|---|---|---|---|---|---|
| 1 | BUY | 2026-09-09 14:55:18 | 00:05:28 | 02:29:42 | 02:30:23 |
| 2 | BUY | 2026-09-09 13:48:09 | 00:03:28 | 04:01:45 | 04:02:33 |
| 3 | SELL | 2026-09-09 13:04:58 | 01:18:16 | 02:10:40 | 02:25:33 |
| 4 | SELL | 2026-09-09 00:55:30 | 00:22:07 | 00:37:24 | 00:37:37 |
| 5 | SELL | 2026-09-08 23:49:34 | 00:01:33 | 00:41:00 | 00:41:13 |

The new private chart shows bid/ask, provider entry/initial SL/TP1/TP2, simulated
entry/exits, and the active stop change. Full five-hour views are alongside
entry-to-final-exit views. Gray shading starts after both allocations close; a
later price crossing cannot retroactively change a closed allocation. The chart
breaks lines across gaps greater than ten seconds. Five-second first/last and
bid/ask extrema reduce display size to 57302 points; outcomes use full-resolution
saved replay, not the display reduction. No empty source page overlaps these
holding intervals, but tick completeness is not guaranteed.

Agent reopened all selected windows, checked their coverage against saved results,
checked source/manifest/aggregate bindings, and asserted the four-event chronology
for all five. The PNG was visually inspected. No production runtime changes or
new automated strategy tests were made; the previous 251-test implementation
result remains the latest full-suite run.

## Private artifacts and reproducibility

Ignored folder: data/p2/reports/visual_review/

- five_signal_price_paths.png: five pairs of price charts.
- timeline.md: readable timestamp/duration table.
- timeline.json: exact UTC publication-linked event chronology and assumptions.
- plot_input.json: verified, display-reduced source snapshot without channel or
  message IDs/bodies; still private, signal-derived data.
- render_charts.py: one-off snapshot renderer, not an automatic reporting service.
- plot_dependencies/: isolated Matplotlib dependencies for rendering. The project
  venv, pyproject.toml and .env were not changed; no new venv was created.

These are static local review copies, not a privacy-aware production export.
Source retention/deletion can invalidate them; purge derived snapshots alongside
their source if deletion/retention applies. They must not be used as training data.
Automated report/source invalidation is part of the next implementation below.

Already run: local plotting dependency installation into this ignored folder,
source extraction/verification using the existing venv, and PNG rendering. There
is no need to reinstall or rerender to view the results:

```powershell
Get-Content .\data\p2\reports\visual_review\timeline.md
```

Open the PNG in VS Code. To rerender the SAME static snapshot only:

```powershell
.\venv\Scripts\python.exe .\data\p2\reports\visual_review\render_charts.py
```

That command does not fetch prices, refresh source validity, or recompute outcomes.
The initial rendering probes found Matplotlib absent, so a private --target
installation was used instead of changing the project environment. The renderer
uses its own local cache to avoid profile-directory permission warnings.

## TP3/TP4, future P1 combination, and a premium channel

Keep TP1/TP2 as the active scope. Preserve relevant raw targets when available;
do not silently give TP3/TP4 allocations under the two-allocation policy.

The intended future sequence remains shadow observation, approved demo only after
execution/risk checks, and possible shared P1/P2 infrastructure after measuring
value. A month is a collection window, not an automatic approval criterion. P1
can be developed independently on permitted market data; it does not need to
learn from Telegram signals to become a standalone system. No model is approved.

Current Telegram API/content terms prohibit Telegram-derived AI/ML training and
also cover validation, benchmarking and deployment uses. They describe limited
consent exceptions, not a blanket license from channel access or premium payment.
Do not join P2 message-derived signals/outcomes to P1 training or use the signal
collection to tune a P1 model. Any future licensed provider-learning dataset must
be separately obtained with suitable rights and applicable terms review.
Sources checked for this explanation:
https://core.telegram.org/api/terms and https://telegram.org/tos/content-licensing.

A premium channel would reuse the recorder, storage, price retrieval and replay.
Onboard its authorized channel ID with a separate provider identity, validate its
format, add/register a parser profile (currently only fxtradingvision is registered),
and build separate evidence. Matching grammar can reuse parsing rules. Do not
overwrite the public-channel identity or carry over its measured performance.
Accessible history may differ. No premium subscription/channel change was made.

## Next implementation

BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT: turn this verified one-off review into a
repeatable per-signal timestamp/event ledger and chart. Report entry, TP1, TP2,
initial SL and moved-SL chronology; distinguish SL-before-TP1, TP1-then-SL, both
targets completed, unfilled and uncertain paths. Preserve evidence after a closed
allocation without crediting later touches as realized exits. Include source/
scenario binding, gap/tie flags, gross results and explicit unknown/measured cost
fields, plus source-retention invalidation for generated reports. Keep execution
disabled. Then obtain account-cost evidence and prepare prospective shadow
collection before any approved demo trading. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
