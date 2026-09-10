# P2 longer price coverage and explicit entry-policy comparison

Implemented 10 September 2026. Read-only historical research in the existing repo.

## What was built and why

The previous five-signal sample had four linked TP claims posted 38-244 minutes
after publication, beyond its 30-minute price window. This implementation extends
the entire same five-signal selection to five hours, including the signal without
a linked claim. The five-hour horizon is an exploratory coverage choice informed
by these known claims, not a preregistered validation horizon or an order expiry.
It must not be advertised as an untouched out-of-sample profitability test.

- `services/p2_history.py`: `validate_bounds` separates ordinary two-hour from
  extended six-hour total window limits. `run --extend-from` creates a new hashed
  manifest bound to the same parent source/selection; it preserves the old run.
  Exact whole parent pages are copied with their actual receipts/hashes; a partial
  last page is fetched again for the larger interval. Resume uses the saved child
  manifest, validates the parent digest and never reselects on outcomes.
- `--max-new-pages` bounds each call to 1-360 new one-minute pages (default 180).
  At the budget it returns `P2_HISTORY_PARTIAL`, closes its client, saves progress
  and releases locks. It does not manufacture partial outcome reports. Resuming
  skips completed pages. Extended batches are capped at 1,250,000 raw rows.
- `p2/shadow/history.py`: extended windows have a 500,000-row per-window read cap;
  shorter windows retain 250,000. Existing 20,000-row/12-MB page bounds remain.
  Coverage, duplicate/time ambiguity and real source/batch timestamps are retained.
- `p2/shadow/historical_replay.py`: version 1.1.0 adds `Scenario.entry_policy`.
  `strict-zone` is the unchanged default: both trigger quote and slipped fill must
  be in the provider zone. `touch-market` requires an observed quote in that zone,
  then applies the declared adverse slippage even if the fill leaves the zone.
  BUY uses ask, SELL uses bid; stop/target geometry still must be valid.
  This is a conditional market-fill experiment, not an inferred provider order
  type, a guaranteed fill, or a change to fresh-order eligibility.
- Both replay CLIs expose `--entry-policy strict-zone|touch-market|both`.
  The 24-scenario ceiling counts entry-policy combinations as well as spread/cost
  choices. All policies use the same signals. No favorable scenario is selected.
  Long-window quote caches are released before independent saved verification.
- `tests/test_p2_extended_history.py`: ten tests exercise extension bounds,
  inheritance, immutable parent bytes, page-budget pause/resume, partial-page
  refetch, source/hash changes, saved selection, BUY/SELL fill direction, required
  touch/geometry, and policy comparison persistence.

Two equal allocations, provider SL, delayed survivor stop-to-entry, revisions and
claims-versus-fills behavior remain. Historical messages never become fresh
orders. Fees remain unknown unless explicitly supplied as a declared scenario.

## Tests and actual results

Automated tests: 251 P2 tests passed in 6.607 seconds, including ten new tests.
An initial fixture accidentally created a revision instead of a separate signal;
the test fixture was corrected. Final suite passes. Tests establish software
behavior, not strategy profitability.

Actual collection: child 20260910T103112Z-598a3155 completed 1525 one-minute pages,
535474 raw rows / 535466 distinct per-window quotes. Five calls downloaded
300+300+300+300+150 = 1350 new pages. All 175 inherited pages were reopened and
verified byte-identical to their parent; child/parent manifest binding matches.
All five initial-level paths show entry/TP1/TP2 without an observed initial-SL hit.
The archive has 3047 differing same-timestamp transitions and 124 empty pages.

Actual managed replay: four archive scenarios, one-second declared delay, unknown
fees, same five signals; persisted and independently recomputed from saved files.

| Entry policy | Extra slippage per fill | Completed TP1 + TP2 signals | Gross equal-weight sum, price units |
|---|---:|---:|---:|
| strict-zone | 0 | 5 of 5 | 22.50 |
| touch-market | 0 | 5 of 5 | 22.50 |
| strict-zone | 0.10 | 0; all entries rejected | unknown |
| touch-market | 0.10 | 5 of 5 | 21.50 |

All completed scenarios include five conditional survivor stop-to-entry changes.
There are no simulated stop exits in these paths. Strict-zone rejection is the
expected mathematical consequence of requiring a slipped fill at a single exact
price, not five losses. Net price totals, account USD P&L and win_rate remain null.
Gross totals are sums of equally weighted TP1/TP2 allocations across cases, not
account dollars/returns. No costs or account sizes were invented.

Saved-file chronology inspection for touch-market + 0.10 slippage (minutes after
publication; cases in the unchanged selection order, no private IDs):

| Case | Entry | TP1 | TP2 |
|---|---:|---:|---:|
| 1 | 5.469 | 149.697 | 150.389 |
| 2 | 3.472 | 241.757 | 242.552 |
| 3 | 78.263 | 130.666 | 145.542 |
| 4 | 22.110 | 37.398 | 37.619 |
| 5 | 1.547 | 41.001 | 41.215 |

