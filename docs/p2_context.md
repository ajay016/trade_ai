# P2 pre-signal market-context report

10 September update: [p2_history.md](p2_history.md) now provides bounded broker
history collection/resume and offline context/initial-level review. Three real
historical signal windows were inspected; 210 P2 tests pass. Historical and live
spread differ in an exact-time reference comparison, so no executable profitability
is inferred. History remains distinct from live-capture quotes; same batch receipt
times are real, not modified for the live replay schema. Stop other P2 writers
before running history commands; later projection rebuilds may replace its cache.

Implemented 10 September 2026: `p2-pre-signal-context-1.0.0`.
This is the first descriptive context slice requested by the owner. It adds no
signal filter, trading decision, ML training, fees, risk setting or order API.

## Outcome and actual evidence

Agent ran the new report twice against the existing clean capture
`20260909T173019Z-78f0b0f6`, with an explicitly selected 300-second descriptive
lookback. This is a demonstration window, not an approved strategy parameter.
The command verified the raw capture hash, rebuilt/reopened 173 saved quotes,
refreshed parsing/lifecycle and examined 30 recognized retained signals.

- All 30 had NO_MATCHING_PRE_SIGNAL_QUOTES. The existing quote minute does not
  precede these historical signals. They remain visible and are not counted as
  losing or winning trades. The report has null win rate/P&L and zero measured
  price outcomes. No cost assumptions are needed for descriptive price context.
- 22 recognized signals have an explicitly linked TP1 claim, and 22 have a TP2
  claim. These are counts of distinct signals with retained, parsed, applicable
  provider updates, not independently verified hits or a performance denominator.
  Unlinked/ambiguous updates are not guessed into this count.
- The 374 retained revisions comprise 55 PARSED, 135 UNPARSED and 184 IRRELEVANT
  parser results. These are revision counts, not 374 signals or 135 missed signals.
  Lifecycle has 52 APPLIED, 138 UNRESOLVED, 184 IGNORED events. Unresolved coverage
  remains visible; no full-channel historical completeness is claimed.
- First run wrote the context snapshot. Repeat wrote no duplicate snapshot and no
  new parse results. Both reopened and recomputed it successfully. Agent separately
  inspected the actual journal cache, aggregate JSON, capture digest and selftest
  file: 30 context records, matching aggregates/hash, null unknown metrics/P&L,
  and the prior offline shadow replay still present.

**190 P2 tests passed in 4.166 seconds**, including 19 new context tests. An initial
new test used a nonexistent enum name; that fixture was corrected to BACKFILL
before the full passing run. The offline selftest persists/rebuilds an invented
four-quote pre-signal path (midpoint 3000, 3004, 3002, 3006), excludes a same-time
future price, measures +6 price units / +20 bps, range 6, efficiency 0.6 and one
confirmed local high/low. It verifies privacy removal invalidates the context.
These results verify software, not the provider's trading performance.

## What it computes

For the first applicable signal revision, publication time is the cutoff. The
requested window includes quotes at its start and excludes quotes at/after the
cutoff. A delayed signal receipt does not move that cutoff forward. Live context
also requires the quote to have actually arrived before publication. Backfill or
an initial edited snapshot is explicitly HISTORICAL_SOURCE_TIME_RECONSTRUCTION:
later-acquired historical prices may describe the earlier market but do not prove
original availability, unedited terms, or a fresh executable signal. The current
CLI consumes verified capture runs; it does not yet retrieve broker history.

Metrics are midpoint change and return in basis points, net direction, range,
path efficiency (absolute net move / total absolute sampled movement), population
standard deviation of sampled returns, and spread min/max/last. Quotes are sampled
at irregular intervals: this volatility is not annualized or uniform-bar volatility.
Direction is descriptive, not a prediction or a recommended trade direction.

A strict three-sample local high/low is confirmed only when the following sample
also lies before the cutoff. The report includes the most recent confirmed local
high/low, their confirmation times and signed distance from the last midpoint.
These are local sampled extrema, not P1's graph/setup swings or validated support/
resistance zones. Repeated-level clustering, third-touch, channels, full breakout/
retest detection and multi-timeframe bars are not implemented by this slice.

Two or more selected quotes produce DESCRIPTIVE_CONTEXT_AVAILABLE. That does not
mean a complete lookback: first/last times, observed span, leading/trailing missing
seconds and largest observed gap remain visible. One quote is insufficient; zero
is no matching data. No threshold silently rejects a provider signal. Retrospective
TP claims are separate annotations and cannot change pre-signal metrics or produce
price-proven TP/SL events. Actual order of entry/TP/SL still needs outcome replay
with suitable quotes and explicit costs/assumptions.

## Files and functions

