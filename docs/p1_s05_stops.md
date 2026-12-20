# S05.2a · does the stop invalidate the actual setup?

## Local PC · fixed before paired replay · 20 December 2026

This corrects the stop placement for [S05.2](p1_s05_structure.md) without
changing its fixed-stop artifact, entry clocks or movement study. This is
a follow-up on known P1 development data, not S05.3 or a fresh test.

- Reconstruct the same 66 maps and 77 decision/side keys, including no
  fills. Use only the same 64 bound ICMarkets Standard quote windows,
  2026-04-06 through 2026-07-02 inclusive. Verify trigger M5 against
  native bids. Reproduce each fixed path exactly against the pinned
  native artifact before publishing. No broker, P2 or sealed data.
- For each rule bind an **absolute price at decision time**. LONG: below
  the low, SHORT: above the high. Round the boundary outwards to the
  0.01 grid, then add one outward tick. V24 shows the zone, wick and gap
  invalidations. The one-tick margin, mirrored directions, block and
  immediate-control conventions are our interpretations, not a claim
  that the videos prescribe this buffer or these exits.
- Touch and decisive breakout: far side of the original H1 zone. Retest:
  far side of the retested zone. Sweep: completed reversal wick extreme.
  FVG and FVG with context: far side of that push's completed gap.
  Order block: far side of the actual opposing candle's full range.
  Never borrow a later retest, wick or other tag. Same-time different
  rules remain separate hypotheses, not independent trades to sum.
- Reject an already invalid structural setup or a breached stop before
  fill. Enforce executable quote distance and broker constraints. Do
  not widen, recenter on the fill, fall back to five, or move it while
  waiting for TP1. Control remains 5.00 from fill. Keep the original
  0.06/0.04 lots, targets 5/10, assumed slip, latency, spread, fees,
  quote quality, timing and TP1 protection unchanged. No holding cutoff.
- Compare only jointly settled equal entries for paired USD and R
  (net divided by each group's own nominal initial stop risk before
  slippage; losses can exceed 1R). Report full coverage, TP1, no fills
  and unresolved groups separately. Report widened risk; this fixed
  volume diagnostic is **not** equal-dollar sizing or a risk approval.
  No optimizing the margin, ranking sparse rules or promotion. Keep
  the prior breakout lead separate for an independent S05.3 check.

**Live server** · None. **Payment + email** · None.

## Results · descriptive only

Protocol `52335e1`, implementation `5d7b2a5`. [Commands](project_commands.md#p1-s052a-stops)
and [code](project_file_map.md#p1-s052a-stops). Both arms used the
original 40,117,559 quotes. The fixed replay matched **all 77** saved
paths exactly. Two simultaneous sweep/touch decisions produce 79 rule
cases. Of these, five touches were already invalid at the decision, three
did not fill, 20 stayed unresolved and 51 settled with structural stops.
Only 49 pairs settled on both sides. The dollar amounts below are simulated
sums for those matched cases **within each rule**, not independent
portfolio returns. No time exits, ML, other accounts or new holdout data.

| Rule | Signals | Structural fills | TP1 / initial stop / unknown first | Paired | Fixed net | Structural net |
|---|---:|---:|---:|---:|---:|---:|
| Touch | 52 | 45 | 17 / 14 / 14 | 30 | +$58.50 | +$194.16 |
| Immediate breakout | 14 | 13 | 11 / 1 / 1 | 10 | +$378.08 | +$274.58 |
| Sweep | 9 | 9 | 2 / 5 / 2 | 6 | −$182.50 | −$274.10 |
| Gap | 3 | 3 | 2 / 1 / 0 | 2 | +$19.20 | +$139.80 |
| Block / gap plus context | 0 | 0 | — | 0 | — | — |
| Retest | 1 | 1 | 1 / 0 / 0 | 1 | −$52.40 | +$69.90 |

**Breakouts:** 11 structural TP1s = 4 TP2s, 5 entry-stop exits and 2
unknown runners. Also 1 initial stop, 1 unknown first outcome and 1
no fill. On May 7 at 14:25 UTC, the wider stop let a prior −$50.40
case reach TP1, but conflicting quotes interrupted the runner. The
old +$327.68 includes that loss on 11 settled groups. Exclude the
unmatched loss for the paired control: +$378.08 on 10. On these same
ten both policies reached TP1 nine times. On April 29 at 15:55 UTC
the short at 4546.64 stopped at the wider invalidation level (4561.91
trigger instead of 4551.64). Its net loss increased from $50.10 to
$153.60. That accounts for the entire paired difference.

**May 20 example:** SHORT 4463.31, old SL 4468.31, boundary
4472.871666…, new SL 4472.89. Both booked +$29.86 after TP1 and
entry protection. The corrected level was known at the M5 close, not
computed from the later entry. Every filled breakout had a wider stop:
median distance 9.61 versus 5.00, largest 50.74. At 0.10 lots the
largest nominal loss at the stop before slippage was $507.40 versus $50.
Mean matched return per dollar of nominal initial risk decreased from
0.756R to 0.366R. These ratios are not an equal-risk sizing simulation.

**Conclusion:** the mapped stops fix the placement problem but do not
establish an improvement. The result depends heavily on one loss and
coverage differs. No reason to automatically widen stops at unchanged
volume. Keep S05.3 separate: validate the unchanged breakout signal
against a trend-only control on disjoint permitted development dates.
Before any execution decision, compare at a common risk budget with the
volume grid, minimum leg sizes and infeasible trades respected.

Verification: 251 targeted tests passed (12 new), dependencies clean.
An initial source check stopped on a mistyped manifest digest; corrected
the literal against the original file without changing that file.
Re-read the new report, reconciled all pairs to the original fixed
paths and checked outward stops, targets, lot sizes, TP1 timing and
cash arithmetic. Block and gap-with-context have synthetic tests but
zero real signals here. No full repository or live acceptance test.
No new result for the 2016–25 candles, which do not give native tick order.
