# P1 O2 · Does a repeated level improve the next-hour forecast?

## Fixed before joining development answers

One development comparison, following [O1](p1_sweep_outcomes.md). Do not
search definitions, horizons, thresholds, algorithms or subsets. These are
previously studied historical closes, not measured arrival times, execution
prices or an independent final test. The forecast is conditional on an S04
confirmation; it does not decide whether a level will be touched.

### Sample and question

- Same ICMarkets XAUUSD development protocol, shapes-02 M5 archive and
  price-forecast-dev-20261025-01 as O1, using the same pinned fingerprints.
  Replay [S04](p1_strategy_shapes.md) from closed OHLC. At each M5 open,
  use only M15 bars already complete and pivots already confirmed. Freeze
  the level and its history at the first touch, even if a new M15 closes
  before confirmation. Reset across gaps. Mirror support LONG for resistance
  SHORT. Check replay against archived S04 confirmations, levels, origins and
  visit counts; no review columns or subjective ratings as training inputs.
- 2,955 archive matches, 2,472 with exactly two earlier visits. Input-only:
  1,740 in later windows; 1,058 after spacing (514 LONG, 544 SHORT) **before**
  checking outcomes. Use O1's 20 expanding chronological FIT / calibration /
  validation folds with the stricter role masks, one-day lookback buffer
  and four-hour forward embargo. Drop simultaneous opposites and reserve
  the first event per rolling hour across sides within each role **before**
  removing incomplete answers. Never substitute a nearby event or a zero.
- Predict whether the bid in 60 minutes is strictly higher for support or
  lower for resistance. Flat is a negative class, never a direction hit.
  Compare always following the rejection and 15-minute momentum. Score the
  calibrated FIT frequency, BASIC and PLUS at identical times. Report both
  sides, quiet/active (FIT median ATR), third and later visits descriptively.
  A third visit means exactly two distinct prior visits under S04, not
  necessarily the third touch ever observed by a trader.

### Inputs, estimation and decision

- BASIC: side, log prior M5 ATR20, signed 15/60-minute changes and confirming
  body in prior ATR units. PLUS adds these eleven measurements:
  third-visit indicator; bars since last visit; most recent bounce strength
  and change from the preceding bounce (maximum favorable close distance
  from the pivot in the two M15 confirmation candles, in pivot confirmation
  ATR); approach speed (setup-relative move over the three M5 candles
  preceding the touch, negated and divided by three); separate high and low
  changes between the last two completed three-M5 blocks before contact,
  reflected for SHORT; deepest breach beyond the level through confirmation
  (zero if none); rejection wick on contact; closing distance from level;
  confirmation delay in M5 bars. M5 distances in the extra inputs use ATR20
  frozen immediately before contact. No additional veto or sweep requirement.
- Same O1 estimation: FIT-only standardization, L2 logistic C=0.1, add the
  calibration sum of residuals divided by (50 + calibration count), clip to
  [0,1], follow at probability >= 0.5. Report direction hits, Brier loss
  and five-bin reliability. Ridge alpha 10 for signed change and maximum
  up/down distances; compare absolute errors to zero/trailing hour and
  FIT median scaled by prior volatility. Movement is secondary only.
- Stop below 100 later valid examples, 30 per side or 12 weeks. Require
  lower Brier loss than **both** frequency and BASIC, positive lower bound
  on each paired weekly 95% gain interval (UTC Monday, 2,000 resamples,
  seed 341), and positive gains in at least three of four consecutive
  five-fold blocks against each. A pass permits further research only.
  A miss ends the Batch 1 directional experiments for reassessment. No
  subgroup rescue, no tuning against reserved data, no TP/SL simulation,
  P2 changes, model deployment, broker access or orders.

## Results · 19 December 2026 — STOP

