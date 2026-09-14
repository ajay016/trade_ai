# P2 managed historical replay

## Bounded market-entry option (15 September 2026)

Use --entry-policy market-on-availability with a required explicit
--max-entry-deviation-price-units value; repeat that argument to compare caps.
--entry-policy compare-market includes strict-zone and touch-market benchmarks.
The original --entry-policy both remains the original two policies. First
attempt rejection never waits for a better price. No live receipt/order policy
is changed. Actual results and full commands: [p2_market_entry.md](p2_market_entry.md).


Latest 10 September: longer bounded history and explicit entry-policy comparison
are implemented. See [p2_extended_history.md](p2_extended_history.md) for current
results, 251 tests and exact commands. `latest` now points to the five-hour child
20260910T103112Z-598a3155; prior shorter-window findings below are historical.

Latest 10 September continuation: bounded chronological batches and scenario
comparison are implemented; see [p2_sensitivity.md](p2_sensitivity.md) for 241-test
evidence and the completed new five-signal run. `latest` now points to that batch;
use explicit run IDs for older results. Single-price/slippage restrictions and
claims outside the 30-minute window are now documented. Earlier results below
remain historical snapshots, not current profitability evidence.

Implemented 10 September 2026: `p2-historical-managed-replay-1.0.0`.
This is a conditional source-time reconstruction of two equal allocations, not
original live decisions, executable account performance or an approved strategy.

## Actual result and conclusion

Agent ran the new offline command on saved history run
20260909T184135Z-4853b8cf (the three most recent recognized signals, previously
selected without looking at outcomes). Explicit test choices were **one-second
latency, zero additional adverse slippage, unknown round-trip fees**, with both
archive prices and a reference-spread extrapolation scenario. These are declared
experimental choices, not measured latency, approved risk or zero actual costs.

Both scenarios reconstruct two entered signals closing allocation 1 at TP1 and
allocation 2 at TP2, with the survivor's stop conditionally moved to entry between
targets. One signal never obtains an entry-range quote in the retained window and
remains NOT_EVALUATED, not a loss. Each scenario's sum of equal-weight gross price
changes is **9.0 price units across the two completed signals** (4.5 each), before
unknown fees. This is not 9 USD profit or an account return; no lots/capital are
assigned. Net price result, money P&L and win rate remain null.

The reference scenario widens archive bid/ask by 0.05 on each side, derived from
one saved comparison minute where all 172 timestamps/midpoints matched but live
spread was 0.10 wider. Applying that observed difference to older windows is
explicitly an extrapolation hypothesis, not historical cost calibration. Here it
did not change the two completed target outcomes; this small sample cannot show
that the difference is generally harmless or that provider performance is proven.

The first pass stopped on a same-timestamp ambiguity. It was improved to carry
bounded alternative paths through later prices. Inspection then showed the real
case differed only in decimal formatting of equal numbers; canonical numeric
serialization now merges those equivalent states. A regression test covers this.
Actual economic ambiguities still retain alternative outcomes/ranges; they are
not forced into a win/loss or averaged into invented certainty.

**233 P2 tests passed in 4.231s**, including 23 new tests. Tests cover two equal
allocations, costs, price sides, delayed stop movement, TP claims, provider close/
cancel/stop amendments, widening rejection, old protection before simultaneous
updates, edited snapshots, missing entry, neutral/material timestamp ties,
alternative continuation/ranges, numeric equivalence, reference evidence, source
privacy, saved reconstruction and repeat writes. A synthetic example exits the
survivor at entry with gross zero but net -0.07 price units when an explicitly
invented 0.07 round-trip fee is supplied. That fee is not an ICMarkets measurement.

Agent ran real replay repeatedly; final repeat had snapshot_written=false and
saved_replay_verified=true. Each run reread hash-verified history and independently
recomputed results after reopening the journal. Additional actual-file inspection
confirmed two saved scenarios with three signal records each, matching aggregate
JSON/source fingerprint, four conditional stop changes across the scenarios, all
unknown net values still null, and prior history/context/live-replay projections
preserved. No broker or Telegram connection, download, P1 rerun, ML or orders.

