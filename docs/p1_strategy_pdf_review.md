# P1 review of five owner-supplied chart playbooks

Reviewed: 11 December 2026 (Asia/Dhaka). Status: **research review, not a backtest**.

## Conclusion

These PDFs are useful specifications for chart-pattern hypotheses, not evidence
of profitable XAUUSD trading. They add concrete sequencing, confirmation,
invalidation and a few numerical filters to the earlier caption-only review.
All five carry the same creator attribution, @thetrademasala. They are not five
independent confirmations of an edge. Their diagrams are explicitly illustrative;
none supplies an auditable trade ledger, measured sample size, unseen-data result
or cost-adjusted performance record.

All **52 pages** were text-extracted and all pages rendered and visually reviewed
in contact sheets: BOX 10, HUNT 9, PIN 11, SNIPER 11, TRAP 11. The Romanized Hindi
rules were read directly. This does not imply that the related reel audio has now
been reviewed. Original PDFs were not modified or copied into Git.

## Source inventory

The filenames identify the supplied versions; their embedded dates were not used
as verified publication dates.

- [BOX source](../../../trading_strategy_pdfs/BOX---MidDay-2-20-Box-Rulebook-2026-06-12-04-36-16.pdf)
- [HUNT source](../../../trading_strategy_pdfs/HUNT---Stop-Loss-Hunting-Patterns-2026-05-12-07-08-23.pdf)
- [PIN source](../../../trading_strategy_pdfs/PIN---Liquidity-Pin-Bar-Playbook-2026-10-12-12-55-12.pdf)
- [SNIPER source](../../../trading_strategy_pdfs/SNIPER---Mother-Baby-Candle-Setup-2026-07-12-04-42-9.pdf)
- [TRAP source](../../../trading_strategy_pdfs/TRAP---Fake-Breakout-Re-Test-Playbook-2026-09-12-04-39-16.pdf)

## 1. TRAP: breakout acceptance, retest and rejection

**Source rules (pp. 4-8, 11):** use a repeatedly tested level, generally M15
context/M5 entry for the stock-index example. Wait for a strong candle close above
resistance, not an intrabar wick. Wait for a retest that holds above the level,
then a green, long-lower-wick trigger candle. Enter near that candle's close;
stop below the level/wick with a buffer. The PDF suggests at least 2R and a trail
toward 3R. Breakout volume should be at least about 1.5 times the previous 20-bar
mean (2 times preferred), decline on retest and recover on the trigger.
Closing back below the level cancels/fails the setup.

**Important correction:** despite the title, its main actionable example is a
LONG continuation after a successful breakout, not automatically a SHORT after a
failed breakout. A bearish mirror must be labelled an adaptation unless separately
specified; the title alone cannot supply it.

**Missing definitions:** strong body, long wick, tolerance for the same level,
maximum retest wait, volume decline/recovery thresholds, exact stop buffer and
trailing method. A completed-candle signal cannot assume an executable fill at
that candle's already observed close.

**Usefulness:** good contextual continuation hypothesis. Related P1 components
already exist, but the exact source conjunction is not established as tested.

## 2. SNIPER: mother/inside candle compression, then confirmed expansion

**Source rules (pp. 2-7, 9-10):** mother body at least roughly 60% of its range;
the next candle's entire high-low range lies strictly inside the mother's range.
Skip mothers more than twice the range of surrounding candles. Wait for a close
above mother high; the PDF explicitly permits the bearish version below mother
low. Align with the higher timeframe, with price versus EMA20 given as an example.
Its intraday template is M15 context and M5 setup. Baby volume is lower than
mother volume; breakout volume is at least roughly 1.5 times the prior 10-bar mean.
Long stop is below baby low, target 3R, and a later close inside the mother range
is an early failure exit rather than necessarily waiting for the hard stop.

**Missing definitions:** the surrounding-range lookback must use past bars only;
strong breakout, expiry, exact buffer and conflict handling remain unspecified.
The fixed 3R target does not imply every loss is -1R or every win is +3R because
early failure exits also exist.

**Usefulness:** first candidate to specify because geometry and both directions
are relatively explicit. An inside-bar flag alone is not this entire sequence.

## 3. HUNT: breach a known level, then reclaim it

