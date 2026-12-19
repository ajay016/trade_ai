# P1 · Phase 4.2 · S01 missing outcomes and independent capacity

## Local PC · fixed audit design, 19 December 2026

Question: how much of [4.1](p1_s01.md)'s apparent benefit of D (retest
+ rejection + H1 alignment) survives an evidence audit? This is **not**
a new strategy, another test set, permission to backfill or permission to
change the minimum sample. All prior aggregate results are known.

- Pin the 4.1 study and groups-02 manifests, the same 539 development
  representatives, exact two-leg paths, five-second gap rule, split and
  sample requirements. Reproduce every incomplete A path, including
  B and D, against original bound quotes. Check entries, all leg states,
  protection, realized amounts and evidence boundary before any diagnosis.
  A no-fill stays a no-fill. Reconcile completed results from saved legs.
- At a gap measure the actual silence, never act on the next price. At
  an otherwise valid unordered post-entry millisecond, examine **all**
  permutations of up to five quotes. Use the unchanged exit/protection
  rules at the original clock. Advance only if the entire resulting
  simulator state agrees. Invalid, excessive or conflicting evidence
  stays unknown. Only continue within that verified UTC chunk; a chunk
  boundary is not a liquidation. Do not change 4.1 groups, labels or
  treat a longer diagnostic path as another independent observation.
- List each incomplete D decision with a first-race vs runner distinction.
  Report both the original numbers and conditional, order-invariant
  diagnostic evidence. Compare D with no trade and with A/B; common
  entries cancel in the differences. Compute missing group and remaining
  open-leg dollar break-even means. Count a booked TP1 once only. Also
  illustrate a uniform −$10 or −$20 per missing whole group and a planned
  stop-fill scenario on open legs with normal slip and no overshoot.
  These are arithmetic stress cases, not estimates, labels or guaranteed
  downside bounds. Keep all sides and both periods.
- Count permitted independent Standard XAUUSD coverage from the pinned
  request, separate smoke request and old sparse availability probe
  metadata only. No reserved, prospective, Telegram or external data.
  Never interpret a probe as a whole session, or overlapping dates as
  independent. Require a distinct, authorized, sufficiently covered
  source before replication. No new rules on this archive. If capacity
  is lacking, park S01, including D. Nothing here can approve trading.

**Live server:** no changes or actions. **Payment + email:** unaffected.

## Outcome · PARK_S01

