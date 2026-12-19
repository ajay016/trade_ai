# P1 Phase 3.1–3.2 · event-driven trade groups

## Fixed design before historical replay

The owner has requested an offline simulator and labels, superseding the
proposed standalone range benchmark. This is a new question. O1 and O2
remain stopped as one-hour forecasts. Neither is promoted. No P2 imports,
trading, model fitting, settings, terminal, API or reserved outcomes.

- **3.1: simulate a group.** One hypothetical fill per leg. Two templates
  fixed for this accounting and coverage check: 0.06 / 0.04 lots to TP1/2
  or 0.06 / 0.02 / 0.02 to TP1/2/3. All start with a 5.00 stop; targets
  5.00 / 10.00 / 15.00 from entry, mirrored for SELL. These are examples,
  not optimized exits. 60% is the proportion of volume, not of eventual
  profit. Both versions replay the same underlying event, never two samples
  to combine as independent trades. No post-hoc winner selection.
- ICMarkets Standard development XAUUSD only. Use the existing pinned
  [tick source](p1_tick_outcome_component.md), not M1 high/low ordering.
  Require a valid reference strictly before the decision within five seconds,
  then the first validly ordered quote at or after 250 ms, within five
  seconds. Do not skip a bad quote. Assume simultaneous full market fills;
  LONG opens ask and exits bid, SHORT opens bid and exits ask. One 0.01
  adverse slip at entry and exit, commission zero per the Standard research
  assumption. No favorable target overshoot; adverse stops use the observed
  quote. Enforce the bound symbol snapshot's grid, volume, stop and freeze
  limits. Historical fills, broker acceptance and latency remain assumptions.
- Mirror P2's confirmed native TP1 closure path. No chat claim or touch
  without a simulated fill can move a stop. Request protection immediately
  after TP1; first eligible quote after 250 ms models acknowledgment. All
  original stops/targets remain effective until then. A still-open runner
  crossed back to/past its own fill closes at the executable quote on a
  fresh protection attempt. Otherwise move its SL to its entry. Respect
  stop/freeze constraints; failed changes never imply protection. P2-style
  fresh action window is ten seconds, not a position timeout. No external
  channel instructions, terminal restarts or broker RPC emulation.
- No holding deadline or time-based exit. Continue across contiguous chunks.
  A gap over five seconds, invalid/crossed quote, different prices sharing
  a millisecond, missing chunk or archive end stops observation, **not**
  the position. No assumed exit at a gap, midnight or last candle.
- **3.2: produce labels.** Use all S01–S04 confirmed decision times in the
  existing shapes-02 archive intersecting the 64 bound tick chunks. Tags
  define candidate sampling only, not predictive inputs or outcomes. Merge
  simultaneous same-side matches. No spacing or filtering by later success.
  Count each profile separately. Record TP1 versus initial stop, TP2 given
  TP1, TP3 given TP2 where applicable, and whole-group net only at settlement.
  Partial paths retain only known answers. No-fill is not a negative. Use
  actual label end times for chronological purging. Never use exit fields
  as entry features, count overlapping examples as a portfolio, infer
  win rates from the resolved subset or promote a model on this study.
- Existing history has been studied before. Test/holdout/prospective data
  stay sealed. Next decide whether there is adequate continuous coverage
  before any training. Keep ambiguous paths missing even if coverage is low.

## First replay and bounded coverage correction

Strict version `icmarkets-xauusd-groups-01`: 1,046 candidates, 996 filled.
Of the 168 known first events, 83 reached TP1 and 85 hit the original stop.
Only 127 two-leg and 122 three-leg outcomes settled. Of 828 unknown
first events, 75 stopped on gaps and 753 on invalid/unordered quotes.
Directly checked those 753 first interruptions at 750 distinct milliseconds
against the bound source. All were valid quotes with conflicting prices,
strictly inside the open levels. None could change a filled group's state
at that instant, irrespective of ordering. This does **not** settle them.

**One separate sensitivity run, fixed before replay**, `icmarkets-xauusd-groups-02`:
only after entry, and with no stop change pending, allow a tied timestamp
to advance the clock if each quote is valid and strictly inside **every**
active target and stop on the executable side. No trade event is inferred.
Keep all conflicting entries, protection attempts and potential touches
ambiguous. Never sort by price, invent a sequence or interpolate. Keep the
same five-second gap rule, candidates, prices, costs, profiles and deadlines.
Require all previously known answers and times to match. Preserve 01,
do not pool evidence, do not choose settings on profitability. The
original quote policy for all prior research is unchanged.
