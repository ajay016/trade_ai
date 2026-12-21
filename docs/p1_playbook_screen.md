# XAUUSD · local strategy library and development screen

**Decision: no candidate advances to trading or ML.** Two price rules failed the
development criteria. Two activity subsets and one separate video hypothesis
were too sparse. This is a finding about five precise implementations, not a
verdict on every interpretation of these materials.

## What we actually measured

Source: existing ICMarkets Standard demo XAUUSD M1 history, as bound by
`icmarkets-xauusd-decision-episode-build-v1-20260922-01`. Protocol digest
`fd08cbd9ad53603fdbcf14869d65b864138a29131523be1aa779bb42d0c12489`.
Only its 20 previously inspected development validation windows, November 2024
through June 2026, are scored. Historical warmup is allowed. No training,
final test, holdout, prospective results, news, Telegram or order connection.
87,377 eligible M5 start times per study, **not** 87,377 trades. Same history
for both studies. Script definitions, not a preregistered experiment.
[Run instructions](project_commands.md#p1-local-playbook-screen).

Think of a line at 2700. If price pokes above, returns below and keeps falling,
that is a rejection. If it closes above, returns to 2700 from above and holds,
that is a breakout retest. Those predict opposite moves. Count related descriptions
once and classify by observed sequence, never by the creator’s terminology.

### Implemented, with our adaptations explicit

- **A · SNIPER**. A large-body M5 (body ≥60% of range, range ≤2× prior
  ten-range mean), then a strictly enclosed candle. First close outside the
  mother within three more bars, in the direction of M15 close versus EMA20
  (seed first of 20; use context fixed before the last two M5s). Most recent
  qualifying pair wins. Stop one tick past the baby, target 3 times initial
  distance to stop (3R). Activity version also requires baby quieter than
  mother and breakout ≥1.5× prior ten mean tick counts.
- **B · HUNT_PIN**. Use the previous 20 closed M15 bars’ extremes, not a
  hand-selected support line. M5 breaches one, body back inside that level,
  rejection wick ≥3× non-zero body and ≥2/3 range. Very next M5 must close
  through the pin’s opposite end without touching its adverse end. Stop outside
  wick by 0.25× prior 14 M5 simple mean true range rounded out to at least one
  tick. Target 2R. Optional pin activity ≥1.5× prior 20 mean. More conservative
  than intrabar entry. Mirrored bearish cases and numeric windows are ours.
- **C · SWEEP_SHIFT_GAP**, separately added after A/B. Video-inspired M5
  proxy, not a literal copy or independent replication. With 22 consecutive bars,
  search backwards 3–9 bars for the latest single-sided breach of the preceding
  12-bar range and close inside. In 1–3 bars the first close past the other
  extreme of the three immediately pre-breach bars must have a directional
  body ≥prior 12 mean ranges. Require a three-candle wick gap around that
  push: for LONG the third low exceeds first high. Wait 1–5 bars after gap
  confirmation for the first return into it, not through it, and close back
  above. Reject if the sweep extreme is revisited or prior 12-bar high already
  touched. Stop one tick beyond the gap’s far side, target the original
  opposite extreme. Reverse for SHORT. No claim to recognize actual orders,
  a specific clock window, repeated raids or a discretionary swing.
- At confirmation, use **only the immediately following contiguous M5 open**
  as a chart reference, still beyond the breakout/reclaim boundary with stop
  and target on the correct sides. Otherwise skip. Conflicting A/B forecasts
  are suppressed; variants are compared separately, never aggregated. No
  pending orders. Example from C, 2024-11-07 05:25 UTC: upside reference
  2658.34 after reclaim of 2658.10, stop 2657.35, old range high 2661.27.
  This is a historical example, not a verified fill or a recommendation.

### Results

| 60 min primary | n / days | Direction | Momentum | Mean / median signed move | Excess [approx 95%] | Target / stop / neither / ambiguous |
|---|---:|---:|---:|---:|---:|---:|
| SNIPER | 889 / 378 | 48.93% | 48.82% | 0.27479 / -0.28 | 0.36698 [-0.38308, 1.11704] | 92 / 490 / 306 / 1 |
| SNIPER_ACTIVITY | 33 / 30 | 60.61% | 60.61% | 2.3003 / 1.4 | 1.95616 [-3.15895, 7.07128] | 2 / 13 / 18 / 0 |
| HUNT_PIN | 237 / 187 | 51.05% | 47.26% | -0.52979 / 0.13 | -0.54038 [-2.09901, 1.01824] | 23 / 108 / 106 / 0 |
| HUNT_PIN_ACTIVITY | 48 / 47 | 39.58% | 45.83% | -4.68771 / -1.71 | -4.6026 [-8.11163, -1.09358] | 5 / 21 / 22 / 0 |
| SWEEP_SHIFT_GAP | 83 / 77 | 48.19% | 45.78% | 1.30108 / -0.15 | 1.74016 [-0.7916, 4.27191] | 28 / 47 / 8 / 0 |

| 60 min | LONG n / hit | SHORT n / hit | Quiet n / hit | Wide n / hit | Excess in four successive 5-window blocks | Mean favorable / adverse range |
|---|---:|---:|---:|---:|---:|---:|
| SNIPER | 488 / 48.98% | 401 / 48.88% | 62 / 54.84% | 827 / 48.49% | -0.08 / 1.04 / -0.02 / 0.57 | 8.25 / 8.03983 |
| SNIPER_ACTIVITY | 15 / 53.33% | 18 / 66.67% | 8 / 62.50% | 25 / 60.00% | -0.85 / 0.46 / 3.93 / 4.75 | 10.53182 / 8.91667 |
| HUNT_PIN | 135 / 46.67% | 102 / 56.86% | 14 / 42.86% | 223 / 51.57% | 0.36 / -2.05 / -1.21 / 1.32 | 7.40747 / 8.97245 |
| HUNT_PIN_ACTIVITY | 40 / 45.00% | 8 / 12.50% | 3 / 33.33% | 45 / 40.00% | -0.99 / -3.50 / -3.46 / -14.87 | 5.74938 / 10.61396 |
| SWEEP_SHIFT_GAP | 35 / 37.14% | 48 / 56.25% | 5 / 40.00% | 78 / 48.72% | 1.07 / -0.34 / 4.02 / 1.88 | 9.56783 / 7.42434 |

| Secondary only | 15 min n / hit / signed mean | 240 min n / hit / signed mean |
|---|---:|---:|
| SNIPER | 1053 / 47.58% / -0.21863 | 534 / 49.63% / -0.73751 |
| SNIPER_ACTIVITY | 35 / 60.00% / -0.15971 | 30 / 46.67% / -6.48567 |
| HUNT_PIN | 251 / 46.61% / -0.41833 | 204 / 52.94% / 0.23931 |
| HUNT_PIN_ACTIVITY | 50 / 46.00% / -0.8266 | 46 / 39.13% / -4.11761 |
| SWEEP_SHIFT_GAP | 88 / 51.14% / 0.4492 | 68 / 51.47% / -4.84559 |

Direction = strictly positive move after multiplying by +1 for LONG or −1 for
SHORT. A flat endpoint is not a hit. Moves are XAUUSD quote-price units,
not account currency profits. Zero is the no-motion reference. Momentum uses the
previous 15 minutes' direction at the same checkpoints. Excess subtracts the
same-direction mean of eligible non-signal checkpoints from other dates in
the same window, UTC hour and activity regime (quiet = prior 20 mean M5
range below 0.05% of last close; otherwise wide). Require three other dates.
Peers are retrospective controls, not forecast inputs. Mean favorable/adverse
range is the maximum excursion each way before the horizon, even after a
threshold touch, not an exit simulation. The controls can overlap and be
reused. Approximate intervals cluster signal excess by ISO week, not by
control date. They do not correct for multiple comparisons or development
reuse. These are descriptive estimates, not calibrated probabilities.

Each variant reserves one full horizon before admitting another event, even
if the path later goes missing. Complete uninterrupted M5 checkpoints and
same-window endpoints required. Missing minutes reset context, so session
starts and post-gap periods are underrepresented. Exclusions in JSON. The
60-minute screen requires ≥100 events and ≥12 weeks, positive lower excess
bound, positive excess in ≥3/4 blocks, mean beating zero and momentum, and
direction beating both 50% and momentum. Those thresholds are screening
choices, not universal statistical rules. Secondary windows cannot rescue a miss.

The added first-touch diagnostic checks the first observed opening or high/low
crossing during the same horizon. When an open is inside and both barriers
are crossed on one M5 candle, sequence is unknown. Neither means neither
was observed before expiry. No early exits, trailing or partial targets.
**Not a backtest:** bid/ask fills, latency, spread, slippage, commission,
stop/freeze constraints, rejects and position sizing are not simulated.
Do not turn threshold counts into P&L.

A with activity got 20/33 right but tied momentum in accuracy AND mean.
B had more favorable endpoints than unfavorable, yet adverse sizes outweighed
them on average. C got 40/83 right with a positive mean but negative median;
27/48 shorts versus 13/35 longs is an observation, not permission to cherry-pick
shorts. More than half of C's first observations were stops. No automated
retraining, threshold search, order deployment or use of sealed outcomes.

## Source ledger

These IDs also index the [R2 passage and rule audit](p1_source_audit.md).
Use R2 for entry timing and stops. This screen's pooled families and
fixed-horizon labels are historical comparisons, not source reproductions.

**Current plan:** [multi-timeframe entry cards and first paired comparison](p1_entry_timing.md).
The screen and its one-hour proposals below are historical, not the
next experiment. In particular V27's block return and V29's later candle
break are different entry times, not interchangeable descriptions.

Local owner folder `trading_strategies` next to `trading_app`. No media copied
to Git. Original 33 MP4s (~75 min 51 s) plus V34 reviewed using audio and sampled chart frames,
including Hindi narration. Not a transcript or frame-by-frame verification.
Video IDs below are local to this ledger. Prefix after each title = first eight
SHA-256 hex digits. Calls to comment, subscribe or install software are not rules.

| ID | Video prefix · hash | Interpretation and disposition |
|---|---|---|
| V01 | 🎯 3-Step Sniper Entry (1 · 97069073 | H1 prior extreme reclaimed, M15 repeats, M5 order-block entry, other H1 extreme as objective. Not the PDF called SNIPER. |
| V02 | 📊 BOX THEORY IN TRADING! · 31397625 | Previous day high, midpoint, low. Fade M15 edge wicks toward middle; stand aside in middle. Not the timed BOX. |
| V03 | 📊 Price Action is the fo · C2913291 | M15 indecision in a range; update the trigger high/low when a newer relevant candle replaces it. Context only. |
| V04 | 📊 TYPES OF FAIR VALUE GA · 1B52506A | Third candle relative to second wick/body: hypothesized return, continuation or failure. No certainty a gap fills. |
| V05 | 15 Min Candle Ka Secret 5 · D6EDE304 | M15 range → M5 sweep and retest rejection. Stop past rejection candle; 5–6R is an aspiration, not evidence. |
| V06 | 1D DAILY BIAS + 15M WICK · C04B4484 | Daily sweep, refine inside yesterday’s wick on M15, confirmation at breaker/block/gap instead of an immediate open. Three alternate definitions. |
| V07 | Absorption, exhaustion, t · 806B410F | Absorption, exhaustion, takeover only at levels. Promotional examples, no measurable order flow supplied. |
| V08 | Agar Aapka Stop Loss Baar · C20F1B88 | M5 supply/demand, raid, structure change and return to the gap from that push. No H1 mapping requirement. |
| V09 | Big pole, small triangle · 1095685D | Pole and narrowing pennant continuation. Separate compression family; not a two-candle inside bar. |
| V10 | Bullet startegy learn Per · F04ED0FC | M5 sweep, shift, displacement, rejection on return to last opposite block or prior supply/demand. Do not substitute V08's gap entry or add a session clock. |
| V11 | CHANGE OF CHARACTER + LIQ · 60A376F2 | Change of character: a staircase of pivots differs from a vertical move; sharp moves without intervening swings are a warning. Separate possible context, not a measured stop inventory. |
| V12 | Comment 'PIN' · 2D8400AD | Same PIN family as PDF. Clip uses a high break; study waits for a close. Promotional hit rate ignored. |
| V13 | Comment 'TRAP' · 62720CB4 | Same retest as TRAP. The PDF fills in the activity/timeframe omitted in the reel. Not a second source of performance. |
| V14 | Day 01- What is SMC... · CA9F7055 | SMC vocabulary, liquidity narrative. No second entry model. |
| V15 | DAY 1-7 – HAMMER CANDLEST · A5BA4C9B | Hammer after decline, location and confirmation. Related to PIN, not a new vote. |
| V16 | DAY 2-7 – BULLISH ENGULFI · 50EBD74F | Engulfing body at support; KING adds thresholds. Alternate trigger, not mandatory with a pin. |
| V17 | DAY 3-7 – 2 POWERFUL BEAR · 14F4D638 | Shooting star or bearish engulfing after rise. Separate mirrored triggers; not to be stacked. |
| V18 | DAY 7-7 – INSIDE BAR CAND · CADE1C56 | Inside-bar high/low break, possible opposite mother stop. Different from the stricter PDF trigger and narrower stop in A. |
| V19 | EMA CROSS PE BUY KIYA - M · 198B8232 | 9/20 EMA crossover vs distance from VWAP. A feed tick-weighted proxy would not be actual traded VWAP. |
| V20 | Fibonacci levels are powe · 48092CFD | Anchor Fibonacci at meaningful extremes; reaction in zone, not automatic 0.618. Requires causal swing definition. |
| V21 | Higher timeframe for dire · FFE175CA | H1 sweep of an earlier peak → M5 rejection of that same high. H4/M15 alternative. [R1c: distinguish from V01 and V05](p1_sweep_retest.md). |
| V22 | How do you know the sweep · 51F0D179 | Equal lows, weak bounce, second breach, reclaim and last high broken. Pullback, stop below low, old high target. C does not require two breaches. |
| V23 | Is 80 second ki video ke · E93AB52D | M15 swing break plus 0.618–0.65 retracement overlapping gap, stop beyond gap, objective swing high. Separate filter, no ratio search. |
| V24 | Level Sahi Hai, Lekin Ent · 936FAE64 | Support/resistance zones, cleanliness, reaction, break/retest vs sweep. Opposite branches; keep separate. |
| V25 | LIQUIDITY GRAB vs SWEEP · 2B50E5D4 | Calls one wick a grab and multiple closes a sweep. B/C use a single breach and reclaim, not the multi-close variant. |
| V26 | Roz sirf 1 candle… aur po · 2DA49C19 | 09:15–09:20 opening range, M1 gap and engulfing return, stop beyond candle, 3R. Calendar-specific; no direct gold clock transplant. |
| V27 | Sirf 3 candles. Trade ka · 7EA61C64 | Daily extreme reclaim → H1/M30 rejection → M2–M5 last opposite candle, stop beyond block, local then hourly target. Separate hierarchy. |
| V28 | SMC doesn’t take years. I · 75CAB18B | SMC learning sequence, not a fully specified trigger. |
| V29 | Still confused about whic · 5EAFB617 | Block plus structure change, gap overlap OR sweep; alternatives with different stops. No actual institutional orders inferred. |
| V30 | The biggest player in the · 215F8445 | Iceberg replenishment via market-by-order/depth. Excluded: cannot observe individual orders in these candles. |
| V31 | Three drives. Three traps · DF06BFFE | Three drives into gap: successive raids, not three equal touches. No causal final-raid test given. |
| V32 | Trading algo banane mein · 92F57E3F | Platform tutorial and daily 9/21 crossover illustration. Exclude vendor performance and automation. |
| V33 | Ye 4 SMC concepts nahi pa · CF271F6C | Gap, sweep, structure change, last opposite candle. Confirms definitions; terminology differs from V25. |
| V34 | liquidity_sweep.mp4 · 185DD2C7 | 48.53 s, Hindi. Previous completed D1 high/low, M15 sweep, break of recent swing, three-candle gap in the push, return and engulfing confirmation. Separate from the M5 S02 definition. |

**V34 evidence, 19 December:** 00:13–19 marks yesterday's extremes, not
yesterday's trend. 00:20–32 shows the low pierced and a recent swing high
broken. 00:33–41 shows the gap and bullish engulfing return. 00:42–46 shows
entry 3343, fixed stop 3328 below the gap, objective 3388 at the next liquidity
level (previous high). The illustrated distances are 15 and 45, or 3:1 before
costs, not a universal target or performance record. No TP1 split in the
clip. The mirrored short, precise swing definition, deadlines, body overlap
and handling of missing broker days would be our choices. Animation and
promotional percentages are not a backtest. [Next experiment](p1_strategy_shapes.md#outcome-track).

### PDFs · 12 files, 8 distinct, 84 pages across distinct documents

Four duplicate pairs (BOX, older HUNT, PIN, TRAP) have identical content hashes.
The two different HUNT titles are **not** duplicate documents. Five original
documents matched the [previous page review](p1_strategy_pdf_review.md); the
three additions are CANDLE, ATR HUNT and KING. All are from one creator;
repeat clips do not independently corroborate a strategy.

| PDF prefix / digest | Pages | How to use the rule |
|---|---|---|
| SNIPER A1B8C720 | 2–7, 9–10 | A. The PDF's mother close and baby stop differ from V18. Exit back inside is not applied to forecast endpoints. |
| PIN D9C631ED | 4–8, 11 | B. Strong support or previous-day low, pin with high activity, next high break, low-first cancellation. 2R and possible trail, not 85% evidence. |
| HUNT Patterns 47F57667 | 2–8 | Known repeated levels and wick reclaim, next confirmation. B uses rolling extremes instead of discretionary levels. |
| HUNT - Stop-Loss Hunting 2B54FF70 | 4–8, 11 | B borrows post-sweep 0.25 ATR buffer, not the alternative 0.5–0.75 ATR support cushion. Its 55–60% wick suggestion is weaker than B. |
| CANDLE DAF5BF78 | 2–9 | Context dictionary: wick/body, prior move, level, activity, next candle. Hammer vs hanging man and inverted hammer vs shooting star depend on location. Dojis and spinning tops alone are not entries. |
| KING F177A370 | 2, 4–8, 11 | Alternate bullish trigger at M15 support: M5 body covers prior red body and ≥2× its size, near-high close, activity ≥1.5× prior 20, next high break before low. Stop below, half at 2R, trail rest toward 3R. Not combined with pin. |
| TRAP 88E876D3 | 2–9 | Genuine M15 resistance breakout confirmed on M5 with activity, quiet pullback and renewed lower-wick rejection above the level. Stop below wick, ≥2R, fail on close below. Not a failed-breakout short. Deferred. |
| BOX 9CF4C66D | 2–9 | 12:30–14:15 India equity range then post-14:20 breakout and retest. Do not transplant to continuous gold or confuse with V02. |

### Research checks and bounded next step

- [New York Fed, Osler](https://www.newyorkfed.org/research/staff_reports/sr125)
  found different order clustering near FX levels consistent with either
  reversals or acceleration. Motivation for separate branches, not evidence for
  these particular XAUUSD rules or claims about manipulative intent.
- [MQL5 rates](https://www.mql5.com/en/docs/constants/structures/mqlrates)
  separates tick volume from real traded volume. Activity here is broker-specific.
- [Intraday gold-market study](https://www.sciencedirect.com/science/article/pii/S1042443121001876)
  illustrates why searching many rules can mislead. Different venue, not a
  replacement for our test.

Stop A/B as specified. Park sparse versions including C without changing them.
One distinct remaining hypothesis worth a bounded comparison: **TRAP**
breakout that holds on first retest versus breakout without waiting.
Define repeated levels causally on M15, M5 breakout/return deadlines,
invalidation, stop, 2R reference and the same 60-minute gate before looking
at more outcomes. Compare on equal post-confirmation time as well as missed
events. If it fails or is sparse, close this library screen. Only independent
replication could justify a later separate cost-aware simulation, shadow and
explicitly approved demo path. No new live consumer, environment setting or
training budget follows from this review.