**Source rules (pp. 2-6):** support sweep/reclaim, equal-low sweep, round-number
sweep, and an explicitly bearish resistance sweep. The support example waits
for the next green candle to close back above support, then enters, with stop
below the swept low and a target of at least 2R. The equal-low example allows a
close back above the lows; do not silently merge these different timing rules.
The resistance example requires an upper wick, close back below resistance and
subsequent confirmation below. Pages 7-8 discuss buffers and position sizing.

**Useful observation:** prior level -> breach -> return -> confirmation.
**Unverified story:** the candle does not reveal who acted, actual stop inventory
or deliberate manipulation. No reclaim means this particular reversal setup has
not qualified; it does not prove a genuine lasting breakdown either.

**Corrections:** a long position's stop commonly generates selling; a short's
stop generates buying. Not every stop is a sell order. A peculiar last digit on
a stop price does not make it safe. ATR is based on true range including the
previous close, not simply an average high-low candle range. The PDF's simple
quantity formula must not be copied into MT5 lot sizing without contract value,
account-currency conversion, lot increments and execution-risk handling.

**Usefulness:** retain the observable reversal pattern, not claims that we can
detect an operator's intention. Freeze equal-level tolerance and independent
touches; do not count every adjacent candle as another independent test.

## 4. PIN: a specific rejection-candle subtype

**Source rules (pp. 4-8, 11):** location at support/prior-day low/old swing low;
lower wick at least 3 times body; body in the top third with a small upper wick.
Prefer a green body. Require close above the swept level. Pin volume is about
1.5 times the previous 20-bar mean (2 times preferred). Next candle breaks pin
high for entry; if pin low breaks first, cancel. Stop below pin low, target at
least 2R with a suggested trail toward 3R. M15 levels/M5 setup is the intraday
example. This PDF chiefly specifies bullish examples, not a complete short rule.

**Timing trap:** page 7 also mentions above-average volume on the high-break
candle. Final candle volume is unavailable at an earlier intrabar entry. Either
use only completed pin-bar volume, wait for confirmation close, or use genuinely
timestamped intrabar evidence. These are different variants, not interchangeable
backtest assumptions. If one candle crosses both pin high and low, OHLC alone
cannot tell which happened first; disclose ambiguity or inspect finer data.

**Other missing definitions:** support strength, tiny/zero-body handling, maximum
upper wick, exact buffer, prior-day timezone and trailing method. Page 9's drawing
labels a low break EXIT; distinguish pre-entry cancellation from an entered
position being stopped out.

**Usefulness:** measurable subtype within the HUNT/rejection family, not independent
confirmation from a second unrelated strategy. Location should be tested against
the same candle shape away from a level.

## 5. BOX: a stock-session range, followed by breakout/retest

**Source rules (pp. 2-9):** form a range from 12:30 to 14:15, wait until after
14:20 for an M5 close outside with elevated volume, then a retest. Avoid entries
inside the range and overly wide boxes; a wick outside with close inside does
not qualify. The long retest example holds former box high and closes green.
Stop below that boundary with a buffer; close back inside cancels/fails it.
The table emphasizes an Indian equity trading day, including 09:15 opening and
15:30 closing, not a documented XAUUSD session.

**Ambiguity:** earlier text says retests are preferable; the checklist makes
waiting for one mandatory. A test must select and record an interpretation.
There is no fully specified target, expiry, width threshold or volume multiple.
Comparing a price range directly to a currency loss budget is dimensionally
incomplete without position size and contract value.

**Usefulness:** retain compression -> expansion -> retest. Defer the literal
14:20 rule for gold. A London/New York/session-range variant would be a new
adaptation requiring fixed timezone/DST rules, not evidence from this PDF.

## External research: what is supported, and what is not

Primary-source summaries/docs checked on the review date:

1. [Osler, New York Fed, Currency Orders and Exchange-Rate Dynamics (2001)](https://www.newyorkfed.org/research/staff_reports/sr125)
   examines orders at a foreign-exchange dealing bank and discusses round-number
   clustering and support/resistance behavior. This supports investigating levels,
   not the exact thresholds or gold profitability claimed by no PDF here.
2. [Osler, Stop-Loss Orders and Price Cascades (2002)](https://www.newyorkfed.org/research/staff_reports/sr150.html)
   finds currency stop orders can amplify moves. A level breach can continue;
   clustered stops do not imply an automatic reversal or deliberate manipulation.
3. [Lo, Mamaysky and Wang (2000), NBER research summary](https://www.nber.org/papers/w7613)
   reports incremental information from some algorithmically identified technical
   patterns in historical US stocks. It motivates explicit pattern definitions;
   it is not an XAUUSD validation or proof of these five setups. The summary was
   reviewed, not an independent reproduction of its calculations.
4. [MetaTrader 5 price-data documentation](https://www.metatrader5.com/en/terminal/help/trading_advanced/price_data)
   distinguishes tick counts from executed trade volume; real volume may be
   unavailable for OTC instruments. [MqlRates](https://www.mql5.com/en/docs/constants/structures/mqlrates)
   exposes separate tick_volume and real_volume fields. A broker tick-activity
   filter is therefore an adaptation, not proof of large institutional purchases.
5. [NSE market-timing reference](https://betanseapi.nseindia.com/static/market-data/market-timings)
   supplies the equity-session context. Its timing does not establish a gold
   afternoon edge. This review does not use exchange schedules to operate trades.

## Reuse audit: existing code is not an exact reproduction

- `decision_episodes/concept_features.py`, `ConceptState.push()` already computes
  inside/outside bars, engulfing, close location, tick-activity ratios and prior
  20-bar breach/reclaim measures on completed candles. It does not specify the
  full SNIPER sequence or PIN's complete location/3x-wick/next-candle ordering.
- `decision_episodes/setup_states.py`, `separated_touches()` and `cluster_levels()`
  supply causal level evidence; `SetupMachine.step()` tracks break/retest and
  reclaim states. Its rejection check uses wick >= body, not PIN's 3x condition;
  existing timing windows and trigger conditions differ from these PDFs.
- The earlier negative concept-feature screen remains a negative result. It does
  not automatically reject every conditional strategy built from similar parts.
  Conversely, different names and attractive diagrams are not reasons to ignore
  that evidence or endlessly retry slight variations.

## Recommended bounded follow-up (proposed, not implemented or substituted)

**Local PC:** preserve the current Phase 2/S2 experiment and sealed datasets.
If this review is taken forward, run one separate development-only screen:

1. Specify two complementary families: SNIPER compression/breakout and HUNT/PIN
   level rejection. Use independent LONG/SHORT logic; clearly label mirrored
   rules that are our adaptation. Resolve the ambiguities above before results.
2. For each, compare price-only rules with one fixed broker tick-activity filter:
   four configurations, no parameter search. Freeze eligibility, deduplication,
   calendar boundaries, horizons, sample sufficiency and comparison criteria.
3. First measure **prediction**, not account P&L: direction, future endpoint move,
   favorable/adverse range and uncertainty after confirmation. Use the existing
   15/60/240-minute framework with 60 minutes primary, subject to the source-data
   reservation audit. Compare with no-change/simple momentum and matched times
   of similar session and volatility; do not credit the move before confirmation.
4. Evaluate chronologically, keep overlapping future windows out of split
   boundaries, and report unique events/days, LONG/SHORT and regime results with
   uncertainty. Existing repeatedly inspected validation is development evidence,
   not a fresh final test. Reserve final test and prospective outcomes untouched.
5. Continue only if there is a repeatable incremental development signal across
   time blocks, not one good pooled percentage. An insufficient independent sample
   is inconclusive. Negative results end these fixed variants; no automatic tuning
   or full-dataset training. Only useful forecast evidence would justify a later
   separately tested execution layer with costs and broker constraints.

TRAP can be a later comparison if justified; BOX's session adaptation is lower
priority. This recommendation is based on definition clarity and complementarity,
not known profitability. Do not add all patterns as mandatory simultaneous filters.

**Live server:** no action. **Payment + email:** no action. P2's process, Telegram,
MT5 account/settings, credentials and runtime files are outside this review.

## Work performed and verification

- PDF reading/rendering and web research completed; relevant P1 functions inspected.
- No trading code, models, configuration, environment or dependencies changed.
- No training, backtest, reserved-outcome access, API order or broker connection.
- No new accuracy, win rate or P&L result. No run command is required from the owner.
- Documentation linked from handoff/plan/file map; existing changes preserved.
- Local PDF render helper and generated images are temporary review material
  outside `trade_ai`, not a new product service or project environment.

Rule owner for this task is this document only. Consumers: owner and research
chats. Runtime callers/screens/background jobs/data migrations: none. Verification
is source coverage, local-link checks and documentation diff checks, not ML tests.
