# P1 · Where to look, when to enter, when to pass

19 December 2026 · **[3.3b coverage audit complete: parked](p1_entry_coverage.md).**
3.3a implemented and replayed. Inconclusive.
One informative, fully observed comparison. Do not train on this sample.
[Results](#33a-results) · [Inspect locally](project_commands.md#p1-entry-timing)
· [Implementation](project_file_map.md#p1-entry-timing).

20 December · [S05 channel entry comparison measured](p1_s05_channels.md).
The H1 → M15 → M5 confirmation in the card below failed the consistency
check. This did not rerun 3.3a/b or test order execution.
[S05.2](p1_s05_structure.md) separately measured H1 zone quality and
alignment, swing shift then gap/block returns, sweeps, and decisive breaks
versus retests. V11's staircase and nearby liquidity cues are chart proxies.
No waiting rule qualified. Do not treat a candle break as a swing break.

## Current research direction

20 December · [Which entries are worth taking?](p1_entry_research.md)
compares the source cards below with outside evidence. The next proposed
checks are S05.3 unchanged versus matched trend, S06 baby vs mother close,
then S07a pre-London failed break vs confirmation. The last is a new
price-only location and timing comparison, **not** the full PIN, HUNT,
Wyckoff or BOX playbook. No new result. Earlier 3.3 designs below are
historical; do not restart them.

## Local PC · decision

A line on a chart tells us **where to watch**, not **when to enter**.
A sweep means a price went past an old extreme and came back; that alone
doesn't show which direction it will go next. Ask three separate questions:

1. **Location:** Which earlier high, low or zone was actually known? What
   happened there on the larger chart?
2. **Timing:** Did price return to the area created by the move? What, if
   anything, had to happen *after* the return before a decision was possible?
3. **Outcome:** At the first price we could have obtained **after** that
   decision, did TP1 or the original stop occur first, and what happened to
   the remainder? Also count the opportunities the rule passed up.

The first comparison is **return versus wait for confirmation on the same
order blocks**. Some sources disagree on this exact point. Holding context
and exits constant lets us see both bad entries avoided and good moves
missed. Waiting may cost too much distance or remove too many examples.
Neither approach is the presumed winner.

### What we already tested

- [S01–04](p1_strategy_shapes.md) were not all blind touches.
  `ShapeStream.push` builds multiple frames, but `Side._breakout` and
  `_touch` use M15 levels with broad M5 close rules. `_sweep` and
  `_return` use a rolling 12-bar M5 extreme, recovery, local break and
  gap/block revisit with a directional close. They do **not** require a
  completed D1 rejection followed by an H1 rejection, or the next break
  of a completed retest candle. Computing a frame isn't using it to decide.
- `trade_group_labels.candidates` starts from old **confirmed** signals.
  It cannot tell us how many early entries a waiting rule would have avoided
  or missed. Reusing only those 996 fills would select on what happened
  later. Keep the [3.1–3.2 simulator and old replay](p1_trade_groups.md);
  rebuild the **opportunity list** upstream. Of those fills 345 reached
  TP1 first, 361 stopped first and 290 were unknown. On the same 637
  settled groups the two splits averaged −$8.60 and −$8.58. Those are
  overlapping development cases, not a test of the revised entries.
- [O1b](p1_sweep_outcomes.md) did check one genuine D1/M15 sequence:
  485 usable days → 400 sweeps → 244 with a known swing → 27 breaks →
  17 qualifying gaps → 12 returns → 5 engulfing confirmations. **Counts
  only**. This is why we won't attach every filter to every setup.
  O1/O2 one-hour direction tests remain stopped. Do not revive them as
  entry tests or infer why a trade lost from their endpoint.

## What the sources actually distinguish

**R2 clarification.** Use the [source ledger](p1_source_audit.md#one-source-at-a-time)
for the corrected individual rules. The strategy cards below include
research combinations; they are not verbatim entry rules from one source.

[Source ledger: IDs, digests and exclusions](p1_playbook_screen.md#source-ledger).
Rechecked the 34 video files using sampled chart frames and targeted
Hindi audio, and the 12 PDF files (eight different books, 84 pages across
the distinct books). Times are approximate playback offsets;
pages are PDF pages. This is not a verbatim transcript, a guarantee that
every discretionary cue was captured, or evidence of a win rate.

| Source | What changes the decision |
| --- | --- |
| V27 00:17–01:16 vs V29 00:16–00:50, 01:04–01:25, 01:42–02:13 | V27: a finished daily raid and recovery, then an H1 rejection (M30 alternative), then a 2–5 minute block **return**. V29: do **not** enter just because price touches the block. Finish the retest candle, then watch its high/low break. Structure change, gap overlap and sweep are alternatives in V29, not three compulsory confirmations. Applying its timing to V27 is **our comparison**. |
| V01 00:05–00:50; V21 00:04–00:40 | Previous H1 candle reclaimed → corresponding M15 reclaim → M5 block in V01 (push vs return). V21 shows H1 sweep of an **earlier peak** → M5 rejection there; H4 → M15 is an alternative. Neither mandates D1 trend agreement. [Corrected replay and combinations](p1_sweep_retest.md). |
| V06 00:06–00:40 vs V34 00:13–00:46 | V06 waits for a **daily close** back inside, then looks the **next day** inside that wick on M15. V34 uses yesterday's high/low as a line **today** and requires an M15 raid, swing break, gap, return and engulf. Using today's eventual daily close in V34 would look ahead. |
| V24 02:46–03:26, 03:42–04:39, 05:11–06:10, 06:35–08:04 | H1 structure, M5 timing. Break + hold, reversal close or just inside, and shift + gap return are separate entries. A later break of the reversal candle is not the narrated choice. |
| V08 04:21–05:29; V10 02:15–04:30, 04:54–06:45 | Both on M5. V08 returns to a gap; V10 requires displacement and a rejection at the block or prior supply/demand. Do not add V24's H1 filter. |
| V05 00:19–00:45; V02 00:18–00:45; V22 00:08–00:35 | Prior M15 range with M5 rejection; prior-day box with M15 edge wick; or a weak first bounce followed by a second raid, recovery, local break and pullback. Three different starting points. |
| V12 01:14–01:38; V13 01:06–01:30; V15–18; V26 00:21–01:05 | A break **after** the pin, a retest **close** after breakout, and the break of a mother or baby range are different clocks. V26 explicitly uses M1 after a particular opening M5 range, not for every pattern. |

## Strategy cards

**Superseded for the grouped-exit replay:** [R1b source ledger and
results](p1_source_retest.md#findings). In particular, use H4 for V15–18,
H4 → H1 for V29 and M15 for V11/V22. The original proposals and the
V27/V29 hybrid remain comparison definitions, not exact video instructions.

Read LONG below; reverse high/low, candle direction and inequalities for
SHORT. A mirror not shown in the source is our hypothesis. Identify the
frame **per setup**. D1 = broker day, H1 = one hour, M15/M5/M1 = 15/5/1
minutes. An order block here means the last opposing candle before a push,
not actual order flow. A fair value gap (FVG) means non-overlap of the
first and third candle extremes, known only after the third closes.
“Beyond” and objectives below describe the source's chart logic to **record**;
they do not change the common simulator exits. Where a source is vague,
the listed mechanical choice is proposed, not reported fact.

| Family and evidence | Mark first → wait for | Decision / pass condition |
| --- | --- | --- |
| **S03 + S09 block**, V27/V29 | Completed D1 reclaim → later H1 reclaim → fresh M5 push and its last opposite candle. | First revisit versus a later break of that revisit's high. Cancel a pending idea through the far edge. Record stop beyond block and room to local then H1 high. **Only first experiment**, detailed below. |
| **S03 alternatives**, V01/V10/V21/V33 | H1 sweep → M15 repeats inside hourly context → M5 return to the block of the resulting push (V01); or H1 → M5 rejection of that same level (V21). | Return versus reaction are distinct rules; lost level cancels. Record unswept H1 extreme. Do not require V27's daily step or borrow an unrelated earlier block. |
| **S01 breakout/retest**, TRAP pp. 4–8, 11; V13/V24 | M15 resistance with 2–3 separated visits → strong M5 body close beyond it, activity ≥1.5× preceding 20, quieter pullback. | Wait for a **closed lower-wick rejection back above** the level. Close back below cancels; no entry on breakout alone. Log wick low and room for 2R (twice the stop distance). Define wick/quiet thresholds before testing. Do not turn a failed breakout automatically into a short. |
| **S02 shift and FVG**, V04/V08/V10/V24 | H1 reaction zone → M5 sweep and recovery → close through an already confirmed swing → same-push three-candle gap. | Wait for a later visit and rejection close (our measurable variant); no third-candle self-retest. Lost level or close through the gap cancels. Record far edge and next known opposing swing. |
| **S02 + S09 prior day**, V34 | Previous completed D1 low → today's M15 sweep → recent swing high broken → same-push FVG. | Only a return with completed engulfing candle, not the original raid. Gap failure cancels. Log gap stop/opposite liquidity. O1b count only, parked for scarcity. |
| **S09 prior wick**, V06 | Day two sweeps day one and closes inside. On day three mark the lower wick; locate M15 block, failed-and-flipped block (breaker) **or** gap within it. | Wait for reaction in that wick, not the daily open. Test one zone definition at a time. No reaction before session end or loss of wick low → pass (our rule). |
| **S04 repeated level**, HUNT Patterns pp. 3–8; V05/V24/V25 | Two departed M15 visits define support before visit three. For a reversal distinguish a wick below and reclaim from sustained acceptance below. V05 instead starts at one prior M15 range. | Wait for M5 reclaim, then renewed rejection on a later visit for V05. A close holding below invalidates the reversal. Record rejection extreme. No treating adjacent candles sitting on one level as separate visits. |
| **S04/S07 pin**, PIN pp. 4–8, 11; V12/V15/V17 | Prior-day low or established M15 support → M5 lower wick ≥3× body, close in upper third, activity ≥1.5× prior 20. | **Next** M5 bar must break the pin high; low first cancels, neither expires. Use quotes to order both hits. Not merely a green close. |
| **S04/S07 sweep wick**, HUNT ATR pp. 5–8, 10–11 | Known level → M5 sweep with whole body back inside, prominent wick (55–60% guidance), activity. | Watch next favorable extreme break, cancel adverse first. Log 0.25 ATR beyond wick as distinct from the generic support buffer. Do not quietly blend this definition with PIN. |
| **S07 engulf**, KING pp. 4–8, 11; CANDLE pp. 2–9; V16/V17 | M15 support after decline → M5 opposite body engulfed by ≥2× body, near-high close, ≥1.5× prior 20 activity. | Next high break before low. Doji/indecision means wait; no pin requirement on an engulf. Record low and source's staged objectives separately. |
| **S05 trend/channel**, V11/V24 and owner's sketch | Fit H1 boundaries through already confirmed rising or falling pivot pairs; M15 approaches projected edge. | [Tested: stop this variant](p1_s05_channels.md). M5 rejection then break of rejection extreme. Acceptance outside cancels the fade. Save line as it existed then, no redrawing through the third touch. |
| **S06 compression**, SNIPER pp. 2–7, 10; V18/V09 | M15 trend (20 EMA example) → M5 strong mother (body ≥60% of range) → quieter strictly inside baby. | Wait for M5 **close beyond mother** with ≥1.5× prior ten activity; opposite break cancels. Baby stop differs from V18's inside break/mother stop. V09 daily pennant is separate, not another confirmation. |
| **S08 retracement**, V20/V23 00:23–01:04 | Completed M15 swing break anchors the impulse; 0.618–0.65 retracement must overlap its gap. | Wait for reaction there, not a resting assumption at 0.618. Proposed M5 rejection close; cancel through gap. Log prior swing objective. No ratio search. |
| **S10 repeated raid**, V22/V31 | Known equal lows → weak first bounce → second sweep and reclaim → break of intervening high. Proposed M15 map, M5 sequence. | Wait for pullback holding the break; new loss of raid low cancels. Define “weak” before counting. Three drives ≠ three equal touches; V31 parked without a causal last-drive definition. |
| **Range variants**, V02/V03; BOX pp. 3–9; V26 | Yesterday's extremes and midpoint → M15 edge wick for V02. BOX uses 12:30–14:15 India range then post-14:20 break/retest. V26 uses 09:15–09:20 opening M5 → M1 gap return and engulf. | V02: close back inside at edge, not midpoint; log room to midpoint. V03 is context only. Park both equity-clock ideas until a separate XAUUSD session rationale exists. |

V07/V30 require information these candles don't provide. V14/V28 explain
terminology. V19's EMA/VWAP and V32's platform example are not independent
entry confirmations. Where books say volume, broker tick count is at most
a labeled activity proxy. No borrowed win rates. M1 builds the larger
candles; **using M1 to decide** would be a separate comparison against M5 at
the same pre-existing level. It is not a hidden extra veto or a way to
resolve ambiguous within-minute quote order.

## 3.3a · frozen comparison design

**One paired development replay.** Use the existing permitted ICMarkets
Standard XAUUSD M1 archive for counts and the same 64 development tick
chunks (6 April–2 July 2026) for event order and fills. No new collection,
MT5 session or P2 dependency. Freeze inputs, rule version and comparison
before evaluating. All numerical conventions below are P1 choices, not
claims that the presenters specified them.

1. **Map before entry.** Reuse `daily_sweep.daily_reference`, `verify_day`
   and broker session boundaries, not UTC midnight. A valid completed
   day pierced its predecessor's low and closed strictly inside that
   predecessor's range. Only the **next broker session** can use this LONG
   bias. Require both days verified, respect weekend and seasonal offsets;
   no guessing over an absent weekday. Only four native comparisons exist,
   not full historical validation. Mark unavailable context separately.
2. **Wait for H1.** In that session a fully observed H1 candle must take
   the preceding completed hour's low and close strictly back inside its
   range. Require consecutive hours within the session. Exclude double-sided
   raids at either level. Freeze both ranges
   and timestamps. A qualifying hour arms the next hour only. No reuse
   of M5 candles inside the hour just used for confirmation. This measures
   sequential reclaims, **not** a claim that both lows are the same price.
3. **Build a new parent opportunity before a return.** Within that next
   hour find the first bullish M5 close crossing above the preceding three
   completed M5 highs. Use only post-H1 bars for this push and its history.
   Freeze the high and low of the last down candle among up to five preceding
   post-H1 candles. Require that the push closed above that block. Discard
   the context if its H1 rejection extreme has already been breached. If none
   qualifies, record why. This is our reproducible definition of a push,
   not the old rolling M5 sweep as another compulsory condition. Save
   one ID per hour, side and block, including blocks never revisited.
   Also tally this same hourly M5 detector without context, with H1 only,
   and with D1 + H1, so we see **where counts disappear**. Only the last
   group enters the primary comparison; no fallback to a looser group.
   Counts alone cannot tell us whether daily context adds an edge.
4. **Fork the same block into two clocks.** First return only, after block
   formation, within the next six M5 bars and before session end. Chart
   triggers use the same price basis as the bars (verify bid alignment).
   No waiting past the deadline, moving the block or picking the best return.
   - **A · return:** first ordered quote entering the block from above.
     Decide then; no knowledge of the unfinished retest candle.
   - **B · wait:** let the first M5 candle containing that return finish.
     Freeze its high. Decide only on a subsequent quote strictly above
     that high in the next M5 candle. For SHORT this is a break below
     the finished retest low. One-bar trigger validity is our convention.
     If the adverse edge broke first, cancel. Never buy at the earlier
     touch price after learning the candle high.
   - While still waiting for a trigger, a move through the far edge, loss of the H1
     rejection extreme or end of the session cancels the pending idea.
     If price jumps through without an observed touch, don't invent one.
     A touch on bar six may still use the next trigger bar within session.
     An expiry before entry is not a time limit on an open group.
     After entry only the simulator owns the position; cancelling B can
     never cancel A retrospectively. Unordered quotes, a missing interval
     or insufficient history are **unknown**, not a verified no-trade.
5. **Keep execution identical.** Pass each decision separately into the
   [existing 02 replay rules](p1_trade_groups.md#fixed-design-before-historical-replay):
   first eligible quote after the 250 ms delay, five-second safety limit,
   ask entry for BUY, bid for SELL, spread, adverse slip, symbol constraints
   and Standard commission assumption unchanged. No fill at a drawn line.
   Use only the two-leg control: 0.06 lot at +5, 0.04 at +10, original
   stop −5 in favorable-direction price units from each fill. Request
   entry protection on the remainder only after simulated TP1 execution.
   **No time exit.** Log distance to block invalidation and available
   space to the nearest previously confirmed opposing swing and hourly
   boundary. Flag a fixed stop inside the block or target beyond that
   boundary; do not drop such fills retroactively or optimize exits.
   This isolates timing; it does **not** replicate the source's whole trade.
6. **Deliver both the explanation and the numbers.** Separate immutable
   P1 outputs with source hashes, event times (known, armed, touched,
   triggered, filled, resolved), reason codes, annotated charts cut at
   decision/expiry, and a simple report. Count both directions at every
   step. Show the first chronological examples of both triggered, A only,
   no return and invalidation, where present. Include a table of trades
   avoided **and** missed, entry delay, price difference, TP1 vs stop,
   runner results, net and unresolved pairs by week and side.

**Illustration, not a trade recommendation.** Yesterday took the previous
high and closed back inside. A later H1 high is also rejected. A subsequent
M5 downward break leaves a block at 3302–3303. Price rises back to 3302:
A may trigger. That M5 candle finishes with low 3300.80. B is still waiting.
If the next candle trades below 3300.80 first, B triggers then, at its own
later executable price. If it rises through 3303 first, B skips even if the
price later falls. A's result still counts. The larger charts identify a
place to watch; **neither provides a fill**.

### Verification and stop decision

- Test mirrored BUY/SELL, weekend and clock changes, missing days, double
  raids, no unfinished frames, no pre-H1 block or same-bar retest, favorable
  versus adverse first, timeout before entry, gap/ambiguous timestamps,
  latency and TP1 protection. Replaying only the prefix up to a decision
  must reproduce it. Reconcile stage totals and manually check chart/quote
  ordering. Stop on discrepancies before interpreting any returns.
- Compare on **all common parent opportunities**, not only both-filled
  trades. A fully observed skip contributes zero simulated cash; a missing
  quote, ambiguous fill or unresolved group does not. Report no-fills
  separately. Main diagnostic: mean paired **B minus A** net on fully
  observed opportunities, with paired coverage and the both-filled subset
  shown separately. A skipped loss helps B; a missed win hurts it. Group
  overlaps in time, don't add the two policies as separate evidence.
- **3.3b eligibility** retains the old missingness audit separately. For the
  new comparison, fix the split before replay: 6 April–7 June vs 8 June–2
  July 2026 UTC (last four calendar weeks, last week partial). Both periods
  are previously studied development data, **not** an untouched test.
  Group overlapping paths from block creation until the later arm ends, purge
  any boundary-crossing group and any label not known by the split. As
  minimum screening conventions require ≥30 non-overlapping informative
  pairs (at least one fill; count only the earliest parent per overlap
  group for this check) in **each** period, ≥80% known paired outcomes
  among touched blocks in each, both directions represented and both
  first-event classes per arm. Report failure by side/week and how large
  missing outcomes would have to be to reverse the observed result.
  These are feasibility floors, not statistical proof.
- If sparse or selective, **stop this comparison as inconclusive**. Report
  whether scarcity starts in the candle sequence or quote coverage. More
  ticks cannot create absent setups. Seek additional permitted dates only
  where useful; do not loosen the pattern, reopen reserved data or launch
  a parameter search. If adequate, only advance waiting if its paired
  difference is positive in both periods, remains positive removing any
  single week and isn't explained by unresolved cases. Otherwise report
  no supported improvement. Neither branch gains trading approval.

## 3.3a results

**Question:** on the same pre-return blocks, did waiting for a break of
the finished retest candle help? **We cannot tell.** This is a data
capacity failure, not a rejection or validation of the video strategies.
No threshold, instrument, period, exit or model was selected from returns.

Local code `e62ce38`. Canonical artifact:
`data/research/xauusd/entry_timing/icmarkets-xauusd-block-timing-02`.
The original 01 chart mistakenly extended to the end of evidence instead
of the trigger; do not use it. A full 02 replay corrected the plots,
with byte-identical `blocks.json`, `pairs.json` and `report.json` in both
runs. No timestamps or cash outcomes were revised. Use the 02 inspection
command; no rebuild needed.

### What survived

999,527 M1 candles. 489 days matched the daily reference, 198 lacked a
reference, 43 were incomplete. Of 730 observed weekdays, 271 lacked the
two required verified predecessors, 271 had no daily signal, 50 swept
both extremes and 59 LONG / 79 SHORT established a daily bias. No
inference of actual arrival time or unrestricted native daily validation.

| Stage | Full M1 LONG / SHORT | Inside bound tick dates LONG / SHORT |
| --- | ---: | ---: |
| M5 block before context | 10,595 / 10,309 | 865 / 933 |
| H1 reclaim with valid block | 1,169 / 1,056 | 98 / 102 |
| D1 and H1 aligned with valid block | 88 / 112 | 13 / 11 |

The two totals of **200** mean different things: one is all dates after
both filters; the other is H1-only on tick dates. Only 24 of the former
had tick coverage. The other 176 are not fabricated trades. The counts
above use creation times for pushes and hour starts for no-push reasons.
No P&L on looser alternatives. All 64 tick source files (40,117,559
declared quotes) hash-checked. Decoded the 12 needed daily chunks, not
all 40 million quotes. Bid OHLC matched all 24 formation sequences.

| Observation | A: enter on return | B: wait for break |
| --- | ---: | ---: |
| Known triggers / fills | 4 / 4 | 1 / 1 |
| Verified no-return skips | 2 | 2 |
| Unknown before trigger | 18 | 21 |
| Unresolved after fill | 2 | 0 |
| Known TP1 first / original stop first | 1 / 1 | 0 / 1 |
| Known complete group results | +$29.42, −$50.20 | −$50.90 |

Do **not** compare the unequal settled totals. On 21 of 24 blocks at
least one side of the comparison was unknown. Independent checks of the
quote prefixes found 17 conflicting timestamps during the wait, three
gaps above five seconds and one ambiguous starting reference. All 11
SHORT cases were either no-return (two) or unknown (nine). No confirmed
missed winner or avoided loss does not mean neither happened.

The three complete comparisons include two verified zero/zero skips on
8 April. The only common fill was LONG on 10 April. B minus A was −$0.70
there (−$0.23 averaged over all three including the skips). The other
profitable A trade had a B interruption at 17:26:05.698 UTC: bids 4766.58
and 4766.60 at one timestamp. Do **not** label it a win missed by B.
Before an entry trigger, conflicting quotes stop observation. After a
decision, the existing 02 engine permits only proven inert ties.

### Checked example · 10 April 2026 UTC

Yesterday's low 4698.66 pierced 4700.07 and closed back inside at
4765.52. H1 pierced 4757.01 and closed back inside at 4763.10. The
01:35 M5 close established a 4758.79–4764.46 block. Times below were
cross-checked against bids and asks, not read off a completed chart.

| Event | A | B |
| --- | --- | --- |
| Trigger | 01:50:08.138, bid 4764.40 | 01:55:28.691, bid 4766.62 above the finished candle high 4766.54 |
| Modeled fill | 01:50:08.542 at 4764.21 | 01:55:29.290 at 4766.73 |
| Stop first | 02:04:16.695, −$50.20 | 02:00:54.425, −$50.90 |

Confirmation delayed the fill by 320.748 seconds and cost 2.52 price
units at entry in this example. Both fixed stops (4759.21 and 4761.73)
were **inside** the block. This test isolated timing; it did not use a
stop beyond the block as in the source. No inference that changing stops
would improve performance. The other complete A trade took partial profit,
then exited its protected runner around entry. No 60-minute exit.

### Decision

23 vs 1 blocks before the time split vs after it; only 1 vs 0 complete
comparisons involving a fill. Even perfect quotes cannot meet the
predeclared 30 per period on these dates. **Stop the performance
comparison.** The [3.3b audit](p1_entry_coverage.md) is now complete. Its
original brief follows: a bounded coverage audit, not training or
strategy tuning. Audit gaps, overlap, expiry and unambiguous vs genuinely
order-sensitive ties without rewriting 02. Report which of the 176 older
blocks might justify seeking permitted historical ticks, what dates are
missing, and the separate old-label coverage audit. No automatic source
expansion. If still insufficient, park this comparison; no inference on
untested setups and no opening reserved outcomes.

## What follows, conditionally

- **Done:** 1.1–1.3, 2.1, 2.2 tooling, O1/O1b/O2 and 3.1–3.3b. Independent
  2.2 reviews and 2.3 recognition remain paused. The 3.3b diagnostic
  found seven informative comparisons, all LONG. No classifier was fitted.
  [4.1 S01 retest comparison](p1_s01.md) now complete. The strict TRAP
  card is count-only; four broad combinations used identical archived
  decisions and two-leg exits. None qualified. [4.2 completed](p1_s01_evidence.md):
  D still inconclusive. No more S01 tuning; no independent history in scope.
- **3.3c only with adequate examples:** freeze one small TP1-first model
  versus earlier side frequencies on later development blocks, using
  information available at the decision only. No promotion without better
  probability quality and support in both directions. A useful TP1 score
  is not proof of positive whole-group returns.
- **Further Phase 4:** only after a supported result, compare a single justified addition
  at a time. For an M1 challenger keep the D1/H1 map, M5 block and first
  touch identical, then use the closed M1 retest candle and its next
  candle's break **instead of** the M5 trigger. Compare delay, missed
  moves and net without picking the faster clock in hindsight. Retain
  independent LONG and SHORT reasoning and explicit skip. The cards are a backlog, not
  permission to try combinations until one wins. **5:** new independent
  validation protocol before any final evaluation. **6:** read-only shadow
  first; demo requires separate authorization. No model may send orders.

## Live server

No changes. Do not interrupt Telegram, change accounts or touch P2 execution,
settings, runtime data, collectors or reserved outcomes. No deployment.

## Payment + email

Unaffected. Nothing to configure, purchase or send.
