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

## Observed results · 20 December 2026

**Decision: STOP_NO_STABLE_IMPROVEMENT.** This exact way of waiting
did not consistently beat the first touch. The study had enough examples
to apply the decision rule. Do not change the thresholds to save it.

[Commands](project_commands.md#p1-s05-channels) ·
[Code and tests](project_file_map.md#p1-s05-channels) ·
[Roadmap](xauusd_research_plan.md). Design frozen in `c2dfd24`,
importer `e8e9b15`, comparison `bc1ca39`. Generated receipts, originals
and event records stay local. Public input snapshot:
`data/raw/public/xauusd/dukascopy-m1-2016-2025-01`. Report directory:
`data/research/xauusd/s05_channels/gold-s05-01`.

### How much data was usable?

- Acquired and verified 240 files (120 bid/ask pairs). A second fetch
  verified and reused all 120 months. Of 5,260,320 matched minute rows,
  1,718,098 matched the flat-price exclusion; zero crossed rows.
  3,542,222 retained. This is not 5.26 million active trading minutes.
- 3,538,143 retained M1s within the three S05 date blocks; 4,079 after
  the Dec 28 cutoff excluded from scoring. Separate ICMarkets chart:
  705,748 development M1s. No prices from the two feeds were spliced.
- 1,966 public contacts → 1,934 after overlap removal → 1,759 comparable
  (91.0%). 175 unknown, not losses. 196 raw confirmations → 194 after
  grouping → 168 with both movements known. The other 1,591 comparable
  contacts were deliberate passes under the wait rule.

### What the results mean

| Chart period | Comparable / retained | Touch favorable first | Wait favorable first / signals | Touch → wait score |
|---|---:|---:|---:|---:|
| 2016–19 | 684 / 747 | 48.0% | 34 / 68 (50.0%) | −28 → 0 |
| 2020–22 | 521 / 575 | 50.5% | 29 / 53 (54.7%) | +5 → +5 |
| 2023–Dec 28, 2025 | 554 / 612 | 50.9% | 23 / 47 (48.9%) | +10 → −1 |
| **Public total** | **1,759 / 1,934** | **873 / 1,759 (49.6%)** | **86 / 168 (51.2%)** | **−13 → +4** |
| ICMarkets 2024–Dec 28, 2025 (separate) | 392 / 423 | 50.0% | 18 / 28 (64.3%) | 0 → +8 |

One point when the favorable distance came first, minus one for adverse,
zero for skipping. The two percentages have **different denominators**.
On equal opportunities the point change was +17 / 1,759 = +0.0097.
The 95% interval from 504 UTC weeks was −0.0391 to +0.0561 per
opportunity: improvement and deterioration are both plausible. The
latest public block was worse. The ICMarkets subset has only 28
confirmed observations, includes overlapping calendar dates and cannot
override the decision. Confirmed public LONGs: 41/86 favorable; SHORTs:
45/82. These are not returns, lot sizes, TP1 rates or model accuracy.

Why waiting looked better overall but failed the check:

1. By skipping 1,591 contacts it avoided 836 unfavorable moves but missed
   755 favorable ones (+81 score difference).
2. On the 168 signals it kept, both clocks agreed 122 times (79 favorable,
   43 adverse). Waiting turned 39 favorable moves adverse and only seven
   adverse moves favorable (−64 score difference). Median wait: 15 min.
   The earlier touch was favorable in 118/168 cases selected by **later**
   confirmation. That is hindsight; at the touch we cannot know which
   cases will qualify. Do not advertise a 70% touch rule.
3. No one-hour cutoff: 364 comparable contacts had at least one path
   extend beyond an hour. Missing prices still end the evidence.

### Real example · descending channel

April 4, 2016 UTC. At 09:15 the projected upper line was 1216.621.
The touch reference was 1216.602. The direction under study was down;
one local movement unit was 1.442. The chart reached 1215.160 before
1218.044, by 09:29. The 09:20 rejection and 09:25 break delayed the
second reference to 1216.159. The same distance now required 1214.717.
Instead 1217.601 was crossed first, by 11:20. Thus the initial idea
was right on this scale but the delayed version was wrong. These are
rounded chart prices, not orders. This illustrates timing, not a reason
to select a new variant.

### Verification and boundary

Rechecked saved hashes and recomputed the summary from `contacts.jsonl`.
A separate array check against the original minute candles verified all
1,798 known touch paths and 175 known wait paths **before** overlap and
paired selection. Source hashes and all monthly quality records matched.
217 targeted tests passed, including 32 for these new modules. No live or
P2 testing. Nothing here resolves S01 D or substitutes chart candles for
native executable ticks. The later owner-requested [S05.2 entry study](p1_s05_structure.md)
is a separate experiment, not an amendment to this result.