## Implemented behavior

- Reconstruct from the retained initial signal and explicit linked source-time
  updates. Publication/edit times plus declared latency drive the counterfactual;
  original observed_at values and batch retrieval receipts are never rewritten.
  An initial edited snapshot cannot be used before its edit time. Missing earlier
  edits/deletions remain a limitation. Retrospective reply resolution does not
  prove the original user received the same instruction at that time.
- BUY enters at adjusted ask and exits at adjusted bid; SELL does the reverse.
  Entry must lie in the provider range after declared slippage. Two allocations
  have equal weight 0.5, TP1/TP2 and the initial provider SL. No lot size, capital,
  combined risk limit or time-based trade expiry is invented. The window end
  censors open/no-entry paths; explicit provider expiry is respected before entry.
- Existing stops/targets are evaluated before pending amendments at a quote.
  After price-proven TP1, move the survivor stop to actual simulated entry after
  the declared delay, on a strictly later source quote. Moving a stop through an
  already-crossed price or widening it is not accepted. Broker stop/freeze rules
  and actual order acceptance remain unmodeled and explicitly conditional.
- TP claims are annotations, never fills. Explicit CLOSE closes remaining open
  allocations on a later eligible quote; CANCEL before entry cancels the candidate
  and does not close already filled allocations. Explicit SL tightening and entry
  stop requests are supported. Unknown/conflicting linked revisions remain uncertain.
- Timestamp groups retain raw individual prices. Economically neutral groups do
  not reject the window. Up to four quotes at a material timestamp are permuted;
  equivalent economic states merge and up to 16 different paths continue. A limit
  produces explicit uncertainty, not a guessed sequence. Completed alternatives
  yield ranges; they are never counted as independent trades. Mean-price context
  aggregates are not used as execution quotes.
- Gross per-signal price movement is 0.5 times each allocation's signed exit-entry
  difference. Slippage is applied adversely on entry/exit; favorable target gaps
  are capped at the target. Optional round-trip cost is subtracted from each
  closed allocation before weighting. Omitted cost means unknown net, not zero.
  The sum across completed signals is descriptive, not a portfolio/risk simulation.

## Files and persistence

| File/function | Purpose |
| --- | --- |
| `src/trading_app/p2/shadow/historical_replay.py`: `Scenario` | Explicit nonnegative widening, latency, slippage and optional cost, without environment or trading defaults. |
| Same file: `reconstruct` | Source-time updates, two-allocation management, conditional fills, bounded timestamp alternatives and normalized price-unit accounting. |
| `src/trading_app/services/p2_historical_replay.py`: `scenarios` | Archive/reference comparison; reference requires uniform symmetric deltas and matched time/midpoint evidence. |
| Same file: `calculate`, `summary`, `run` | Load verified historical windows, compute cases, retain missing/uncertain counts, persist/recompute private projection and verify aggregate JSON. |
| `src/trading_app/services/p2_history.py`: `run` | Preserves an existing managed replay only when its source-bound history review is identical. |
| `tests/test_p2_historical_replay.py` | 23 new fake/offline regression and persistence tests. |

Private per-signal paths live in `journal.lifecycle.historical_replay`. They inherit
source deletion/retention/purge invalidation, with no detached message-linked P&L
export. Scenario/source/manifest/page/reference fingerprints bind the calculation.
`data/p2/reports/historical_replay_summary.json` is an ignored aggregate snapshot.
The command preserves matching prior history_review, market_context and shadow_replay.
Other lifecycle/context rebuilds may replace this cache; rerun this command to
restore it when original sources still match. Changing/deleting source records
invalidates it; old archived broker pages alone cannot recreate purged signals.

## Exact PowerShell commands

