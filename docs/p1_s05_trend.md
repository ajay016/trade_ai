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
