# P1 strategy-first research · Batch 1

19 December 2026 · Local PC, XAUUSD only. **Phases 1 and 2.1 complete.
[Phase 2.2 scoring implemented; two independent reviews needed](p1_blind_review.md).** No model fit, new
market forecast, trade decision, broker action or performance claim.

## What changed

Previously we asked whether a few precisely coded rules predicted a move.
[That screen](p1_playbook_screen.md) did not qualify any of them. Its results
stand. The revised question is first whether we can recognize **variations**
of a setup in a chart without requiring an exact picture. The archive keeps
every complete five-minute checkpoint, not just those matching a rule.
Later, trading usefulness must be tested separately from recognition.

For example, a level around 1824.20 was breached on 3 October 2023. Price
recovered, pushed through a local high, left a gap between 1826.00 and
1826.68, then dipped to 1826.47. By 13:55 UTC it had closed back above the
zone at 1829.23. This is an S02 LONG example, **not** a prediction that the
next candle will rise. See row two, left, in the [local chart sheet](project_commands.md#p1-strategy-shapes).
The sheet ends at each decision and is deliberately annotated, not blind.

## Phase 1.1 · definitions

The [source ledger](p1_playbook_screen.md) covers 33 videos and eight unique
PDFs. The following are measurable adaptations, not exact copies or new
independent evidence. See also the [initial PDF notes](p1_strategy_pdf_review.md).
The distinction between acceleration and reversal at a level has precedent
in [Osler's FX work](https://www.newyorkfed.org/research/staff_reports/sr125);
it does not establish an edge in gold. [MT5 tick activity](https://www.mql5.com/en/docs/constants/structures/mqlrates)
is not real traded volume or proof of anybody's position.

LONG definitions below; flip prices for SHORT. Distances use V, the last
20 true ranges averaged and floored at one tick. Use the value **before**
the trigger bar for its directional measurements and freeze at event start.
These deadlines are review conventions, not optimized parameters.

- **S01 breakout and retest** (TRAP, V13/V24). Close across a known M15
  high level from below. Within the next six M5 bars, revisit within 0.25 V
  or deeper and close bullish above the level at or after that visit.
  Closing below fails. Single-visit levels are controls; count repeated ones
  separately. Record activity and wick shape without using either as a veto.
- **S02 sweep, shift, gap return** (V04/V08/V10/V33). Breach the prior
  12 M5 lows, recover above the old low by three bars later, then within
  five bars make a fresh bullish closing cross of the highest high of the
  three bars before the breach. A gap exists only after the next close,
  when that candle's low is above the high immediately before the shift.
- **S03 sweep, shift, block return** (V10/V29/V33). Same sequence through
  the shift, but freeze the whole range of the last bearish candle of the
  previous five. This is a chart proxy, not observed institutional orders.
  For S02/S03 the zone must be revisited on a **later** candle, with a
  bullish close above it at or after that touch within six candles of zone
  creation. A close through the far side or loss of the reclaimed level
  fails. One sweep can produce both descriptions. No new same-side sweep
  while either track is pending.
- **S04 repeated support/resistance rejection** (HUNT, PIN, V24 and the
  owner's third-touch example). Require at least two separated M15 visits
  and departure. The new M5 low must be within 0.5 V of the level and the
  high reach at least the lower edge of the 0.25 V band. A bullish close
  above the level on that bar or the next two confirms; a close more than
  0.5 V below fails. Suppress lingering touches. Exactly two earlier visits
  are counted separately from later returns.

M15 levels: use the nearest cluster to the prior M5 close, as known at
the M5 open. A pivot needs two subsequent closed candles. Use up to 20
pivots of each type within 60 M15 bars; cluster within 0.25 V of a center
using the confirmation scale. Count separate visits only after at least
three bars and an intervening close away by at least 0.75 V.

## Phases 1.2–1.3 · archive and local results

Build ID `icmarkets-xauusd-batch1-shapes-02`, version `strategy_first_batch1_v2`.
The exploratory -01 build is superseded, not an extra sample. V2 requires
a fresh shift crossing and stores event-dependent measurements separately.
[Commands](project_commands.md#p1-strategy-shapes) · [functions](project_file_map.md#p1-strategy-shapes).

Pinned ICMarkets Standard demo M1 development archive from the previous
decision-episode protocol, 999,527 minutes; first complete M5 close
2023-09-05 19:15 UTC, last 2026-07-03 00:00 UTC (M1 starts strictly before
cutoff). These are historical closes, not measured receipt times. No reserved
outcome files. Same previously studied history, **not** fresh final evidence.

| Review rule | LONG matches | SHORT matches | Detail |
|---|---:|---:|---|
| S01 | 3,474 | 3,049 | 723 + 674 with two or more earlier visits |
| S02 | 505 | 504 | 172 same-side, same-time matches shared with S03 |
| S03 | 691 | 718 | Can also share a sweep with S02 at different times |
| S04 | 1,467 | 1,488 | 1,243 + 1,229 with exactly two earlier visits |

199,353 checkpoints, including 33,974 with all eight tracks absent.
11,896 matches at 11,482 distinct times; 399 times have multiple matches.
No independence assumption. CONFIRMED means the rule completed; FAILED means
it broke a pattern condition, not that a trade lost. FORMING, RETEST and
EXPIRED preserve near misses. UNKNOWN is insufficient context, not a negative.
A gap or archive end can interrupt a sequence; never count it as a failure.

- `features.npz`: only `common` (18 × M1/M5/M15/M30/H1) and
  `directional` (11 × LONG/SHORT) are candidate inputs. Body, wicks, movement,
  tick activity, swing age/spacing/slope, distances, visit counts, breach and
  recovery margins, gap clearance including overlaps, opposite candle proximity.
  Times, OHLC, frame ends and role masks are for review/splitting, not features.
- `review_only.npz`: stage tags, origin/level/zone timing and 25 event fields
  per side including recovery speed, retest depth, zone age, width and fill.
  Do not train on these, even through missing-value indicators; their presence
  can give away the rule. Neither tags nor a later move are independent labels.
- `manifest.json` and `report.json`: fingerprints, contract, flags, counts and
  coverage. Twenty existing chronological development folds, 24 hours excluded
  at role start and four at end. Both sides share the same timestamp role.
  Never pool repeated folds as independent observations or randomly split
  adjacent windows.
- A missing minute resets all context. No invented H4/D1 calendar. 8,631
  checkpoints lack even the last H1 candle. Only 16,262 have a full H1
  volatility window; just **3,510** have all 112 measurements present.
  Do not discard every incomplete row. Check coverage by session, compare
  a shorter-frame baseline, and allow explicit unavailable context. These
  counts do not establish that enough independent positive examples exist.

## What's left · decision gates

- **Phase 2.1–2.2**: freeze a plain-language recognition rubric and
  select blinded historical windows including ordinary, ambiguous, partial,
  overlapping and counterexamples in both directions. Include enough M15
  history for earlier visits. Hide rule marks and subsequent candles. Keep
  neighboring examples together, exclude the 12 illustrated examples from
  independent evaluation, and separate later validation. Measure label
  agreement, sample balance and usable coverage before fitting. If reliable
  independent labels cannot be obtained, stop supervised recognition; do
  not substitute rule imitation or count uncertain examples as failures.
- **2.3 conditional ML**: compare simple shape scores with a compact
  gradient-boosted recognizer on later independently labeled development
  windows. Report per-family precision, recall, counts, misses and uncertainty.
  No improvement over the simpler comparison means no ML promotion.
- **3**: separately simulate executable entries, a fixed protective stop,
  TP1 (+4 or +5 gold price units, close 60% or 70%) and a predeclared TP2
  for the remainder. No dynamic exit. Include bid/ask, latency, slippage,
  costs, broker constraints and ambiguous paths; not M5 touches as fills.
- **4**: if justified, compare individual components with a few prespecified
  combinations and LONG/SHORT/skip selection. Stop if no robust net benefit.
- **5–6**: independent validation under a new frozen protocol only for a
  qualifying candidate, then read-only shadow observation; demo execution
  requires separate approval. No existing sealed data authorized here.
- Later batches only after this end-to-end check: S05–07 trends/channels,
  compression and location plus candle rejection; S08–10 swing retracement
  with gap, top-down liquidity and repeated raids. Previous forecast work
  and the standalone TRAP outcome screen are parked, not erased.

Live server, payments/email, P2 and the Windows collector: no changes or
acceptance required for this offline phase.