[Commands](project_commands.md#p1-o2-repeated-levels) ·
[Files and functions](project_file_map.md#p1-o2-repeated-levels).
The rules above were committed before joining development answers. This
was an actual local training run, not just a detector or a unit test.

Replay matched the confirmations, origins, levels and prior visit counts
for all 2,955 events across 199,353 M5 closes. Of the 1,058 spaced later
events, 78 lacked a required minute. The 980 usable forecasts cover 87 UTC
weeks in November 2024–June 2026, including four flat endpoints. The
first fold used 582 FIT / 49 calibration / 46 validation rows and the
last used 1,546 / 68 / 49. Do not sum expanding training windows. In
each fold we fitted two logistic and two multi-output Ridge models; each
later event was scored once. No deployment weights saved.

| Forecast at the same confirmations | Right / 980 | Hit | Brier ↓ | Calibration error ↓ | MAE: end / max up / max down ↓ |
|---|---:|---:|---:|---:|---|
| Follow the rejection | 478 | 48.78% | — | — | — |
| Follow 15-minute momentum | 474 | 48.37% | — | — | — |
| Zero change / previous hour range | — | — | — | — | 7.998 / 6.174 / 6.980 |
| Earlier frequency / scaled medians | 484 | 49.39% | .25056 | 0.60 pp | 8.000 / 4.917 / 5.645 |
| BASIC: five controls | 441 | 45.00% | .25522 | 1.91 pp | 8.167 / 5.033 / 5.762 |
| PLUS: 16 inputs | 493 | 50.31% | .25728 | 2.68 pp | 8.300 / 5.103 / 5.838 |

**What changed?** PLUS classified nine more directions correctly than
frequency (+0.92 percentage points) but its probability estimates were
worse. Brier averages squared probability errors: confidently wrong costs
more than a near-even miss. Constant 50% would score .25. Of 79 PLUS
forecasts between 60% and 80%, mean predicted follow-through was 63.36%
(about 50 expected), observed **30/79 = 37.97%**. The 844 middle-bin
predictions averaged 49.84%, observed 50.00%. The remaining 57 averaged
37.17%, observed 45.61%. Do not flip the forecast or mine the bins for trades.

| Paired Brier gain (positive is better) | Average | Weekly 95% interval | Better blocks |
|---|---:|---|---:|
| PLUS vs frequency | −.00672 | −.01050 to −.00308 | 0/4 |
| PLUS vs BASIC | −.00206 | −.00486 to +.00066 | 0/4 |

The first interval is entirely negative. The second includes zero; it does
not establish a reliable difference. Neither passes. These are within-study
estimates on reused history, not independent final-test confidence levels.

| Setup/condition | n | Follow setup | PLUS hit | Brier: frequency / BASIC / PLUS |
|---|---:|---:|---:|---|
| Support LONG | 479 | 50.31% | 50.73% | .25116 / .25244 / .25380 |
| Resistance SHORT | 501 | 47.31% | 49.90% | .24998 / .25787 / .26061 |
| Active | 905 | 48.40% | 51.05% | .25030 / .25434 / .25657 |
| Quiet | 75 | 53.33% | 41.33% | .25365 / .26576 / .26588 |
| Third visit | 823 | 48.85% | 51.88% | .25012 / .25342 / .25422 |
| Later visit | 157 | 48.41% | 42.04% | .25286 / .26464 / .27335 |

The direction groups are the original setup sides, not simulated positions.
The third-visit row is **not** a standalone winning strategy: the simple
probability control still did better. O1's 50.09% was on different events,
so comparing that number to 50.31% does not measure improvement.

Movement errors are absolute XAUUSD quote units, not account P&L. Even
predicting zero change beat PLUS for the endpoint. Scaling historical
median excursions by recent volatility again beat copying the last hour's
up/down distances (about 20% and 19% lower error), but this is secondary
and does not show that price direction or order profitability is predictable.

### Verification

13 new tests plus 109 related regressions passed. The real run and read-only
inspection completed; duplicate publication was rejected before fitting.
Matched all 980 saved validation timestamps, roles and 60-minute answers
back to the pinned development archive. Independently recalculated the
headline hits, Brier and movement errors; checked code fingerprints, first
contact times, spacing, fold and visit counts. O1's saved study still
inspects unchanged. No entire-product, trading, P2 or live acceptance claim.

## Decision and next step

**Subsequent owner decision:** prioritize [Phase 3.1–3.2 trade group
simulation and labels](p1_trade_groups.md) as a separate question, not a
promotion of O2. The range-only proposal below is parked.

Close the Batch 1 directional line as promised. Do not search another
pattern, side, threshold or combination to rescue these results. No model
advances to Phase 3. Independent chart recognition remains a separate task.

**Proposed only: one range benchmark, not another directional model.**
The useful question left by O1 and O2 is whether simple volatility scaling
works outside these selected events. Before reading more answers, freeze an
hourly grid independent of patterns, the same 60-minute development folds
and one primary metric: mean of the absolute up/down excursion errors.
Compare a FIT median scaled by prior M5 ATR against unscaled FIT medians
and copying the last hour. Require a positive lower weekly 95% gain bound
and improvements in at least three of four time blocks against both, or
stop. Report both tails and quiet/active periods. Reuse the existing
[forecast archive](p1_market_prediction_dataset.md); prior experiments
already used normalized ranges. This would test that simple baseline's
incremental value, not claim a new discovery, fresh test or entry signal.
If direction is the only objective, stop here until there is new evidence.
No reserved answers, order simulations, broker changes or training in
this proposed check.