The formerly no-entry third case enters after 78 minutes. The other targets also
occur beyond the original 30-minute cutoff. Four retained target-claim messages
were posted after the corresponding observed targets; the fifth has no linked
claim. All 124 empty pages lie outside the simulated entry-to-final-exit intervals
(62 each in cases 4/5 after their exits). No empty page overlaps these holding
periods. This does not prove tick completeness; short gaps and timestamp ties
remain. Whole-window maximum gaps are 9.828 seconds for cases 1-3 and 3780.383
seconds for cases 4-5; the latter occur outside the holding periods.

Reopened actual journal and report: scenario aggregates match, source fingerprint
matches, four scenarios use the same five records, and all net values remain
unknown. Reports show saved_replay_verified=true. Collection status STOPPED and
MT5 client closed; no remaining background collector, orders or ML.

Conclusion: the longer observed price paths support TP1/TP2 completion for all
five signals under the tested managed assumptions. The shorter-window unknowns
were coverage limitations, not losses. This is encouraging conditional evidence,
not a verified provider win rate or account profitability claim. Only five signals
were extended; do not count scenario repetitions as additional observations.

## Commands: already run versus future use

Open the same folder in VS Code, choose `venv\Scripts\python.exe`, then activate:

```powershell
.\venv\Scripts\Activate.ps1
```

No install, dependency or `.env` change is needed. ICMarkets and commented Exness
blocks in `.env.example` remain intact; no guessed risk, fee or timeout keys added.

Agent already completed the tests, extension and replay below; no need to repeat
these completed checks or downloads. The extension started with:

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_history collect --provider fxtradingvision --extend-from 20260910T090820Z-4beb0519 --after-seconds 18000 --max-new-pages 300 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
```

`--extend-from` creates a new child run. Do not repeat it to resume. The actual
child run is `20260910T103112Z-598a3155`. Agent resumed this child in bounded calls:

```powershell
python -m trading_app.services.p2_history collect --provider fxtradingvision --run-id 20260910T103112Z-598a3155 --max-new-pages 300 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
```

`P2_HISTORY_PARTIAL` / `PAUSED_PAGE_BUDGET` is a successful checkpoint, not a
strategy loss or broken download. Repeat the resume command only while incomplete.
Completion prints `P2_HISTORY_REVIEW_OK`, `saved_review_verified: true`. Do not
redownload a completed child. The before-window, source clock and selection are
inherited from its manifest. Both original and extended runs remain available.

Agent-run offline comparison on the completed child:

```powershell
python -m trading_app.services.p2_sensitivity --provider fxtradingvision --run-id 20260910T103112Z-598a3155 --spread-scenario archive --latencies "1" --slippages "0,0.1" --costs "unknown" --entry-policy both
```

This compares four explicit experiments, not four independent datasets. One-second
delay and 0.10 slippage are sensitivity probes, not measured execution settings.
Unknown fees keep net null. Success: `P2_SENSITIVITY_OK`,
`saved_replay_verified: true`. No MT5 connection is needed for this replay.

Read saved aggregate results safely while other processes are stopped or running:

```powershell
Get-Content .\data\p2\reports\history_summary.json
Get-Content .\data\p2\reports\sensitivity_summary.json
```

Reports are latest snapshots with run/time provenance, not permanent valid results
after source retention/revisions change. Linked detail stays inside the private,
source-invalidated journal lifecycle. Do not run two P2 writers (collection,
parsing, lifecycle, history or replay) together. Fake tests and report reads are
safe concurrently. No inactive chat or completed command monitors continuously.
All other project commands: [project_commands.md](project_commands.md).

## Failures and practical limits

`P2_HISTORY_PAGE_BUDGET_INVALID` means use 1-360 new pages per call.
`P2_HISTORY_EXTENSION_MUST_GROW` means choose a larger after-window than the parent.
`P2_HISTORY_BOUNDS_INVALID` means the configured window exceeds the supported cap.
`P2_HISTORY_RUN_LIMIT` means the raw-row cap was reached; it is not a losing trade.
`P2_HISTORY_SOURCE_CHANGED` means retained signal sources changed: do not bypass
the binding or restore deleted data. Hash mismatch requires investigating local
file changes. `P2_ALREADY_RUNNING` means another writer holds a lock; do not delete
an active lock. For MT5 connection errors, finish terminal startup/login locally,
then resume the existing child. Never paste credentials into chat.

The touch-market policy still requires an exact observed quote for a single-price
signal. It does not assume a fill when quotes jump over it, fill immediately at
publication, model additional latency after the touch, or verify broker acceptance.
History has missing receipts/edits and possible gaps; same-timestamp alternatives
stay explicit. Current broker facts are not historical stop/freeze/margin evidence.
No measured commission, lot sizing, combined risk, financing, account-dollar P&L,
order execution, ML or profitability approval is provided by this slice.

Next: investigate any remaining claim/path mismatches and obtain account-specific
cost evidence, then add broker mechanics/risk/lot constraints and prospective
signal/quote overlap. P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
