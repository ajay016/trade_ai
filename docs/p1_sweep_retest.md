# P1 R1c · which high was swept?

## Local PC · 21 December 2026 · design before replay

Correction to [R1b](p1_source_retest.md), **not** S05.3, a new test set
or permission to trade. Use the same development quotes and costs, no
model or server. No extra timeframes or cutoffs selected after scoring.

### What the three clips actually show

- V05 00:10–00:43: mark an M15 range. On **M5** sweep its high, come
  back and reject it before selling. SL above the rejection candle.
  The label “M15 sweep” was misleading. No H1 requirement. Retain
  this separate short example, including R1's quantitative approximations.
- V21 00:17–00:40: H1 takes an **earlier peak**; M5 trades into the same
  high, rejects and closes below. SL above the rejecting high. The
  example is SHORT; show LONG separately as a mirror. H4 → M15 is a
  second pairing mentioned, not the worked example.
- V01 00:05–00:45: previous H1 candle swept and reclaimed, repeat on
  M15, then M5 block. The narration says enter when identified, while
  the 00:37–00:43 drawing puts the entry at the block on a return.
  Compare both, SL one tick beyond the block. Do **not** silently
  change the source's previous candle into a pivot here.

### Fixed operational choices, not supplied numerical rules

1. Reconstruct the R1 V05, V21 and V01 controls and check their saved
   entry and exit paths. Keep R1 artifacts immutable. Compare original
   repeated V21 shorts vs first qualifying decision per H1. Then isolate
   the earlier high choice: apply the **same** single-line sweep/reclaim
   rule to the preceding H1 extreme and to a prior confirmed swing.
   This intermediate control drops the old whole-candle range condition.
2. Before the sweep starts, take the latest untouched strict pivot per
   side from up to 32 consecutive completed bars (two lower highs on
   each side of a peak; reverse for a trough). Require no later bar
   touched the level. Never use the sweep itself to confirm the pivot;
   don't fall back to an older level if the latest fails. Require the
   sweep candle to start inside the level, pierce it and close back
   inside. Skip competing directional sweeps. Reset on absent frames;
   allow documented session breaks in higher-frame history only.
3. After that candle closes take only the **first** lower-frame candle
   touching the same line and closing back through it in the right
   color. Allow a test and then rejection; no immediate entry on a
   touch. One following H1 (or H4 for its M15 variant) for an entry;
   no bridging a missing lower bar. Anchor SL one .01 tick outside
   the rejecting candle. This is a simulation, not verified broker fills.
4. Two P1 combinations, **not claimed as one video**. Require the first
   subsequent completed M15 to sweep and reclaim its own predecessor
   in the same direction (first qualifying one, no bar inside the
   confirming H1 as a signal). Only later M5 bars may trigger:
   (a) rejection of the same H1 level, or (b) a fresh M5 block.
   Compare identification at push close with first actual bid back
   into that block. Both use the same last opposite candle preceding a
   close beyond three M5 bars, from the shared P1 push detector. Don't
   reach behind confirmation for its block. Limit both combinations to
   the same next H1; abandon a pending combination on loss of the H1
   sweep extreme. For V01 retain R1's initial push clock and allow up
   to six M5 bars after it for a return. No overnight pending returns.
