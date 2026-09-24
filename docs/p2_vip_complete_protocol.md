# Corrected full-cohort VIP comparison protocol

Frozen before the new full-cohort results, 25 September 2026 (Dhaka).
The previous lifetime-loss-budget replay does NOT answer the overlap strategy question.
Its monetary account totals remain separate evidence and are not reused as rankings.

Use the existing 90-day VIP source cohort (513 recognized snapshots), same Exness
bid/ask archive, fixed 0.01 lots per TP allocation. No new source acquisition,
training, execution changes, risk approvals or account resets.

1. Resolve every recognized signal independently, including explicit unsupported,
   missing-target, quote-gap, stale, invalid-entry and unfilled/open classifications.
   Retain SL-before-TP, TP1-then-SL, both targets, source/entry/exit times and P&L.
2. Original-SL diagnostic includes wide stops without the $50 wallet cap. Also show
   a separate relaxed-entry-distance diagnostic; it is not the executable strategy.
3. Actual-entry comparisons use the current $2 entry-distance and capped-SL rule,
   held at reference equity $100 solely for a constant stop-policy comparison.
   Remove lifetime loss, cumulative balance and margin depletion ONLY in this
   offline opportunity experiment. Do not describe its returns as fundable by $100.
4. Fixed rules: hold one pair; take every qualified signal (unbounded diagnostic);
   at most two or three pairs within $50 combined initial risk; replace an existing
   pair for a qualified opposite MARKET signal; replace only if that opposite signal
   arrives while existing floating P&L is negative. No hindsight-based switches.
   Bounded policies keep one unfilled pending instruction and replace it only after
   new candidate validation. LIMIT arrivals never forcibly close an active pair.
5. Fixed entry delays: 10, 60, 120 seconds after retained publication/edit; no tuning.
   Report an additional $1 round-trip cost per entered pair as cost sensitivity.
   Original source revisions/receipts, historical broker acceptance and actual costs
   may be unavailable. Gold contract/stops are current-spec assumptions.
6. Report aggregate profit/loss, completed winners/losers, drawdown, peak simultaneous
   exposure/risk, replacement losses, missed opportunities, monthly results, early
   60-day and later 30-day cohorts, and paired weekly resampling (1,000 fixed-seed
   draws). Treat this as exploratory temporal stability, NOT an untouched test.
7. Flag >60s holding gaps and conflicting same-millisecond exit prices. Report
   quality-filtered sensitivity separately; it cannot repair the missing paths.
8. An overlap rule is a candidate only if it improves the later cohort and all
   three delays, without larger baseline drawdown, and paired-week improvement
   interval excludes zero. Otherwise report trade-offs/inconclusive. Never promise
   a globally best strategy or change the running demo based on highest total alone.

One finite analysis pass. Tests must cover chronology, losses not suppressing later
signals, pending reservations, opposite replacements, uncertain coverage and no
future-outcome influence on entry decisions. Unchanged demo remains separately
subject to its real capital/risk/margin/approval constraints.
