# P1 R2 · source-by-source entry and stop replay

[Results](#results) · [Each replay](#entry-by-entry) · [All target settings](#same-entries-across-all-target-settings) · [How to inspect](project_commands.md#p1-r2-source-audit).
**21 December 2026.** Findings and source corrections below are subsequent to
the pre-score record (341ba64). The immutable simulation has not been rewritten.

Local PC only. This supersedes earlier source attributions, **not** the
immutable results. [Video IDs, filenames and hashes](p1_playbook_screen.md#source-ledger).
Revisited relevant frames and spoken passages (not continuous transcripts)
for all 34 videos and the text/checklists of 12 PDFs, eight distinct by
content. Duplicate downloads do not count as independent strategies.
Timestamps below are playback offsets. No strategy has a validated win rate.

## Design recorded before scoring

Use the same 64 ICMarkets Standard development quote windows (6 April–2
July 2026), not blind data. Compare against the corrected R1b clocks plus
R1c V01 return/V21 swing. Keep controls, extrapolations, and different
entry times separate. Include zero decisions. Recompute from bid candles,
check triggers against native quotes, then replay both directions separately
where relevant. For V27 compare to the original diagnostic, not its hybrid.
The channel sketch is the owner's, not evidence for a presenter. Old pooled
S01–S04, S05.3 trend-only, combined or fixed-stop screens are **not** source
rules. Do not fit thresholds, select by profit, promote, or open reserved data.

Use the owner's two / three targets instead of any source profit targets,
early management or sizing: 0.10 total, TP1 at 4/5/6 **price units** from
actual fill, TP2 10, TP3 15. 60/40 vs 60/20/20 and 70/30 vs 70/20/10.
Primary stays 5 and 60%. Request entry-stop protection on **every remaining
leg** on TP1 execution; simulated acknowledgement at least 250 ms later,
not guaranteed. No time exit. Actual bid/ask, 250 ms entry delay, .01 adverse
slippage per fill, zero commission and stop/freeze distances assumed. Use
the existing zero-fee reweighting check. Exclude unknown paths from cash,
not from counts; missing or ambiguous quotes can obscure losses. Compare
group cash only where both settled on the same entry. Include early vs later
(June 8 UTC), same decisions across the full grid and missing-path stress.
Not equal risk, independent trades or an account equity curve.

## One source at a time

"Below/above" without a distance = .01 outside; "at" = exact. These and
all numerical definitions of discretionary shapes, freshness, wait limits
and proximity are study choices, **not** dictated by the clips. Use prior
completed levels, strict swing pivots with two finished bars on either side,
no hindsight entries. Mirror directions not shown are separate extrapolations;
read per-side counts before using pooled rows. A flagged unknown stop means
the corresponding result is **only a proxy**. Rows marked context are
excluded rather than assigned a made-up trade. No claim that every trading
choice can be recovered from an illustration.

Specific modelling choices: prior broker D1 verified against the saved daily
reference; H4 starts on broker clock and allows the archive's scheduled
break and up to five absent minutes. M15 levels for the intraday books
use up to 32 completed bars, with repeat tolerance 10% of the previous
20 execution candles' mean range. For V12/V13 the M15/M5 mapping uses
the linked books, not a separate claim about the videos. V01 and V21
use chart-inferred protective anchors where narration is incomplete.
A return means the first qualifying bid quote, not a retrospectively
filled limit at the drawn line. Quotes establish order; sales close on
ask, buys on bid. Missing historical exchange volume, order flow, the
presenter's discretion and unquoted trigger prices cannot be recovered.

| ID · passage | Timeframe, entry, original stop and audit decision |
|---|---|
| V01 0:06–53 | H1 prior-bar sweep and close inside → M15 repeats → M5 last opposite candle. Separate identification close and drawn return. SL beyond block from drawing. Not the SNIPER PDF. |
| V02 0:17–50 | Prior D1 high/low → M15 edge wick (≥2 bodies) closing back in same half; no middle. SL not stated; wick proxy. |
| V03 1:10–28 | M15 range indecision and replacing highs/lows. Context; no unique stop/trigger pair. |
| V04 0:16–40 | Gap classification and continuation, not a complete entry/SL. Context. |
| V05 0:08–45 | M15 two-wick small body → M5 upper sweep → later retest. **Rejection OR red**, not necessarily both. SL above retest high. SHORT example only. Keep prior ≤12 bars to sweep, ≤6 to return, require range intact. |
| V06 0:05–48 | Two completed daily candles: high raid/recovery; **next day** M15 rejection of gap, block or breaker in previous upper wick. Test already visible zones from that previous day separately from old same-day gap. No direct open. Exact confirmation and SL unspecified: bearish close back below zone, stop beyond far edge as proxies. |
| V07 0:09–24 | Order-flow absorption; no order-flow evidence. Excluded. |
| V08 4:21–5:29 | **M5** strong supply/demand, grab, opposite swing break, gap of that push, actual return. Remove the prior H1 map. Depicted SL outside gap; buffer inferred. |
| V09 0:32–51 | Bull pole and converging pennant; D1 close above top line, SL under pennant low. Count only closed setups, no late entry across maintenance. Shape proxy, not an inside bar. |
| V10 2:15–4:30, 4:54–6:45 | M5 sweep → **confirmed swing** break → aggressive displacement → return and rejection at last opposite block OR old supply/demand, SL outside respective zone. Cancel if broken. Not a generic gap entry or an imported time window. |
| V11 5:20–6:33, 7:10–8:30 | M15 staircase, change of character, fresh gap rejection, **nearby** untouched prior liquidity, not a vertical approach with distant levels. Stop outside gap inferred. |
| V12 1:12–54 | Support/PDL, wick ≥3 bodies, **next** high break, SL under pin. Hidden hours/activity referred to PIN; bare signal a control. |
| V13 0:42–1:50 | Break close, retest green long lower wick, SL under line. Video refers to TRAP for hidden clock/activity. |
| V14 0:52–1:06 | Concept overview, no standalone order. |
| V15 0:43–1:20 | H4 hammer after decline at support, next high break, SL hammer low. |
| V16 0:42–1:19 | H4 bullish body engulf at support, next high break OR strong bullish follow-up close. Separate clocks. SL pattern low. |
| V17 0:51–78, 2:13–40 | H4 star next low break vs bearish engulf follow-through. SL respective pattern high. Follow-through quantified as next red close under low. |
| V18 1:19–2:02 | H4 inside high/low break, opposite mother extreme SL. Trend, activity and location discretionary: bare break is control. Separate confirmation with completed breakout volume; not the PDF. |
| V19 0:45–1:13 | 9/20 EMA cross near VWAP. No actual traded VWAP or precise proximity/stop. Context only. |
| V20 0:09–33 | Fibonacci anchoring and reaction, no automatic ratio trade. Context; see V23 for distinct setup. |
| V21 0:13–45 | H1 sweeps **earlier swing**, M5 rejects same price and closes back. SL past rejecting high. SHORT shown, LONG mirror. H4/M15 separately. Previous candle V21_high is not this. |
| V22 0:05–35 | M15 equal lows, weak bounce, second undercut and recovery, strong break of **pre-raid last high**, pullback, SL under second low. Drawing allows recovery after breach; pullback depth not quantified. |
| V23 0:27–1:13 | M15 structure break, confirmed high, return inside intersection of 0.618–0.65 and push gap. SL just below gap. LONG. |
| V24 1:03–2:00, 3:00–4:54, 5:55–8:14 | H1 structure + H1 rejection zones, at least two quality checks, M5 timing. A: ≥60% body beyond, bounce, SL outside zone. B: reversal close (tested) or just inside (depth unspecified, not tested), SL **at** wick. C: structure shift then actual gap return, SL outside gap. Not a blind trend entry. |
| V25 0:14–43 | Single-wick grab vs multi-close sweep terminology. Context only. |
| V26 0:19–1:16 | 09:15–09:20 opening M5 → M1 breakout gap → return → **wait for engulf**, stop beyond engulf candle. Allow the return candle or later confirmation in the zone. India inferred. |
| V27 0:10–1:11 | D1 prior-day sweep/recovery, H1 or M30 rejection, M2–M5 push then actual return to last opposite candle. SL beyond that block. No V29 confirmation graft. LONG shown, mirror separate. |
| V28 0:23–38 | SMC study sequence. Context, no discrete trigger. |
| V29 0:06–59, 1:03–1:38, 1:50–2:38 | H4 block; H1 shift / H4 gap / equal-level raid alternatives. **Complete H1 revisit then break its extreme**. Stop beyond block for change/gap, beyond sweep wick for raid. Drawn body and stop not coincident: include the full wick, not just .01 past the body. Distinguish overlap from gap followed by block. Bonus all-three confluence separately, not mandatory. Crypto example transferred, not Bitcoin data. |
| V30 1:05–23 | Market-by-order iceberg example. Cannot observe, excluded. |
| V31 0:15–44 | Three drives; no mechanical final-raid trigger or stop identified. Context only. |
| V32 0:48–1:06 | Platform automation illustration, not a prior gold strategy. No vendor or platform experiment. |
| V33 0:47–1:08 | SMC vocabulary, no standalone entry. |
| V34 0:16–47 | Previous D1 level → M15 raid today, recent swing break, same push gap, engulf on return. SL beyond gap, not sweep. Do not wait for today's D1 close. |

### PDF rules · distinct content, not downloads

Intraday book settings applied to XAUUSD, **not** Nifty transactions. IST
09:30–11:30 and 14:15–15:00 (ATR 14:00–15:05), end exclusive. Up to two
signals/day per timed intraday book variant. BOX has its own clock and
HUNT Patterns has neither these hours nor this cap. Broker tick counts stand in for
volume; true exchange volume is unavailable. No full breakout-candle volume
used for an intrabar decision. Strong body ≥60%, long wick ≥body unless
specified. Only the grouped exits determine post-entry outcomes.

| PDF · hash prefix · pages | Trigger and SL |
|---|---|
| BOX 9CF4C66D 2–9 | 12:30–14:15 high/low, 14:20–15:00 M5 strong close outside, elevated activity, later directional hold, SL outside broken edge. Cancel close inside. Width <15 inherited proxy, activity ≥1.5× previous 20. |
| CANDLE DAF5BF78 2–9 | Twelve shapes and a checklist. No unique timeframe or SL. Context only. |
| HUNT ATR 2B54FF70 4–8,11 | M15 repeated support, swing/PDL → M5 wick ≥60%, entire body above, ≥1.5× prior 20, next green high break (separate green close option). SL **sweep low minus ¼ ATR(14)** p6, not pre-sweep support formula p7. Use Wilder smoothing. |
| HUNT Patterns 47F57667 3–8 | No prescribed timeframe. M15/M5 proxy. Keep repeated support + next green reclaim, repeated resistance + next close below, equal-low close back, and round reclaim distinct. SL outside sweep extreme; avoid round stop on round case. |
| KING F177A370 4–8,11 | M15 support/PDL, M5 green body covers and ≥2× previous red after decline, activity ≥1.5× prior 20. Next high before low; SL beyond green low. Close near high a preference, not mandatory. |
| PIN D9C631ED 4–8,11 | M15 support/PDL → M5 ≥3 bodies lower wick, body top third, reclaim and ≥1.5× prior 20. Next high before low, SL under pin. |
| SNIPER A1B8C720 2–7,10 | Completed M15 trend (EMA20) → M5 strong mother ≤2× prior ten mean range, strictly inside quieter baby → first strong trend close past mother ≥1.5× prior ten. No three-bar cut. SL past **baby**. |
| TRAP 88E876D3 4–8,11 | M15 2–3 visits, M5 strong high-activity close outside, quieter pullback, renewed activity on green lower-wick trigger above. Cancel close below. Test both line and wick SL. |

Live server: none. Payment + email: none. No P2/P3 access or deployment.

## Results

**Better fidelity, no validated strategy.** Reviewed **34 videos** individually:
22 have at least one coded rule or diagnostic, 12 do not. Of **eight distinct
PDFs**, seven have replay rules; CANDLE is a checklist. See the ID ledger above
for what was and was not possible. The 62 source-related rows include variations,
adaptations and simplified controls, **not** 62 literal reproductions or 62
independent strategies. Separate from them are two owner channel comparisons
and one non-source V24 alternative.

Using TP1 = 5, 60% off at TP1: of those 62, **8 positive with both groups,
25 negative with both, 29 without a completed pair** (26 never signalled,
3 signalled but no paired outcome). No positive row had more than ten
comparable completions. These are totals on these entries, not validated win
rates. Of 1,073 signal records (1,026 distinct timestamp/side keys), 1,012
filled: 356 hit TP1 first, 460 the original stop first and 196 had no
defensible first result. **Only 722** had both group outcomes. No summing
across strategies: many share prices, times and positions. No assumption
that incomplete cases are random. Sorting winners here would select on
repeatedly inspected development data, with very different dollar risks.

### What changed, one setup at a time

- **V01 vs V21.** Kept the two V01 clocks and the corrected V21 swing.
  V01 identification and return are both negative overall. Identification
  flips from +484.98/+501.64 before June 8 UTC to −894.98/−895.24 after
  (13 vs 12 pairs). V21's actual SHORT illustration: 5 pairs, −52.10/−42.10.
  H4/M15 is not the H1/M5 illustration.
- **V02, V05, V06.** V02 remains negative with a proxy stop. V05 uses body
  ≤⅓ of range for the first candle and a wick ≥one body for rejection.
  A red retest need not also meet that wick test. 85 old signals retained,
  48 added. The 50 common finished entries give *identical* −379.08/−279.08.
  The additional 31 completed pairs contribute +234.76/+264.74. Overall
  −144.32/−14.34, not a win. 7 of 133 never filled. Of 126 fills, 37 hit
  TP1 first, 53 hit SL first, 36 unknown; 9 more lost evidence after TP1.
  39 of the 45 incomplete fills involved quote gaps and 6 unreliable ordering.
  The later 26 pairs were positive; the earlier 55 were negative. Even
  −14.34 becomes −203.76 for three targets at 5/60 on the 78 entries
  complete across all settings. V06 now uses yesterday's pre-existing zone,
  not today's new one. One block setup outside coverage, no scorable signal.
- **V08, V09, V10, V11.** For V08/V10 use a prior untouched M5 pivot
  (32 bars), up to six bars to break the opposite swing. Strong departure
  uses the prior 12-bar mean range within two bars. V08: 0 → 34 fills;
  both sides and both periods negative. No qualifying V09 five-day pole,
  three narrowing candles and daily break. V10 requires a *separate* push
  within three bars after the shift and first rejection within six bars.
  None of the five block times match the prior five. The one profitable
  zone return cannot establish an advantage. V11 requires nearby liquidity
  (within three recent average ranges); both fills lack complete quotes.
- **V12 vs PIN, V13 vs TRAP.** Bare video versions use the M15/M5
  interpretation without hidden book filters. V12 lost on aggregate; PIN
  had just one loss. V13 shows a small gain on eight pairs, negative on
  seven early cases and driven by one later result. It turns negative at
  TP1 = 6. The stricter TRAP book did not trigger with **either** stop.
  The V13 profit is not evidence for TRAP.
- **V15–18.** H4 only, broker day aligned. V15 had one unfillable signal,
  V16 no verified entry, V17 one interrupted fill. V18 inside high/low
  break: of 116 directional watches, 62 lacked a fresh reference, 28 had
  gaps, 2 were ambiguous and 12 invalidated. Twelve filled; ten reached
  TP1, two unknown. The opposite mother stop is wide: median original
  risk on settled groups about $409.35. Charging the two incomplete trades
  at their last provable stops turns +458.24/+438.18 into **−246.26/−266.32**.
  The additional close, activity, location and trend filter produced zero.
  Neither is the SNIPER book.
- **V22, V23.** V22 now allows recovery after the second breach and requires
  breaking the high *before* the raid. One completed loss. V23 six complete
  LONG returns were positive overall, but the later four total −10.30/−0.30;
  28 other return watches had gaps.
- **V24.** H1 map and trend, no added M15 gate. Require at least two of
  prominence, repeated reactions, intactness and departure. The M5 bounce
  after a breakout led to one positive pair. Two reversal-close trades
  lost. No confirmed gap return. **Correction to pre-score transcription:**
  listening again at 05:58–06:10, the choice is *at the reversal close or
  just inside*, not on a subsequent break. `V24_wick` tests the close with
  SL exactly at the wick. No numerical inside depth provided. The saved
  `V24_break` stays visible **only** as a non-source control; not a source
  result and not counted in the 62.
- **V26.** Indian 09:15–09:20 M5, subsequent M1 return and engulf, not
  a 09:30 book filter. Wait while contact continues. Two old signals retained,
  eight added. Five complete losses, four gaps and one ordering problem.
  The single known TP1 did not have a complete group. No improvement shown.
- **V27.** Tested all eight pairings after confirmed daily rejection, including
  M2, M3 and M4 without a straddling partial candle. Require the push during
  the following higher timeframe, return within six lower bars. Negative
  at 5/60 in every pairing both pooled and on the illustrated LONG side.
  H1/M5 reproduced the previous return result: ten pairs −66.84/−66.84,
  of which seven LONG −93.24/−93.24. No extra V29 break imposed.
- **V29.** Block body for contact, **wick** for risk, sweep extreme when
  using the raid. Keep the 24-hour search budget after arming rather than
  only the next H1 candle to break. Two change and one gap-then-block
  watches encountered quote gaps **before entry**. No eligible overlap,
  raid or all-three watch. No performance verdict.
- **V34.** One confirmed daily-level → M15 example. The profit is real
  in the simulation, but one observation answers nothing about recurrence.
- **BOX, KING, HUNT ATR, SNIPER.** No BOX or KING trigger; the Wilder
  quarter-ATR calculation moved one stop but did not change the simulated
  fill on that single loss. No completed green-close alternative.
  SNIPER removed the arbitrary three-candle cutoff; three instead of two
  signals, still just one comparable completion. Separate D1 → H1 transfers
  (suffix `_H1`) yielded no signals. These are not tests of Indian stocks.
- **HUNT Patterns.** Equal lows, support and round reclaim (50-unit grid)
  stayed negative. For resistance, the following M5 must close back below
  the repeated M15 level, not necessarily be red. Five additional signals,
  three additional completed pairs. Nine of 14 reached TP1 first, three
  stopped first, two unknown. Eleven completed two-leg, nine completed
  three-leg. Same nine: **+181.66/+211.66**. Only two pairs in the later
  period. Positive on seven entries complete across the grid; stress on
  each group's entire filled sample +180.56/+170.56. This is a lead to
  reproduce independently, not proof or an exact timeframe claim.
- **Owner channels.** The two unchanged custom rows are separate from the
  videos. Touch barely positive on 36; waiting negative on five. Different
  samples, not evidence for generic trend lines. S05.3 is still parked.

Stress is an illustration, **not** a guaranteed worst case. For each group
separately keep realized legs and charge missing legs at the original or
acknowledged entry stop plus one tick adverse. No use of later quotes to
fill a hole. Pending entry deadlines apply before entry only. A >5 s quote
gap, ambiguous evidence or archive boundary can leave an outcome unknown;
there is **no** 60-minute exit.

### One replay you can follow

V05 SHORT, 10 April 2026 UTC. M15 high 4768.76 known at 12:00,
swept on M5 ending 12:05. At 12:20 the next qualifying retest closed green
(open 4767.01, high 4771.20, low 4765.81, close 4768.50) but rejected
below 4768.76. It is an added signal under “rejection OR red.”

1. Simulated sell 0.10 at 4768.28 at 12:20:00.443. SL 4771.21,
   one tick beyond the rejecting high. Targets 4763.28, 4758.28, 4753.28.
2. 12:23:11.528 TP1 filled 4763.29 (+29.94 on 0.06). Both remaining
   0.02 legs requested entry protection immediately. Both acknowledged
   at 12:23:11.926, 398 ms later.
3. 12:30:01.898 both protected stops filled 4770.23 (−3.90 each).
   Group +22.14, **not** +29.94. Price can move through entry between
   executable quotes. Break-even is the requested stop level, not a
   promise of an exact fill. 60% refers to **volume**, not total profit.

## Entry by entry

Default 5/60. All amounts simulated USD; positive means a gain. Watches
are candidates before confirming price triggers, duplicate and session
checks. Signals without fills are not trades. TP1 / original SL / unknown
describe the **first leg** among fills. Open 2/3 includes cases where TP1
hit but another leg is unknown. Both = same filled entries with **all**
legs resolved for both groups. W/L and Net 2/3 use **only those pairs**.
W/L = profitable / losing groups after simulated fills, not TP1 counts.
Both group sizes had identical counts at 5/60; amounts can differ.
An em dash is unavailable, not zero. Prior = prior comparable rule on its
own sample (R1, including R1b/c clock fixes); V06 prior uses same-day gap
and V27 H1/M5 prior is V27_return. No paired improvement claim from totals
on different entries. Rows marked * are not sources. H4_swing belongs to V21.

| Rule | Watches | Signals | Filled | TP1/SL/? | Open 2/3 | Both | W/L | Net 2 | Net 3 | Prior N: 2 / 3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `V01_stack` | 65 | 64 | 62 | 25/10/27 | 34/37 | 25 | 15/10 | -410.00 | -393.60 | 25: -410.00 / -393.60 |
| `V01_return` | 65 | 34 | 33 | 11/12/10 | 13/13 | 20 | 8/12 | -247.40 | -247.46 | 20: -247.40 / -247.46 |
| `V02_box` | 47 | 47 | 46 | 24/13/9 | 17/18 | 28 | 15/13 | -100.52 | -100.72 | 27: -130.26 / -130.46 |
| `V05_retest` | 134 | 133 | 126 | 37/53/36 | 45/45 | 81 | 28/53 | -144.32 | -14.34 | 50: -379.08 / -279.08 |
| `V06_gap` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 1: -73.10 / -73.10 |
| `V06_block` | 1 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `V06_breaker` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `V08_gap` | 62 | 38 | 34 | 7/20/7 | 7/7 | 27 | 7/20 | -495.78 | -505.80 | 0: — / — |
| `V09_pennant` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `V10_block` | 5 | 5 | 5 | 2/3/0 | 0/0 | 5 | 2/3 | -80.50 | -60.50 | 2: -41.78 / -41.78 |
| `V10_zone` | 1 | 1 | 1 | 1/0/0 | 0/0 | 1 | 1/0 | 29.90 | 29.90 | new |
| `V11_context` | 2 | 2 | 2 | 0/0/2 | 2/2 | 0 | — | — | — | 1: 69.90 / 79.90 |
| `V12_pin` | 124 | 81 | 75 | 23/33/19 | 23/25 | 50 | 17/33 | -1161.76 | -1198.86 | 50: -1161.76 / -1198.86 |
| `V13_line` | 10 | 10 | 9 | 5/3/1 | 1/1 | 8 | 5/3 | 49.42 | 59.42 | 5: 74.86 / 84.86 |
| `V15_hammer` | 2 | 1 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `V16_engulf` | 2 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `V16_close` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `V17_star` | 1 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `V17_engulf` | 1 | 1 | 1 | 1/0/0 | 1/1 | 0 | — | — | — | 0: — / — |
| `V18_inside` | 116 | 12 | 12 | 10/0/2 | 2/2 | 10 | 10/0 | 458.24 | 438.18 | 10: 458.24 / 438.18 |
| `V18_close` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `V21_swing` | 17 | 17 | 16 | 10/6/0 | 3/3 | 13 | 7/6 | -24.42 | -24.42 | 13: -24.42 / -24.42 |
| `H4_swing` | 8 | 8 | 8 | 5/2/1 | 2/2 | 6 | 4/2 | -44.30 | -54.46 | 6: -44.30 / -54.46 |
| `V22_second` | 1 | 1 | 1 | 0/1/0 | 0/0 | 1 | 0/1 | -142.80 | -142.80 | 0: — / — |
| `V23_pocket` | 51 | 6 | 6 | 2/4/0 | 0/0 | 6 | 2/4 | 44.10 | 34.00 | 6: 44.10 / 34.00 |
| `V24_retest` | 1 | 1 | 1 | 1/0/0 | 0/0 | 1 | 1/0 | 69.90 | 49.68 | 1: 69.90 / 79.90 |
| `V24_wick` | 2 | 2 | 2 | 0/2/0 | 0/0 | 2 | 0/2 | -154.20 | -154.20 | 6: -274.10 / -264.10 |
| `V24_gap` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 2: 66.50 / 76.50 |
| `V26_open` | 10 | 10 | 10 | 1/5/4 | 5/5 | 5 | 0/5 | -47.00 | -47.00 | 1: -12.30 / -12.30 |
| `V27_H1_M2` | 37 | 23 | 21 | 6/10/5 | 9/9 | 12 | 2/10 | -198.68 | -198.68 | new |
| `V27_H1_M3` | 33 | 16 | 16 | 4/9/3 | 5/5 | 11 | 2/9 | -250.06 | -250.06 | new |
| `V27_H1_M4` | 28 | 14 | 13 | 4/6/3 | 4/4 | 9 | 3/6 | -74.30 | -94.32 | new |
| `V27_H1_M5` | 22 | 14 | 14 | 7/5/2 | 3/4 | 10 | 5/5 | -66.84 | -66.84 | 10: -66.84 / -66.84 |
| `V27_M30_M2` | 60 | 35 | 33 | 8/17/8 | 11/11 | 22 | 5/17 | -295.10 | -295.10 | new |
| `V27_M30_M3` | 45 | 24 | 22 | 7/9/6 | 7/7 | 15 | 6/9 | -135.02 | -115.02 | new |
| `V27_M30_M4` | 27 | 13 | 12 | 3/5/4 | 4/4 | 8 | 3/5 | -125.34 | -125.34 | new |
| `V27_M30_M5` | 18 | 7 | 5 | 3/1/1 | 1/2 | 3 | 2/1 | -7.36 | -7.36 | new |
| `V29_change` | 2 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `V29_overlap` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `V29_gap_then_block` | 1 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `V29_raid` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `V29_bonus` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `V34_gap` | 1 | 1 | 1 | 1/0/0 | 0/0 | 1 | 1/0 | 69.90 | 79.90 | 1: 69.90 / 79.90 |
| `BOX` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `HUNT_ATR` | 7 | 1 | 1 | 0/1/0 | 0/0 | 1 | 0/1 | -44.40 | -44.40 | 1: -44.40 / -44.40 |
| `KING` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `PIN` | 5 | 1 | 1 | 0/1/0 | 0/0 | 1 | 0/1 | -36.10 | -36.10 | 1: -36.10 / -36.10 |
| `SNIPER` | 3 | 3 | 3 | 2/0/1 | 1/2 | 1 | 1/0 | 69.90 | 79.90 | 1: 69.90 / 79.90 |
| `TRAP` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | 0: — / — |
| `HUNT_close` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `TRAP_line` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `HUNT_equal` | 48 | 48 | 46 | 15/24/7 | 9/11 | 35 | 11/24 | -411.12 | -431.48 | 35: -411.12 / -431.48 |
| `HUNT_support` | 8 | 8 | 6 | 3/3/0 | 0/0 | 6 | 3/3 | -120.28 | -110.28 | 6: -120.28 / -110.28 |
| `HUNT_round` | 378 | 377 | 354 | 119/199/36 | 55/65 | 289 | 90/199 | -3743.82 | -3614.98 | 288: -3707.02 / -3578.18 |
| `HUNT_resistance` | 14 | 14 | 14 | 9/3/2 | 3/5 | 9 | 6/3 | 181.66 | 211.66 | 6: 164.76 / 184.76 |
| `HUNT_ATR_H1` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `KING_H1` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `PIN_H1` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `SNIPER_H1` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `TRAP_H1` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `HUNT_close_H1` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `TRAP_line_H1` | 0 | 0 | 0 | 0/0/0 | 0/0 | 0 | — | — | — | new |
| `V24_break` * | 2 | 1 | 1 | 0/1/0 | 0/0 | 1 | 0/1 | -64.10 | -64.10 | new |
| `channel_touch` * | 55 | 55 | 50 | 19/21/10 | 14/14 | 36 | 15/21 | 15.86 | 24.62 | 36: 15.86 / 24.62 |
| `channel_wait` * | 8 | 8 | 8 | 1/4/3 | 3/3 | 5 | 1/4 | -277.76 | -277.76 | 5: -277.76 / -277.76 |

### Directions and periods

5/60, each cell **paired count: two / three**. A mirror trade is not
automatically supported by a one-sided illustration. Early vs later splits
at 8 June UTC; descriptive, not an untouched test. Omit rows without pairs.

| Rule | LONG | SHORT | Early | Later |
| --- | --- | --- | --- | --- |
| `V01_stack` | 10: -774.90 / -808.04 | 15: 364.90 / 414.44 | 13: 484.98 / 501.64 | 12: -894.98 / -895.24 |
| `V01_return` | 8: -200.30 / -210.30 | 12: -47.10 / -37.16 | 10: -70.30 / -60.36 | 10: -177.10 / -187.10 |
| `V02_box` | 18: -91.28 / -111.48 | 10: -9.24 / 10.76 | 20: -146.08 / -136.20 | 8: 45.56 / 35.48 |
| `V05_retest` | — | 81: -144.32 / -14.34 | 55: -287.16 / -177.16 | 26: 142.84 / 162.82 |
| `V08_gap` | 15: -338.06 / -348.08 | 12: -157.72 / -157.72 | 17: -248.70 / -268.72 | 10: -247.08 / -237.08 |
| `V10_block` | 4: -150.40 / -140.40 | 1: 69.90 / 79.90 | 3: 80.60 / 100.60 | 2: -161.10 / -161.10 |
| `V10_zone` | 1: 29.90 / 29.90 | — | — | 1: 29.90 / 29.90 |
| `V12_pin` | 50: -1161.76 / -1198.86 | — | 37: -1123.46 / -1150.50 | 13: -38.30 / -48.36 |
| `V13_line` | 8: 49.42 / 59.42 | — | 7: -20.48 / -20.48 | 1: 69.90 / 79.90 |
| `V18_inside` | 7: 368.74 / 348.68 | 3: 89.50 / 89.50 | 6: 258.68 / 248.62 | 4: 199.56 / 189.56 |
| `V21_swing` | 8: 27.68 / 17.68 | 5: -52.10 / -42.10 | 8: -83.84 / -63.84 | 5: 59.42 / 39.42 |
| `H4_swing` | 5: -114.20 / -134.36 | 1: 69.90 / 79.90 | 4: 70.60 / 60.44 | 2: -114.90 / -114.90 |
| `V22_second` | 1: -142.80 / -142.80 | — | 1: -142.80 / -142.80 | — |
| `V23_pocket` | 6: 44.10 / 34.00 | — | 2: 54.40 / 34.30 | 4: -10.30 / -0.30 |
| `V24_retest` | 1: 69.90 / 49.68 | — | 1: 69.90 / 49.68 | — |
| `V24_wick` | 1: -56.90 / -56.90 | 1: -97.30 / -97.30 | 2: -154.20 / -154.20 | — |
| `V26_open` | 2: -20.50 / -20.50 | 3: -26.50 / -26.50 | 3: -29.90 / -29.90 | 2: -17.10 / -17.10 |
| `V27_H1_M2` | 6: -102.56 / -102.56 | 6: -96.12 / -96.12 | 10: -118.48 / -118.48 | 2: -80.20 / -80.20 |
| `V27_H1_M3` | 6: -167.54 / -167.54 | 5: -82.52 / -82.52 | 9: -130.86 / -130.86 | 2: -119.20 / -119.20 |
| `V27_H1_M4` | 8: -60.70 / -80.72 | 1: -13.60 / -13.60 | 8: -17.60 / -37.62 | 1: -56.70 / -56.70 |
| `V27_H1_M5` | 7: -93.24 / -93.24 | 3: 26.40 / 26.40 | 9: -96.18 / -96.18 | 1: 29.34 / 29.34 |
| `V27_M30_M2` | 19: -193.20 / -193.20 | 3: -101.90 / -101.90 | 18: -241.94 / -241.94 | 4: -53.16 / -53.16 |
| `V27_M30_M3` | 14: -204.92 / -194.92 | 1: 69.90 / 79.90 | 14: -164.60 / -144.60 | 1: 29.58 / 29.58 |
| `V27_M30_M4` | 7: -155.08 / -155.08 | 1: 29.74 / 29.74 | 8: -125.34 / -125.34 | — |
| `V27_M30_M5` | 3: -7.36 / -7.36 | — | 3: -7.36 / -7.36 | — |
| `V34_gap` | 1: 69.90 / 79.90 | — | 1: 69.90 / 79.90 | — |
| `HUNT_ATR` | 1: -44.40 / -44.40 | — | 1: -44.40 / -44.40 | — |
| `PIN` | 1: -36.10 / -36.10 | — | 1: -36.10 / -36.10 | — |
| `SNIPER` | — | 1: 69.90 / 79.90 | 1: 69.90 / 79.90 | — |
| `HUNT_equal` | 35: -411.12 / -431.48 | — | 20: -404.06 / -394.38 | 15: -7.06 / -37.10 |
| `HUNT_support` | 6: -120.28 / -110.28 | — | 4: -179.80 / -169.80 | 2: 59.52 / 59.52 |
| `HUNT_round` | 289: -3743.82 / -3614.98 | — | 216: -2838.56 / -2759.60 | 73: -905.26 / -855.38 |
| `HUNT_resistance` | — | 9: 181.66 / 211.66 | 7: 82.14 / 102.14 | 2: 99.52 / 109.52 |
| `V24_break` * | 1: -64.10 / -64.10 | — | 1: -64.10 / -64.10 | — |
| `channel_touch` * | 19: 33.70 / 12.46 | 17: -17.84 / 12.16 | 26: 99.14 / 97.90 | 10: -83.28 / -73.28 |
| `channel_wait` * | 3: -128.26 / -128.26 | 2: -149.50 / -149.50 | 3: -260.50 / -260.50 | 2: -17.26 / -17.26 |

## Same entries across all target settings

Hold entries fixed **within each row** by requiring full evidence on all
three TP1 distances and both group sizes. Each cell = two / three targets
in simulated USD. TP2 = 10, TP3 = 15. No replacement for rows without
common trades. Same-entries selection can itself favor shorter outcomes.
At 5/60 these counts can differ from the main table, which does not
require that TP1 = 4 and 6 were also observable.

| Rule | N | 4 · 60% | 4 · 70% | 5 · 60% | 5 · 70% | 6 · 60% | 6 · 70% |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `V01_stack` | 24 | -487.88 / -461.02 | -517.61 / -504.18 | -479.90 / -443.04 | -509.65 / -491.22 | -355.82 / -308.96 | -381.59 / -358.16 |
| `V01_return` | 19 | -439.42 / -439.42 | -441.39 / -441.39 | -317.30 / -297.30 | -332.30 / -322.30 | -376.74 / -356.74 | -390.73 / -380.73 |
| `V02_box` | 27 | -10.86 / -11.06 | -2.47 / -2.57 | -130.38 / -130.58 | -120.11 / -120.21 | -490.90 / -491.10 | -484.75 / -484.85 |
| `V05_retest` | 78 | -378.54 / -268.56 | -408.08 / -353.09 | -313.74 / -203.76 | -326.58 / -271.59 | -450.92 / -340.94 | -462.79 / -407.80 |
| `V08_gap` | 27 | -251.04 / -241.04 | -211.13 / -206.13 | -495.78 / -505.80 | -480.46 / -485.47 | -666.56 / -676.58 | -656.42 / -661.43 |
| `V10_block` | 4 | -156.40 / -146.40 | -162.40 / -157.40 | -150.40 / -140.40 | -155.40 / -150.40 | -144.40 / -134.40 | -148.40 / -143.40 |
| `V10_zone` | 1 | 23.90 / 23.90 | 27.90 / 27.90 | 29.90 / 29.90 | 34.90 / 34.90 | 35.90 / 35.90 | 41.90 / 41.90 |
| `V12_pin` | 49 | -1204.06 / -1241.16 | -1225.57 / -1244.12 | -1102.06 / -1139.16 | -1106.57 / -1125.12 | -1145.16 / -1172.26 | -1154.72 / -1168.27 |
| `V13_line` | 8 | 86.90 / 96.90 | 102.75 / 107.75 | 49.42 / 59.42 | 65.09 / 70.09 | -37.20 / -27.20 | -28.25 / -23.25 |
| `V18_inside` | 8 | 350.84 / 330.78 | 342.93 / 332.90 | 398.84 / 378.78 | 398.93 / 388.90 | 446.84 / 426.78 | 454.93 / 444.90 |
| `V21_swing` | 13 | 88.86 / 88.86 | 90.92 / 90.92 | -24.42 / -24.42 | -19.39 / -19.39 | 17.58 / 17.58 | 29.61 / 29.61 |
| `H4_swing` | 5 | 76.50 / 66.34 | 72.50 / 67.42 | -74.20 / -84.36 | -79.20 / -84.28 | -56.20 / -66.36 | -58.20 / -63.28 |
| `V22_second` | 1 | -142.80 / -142.80 | -142.80 / -142.80 | -142.80 / -142.80 | -142.80 / -142.80 | -142.80 / -142.80 | -142.80 / -142.80 |
| `V23_pocket` | 6 | 32.10 / 22.00 | 20.10 / 15.05 | 44.10 / 34.00 | 34.10 / 29.05 | 56.10 / 46.00 | 48.10 / 43.05 |
| `V24_retest` | 1 | 63.90 / 43.68 | 57.90 / 47.79 | 69.90 / 49.68 | 64.90 / 54.79 | 75.90 / 55.68 | 71.90 / 61.79 |
| `V24_wick` | 2 | -154.20 / -154.20 | -154.20 / -154.20 | -154.20 / -154.20 | -154.20 / -154.20 | -154.20 / -154.20 | -154.20 / -154.20 |
| `V26_open` | 5 | -47.00 / -47.00 | -47.00 / -47.00 | -47.00 / -47.00 | -47.00 / -47.00 | -47.00 / -47.00 | -47.00 / -47.00 |
| `V27_H1_M2` | 12 | -132.28 / -132.28 | -120.21 / -120.21 | -198.68 / -198.68 | -188.61 / -188.61 | -186.68 / -186.68 | -174.61 / -174.61 |
| `V27_H1_M3` | 11 | -262.06 / -262.06 | -253.87 / -253.87 | -250.06 / -250.06 | -239.87 / -239.87 | -307.52 / -307.52 | -301.49 / -301.49 |
| `V27_H1_M4` | 9 | -92.30 / -112.32 | -90.10 / -100.11 | -74.30 / -94.32 | -69.10 / -79.11 | -125.76 / -145.78 | -123.72 / -133.73 |
| `V27_H1_M5` | 9 | -45.78 / -45.78 | -25.46 / -25.46 | -96.74 / -96.74 | -76.43 / -76.43 | -144.06 / -144.06 | -125.87 / -125.87 |
| `V27_M30_M2` | 21 | -302.38 / -302.38 | -281.71 / -281.71 | -324.92 / -324.92 | -304.24 / -304.24 | -300.80 / -300.80 | -276.15 / -276.15 |
| `V27_M30_M3` | 13 | -258.78 / -248.78 | -252.31 / -247.31 | -234.78 / -224.78 | -224.31 / -219.31 | -210.78 / -200.78 | -196.31 / -191.31 |
| `V27_M30_M4` | 7 | -167.08 / -167.08 | -158.96 / -158.96 | -155.08 / -155.08 | -144.96 / -144.96 | -312.90 / -312.90 | -312.90 / -312.90 |
| `V27_M30_M5` | 3 | -19.36 / -19.36 | -11.17 / -11.17 | -7.36 / -7.36 | 2.83 / 2.83 | -97.06 / -97.06 | -90.97 / -90.97 |
| `V34_gap` | 1 | 23.90 / 23.90 | 27.90 / 27.90 | 69.90 / 79.90 | 64.90 / 69.90 | 75.90 / 85.90 | 71.90 / 76.90 |
| `HUNT_ATR` | 1 | -44.40 / -44.40 | -44.40 / -44.40 | -44.40 / -44.40 | -44.40 / -44.40 | -44.40 / -44.40 | -44.40 / -44.40 |
| `PIN` | 1 | -36.10 / -36.10 | -36.10 / -36.10 | -36.10 / -36.10 | -36.10 / -36.10 | -36.10 / -36.10 | -36.10 / -36.10 |
| `SNIPER` | 1 | 63.90 / 73.90 | 57.90 / 62.90 | 69.90 / 79.90 | 64.90 / 69.90 | 75.90 / 85.90 | 71.90 / 76.90 |
| `HUNT_equal` | 34 | -348.84 / -369.20 | -374.03 / -384.21 | -440.02 / -460.38 | -459.59 / -469.77 | -380.02 / -400.38 | -389.59 / -399.77 |
| `HUNT_support` | 6 | -138.28 / -128.28 | -136.21 / -131.21 | -120.28 / -110.28 | -115.21 / -110.21 | -102.28 / -92.28 | -94.21 / -89.21 |
| `HUNT_round` | 281 | -3932.16 / -3833.32 | -3902.52 / -3853.10 | -4061.38 / -3952.54 | -3996.56 / -3942.14 | -3524.86 / -3447.34 | -3457.77 / -3419.01 |
| `HUNT_resistance` | 7 | 145.86 / 165.86 | 146.02 / 156.02 | 175.86 / 195.86 | 181.02 / 191.02 | 286.14 / 326.14 | 276.23 / 296.23 |
| `V24_break` * | 1 | -64.10 / -64.10 | -64.10 / -64.10 | -64.10 / -64.10 | -64.10 / -64.10 | -64.10 / -64.10 | -64.10 / -64.10 |
| `channel_touch` * | 35 | -137.00 / -138.24 | -140.60 / -141.22 | -13.00 / -4.24 | -12.60 / -8.22 | -133.80 / -125.04 | -131.50 / -127.12 |
| `channel_wait` * | 5 | -283.76 / -283.76 | -279.62 / -279.62 | -277.76 / -277.76 | -272.62 / -272.62 | -271.76 / -271.76 | -265.62 / -265.62 |

## Reproducibility

[Commands](project_commands.md#p1-r2-source-audit) · [Code](project_file_map.md#p1-r2-source-audit).
Local ignored `data/research/xauusd/source_retest/gold-r2-01`:
`paths.jsonl` (cards, thresholds and leg paths), `manifest.json` and
`report.json` (SHA-256 `83601ffad54a149d650cf9ec01145e5da6282db1dcfab82dccd8373f5b8b2228`).
87,670 M1 bars, 40,117,559 quotes. All 908 previous records reproduced,
including no-fills and individual leg prices/times. 1,137 R2 records
including the extra three comparisons; 1,089 distinct timestamp/side keys.
Reported results here use the **chart SL**; the flat stop in the archive
is a separate control, not the source rule.

As a separate audit, directly replayed 0.07/0.03 and 0.07/0.02/0.01 on
the same raw quotes. All 6,822 paths agreed with the zero-commission
reweighting: 4,663 complete, 1,763 unresolved, 396 no fill. 2,250 protection
requests occurred at the TP1 execution timestamp. These are paths over
repeated settings, not unique trades. The check compared leg times, prices,
exit reasons and settled group totals. Routine `inspect` verifies archived
hashes and recomputes summaries; it does not rerun tick simulation.
352 P1 tests passed (26 new); pip check clean. No TEST, holdout, prospective
outcomes, fitting, account, orders, P2 or P3. See [next step](xauusd_research_plan.md#p1-r2-source-audit).
