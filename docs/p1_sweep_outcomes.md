# P1 local PC · O1 / O1b development experiment

## Fixed before accessing development answers

This implements the [outcome track](p1_strategy_shapes.md#outcome-track), not
the recognition task. One question: **at the same M5 sweep confirmations,
does describing how the pattern formed improve the next-hour forecast?**
Not a test of trading, fills, profitability, event timing versus random times
or the quality of the visual labels. History has already been used for
development. Do not open any reserved sample, use human ratings, optimize a
threshold, flip a failed forecast or pick the best subgroup.

### O1 · protocol

- ICMarkets XAUUSD shapes-02 and price-forecast-dev-20261025-01 only, bound to
  decision-episode protocol fd08cbd9. Replay closed M5 OHLC; reset at gaps.
  Validate confirmations against archived S02/S03 only as a cross-check.
  Check the complete time axis, reference bids and compatible role masks.
  Same 20 expanding chronological folds; intersect the roles including the
  stricter start embargo. Within each role take the earliest S02 then wait
  at least 60 minutes across both sides before another. Drop simultaneous
  opposite signals. Decide spacing **before** discarding missing answers.
  One prediction per validation event, from the corresponding earlier fold.
- Response: setup sign times the archived 60-minute bid change strictly
  positive. Flat is a negative label and no direction gets a hit on a flat.
  Report hard setup and 15-minute momentum signs (zero momentum gives no hit).
  Probability controls: FIT success rate and BASIC logistic. BASIC: sign,
  log prior M5 ATR20, setup-relative 15/60-minute moves and trigger body
  in prior ATR. PLUS adds breach, recovery distance and delay, shift body
  and delay, gap width and penetration, engulfing and same-side S03
  confirmation. Use original sweep scale for sequence distances.
- FIT-only standardization; L2 logistic C=0.1. On the following calibration
  set add sum(actual minus probability)/(50 + count) to each forecaster's
  probability, clipped to [0,1]. Use 0.5 as follow threshold. Score validation
  Brier (mean squared probability error, lower better), five equal-width
  reliability bins, absolute bin error weighted by count, and direction hits.
  Quiet versus active split at each FIT median prior ATR.
- Paired improvement = control loss minus PLUS loss. Resample UTC Monday
  weeks together 2,000 times with replacement (seed 341), retaining row
  weights. Percentile 95% intervals, four consecutive five-fold blocks.
  Stop below 100 evaluable later events, 30 per side or 12 weeks. Require
  positive mean and positive lower bound and at least three improving
  blocks **against each control**. No re-fit after seeing results.
- Separately predict signed endpoint and maximum up/down distances in gold
  quote units. Ridge alpha 10 on the same FIT designs, outcomes scaled by
  prior ATR and reflected to setup direction during fitting, nonnegative
  distances on output. Absolute errors versus zero endpoint, trailing
  60-minute high/low distances and FIT median ATR-scaled forecasts.
  Descriptive only. No direction rescue from better size predictions.

### O1b · capacity only

- Use the same full development M1 archive. Broker midnight using the
  existing US DST offset, not UTC midnight. Prior weekday (Friday on Monday);
  block missing weekdays rather than guessing holidays. Apply the existing
  session rule (01:00 to midnight, at most five missing active minutes, same
  edge tolerance). Require the same start, count and OHLC as the older
  accepted D1 archive. Record excluded dates. Only prior complete days
  supply levels, never current-day completeness. This cross-check is not
  full native validation; the native audit covers four days.
- [V34](p1_playbook_screen.md): one first sweep per side per broker day,
  on complete M15 candles. LONG pierces prior low and closes back above.
  Fix the last strict 2-left/2-right swing high in the preceding 12
  continuous same-day candles, confirmed before the sweep. Within eight
  later candles require the first bullish close crossing that high,
  then next low strictly above the pre-break candle high (three-bar gap).
  Within eight more candles require gap contact then bullish body engulfing
  of a bearish body (inclusive boundaries; contact candle allowed).
  Stop at a missing bar, day change, close below the swept level or,
  after formation, close below the gap. Mirror for SHORT. These precise
  deadlines and definitions are research choices, not claims by the reel.
- Count stages by side and save original sweep and confirmation times.
  No outcomes or learning for V34. Even before checking labels, require
  at least 100 confirmations, 30 each way and 12 weeks in the later
  validation windows to consider another experiment. If feasible compare
  frozen sweep-time information against full information **both** forecasting
  from confirmation, never backdate the decision. Do not relax sparse rules.

## Observed results · 19 December 2026

[Run and inspect](project_commands.md#p1-o1-and-o1b) · [code map](project_file_map.md#p1-o1-and-o1b).
The protocol above was committed before reading answers. Both parts ran
on the local PC. No parameter search or performance-based rerun.

### O1: stop this version

The replay reproduced all 1,009 S02 confirmations across 199,353 M5 closes.
579 fell in validation. Spacing retained 556. A missing minute prevented
17 complete answers; those are excluded, not losses. This leaves 539 across
87 weeks (279 LONG, 260 SHORT; 97 also S03, counted once; no flat outcomes).
The first fold used 306 FIT / 37 calibration / 24 validation; the last
853 / 28 / 26. Training sets expand and overlap; do not add up their sizes.
Each of 20 folds fitted two logistic classifiers and two multi-output Ridge
regressions. Validation covers November 2024–June 2026. No deployable model
saved. Outputs are development predictions, not orders or trading results.

| Rule or forecast | Correct | Direction | Brier ↓ | Calibration error ↓ | End / max up / max down absolute error ↓ |
|---|---:|---:|---:|---:|---|
| Always follow setup | 248 | 46.01% | — | — | — |
| Follow recent movement | 250 | 46.38% | — | — | — |
| Zero change / trailing hour | — | — | — | — | 7.221 / 5.471 / 6.486 |
| Earlier frequency / scaled median | 274 | **50.83%** | **0.25206** | **2.84 pp** | **7.209 / 4.261 / 5.462** |
| BASIC, 5 inputs | 271 | 50.28% | 0.25409 | 4.82 pp | 7.438 / 4.360 / 5.555 |
| PLUS, 14 inputs | 270 | 50.09% | 0.25720 | 5.70 pp | 7.660 / 4.523 / 5.599 |

The simple control means prior success frequency corrected by the preceding
calibration window. A fixed 50% probability would score 0.25 here. The
control won this comparison, not evidence of a useful directional edge.
For 51 PLUS forecasts in the 60–80% bin, the predicted setup success
averaged 63.91%; only 24/51 (47.06%) followed the setup. Binned errors
depend on bin choice. Directional hit rate is **not** a trade win rate.

| Later group | n | Setup hit | PLUS hit | Brier: frequency / BASIC / PLUS |
|---|---:|---:|---:|---|
| LONG setup | 279 | 46.24% | 51.97% | .25167 / .25231 / .25317 |
| SHORT setup | 260 | 45.77% | 48.08% | .25246 / .25600 / .26151 |
| Quiet | 51 | 49.02% | 35.29% | .26003 / .26634 / .28771 |
| Active | 488 | 45.70% | 51.64% | .25122 / .25281 / .25401 |

Groups describe the setup, not the predicted direction. Quiet observations
are scarce. Average paired Brier gain vs frequency −0.00514 (weekly 95%
interval −0.01125 to +0.00148, better 0/4 blocks); vs BASIC −0.00311
(−0.00801 to +0.00183, better 1/4). Neither demonstrates an improvement;
neither interval proves the richer inputs must always hurt. Simple scaled
historical ranges beat copying the previous hour on these rows. The richer
forecast did not beat that simple estimate. Movement errors are in XAUUSD
price units, not dollars earned or lost.

### O1b: insufficient examples, not a failed profitability test

999,527 M1 bars, 730 observed weekdays: 489 matched accepted D1 count and
OHLC, 43 incomplete, 198 without an accepted comparison. Four matches
overlap the earlier native audit. There were 485 usable **decision** days;
245 blocked by prior-day checks (195 without accepted reference, 40
incomplete, 10 missing prior weekday). No inference beyond verified dates.

| Count by side | Sweep | Swing known | Break | Gap | Contact | Engulf |
|---|---:|---:|---:|---:|---:|---:|
| All LONG | 174 | 112 | 15 | 9 | 6 | 3 |
| All SHORT | 226 | 132 | 12 | 8 | 6 | 2 |
| Later LONG | 144 | 89 | 12 | 8 | 5 | 3 |
| Later SHORT | 172 | 96 | 10 | 6 | 5 | 2 |

Later counts use each stage's own timestamp. The main reduction was from
244 sweeps with a known swing to 27 qualifying breaks. Only five complete
signals across five later weeks, below all three minimums. No V34 answer
lookup, training, likelihood estimate or claim about profitability.

## Original recommendation · O2

[Now completed: O2 results](p1_rejection_outcomes.md). The proposal below
is retained for provenance. No Batch 1 directional candidate qualified.

One distinct question from Batch 1: on S04 support/resistance returns, does
the history of earlier visits and the current rejection improve prediction
over the same simple controls? The existing archive has 2,955 S04 matches,
2,472 with exactly two earlier visits, **before** spacing and eligibility.
These are not independent examples. Unlike S02 no sweep, shift and gap are
required. Unlike the earlier HUNT_PIN screen this tests the incremental
information from repeated levels, not a fixed wick/body filter.

Freeze a single 60-minute comparison using both sides, no subgroup selection,
the same eligibility, paired uncertainty and stop criteria as O1. Include
third versus later touch as a feature; never infer an edge from the best
slice. If insufficient or unsuccessful stop this Batch 1 directional line
and reassess before trying another family. Do not tune O1, simplify V34
after counting or start a stop/TP simulation on this evidence.
