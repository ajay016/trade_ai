# Controlled overlap comparison — protocol frozen 3 October 2026

Phase 2.3e research slice, before new results. Same retained 90-day VIP cohort and
Exness bid/ask archive for every rule. All recognized signals are considered;
rejections, pending/unfilled and unresolved outcomes are reported, not discarded.
No controller change, ML, order, paid data or new account connection.

Five predeclared rules: hold one pair; replace on qualified opposite market
signal; replace only if current floating P/L is negative; keep the original and
allow one opposite market hedge only while losing; allow one same-direction market
add-on only while winning. The last two admit at most two pairs and one additional
entry per continuously exposed episode. The allowance resets only when fully flat
with no pending reservation. Repeated pyramiding or averaging down is disallowed.
These are hypothetical directional rules, NOT a claim to obey every explicit
provider hedge/add-on message.

Fixed 0.01 lot per allocation, TP1/TP2 split; shared $50 initial cost-inclusive
stop-risk reserve for every rule, no risk netting of opposite positions. Reuse
existing below-$500 capped-stop experiment at fixed $100 reference equity for
comparability. This reference controls clipping ONLY; it is NOT a funded account
balance. Entry qualification and 0.10 slippage follow saved settings. One-hour
pending expiry and replacement of an unfilled pending instruction follow the
existing simulator. Qualified LIMITs never force a reversal or add overlap.

Compare delays 10, 60 and 120 seconds, all fixed in advance. No tuning after results.
Report gains, losses, net, winners/losers, unresolved pairs, mark-to-market drawdown,
peak concurrent pairs, gross risk reserve, estimated margin, extra entries,
replacements, per-day frequency, monthly/early60/later30 outcomes, quality flags
and additional $1 per entered pair cost stress. Margin uses the maximum retained
broker per-leg margin/entry ratio; show 5x stress. This is a reservation estimate,
not historical HMR or proof of funding. No minimum investment recommendation.

This bounded comparison isolates overlap with fixed SL/TP paths. It does not
simulate the newly integrated contextual management/runner-entry-stop policy,
partial fills, asymmetric rejects or historical broker stop-out. Source backfill
has missing original edits/receipts; later data/claimed TP hits cannot alter entry
selection. Coverage gaps >60s and conflicting exit-millisecond ticks stay uncertain.

Report trade-offs, not a highest-profit automatic winner. A conservative candidate
must beat hold at every delay and in each later30 segment without larger drawdown,
without unresolved/uncertain entered paths, and without more entered pairs. This
strict label is exploratory on reused data, not untouched validation or deployment
approval. It may produce no candidate. Preserve the full per-signal decisions.

Opportunity totals omit lifetime loss-budget depletion so the entire cohort can
be compared. They are not returns achievable on a $100 account or the current
signed live-demo policy. Funded feasibility and integrated dynamic-exit validation
remain prerequisites for adopting extra exposure. Current demo limits stay intact.
