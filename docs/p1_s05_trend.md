# P1 S05.3 · does the breakout add anything to the trend?

## Local PC · locked before scoring · 21 December 2026

Decision 1 of the [three planned screens](p1_entry_research.md). Use only
the [pinned public XAUUSD archive](https://github.com/kevingtlin/Market-Data-Lab/blob/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7/XAUUSD_DUKASCOPY_M1_BID_ASK_README.md)
for **private local historical chart research**. Mirror describes research use;
[provider terms §3](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/)
limit website use, including database construction and redistribution.
No scraping the provider, distributing data, shared price database, commercial
licence assumption, production use or incorporation into a customer model.
Only local compressed mirror files and ignored results; no raw prices in Git.
This is a backward check, NOT a future or sealed test, trade simulator or ML.

- Pin 9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7; inventory SHA-256
  fb7ab92cc505cfff21e53b9c58a957fe676be446800142b0e2cc4db15cf81ec4.
  Audit CSVs: 72 months each side marked OK, zero calendar gaps.
  Same S05 paired validation and stale/crossed exclusions. No padding,
  no new data in the original 2016–25 snapshot. Reset maps and paths at
  each two-year boundary. Capacity check using unchanged horizontal()
  without movement scoring: 2010–11 729,793 usable minutes/154 breaks
  (92 L, 62 S), 2012–13 714,474/133 (65 L, 68 S), 2014–15 705,823/129
  (53 L, 76 S). No previous scoring of these dates found in P1 records.
- Same [S05.2](p1_s05_structure.md) qualified H1 zone break on M5,
  close time UTC, first only per anchor. No retest, TP or endpoint filter.
  Compare with ordinary same-direction H1 trend M5 closes passing the
  identical data/scale checks but not making that decisive qualified
  break (exclude repeat breaks too). No requirement on control candle
  colour. The trend is the pre-candle state, not a condition on future price.
- In increasing signal time, take the **most recent** unused such close
  on one of the 14 preceding UTC calendar dates within the same block.
  Require identical side, UTC hour and London/New York offsets at close,
  control V/previous M5 close between 80% and 120% of signal's.
  V is the pre-bar mean of 12 M15 true ranges. No substitute if sparse.
  [UK clocks](https://www.gov.uk/when-do-the-clocks-change) and
  [US clocks](https://www.nist.gov/pml/time-and-frequency-division/popular-links/daylight-saving-time-dst)
  evaluated in UTC. Log 08–17 local overlap/London/NY/other, relative
  V (<10, 10–20, ≥20 basis points) and most recent zone anchor age
  (<12h, 12–24h, ≥24h at map time); diagnostic only.
- Bind all pairings before scoring. Each arm starts at its own next
  contiguous M1 bid open, first +V vs −V along the trend, no timeout.
  Both touched without an ordering open, absent minute or block end =
  unknown. Record elapsed minutes and both excursion magnitudes in V
  for complete pre-resolution candles only, no intrabar reconstruction.
  Keep first signal in each connected cluster of touching/overlapping
  signal or control paths, including cross-arm collisions. Use actual
  intervals, not the gap between dates. Keep unmatched signals and
  unknowns in clustering; never rematch. Internally overlapping arms
  cannot supply a pair. Report matched/representatives and jointly
  known/matched. No waiting, pass or delayed-entry comparison here.
- Score paired known cases +1 favorable/−1 adverse per arm. Compare both
  discordant counts. Stress each unknown breakout as −1, each unknown
  control as +1. Require per block ≥80% matched, ≥80% joint resolution,
  ≥30 known pairs including both directions, positive breakout score and
  positive paired difference. Pooled mean score and mean paired difference
  must each have a positive 0.5th percentile: seed 503, 20,000 draws,
  sample consecutive four-week runs with replacement within each block,
  Monday UTC calendar weeks including empty ones, non-wrapping, trim last
  run to original length. Keep pairs together by breakout week.
  Insufficient support/precision → park. No stable gain → stop this
  variant. All checks pass → independent study only. No tuning on these dates.

**Live server** · None. **Payment + email** · None.

## Results

**PARK_INSUFFICIENT_COVERAGE.** The price movement did not improve
consistently when a breakout was required. This is neither evidence of
trading profitability for trend alone nor proof that every breakout loses.
Decision 1 of 3 is complete. Do not widen the matches or switch to SHORT
after seeing this. [Next S06](p1_entry_research.md#2-s06--does-waiting-for-the-bigger-break-pay)
uses the earlier project's **2016–25** development periods, not these dates.

### What was compared

For example, say gold is trending up and the previous volatility scale is
2.00. A decisive five-minute close through the resistance zone creates
a signal. From the following minute's open, does price move up 2.00
before falling 2.00? For comparison, ask the same question at a matched
earlier close in an uptrend without that break, using its own scale.
These are two different times, not simultaneous orders. For SHORT flip
the question. No TP1, fixed 60-minute endpoint, trading costs or dollar
profits were inferred. Neither study arm requires that a retest follows.
The older S05.2 391/722 comparison was against waiting on different dates,
not an estimate of improvement over simply following the trend.

### Reconciliation

All 144 files passed integrity checks. Of 3,155,040 paired UTC minutes,
1,004,950 were removed as stale/flat, zero crossed, 2,150,090 retained.
The stale proxy may drop genuine quiet trading. The original and comparison
detectors agreed on all 416 signals (time, side, H1 pivots, scale and zone).
There were 280 initial matches, 136 unmatched. Removing connected overlaps
excluded nine matched pairs; no internal overlap. Of 407 representative
breakouts, 271 (66.58%) had a control, below 80% **in every block**.
246/271 (90.77%) had both directions of movement observable. The 25
unresolved pairs had missing minutes (8 breakout, 19 control, two both).
No rematching after missing outcomes. Median separation six dates,
mean control/signal relative scale ratio 1.0133; largest deviation 19.90%.

| Period | Raw | Representatives | Matched | Both known | Favorable first: break | Trend only | Difference (percentage points) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2010–11 | 154 | 151 | 95 | 85 | 33 (38.82%) | 45 (52.94%) | −14.12 |
| 2012–13 | 133 | 130 | 91 | 81 | 47 (58.02%) | 46 (56.79%) | +1.23 |
| 2014–15 | 129 | 126 | 85 | 80 | 38 (47.50%) | 39 (48.75%) | −1.25 |
| Total | 416 | 407 | 271 | 246 | 118 (47.97%) | 130 (52.85%) | −4.88 |

Only the middle period improved, by one favorable move. In 49 pairs
only the breakout was favorable, in 61 only trend, and in 136 they agreed.
Mean scores −10/246 versus +14/246. Conservative scenario on 271 matched
pairs: −23 versus +31 if every unknown breaks against the challenger.
Not an observed result. Across 20,000 four-week resamples the prespecified
one-sided lower estimates were −0.2052 score units and −16.73 percentage
points difference. Both needed to exceed zero. These lower bounds do
not establish that the breakout is worse in general.

### Diagnostics, not new filters

- LONG 58 vs 75 of 124; SHORT 60 vs 55 of 122. SHORT's five extra favorable
  moves split +1, +4, 0. It did not even reach 50% overall. No new rule.
- London-only 42 vs 40 of 83, overlap 50 vs 58 of 102, New York-only
  11 vs 16 of 29, other 15 vs 16 of 32. Low/medium/high volatility:
  33 vs 39 of 68, 62 vs 62 of 124, 23 vs 29 of 54. Young/middle/old
  levels: 101 vs 109 of 206, 17 vs 19 of 36, 0 vs 2 of 4.
- Median minutes to either boundary: 13.5 vs 20 (including resolving
  minute). Breakouts moved faster, not more often in the desired direction.
  Median prior favorable/adverse moves: 0.552/0.705 V vs 0.694/0.620 V.
  Complete minutes only; excluded the resolution minute in both arms.

### Reproduction

[Commands](project_commands.md#p1-s053-breakout-versus-trend) ·
[impact](project_file_map.md#p1-s053-breakout-versus-trend). Pre-score
lock 2c65f47 and implementation 78ecffa (P1-only equivalents 4f56bcd
and 7f3ad1a exclude independent local P3 commits). Bound assignment digest
d3697d66; saved plan file d3f6807c, events e8a7688b, report 7fdcfb62.
The reader verifies hashes, assignments and regenerated summary; it does
not fetch data. Ran local fetch, reuse check, run, inspect and separate
detector/quality reconciliation. All 297 P1 tests passed including 13 new
ones; pip check clean. No remote acceptance, ML, P2, P3, terminal or
reserved outcomes involved.