| File/function | Purpose |
| --- | --- |
| `src/trading_app/p2/shadow/context.py`: `measure` | Strict time-window selection, coverage and descriptive metrics with causal local-extremum confirmation. |
| Same file: `build_context` | Source fingerprint/quote validation, initial signal selection, separate linked target claims, explicit historical basis and bounded work. |
| Same file: `summarize` | Counts-only report; unknown outcomes stay null; unparsed/unresolved revisions stay visible. |
| `src/trading_app/services/p2_context.py`: `run` | Same lock order as capture, raw capture verification, retention/parsing, source-bound persistence, independent saved recomputation and report verification. Preserves existing shadow replay when the base lifecycle is identical. |
| Same file: `main` | Offline CLI, required lookback, provider/run selection and private-error suppression. |
| `src/trading_app/services/p2_context_selftest.py`: `run_selftest` | Invented data, numeric checks, saved rebuild and deletion invalidation. |
| `tests/test_p2_context.py` | 19 tests for cutoff leakage, delayed receipts, edited/backfill basis, missing data, claims, extrema, bounds, privacy, locks, repeat writes and CLI. |

Per-signal details are inside the existing private journal under
`lifecycle.market_context.records`. They inherit source deletion/retention/purge
invalidation and are not exported as a detached message-linked dataset. Re-running
lifecycle or shadow replay can replace this derived context; re-run context to
restore it. The context command preserves a prior shadow replay when its base
lifecycle matches. `data/p2/reports/context_summary.json` contains aggregate counts;
`context_selftest.json` contains only invented examples. Reports are ignored by Git.
Aggregate reports are snapshots at generated_at, not live views after source changes.
The context snapshot binds both the journal source fingerprint and capture digest.

## Commands to run now

Open this same repository in VS Code. Select `venv\Scripts\python.exe`. In its
PowerShell terminal, activate the existing environment if not already active:

```powershell
.\venv\Scripts\Activate.ps1
```

No install, dependency, `.env` edit or new key is needed. ICMarkets and the
commented Exness blocks in `.env.example` are unchanged. No routine PYTHONPATH.

**Already run this turn; no need to repeat for verification:**

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_context_selftest
python -m trading_app.services.p2_context --provider fxtradingvision --run-id latest --lookback-seconds 300
```

Tests expect OK (190). Selftest expects P2_CONTEXT_SYNTHETIC_OK and saved/private
invalidation checks true. Context expects P2_CONTEXT_REPORT_OK and
saved_context_verified=true. It ran twice; the second snapshot_written=false is
successful deduplication. A report with no matching prices is a valid coverage
finding, not a failed strategy or a broken command. Lookback is supported from
1 through 86400 seconds and is mandatory; it does not set trading risk or expiry.

Read the aggregate artifacts locally, without starting connections:

```powershell
Get-Content .\data\p2\reports\context_summary.json
Get-Content .\data\p2\reports\context_selftest.json
```

To reproduce the exact inspected capture after latest changes:

```powershell
python -m trading_app.services.p2_context --provider fxtradingvision --run-id 20260909T173019Z-78f0b0f6 --lookback-seconds 300
```

**Optional new paired collection; not run this turn.** The same command was
verified previously. Keep MT5 connected to the ICMarkets demo account:

```powershell
python -m trading_app.services.p2_capture record --seconds 60 --interval 0.25 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
python -m trading_app.services.p2_capture status
python -m trading_app.services.p2_capture inspect --run-id latest
```

Record creates another run, status may run concurrently, and inspect runs after
stop. A minute can miss signals and cannot supply five preceding minutes. To
obtain useful live context, start collection before new signals and collect a
sufficient interval (record supports up to 3600 seconds). No signal arrival or
complete tick coverage is guaranteed. Old signals require matching historical
broker data, which a new live capture cannot recover.

Existing offline evaluation command remains:

```powershell
python -m trading_app.services.p2_shadow_replay --provider fxtradingvision
```

Without explicit price/scenario arguments this only audits eligibility. Full
simulation inputs/commands are in [p2_shadow_replay.md](p2_shadow_replay.md); do not
pass the incomplete capture scenario template as though it were approved. Run
context afterward if you also want to retain the context cache.

Stop collection before context/parser/lifecycle/replay/maintenance. Context owns
both quotes.lock and process.lock; never delete an active lock to bypass conflict.
Tests and status/report reads can run alongside collection. No background process
was started here; an inactive chat does not monitor.

## Failures and next work

- P2_ALREADY_RUNNING: another writer owns a lock; let it finish or stop it normally.
- P2_CONTEXT_CAPTURE_NOT_READY: selected raw capture has timing/quality/incomplete
  issues. Preserve it; use a clean run, do not relabel corrupted data.
- P2_CAPTURE_HASH_MISMATCH: source changed/corrupted; preserve and investigate.
- P2_NO_RECORDED_DATA / P2_UNKNOWN_PROVIDER: missing retained journal/provider.
- P2_CONTEXT_LOOKBACK_INVALID: provide an integer from 1 to 86400.
- P2_CONTEXT_SAVED_VERIFICATION_FAILED: saved source/projection differs; investigate
  persistence rather than interpreting the report as strategy evidence.

Next useful data step: implement bounded, read-only retrieval of broker history
around retained signals and verify source-clock/coverage before reconstructing
context and target chronology. Alternatively collect longer prospective overlap.
Complete the pending capture-bound cost/scenario contract for executable replay.
No broker history retrieval, full breakout/retest analysis, calibrated selection
policy, TP win-rate validation, ML, deployment or order execution was added here.
P1 remains untouched with next step LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
