# P1 Batch 1 · Can two readers recognize the same setups?

19 December 2026 · **Phase 2.1 complete. Phase 2.2 software tested; real
agreement pending (0/2 reviews).** The machine has not learned a pattern or
predicted the next candle. This is an offline development pilot.

[Open the operator guide](project_commands.md#p1-blind-chart-review) ·
[File map](project_file_map.md#p1-blind-chart-review) ·
[Phase 1 and remaining plan](p1_strategy_shapes.md).

## 19 December · Single AI design review, not a formal submission

The owner asked Codex to inspect the charts instead of assigning manual
homework. I visually reviewed all 216 cases from packet A in packet order,
using both panes and enlarging selected cases. I checked relative OHLC for
several close calls. I had prior knowledge of the detector and sample design.
I recorded judgments before comparing with the per-case private sampling key.
The following is a qualitative audit by the system designer, **not** an
independent human review, training set, or performance score. No B response,
attestation or submission was created. Do not show these notes to reviewers.

| Family | LONG | SHORT | Unclear | No completed pattern |
|---|---:|---:|---:|---:|
| S01 | 7 | 3 | 38 | 168 |
| S02 | 5 | 0 | 16 | 195 |
| S03 | 2 | 0 | 19 | 195 |
| S04 | 5 | 3 | 45 | 163 |

25 charts had a directional interpretation, 86 had no clear setup but at
least one uncertain family, and 105 had no completed setup in all four.
The lack of clear downward S02/S03 calls despite deliberately balanced
selection is a warning about this reviewer's coverage, not a directional
claim about gold. On the 144 deliberately selected single-family charts,
the tagged family and direction matched my reading 12 times, were unclear
35 times and appeared incomplete/absent 97 times. Neither side is ground
truth. Do not turn these counts into accuracy, a win rate, or a reason to
tune the rules until they match. The last-candle timing matters: a reversal
can be visible without a **new** completed entry pattern.

Examples in A: #32 suggested an upward gap retest but contains no previous
daily candle; #139 suggested a repeated low rejection; #207 showed a rising
chart, not a new entry. Notes in ignored local
`data/research/xauusd/strategy_notes/blind-A-qualitative-20261219.json`
are keyed to the A file hash and display order, not a returns file.
The formal recognition track stays paused. [A separate price-outcome experiment](p1_strategy_shapes.md#outcome-track)
can proceed without these judgments. The original procedure below is unchanged.

## The question for reviewers

Give one standalone HTML file to each of two independent readers. Never
supply the private index, annotated examples, thresholds or another person's
answers. The packet contains everything a reviewer needs. Use different
people, not one person twice, and do not use Phase 1 code to answer.
Only share the chart files with people authorized to view the data.

Judge **what has just completed at the last five-minute candle**. The 15-minute
chart supplies context. A turning area can vary slightly in price and timing.
For each of four families independently choose LONG (upward pattern),
SHORT (downward mirror), ABSENT (not complete, broken or absent) or UNCLEAR
(ambiguous or insufficient context). There is no forced single winner.

| Family | What to look for |
|---|---|
| S01 | A break through a previous turning level, a later retest from the other side and a close away from it. |
| S02 | Price pokes past an extreme, recovers, breaks a nearby swing, then returns to and rejects a gap left by that move. |
| S03 | A similar reversal, but retesting the range of the last opposite candle before the push. S02 and S03 can coexist. |
| S04 | At least two separate earlier turns around one level, with moves away between them, followed by another rejection now. |

Example: a third visit to resistance with a downward rejection can be S04
SHORT even if there is no gap. If price only touched the level and has not
rejected it, that is not a completed pattern. **Do not guess subsequent
returns.** Neither LONG nor SHORT instructs anyone to enter a trade.

## Operator record — not for reviewers

- Pinned Phase 1 v2 manifest `ff415842…62bd0b`; study
  `icmarkets-xauusd-blind-shapes-01`, binding `91ae4e7a…4ef6e7d`.
  Both pages are regenerated in memory and checked against the local files
  at status/score. Keep the original archive, template and protocol intact.
- One checkpoint per continuous M5 run across both periods. Exclude every
  run containing one of the 12 previously illustrated cases. 216 separate
  runs, no overlapping displayed candles. A run boundary is not proof of
  statistical independence. Reuse the existing purged role masks. Use only
  first-fold FIT and each later development VALIDATION month once; never
  recycle validation as later training. Do not randomize the time split.
- Freeze selection before responses: fixed seed 20261219; sample without
  replacement in each pool, unfiltered first, then rare overlaps and families,
  then counterexamples. All visible candles must belong to the same role.
  The dated results below are historical development, not final tests.
- Each packet contains 48 M5 candles and 21–72 complete M15 candles per
  chart in this build. Aggregate M15 only through the latest completed
  quarter hour. The page displays the lag (0/5/10 min). Prices relative
  to last M5 close, no dates, tags, index, absolute prices, future candles,
  split or links. Distinct opaque IDs and different presentation orders.
  This is blinding, not anonymization of potentially recognizable market paths.
  Browser drafts stay local; the packet needs no network or login.

| Observed in local build | Earlier FIT | Later development validation |
|---|---:|---:|
| Eligible checkpoints / runs | 53,845 / 255 | 82,991 / 408 |
| Sample dates UTC | 2023-10-10 to 2024-09-27 | 2024-11-15 to 2026-06-16 |
| Single-family cases (balanced across families and sides) | 96 | 48 |
| Multiple simultaneous tags | 12 | 6 |
| Broken / still forming | 6 / 6 | 3 / 3 |
| All tracks absent / unfiltered | 12 / 12 | 6 / 6 |
| Total charts | 144 | 72 |
| All 112 inputs present | 3 | 1 |

S01 single-family cases split equally between repeated and single prior
visits. These **sampling categories are not answers**. Enrichment improves
rare-pattern coverage but cannot estimate natural frequency, real-world
precision or profitability. Keep partially measured examples; report
missingness and test a shorter-frame comparison before relying on H1.

## Phase 2.2 · scoring and stopping rule

Require two complete returns for the bound packets, different aliases and
independence attestations. These checks cannot prove separate authorship.
Each reviewer makes 216 × 4 = 864 decisions. Compare by case and family,
not presentation order. Report the full four-by-four count table, unclear
and conflict counts and agreement per family **separately** in each period.

The following are local engineering criteria chosen before receiving votes,
not established performance standards. A family must pass **all** in both periods:

1. Both readers give a clear answer on at least 75% of charts. Keep unclear
   counts, but exclude those pairs from the following agreement denominators.
2. Cohen's kappa ≥0.60 across LONG, SHORT and ABSENT. This compares agreement
   with the agreement expected from the two readers' class frequencies.
   Undefined agreement fails. Two readers always saying ABSENT do not pass.
3. For each direction, twice the matching votes divided by total votes for
   that direction across the pair must be ≥0.70.
4. Require ≥8 agreed LONG and ≥8 agreed SHORT plus ≥24 agreed ABSENT in FIT;
   ≥4 of each direction and ≥12 ABSENT in later validation.

Publish only agreed clear examples from passing families. Unclear or differing
votes do not become negatives. Stop if none pass or if independent reviews
cannot be obtained. Never relabel failed families using detector tags. With
these small counts even a pass supports only a **recognition pilot**, not
reliable market performance. Preserve label quality and selection bias in
future reports.

**Checks performed:** Phase 1 source verified; both packets built and rechecked;
real score request with zero responses refused, no labels created. In an
isolated browser with the network disabled, checked both packets, chart
drawing at desktop and narrow widths, navigation, draft persistence, wrong
packet rejection, final attestation and export with simulated votes. No
simulated votes were placed in the study. Synthetic agreement tests included
mixed pass/fail families, always-absent, sparse, uncertain, inconsistent and
altered responses. No human judgments or trading outcomes measured.

**Next if eligible:** Phase 2.3, compare simple shape scores with a small
gradient-boosted recognizer using FIT only for fitting and tuning. Freeze
comparisons before scoring the later sample; report per-class recall,
precision, confusion counts and uncertainty, including the challenge-sample
bias. Do not treat this pilot as a final test. No ML, TP/SL simulation, new
outcome access, orders, P2 runtime, server or payment changes here.
