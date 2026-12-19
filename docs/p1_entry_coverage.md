# P1 Phase 3.3b · Can the entry comparison support a decision?

19 December 2026 · Local PC · Code `4912ffb` · **PARK_INSUFFICIENT_EVIDENCE**.
[Original rules and replay](p1_entry_timing.md) · [Commands](project_commands.md#p1-entry-coverage)
· [File map](project_file_map.md#p1-entry-coverage).

We can explain more cases, but cannot say whether waiting improves trading
results. Keep the D1 → H1 → M5 order-block comparison parked. No 3.3c
training on these examples. No change to either frozen source study.

## What improved

A enters on the first return to the block. B waits for the first M5 retest
candle to finish, then needs the next M5 candle to break its favorable
extreme before invalidation. Both keep the same simulated two-leg exits.
A known skip is a real observation, but not a filled trade. Unknown never
counts as a skip, a loss, or a zero-dollar result.

| Count out of the same 24 blocks | Frozen 3.3a | Separate 3.3b diagnostic |
| --- | ---: | ---: |
| Both decisions and any resulting positions fully observable | 3 | 12 |
| Neither entered because price never returned | 2 | 5 |
| A entered, B waited and passed | 0 | 4 |
| Both entered and completed | 1 | 3 |
| Complete comparisons involving at least one entry | 1 | 7 |
| At least one answer still unknown | 21 | 12 |

The seven informative cases were all LONG. The 11 SHORT blocks were
checked, not excluded: four mutual no-returns and seven incomplete
comparisons. Among the 12 incomplete comparisons, eight involved a gap
over five seconds, three had a remaining timestamp conflict in the wait,
fill or open position, and one lacked an unambiguous starting quote.

### Why the audit could recover some comparisons

We first reproduced all 24 canonical rows from the pinned quotes. Each
of the 17 first waiting conflicts had no ability to trigger or invalidate
the pending decision. For each subsequent conflicting millisecond:

- Before contact, every bid must still be on the approach side.
- In the retest candle, no price can invalidate the setup. Keep all bids
  when calculating the high/low: swapping their order cannot change it.
- In the following candle, every price must remain inside the waiting
  boundaries. If any price might cause a decision, stop the diagnostic.
- Reject broken prices. Never sort a disputed price into a preferred order,
  invent a starting quote, fill through a gap, or change execution handling.
  Reverse the prices within each waiting timestamp as a second check;
  require identical decision evidence. Reuse the unmodified quotes and
  original 02 simulator for execution, including its own stricter tie rules.

Of 2,707 disputed waiting timestamps encountered across the 24 paths, 2,706
passed the non-event check and one could trigger. These are **not** 2,707
trades. Two independently checked raw examples (UTC):

- **April 10, 17:26:05.698**: LONG trigger above 4768.57, bids 4766.58 and
  4766.60. Neither could trigger or cancel. B later triggered at 17:27:16.766
  on 4768.63, simulated fill 4768.62, stopped at 17:29:02.628. A had reached
  TP1. This is one diagnostic observation, not a replacement for 3.3a.
- **May 8, 07:55:17.105**: SHORT trigger below 4708.19, bids 4708.24 and
  4708.17. This bucket crosses the threshold. We cannot treat it as a
  non-event. Leave B unknown; no claim about the subsequent outcome.

### Why stop even though observation improved?

| UTC development dates | Blocks | Observed returns | Known comparisons with a fill | Required |
| --- | ---: | ---: | ---: | ---: |
| April 6 – June 7 | 23 | 13 | 6 | ≥30 |
| June 8 – July 2 | 1 | 1 | 1 | ≥30 |

After the diagnostic the earlier touched coverage is 6/13 (46.2%) vs an
80% minimum. The later 1/1 is a single observation. Neither period has
both directions or both first-event classes per arm. Grouping overlapping
observed paths before selection removed none here. Even perfect information
could not turn 23 and 1 blocks into 30 each. No leave-one-week-out
performance claims or training after the failed capacity check.

For transparency only: in four of seven complete cases A stopped and B
skipped (three no-breaks and one invalidation). In the other three, B
stopped each time; A stopped once and reached TP1 twice. This is not a
win-rate estimate, a new profit comparison, or evidence for either rule.
In the original sample the total B minus A was −70 US cents; **just +70
cents combined** over the 21 missing pairs would tie it. That is a
sensitivity calculation, not an estimate or imputation.

## Can older quotes solve this?

The 176 uncovered blocks (75 LONG, 101 SHORT) are on 102 UTC dates,
10 July 2024 – 31 March 2026, all **before** either frozen period.
Using only the bound M1 archive for acquisition planning, check up to six
five-minute bars after formation, clipped at session end:

- 111 minute ranges returned to the area without also going through
  invalidation in the first relevant minute.
- Two more ranges also crossed invalidation in that minute. Exact ordering
  is unknown. Together these 113 possibilities (44 LONG, 69 SHORT) span
  80 UTC dates. They are **not** 113 fills, wins or paired observations.
- 60 showed no return within the window. Three had missing minutes
  (22 and 26 August, 5 September 2024); do not classify them as skips.

The pinned historical probe sampled short weekday windows. Its earliest
positive sample was 6 April 2026. None of its windows overlaps the
176 older post-formation entry windows. This neither establishes nor
rules out current availability. No remote probe or new data collection
was performed. Do not backfill these into either existing period or
score a selected subset. Any future independent extension would need
permitted same-feed history, a fresh design with adequate later dates,
and continuation quotes after any entry; entry expiry is not a time exit.

## Older group study, counted separately

The [3.1–3.2 labels](p1_trade_groups.md) describe different entries. We
matched the two exit profiles on the first TP1/stop race, counted each
decision/side once and separated no-fills. For overlap, use the decision
to first-event or evidence-loss time, not the later runner exit. Merge
transitive overlaps, select the earliest member even if missing, and
purge whole clusters spanning the June 8 split. For paired timing, the
interval is block creation through the later of both evidence boundaries.
These are observed intervals, not proof of statistical independence.

| Older labels | Filled | Known TP1 or stop | Missing |
| --- | ---: | ---: | ---: |
| Before overlap control (50 other no-fills) | 996 | 706 | 290 |
| Earliest per group, no split crossings | 914 | 647 | 267 |
| Earlier representatives | 671 | 466 | 205 |
| Later representatives | 243 | 181 | 62 |

Of the 647 known representatives, 318 reached TP1 first and 329 hit the
initial stop. Both classes occur in both periods. Before overlap control,
outcome coverage was 379/469 (80.8%) when the closed M5 candle had at
least the preceding 20 candles' mean tick count, but only 327/527 (62.0%)
below it. Known outcomes disproportionately represent busier conditions.
These are coverage rates, **not accuracy**. Report includes breakdowns
by week, side, UTC hour and family; family tags can overlap. Do not pool
these labels with the seven comparisons or substitute them for the new
strategy. No model approved.

## Historical recommendation · superseded by the four-way S01 comparison

**Update:** [4.1 completed](p1_s01.md). The revised comparison keeps
the same confirmed retest entry in every arm, testing rejection and
H1 alignment instead of immediate breakout entry. The strict TRAP
conditions were counted separately. The original proposal follows.

This is a proposed switch to a [different documented family](p1_entry_timing.md#strategy-cards),
not 3.3c or automatic Phase 4. S01 appeared on 542 older fills with 383
known TP1 races (broad rule, overlapping tags). This supports checking
frequency, not profitability or the sample size of the stricter setup.

1. Freeze one LONG/SHORT M15 repeated-level → M5 breakout design from
   TRAP. Require separated visits, define the strong body, high activity,
   quieter pullback and rejection wick **before** reading outcomes. Use
   broker tick count only as an activity proxy.
2. Start with all qualifying breakouts before any retest. Count the
   opportunities by period, side and distinct date **first**. If too
   sparse to meet the floors, stop without a replay. Don't loosen the
   rule or try combinations.
3. If viable, compare entry after the breakout close against waiting for
   the first qualifying retest close on those same opportunities.
   Account for moves missed and losses avoided. Preserve two-leg fills,
   latency, five-second gaps, partial TP1 and protection. No fixed time exit.
   Freeze the non-event quote rule prospectively; do not select it on P&L.
   No ML, broker connection, final evaluation or live use in this step.

**Live server:** no changes to P2, MT5, settings, workers or deployment.
**Payment + email:** no changes or acceptance required.
