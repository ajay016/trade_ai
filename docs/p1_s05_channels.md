# P1 · Batch 2 · historical expansion and S05

## Local PC · design fixed before the S05 run · 20 December 2026

The owner's new priority supersedes waiting for [S01 broker evidence](p1_s01_extension.md).
That study remains parked, not redefined. This separate **chart movement
screen** is not an execution backtest, a trade instruction, ML training or
an untouched final test. No P2, MT5, credentials or reserved outcomes.

### 4.3A · independent development history

Use the [Market Data Lab mirror](https://github.com/kevingtlin/Market-Data-Lab/blob/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7/XAUUSD_DUKASCOPY_M1_BID_ASK_README.md)
of Dukascopy XAUUSD minute charts, January 2016 – December 2025 inclusive.
120 pairs of bid/ask UTC months. Pin revision and inventory, verify each
Git blob, store compressed original bytes with SHA-256 and retrieval
times outside Git. This is third-party research history, not certified
broker fills or a license for redistribution. UTC minute starts are
historical; download time is not original arrival. Reject malformed
prices, unordered or mismatched keys. Exclude crossed rows and minutes
where both sides are flat and unchanged from their previous closes
(including unknown flat starts). This conservative proxy removes
calendar padding and may also remove genuine quiet minutes. Never
forward-fill. Use the bid chart only for S05. Ask is a quality check.

### Batch 2 S05 · chart rule and control

A mechanical interpretation of V11, V24 and the owner's descending
channel sketch, following the [entry card](p1_entry_timing.md). The
numerical choices below are ours, not claims about the presenters.

- Aggregate only complete UTC M5/M15/H1 buckets. For each M15 candle
  use the last two confirmed H1 highs and last two confirmed lows as of
  its **open**. Strict pivot: two contiguous hours on each side, known
  only after the second right candle closes. Interpolate/extrapolate
  each line through its two pivot closes in elapsed UTC time, using the
  high/low price. All anchors within 48 hours, both lines rising or
  both falling, width positive from the oldest anchor to contact.
  Both edges eligible: LONG off the lower, SHORT off the upper. No
  line fitting to later prices. Stop following that channel on an
  M15 close outside. Freeze the lines for the full timing comparison.
- Scale V is mean true range over 12 prior complete consecutive M15s.
  Require width > 1 V, prior close inside, a single edge approached
  within 0.25 V by the M15 extreme and a close inside. Skip contact
  with both bands. First qualifying contact per side and corresponding
  pivot pair only. Save the four anchors and the projected lines.
- **Touch control**: direction at that M15 close. **Wait**: in the next
  three completed M5s require a revisit within 0.25 V of the projected
  edge, directional body and rejecting wick at least as long as body.
  In the next three M5s require a close beyond that rejection candle's
  favorable extreme. A close outside first cancels. No missing-bar
  bridge, same-bar trigger or second attempt.
- From the next contiguous M1 open after each decision, compare +1 V
  favorable versus −1 V adverse **first**, in the same frozen scale.
  Prioritize a minute open already outside. Both extremes crossed within
  the same minute with an inside open, missing data or series end =
  unknown. No closing-price horizon, no assumed stop/target fills.
  These equal distances measure direction at a local movement scale,
  not our TP1/TP2 exits. An intentional pass has zero normalized movement
  score; unavailable confirmation or outcome is not a pass.
- Order all contacts by time, retain the first representative per
  connected group of overlapping evidence intervals including unknowns.
  Compare +1/−1/0 on **the same known opportunities**, separately report
  decided cases for each arm, counts, ambiguity, time and price scale,
  sides and channel direction. No gain inferred from a higher hit rate
  on fewer examples alone. Report a paired 95% interval resampling UTC
  weeks with replacement (2,000 draws, fixed seed) on score change per
  common opportunity. This describes sampling uncertainty only.

### Decision limits

Reset at the start of each chronological development block: 2016–19,
2020–22, 2023–2025-12-28 inclusive. Last days of 2025 are acquisition
quality only. Separately check the identical rule on already inspected
ICMarkets Standard M1 from 2024-01-01 through 2025-12-28, no broker
connection and no pooling of overlapping dates. No changes after seeing
results. The three external periods decide this screen; the ICMarkets
overlap is descriptive, not independent validation.

Require in **each** external block ≥30 known paired confirmed examples,
both sides, and ≥80% jointly classifiable among representatives. Otherwise
inconclusive. To justify further independent research on waiting, require
positive confirmed score and positive paired improvement in every block
and a pooled weekly lower bound above zero for the improvement. Else
stop this variant. No optimization, side picking or ML promotion. Neither
a pass nor a miss is a statement about profitability. Next distinct
family is S06 compression, not S05 parameter search.

**Live server** · No change. **Payment + email** · No change.
