# P1 · S05.2 · what makes an entry, not just a level?

Follow-up: [S05.2a compares strategy-specific stops with this frozen
five-unit control](p1_s05_stops.md). The original figures below are
unchanged; do not compare unmatched totals.

## Local PC · protocol fixed before measurement · 20 December 2026

The original [channel screen](p1_s05_channels.md) is preserved. It tested
a wick and a break of **that candle**, not the complete video entries.
This owner-requested follow-up takes precedence over S06. No tuning after
scoring. Already studied development periods, not an untouched test.

**Sources.** [Video ledger](p1_playbook_screen.md#source-ledger). V24
00:55–03:30 grades levels and uses zones; 03:35–04:57 breakout/retest,
05:00–06:25 sweep/reclaim, 06:30–08:00 H1 direction, M5 swing shift
and return to the gap of that push. V11 03:45–05:15 and 05:25–08:50
distinguishes staircases from sharp moves and looks for a return and
reversal at a gap or block. Not every technique belongs on every entry.
The following are our testable interpretations, not quoted constants or
evidence of actual resting orders. No claim to reproduce discretion.

### 1 · Maps fixed before the entry signal

- Same verified development charts, cuts, UTC buckets and block resets as
  S05. Only closed candles. Higher highs **and** higher lows on the last
  two confirmed H1 swings each → LONG only; both falling → SHORT only.
  Strict pivots, two complete hours before and after; anchors ≤48 h old.
  Use mean true range V of the previous 12 complete M15s (previous close
  also required). Mirror directions. Never use an unfinished H1.
- Bridge: reconstruct the original projected channel contacts exactly.
  Report both original directions versus aligned alone. On aligned ones
  also compare the new reversal clocks starting no earlier than the M15
  close, against touch. Freeze the edge there and extend a wick band
  inward by the smaller of half V and the mean rejection wick of its two
  anchors (floor 0.1 V). This is a diagnostic, not an alternative winner.
- Main map follows V24's horizontal zones instead of assuming a sloping
  channel is mandatory. Last confirmed H1 support and resistance, group
  same-kind pivots within 0.5 V of the latest over 48 h. Outer wick to
  nearest body boundary across those rejections, cap each wick contribution
  at 0.5 V (floor 0.1 V). Grade both maps on four pre-touch tests:
  swing prominent vs adjacent H1 extremes by ≥0.25 V; repeated rejection
  (≥2 anchors); clear level (no intervening H1 close through far edge
  since latest pivot); strong move (close ≥1 V away in next two H1s).
  Require at least two. Score at formation, not on later outcome.
- On each horizontal zone use the first eligible completed M5 reaching
  it from the correct side; the map was knowable at M5 open. At most
  one approach per H1 anchor and role. Discard invalidated support
  (resistance for SHORT) if already closed through on H1. A break in
  trend direction can occur on the opposite boundary; measure only a
  directional close with ≥60% of body beyond it from the original side.

### 2 · Separate clocks, not one stack of conditions

On support in an uptrend (mirror at resistance in a downtrend), compare
to the first touch close, using only the map above.

1. **Sweep**: long wick beyond far edge, close back above it, lower wick
   ≥ body and nonzero; decide at that close. Not just a near touch.
2. **Shift → gap**: freeze the last confirmed, unbroken M5 swing high
   from the previous 12 complete M5s (two bars each side). Require a
   close above it from below; not just a rejection candle break. First
   three-candle FVG centered on that directional break: low of next bar
   above high of previous. Wait until a later candle returns to that gap;
   decide at first return close unless already through its far edge.
3. **Shift → block**: separately use the last opposite M5 candle in the
   six bars preceding the shift. Use its full range. Require the first
   later revisit to close directionally away. Never fill on its creation.
4. **Gap + context**: same gap rule, restricted to an approach with two
   descending M5 pivot highs in the preceding 12 bars, at least one
   remaining unbroken prior high within 3 V above the decision close.
   This tests V11's staircase/nearby liquidity idea. Log sharp moves
   (≥1 V net approach, no staircase), other approaches and distances.
   These are observable proxies, not an order book.
5. **Break → retest**: on the other H1 boundary compare immediate decisive
   breakout close with first subsequent return that rejects the zone
   (directional candle closing back beyond it). Not a sweep.

Allow touch plus five more M5s for sweep/shift; six M5s after formation
for a gap, block or breakout retest. First attempt only. Close through
the adverse zone boundary cancels. Missing required candles = unknown.
These are setup windows, never time exits. Record event times, zones,
quality, structural levels, return and invalidation, including passes.

### 3 · Evidence and decision

- Reuse S05 next M1 open and first ±V movement (+1 favorable, −1 adverse)
  with gaps, ambiguous ordering or end unknown. No fixed holding horizon.
  Per comparison keep first of each connected overlapping interval before
  excluding unknowns. Skip = 0. Compare on common opportunities, include
  both sides, passes, missing and counts. Report direction among entries
  separately. No combining strategies' samples or trading on hindsight.
- Public 2016–19, 2020–22 and 2023–Dec 28 2025 only decide. In each
  period ≥30 comparable signals, both directions and ≥80% joint coverage
  required, else insufficient. Require positive signal score and positive
  paired change in all three, and pooled lower bound above zero on both
  scores per opportunity (paired change and signal). Resample UTC weeks
  with replacement, fixed seed, 5,000 draws, one-sided 0.5th percentile
  for each of ten checks. Only a reason to request independent research.
  No best-period, map or side selection. ICMarkets 2024–Dec 28 2025 and
  channel diagnostics cannot rescue a miss.
- Separately use **only** the existing P1 bound April 6–July 2, 2026
  Standard development candles and native tick chunks for a descriptive
  execution check of horizontal entries and controls. One replay per
  unique side/time even if multiple tags, report each rule separately.
  Check trigger M5 bid candle against ticks. Use unchanged [groups-02](p1_trade_groups.md)
  inert-tie policy and two-leg 0.06/0.04, stop 5, TP1 5, TP2 10, request
  entry protection on TP1 with modeled acknowledgment. No time exits,
  no assumed fills from OHLC. Unmatched, missing and interrupted evidence
  separate. Not video-specific exits, portfolio P&L or a validation gate.
  No ML, reserved tests, P2, MT5, settings, order or runtime changes.

**Live server** · None. **Payment + email** · None.

## Results · 20 December 2026 · development only

Design `f461f8c`, implementation `c23006c`. [Commands](project_commands.md#p1-s052-structure)
· [Functions and tests](project_file_map.md#p1-s052-structure). Output:
`data/research/xauusd/s05_structure/gold-s05-2-01` (not committed).

**Conclusion:** no revised entry rule qualified. The part that deserves a
separate check is the simple **decisive breakout close in the H1 direction**,
not a touch, and not a promise to enter on every breakout. This finding
was noticed after scoring. The control is not a preselected winner.
No machine learning, protected outcomes, deployment or trading.

### Did the entries really differ?

All 2,394 earlier public and ICMarkets channel decisions and first-move
answers matched the original study. Among the original 168 known public
confirmations, keeping the H1 direction leaves 64 favorable of 124. The
44 against it split 22/22. Removing those before overlap grouping changes
one representative: the fresh aligned comparison is 64/125. With the
aligned channel map and the new clocks, sweep 178/347, FVG 38/70,
block 7/14, context FVG 0/0. The channel FVG result deteriorated from
20/27 to 9/20 and 9/23. These diagnostics do not select an entry.
The control is the old channel contact, not the horizontal results below.

Example, 2016-02-19 UTC, public feed: at 19:45 the H1 direction was
down and the resistance zone was 1232.587–1233.398. No sweep signal.
Price closed below the 1230.059 M5 swing low at 20:10. Only at 20:15
could we mark the new 1229.130–1230.429 gap. The 20:20 return gave
a SHORT reference 1229.530 and a favorable first move by 20:38. The
different order block at 1232.079–1232.530 never got its return in time;
the extra liquidity condition did not qualify. These entries are not
interchangeable. No later chart information triggered the earlier signal.

### Horizontal zone results

3,538,143 public minute candles, 1,912 reversal approaches, 753 decisive
breakouts. Entries shown as favorable first / known signals. Public control
scores use the **same comparable opportunities** within each row. +1 for
favorable, −1 for adverse, 0 for an intentional pass. Unknown excluded.

| Entry rule | 2016–19 | 2020–22 | 2023–Dec 28 2025 | Total | Control → rule score | Decision |
|---|---:|---:|---:|---:|---:|---|
| Sweep and reclaim | 66/138 | 49/99 | 54/115 | 169/352 | −82 → −14 | Stop this variant |
| Swing break, return to gap | 9/16 | 6/13 | 1/12 | 16/41 | −88 → −9 | Too few |
| Swing break, block rejection | 2/3 | 0/2 | 0/1 | 2/6 | −87 → −2 | Too few |
| Gap + structure and nearby liquidity proxy | 0/0 | 1/3 | 0/0 | 1/3 | −88 → −1 | Too few |
| Breakout then retest rejection | 7/16 | 13/27 | 14/23 | 34/66 | +60 → +2 | Too few |

The sweep missed even before costs. Relative improvements against a
losing control can come mostly from not participating. Only 96 of 1,912
touches produced the defined swing shift. A gap centered on that exact
break, six-bar setup windows, and the first revisit only are our
interpretations. For block entries the break must depart beyond the
block and the first return must close directionally beyond it. A small
sample under these rules does not reject all ways of using FVGs or blocks.

**Why distinguish the breakout?** A break must close in the H1 direction
with at least 60% of its M5 body beyond the graded zone. On the 722
comparable breakout opportunities the immediate close scored 151/278,
126/227 and 114/217, or 391/722 (54.2%, LONG 195/370, SHORT 196/352).
The retest clock passed on 656, including 350 favorable immediate moves.
Of 752 representatives, 286 had no return, 350 came back but did not
reject as defined, 41 invalidated, 6 had a setup gap, 69 qualified
and 66 were jointly measurable. This is not a 54.2% fill or profit rate.
A descriptive 5,000-draw week resample (397 weeks, seed 502) gave a
95% interval 50.5–57.7%, but a stricter 0.5th percentile of 49.4%.
It is post-hoc, not a new gate. Counting known immediate outcomes without
requiring a paired retest answer gives 393/726, also 54.1% rounded.
Overlapping ICMarkets 2024–25 (705,748 M1s) separately gave 91/162 for
the paired immediate breakout, 9/20 for waiting, 30/68 for sweep, 2/4
for gap, and no known block/context signals. Do not pool these dates.

### Offline native tick replay, not a portfolio

Verified 64 historical chunks, 40,117,559 quotes. 66 approaches/breakouts
and 77 unique side/time decisions, including the two controls; 57 settled,
17 unresolved and 3 no fills. No mismatched M5 triggers. Across rule rows
one decision can have several tags. Never add up the rows.

| Rule | Signals | TP1 first | Original SL first | Unknown first | No fill | Fully settled | Settled-only simulated USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Immediate touch | 52 | 19 | 20 | 11 | 2 | 39 | +44.02 |
| Immediate breakout | 14 | 10 | 2 | 1 | 1 | 11 | +327.68 |
| Sweep | 9 | 2 | 5 | 2 | 0 | 6 | −182.50 |
| Gap | 3 | 1 | 1 | 1 | 0 | 2 | +19.20 |
| Block / context gap | 0 | 0 | 0 | 0 | 0 | 0 | — |
| Retest | 1 | 0 | 1 | 0 | 0 | 1 | −52.40 |

Of the ten breakout TP1s, four reached TP2, five exited the runner via
the entry stop and one runner was unresolved. The other unknown group
had no observed first exit. Seven of the eleven settled groups were in
May. Too small and concentrated; unresolved groups may be systematically
different. The positive total is **not** a profit estimate. No native replay
on the 2016–25 public OHLC, no full video-specific stop/target strategy.

Example, May 20 2026 at 03:05 UTC: H1 falling, M5 closed at 4463.30
below support starting at 4464.95. The simulated short filled at 4463.31.
TP1 4458.31 closed 0.06 for +$29.94. Protection of the 0.04 remainder
was acknowledged 272 ms later. The entry stop ultimately filled at
4463.33 (−$0.08). Group +$29.86. No qualifying retest within six M5s.
This illustrates modeled behavior, not a broker trade or a guaranteed
break-even price. The decision time limit applies to waiting to enter only.

### Checks and next action

Re-read both reports and recomputed their summaries and hashes. Verified
chronology for 5,582 public and overlapping ICMarkets map records; compared
all 2,394 old contact clocks, prices and answers to the previous artifact.
Checked unique quote replays, leg allocation, protection delay and settled
cash arithmetic. 22 new tests (two early failures traced to a synthetic
doji mislabeled as bullish, corrected) and 217 related tests passed.
No full suite, production or live test.

Keep the trigger unchanged. Next recommended: one bounded **independent
breakout check**, predeclare the test and non-breakout trend comparison
before examining fresh development dates. Do not count another feed on
the same dates as independent. If no authorized disjoint history is
available, park that lead and resume S06 without reopening protected data.
