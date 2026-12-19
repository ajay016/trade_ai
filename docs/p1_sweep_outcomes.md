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
