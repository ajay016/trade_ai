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
