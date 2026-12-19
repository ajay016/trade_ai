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

## Reading the results

[Commands](project_commands.md#p1-trade-group-labels) ·
[Functions and tests](project_file_map.md#p1-trade-group-labels).
Each line in `paths.jsonl` matches the same line in `labels.jsonl`. Prices
are integer hundredths of a gold price unit, money in USD cents for this
contract example, lot quantities in hundredths, timestamps in Unix ms UTC.
Join by decision, side and profile. Only the entry-time information may be
used to predict the outcome. The path itself is future evidence, not input.

| Answer | What it means | When it is missing |
| --- | --- | --- |
| `tp1_first` | Did the first leg hit its target before its original stop? | No fill or the race is incomplete |
| `tp2_given_tp1` | After TP1, did the second leg reach TP2 rather than stop or close? | TP1 not reached or second leg still unknown |
| `tp3_given_tp2` | After TP2, did the third leg reach TP3? | No third leg, TP2 not reached or exit unknown |
| `group_net_cents`, `profitable` | Sum of simulated net fills, and whether strictly positive | Any leg unclosed, or no entry |

Each known answer has its own `end_ms`. TP1 can be known even if a later
gap prevents a full net label. Conditional tasks are not unconditional
chances of reaching a distant target. Do not train using later targets,
realized money, elapsed time to exit or future completeness as inputs.
No-fill is separate from a losing trade. Partial realized P&L is not final.

### One simulated SELL checked directly against source quotes

6 April 2026, UTC. All legs start at the same modeled fill; actual broker
orders could fill differently. This example illustrates mechanics only.

| Time | Event | Group effect |
| --- | --- | --- |
| 14:05:00.292 | Bid 4670.64, simulated entry 4670.63 | Original stop 4675.63, targets 4665.63 / 4660.63 / 4655.63 |
| 14:10:18.423 | Ask 4665.60 crosses TP1. Fill capped at target then slipped to 4665.64 | 0.06 lot closed, +$29.94; request protection |
| 14:10:18.831 | First eligible quote, ask 4665.84 | Both remaining stops move to 4670.63 |
| 14:14:18.941 | Ask 4670.68 reaches entry stop; slipped fill 4670.69 | Two 0.02 legs lose $0.12 each. Group +$29.70 |

Thus TP1 true, TP2 false, TP3 not applicable, group profitable. A later
reversal cannot change this result. Stop at entry is **not** a guaranteed
flat fill. A jump before the change takes effect can even make the whole
group negative despite TP1, as a separate synthetic test demonstrates.

P2 reference, read only: `p2/demo/management_execution.py` functions
`protect_runner` and `protect_remaining_position`, plus
`p2/demo/entry_stop_recovery.py` function `crossed`. Only native simulated
TP1 is modeled, not authorized early chat-driven closes, broker polling,
channel priority, server restarts or trade execution. The ten seconds is
an assumed limit on fresh protection attempts; if a change cannot be made,
the original stop remains. The 250 ms values are not measured latencies.

Provenance note: in 01 the manifest keyed code by basename; the label
module and CLI have the same name, so only the label module's hash survived
for that pair. CLI at `dc242f5`; the run's local CLI SHA-256 was
`37d0c08eab643fa2762f677cb67be2042185d47f4331e1dad0a956efe9b5d722`.
02 records both modules by parent/name. Original files remain immutable.

## Verified 02 replay · 19 December 2026

Both versions ran locally. 64 ICMarkets Standard XAUUSD development chunks,
6 April–2 July 2026, 40,117,559 quotes. 1,046 unique time/side candidates,
not 2,092 independent trades. Per profile, 50 no-fills (43 invalid/unordered,
6 missing fresh references, 1 late), 996 modeled entries. The same initial
fills and every known 01 answer and time survived. All 2,092 alternative
rows per study were independently checked against their paths and money.

| First event | BUY | SELL | Combined |
| --- | ---: | ---: | ---: |
| TP1 before original stop | 149 | 196 | 345 |
| Original stop first | 163 | 198 | 361 |
| Unknown | 121 | 169 | 290 |

Known first events increased from 168 to 706 (70.9% of entries). Of the
290 unknown, 273 hit a quote gap and 17 an invalid or ambiguous timestamp.
345 protection requests; 333 groups recorded an applied change. In 12 the
data became ambiguous before protection could be verified. No crossed-entry
fallback was observed historically; that branch passed synthetic tests only.
Among 345 TP1 hits, 157 then stopped at entry, 138 hit TP2 and 50 have no
known TP2 answer. Of those 138, 80 hit TP3, 39 stopped at entry and 19
have no known TP3 answer. Those 19 settle for two legs only.

| Profile | Settled | Unresolved after entry | Positive / negative among settled | Mean simulated USD per settled group |
| --- | ---: | ---: | ---: | ---: |
| Two targets | 656 | 340 | 295 / 361 | -6.33 |
| Three targets | 637 | 359 | 276 / 361 | -8.58 |

Use the **same 637 cases** to compare: two targets -$8.60 vs three -$8.58
on average, effectively tied. Do not pick a winner from unequal coverage.
The 361 original stops averaged -$51.08; positive outcomes on these same
cases averaged about $47 for either split. The observed sample lost money.
These are conditional summaries of overlapping simulated groups, not a
portfolio, an unbiased expected return, a forecast score or a final test.
Unseen outcomes could change the conclusion. No training or promotion.

Four two-leg and eleven three-leg groups settled after more than an hour
(maximum 68m38s and 107m21s respectively). The replay never used a
60-minute exit. A two-hour synthetic case also passed. Test coverage:
27 new plus 80 related tests; pip check clean. Fixed the pre-existing
backfill import cycle exposed by the batch CLI test. Not a full repo run.

## Decision and next step

**[3.3a replay complete](p1_entry_timing.md#33a-results)**: two entry
clocks on new pre-return opportunities, unchanged two-leg engine. Only
one common settled trade. Inconclusive. Do not merge these results with
the labels above. [3.3b complete](p1_entry_coverage.md): 647 old known
TP1 outcomes after grouping, with poorer coverage at lower activity.
No training; the new block comparison is separately parked.

**Original 3.3 eligibility check, not target tuning.** Use one TP1
answer per time/side (not two); compare known vs missing coverage by week,
side, family and entry-time conditions on this development sample. Estimate
how many distinct observations survive after grouping overlapping trades,
keeping related rows together and excluding any training answer not known
before the next block. The 706 known first events span only 13 calendar
weeks. If a later block lacks both outcomes, or coverage is too selective
to support a representative comparison, stop and seek additional permitted
tick history. Do not impute gaps or silently stretch the five-second rule.
Otherwise freeze one small TP1-before-stop comparison against earlier
frequencies on later development data. Separate conditional targets need
their own sample justification. No final test, execution or P2 integration.
