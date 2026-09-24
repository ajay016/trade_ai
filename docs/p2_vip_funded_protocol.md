# VIP funded comparison protocol — 25 September 2026

Frozen before results. Scoped owner-requested policy comparison under existing
Phase 2.1, not a new ML phase or controller change.

- Reuse the frozen June 26–September 24 VIP cohort and Exness bid/ask archive.
- Fresh hypothetical starting balances 100, 400, 500 USD. This does not reset the
  real account's ledger. Fixed 0.01 + 0.01; no DOUBLE LOTSIZE or equity lot tiers.
- Preserve signed $50 pair risk (including existing $1 estimate buffer), cumulative
  $100 loss budget (gross losing legs / starting-equity loss, no profit/daily reset),
  current entry, quote, spread, pending expiry and broker geometry rules.
- Six cases: capped hold / capped losing-opposite replacement; original SL hold /
  losing-opposite replacement, each with split TP1/TP2 or BOTH allocations at TP1.
  Minimum lot is already 0.01: original stops too wide for the cap are rejected.
- Cap selection uses current equity: below 500 capped, at or above 500 original.
  Do not substitute starting balance for current equity.
- Three fixed assumed receipt delays 10/60/120 seconds, giving 54 primary cases.
- Additional 10-second cases: $1/pair deducted cost, five-times margin stress;
  36 stress cases. The existing buffer is a reserve, not a cash commission.
- Current saved per-leg margin scaled by entry price; not verified historical HMR.
  Reserve pair margin plus estimated risk, and old pending margin until cancellation.
  Equity/margin breach invalidates fundability; do not invent broker stop-out fills.
- Opposite MARKET only, aggregate remaining floating P&L negative; incoming request
  must pass forecast post-close fees/loss/margin before replacing. Pending LIMIT
  does not close existing positions. Partial fills/rejects remain unmodelled.
- Fees assumed zero baseline, $1 total pair in cost stress; historical swap unknown.
  0.10 adverse market entry/exit slippage. Retain gap/conflicting-timestamp flags.
- Report every decision, pair wins/losses, net, final/minimum equity, drawdown,
  gross loss budget and rejection counts. Aggregate report works while demo runs;
  no raw per-signal private export outside existing privacy-managed cache.
- No minimum deposit recommendation, model fit, automatic selection/promotion or
  change to actual balances, settings, controller process or execution.
- Complete this finite comparison; use actual constraints to decide the next
  implementation. Do not raise/reset the risk budget to make results look better.