Open the same repo in VS Code; select venv\Scripts\python.exe. No new environment,
installation, dependency or .env edit. Both ICMarkets and commented Exness blocks
remain unchanged. Activate the existing interpreter if needed:

```powershell
.\venv\Scripts\Activate.ps1
```

**Already run this turn; no need to repeat these completed checks:**

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_historical_replay --provider fxtradingvision --run-id latest --spread-scenario both --latency-seconds 1 --slippage-price-units 0
```

Tests expect 233/OK. Replay expects P2_HISTORICAL_REPLAY_OK and
saved_replay_verified=true. It is offline, automatically verifies the history run,
then reconstructs from saved pages. No terminal needs to connect. Final repeat
writes no duplicate snapshot. This run compared two scenarios on the same three
signals; it did not double the independent signal sample. No new collection ran.

Read the saved output without acquiring writer locks:

```powershell
Get-Content .\data\p2\reports\historical_replay_summary.json
```

To reproduce the exact history selection after latest changes:

```powershell
python -m trading_app.services.p2_historical_replay --provider fxtradingvision --run-id 20260909T184135Z-4853b8cf --spread-scenario both --latency-seconds 1 --slippage-price-units 0
```

Scenario options: --spread-scenario archive, reference, or both; explicit required
--latency-seconds (0..3600) and --slippage-price-units (nonnegative); optional
--round-trip-cost-price-units accepts a declared nonnegative fee in the same units
as XAUUSD price per unit of exposure. Do not enter a per-lot USD commission directly
as though it had these units. Conversion/cost evidence and trade sizing remain
future work. Do not put guessed costs into .env. Omitting the fee is supported and
correctly leaves net unknown. No risk/entry-timeout flag was introduced here.

Existing historical acquisition/inspection commands are documented in
[p2_history.md](p2_history.md). For example, the following is offline and was
invoked internally by the managed replay this turn:

```powershell
python -m trading_app.services.p2_history inspect --provider fxtradingvision --run-id latest
```

Prospective collection/status commands remain in p2_quote_capture.md, pre-signal
context in p2_context.md, and the separate receipt-based simulator in
p2_shadow_replay.md. Do not relabel historical ticks/messages as live inputs for
that simulator. Historical and live latest pointers remain separate.

Stop all other P2 writer commands first (recording, history, parsing, context,
lifecycle, replay or maintenance). Both quotes.lock and process.lock are used.
Read-only report/status commands and fake tests are safe concurrently. No collector
remains running; an inactive chat does not monitor.

Failures: P2_ALREADY_RUNNING means a writer is active; P2_HISTORY_SOURCE_CHANGED
means recorded/retained inputs changed and the saved selection must be refreshed;
P2_HISTORY_HASH_MISMATCH means source content changed/corrupted;
P2_HISTORICAL_REFERENCE_REQUIRED/NOT_UNIFORM/NOT_SYMMETRIC means the requested
reference scenario lacks its required evidence (archive alone remains possible);
P2_HISTORICAL_SAVED_VERIFICATION_FAILED means saved reconstruction differs.
Missing entry, unresolved windows and bounded alternatives are report findings,
not command failures and not automatically losing trades.

## Practical limits and next step

This slice cannot establish original receipt/fill times, completeness of historical
revisions/ticks, broker acceptance, account margin/risk, historical stop/freeze
rules, financing, lot-step compliance or actual dollar P&L. It does not approve
live/demo trading. It has no ML/training path. One-second delay and zero additional
slippage are experimental inputs, not recommendations or measured facts.

Next: obtain account-specific cost evidence, broaden the signal sample without
selecting on outcome, and test declared latency/slippage/cost sensitivity. Then
bind historical reconstruction to broker mechanics and combined-risk/lot rules
before any approved demo stage. Existing price-unit gross evidence is encouraging
for these two cases, not proof of provider profitability. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL and all its existing work is preserved.
