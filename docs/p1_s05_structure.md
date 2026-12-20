# P1 · S05.2 · what makes an entry, not just a level?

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