[Commands](project_commands.md#p1-s01-evidence) · [Functions](project_file_map.md#p1-s01-evidence).
Design `fbea3ef` · implementation `f88c395`. D remains a hypothesis
worth preserving, **not a validated advantage**. Evidence improved; the
strategy didn't change. No ML or strategy optimization. No independent
period in the authorized inventory. Stop work on these dates.

### What was actually checked

We matched every 4.1 decision against groups-02, used the same 539
representatives and excluded the same 27 no-fills. The 512 simulated
fills include B and D; they are not three separate populations. Verified
the money on settled legs and reproduced **172** interrupted paths
from 34,875,865 quotes in 56 of the 64 bound development days. All
172 interruptions matched before attempting the diagnostic. All 22
disputed milliseconds examined across 14 paths were order-invariant
under this simulator. Four such milliseconds across three paths belonged
to D. All other interruptions remained gaps.

| Rule | Original settled / fills | Original known net | Diagnostic settled / fills | Diagnostic known net |
| --- | ---: | ---: | ---: | ---: |
| A · retest | 340 / 512 | −$1,369.02 | 354 / 512 | −$1,115.04 |
| B · retest and rejection | 70 / 119 | +$264.60 | 73 / 119 | +$273.42 |
| D · B and H1 trend | 49 / 85 | +$571.10 | 52 / 85 | +$579.92 |

These are conditional cash totals at the fixed 0.10 lot size, not account
returns. Compare on the original list, never stack these rows. Because
the diagnostic follows some trades for longer, two A-only intervals
now overlap the next A-only decision. Neither involves B or D. No D
intervals overlap each other or cross the period split. Diagnostic rows
must not be pooled with original labels or treated as new observations.

### What happened to D's 36 unresolved groups?

| Original decision UTC | Same-ms question | Diagnostic full group |
| --- | --- | ---: |
| 14 Apr 14:50 LONG | Both bids permitted stop protection; the runner later exited for −$0.12. | +$29.82 |
| 20 Apr 07:15 LONG | Both conflicts occurred before the 250 ms protection delay; later protected runner −$0.64. | +$29.30 |
| 22 May 05:45 LONG | Bids 4529.40 and 4529.28, original stop 4529.30. Only one bid could trigger it. Either order gives the same stop fill. | −$50.30 |

Net change **+$8.82**, not a new prediction. The 4.1 reference remains
unchanged. The observed fraction of positive D groups changes from
30/49 (61.2%) to 32/52 (61.5%). That is not a 61.5% success rate on all
85 entries. The 33 remaining gaps were 5.007–13.561 seconds, median
5.703 seconds; 21 were at most six seconds. We do not know which prices
were executable between quotes. This is a continuity rule, not proof
of a broker fault, and we did not raise the limit after seeing returns.

Originally, 31 first races and five runners were unknown. Five confirmed
TP1 legs booked $149.70. Two are now included in the diagnostic completed
groups. Of the remaining 33: 30 first races unknown, three confirmed TP1
with protected runners (Apr 24, Jun 17, Jun 26 UTC). Those three TP1
legs booked $89.82 in total. It is **not** another three settled wins.
The full ledger is `unresolved_d` in the saved report. Times there are
UTC; some PowerShell versions display parsed timestamps in local time.

### How fragile is it?

- On completed D paths: earlier 35/61, +$277.30; later 17/24, +$302.62.
  LONG +$39.42 (23), SHORT +$540.50 (29). Do not select SHORT afterward.
  Repeated-level D is only 12 complete of 19, +$355.34. These are subsets.
- D vs no trade: the 33 missing **whole groups** would erase +$579.92
  at an average of −$17.57 each (rounded). If only modeling remaining
  open cash, first include the $89.82 already booked; the mean needed
  from open legs per interrupted group is −$20.30. Use one method,
  never both. At an assumed −$10 or −$20 per missing full group the
  illustrative totals are +$249.92 or −$80.08. If every still-open leg
  instead exited at its currently set stop plus normal slip, the total
  would be −$833.38. These are not observed outcomes or worst-case bounds.
- D vs A: after diagnosis +$1,694.96 on known differences. A mean
  +$13.56 over the 125 unresolved A-only relative to D would tie.
- D vs B isolates the H1 check. D was ahead by $306.50 overall, but
  **$303.44 of that came before June 8**. The later difference was
  only +$3.06. Just four later B-only groups remain unresolved; +$0.765
  per group would erase the later lead. Across both periods the 13
  unresolved B-only groups would need +$23.58 each on average. Shared
  unresolved fills cancel. H1's added value is not established.

### Capacity, verification and next step

The two authorized bulk requests are for April 6–July 2, 2026 and a
July 2 smoke day already included. Of the 177 old 15-minute probe
samples, 168 were outside the development period. All 168 reported
request errors, zero positive samples. **This does not establish current
MT5 availability.** No new broker request. Earlier candles alone cannot
resolve tick ordering. Prospective, holdout and TEST data remain sealed.

Even perfect information here would yield only 24 later D fills vs ≥30
required per period. Repeated-level maximum: 15 early / four later.
Observed diagnostic coverage was 57.4% early and 70.8% later vs ≥80%.
Do not train, tune thresholds or add filters on this archive.

**[4.3 now implemented](p1_s01_extension.md)**: earlier development
counts passed; authorized earlier bid/ask history still missing. Keep
S01 parked. Original proposal, conditional on a separate source:
a read-only import and coverage check for a separately authorized,
non-reserved ICMarkets Standard XAUUSD M1 and bid/ask period outside
this study. First register dates, overlap exclusions, both periods,
unchanged S01 A/B/D, costs and stop criteria. Count before scoring,
including repeated levels. If insufficient, stop. No use of P2's
terminal or of a reserved evaluation set to find a strategy. Independent
validation (5) and shadow/demo (6) remain blocked; no action now.

**Verified locally**: count and input checks, full audit, saved inspection,
duplicate refusal, source-code hashes, direct quote checks of all three
recovered D groups, leg totals and interval overlaps. The CLI display
was subsequently expanded to show both versions, without changing the
audit logic or recorded code hashes. Re-inspected the bundle. 27 new and 148
related synthetic tests passed, pip check clean. Two initial test
expectations confused equal cash with identical simulator state; corrected
the fixtures and added a regression for the distinction. No changes to
the simulator or audit rule. Not a full repository test or live acceptance.