5. Use [R1's grouped exits](p1_source_retest.md), no time exit. Report
   TP1 ±5 and 60% first by default, also 4/6 and 70%, TP2 ±10 / TP3 ±15.
   Protection requested for all remaining legs when TP1 executes.
   Show non-fills, unknowns, TP1 vs original SL, settlements, and the
   same groups completed with two and three targets. Compare clocks
   on common parent episodes too; never interpret unequal totals as
   the effect of a timing change. Report early/later at June 8 UTC,
   sides, initial-risk normalized results and missing-stop sensitivity.
   Under 30 completed pairs per period or <80% evidence on either
   side of a paired comparison means insufficient support. No promotion
   from reused history even if positive. No tuning or pooling arms.

**Live server** · No work. **Payment + email** · No work.

## Findings

**Local PC · completed 21 December.** [Commands](project_commands.md#p1-r1c-swing-retest)
· [files](project_file_map.md#p1-r1c-swing-retest). Design e56bece,
implementation 096af3b. Rechecked source distinctions against the Hindi narration
and chart frames (video-understanding skill). No new dataset: same 64 ICMarkets
Standard development days, April 6–July 2, 2026, 87,670 minutes and 40,117,559
bid/ask quotes. Reproduced all 85 V05, 179 V21 and 64 V01 archive records
including every fixed/structural path. R1c contains 695 rule decisions but
only 492 distinct time/side keys. Never sum the rules as one portfolio.

### What changed in the decision

V21 SHORT: 22 hourly sweeps of an earlier peak → 8 first M5 rejections
→ 7 simulated fills (one invalid/unordered quote) → 4 TP1 first, 3 original
stops first. **TP1 isn't the final result**. Of those four, one reached
TP2, one hit the protected entry stop and two had missing quotes after
TP1 and protection. Only five groups finished. The two partials each
realized +$29.94 on leg one, excluded from the completed-group sums below.
Assuming the remaining protected legs stopped one tick beyond entry
instead of treating them as unknown would give **+$7.70 / +$17.70**
for all seven. This is a scenario, not observed P&L or a loss bound.
Even the sign is uncertain.

Example: July 2 UTC, high 4074.15 on the H1 ending 04:00, confirmed by
06:00. The H1 ending 07:00 swept to 4079.82. M5 ending 07:15 reached
4074.20 and closed at 4067.86. Simulated sell 4067.97, SL 4074.21 (not
4079.83), TP1 4062.97 and TP2 4057.97. TP1 closed 0.06 for +$29.94;
the 0.04 stop moved to entry 251 ms later and filled at 4067.98 for
−$0.04. Net **+$29.90**. No fixed holding time or prediction at minute 60.

### Primary grouped exits

0.10 lots; first 60% at 5 price units, remaining 40% at 10 or 20% each
at 10 and 15. One-tick slip assumption, 250 ms entry/protection delay,
zero assumed commission, five-second quote-gap check. First column triplet
is TP1 / original stop / unknown before either. Joint means both target
arrangements settled. USD is for those identical groups within a row.
Mean R = average net divided by that group's original risk, not a
constant-risk portfolio. A dash means no comparable settlement.

| Rule | Side | Signals | Filled | First | Joint | 2 TP USD | 3 TP USD | Mean R 2 / 3 |
|---|---|---:|---:|---|---:|---:|---:|---|
| V05 M15 range, M5 sweep then rejection | S | 85 | 81 | 24/35/22 | 50 | −379.08 | −279.08 | −.322 / −.274 |
| V21 old repeated, previous high | S | 179 | 175 | 55/67/53 | 105 | −987.48 | −967.84 | −.238 / −.217 |
| First only, same old rule | S | 99 | 98 | 35/35/28 | 61 | −176.50 | −166.84 | −.056 / −.029 |
| Previous high, single line | S | 100 | 99 | 34/38/27 | 63 | −308.10 | −308.44 | −.128 / −.105 |
| Previous low, single line | L | 107 | 100 | 31/35/34 | 59 | −764.20 | −694.20 | −.152 / −.135 |
| V21 earlier H1 peak | S | 8 | 7 | 4/3/0 | 5 | −52.10 | −42.10 | −.016 / +.054 |
| V21 mirrored H1 trough | L | 9 | 9 | 6/3/0 | 8 | +27.68 | +17.68 | +.046 / +.009 |
| H4 → M15 alternative | S | 1 | 1 | 1/0/0 | 1 | +69.90 | +79.90 | +.758 / +.867 |
| H4 → M15 alternative | L | 7 | 7 | 4/2/1 | 5 | −114.20 | −134.36 | −.206 / −.229 |
| H1 swing + M15 + M5 rejection | S | 1 | 1 | 1/0/0 | 0 | — | — | — |
| H1 swing + M15 + M5 block push | L | 1 | 1 | 1/0/0 | 1 | +29.58 | +29.58 | +.281 / +.281 |
| V01 previous-candle push | S | 33 | 33 | 18/3/12 | 15 | +364.90 | +414.44 | +.365 / +.401 |
| V01 return | S | 19 | 19 | 7/7/5 | 12 | −47.10 | −37.16 | +.021 / +.064 |
| V01 previous-candle push | L | 31 | 29 | 7/7/15 | 10 | −774.90 | −808.04 | −.551 / −.581 |
| V01 return | L | 15 | 14 | 4/5/5 | 8 | −200.30 | −210.30 | −.288 / −.296 |

### Comparisons and decision

- Removing repeat decisions removed 80 signals, including 44 completed
  groups worth −$810.98 / −$801.00. This describes the skipped subset,
  not a future saving. The old first-only and single-line controls
  shared 97 parent hours, 60 completed on both and identical on those.
  **No shared SHORT hour** between single-line previous and pivot entries.
  Comparing −$987.48 to −$52.10 as an improvement would be misleading.
- Pivot SHORT early 4 settled −$82/−$72, later 1 +$29.90/+29.90;
  pivot LONG early 4 −$1.84/+$8.16, later 4 +$29.52/+$9.52.
  LONG is our mirror, not a confirmation of the video. On the same
  5 SHORT and 8 LONG completions, every 4/5/6 × 60/70 split was negative
  for SHORT and positive for LONG, both sizes of group. These are
  variations on the same few examples, not independent wins. Four LONG
  pairs shared a prior-low opportunity. Neither side meets the minimum.
- The two extra M15 combinations produced one unresolved rejection,
  one completed LONG push and **zero** block returns (expired). No
  evidence of benefit or failure of the combination. Missing rows
  in the above table have no signals.
- V01 had 65 watches (one duplicate push time); 34 returns, 14 expired,
  16 gaps and 1 incomplete. By identical push, direction and completed
  outcome in both variants: SHORT 6/12 early and 4/7 later; push
  +$56.12/+$65.66 vs return −$146.90/−$116.90. LONG 2/9 early and
  4/6 later; push −$553.00/−$553.00 vs return −$340.10/−$340.10.
  Waiting did not consistently help. Unmatched or unobserved outcomes
  could change the picture; do not choose timing from these totals.
- **Park.** No comparison met 30 completed same-parent pairs and 80%
  joint coverage of common signals in each period. No model, final test,
  P2 interaction or trade. Do not change the cutoff, stack more rules
  or retune on these dates. [Next: S05.3](xauusd_research_plan.md#p1-r1c-swing-retest).

Ignored gold-r1c-01 report SHA-256 starts d6ae9813, paths f208e39e.
Run and inspect succeeded, including 4/70 inspection. The JSON carries
trigger losses, per-side results, stress, all-setting common grid and
matched comparisons. Tests: 284 P1 (including 12 new), plus 29 tick tests
after retry outside sandbox temp storage; pip check clean. No live acceptance.
