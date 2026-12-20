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
